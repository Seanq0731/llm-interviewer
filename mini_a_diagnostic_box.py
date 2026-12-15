"""MINI Module A: silent MDE criteria scoring after A5.

[MINI] Each assessed time frame is scored independently from nine A1-A3
       symptom categories, A4 impairment, and the EXTERNAL O2 Summary.
[MINI] RECURRENT = YES only when the stored A5 code is YES.
[PROTOTYPE] An explicit core A1/A2 YES is required for positive criteria.
[PROTOTYPE] O2 defaults to NOT AVAILABLE until Module O is connected.

No interview questions or LLM judgments occur here. Python 3.9 compatible.
Development/test only; do not expose these results to participants.
"""

from mini_common import InterviewState

EPISODES = ("CURRENT", "PAST")
A3_ITEMS = ("A3a", "A3b", "A3c", "A3d", "A3e", "A3f", "A3g")
VALID_ANSWER_CODES = ("YES", "NO", "UNCLEAR")
VALID_O2_CODES = ("YES", "NO", "UNCERTAIN", "NOT AVAILABLE")


def _o2_by_episode(o2_summary):
    """Use independent externally supplied O2 values; never infer YES."""
    if o2_summary is None:
        return {ep: "NOT AVAILABLE" for ep in EPISODES}

    if not isinstance(o2_summary, dict) or any(
        ep not in EPISODES for ep in o2_summary
    ):
        raise ValueError("O2 must be a dict keyed by CURRENT and/or PAST")

    values = {ep: o2_summary.get(ep, "NOT AVAILABLE") for ep in EPISODES}
    if any(value not in VALID_O2_CODES for value in values.values()):
        raise ValueError("Unsupported O2 Summary code")
    return values


def _record_code(state, item_id):
    """Read an answered item, accepting only MINI's two automatic-NO rules."""
    record = state.records.get(item_id)
    if record is None or record.code not in VALID_ANSWER_CODES:
        raise RuntimeError("Missing/invalid item code: " + item_id)
    if record.asked:
        return record.code

    # [MINI] A1a=NO -> A1b=NO, and A2a=NO -> A2b=NO.
    # Those two NO records are valid even though their questions were skipped.
    parent = {"A1b": "A1a", "A2b": "A2a"}.get(item_id)
    if (
        parent is not None
        and record.code == "NO"
        and record.code_source == "PROTOCOL_DERIVED"
        and state.records.get(parent) is not None
        and state.records[parent].code == "NO"
        and state.records[parent].asked
    ):
        return "NO"

    raise RuntimeError("Item was not administered: " + item_id)


def _score_episode(state, episode, o2_code):
    """Return internal criteria for exactly one episode."""
    status = state.episode_status.get(episode)

    if status == "NOT_ASSESSED":
        # Unasked episode questions must remain NOT ASKED, never NO.
        for item in A3_ITEMS + ("A4",):
            record = state.records.get(item + "_" + episode)
            if record is not None and (record.asked or record.code != "NOT ASKED"):
                raise RuntimeError("NOT_ASSESSED episode has answered items")
        return {
            "episode_status": "NOT_ASSESSED",
            "symptom_count": None,
            "max_possible_count": None,
            "symptom_impairment": "not assessed",
            "o2_summary": o2_code,
            "mde_criteria": "not assessed",
            "flags": [],
        }

    if status != "COMPLETE":
        raise RuntimeError("Cannot score unfinished " + episode)

    # A1/A2 each contribute ONE category; never count both a and b.
    core_ids = ("A1b", "A2b") if episode == "CURRENT" else ("A1a", "A2a")
    core_codes = [_record_code(state, item_id) for item_id in core_ids]
    a3_codes = [
        _record_code(state, item + "_" + episode) for item in A3_ITEMS
    ]
    a4_code = _record_code(state, "A4_" + episode)
    symptoms = core_codes + a3_codes  # Exactly nine symptom categories.

    # A3g CURRENT YES/UNCLEAR may only complete with HUMAN clearance.
    if episode == "CURRENT" and a3_codes[-1] in ("YES", "UNCLEAR"):
        safety = getattr(state, "a3g_current_safety", {})
        if (
            safety.get("status") != "CLEARED"
            or safety.get("disposition") != "CLEARED"
        ):
            raise RuntimeError("CURRENT A3g requires human safety clearance")

    yes_count = symptoms.count("YES")
    max_count = yes_count + symptoms.count("UNCLEAR")
    core_yes = "YES" in core_codes
    core_could_be_yes = core_yes or "UNCLEAR" in core_codes
    flags = []

    if "UNCLEAR" in symptoms or a4_code == "UNCLEAR":
        flags.append("UNCLEAR_RESPONSE")

    # [PROTOTYPE] A definitive failure takes precedence over uncertainty.
    if a4_code == "NO" or max_count < 5 or not core_could_be_yes:
        symptom_result = "NOT MET"
    elif a4_code == "YES" and yes_count >= 5 and core_yes:
        symptom_result = "MET"
    else:
        symptom_result = "PENDING REVIEW"
        flags.append("SYMPTOM_REVIEW_PENDING")

    # The O2 value is an EXTERNAL result. It is never determined here.
    if symptom_result == "NOT MET" or o2_code == "NO":
        mde_result = "MDE criteria not met"
    elif symptom_result == "MET" and o2_code == "YES":
        mde_result = "MDE criteria met"
    else:
        mde_result = "PENDING REVIEW"
        flags.append("PENDING_REVIEW")

    if o2_code in ("UNCERTAIN", "NOT AVAILABLE") and symptom_result != "NOT MET":
        flags.append("O2_REVIEW_OUTSTANDING")

    return {
        "episode_status": "COMPLETE",
        "symptom_count": yes_count,
        "max_possible_count": max_count,
        "core_symptom_yes": core_yes,
        "a4_code": a4_code,
        "symptom_impairment": symptom_result,
        "o2_summary": o2_code,
        "mde_criteria": mde_result,
        "flags": flags,
    }


