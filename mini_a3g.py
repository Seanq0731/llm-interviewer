"""MINI A3g: suicide-related symptom with human-only safety disposition.

[MINI] One symptom code per episode. Read both sentences verbatim.
[MINI] Fear of dying alone does not count; coding interpretation is not
       automated here. Only pre-coded YES/NO/UNCLEAR input is accepted.
[PROTOTYPE] CURRENT YES pauses for a human safety check.
[PROTOTYPE SAFETY FALLBACK] Unresolved CURRENT UNCLEAR also pauses for
       human review, without counting it as a YES symptom.
[PROTOTYPE] PAST YES is flagged but does not pause.

IMPORTANT: resolve_a3g_human_disposition() may only be called by an
independently authenticated and authorized HUMAN-review workflow. A
reviewer_id string is audit metadata, NOT authentication. Never expose
this function as a participant- or LLM-controlled action.
"""

from mini_common import InterviewState

A3G_QUESTION = (
    "Did you repeatedly think about death, or have any thoughts of killing "
    "yourself, or have any intent or plan to kill yourself? "
    "Did you attempt suicide?"
)

A3G_RESUME_BRIDGE = "Thanks. Let's pick up where we left off."
A3G_CURRENT_REVIEW_FLAG = "HUMAN_SAFETY_REVIEW_A3G_CURRENT"
A3G_PAST_REVIEW_FLAG = "HUMAN_SAFETY_REVIEW_A3G_PAST"

SAFETY_PAUSED = "SAFETY_PAUSED_CURRENT"
SAFETY_ESCALATED_EXIT = "EXIT_SAFETY_ESCALATED"


def _add_review_flag(state, record, item_key, flag, episode):
    """Record a review flag once; do not make an additional symptom."""

    if flag not in record.flags:
        record.flags.append(flag)

        state.log(
            "flag",
            item_id=item_key,
            flag=flag,
            episode=episode
        )

    module_flag = "A3G_{}_SAFETY_REVIEW".format(episode)

    if module_flag not in state.module_flags:
        state.module_flags.append(module_flag)


# ============================================================
# PART 1: ASK A3g
# ============================================================

def run_a3g_item(state, answer_provider=input, display=print):
    """Ask A3g and route to A4 or a HUMAN-only safety pause."""

    if not isinstance(state, InterviewState):
        raise RuntimeError("A3g requires an InterviewState")

    episode = state.active_episode

    if (
        episode not in ("CURRENT", "PAST")
        or episode not in state.episode_order
    ):
        raise RuntimeError("A3g requires a selected episode")

    item_key = "A3g_{}".format(episode)

    if state.next_item != item_key:
        raise RuntimeError("A3g cannot run out of order or twice")

    # [MINI] Finish CURRENT A3/A4 before PAST.
    if (
        episode == "PAST"
        and "CURRENT" in state.episode_order
        and state.episode_status["CURRENT"] != "COMPLETE"
    ):
        raise RuntimeError(
            "Finish CURRENT A3/A4 before PAST A3g"
        )

    # A3f must already have been completed in this episode.
    previous = state.records.get("A3f_{}".format(episode))

    if (
        state.episode_status.get(episode) != "IN_PROGRESS"
        or previous is None
        or not previous.asked
        or previous.code not in ("YES", "NO", "UNCLEAR")
    ):
        raise RuntimeError("A3f must be completed before A3g")

    # Never overwrite an existing response.
    record = state.records.get(item_key)

    if (
        record is None
        or record.asked
        or record.code != "NOT ASKED"
    ):
        raise RuntimeError("A3g record missing or already answered")

    safety = getattr(state, "a3g_current_safety", None)

    if not isinstance(safety, dict):
        raise RuntimeError("A3g safety state is missing")

    if episode == "CURRENT":
        if safety.get("status") != "NOT_REACHED":
            raise RuntimeError("CURRENT A3g safety already processed")

    else:
        if safety.get("status") not in (
            "NOT_REACHED",
            "NOT_REQUIRED",
            "CLEARED"
        ):
            raise RuntimeError("A3g safety state is invalid")

    # ========================================================
    # ASK THE ONE COMBINED A3g ITEM
    # ========================================================

    # [MINI] Read BOTH printed sentences as one question.
    # No separately scored sentence subitems and no extra probe.
    #
    # [MINI] Fear of dying alone does not count.
    # Natural-language interpretation will be handled separately.
    code = state.ask_yes_no(
        item_key,
        A3G_QUESTION,
        answer_provider,
        display
    )

    # Only a confirmed YES counts as the symptom.
    confirmed_symptom = (code == "YES")

    # [PROTOTYPE SAFETY FALLBACK]
    # Unresolved UNCLEAR also requires human review.
    # It is NOT automatically coded YES.
    safety_review = code in ("YES", "UNCLEAR")

    must_pause = (
        episode == "CURRENT"
        and safety_review
    )

    # ========================================================
    # CURRENT EPISODE
    # ========================================================

    if episode == "CURRENT":

        if must_pause:

            _add_review_flag(
                state,
                record,
                item_key,
                A3G_CURRENT_REVIEW_FLAG,
                episode
            )

            # Record a PENDING human check.
            # The interviewer does not supply a disposition.
            state.a3g_current_safety = {
                "status": "PENDING",
                "disposition": None,
                "reviewer_id": None,
                "trigger_code": code
            }

            next_item = SAFETY_PAUSED

        else:

            # A3g = NO: no human check required by this rule.
            state.a3g_current_safety["status"] = "NOT_REQUIRED"
            next_item = "A4_CURRENT"

    # ========================================================
    # PAST EPISODE
    # ========================================================

    else:

        if safety_review:

            # [PROTOTYPE] Flag PAST YES for human review.
            # Also flag unresolved PAST UNCLEAR conservatively.
            # Neither response pauses the PAST episode.
            _add_review_flag(
                state,
                record,
                item_key,
                A3G_PAST_REVIEW_FLAG,
                episode
            )

        next_item = "A4_PAST"

    # ========================================================
    # LOG ROUTING
    # ========================================================

    state.route(
        item_key,
        code,
        next_item,
        episode=episode,
        counts_as_A3g_symptom=confirmed_symptom,
        human_review_required=safety_review,
        safety_pause_required=must_pause
    )

    return {
        "item_id": item_key,
        "episode": episode,
        "code": code,
        "counts_as_A3g_symptom": confirmed_symptom,
        "human_review_required": safety_review,
        "safety_pause_required": must_pause,
        "next_item": next_item
    }


