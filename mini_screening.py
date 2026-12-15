"""SCREENING_CHECK only (MINI Module A v1.3).

JAVA COMPARISON:
    run_screening(state) ~= MiniScreening.runScreening(InterviewState state)

This check does NOT ask a question. It reads the stored A1a/A2a codes from
one shared InterviewState object, and sets which section comes next.

Rules:
- At least one YES: continue to A3 episode instructions.
- Both clear NO: printed screening NO exit; never ask A3/A4/A5/A6a.
- No YES, at least one UNCLEAR: continue AS IF YES FOR ROUTING ONLY.
  Keep UNCLEAR in records, flag it, and do NOT count it as a symptom YES.

This file deliberately does not implement A3 or the full diagnostic box.
Python 3.9 compatible. Development/test implementation only.
"""

from mini_common import InterviewState, ItemRecord

# If the MINI screening arrow exits the module, these later questions
# must remain NOT ASKED (rather than being silently coded NO).
# A3 and A4 are listed for EACH episode to preserve time-frame separation.
SKIPPED_ON_SCREENING_EXIT = tuple(
    "{}_{}".format(item_id, episode)
    for episode in ("CURRENT", "PAST")
    for item_id in ("A3a", "A3b", "A3c", "A3d", "A3e", "A3f", "A3g", "A4")
) + ("A5_HISTORY", "A5", "A6a")


def run_screening(state):
    """Compute the screening route; return structured information for logs.

    This is NOT participant-facing. Calling this function does not call input().
    It reads existing answers only, like a Java method examining two fields.
    """
    # Fail early if main runs modules out of order.
    if not isinstance(state, InterviewState) or state.next_item != "SCREENING_CHECK":
        raise RuntimeError("SCREENING_CHECK must run after A1 and A2")

    a1a = state.records["A1a"].code  # Java: state.records.get("A1a").code
    a2a = state.records["A2a"].code

    # NOT ASKED here signals a bug: the screening questions are mandatory.
    allowed = ("YES", "NO", "UNCLEAR")
    if a1a not in allowed or a2a not in allowed:
        raise RuntimeError("A1a and A2a must each be coded before screening")

    # Preserve per-item UNCLEAR flags without duplicating existing flags.
    # The shared ask_yes_no() normally does this earlier; this extra check
    # protects audit provenance if state comes from another input adapter.
    for item_id in ("A1a", "A2a"):
        record = state.records[item_id]
        if record.code == "UNCLEAR" and "UNCLEAR_RESPONSE" not in record.flags:
            record.flags.append("UNCLEAR_RESPONSE")
            state.log("flag", item_id=item_id, flag="UNCLEAR_RESPONSE")

    if a1a == "YES" or a2a == "YES":
        # [MINI] Confirmed positive lifetime screening answer.
        decision = "CONTINUE"
        reason = "AT_LEAST_ONE_YES"
        routing_code = "YES"
        next_item = "A3_EPISODE_INSTRUCTIONS"
        diagnostic_box_code = None  # Cannot calculate final MDE yet.

    elif a1a == "NO" and a2a == "NO":
        # [MINI] Printed NO arrow: exit without asking any A3/A4/A5/A6a.
        decision = "EXIT_MODULE_A"
        reason = "BOTH_CLEAR_NO"
        routing_code = "NO"
        next_item = "EXIT_MODULE_A"
        diagnostic_box_code = "NO"  # Explicit printed SCREENING NO box.

        for item_id in SKIPPED_ON_SCREENING_EXIT:
            # ItemRecord defaults to code=NOT ASKED, asked=False.
            # Do not call auto_code_no() for these items! Only A1b/A2b
            # have printed exceptions to ordinary NOT ASKED handling.
            state.records.setdefault(item_id, ItemRecord(item_id))
            record = state.records[item_id]
            if record.code != "NOT ASKED" or record.asked:
                raise RuntimeError("Cannot skip an already administered item: " + item_id)

        state.log("screening_exit_skips",
                  items=list(SKIPPED_ON_SCREENING_EXIT), code="NOT ASKED")

    else:
        # [PROTOTYPE] At least one UNCLEAR; neither item was a clear YES.
        # Keep the stored code UNCLEAR. Continue to avoid a false early exit,
        # but NEVER count UNCLEAR as an endorsed past-episode core symptom.
        decision = "CONTINUE"
        reason = "UNCLEAR_CONTINUE"
        routing_code = "UNCLEAR"
        next_item = "A3_EPISODE_INSTRUCTIONS"
        diagnostic_box_code = None

    # An audit event records why this route was selected. No question is asked.
    state.log("screening_result", a1a_code=a1a, a2a_code=a2a,
              decision=decision, reason=reason,
              diagnostic_box_code=diagnostic_box_code)
    state.route("SCREENING_CHECK", routing_code, next_item,
                screening_reason=reason)

    return {
        "decision": decision,
        "reason": reason,
        "next_item": next_item,
        "diagnostic_box_code": diagnostic_box_code,
        "a1a_stored_code": a1a,
        "a2a_stored_code": a2a,
    }