def run_diagnostic_box(state, o2_summary=None):
    """Score CURRENT/PAST, store internal results, and route to future A6a.

    Call only when state.next_item == 'DIAGNOSTIC_BOX'. If O2 is not yet
    connected, pass nothing: O2 remains NOT AVAILABLE for both episodes.
    This function has NO answer provider, display, or participant dialogue.
    """
    if not isinstance(state, InterviewState):
        raise RuntimeError("Diagnostic box requires InterviewState")
    if state.next_item != "DIAGNOSTIC_BOX" or hasattr(state, "diagnostic_box"):
        raise RuntimeError("Diagnostic box cannot run early or twice")

    history = state.records.get("A5_HISTORY")
    a5 = state.records.get("A5")
    if (
        history is None or not history.asked
        or history.code not in ("YES", "NO", "UNSURE", "UNCLEAR")
    ):
        raise RuntimeError("A5_HISTORY must be completed first")
    if a5 is None or a5.code not in ("YES", "NO", "N/A", "UNCLEAR"):
        raise RuntimeError("A5 must be coded before scoring")
    if (a5.code == "N/A" and a5.asked) or (
        a5.code != "N/A" and not a5.asked
    ):
        raise RuntimeError("A5 asked status disagrees with stored code")

    statuses = state.episode_status
    if any(statuses.get(ep) not in ("COMPLETE", "NOT_ASSESSED") for ep in EPISODES):
        raise RuntimeError("An episode has not finished")
    explored = sum(statuses[ep] == "COMPLETE" for ep in EPISODES)
    if explored not in (1, 2) or getattr(state, "episodes_explored", None) != explored:
        raise RuntimeError("Episode count does not match A5_HISTORY")
    must_ask_a5 = explored == 2 or history.code != "NO"
    if must_ask_a5 == (a5.code == "N/A"):
        raise RuntimeError("A5 applicability does not match A5_HISTORY")

    a6a = state.records.get("A6a")
    if a6a is not None and (a6a.asked or a6a.code != "NOT ASKED"):
        raise RuntimeError("A6a cannot precede the diagnostic box")

    o2 = _o2_by_episode(o2_summary)
    current = _score_episode(state, "CURRENT", o2["CURRENT"])
    past = _score_episode(state, "PAST", o2["PAST"])

    result = {
        "CURRENT": current,
        "PAST": past,
        "a5_code": a5.code,
        "recurrent_yes": a5.code == "YES",
        "module_flags": list(state.module_flags),
    }

    # Append new review flags; never overwrite existing provenance or codes.
    for ep in EPISODES:
        if result[ep]["mde_criteria"] == "PENDING REVIEW":
            flag = "MDE_PENDING_REVIEW_" + ep
            if flag not in state.module_flags:
                state.module_flags.append(flag)
                state.log("flag", item_id="DIAGNOSTIC_BOX", episode=ep, flag=flag)
    result["module_flags"] = list(state.module_flags)

    state.diagnostic_box = result
    state.route("DIAGNOSTIC_BOX", "EVALUATED", "A6a")
    state.log(
        "diagnostic_box_scored",
        current=current["mde_criteria"],
        past=past["mde_criteria"],
        recurrent_yes=result["recurrent_yes"],
    )
    return result