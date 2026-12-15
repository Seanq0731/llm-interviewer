"""MINI A3f: concentration / thinking / decision-making difficulty.

Java analogy: MiniA3f.ask(state). The A3 controller handles item order.
One YES/NO/UNCLEAR code is stored for each applicable episode.
No separate probe; an unresolved answer gets the shared one-time retry.
"""

from mini_common import InterviewState

# [MINI] Exact wording: no additional probe for this item.
A3F_QUESTION = (
    "Did you have difficulty concentrating, thinking or making decisions "
    "almost every day?"
)


def run_a3f_item(state, answer_provider=input, display=print):
    """Ask A3f after A3e, then advance to A3g in the SAME episode."""

    if not isinstance(state, InterviewState):
        raise RuntimeError("A3f requires an InterviewState")

    episode = state.active_episode

    if episode not in ("CURRENT", "PAST") or episode not in state.episode_order:
        raise RuntimeError("A3f requires a selected episode")

    item_key = "A3f_{}".format(episode)

    if state.next_item != item_key:
        raise RuntimeError("A3f cannot run out of order or twice")

    # [MINI] CURRENT A3/A4 must finish before any PAST A3 item.
    if (
        episode == "PAST"
        and "CURRENT" in state.episode_order
        and state.episode_status["CURRENT"] != "COMPLETE"
    ):
        raise RuntimeError("Finish CURRENT A3/A4 before PAST A3f")

    # A3e must have been asked in the SAME episode before A3f.
    previous = state.records.get("A3e_{}".format(episode))

    if (
        state.episode_status.get(episode) != "IN_PROGRESS"
        or previous is None
        or not previous.asked
        or previous.code not in ("YES", "NO", "UNCLEAR")
    ):
        raise RuntimeError("A3e must be completed before A3f")

    # Never create an unplanned record or overwrite an existing response.
    record = state.records.get(item_key)

    if (
        record is None
        or record.asked
        or record.code != "NOT ASKED"
    ):
        raise RuntimeError("A3f record missing or already answered")

    # One item code. Shared helper retries UNCLEAR once.
    code = state.ask_yes_no(
        item_key,
        A3F_QUESTION,
        answer_provider,
        display
    )

    # YES and NO both continue to A3g. An unresolved UNCLEAR also
    # continues for routing, but NEVER counts as a confirmed YES.
    next_item = "A3g_{}".format(episode)

    state.route(
        item_key,
        code,
        next_item,
        episode=episode,
        counts_as_A3f_symptom=(code == "YES")
    )

    return {
        "item_id": item_key,
        "episode": episode,
        "code": code,
        "counts_as_A3f_symptom": (code == "YES"),
        "next_item": next_item,
    }