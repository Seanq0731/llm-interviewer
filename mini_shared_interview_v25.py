"""Connect accepted V2.5 item extraction to the original Module A controllers.

The controllers still own eligibility, ordering, scoring and safety gates.
Only supported binary items use this adapter. A5_HISTORY and A6a retain
their accepted specialized handlers; A3g and PAST_CLARIFICATION stay manual.
"""
from copy import deepcopy
import re

from mini_common import RETRY_PREFIX
from mini_item_criteria_v25 import get_item_criteria
from mini_llm_classifier_v25 import V25OutputError, derive_item_v25, validate_assessment_v25


BINARY_ITEMS = frozenset((
    "A1a", "A1b", "A2a", "A2b", "A5",
) + tuple(
    item + "_" + episode
    for item in ("A3a", "A3b", "A3c", "A3d", "A3e", "A3f", "A4")
    for episode in ("CURRENT", "PAST")
))
A3G_ITEMS = frozenset(("A3g_CURRENT", "A3g_PAST"))
MAX_CLARIFICATIONS = 3


def _normalized(text):
    return " ".join(text.split())


def _questions(state, item_id, spoken_question):
    """Check the original question and bind its selected episode explicitly."""
    spec = get_item_criteria(item_id)
    model_question = spec["question"]
    expected = model_question
    episode = spec.get("episode")
    if episode is not None:
        from mini_a3 import INTRO_BY_EPISODE
        if state.active_episode != episode:
            raise RuntimeError("Classifier item does not match the active episode")
        prefix = INTRO_BY_EPISODE[episode] + " "
        if not model_question.startswith(prefix):
            raise RuntimeError("Item definition has no matching episode introduction")
        expected = model_question[len(prefix):]
    if not isinstance(spoken_question, str) or _normalized(spoken_question) != _normalized(expected):
        raise RuntimeError("Controller question does not match the accepted item")
    return spec, model_question


def _validated_result(result, item_id, initial, clarifications):
    """Keep Python evidence validation/scoring authoritative at the boundary."""
    if (
        not isinstance(result, dict) or result.get("item_id") != item_id
        or result.get("code") not in ("YES", "NO", "UNCLEAR")
        or result.get("error_category")
    ):
        raise ValueError("Invalid shared classifier result")
    if result.get("decision_source") == "BARE_WHOLE_ITEM":
        bare = re.fullmatch(r"\s*(yes|no)\s*[.!]?\s*", initial, re.IGNORECASE)
        if clarifications or bare is None or result["code"] != bare.group(1).upper() or result.get("assessment") is not None:
            raise ValueError("Invalid whole-item shortcut")
        return False, False
    combined = "\n".join([initial] + [turn["response"] for turn in clarifications])
    assessment = validate_assessment_v25(result.get("assessment"), item_id, combined)
    if derive_item_v25(assessment)[0] != result["code"]:
        raise ValueError("Classifier result disagrees with Python scoring")
    return assessment["off_topic"], assessment["safety_flag"]


