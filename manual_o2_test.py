"""Temporary tester-entered O2 SUMMARY at the existing diagnostic-box step."""
from pathlib import Path
import sys
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parent
O2_VALUES = ("YES", "NO", "UNCERTAIN", "NOT AVAILABLE")


def collect_manual_o2(state, reader=input, display=print):
    """Collect external tester metadata, not participant symptom answers."""
    if state.next_item != "DIAGNOSTIC_BOX":
        raise RuntimeError("Manual O2 Summary input requires the diagnostic-box step")
    if any(state.episode_status.get(ep) not in ("COMPLETE", "NOT_ASSESSED") for ep in ("CURRENT", "PAST")):
        raise RuntimeError("Finish episode questioning before entering O2 summaries")
    values = {"CURRENT": "NOT AVAILABLE", "PAST": "NOT AVAILABLE"}
    for episode in ("CURRENT", "PAST"):
        if state.episode_status[episode] != "COMPLETE":
            continue
        display("Tester input: O2 SUMMARY for " + episode + ". Have medical, organic or drug causes been ruled out?")
        while True:
            raw = reader("O2 SUMMARY (YES/NO/UNCERTAIN/NOT AVAILABLE; blank = NOT AVAILABLE): ")
            value = " ".join(str(raw).upper().split()) or "NOT AVAILABLE"
            if value in O2_VALUES:
                break
            display("Enter YES, NO, UNCERTAIN, or NOT AVAILABLE.")
        values[episode] = value
        state.log("external_o2_summary_input", episode=episode, code=value,
                  source="MANUAL_TEST_INPUT")
    return values


def manual_diagnostic_box(original, reader=input, display=print):
    def score(state, o2_summary=None):
        if o2_summary is not None:
            raise ValueError("Use either supplied O2 summaries or manual test entry")
        values = collect_manual_o2(state, reader=reader, display=display)
        return original(state, o2_summary=values)
    return score


def main(project=PROJECT):
    if not project.is_dir():
        raise SystemExit("Run this from the local LLM Interviewer project")
    project = project.resolve()
    sys.path.insert(0, str(project))
    import mini_depression_interviewer as interview
    from mini_full_interview_v25 import main as launch
    original = interview.run_diagnostic_box
    # This changes only this test process; the original Python scorer is called
    # with the tester's values, and the installed source files are untouched.
    with patch.object(interview, "run_diagnostic_box", manual_diagnostic_box(original)):
        launch(["--model", "gpt-6-luna"])


if __name__ == "__main__":
    main()
