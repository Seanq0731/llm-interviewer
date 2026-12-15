"""A5: MINI recurrence interval question.

A5 is asked only when A5_HISTORY determines it is applicable.

[MINI] YES/NO are recorded when the question is asked.
[MINI] Only A5=YES establishes recurrent YES.
[PROTOTYPE] A5=N/A is assigned without asking the question.

Python 3.9 compatible.
Development prototype only.
"""

from mini_common import InterviewState

from mini_a5_history import (
    DIAGNOSTIC_BOX_PENDING,
    _count_completed_episodes
)


# [MINI] Exact A5 question.
A5_QUESTION = (
    "In between 2 episodes of depression, did you ever "
    "have an interval of at least 2 months, without any "
    "significant depression or any significant loss of interest?"
)


def run_a5_item(
    state,
    answer_provider=input,
    display=print
):
    """Ask A5 if applicable and continue to the Diagnostic Box."""

    if not isinstance(state, InterviewState):
        raise RuntimeError("A5 requires InterviewState")

    if state.next_item != "A5":
        raise RuntimeError(
            "A5 cannot run out of order, if N/A, or twice"
        )

    count = _count_completed_episodes(state)

    history = state.records.get("A5_HISTORY")
    record = state.records.get("A5")

    # ========================================================
    # VERIFY A5_HISTORY
    # ========================================================

    if (
        history is None
        or not history.asked
        or history.code not in ("YES", "NO", "UNSURE", "UNCLEAR")
        or record is None
        or record.asked
        or record.code != "NOT ASKED"
    ):
        raise RuntimeError(
            "A5_HISTORY must determine A5 applicability first"
        )

    # One explored episode + history NO -> A5=N/A.
    if count == 1 and history.code == "NO":
        raise RuntimeError(
            "A5 should be N/A for one episode + history NO"
        )

    if getattr(state, "episodes_explored", None) != count:
        raise RuntimeError(
            "A5 history episode count has changed"
        )

    # ========================================================
    # ASK A5
    # ========================================================

    code = state.ask_yes_no(
        "A5",
        A5_QUESTION,
        answer_provider,
        display
    )

    # ========================================================
    # RECURRENCE
    # ========================================================

    # Only a confirmed A5 YES sets the recurrent indicator.
    # UNCLEAR never counts as YES.
    state.recurrent_yes = (code == "YES")

    # ========================================================
    # ROUTE TO DIAGNOSTIC BOX
    # ========================================================

    state.route(
        "A5",
        code,
        DIAGNOSTIC_BOX_PENDING,
        recurrent_yes=state.recurrent_yes,
        episodes_explored=count
    )

    return {
        "item_id": "A5",
        "code": code,
        "recurrent_yes": state.recurrent_yes,
        "next_item": DIAGNOSTIC_BOX_PENDING,
    }