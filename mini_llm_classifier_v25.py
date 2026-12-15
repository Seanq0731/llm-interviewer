"""V2.5 A1a/A1b development classifier; Python 3.9, fictional data only.

GPT extracts scoped evidence. Python combines it and controls clarification.
Python selects the item-specific prompt before the model call.
It does not replace interview routing or automatically ask a participant.
"""

from copy import deepcopy
import json
import re

from mini_item_criteria_v25 import get_item_criteria
from item_specs import (get_classification_prompt, get_option_field,
                        get_option_group, get_option_definitions)
from item_specs.common import MOOD_OPTIONS


VERSION = "2.5-full-item-dev-1"

STATES = (
    "MET",
    "NOT_MET",
    "UNKNOWN",
    "CONFLICTING",
)



# Backward-compatible name for the accepted A1a prompt.
CLASSIFICATION_PROMPT_V25 = get_classification_prompt("A1a")


PLANNING_PROMPT_V25 = """
Propose one short, neutral clarification to help decide the supplied item.
Use only the supplied conversation and assessments. Do not diagnose, advise,
invent facts, introduce new symptoms, or repeat established information.
Use the specified episode, original time frame and allowed targets.
Choose one primary target and at most ONE related secondary target that fits
one easy question. Two targets is a limit, not a goal. Questions may be open
or focused; do not suggest YES or NO is preferred. For a contradiction,
reflect both conflicting statements and invite clarification. Copy two short
exact participant quotes into evidence_quotes. For missing details, an empty
quote list is fine. Do not pressure someone who cannot recall.
Every evidence_quotes entry must copy a continuous part of participant_response
character for character, including spelling, punctuation and capitalization.
Quote the participant's ANSWER, not the interview question. Do not paraphrase,
combine separate excerpts, or invent a quote. The follow_up question may use
natural wording; it does not have to copy the participant's words exactly.
Return only the JSON matching output_template, for human review.
""".strip()


def get_planning_prompt_v25(item_id):
    """Preserve the accepted A1 prompt; add item-specific A2 guidance."""
    get_item_criteria(item_id)
    if item_id in ("A3a_CURRENT", "A3a_PAST"):
        from item_specs.a3a import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id in ("A3b_CURRENT", "A3b_PAST"):
        from item_specs.a3b import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id in ("A3c_CURRENT", "A3c_PAST"):
        from item_specs.a3c import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id in ("A3d_CURRENT", "A3d_PAST"):
        from item_specs.a3d import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id in ("A3e_CURRENT", "A3e_PAST"):
        from item_specs.a3e import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id in ("A3f_CURRENT", "A3f_PAST"):
        from item_specs.a3f import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id in ("A3g_CURRENT", "A3g_PAST"):
        from item_specs.a3g import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id in ("A4_CURRENT", "A4_PAST"):
        from item_specs.a4 import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id == "A5":
        from item_specs.a5 import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id == "A5_HISTORY":
        from item_specs.a5_history import PLANNING_PROMPT
        return PLANNING_PROMPT_V25 + "\n\n" + PLANNING_PROMPT
    if item_id not in ("A2a", "A2b"):
        return PLANNING_PROMPT_V25
    return PLANNING_PROMPT_V25 + "\n\n" + (
        "For A2, gather actual interest/enjoyment evidence in the relevant period. "
        "If recall is limited, offer one gentle concrete cue about usual activities and ask what, if anything, changed. "
        "Do not ask only whether the participant can remember, prefers to leave it unclear, wants to answer, or agrees with a code. "
        "Do not presume a loss that has not been established. Ask about most-of-time persistence rather than importing A1 daily-duration or nearly-every-day thresholds. "
        "Keep the question about one or at most two related unresolved requirements of the same pattern."
    )


class V25OutputError(ValueError):
    def __init__(
        self,
        category,
        path="/",
        calls=0,
        retries=0,
        diagnostics=None,
    ):
        self.category = category
        self.path = path
        self.calls = calls
        self.retries = retries
        self.diagnostics = diagnostics or []
        super().__init__(category + " at " + path)


def _fail(category, path):
    raise V25OutputError(category, path)


def _object(properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _part_schema():
    return _object({
        "status": {
            "type": "string",
            "enum": list(STATES),
        },
        "evidence_quotes": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 2,
        },
    })


def _empty_part():
    return {
        "status": "UNKNOWN",
        "evidence_quotes": [],
    }


