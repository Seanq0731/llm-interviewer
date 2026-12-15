"""MINI A3d: fatigue / lack of energy, one code per episode.

Java comparison: mini_a3.py acts as the controller; this is one item
handler. It never chooses the next episode or introduces extra probes.
"""

from mini_common import InterviewState

# [MINI] Exact A3d wording; no additional probe.
A3D_QUESTION = "Did you feel tired or without energy almost every day?"


def run_a3d_item(state, answer_provider=input, display=print):
    """Ask A3d after A3c and advance to A3e in the SAME episode."""

    if not isinstance(state, InterviewState):
        raise RuntimeError("A3d requires an InterviewState")

    episode = state.active_episode
    if episode not in ("CURRENT", "PAST") or episode not in state.episode_order:
        raise RuntimeError("A3d requires a selected episode")

    item_key = "A3d_{}".format(episode)
    if state.next_item != item_key:
        raise RuntimeError("A3d cannot run out of order or twice")

    # [MINI] CURRENT A3/A4 must finish before PAST starts.
    if (episode == "PAST" and "CURRENT" in state.episode_order
            and state.episode_status["CURRENT"] != "COMPLETE"):
        raise RuntimeError("Finish CURRENT A3/A4 before PAST A3d")

    # A3c must have been asked; UNCLEAR may proceed but is not YES.
    previous = state.records.get("A3c_{}".format(episode))
    if (state.episode_status.get(episode) != "IN_PROGRESS"
            or previous is None or not previous.asked
            or previous.code not in ("YES", "NO", "UNCLEAR")):
        raise RuntimeError("A3c must be completed before A3d")

    # Never overwrite an answer or silently create a new record.
    record = state.records.get(item_key)
    if record is None or record.asked or record.code != "NOT ASKED":
        raise RuntimeError("A3d record missing or already answered")

    # Shared helper asks once and retries once after an unclear reply.
    code = state.ask_yes_no(item_key, A3D_QUESTION, answer_provider, display)

    # YES, NO, and unresolved UNCLEAR all continue to A3e.
    # Only a confirmed YES counts toward the A3d symptom.
    next_item = "A3e_{}".format(episode)

    state.route(
        item_key, code, next_item,
        episode=episode,
        counts_as_A3d_symptom=(code == "YES")
    )

    return {
        "item_id": item_key,
        "episode": episode,
        "code": code,
        "counts_as_A3d_symptom": code == "YES",
        "next_item": next_item,
    }