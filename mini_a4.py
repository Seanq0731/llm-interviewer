"""MINI A4: functioning/distress question, once for each assessed episode.

[MINI] A4 is not an early-exit screen. One combined YES/NO code.
[PROTOTYPE] A CURRENT A3g YES/UNCLEAR needs external human CLEARED
before A4. A PAST A3g YES requires a review flag but no pause.
[STAGE 1] A provisionally queued PAST episode is held for verification;
CURRENT -> PAST automatic handoff is intentionally deferred.
"""

from mini_common import InterviewState

A4_QUESTION = (
    "Did these symptoms cause significant distress or problems at home, "
    "at work, at school, socially, in your relationships, or in some other "
    "important way, and are they a change from your previous functioning?"
)

PAST_EPISODE_PENDING = "PAST_EPISODE_PENDING"


def run_a4_item(state, answer_provider=input, display=print):
    """Ask A4 in the active episode, then close that episode."""

    if not isinstance(state, InterviewState):
        raise RuntimeError("A4 requires an InterviewState")

    episode = state.active_episode

    if (
        episode not in ("CURRENT", "PAST")
        or episode not in state.episode_order
    ):
        raise RuntimeError("A4 requires a selected episode")

    item_key = "A4_{}".format(episode)

    if state.next_item != item_key:
        raise RuntimeError("A4 cannot run out of order or twice")

    if (
        episode == "PAST"
        and "CURRENT" in state.episode_order
        and state.episode_status.get("CURRENT") != "COMPLETE"
    ):
        raise RuntimeError("CURRENT A4 must finish before PAST A4")

    # A3g must have been asked in the SAME episode.
    previous = state.records.get("A3g_{}".format(episode))

    if (
        state.episode_status.get(episode) != "IN_PROGRESS"
        or previous is None
        or not previous.asked
        or previous.code not in ("YES", "NO", "UNCLEAR")
    ):
        raise RuntimeError("A3g must be completed before A4")

    record = state.records.get(item_key)

    if (
        record is None
        or record.asked
        or record.code != "NOT ASKED"
    ):
        raise RuntimeError("A4 record missing or already answered")

    # ========================================================
    # [PROTOTYPE] CURRENT A3g HUMAN SAFETY GATE
    # ========================================================

    if episode == "CURRENT":

        safety = getattr(state, "a3g_current_safety", None)

        if not isinstance(safety, dict):
            raise RuntimeError("Missing CURRENT A3g safety state")

        if previous.code == "NO":

            if safety.get("status") != "NOT_REQUIRED":
                raise RuntimeError(
                    "Inconsistent A3g NO safety state"
                )

        else:

            # CURRENT A3g YES or unresolved UNCLEAR:
            # human clearance is mandatory before A4.

            if (
                safety.get("status") != "CLEARED"
                or safety.get("disposition") != "CLEARED"
            ):
                raise RuntimeError(
                    "A4 blocked until HUMAN clearance"
                )

    # ========================================================
    # [MINI] ASK A4
    # ========================================================

    # One question; no separate probe.
    # Shared helper retries an unclear response once.
    code = state.ask_yes_no(
        item_key,
        A4_QUESTION,
        answer_provider,
        display
    )

    # A4 YES and NO both finish this episode.
    # A4 is NOT an extra symptom in the 5-of-9 count.
    state.episode_status[episode] = "COMPLETE"

    # ========================================================
    # DETERMINE NEXT STEP
    # ========================================================

    if (
        episode == "CURRENT"
        and "PAST" in state.episode_order
        and state.episode_status.get("PAST") == "QUEUED"
    ):

        # [STAGE 1] A queued PAST candidate is NOT proof
        # of a distinct past episode.
        #
        # Hold here. The next implementation stage will
        # establish the episode's applicability and either:
        # - begin A3a_PAST; or
        # - leave PAST items NOT ASKED and proceed.

        next_item = PAST_EPISODE_PENDING

    else:

        # Last assessed episode is finished.
        # A5_HISTORY is not implemented yet.

        next_item = "A5_HISTORY"

    state.route(
        item_key,
        code,
        next_item,
        episode=episode,
        a4_impairment_confirmed=(code == "YES"),
        episode_completed=True
    )

    return {
        "item_id": item_key,
        "episode": episode,
        "code": code,
        "a4_impairment_confirmed": (code == "YES"),
        "episode_completed": True,
        "next_item": next_item,
    }