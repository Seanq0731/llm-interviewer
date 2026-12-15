"""Human safety decision and continuation for MINI Module A (prototype).

Two separate steps:
  1. A trusted staff workflow supplies CLEARED or ESCALATED.
  2. Only after CLEARED, a participant session may resume at A4_CURRENT.

The existing mini_a3g.py owns the safety-state transition and audit trail.
This file DOES NOT authenticate a reviewer. The later web backend must
authenticate/authorize staff and never expose the decision function to
participants or the LLM.

Python 3.9. Synthetic testing only; not for clinical deployment.
"""

from mini_common import InterviewState
from mini_a3g import (
    SAFETY_PAUSED,
    SAFETY_ESCALATED_EXIT,
    resolve_a3g_human_disposition,
)
from mini_a3 import run_available_module_a_items
from mini_a5_flow import run_available_a5_items
from mini_a5_history import DIAGNOSTIC_BOX_PENDING
from mini_a_diagnostic_box import run_diagnostic_box
from mini_a6a import run_a6a_item, MODULE_A_COMPLETE


def _report(state, a6a_result=None):
    """Updated developer-only state, for tests or the future backend."""
    result = state.snapshot()
    result["a3g_current_safety"] = dict(state.a3g_current_safety)
    result["episodes_explored"] = getattr(state, "episodes_explored", None)
    result["recurrent_yes"] = getattr(state, "recurrent_yes", None)
    result["diagnostic_box"] = getattr(state, "diagnostic_box", None)
    result["a6a"] = a6a_result
    result["past_episode_eligibility"] = dict(
        getattr(state, "past_episode_eligibility", {})
    )
    return result


def record_external_human_disposition(
    state,
    disposition,
    reviewer_id,
    display=print,
):
    """Apply an EXTERNALLY AUTHORIZED human decision; ask no MINI questions.

    The caller must authenticate and authorize reviewer_id outside this
    function. A synthetic test ID is not authentication.

    CLEARED   -> state.next_item becomes A4_CURRENT (ready to resume later).
    ESCALATED -> state.next_item becomes terminal safety exit.

    This call does NOT read any participant responses or finish Module A.
    """
    if not isinstance(state, InterviewState):
        raise TypeError("A live InterviewState is required")
    if disposition not in ("CLEARED", "ESCALATED"):
        raise ValueError("Human disposition must be CLEARED or ESCALATED")
    if not isinstance(reviewer_id, str) or not reviewer_id.strip():
        raise ValueError("A nonempty external reviewer ID is required")
    if (
        state.next_item != SAFETY_PAUSED
        or not hasattr(state, "a3g_current_safety")
        or state.a3g_current_safety.get("status") != "PENDING"
        or state.records.get("A3g_CURRENT") is None
        or state.records["A3g_CURRENT"].code not in ("YES", "UNCLEAR")
    ):
        raise RuntimeError("No pending CURRENT A3g human review")

    # Reuse the already-tested canonical state transition.
    resolve_a3g_human_disposition(
        state, disposition, reviewer_id.strip(), display=display
    )

    expected = (
        "A4_CURRENT" if disposition == "CLEARED" else SAFETY_ESCALATED_EXIT
    )
    if state.next_item != expected:
        raise RuntimeError("Human safety decision produced an unexpected state")

    return _report(state)


def resume_module_a_after_human_clearance(
    state,
    answer_provider=input,
    display=print,
    o2_summary=None,
):
    """Resume A4_CURRENT and finish Module A, only after human CLEARED.

    No A3g response is repeated or recoded. ESCALATED can never resume.
    The real app must restore the SAME paused InterviewState securely.
    """
    if not isinstance(state, InterviewState):
        raise TypeError("A live InterviewState is required")

    safety = getattr(state, "a3g_current_safety", {})
    a3g = state.records.get("A3g_CURRENT")
    if (
        state.next_item != "A4_CURRENT"
        or safety.get("status") != "CLEARED"
        or safety.get("disposition") != "CLEARED"
        or not safety.get("reviewer_id")
        or a3g is None
        or a3g.code not in ("YES", "UNCLEAR")
    ):
        raise RuntimeError("Human CLEARED is required before resuming")

    run_available_module_a_items(state, answer_provider, display)

    if state.next_item == "A5_HISTORY":
        run_available_a5_items(state, answer_provider, display)

    if state.next_item == DIAGNOSTIC_BOX_PENDING:
        run_diagnostic_box(state, o2_summary=o2_summary)

    a6a_result = None
    if state.next_item == "A6a":
        a6a_result = run_a6a_item(state, answer_provider, display)

    if state.next_item != MODULE_A_COMPLETE:
        raise RuntimeError(
            "Module A is still incomplete after human clearance: "
            + state.next_item
        )

    return _report(state, a6a_result=a6a_result)