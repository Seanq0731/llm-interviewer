"""A5_HISTORY: prototype question and A5 applicability gate.

Ask only after the final actually assessed A4.

A5_HISTORY remains in its approved location and never causes
automatic PAST backtracking.

If the participant previously denied a separate PAST episode but
reports another depressive period here, flag EPISODE_COUNT.

Python 3.9 compatible.
Development prototype only.
"""

from mini_common import InterviewState, RETRY_PREFIX
from mini_episode_consistency import episode_history_flags


# [PROTOTYPE] Exact A5_HISTORY question.
A5_HISTORY_QUESTION = (
    "Besides the time(s) we just talked about, were there "
    "any other periods of two weeks or more when you felt "
    "depressed or lost interest in most things?"
)

EPISODE_COUNT_UNCLEAR_FLAG = "episode count unclear"

DIAGNOSTIC_BOX_PENDING = "DIAGNOSTIC_BOX"


def _count_completed_episodes(state):
    """Count actually assessed A3/A4 episodes."""

    statuses = state.episode_status

    # All episode decisions must be resolved before A5_HISTORY.
    if any(
        statuses.get(ep) not in ("COMPLETE", "NOT_ASSESSED")
        for ep in ("CURRENT", "PAST")
    ):
        raise RuntimeError(
            "A5_HISTORY requires all episode decisions resolved"
        )

    count = sum(
        statuses[ep] == "COMPLETE"
        for ep in ("CURRENT", "PAST")
    )

    if count not in (1, 2):
        raise RuntimeError(
            "A5_HISTORY requires one or two completed episodes"
        )

    # Verify that each assessed episode actually completed A4.
    for ep in ("CURRENT", "PAST"):

        if statuses[ep] == "COMPLETE":

            a4 = state.records.get("A4_" + ep)

            if (
                a4 is None
                or not a4.asked
                or a4.code not in ("YES", "NO", "UNCLEAR")
            ):
                raise RuntimeError(
                    "Episode must complete A4 before A5_HISTORY"
                )

    return count