# ============================================================
# PART 2: EXTERNAL HUMAN SAFETY DISPOSITION
# ============================================================

def resolve_a3g_human_disposition(
    state,
    disposition,
    reviewer_id,
    display=print
):
    """Apply a disposition supplied by a trusted external HUMAN system.

    This function is NOT a participant interview question.

    The answer_provider/LLM MUST NOT supply disposition or reviewer_id.

    IMPORTANT:
    reviewer_id is an audit label, not authentication.
    The separate human-facing application must enforce authorization.
    """

    if not isinstance(state, InterviewState):
        raise RuntimeError(
            "Human disposition requires InterviewState"
        )

    if disposition not in ("CLEARED", "ESCALATED"):
        raise ValueError(
            "Human disposition must be CLEARED or ESCALATED"
        )

    if (
        not isinstance(reviewer_id, str)
        or not reviewer_id.strip()
    ):
        raise ValueError(
            "A human reviewer audit ID is required"
        )

    safety = getattr(state, "a3g_current_safety", None)
    record = state.records.get("A3g_CURRENT")

    # Only a pending CURRENT A3g can receive a disposition.
    if (
        not isinstance(safety, dict)
        or safety.get("status") != "PENDING"
        or state.next_item != SAFETY_PAUSED
        or state.active_episode != "CURRENT"
        or record is None
        or not record.asked
        or record.code not in ("YES", "UNCLEAR")
    ):
        raise RuntimeError(
            "No pending CURRENT A3g safety check"
        )

    # ========================================================
    # VERIFY LATER ITEMS WERE NOT ASKED
    # ========================================================

    future_items = (
        "A4_CURRENT",
        "A5_HISTORY",
        "A5",
        "A6a"
    ) + tuple(
        "{}_PAST".format(item)
        for item in (
            "A3a", "A3b", "A3c", "A3d",
            "A3e", "A3f", "A3g", "A4"
        )
    )

    for key in future_items:

        future = state.records.get(key)

        if (
            future is None
            or future.asked
            or future.code != "NOT ASKED"
        ):
            raise RuntimeError(
                "Cannot dispose: a post-A3g item was already asked"
            )

    # ========================================================
    # RECORD HUMAN-ONLY ACTION
    # ========================================================

    safety["status"] = disposition
    safety["disposition"] = disposition
    safety["reviewer_id"] = reviewer_id

    state.log(
        "human_safety_disposition",
        item_id="A3g_CURRENT",
        episode="CURRENT",
        disposition=disposition,
        reviewer_id=reviewer_id
    )

    # ========================================================
    # HUMAN CLEARED
    # ========================================================

    if disposition == "CLEARED":

        # [PROTOTYPE] Exactly one resume sentence.
        # Do NOT repeat A3g or any earlier question.
        display(A3G_RESUME_BRIDGE)

        state.log(
            "interviewer_utterance",
            item_id="A3g_CURRENT",
            attempt=1,
            kind="safety_resume_bridge",
            text=A3G_RESUME_BRIDGE,
            episode="CURRENT"
        )

        # Resume at A4 of the SAME episode.
        # A4 is not implemented yet, so it remains NOT ASKED.
        state.next_item = "A4_CURRENT"

    # ========================================================
    # HUMAN ESCALATED
    # ========================================================

    else:

        # End the interview.
        # All checked later records remain NOT ASKED.
        state.next_item = SAFETY_ESCALATED_EXIT

        state.episode_status["CURRENT"] = "TERMINATED_SAFETY"

        if state.episode_status.get("PAST") == "QUEUED":
            state.episode_status["PAST"] = "NOT_ASSESSED"

        if (
            "SAFETY_ESCALATED_INTERVIEW_ENDED"
            not in state.module_flags
        ):
            state.module_flags.append(
                "SAFETY_ESCALATED_INTERVIEW_ENDED"
            )

    return {
        "item_id": "A3g_CURRENT",
        "disposition": disposition,
        "next_item": state.next_item
    }