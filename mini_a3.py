"""MINI A3/A4 controller, including lab-approved PAST clarification.

CURRENT A3a-A4 -> PAST clarification -> PAST A3a-A4 (if applicable).

If A1b/A2b are both NO, assess PAST directly without clarification.
UNCLEAR uses YES-for-routing only; never convert to symptom YES.

CURRENT A3g human safety pause and all A3/A4 question modules
remain unchanged.

Python 3.9; development/test prototype only.
"""

from mini_common import InterviewState, ItemRecord

from mini_a3a import run_a3a_item, A3A_QUESTION
from mini_a3b import run_a3b_item
from mini_a3c import run_a3c_item
from mini_a3d import run_a3d_item
from mini_a3e import run_a3e_item
from mini_a3f import run_a3f_item
from mini_a3g import run_a3g_item
from mini_a4 import run_a4_item, PAST_EPISODE_PENDING

from mini_past_clarification import (
    PAST_CLARIFICATION_ID,
    run_past_clarification,
    needs_past_clarification,
)


CURRENT_INTRO = (
    "Think about the past two weeks. Over that two week period, "
    "when you felt depressed or uninterested:"
)

PAST_INTRO = (
    "Now think about the time in the past when this was at its worst. "
    "Over that two week period, when you felt depressed or uninterested:"
)

INTRO_BY_EPISODE = {
    "CURRENT": CURRENT_INTRO,
    "PAST": PAST_INTRO,
}

EPISODE_ITEM_IDS = (
    "A3a", "A3b", "A3c", "A3d",
    "A3e", "A3f", "A3g", "A4"
)

EPISODE_TYPES = ("CURRENT", "PAST")

IMPLEMENTED_A3_ITEMS = (
    "A3a", "A3b", "A3c", "A3d",
    "A3e", "A3f", "A3g"
)


