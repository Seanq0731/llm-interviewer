"""A3a item: appetite and weight changes.

Java comparison:
This file acts like a MiniA3a class with an ask() method.

mini_a3.py controls which question runs and when.
This file only handles A3a.
"""

from mini_common import InterviewState


# [MINI] Both sentences form ONE question.
# If YES to either sentence, record ONE A3a = YES.
# Do not create separate appetite and weight codes.
A3A_QUESTION = (
    "Was your appetite decreased or increased nearly every day? "
    "Did your weight decrease or increase without trying intentionally "
    "(i.e., by ±5% of body weight or ±8 lb or ± 3.5 kg, "
    "for a 160 lb/70 kg person in a month)?"
)


def run_a3a_item(
    state,
    episode_intro,
    answer_provider=input,
    display=print
):
    """Ask A3a for the selected CURRENT or PAST episode."""

    # Make sure we received the correct shared state.
    if not isinstance(state, InterviewState):
        raise RuntimeError("A3a requires an InterviewState")

    episode = state.active_episode

    # We must already have selected an episode.
    if (
        episode not in ("CURRENT", "PAST")
        or episode not in state.episode_order
    ):
        raise RuntimeError("No valid episode selected")

    # Example: A3a_CURRENT or A3a_PAST
    item_key = "A3a_{}".format(episode)

    # Prevent running A3a out of order or twice.
    if state.next_item != item_key:
        raise RuntimeError("A3a cannot run out of order")

    if state.episode_status.get(episode) != "QUEUED":
        raise RuntimeError("A3a requires a queued episode")

    # [MINI] If CURRENT and PAST are both selected,
    # finish the current episode before beginning past.
    if (
        episode == "PAST"
        and "CURRENT" in state.episode_order
        and state.episode_status["CURRENT"] != "COMPLETE"
    ):
        raise RuntimeError("Finish CURRENT before PAST")

    record = state.records.get(item_key)

    if (
        record is None
        or record.code != "NOT ASKED"
        or record.asked
    ):
        raise RuntimeError("A3a already answered or missing")

    # Read the episode introduction once.
    display(episode_intro)

    state.log(
        "interviewer_utterance",
        item_id=item_key,
        attempt=0,
        kind="introduction",
        text=episode_intro,
        episode=episode
    )

    # Ask the entire two-sentence question.
    # The helper handles YES, NO, UNCLEAR, and one retry.
    code = state.ask_yes_no(
        item_key,
        A3A_QUESTION,
        answer_provider,
        display
    )

    # Mark that this episode's questions have begun.
    state.episode_status[episode] = "IN_PROGRESS"

    # Move to A3b within the same episode.
    next_item = "A3b_{}".format(episode)

    state.route(
        item_key,
        code,
        next_item,
        episode=episode,
        counts_as_A3a_symptom=(code == "YES"),
        either_part_yes_one_code=True
    )

    return {
        "item_id": item_key,
        "episode": episode,
        "code": code,
        "counts_as_A3a_symptom": (code == "YES"),
        "next_item": next_item
    }