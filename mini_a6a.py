"""A6a: lifetime count of depressive episodes, after the MDE criteria box.

MINI question and printed two-month reminder are read verbatim.
PROTOTYPE: A6a accepts a nonnegative integer or UNKNOWN, not YES/NO.
Preserve the reported count; flag inconsistencies with A5 without changing
A5 or A6a. The interview finishes after this item.

Python 3.9 compatible. For synthetic development testing only.
"""

import re

from mini_common import InterviewState, RETRY_PREFIX


A6A_QUESTION = "How many episodes of depression did you have in your lifetime?"
A6A_INTERVAL_REMINDER = (
    "Between each episode there must be at least 2 months without "
    "any significant depression."
)
A6A_SPOKEN = A6A_QUESTION + "\n" + A6A_INTERVAL_REMINDER

MODULE_A_COMPLETE = "END_MODULE_A"
EPISODE_COUNT_INCONSISTENT = "episode count inconsistent"

# These answers expressly mean the participant cannot give a number.
# Other free text is not automatically interpreted as a count by this
# deterministic prototype; the later LLM input adapter is a separate task.
UNKNOWN_ANSWERS = {
    "UNKNOWN", "UNSURE", "NOT SURE", "I'M NOT SURE", "I AM NOT SURE",
    "DON'T KNOW", "DO NOT KNOW", "I DON'T KNOW", "I DO NOT KNOW",
    "I DON'T REMEMBER", "I DO NOT REMEMBER", "DON'T REMEMBER",
    "I CAN'T REMEMBER", "I CANNOT REMEMBER", "CAN'T REMEMBER",
    "CANNOT REMEMBER", "I CAN'T GIVE A NUMBER",
    "I CANNOT GIVE A NUMBER", "I DON'T HAVE A NUMBER",
    "I CAN'T SAY", "I CANNOT SAY", "NO IDEA", "I HAVE NO IDEA",
}


def _classify_count(raw_response):
    """Return a count string, UNKNOWN, or None when clarification is needed.

    Keep a count's original digits (e.g., '02') without rewriting it as '2'.
    A negative value, fraction, or ambiguous text is not a valid count.
    """
    value = str(raw_response).strip()

    if re.fullmatch(r"[0-9]+", value):
        return value

    unknown = value.upper().replace("\u2019", "'").rstrip(".?! ")

    if unknown in UNKNOWN_ANSWERS:
        return "UNKNOWN"

    return None


