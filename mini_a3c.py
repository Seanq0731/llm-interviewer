"""MINI A3c: slowing or restlessness.

[MINI] Read the entire two-sentence question.
[PROTOTYPE] A3c has ONE response code per episode.

If either part is YES, the single A3c code is YES.
No separate sentence-level codes are created.

Called by mini_a3.py.
Python 3.9 compatible.
Development prototype only.
"""

from mini_common import InterviewState


# [MINI] Exact A3c question, including BOTH sentences.
A3C_QUESTION = (
    "Did you talk or move more slowly than normal or "
    "were you fidgety, restless or having trouble sitting "
    "still almost every day? Did anyone notice this?"
)


def run_a3c_item(
    state,
    answer_provider=input,
    display=print
):
    """Ask A3c as one item, then continue to A3d."""

    if not isinstance(state, InterviewState):
        raise RuntimeError("A3c requires InterviewState")

    episode = state.active_episode

    if (
        episode not in ("CURRENT", "PAST")
        or episode not in state.episode_order
    ):
        raise RuntimeError(
            "A3c requires a selected episode"
        )

    item_id = "A3c_{}".format(episode)

    if (
        state.next_item != item_id
        or state.episode_status.get(episode) != "IN_PROGRESS"
    ):
        raise RuntimeError(
            "A3c cannot run out of order"
        )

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
            "A3c was already answered or has no record"
        )

    # Ask both sentences as ONE item.
    # The manual/LLM answer adapter supplies one YES/NO code.
    code = state.ask_yes_no(
        item_id,
        A3C_QUESTION,
        answer_provider,
        display
    )

    # Never create a separate code for the second sentence.
    next_item = "A3d_{}".format(episode)

    state.route(
        item_id,
        code,
        next_item,
        episode=episode,
        counts_as_A3c_symptom=(code == "YES"),
        prototype_either_part_yes=True
    )

    return {
        "item_id": item_id,
        "episode": episode,
        "code": code,
        "counts_as_A3c_symptom": code == "YES",
        "next_item": next_item,
    }