def run_a3_selection(state, reported_absent_episodes=()):
    """Select CURRENT/PAST question blocks using A1/A2 codes.

    PAST eligibility is decided by the participant-facing clarification
    after CURRENT A4, not by a background-interview parameter.

    reported_absent_episodes is retained only for legacy synthetic tests.
    """

    if (
        not isinstance(state, InterviewState)
        or state.next_item != "A3_EPISODE_INSTRUCTIONS"
    ):
        raise RuntimeError(
            "A3 selection must follow CONTINUE screening"
        )

    absent = tuple(reported_absent_episodes)

    if (
        len(set(absent)) != len(absent)
        or any(
            episode not in EPISODE_TYPES
            for episode in absent
        )
    ):
        raise ValueError(
            "Invalid reported_absent_episodes"
        )

    # ========================================================
    # READ A1/A2 CODES
    # ========================================================

    codes = {
        key: state.records[key].code
        for key in ("A1a", "A1b", "A2a", "A2b")
    }

    if any(
        code not in ("YES", "NO", "UNCLEAR")
        for code in codes.values()
    ):
        raise RuntimeError(
            "Complete A1/A2 before A3 selection"
        )

    if codes["A1a"] == "NO" and codes["A1b"] != "NO":
        raise RuntimeError(
            "A1a NO requires A1b protocol-derived NO"
        )

    if codes["A2a"] == "NO" and codes["A2b"] != "NO":
        raise RuntimeError(
            "A2a NO requires A2b protocol-derived NO"
        )

    if codes["A1a"] == "NO" and codes["A2a"] == "NO":
        raise RuntimeError(
            "Both lifetime NOs must exit at screening"
        )

    # Keep UNCLEAR unchanged.
    for item_id in ("A1b", "A2b"):

        record = state.records[item_id]

        if (
            record.code == "UNCLEAR"
            and "UNCLEAR_RESPONSE" not in record.flags
        ):
            record.flags.append("UNCLEAR_RESPONSE")

            state.log(
                "flag",
                item_id=item_id,
                flag="UNCLEAR_RESPONSE"
            )

    a1b = codes["A1b"]
    a2b = codes["A2b"]

    # ========================================================
    # SELECT EPISODES
    # ========================================================

    if a1b == "YES" or a2b == "YES":

        planned_order = ["CURRENT", "PAST"]
        reason = "CURRENT_CONFIRMED_SCREEN"

    elif a1b == "UNCLEAR" or a2b == "UNCLEAR":

        # YES-for-routing only.
        planned_order = ["CURRENT", "PAST"]
        reason = "CURRENT_UNCLEAR_CONTINUE"

    else:

        planned_order = ["PAST"]
        reason = "PAST_ONLY"

    # The new clarification must not be bypassed by
    # externally supplying PAST absence.
    if "CURRENT" in planned_order and "PAST" in absent:
        raise ValueError(
            "Do not pre-skip PAST; ask PAST_CLARIFICATION after CURRENT A4"
        )

    selected_order = [
        episode
        for episode in planned_order
        if episode not in absent
    ]

    # ========================================================
    # INITIALIZE EPISODE RECORDS
    # ========================================================

    for episode in EPISODE_TYPES:

        for item_id in EPISODE_ITEM_IDS:

            key = "{}_{}".format(item_id, episode)

            state.records.setdefault(
                key,
                ItemRecord(key)
            )

            record = state.records[key]

            if record.asked or record.code != "NOT ASKED":
                raise RuntimeError(
                    "Cannot overwrite prior episode answers"
                )

    state.a3e_examples = {
        "CURRENT": None,
        "PAST": None
    }

    state.a3e_delusional_idea = {
        "CURRENT": "",
        "PAST": ""
    }

    state.a3g_current_safety = {
        "status": "NOT_REACHED",
        "disposition": None,
        "reviewer_id": None,
        "trigger_code": None,
    }

    for item_id in ("A5_HISTORY", "A5", "A6a"):

        state.records.setdefault(
            item_id,
            ItemRecord(item_id)
        )

    state.episode_order = list(selected_order)

    state.episode_status = {
        episode: (
            "QUEUED"
            if episode in selected_order
            else "NOT_ASSESSED"
        )
        for episode in EPISODE_TYPES
    }

    state.active_episode = (
        selected_order[0]
        if selected_order
        else None
    )

    # ========================================================
    # INITIAL PAST ELIGIBILITY STATUS
    # ========================================================

    if "PAST" not in selected_order:

        past_status = "ABSENT"
        past_source = "REPORTED_ABSENT_EPISODES"

    elif "CURRENT" not in selected_order:

        past_status = "PAST_ONLY_SELECTED"
        past_source = "MINI_PAST_ONLY_SELECTION"

    else:

        past_status = "UNKNOWN"
        past_source = None

    state.past_episode_eligibility = {
        "status": past_status,
        "evidence_source": past_source,
        "handoff_applied": past_status in (
            "ABSENT",
            "PAST_ONLY_SELECTED"
        ),
    }

    # ========================================================
    # ROUTE TO FIRST QUESTION
    # ========================================================

    if selected_order:

        state.next_item = "A3a_{}".format(
            state.active_episode
        )

    else:

        if "PENDING_REVIEW" not in state.module_flags:
            state.module_flags.append("PENDING_REVIEW")

        if (
            codes["A1a"] == "UNCLEAR"
            or codes["A2a"] == "UNCLEAR"
        ):
            reason = "ZERO_EPISODE_AFTER_UNCLEAR_SCREEN"

        else:
            reason = "NO_ASSESSABLE_EPISODE_REVIEW"

        state.next_item = "PENDING_REVIEW"

    result = {
        "decision": (
            "EPISODES_QUEUED"
            if selected_order
            else "PENDING_REVIEW"
        ),
        "reason": reason,
        "a1b_stored_code": a1b,
        "a2b_stored_code": a2b,
        "episode_order": list(selected_order),
        "episode_status": dict(state.episode_status),
        "active_episode": state.active_episode,
        "reported_absent_episodes": list(absent),
        "next_item": state.next_item,
        "introductions_pending": {
            episode: INTRO_BY_EPISODE[episode]
            for episode in selected_order
        },
        "module_flags": list(state.module_flags),
        "past_episode_eligibility": dict(
            state.past_episode_eligibility
        ),
    }

    state.log(
        "a3_episode_selection",
        **result
    )

    return result