class SharedInterviewAdapterV25:
    """Participant I/O around the unchanged extractor and follow-up planner."""

    def __init__(self, classifier, include_a3g=False):
        if not callable(getattr(classifier, "classify_response", None)):
            raise TypeError("classifier must provide classify_response()")
        self.classifier = classifier
        self.include_a3g = include_a3g

    def supports(self, item_id):
        return item_id in BINARY_ITEMS or (self.include_a3g and item_id in A3G_ITEMS)

    def ask_item(self, state, item_id, exact_question, answer_provider, display):
        if not self.supports(item_id):
            raise ValueError("Item is not supported by the shared binary adapter")
        record = state.records[item_id]
        if record.asked or record.code != "NOT ASKED":
            raise RuntimeError(item_id + " was already asked or coded")
        spec, model_question = _questions(state, item_id, exact_question)
        session = {
            "item_id": item_id, "time_anchor": spec["time_anchor"],
            "spoken_question": exact_question, "model_question": model_question,
            "initial_response": None, "clarifications": [], "results": [],
            "final_code": None, "status": "IN_PROGRESS", "stop_reason": None,
        }
        if not hasattr(state, "criteria_sessions"):
            state.criteria_sessions = {}
        state.criteria_sessions[item_id] = session
        continuation = getattr(state, "_manual_safety_continuation", None)

        def clarification_limit():
            if continuation is None:
                return MAX_CLARIFICATIONS
            return continuation.clarification_limit(state, item_id)

        def ask(question, kind):
            display(question)
            record.asked = True
            attempt = 1 + sum(
                event["event"] == "participant_response" and event.get("item_id") == item_id
                for event in state.events
            )
            state.log("interviewer_utterance", item_id=item_id,
                      attempt=attempt, kind=kind, text=question)
            return str(answer_provider("Response: ")), attempt

        def participant(raw, attempt, code, source):
            state.log("participant_response", item_id=item_id, attempt=attempt,
                      text=raw, interpreted_code=code, classification_source=source)

        def finish(code, reason, bare=False):
            record.code = code
            record.code_source = (
                "UNRESOLVED" if code == "UNCLEAR"
                else "PARTICIPANT" if bare else "LLM_CLASSIFIED"
            )
            if code == "UNCLEAR" and "UNCLEAR_RESPONSE" not in record.flags:
                record.flags.append("UNCLEAR_RESPONSE")
                state.log("flag", item_id=item_id, flag="UNCLEAR_RESPONSE")
            session.update(final_code=code, status="COMPLETED" if code != "UNCLEAR" else "UNRESOLVED", stop_reason=reason)
            return code

        def technical(raw, attempt, error=None):
            session.update(status="TECHNICAL_PAUSED", stop_reason="CLASSIFIER_UNAVAILABLE")
            guard = getattr(state, "_safety_guard", None)
            pending = getattr(state, "_pending_a3g_safety", {}).get(item_id)
            if pending:
                session.update(status="SAFETY_PAUSED", stop_reason="KNOWN_CURRENT_CONCERN_WITH_EXTRACTION_FAILURE")
                guard.pause_current(state, item_id, raw, pending["context"], pending["check"])
            from mini_response_safety_v25 import refusal_category, ResponseSafetyCheckerV25
            category = refusal_category(error) if error is not None else None
            if category:
                session.update(status="MODEL_REVIEW_PAUSED", stop_reason=category)
                (guard or ResponseSafetyCheckerV25(None)).pause_refusal(
                    state, item_id, raw, {"attempt": attempt}, category)
            state._technical_pause(item_id, attempt, raw)

        initial, attempt = ask(exact_question, "question")
        if not initial.strip():
            participant(initial, attempt, "UNCLEAR", "PARTICIPANT")
            initial, attempt = ask(RETRY_PREFIX + " " + exact_question, "retry")
            if not initial.strip():
                participant(initial, attempt, "UNCLEAR", "PARTICIPANT")
                session["initial_response"] = initial
                return finish("UNCLEAR", "EMPTY_RESPONSE")
        session["initial_response"] = initial
        raw = initial
        off_topic_retried = False
        while True:
            history = session["clarifications"]
            try:
                result = self.classifier.classify_response(
                    item_id, model_question, initial,
                    clarifications=deepcopy(history), plan_followup=item_id not in A3G_ITEMS,
                )
                off_topic, safety = _validated_result(result, item_id, initial, history)
                session["results"].append(deepcopy(result))
                if result.get("plan_status") == "FAILED":
                    raise ValueError("Shared follow-up planning failed")
                if item_id not in A3G_ITEMS and result["code"] == "UNCLEAR" and not (off_topic or safety):
                    status = result.get("plan_status")
                    if len(history) < clarification_limit() and status not in ("PROPOSED_FOR_REVIEW", "SKIPPED_NO_TARGET"):
                        raise ValueError("Missing shared follow-up decision")
                    if status == "PROPOSED_FOR_REVIEW" and (
                        not isinstance(result.get("follow_up"), str) or not result["follow_up"].strip()
                    ):
                        raise ValueError("Missing validated follow-up question")
            except Exception as exc:
                # Never save provider exception messages, or turn a failure into UNCLEAR.
                if isinstance(exc, V25OutputError):
                    session["error"] = {
                        "category": exc.category, "path": exc.path,
                        "calls": exc.calls, "retries": exc.retries,
                        "diagnostics": deepcopy(exc.diagnostics),
                    }
                technical(raw, attempt, exc)

            code = result["code"]
            bare = result.get("decision_source") == "BARE_WHOLE_ITEM"
            participant(raw, attempt, code, "PARTICIPANT" if bare else "LLM")
            state.log("llm_classification", item_id=item_id, attempt=attempt,
                      model_name=state._model_name, code=code, off_topic=off_topic,
                      safety_flag=safety, decision_source=result.get("decision_source"),
                      result=deepcopy(result))
            if item_id in A3G_ITEMS:
                finish(code, "A3G_PYTHON_REVIEW_RULE", bare=bare)
                if safety:
                    from mini_response_safety_v25 import ResponseSafetyCheckerV25
                    if getattr(state, "_safety_guard", None) is None:
                        state._safety_guard = ResponseSafetyCheckerV25(None)
                    if not hasattr(state, "_pending_a3g_safety"):
                        state._pending_a3g_safety = {}
                    state._pending_a3g_safety.setdefault(item_id, dict(
                        raw=raw, context={"attempt": attempt}, check=result))
                return code
            if safety:
                prior_review = continuation.reviewed_history_flag(state, item_id, raw) if continuation and history else None
                if prior_review is None:
                    session.update(final_code=code, status="SAFETY_PAUSED", stop_reason="SAFETY_FLAG")
                    state._safety_pause(item_id, code)
                # The normal pause never returns. A supervised HUMAN may clear
                # it; then use the same evidence criteria to decide whether the
                # item is answered or still needs its original question.
                if continuation is not None:
                    result = continuation.clinical_result_after_clearance(state, item_id, result, prior_review)
                    code = result["code"]
                    session["results"][-1] = deepcopy(result)
                    session.update(final_code=None, status="IN_PROGRESS", stop_reason=None)
            # A return to the full A1a question gives the participant a fresh
            # opportunity to answer it. Mixed-dialogue scoring can remain
            # unresolved because the earlier safety disclosure is still present.
            previous = session["results"][-2] if len(session["results"]) > 1 else {}
            if (item_id == "A1a" and continuation is not None and code == "UNCLEAR"
                    and previous.get("human_safety_cleared")
                    and previous.get("plan_source") == "PYTHON_RETURN_TO_ORIGINAL_QUESTION"
                    and history and history[-1]["question"] == exact_question):
                try:
                    fresh = self.classifier.classify_response(
                        item_id, model_question, raw, plan_followup=False)
                    fresh_off_topic, fresh_safety = _validated_result(fresh, item_id, raw, [])
                except Exception as exc:
                    technical(raw, attempt, exc)
                session["results"][-1]["returned_question_assessment"] = deepcopy(fresh)
                state.log("returned_question_classification", item_id=item_id,
                          attempt=attempt, code=fresh["code"], safety_flag=fresh_safety)
                if fresh_safety:
                    state._safety_pause(item_id, fresh["code"])
                elif fresh["code"] == "NO" and not fresh_off_topic:
                    return finish("NO", "DENIED_ON_RETURN_TO_ORIGINAL_QUESTION",
                                  bare=fresh.get("decision_source") == "BARE_WHOLE_ITEM")
            if code != "UNCLEAR":
                return finish(code, "DECIDED", bare=bare)
            if off_topic:
                if "OFF_TOPIC_RESPONSE" not in record.flags:
                    record.flags.append("OFF_TOPIC_RESPONSE")
                    state.log("flag", item_id=item_id, flag="OFF_TOPIC_RESPONSE")
                if off_topic_retried or len(history) >= clarification_limit():
                    return finish("UNCLEAR", "OFF_TOPIC_AFTER_RETRY")
                question = RETRY_PREFIX + " " + exact_question
                kind = "retry"
                off_topic_retried = True
            elif len(history) >= clarification_limit():
                return finish("UNCLEAR", "CLARIFICATION_LIMIT")
            elif result["plan_status"] == "SKIPPED_NO_TARGET":
                return finish("UNCLEAR", "NO_FOLLOWUP_TARGET")
            else:
                question, kind = result["follow_up"], "clarification"
            raw, attempt = ask(question, kind)
            if not raw.strip():
                participant(raw, attempt, "UNCLEAR", "PARTICIPANT")
                return finish("UNCLEAR", "EMPTY_CLARIFICATION")
            history.append({"question": question, "response": raw})