def run_a5_history_item(
    state,
    answer_provider=input,
    display=print, history_classifier=None
):
    """Ask A5_HISTORY and determine whether A5 applies."""

    if not isinstance(state, InterviewState):
        raise RuntimeError(
            "A5_HISTORY requires InterviewState"
        )

    if state.next_item != "A5_HISTORY":
        raise RuntimeError(
            "A5_HISTORY cannot run out of order or twice"
        )

    count = _count_completed_episodes(state)

    record = state.records.get("A5_HISTORY")
    a5 = state.records.get("A5")

    if (
        record is None
        or record.asked
        or record.code != "NOT ASKED"
        or a5 is None
        or a5.asked
        or a5.code != "NOT ASKED"
    ):
        raise RuntimeError(
            "A5_HISTORY or A5 was already administered"
        )

    # ========================================================
    # ASK A5_HISTORY
    # ========================================================

    # UNSURE is a valid answer.
    # Only uncodable answers receive a retry.

    for attempt in (1, 2):

        spoken = (
            A5_HISTORY_QUESTION
            if attempt == 1
            else RETRY_PREFIX + " " + A5_HISTORY_QUESTION
        )

        display(spoken)

        record.asked = True

        state.log(
            "interviewer_utterance",
            item_id="A5_HISTORY",
            attempt=attempt,
            kind="question" if attempt == 1 else "retry",
            text=spoken
        )

        raw_response = answer_provider(
            "Response: " if history_classifier is not None
            else "Response (YES/NO/UNSURE): "
        )

        normalized = str(raw_response).strip().upper()
        history_interpretation = None

        if normalized in ("YES", "NO", "UNSURE"):
            code = normalized
        elif history_classifier is not None and normalized:
            try:
                from mini_a5_history_interpreter_v25 import interpret_history_response
                history_interpretation = interpret_history_response(
                    history_classifier, str(raw_response)
                )
            except Exception as error:
                continuation = getattr(state, "_manual_safety_continuation", None)
                if continuation is not None:
                    continuation.classifier_blocked(state, "A5_HISTORY", str(raw_response), error)
                state._technical_pause("A5_HISTORY", attempt, raw_response)
                raise
            code = history_interpretation.code
        else:
            code = "UNCLEAR"

        state.log(
            "participant_response",
            item_id="A5_HISTORY",
            attempt=attempt,
            text=raw_response,
            interpreted_code=code
        )

        if history_interpretation is not None:
            state.log(
                "llm_classification", item_id="A5_HISTORY", attempt=attempt,
                model_name=(getattr(history_classifier, "model_name", None)
                            or getattr(state, "_model_name", None)),
                code=code, shared_code=history_interpretation.shared_code,
                off_topic=history_interpretation.off_topic,
                safety_flag=history_interpretation.safety_flag,
            )
            if history_interpretation.off_topic:
                record.flags.append("OFF_TOPIC_RESPONSE")
                state.log("flag", item_id="A5_HISTORY", flag="OFF_TOPIC_RESPONSE")
            if history_interpretation.safety_flag:
                state._safety_pause("A5_HISTORY", history_interpretation.shared_code)
                continuation = getattr(state, "_manual_safety_continuation", None)
                if continuation is not None:
                    from mini_a5_history_interpreter_v25 import history_interpretation_from_result
                    result = continuation.clinical_result_after_clearance(state, "A5_HISTORY", history_interpretation.result)
                    history_interpretation = history_interpretation_from_result(result, str(raw_response))
                    code = history_interpretation.code

        if code != "UNCLEAR":
            break

    # ========================================================
    # STORE RESPONSE
    # ========================================================

    record.code = code

    record.code_source = (
        "UNRESOLVED"
        if code == "UNCLEAR"
        else "LLM_CLASSIFIED" if history_interpretation is not None
        else "PARTICIPANT"
    )

    if code == "UNCLEAR":

        record.flags.append("UNCLEAR_RESPONSE")

        state.log(
            "flag",
            item_id="A5_HISTORY",
            flag="UNCLEAR_RESPONSE"
        )

    # ========================================================
    # EPISODE UNCERTAINTY
    # ========================================================

    if code in ("UNSURE", "UNCLEAR"):

        if EPISODE_COUNT_UNCLEAR_FLAG not in state.module_flags:

            state.module_flags.append(
                EPISODE_COUNT_UNCLEAR_FLAG
            )

            state.log(
                "flag",
                item_id="A5_HISTORY",
                flag=EPISODE_COUNT_UNCLEAR_FLAG
            )

    # ========================================================
    # CHECK CONTRADICTION WITH PAST CLARIFICATION
    # ========================================================

    # Lab-approved rule:
    #
    # PAST_CLARIFICATION = NO
    # PAST = NOT_ASSESSED
    # A5_HISTORY = YES
    #
    # -> Flag EPISODE_COUNT.
    #
    # Do not reopen PAST questions.

    clarification = state.records.get(
        "PAST_CLARIFICATION"
    )

    clarification_code = (
        clarification.code
        if clarification is not None and clarification.asked
        else None
    )

    for flag in episode_history_flags(
        clarification_code,
        state.episode_status["PAST"],
        code
    ):

        if flag not in state.module_flags:

            state.module_flags.append(flag)

            state.log(
                "flag",
                item_id="A5_HISTORY",
                flag=flag
            )

    # ========================================================
    # DETERMINE A5 APPLICABILITY
    # ========================================================

    # Ask A5 when:
    # - Two episodes were explored.
    # - OR history is YES, UNSURE, or UNCLEAR.
    #
    # One episode + history NO -> A5 = N/A.

    ask_a5 = (
        count == 2
        or code in ("YES", "UNSURE", "UNCLEAR")
    )

    state.episodes_explored = count

    # Only A5 itself can establish recurrent YES.
    state.recurrent_yes = False

    if ask_a5:

        next_item = "A5"

    else:

        # N/A is not a participant-reported NO.
        a5.code = "N/A"
        a5.asked = False
        a5.code_source = "PROTOTYPE_APPLICABILITY"

        state.log(
            "applicability_code",
            item_id="A5",
            code="N/A",
            asked=False,
            reason="ONE_EPISODE_AND_NO_ADDITIONAL_HISTORY"
        )

        next_item = DIAGNOSTIC_BOX_PENDING

    # ========================================================
    # ROUTE
    # ========================================================

    state.route(
        "A5_HISTORY",
        code,
        next_item,
        episodes_explored=count,
        ask_a5=ask_a5
    )

    return {
        "item_id": "A5_HISTORY",
        "code": code,
        "episodes_explored": count,
        "a5_applicable": ask_a5,
        "a5_code": a5.code,
        "next_item": next_item,
    }
