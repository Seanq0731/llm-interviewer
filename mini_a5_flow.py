"""A5 section dispatcher; safe to call after completed A3/A4 blocks.

Run A5_HISTORY, then A5 if applicable. Stops at DIAGNOSTIC_BOX.
No diagnostic-box scoring, A6a, or human-safety action lives here.
"""

from mini_common import InterviewState
from mini_a5_history import run_a5_history_item
from mini_a5 import run_a5_item


def run_available_a5_items(
    state,
    answer_provider=input,
    display=print, history_classifier=None
):
    """Advance A5 without bypassing an earlier stop or safety pause."""

    if not isinstance(state, InterviewState):
        raise RuntimeError(
            "A5 section requires InterviewState"
        )

    results = []

    if state.next_item == "A5_HISTORY":

        results.append(
            run_a5_history_item(
                state,
                answer_provider,
                display, history_classifier=history_classifier
            )
        )

    if state.next_item == "A5":

        results.append(
            run_a5_item(
                state,
                answer_provider,
                display
            )
        )

    # Other states do not trigger an A5 question:
    #
    # SAFETY_PAUSED_CURRENT
    # EXIT_SAFETY_ESCALATED
    # PAST_EPISODE_PENDING
    # PENDING_REVIEW
    # EXIT_MODULE_A
    # DIAGNOSTIC_BOX

    return results