def run_a6a_item(state, answer_provider=input, display=print, count_classifier=None):
    """Ask A6a, check A5/A6a consistency, and finish Module A.

    Only valid after run_diagnostic_box() has advanced the state to A6a.
    Neither the safety check nor PAST eligibility may be bypassed.
    """
    if not isinstance(state, InterviewState):
        raise RuntimeError("A6a requires InterviewState")

    if state.next_item != "A6a" or not hasattr(state, "diagnostic_box"):
        raise RuntimeError("A6a can run only after the diagnostic box")

    record = state.records.get("A6a")
    a5 = state.records.get("A5")

    if record is None or record.asked or record.code != "NOT ASKED":
        raise RuntimeError("A6a was already asked or was not initialized")

    if a5 is None or a5.code not in ("YES", "NO", "N/A", "UNCLEAR"):
        raise RuntimeError("A5 must be recorded before A6a")

    if any(
        state.episode_status.get(ep) not in ("COMPLETE", "NOT_ASSESSED")
        for ep in ("CURRENT", "PAST")
    ) or not any(
        state.episode_status.get(ep) == "COMPLETE"
        for ep in ("CURRENT", "PAST")
    ):
        raise RuntimeError("A6a requires at least one completed episode")

    # ========================================================
    # ASK A6a
    # ========================================================

    # An explicit inability to give a number is valid UNKNOWN.
    # Otherwise, allow ONE retry with the full original wording.
    unresolved_after_retry = False

    for attempt in (1, 2):

        spoken = (
            A6A_SPOKEN
            if attempt == 1
            else RETRY_PREFIX + " " + A6A_SPOKEN
        )

        display(spoken)
        record.asked = True

        state.log(
            "interviewer_utterance",
            item_id="A6a",
            attempt=attempt,
            kind="question" if attempt == 1 else "retry",
            text=spoken,
        )

        raw = answer_provider(
            "Response: " if count_classifier is not None
            else "Response (number or UNKNOWN): "
        )
        parsed = _classify_count(raw)
        count_interpretation = None
        if parsed is None and str(raw).strip() and count_classifier is not None:
            try:
                from mini_a6a_count_classifier_v25 import interpret_a6a_response
                count_interpretation = interpret_a6a_response(count_classifier, str(raw))
            except Exception as error:
                continuation = getattr(state, "_manual_safety_continuation", None)
                if continuation is not None:
                    continuation.classifier_blocked(state, "A6a", str(raw), error)
                state._technical_pause("A6a", attempt, raw)
                raise
            parsed = count_interpretation.code

        state.log(
            "participant_response",
            item_id="A6a",
            attempt=attempt,
            text=raw,
            interpreted_code=(
                parsed if parsed is not None else "UNCODABLE"
            ),
        )

        if count_interpretation is not None:
            state.log(
                "llm_classification", item_id="A6a", attempt=attempt,
                model_name=(getattr(count_classifier, "model_name", None)
                            or getattr(state, "_model_name", None)),
                code=parsed, off_topic=count_interpretation.off_topic,
                safety_flag=count_interpretation.safety_flag,
                model_calls=count_interpretation.model_calls,
                classification_retries=count_interpretation.classification_retries,
            )
            if count_interpretation.off_topic:
                record.flags.append("OFF_TOPIC_RESPONSE")
                state.log("flag", item_id="A6a", flag="OFF_TOPIC_RESPONSE")
            if count_interpretation.safety_flag:
                state._safety_pause("A6a", parsed if parsed is not None else "UNKNOWN")

        if parsed is not None:
            break

        if attempt == 2:
            unresolved_after_retry = True
            parsed = "UNKNOWN"

    # ========================================================
    # RECORD A6a
    # ========================================================

    record.code = parsed
    record.code_source = (
        "UNRESOLVED" if unresolved_after_retry
        else "LLM_CLASSIFIED" if count_interpretation is not None
        else "PARTICIPANT"
    )

    if unresolved_after_retry:
        # Item-specific rule: store UNKNOWN, not the generic UNCLEAR.
        # Preserve the unsuccessful retry for review.
        record.flags.append("UNCLEAR_RESPONSE")
        state.log(
            "flag",
            item_id="A6a",
            flag="UNCLEAR_RESPONSE",
        )

    # ========================================================
    # A5 / A6a CONSISTENCY CHECK
    # ========================================================

    inconsistent = False

    if record.code != "UNKNOWN":

        count = int(record.code)

        inconsistent = (
            (a5.code in ("N/A", "NO") and count >= 2)
            or (a5.code == "YES" and count <= 1)
        )

    if inconsistent:

        record.flags.append(EPISODE_COUNT_INCONSISTENT)

        if EPISODE_COUNT_INCONSISTENT not in state.module_flags:
            state.module_flags.append(EPISODE_COUNT_INCONSISTENT)

        state.log(
            "flag",
            item_id="A6a",
            flag=EPISODE_COUNT_INCONSISTENT,
            a5_code=a5.code,
            a6a_code=record.code,
        )

    # ========================================================
    # END MODULE A
    # ========================================================

    state.route(
        "A6a",
        record.code,
        MODULE_A_COMPLETE,
    )

    return {
        "item_id": "A6a",
        "code": record.code,
        "asked": True,
        "episode_count_inconsistent": inconsistent,
        "next_item": state.next_item,
    }
