"""Start the supervised manual-O2 interview and display simple results."""
import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
import re
from unittest.mock import patch


def main(argv=None, project=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", help="Anonymous test/scenario code, e.g. T01_CASE01")
    parser.add_argument("--pause-only", action="store_true", help="Keep the earlier pause-only mode, without a same-terminal human decision")
    args = parser.parse_args(argv)
    project = Path(project or Path(__file__).resolve().parent).resolve()
    code = args.id if args.id is not None else input("Anonymous test/scenario code (e.g. T01_CASE01): ").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", code):
        parser.error("Use 1–40 letters, digits, underscores or hyphens; start with a letter or digit")
    from review_human_test import audit_path
    from view_interview_results import show_results
    from manual_o2_test import manual_diagnostic_box
    from manual_safety_review import manual_human_safety_review
    import mini_depression_interviewer as interview
    from mini_full_interview_v25 import main as launch

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = code + "__" + stamp
    output = audit_path(project, run_id)
    # Reuse the existing launcher/O2 wrapper. The supervised manual test adds
    # a human decision at a safety pause; ordinary entry points are unchanged.
    print("Run ID:", run_id)
    review = nullcontext() if args.pause_only else manual_human_safety_review(project, run_id)
    if not args.pause_only:
        print("Supervised manual test: a HUMAN takes the keyboard at safety-review prompts.")
    with review, patch.object(interview, "run_diagnostic_box", manual_diagnostic_box(interview.run_diagnostic_box)):
        launch(["--model", "gpt-6-luna", "--output", str(output)])
    print("\nInterview results (compare with your own notes):")
    show_results(project, run_id)


if __name__ == "__main__":
    main()
