"""Shared storage, one-retry logic, and audit logging for MINI Module A.

JAVA COMPARISON:
- ItemRecord ~= small Java data class (fields + constructor)
- InterviewState.records ~= Map<String, ItemRecord>
- InterviewState.events ~= List<Map<String, Object>>

Optional legacy A1a/A1b interpretation or the shared accepted-item adapter.
InterviewState() still uses the original manual YES/NO behavior.
No API calls or credentials are defined in this file.
Python 3.9 compatible. Synthetic development/testing prototype only.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from mini_llm_classifier import ClassificationResult

RETRY_PREFIX = "Just to make sure I understood\u2014"
INITIAL_LLM_ITEMS = frozenset(("A1a", "A1b"))

# UNCLEAR takes YES/CONTINUE for question routing ONLY, never for scoring.
UNCLEAR_YES_CONTINUE_ITEMS = frozenset((
    "A1a", "A1b", "A2a", "A2b", "SCREENING_CHECK",
    "PAST_CLARIFICATION", "A5_HISTORY",
))


class InterviewTechnicalPause(RuntimeError):
    """An LLM failure stopped the interview without assigning a code."""


class InterviewModelReviewPause(RuntimeError):
    """A model refusal/filter stopped processing without a clinical code."""


class InterviewSafetyPause(RuntimeError):
    """A model safety flag stopped the interview for human review."""


def timestamp():
    """Return current UTC time, like Java Instant.now()."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@dataclass
class ItemRecord:
    item_id: str
    code: str = "NOT ASKED"
    asked: bool = False
    code_source: str = None
    flags: list = field(default_factory=list)


def _record_for_report(record):
    """Display missing classification clearly without changing routing codes."""
    data = asdict(record)
    if record.asked and record.code == "NOT ASKED":
        data["display_code"] = "ASKED BUT UNSCORED"
    return data