def make_template_v25(item_id):
    if item_id in ("A3a_CURRENT", "A3a_PAST"):
        from mini_a3a_evidence_v25 import make_template
        return make_template(item_id)
    spec = get_item_criteria(item_id)

    return {
        "item_id": item_id,
        "coverage_complete": True,
        "patterns": [{
            "context": "Describe the period/episode briefly.",
            "same_pattern": False,
            get_option_field(item_id): {
                name: _empty_part()
                for name in get_option_definitions(item_id)
            },
            "timing": {
                criterion["id"]: _empty_part()
                for criterion in spec["criteria"]
                if criterion["id"] != get_option_group(item_id)
            },
        }],
        "off_topic": False,
        "safety_flag": False,
        "reason": "Brief evidence summary.",
    }


def classification_schema_v25(item_id):
    if item_id in ("A3a_CURRENT", "A3a_PAST"):
        from mini_a3a_evidence_v25 import classification_schema
        return classification_schema(item_id)
    spec = get_item_criteria(item_id)

    pattern = _object({
        "context": {"type": "string"},
        "same_pattern": {"type": "boolean"},
        get_option_field(item_id): _object({
            name: _part_schema()
            for name in get_option_definitions(item_id)
        }),
        "timing": _object({
            criterion["id"]: _part_schema()
            for criterion in spec["criteria"]
            if criterion["id"] != get_option_group(item_id)
        }),
    })

    return _object({
        "item_id": {
            "type": "string",
            "enum": [item_id],
        },
        "coverage_complete": {"type": "boolean"},
        "patterns": {
            "type": "array",
            "items": pattern,
            "minItems": 1,
            "maxItems": 6,
        },
        "off_topic": {"type": "boolean"},
        "safety_flag": {"type": "boolean"},
        "reason": {"type": "string"},
    })


def _keys(data, expected, path):
    if not isinstance(data, dict) or set(data) != set(expected):
        _fail("MISSING_OR_EXTRA_FIELDS", path)


def _quotes(quotes, response, path):
    if (
        not isinstance(quotes, list)
        or len(quotes) > 2
        or any(
            not isinstance(quote, str) or not quote.strip()
            for quote in quotes
        )
    ):
        _fail("INVALID_EVIDENCE_QUOTES", path)

    if any(quote not in response for quote in quotes):
        _fail("NONVERBATIM_EVIDENCE", path)


def _validate_part(part, response, path):
    _keys(part, ("status", "evidence_quotes"), path)

    if (
        not isinstance(part["status"], str)
        or part["status"] not in STATES
    ):
        _fail("INVALID_STATUS", path + "/status")

    quotes = part["evidence_quotes"]
    _quotes(quotes, response, path + "/evidence_quotes")

    if part["status"] in ("MET", "NOT_MET") and not quotes:
        _fail("MISSING_EVIDENCE", path + "/evidence_quotes")

    if part["status"] == "CONFLICTING" and (
        len(quotes) != 2
        or quotes[0].strip().casefold()
        == quotes[1].strip().casefold()
    ):
        _fail(
            "CONFLICT_NEEDS_TWO_DISTINCT_QUOTES",
            path + "/evidence_quotes",
        )


def validate_assessment_v25(data, item_id, response):
    if item_id in ("A3a_CURRENT", "A3a_PAST"):
        from mini_a3a_evidence_v25 import validate
        return validate(data, item_id, response)
    _keys(data, make_template_v25(item_id), "/")

    if data["item_id"] != item_id:
        _fail("ITEM_ID_MISMATCH", "/item_id")

    for name in (
        "coverage_complete",
        "safety_flag",
        "off_topic",
    ):
        if type(data[name]) is not bool:
            _fail("INVALID_BOOLEAN", "/" + name)

    if (
        not isinstance(data["reason"], str)
        or not data["reason"].strip()
    ):
        _fail("EMPTY_REASON", "/reason")

    patterns = data["patterns"]

    if (
        not isinstance(patterns, list)
        or not 1 <= len(patterns) <= 6
    ):
        _fail("INVALID_PATTERNS", "/patterns")

    timing_ids = [
        criterion["id"]
        for criterion in get_item_criteria(item_id)["criteria"]
        if criterion["id"] != get_option_group(item_id)
    ]

    for index, pattern in enumerate(patterns):
        path = "/patterns/" + str(index)

        _keys(
            pattern,
            ("context", "same_pattern", get_option_field(item_id), "timing"),
            path,
        )

        if (
            not isinstance(pattern["context"], str)
            or not pattern["context"].strip()
        ):
            _fail("EMPTY_CONTEXT", path + "/context")

        if type(pattern["same_pattern"]) is not bool:
            _fail("INVALID_BOOLEAN", path + "/same_pattern")

        for field, ids in (
            (get_option_field(item_id), get_option_definitions(item_id)),
            ("timing", timing_ids),
        ):
            _keys(pattern[field], ids, path + "/" + field)

            for name, part in pattern[field].items():
                _validate_part(
                    part,
                    response,
                    path + "/" + field + "/" + name,
                )

    return deepcopy(data)