def _verify_pending_past_boundary(state):
    """Ensure CURRENT finished and PAST has not started."""

    if (
        not isinstance(state, InterviewState)
        or state.next_item != PAST_EPISODE_PENDING
        or state.active_episode != "CURRENT"
        or state.episode_status.get("CURRENT") != "COMPLETE"
        or state.episode_status.get("PAST") != "QUEUED"
        or "PAST" not in state.episode_order
    ):
        raise RuntimeError(
            "No unresolved CURRENT-to-PAST handoff"
        )

    a4_current = state.records.get("A4_CURRENT")

    if (
        a4_current is None
        or not a4_current.asked
        or a4_current.code not in ("YES", "NO", "UNCLEAR")
    ):
        raise RuntimeError(
            "CURRENT A4 must be completed first"
        )

    # ========================================================
    # A3g SAFETY CHECK
    # ========================================================

    a3g_current = state.records["A3g_CURRENT"]
    safety = state.a3g_current_safety

    if a3g_current.code == "NO":

        safe = (
            safety.get("status") == "NOT_REQUIRED"
        )

    else:

        safe = (
            a3g_current.code in ("YES", "UNCLEAR")
            and safety.get("status") == "CLEARED"
            and safety.get("disposition") == "CLEARED"
        )

    if not safe:
        raise RuntimeError(
            "CURRENT A3g safety state blocks PAST"
        )

    # PAST must not already have answers.
    for item_id in EPISODE_ITEM_IDS:

        record = state.records[
            "{}_PAST".format(item_id)
        ]

        if record.asked or record.code != "NOT ASKED":
            raise RuntimeError(
                "PAST was already started"
            )

    # A5 must not start before PAST decision.
    for item_id in ("A5_HISTORY", "A5", "A6a"):

        record = state.records[item_id]

        if record.asked or record.code != "NOT ASKED":
            raise RuntimeError(
                "History already started before PAST"
            )


def _ask_and_route_past_clarification(
    state,
    answer_provider=input,
    display=print
):
    """Ask PAST clarification and apply the lab-approved route."""

    _verify_pending_past_boundary(state)

    if not needs_past_clarification(
        state.records["A1b"].code,
        state.records["A2b"].code
    ):
        raise RuntimeError(
            "PAST-only routing must not ask clarification"
        )

    record = state.records[PAST_CLARIFICATION_ID]

    if record.asked or record.code != "NOT ASKED":
        raise RuntimeError(
            "PAST clarification already administered"
        )

    # ========================================================
    # ASK THE NEW QUESTION
    # ========================================================

    answer = run_past_clarification(
        a1b_code=state.records["A1b"].code,
        a2b_code=state.records["A2b"].code,
        current_a4_completed=True,
        answer_provider=answer_provider,
        display=display,
        event_logger=state.log
    )

    code = answer["code"]

    record.code = code
    record.asked = True
    record.code_source = answer["code_source"]

    for flag in answer["flags"]:

        if flag not in record.flags:
            record.flags.append(flag)

        if flag not in state.module_flags:
            state.module_flags.append(flag)

        state.log(
            "flag",
            item_id=PAST_CLARIFICATION_ID,
            flag=flag
        )

    # ========================================================
    # APPLY RESPONSE
    # ========================================================

    if code == "NO":

        # Do not fabricate NO codes for skipped PAST items.
        state.episode_status["PAST"] = "NOT_ASSESSED"
        state.episode_order.remove("PAST")

        eligibility_status = "ABSENT"

    else:

        # YES / UNSURE / UNCLEAR all continue to PAST.
        state.active_episode = "PAST"

        eligibility_status = (
            "PRESENT"
            if code == "YES"
            else "UNCERTAIN"
        )

    state.past_episode_eligibility = {
        "status": eligibility_status,
        "evidence_source": "PAST_CLARIFICATION",
        "handoff_applied": True,
    }

    state.route(
        PAST_CLARIFICATION_ID,
        code,
        answer["next_item"],
        past_episode_status=state.episode_status["PAST"]
    )

    state.log(
        "past_episode_eligibility_resolved",
        clarification_code=code,
        eligibility_status=eligibility_status,
        next_item=state.next_item
    )

    return {
        "item_id": PAST_CLARIFICATION_ID,
        "code": code,
        "next_item": state.next_item,
        "flags": list(answer["flags"]),
    }


