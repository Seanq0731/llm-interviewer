"""MINI Module A text interviewer through A6a (prototype).

Optional legacy mode interprets A1a/A1b. The shared criteria_adapter
connects accepted binary items; history/count retain separate adapters.
A3g and PAST_CLARIFICATION retain their original manual handlers.

Uses the lab-approved participant-facing PAST clarification after A4_CURRENT.
The CURRENT A3g safety pause requires an externally authenticated human.
The diagnostic box and A6a are implemented; O2 remains external.

Python 3.9; synthetic development/test only, not for clinical deployment.
"""

import argparse
import json
import os

from mini_common import (
    InterviewState,
    ItemRecord,
    InterviewTechnicalPause,
    InterviewSafetyPause,
    InterviewModelReviewPause,
)
from mini_a1 import run_a1
from mini_a2 import run_a2
from mini_screening import run_screening
from mini_a3 import run_a3_selection, run_available_module_a_items
from mini_a3g import SAFETY_PAUSED, SAFETY_ESCALATED_EXIT
from mini_a5_flow import run_available_a5_items
from mini_a5_history import DIAGNOSTIC_BOX_PENDING
from mini_a_diagnostic_box import run_diagnostic_box
from mini_a6a import run_a6a_item, MODULE_A_COMPLETE


def _make_result(
    state,
    screening=None,
    a3_selection=None,
    a3a_result=None,
    a6a_result=None,
):
    """Build a developer-only report, including after an early LLM pause.

    This preserves the structured transcript without continuing to later
    MINI questions or scoring an episode after a technical/safety pause.
    """

    result = state.snapshot()

    result["screening"] = screening
    result["a3_selection"] = a3_selection
    result["a3a"] = a3a_result

    result["a3e_examples"] = dict(
        getattr(
            state,
            "a3e_examples",
            {"CURRENT": None, "PAST": None},
        )
    )

    result["a3e_delusional_idea"] = dict(
        getattr(
            state,
            "a3e_delusional_idea",
            {"CURRENT": "", "PAST": ""},
        )
    )

    result["a3g_current_safety"] = dict(
        getattr(
            state,
            "a3g_current_safety",
            {
                "status": "NOT_REACHED",
                "disposition": None,
                "reviewer_id": None,
                "trigger_code": None,
            },
        )
    )

    result["past_episode_eligibility"] = dict(
        getattr(
            state,
            "past_episode_eligibility",
            {
                "status": "NOT_REACHED",
                "evidence_source": None,
                "handoff_applied": False,
            },
        )
    )

    result["episodes_explored"] = getattr(
        state, "episodes_explored", None
    )

    result["recurrent_yes"] = getattr(
        state, "recurrent_yes", None
    )

    result["diagnostic_box"] = getattr(
        state, "diagnostic_box", None
    )

    result["a6a"] = a6a_result

    return result


def run_interview(
    answer_provider=input,
    display=print,
    return_state=False,
    include_a5=False,
    reported_absent_episodes=(),
    include_diagnostic_box=False,
    o2_summary=None,
    include_a6a=False,
    classifier=None,
    model_name=None, history_classifier=None, a6a_classifier=None,
    criteria_adapter=None, safety_checker=None,
):
    """Run Module A with optional legacy or shared free-text input adapters.

    classifier=None:
        Original manual YES/NO behavior.

    classifier=...:
        A1a and A1b use natural-language classification.
        Other items retain their original input behavior.

    criteria_adapter=...:
        Accepted binary items use the shared V2.5 extractor and planner.
        Routing/scoring and unsupported manual items remain in Python.

    The PAST clarification is handled by mini_a3.py.
    O2 remains an external result.

    Technical and general safety pauses return a partial audit report.
    """

    # NEW: Inject the classifier into our existing shared state.
    state = InterviewState(
        classifier=classifier,
        model_name=model_name,
        criteria_adapter=criteria_adapter,
    )

    state._safety_guard = safety_checker
    if safety_checker is not None:
        answer_provider = safety_checker.wrap(state, answer_provider)

    # Even on screening exit, A6a remains NOT ASKED.
    state.records.setdefault(
        "A6a",
        ItemRecord("A6a"),
    )

    screening = None
    a3_selection = None
    a3a_result = None
    a6a_result = None

    try:

        # ========================================================
        # STEP 1: A1
        # ========================================================

        run_a1(
            state,
            answer_provider,
            display,
        )

        if state.next_item != "A2a":
            raise RuntimeError(
                "A1 did not finish at A2a"
            )

        # ========================================================
        # STEP 2: A2
        # ========================================================

        run_a2(
            state,
            answer_provider,
            display,
        )

        if state.next_item != "SCREENING_CHECK":
            raise RuntimeError(
                "A2 did not finish at SCREENING_CHECK"
            )

        # ========================================================
        # STEP 3: SCREENING
        # ========================================================

        screening = run_screening(state)

        # ========================================================
        # STEP 4: CURRENT/PAST A3a-A4
        # ========================================================

        if screening["decision"] == "CONTINUE":

            a3_selection = run_a3_selection(
                state,
                reported_absent_episodes=reported_absent_episodes,
            )

            module_results = run_available_module_a_items(
                state,
                answer_provider,
                display,
            )

            a3a_result = next(
                (
                    item
                    for item in module_results
                    if item["item_id"].startswith("A3a_")
                ),
                None,
            )

        # ========================================================
        # STEP 5: A5_HISTORY AND A5
        # ========================================================

        if (
            include_a5
            or include_diagnostic_box
            or include_a6a
        ):

            run_available_a5_items(
                state,
                answer_provider,
                display, history_classifier=history_classifier,
            )

        # ========================================================
        # STEP 6: DIAGNOSTIC BOX
        # ========================================================

        # Internal calculation; nothing is spoken.
        if (
            (include_diagnostic_box or include_a6a)
            and state.next_item == DIAGNOSTIC_BOX_PENDING
        ):

            run_diagnostic_box(
                state,
                o2_summary=o2_summary,
            )

        # ========================================================
        # STEP 7: A6a
        # ========================================================

        if (
            include_a6a
            and state.next_item == "A6a"
        ):

            a6a_result = run_a6a_item(
                state,
                answer_provider,
                display, count_classifier=a6a_classifier,
            )

    except (
        InterviewTechnicalPause,
        InterviewSafetyPause,
        InterviewModelReviewPause,
    ):
        # The updated mini_common.py already recorded the pause.
        #
        # Do NOT continue to A2/A3/etc.
        # Do NOT calculate a diagnostic result.
        # Do return the partial state for developer auditing.
        pass

    # ========================================================
    # STRUCTURED OUTPUT
    # ========================================================

    result = _make_result(
        state,
        screening,
        a3_selection,
        a3a_result,
        a6a_result,
    )

    if return_state:
        return state, result

    return result