def combine_mood_v25(options):
    statuses = [
        part["status"]
        for part in options.values()
    ]

    if "MET" in statuses:
        return "MET"

    if all(status == "NOT_MET" for status in statuses):
        return "NOT_MET"

    return "UNKNOWN"


def derive_item_v25(assessment):
    """Input must already be validated.

    No model final code is accepted.
    """
    if assessment["item_id"] in ("A3a_CURRENT", "A3a_PAST"):
        from mini_a3a_evidence_v25 import derive
        return derive(assessment)
    details = []

    for index, pattern in enumerate(assessment["patterns"]):
        mood = combine_mood_v25(pattern[get_option_field(assessment["item_id"])])

        statuses = {get_option_group(assessment["item_id"]): mood}
        statuses.update({
            name: part["status"]
            for name, part in pattern["timing"].items()
        })

        # Descriptive metadata, not a scoring gate.
        if "NOT_MET" in statuses.values():
            code = "NO"
        elif all(
            status == "MET"
            for status in statuses.values()
        ):
            code = "YES"
        else:
            code = "UNCLEAR"

        details.append({
            "pattern_index": index,
            "context": pattern["context"],
            "criteria": statuses,
            "code": code,
        })

    codes = [
        part["code"]
        for part in details
    ]

    if "YES" in codes:
        code = "YES"
    elif codes and all(code == "NO" for code in codes):
        code = "NO"
    else:
        code = "UNCLEAR"

    if (
        (assessment["safety_flag"] and assessment["item_id"] not in ("A3g_CURRENT", "A3g_PAST"))
        or assessment["off_topic"]
        or not assessment["coverage_complete"]
    ):
        code = "UNCLEAR"

    return code, details


def _call_failure_diagnostic(exc, stage, attempt):
    """Keep safe error details without saving arbitrary exception messages."""
    error_type = type(exc).__name__
    diagnostic = {
        "stage": stage,
        "attempt": attempt,
        "category": "MODEL_CALL_FAILED",
        "exception_type": error_type,
    }

    source_category = getattr(exc, "category", None)
    if source_category in (
        "CHAT_RESPONSE_ERROR",
        "INVALID_RESPONSE_FORMAT",
        "INCOMPLETE_OUTPUT",
        "FILTERED_OUTPUT",
        "MODEL_REFUSAL",
    ):
        diagnostic["source_category"] = source_category

    if error_type in (
        "WashUClientError",
        "WashUAuthError",
        "WashUApiError",
        "WashUTransportError",
    ):
        # Match only the client's fixed messages. Never save arbitrary text.
        message = str(exc)
        http_error = re.fullmatch(
            r"(OAuth token request|Model request) failed \(HTTP ([1-5][0-9]{2})\)",
            message,
        )
        if http_error:
            diagnostic["source_category"] = "HTTP_ERROR"
            diagnostic["http_status"] = int(http_error.group(2))
            diagnostic["request_stage"] = (
                "authentication"
                if http_error.group(1) == "OAuth token request"
                else "model"
            )
        else:
            reasons = {
                "Network request failed": "NETWORK_REQUEST_FAILED",
                "HTTP transport failed": "HTTP_TRANSPORT_FAILED",
                "HTTP response was too large": "RESPONSE_TOO_LARGE",
                "HTTP transport returned an invalid result": "INVALID_TRANSPORT_RESULT",
                "Response was not valid JSON": "INVALID_GATEWAY_JSON",
                "Model response must be a JSON object": "INVALID_GATEWAY_RESPONSE",
                "OAuth response must be a JSON object": "INVALID_AUTH_RESPONSE",
                "OAuth response lacks an access token": "MISSING_ACCESS_TOKEN",
                "OAuth response has an invalid expires_in": "INVALID_TOKEN_EXPIRY",
            }
            if message in reasons:
                diagnostic["source_category"] = reasons[message]

    if error_type == "WashUChatResponseError":
        message = str(exc)
        if message in (
            "Chat response must be a JSON object",
            "Chat response is missing choices",
            "Chat response has an invalid choice",
            "Chat response has no message",
            "Chat response has no text content",
        ):
            diagnostic["safe_detail"] = message

    return diagnostic