class InterviewState:
    """Interview records, routing, and audit events.

    classifier: optional object exposing classify_response(item_id,
                exact_question, raw_response). Only A1a/A1b use it for now.
    model_name: optional nonsecret label, saved in LLM audit events.
    criteria_adapter: optional shared V2.5 connection for accepted binary items.
    """

    def __init__(self, classifier=None, model_name=None, criteria_adapter=None):
        if classifier is not None and not callable(
            getattr(classifier, "classify_response", None)
        ):
            raise TypeError("classifier must provide classify_response()")
        if model_name is not None and (
            not isinstance(model_name, str) or not model_name.strip()
        ):
            raise ValueError("model_name must be a nonempty string or None")

        if criteria_adapter is not None and not all(
            callable(getattr(criteria_adapter, name, None))
            for name in ("supports", "ask_item")
        ):
            raise TypeError("criteria_adapter must provide supports() and ask_item()")
        if classifier is not None and criteria_adapter is not None:
            raise ValueError("Choose the legacy or shared classifier connection")
        self._criteria_adapter = criteria_adapter
        self._classifier = classifier
        self._model_name = model_name
        self.records = {
            item_id: ItemRecord(item_id)
            for item_id in (
                "A1a", "A1b", "A2a", "A2b", "PAST_CLARIFICATION"
            )
        }
        self.events = []
        self.next_item = "A1a"
        self.episode_order = []
        self.episode_status = {
            "CURRENT": "NOT_ASSESSED", "PAST": "NOT_ASSESSED"
        }
        self.active_episode = None
        self.module_flags = []

    def log(self, event_type, **details):
        self.events.append({
            "timestamp": timestamp(), "event": event_type, **details
        })

    def _technical_pause(self, item_id, attempt, raw_response):
        """Record a genuine API failure, not a participant UNCLEAR."""
        record = self.records[item_id]
        record.flags.append("LLM_CLASSIFICATION_ERROR")
        self.module_flags.append("LLM_CLASSIFICATION_ERROR")
        self.next_item = "TECHNICAL_PAUSED"
        self.log(
            "participant_response", item_id=item_id, attempt=attempt,
            text=raw_response, interpreted_code=None,
            classification_source="LLM",
        )
        # Intentionally do not log exception details or HTTP responses.
        self.log(
            "technical_pause", item_id=item_id,
            reason="LLM_CLASSIFICATION_ERROR",
            next_item="TECHNICAL_PAUSED",
        )
        raise InterviewTechnicalPause(
            "LLM classification unavailable; interview paused"
        ) from None

    def _safety_pause(self, item_id, code):
        """Stop immediately; NOT the A3g-specific human clearance flow."""
        record = self.records[item_id]
        record.code = code
        record.code_source = (
            "UNRESOLVED" if code == "UNCLEAR" else "LLM_CLASSIFIED"
        )
        if code == "UNCLEAR":
            record.flags.append("UNCLEAR_RESPONSE")
            self.log("flag", item_id=item_id, flag="UNCLEAR_RESPONSE")
        record.flags.append("SAFETY_REVIEW_REQUIRED")
        self.module_flags.append("SAFETY_REVIEW_REQUIRED")
        self.next_item = "SAFETY_PAUSED_GENERAL"
        self.log(
            "safety_pause", item_id=item_id,
            reason="MODEL_SAFETY_FLAG",
            disposition="PENDING_HUMAN_REVIEW",
            next_item="SAFETY_PAUSED_GENERAL",
        )
        raise InterviewSafetyPause(
            "Potential safety disclosure; interview paused for human review"
        ) from None

    def ask_yes_no(
        self, item_id, exact_question,
        answer_provider=input, display=print,
    ):
        """Ask one item using its selected input connection.

        Manual and legacy A1 modes retain one exact-wording retry.
        The optional shared adapter uses the accepted V2.5 clarification
        budget for supported items. Unsupported items remain manual.
        """
        record = self.records[item_id]
        if record.code != "NOT ASKED" or record.asked:
            raise RuntimeError(item_id + " was already asked or coded")
        if self._criteria_adapter is not None and self._criteria_adapter.supports(item_id):
            return self._criteria_adapter.ask_item(
                self, item_id, exact_question, answer_provider, display,
            )
        use_llm = (
            self._classifier is not None and item_id in INITIAL_LLM_ITEMS
        )

        for attempt in (1, 2):
            spoken = (
                exact_question if attempt == 1
                else RETRY_PREFIX + " " + exact_question
            )
            display(spoken)
            record.asked = True
            self.log(
                "interviewer_utterance", item_id=item_id,
                attempt=attempt,
                kind="question" if attempt == 1 else "retry",
                text=spoken,
            )
            prompt = (
                "Response: " if use_llm
                else "Response (YES/NO/UNCLEAR): "
            )
            response = answer_provider(prompt)

            if use_llm:
                try:
                    result = self._classifier.classify_response(
                        item_id, exact_question, str(response)
                    )
                    if (
                        not isinstance(result, ClassificationResult)
                        or result.item_id != item_id
                        or result.question != exact_question
                        or result.raw_response != str(response)
                        or result.code not in ("YES", "NO", "UNCLEAR")
                        or type(result.off_topic) is not bool
                        or type(result.safety_flag) is not bool
                    ):
                        raise ValueError("Invalid classification result")
                except Exception:
                    self._technical_pause(item_id, attempt, response)

                code = result.code
                self.log(
                    "participant_response", item_id=item_id,
                    attempt=attempt, text=response, interpreted_code=code,
                    classification_source="LLM",
                )
                self.log(
                    "llm_classification", item_id=item_id,
                    attempt=attempt, model_name=self._model_name,
                    code=code, off_topic=result.off_topic,
                    safety_flag=result.safety_flag,
                )
                if result.off_topic:
                    record.flags.append("OFF_TOPIC_RESPONSE")
                    self.log(
                        "flag", item_id=item_id,
                        flag="OFF_TOPIC_RESPONSE",
                    )
                if result.safety_flag:
                    self._safety_pause(item_id, code)
            else:
                code = str(response).strip().upper()
                if code not in ("YES", "NO"):
                    code = "UNCLEAR"
                # Original event structure preserved in manual mode.
                self.log(
                    "participant_response", item_id=item_id,
                    attempt=attempt, text=response, interpreted_code=code,
                )

            if code != "UNCLEAR":
                break

        record.code = code
        record.code_source = (
            "UNRESOLVED" if code == "UNCLEAR"
            else "LLM_CLASSIFIED" if use_llm else "PARTICIPANT"
        )
        if code == "UNCLEAR":
            record.flags.append("UNCLEAR_RESPONSE")
            self.log("flag", item_id=item_id, flag="UNCLEAR_RESPONSE")
        return code

    def auto_code_no(self, item_id, reason):
        """Apply only the printed A1b/A2b auto-NO exceptions."""
        record = self.records[item_id]
        if record.code != "NOT ASKED" or record.asked:
            raise RuntimeError(item_id + " cannot be automatically coded")
        record.code = "NO"
        record.asked = False
        record.code_source = "PROTOCOL_DERIVED"
        self.log(
            "automatic_code", item_id=item_id, code="NO",
            asked=False, reason=reason,
        )

    def route(self, from_item, stored_code, next_item, **details):
        """Log question routing without changing a stored symptom code."""
        if stored_code != "UNCLEAR":
            routing_decision = stored_code
        elif (
            from_item == "A3g_CURRENT"
            and next_item == "SAFETY_PAUSED_CURRENT"
        ):
            routing_decision = "SAFETY_PAUSE"
        elif from_item in UNCLEAR_YES_CONTINUE_ITEMS:
            routing_decision = "YES_CONTINUE"
        else:
            routing_decision = "CONTINUE"
        self.next_item = next_item
        self.log(
            "route_decided", from_item=from_item,
            stored_code=stored_code,
            routing_decision=routing_decision,
            next_item=next_item, **details,
        )

        guard = getattr(self, "_safety_guard", None)
        if guard is not None and from_item in ("A3g_CURRENT", "A3g_PAST"):
            guard.finish_a3g(self, from_item, stored_code)

    def snapshot(self):
        """Return a structured snapshot for developer testing/auditing."""
        return {
            "records": {
                key: _record_for_report(value) for key, value in self.records.items()
            },
            "next_item": self.next_item,
            "episode_order": list(self.episode_order),
            "episode_status": dict(self.episode_status),
            "active_episode": self.active_episode,
            "module_flags": list(self.module_flags),
            "events": list(self.events),
        }