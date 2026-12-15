"""MINI A3b: sleep change for one assessed episode.

Called by mini_a3.py.
The shared state handles retries, logging, and response codes.

Python 3.9 compatible.
Development prototype only.
"""

from mini_common import InterviewState


# [MINI] Exact A3b question.
A3B_QUESTION = (
    "Did you have trouble sleeping nearly every night "
    "(difficulty falling asleep, waking up in the middle "
    "of the night, early morning wakening or sleeping "
    "excessively)?"
)


def run_a3b_item(
    state,
    answer_provider=input,
    display=print
):
    """Ask A3b for the active episode, then continue to A3c."""

    if not isinstance(state, InterviewState):
        raise RuntimeError("A3b requires InterviewState")

    episode = state.active_episode

    if (
        episode not in ("CURRENT", "PAST")
        or episode not in state.episode_order
    ):
        raise RuntimeError(
            "A3b requires a selected episode"
        )

    item_id = "A3b_{}".format(episode)

    if (
        state.next_item != item_id
        or state.episode_status.get(episode) != "IN_PROGRESS"
    ):
        raise RuntimeError(
            "A3b cannot run out of order"
        )

    # CURRENT must finish before starting PAST.
    if (
        episode == "PAST"
        and "CURRENT" in state.episode_order
        and state.episode_status["CURRENT"] != "COMPLETE"
    ):
        raise RuntimeError(
            "CURRENT episode must finish before PAST"
        )

    record = state.records.get(item_id)

    if (
        record is None
        or record.asked
        or record.code != "NOT ASKED"
    ):
        raise RuntimeError(
            "A3b was already answered or has no record"
        )

    # Ask exactly once, with one retry if needed.
    code = state.ask_yes_no(
        item_id,
        A3B_QUESTION,
        answer_provider,
        display
    )

    # Continue within the same episode.
    next_item = "A3c_{}".format(episode)

    state.route(
        item_id,
        code,
        next_item,
        episode=episode,
        counts_as_A3b_symptom=(code == "YES")
    )

    return {
        "item_id": item_id,
        "episode": episode,
        "code": code,
        "counts_as_A3b_symptom": code == "YES",
        "next_item": next_item,
    }