def run_a3_next_item(
    state,
    answer_provider=input,
    display=print
):
    """Run one A3 question for the active episode."""

    if not isinstance(state, InterviewState):
        raise RuntimeError(
            "A3 controller requires InterviewState"
        )

    episode = state.active_episode

    if (
        episode not in EPISODE_TYPES
        or episode not in state.episode_order
    ):
        raise RuntimeError(
            "A3 requires a selected episode"
        )

    item_id = state.next_item.split("_", 1)[0]

    if (
        item_id not in EPISODE_ITEM_IDS
        or state.next_item != "{}_{}".format(
            item_id,
            episode
        )
    ):
        raise RuntimeError(
            "A3 item does not match episode/order"
        )

    # CURRENT must finish before PAST.
    if (
        episode == "PAST"
        and "CURRENT" in state.episode_order
        and state.episode_status["CURRENT"] != "COMPLETE"
    ):
        raise RuntimeError(
            "CURRENT A3/A4 must finish before PAST"
        )

    # ========================================================
    # DISPATCH THE CORRECT QUESTION
    # ========================================================

    if item_id == "A3a":

        return run_a3a_item(
            state,
            INTRO_BY_EPISODE[episode],
            answer_provider,
            display
        )

    if item_id == "A3b":
        return run_a3b_item(
            state, answer_provider, display
        )

    if item_id == "A3c":
        return run_a3c_item(
            state, answer_provider, display
        )

    if item_id == "A3d":
        return run_a3d_item(
            state, answer_provider, display
        )

    if item_id == "A3e":
        return run_a3e_item(
            state, answer_provider, display
        )

    if item_id == "A3f":
        return run_a3f_item(
            state, answer_provider, display
        )

    if item_id == "A3g":
        return run_a3g_item(
            state, answer_provider, display
        )

    raise NotImplementedError(
        "{} is not an A3 item".format(item_id)
    )


def run_a4_next_item(
    state,
    answer_provider=input,
    display=print
):
    """Dispatch A4 to the existing A4 module."""

    return run_a4_item(
        state,
        answer_provider,
        display
    )


def run_available_a3_items(
    state,
    answer_provider=input,
    display=print
):
    """Run A3 items only; stop before A4."""

    if not isinstance(state, InterviewState):
        raise RuntimeError(
            "A3 controller requires InterviewState"
        )

    results = []

    while state.active_episode is not None:

        old_next = state.next_item
        item_id = old_next.split("_", 1)[0]

        if item_id not in IMPLEMENTED_A3_ITEMS:
            break

        result = run_a3_next_item(
            state,
            answer_provider,
            display
        )

        if state.next_item == old_next:
            raise RuntimeError(
                "A3 item did not advance"
            )

        results.append(result)

    return results


def run_available_module_a_items(
    state,
    answer_provider=input,
    display=print
):
    """Run A3/A4 and PAST clarification.

    After A4_CURRENT, the existing A4 module produces
    PAST_EPISODE_PENDING. This controller asks the clarification
    and then continues or skips PAST as appropriate.

    Safety pauses still stop the interview.
    """

    if not isinstance(state, InterviewState):
        raise RuntimeError(
            "A3/A4 controller requires InterviewState"
        )

    results = []

    while state.active_episode is not None:

        old_next = state.next_item

        # ====================================================
        # PAST CLARIFICATION
        # ====================================================

        if old_next == PAST_EPISODE_PENDING:

            result = _ask_and_route_past_clarification(
                state,
                answer_provider,
                display
            )

            results.append(result)
            continue

        item_id = old_next.split("_", 1)[0]

        # ====================================================
        # A3 / A4 DISPATCH
        # ====================================================

        if item_id in IMPLEMENTED_A3_ITEMS:

            result = run_a3_next_item(
                state,
                answer_provider,
                display
            )

        elif item_id == "A4":

            result = run_a4_next_item(
                state,
                answer_provider,
                display
            )

        else:

            # Safety pause, A5_HISTORY, or terminal state.
            break

        if state.next_item == old_next:
            raise RuntimeError(
                "A3/A4 item did not advance"
            )

        results.append(result)

    return results


def run_a3a(
    state,
    answer_provider=input,
    display=print
):
    """Compatibility wrapper for earlier A3a tests."""

    if (
        not isinstance(state, InterviewState)
        or state.next_item != "A3a_{}".format(
            state.active_episode
        )
    ):
        raise RuntimeError(
            "A3a cannot run out of order or twice"
        )

    return run_a3_next_item(
        state,
        answer_provider,
        display
    )