def main(argv=None):
    """Command-line entry point.

    Default:
        python3 mini_depression_interviewer.py

    LLM for A1a/A1b:
        python3 mini_depression_interviewer.py --llm-a1
    """

    parser = argparse.ArgumentParser(
        description="MINI Module A synthetic text interviewer"
    )

    # NEW: Require an explicit flag before any WashU API calls.
    parser.add_argument(
        "--llm-a1",
        action="store_true",
        help=(
            "Use WashU GPT to classify typed "
            "A1a/A1b responses only"
        ),
    )

    args = parser.parse_args(argv)

    classifier = None
    model_name = None

    if args.llm_a1:

        # Import only in LLM mode.
        # Manual mode requires no WashU credentials.
        from washu_model_adapter import build_washu_classifier

        try:
            classifier = build_washu_classifier()

        except Exception as exc:
            # Print only the exception type.
            # Never print private credentials or API responses.
            print(
                "Unable to configure WashU LLM ({}).".format(
                    type(exc).__name__
                )
            )
            print(
                "Check the WASHU_* environment variables on RIS."
            )
            return 2

        model_name = os.environ.get(
            "WASHU_MODEL_NAME",
            "gpt-5.4-mini",
        )

        print(
            "LLM test mode: A1a and A1b use {}.".format(
                model_name
            )
        )
        print(
            "A2 onward still requires manual YES/NO answers."
        )
        print(
            "Use fictional responses only; "
            "not for participant use.\n"
        )

    else:

        print(
            "Manual YES/NO mode "
            "(no WashU API calls).\n"
        )

    # CLI runs the complete implemented Module A workflow.
    result = run_interview(
        include_a5=True,
        include_diagnostic_box=True,
        include_a6a=True,
        classifier=classifier,
        model_name=model_name,
    )

    print("\n--- Developer-only MINI Module A log ---")

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        )
    )

    next_item = result["next_item"]

    if next_item == "TECHNICAL_PAUSED":

        print(
            "\nPAUSED: LLM request failed. "
            "No answer was invented."
        )
        return 1

    elif next_item == "SAFETY_PAUSED_GENERAL":

        print(
            "\nPAUSED: Possible safety disclosure; "
            "external HUMAN review required."
        )
        print("This CLI cannot grant clearance.")
        return 1

    elif next_item == "EXIT_MODULE_A":

        print(
            "\nSTOP: Module A exited at screening."
        )

    elif next_item == "PENDING_REVIEW":

        print(
            "\nSTOP: No assessable episode; pending review."
        )

    elif next_item == SAFETY_PAUSED:

        print(
            "\nPAUSED: CURRENT A3g needs "
            "external HUMAN safety check."
        )
        print(
            "This CLI cannot grant clearance."
        )

    elif next_item == SAFETY_ESCALATED_EXIT:

        print(
            "\nSTOP: Interview ended after "
            "human safety escalation."
        )

    elif next_item == DIAGNOSTIC_BOX_PENDING:

        print(
            "\nSTOP: A5 complete; "
            "diagnostic box is next."
        )

    elif next_item == "A6a":

        print(
            "\nSTOP: Internal MDE scoring complete; "
            "A6a is next."
        )

    elif next_item == MODULE_A_COMPLETE:

        print(
            "\nCOMPLETE: Module A finished."
        )

    else:

        print(
            "\nSTOP: Next is {}.".format(next_item)
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())