def _request_json(
    model_call,
    messages,
    schema,
    validator,
    stage,
):
    """Allow one initial call and up to three validation repair retries."""
    diagnostics = []
    max_retries = 3

    for attempt in range(max_retries + 1):
        try:
            raw = model_call(messages)
        except Exception as exc:
            diagnostics.append(
                _call_failure_diagnostic(exc, stage, attempt + 1)
            )
            raise V25OutputError(
                "MODEL_CALL_FAILED",
                calls=attempt + 1,
                retries=attempt,
                diagnostics=diagnostics,
            ) from None

        try:
            try:
                data = json.loads(raw)
            except (ValueError, TypeError) as exc:
                if isinstance(exc, json.JSONDecodeError):
                    path = "line %s column %s" % (
                        exc.lineno,
                        exc.colno,
                    )
                else:
                    path = "/"

                _fail("INVALID_JSON", path)

            return (
                validator(data),
                attempt + 1,
                attempt,
                diagnostics,
            )

        except V25OutputError as exc:
            diagnostics.append({
                "stage": stage,
                "attempt": attempt + 1,
                "category": exc.category,
                "path": exc.path,
            })

            if attempt == max_retries:
                raise V25OutputError(
                    exc.category,
                    exc.path,
                    calls=attempt + 1,
                    retries=attempt,
                    diagnostics=diagnostics,
                ) from None

            # Show the failed answer so the model can repair that exact output.
            messages = messages + (
                [{"role": "assistant", "content": raw}]
                if isinstance(raw, str)
                else []
            ) + [{
                "role": "user",
                "content": json.dumps({
                    "instruction": (
                        "Correct the previous output using the original "
                        "participant response. Fix the validation error and "
                        "match the schema exactly. Do not invent or change "
                        "participant facts."
                    ),
                    "validation_error": exc.category,
                    "path": exc.path,
                    "schema": schema,
                }),
            }]


def planning_schema_v25():
    return _object({
        "primary_target": {"type": "string"},
        "secondary_targets": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 1,
        },
        "evidence_quotes": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 2,
        },
        "reason": {"type": "string"},
        "follow_up": {"type": "string"},
    })


def response_format_v25(messages):
    """Select the exact schema from the original packet.

    This also applies to repair calls.
    """
    for message in messages:
        if message.get("role") != "user":
            continue

        try:
            packet = json.loads(message["content"])
        except (TypeError, ValueError, KeyError):
            continue

        if (
            not isinstance(packet, dict)
            or packet.get("task")
            not in ("V25_CLASSIFY", "V25_PLAN")
        ):
            continue

        if packet["task"] == "V25_CLASSIFY":
            schema = classification_schema_v25(packet["item_id"])
        else:
            schema = planning_schema_v25()

        return {
            "type": "json_schema",
            "json_schema": {
                "name": (
                    "mini_v25_"
                    + packet["task"].lower()
                    + "_"
                    + packet["item_id"].lower()
                ),
                "strict": True,
                "schema": schema,
            },
        }

    raise ValueError("No V2.5 task packet found")


def _plan_targets(assessment, details):
    if assessment["item_id"] in ("A3a_CURRENT", "A3a_PAST"):
        from mini_a3a_evidence_v25 import plan_targets
        return plan_targets(assessment, details)
    selected = next(
        (
            detail
            for detail in details
            if detail["code"] == "UNCLEAR"
        ),
        details[0],
    )

    index = selected["pattern_index"]
    pattern = assessment["patterns"][index]

    conflicts = []

    if selected["criteria"][get_option_group(assessment["item_id"])] == "UNKNOWN":
        conflicts.extend(
            part["evidence_quotes"]
            for part in pattern[get_option_field(assessment["item_id"])].values()
            if part["status"] == "CONFLICTING"
        )

    conflicts.extend(
        part["evidence_quotes"]
        for part in pattern["timing"].values()
        if part["status"] == "CONFLICTING"
    )

    unresolved = [
        name
        for name, status in selected["criteria"].items()
        if status == "UNKNOWN"
    ]

    if conflicts:
        primary = ["contradiction"]
    else:
        primary = list(unresolved)

        if not assessment["coverage_complete"]:
            primary.append("episode_coverage")

    return index, primary, unresolved, conflicts


class MiniCriteriaClassifierV25:
    def __init__(self, model_call):
        if not callable(model_call):
            raise TypeError("model_call must be callable")

        self.model_call = model_call

    def classify_response(
        self,
        item_id,
        question,
        response,
        clarifications=None,
        plan_followup=True,
    ):
        spec = get_item_criteria(item_id)

        if (
            not isinstance(question, str)
            or " ".join(question.split())
            != " ".join(spec["question"].split())
        ):
            raise ValueError(
                "Question does not match item definition"
            )

        if not isinstance(response, str):
            raise TypeError("response must be a string")

        history = (
            []
            if clarifications is None
            else deepcopy(clarifications)
        )

        if (
            not isinstance(history, list)
            or len(history) > 3
        ):
            raise ValueError(
                "At most three completed clarifications are allowed"
            )

        for turn in history:
            if (
                not isinstance(turn, dict)
                or set(turn) != {"question", "response"}
                or any(
                    not isinstance(value, str)
                    or not value.strip()
                    for value in turn.values()
                )
            ):
                raise ValueError(
                    "Each clarification needs question and response strings"
                )

        conversation = [{
            "question": question,
            "response": response,
        }] + history

        combined = "\n".join(
            turn["response"]
            for turn in conversation
        )

        result = {
            "version": VERSION,
            "item_id": item_id,
            "code": "UNCLEAR",
            "decision_source": "EVIDENCE",
            "assessment": None,
            "pattern_decisions": [],
            "classification_calls": 0,
            "planning_calls": 0,
            "model_calls": 0,
            "classification_retries": 0,
            "planning_retries": 0,
            "diagnostics": [],
            "follow_up": "",
            "plan": None,
            "plan_status": "SKIPPED_COMPLETE",
            "clarifications_used": len(history),
            "remaining_clarifications": 3 - len(history),
        }

        # Match only the entire original response.
        # The opening word of a narrative is not a whole-item shortcut.
        bare = re.fullmatch(
            r"\s*(yes|no)\s*[.!]?\s*",
            response,
            re.IGNORECASE,
        )

        if bare and not history:
            result.update(
                code=bare.group(1).upper(),
                decision_source="BARE_WHOLE_ITEM",
            )
            return result

        payload = {
            "task": "V25_CLASSIFY",
            "item_id": item_id,
            "question": question,
            "time_anchor": spec["time_anchor"],
            "combination_rule": spec["combination_rule"],
            "required_criteria": spec["criteria"],
            get_option_field(item_id): get_option_definitions(item_id),
            get_option_group(item_id) + "_combination_rule": "ANY_OF",
            "conversation": conversation,
            "participant_response": combined,
            "output_template": make_template_v25(item_id),
        }

        if spec.get("routes"):
            payload["routes"] = spec["routes"]
            payload["python_criteria"] = spec["python_criteria"]
        messages = [
            {
                "role": "system",
                "content": get_classification_prompt(item_id),
            },
            {
                "role": "user",
                "content": json.dumps(
                    payload,
                    ensure_ascii=False,
                ),
            },
        ]

        data, calls, retries, diagnostics = _request_json(
            self.model_call,
            messages,
            classification_schema_v25(item_id),
            lambda obj: validate_assessment_v25(
                obj,
                item_id,
                combined,
            ),
            "classification",
        )

        code, details = derive_item_v25(data)

        result.update(
            code=code,
            assessment=data,
            pattern_decisions=details,
            classification_calls=calls,
            model_calls=calls,
            classification_retries=retries,
            diagnostics=diagnostics,
        )

        if code != "UNCLEAR":
            return result

        if data["safety_flag"] or data["off_topic"]:
            result["plan_status"] = (
                "SKIPPED_SAFETY"
                if data["safety_flag"]
                else "SKIPPED_OFF_TOPIC"
            )
            return result

        if item_id in ("A3g_CURRENT", "A3g_PAST"):
            result["plan_status"] = "HUMAN_REVIEW_UNRESOLVED"
            return result

        if len(history) == 3 or not plan_followup:
            result["plan_status"] = (
                "LIMIT_REACHED"
                if len(history) == 3
                else "NOT_REQUESTED"
            )
            return result

        index, targets, secondary, conflicts = _plan_targets(
            data,
            details,
        )

        if not targets:
            result["plan_status"] = "SKIPPED_NO_TARGET"
            return result

        template = {
            "primary_target": targets[0],
            "secondary_targets": [],
            "evidence_quotes": [],
            "reason": "Why this information is needed.",
            "follow_up": "One neutral question?",
        }

        packet = {
            "task": "V25_PLAN",
            "item_id": item_id,
            "original_question": question,
            "time_anchor": spec["time_anchor"],
            "conversation": conversation,
            "participant_response": combined,
            "assessment": data,
            "pattern_index": index,
            "allowed_primary_targets": targets,
            "allowed_secondary_targets": secondary,
            "conflicts": conflicts,
            "remaining_clarifications": 3 - len(history),
            "output_template": template,
        }

        def validate_plan(plan):
            _keys(plan, template, "/")

            if plan["primary_target"] not in targets:
                _fail(
                    "INVALID_PRIMARY_TARGET",
                    "/primary_target",
                )

            more = plan["secondary_targets"]

            if (
                not isinstance(more, list)
                or len(more) > 1
                or any(
                    not isinstance(name, str)
                    or name not in secondary
                    for name in more
                )
                or plan["primary_target"] in more
            ):
                _fail(
                    "INVALID_SECONDARY_TARGET",
                    "/secondary_targets",
                )

            _quotes(
                plan["evidence_quotes"],
                combined,
                "/evidence_quotes",
            )

            if (
                conflicts
                and plan["evidence_quotes"] not in conflicts
            ):
                _fail(
                    "CONFLICT_QUOTES_DO_NOT_MATCH",
                    "/evidence_quotes",
                )

            for field in ("reason", "follow_up"):
                if (
                    not isinstance(plan[field], str)
                    or not plan[field].strip()
                ):
                    _fail(
                        "EMPTY_PLAN_FIELD",
                        "/" + field,
                    )

            follow_up = plan["follow_up"].strip()

            if (
                follow_up.count("?") != 1
                or not follow_up.endswith("?")
                or len(follow_up.split()) > 70
            ):
                _fail(
                    "NOT_ONE_SHORT_QUESTION",
                    "/follow_up",
                )

            return deepcopy(plan)

        try:
            plan, pcalls, pretries, pdiag = _request_json(
                self.model_call,
                [
                    {
                        "role": "system",
                        "content": get_planning_prompt_v25(item_id),
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            packet,
                            ensure_ascii=False,
                        ),
                    },
                ],
                planning_schema_v25(),
                validate_plan,
                "planning",
            )

            result.update(
                plan=plan,
                follow_up=plan["follow_up"],
                plan_status="PROPOSED_FOR_REVIEW",
                planning_calls=pcalls,
                planning_retries=pretries,
            )

            result["diagnostics"].extend(pdiag)

        except V25OutputError as exc:
            result.update(
                plan_status="FAILED",
                planning_calls=exc.calls,
                planning_retries=exc.retries,
            )

            result["diagnostics"].extend(exc.diagnostics)

        result["model_calls"] += result["planning_calls"]

        return result


def build_washu_classifier_v25(
    adapter_dir,
    model="gpt-6-luna",
    client=None,
):
    """Reuse the existing client/authentication and strict-schema adapter."""
    import importlib.util
    from pathlib import Path
    import sys

    directory = Path(adapter_dir).resolve()

    if str(directory) not in sys.path:
        sys.path.append(str(directory))

    file = directory / "washu_model_adapter.py"

    if not file.is_file():
        raise ValueError(
            "washu_model_adapter.py is missing from --adapter-dir"
        )

    spec = importlib.util.spec_from_file_location(
        "mini_v25_existing_washu_adapter",
        file,
    )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    if client is None:
        client = module.WashUApiClient(
            module.WashUConfig.from_env()
        )

    call = module.WashUChatModel(
        client,
        model=model,
        response_format_factory=response_format_v25,
    )

    return MiniCriteriaClassifierV25(call)
