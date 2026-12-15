"""Read saved interview results; no model calls and no changes to stored codes."""
import json
from pathlib import Path
import re
import sys

PROJECT = Path(__file__).resolve().parent


def quoted(value):
    return json.dumps(value, ensure_ascii=False)


def build_report(data):
    records = data.get("records", {})
    overview = ["INTERVIEW RESULTS", "Stopped at: " + str(data.get("next_item")),
                "Model: " + str(data.get("interview_mode", {}).get("model_name", "not recorded")), "",
                "Item               Displayed result        Asked  Source"]
    for item, record in records.items():
        asked = record.get("asked", False)
        code = record.get("code", "NOT ASKED")
        shown = "ASKED BUT UNSCORED" if asked and code == "NOT ASKED" else record.get("display_code", code)
        overview.append("{:<18} {:<23} {:<6} {}".format(item, str(shown), "yes" if asked else "no", record.get("code_source") or "-"))
        if record.get("flags"):
            overview.append("  Flags: " + ", ".join(record["flags"]))
    overview += ["", "Screening: " + quoted(data.get("screening")), "", "DEPRESSION SCORING"]
    box = data.get("diagnostic_box")
    if not isinstance(box, dict):
        overview.append("Not calculated: check the final route and any pause/exit flags.")
    else:
        for ep in ("CURRENT", "PAST"):
            part = box.get(ep, {})
            overview.append(ep + ": " + quoted({k: part.get(k) for k in (
                "episode_status", "symptom_count", "max_possible_count", "a4_code",
                "symptom_impairment", "o2_summary", "mde_criteria")}))
        overview.append("Recurrent: " + str(data.get("recurrent_yes")))
    overview.append("Module flags: " + quoted(data.get("module_flags", [])))
    detail = ["QUESTION / ANSWER TRANSCRIPT"]
    for event in data.get("events", []):
        if event.get("event") in ("interviewer_utterance", "participant_response", "reviewed_unscored_response") and not event.get("dialogue_duplicate"):
            who = "Interviewer" if event["event"] == "interviewer_utterance" else "Participant"
            detail.append(str(event.get("item_id", "")) + " " + who + ": " + quoted(event.get("text", "")))
    detail += ["", "SAVED EXTRACTION EVIDENCE"]
    checks, issues = 0, []
    for item, session in data.get("criteria_sessions", {}).items():
        record = records.get(item, {})
        shown = "ASKED BUT UNSCORED" if record.get("asked") and record.get("code") == "NOT ASKED" else record.get("display_code", record.get("code"))
        detail.append("\n" + item + " | displayed result: " + str(shown))
        if shown != record.get("code"):
            detail.append("Internal routing code: " + str(record.get("code")))
        detail.append("Selected question: " + quoted(session.get("model_question")))
        try:
            from mini_item_criteria_v25 import get_item_criteria
            detail.append("Criteria from the currently installed item definition: " + quoted(get_item_criteria(item)["criteria"]))
        except Exception:
            detail.append("Current item definition unavailable; consult the original protocol.")
        detail.append("Session: " + quoted({k: session.get(k) for k in ("status", "stop_reason", "final_code")}))
        if session.get("prior_unscored_attempts") or session.get("reviewed_unscored_responses"):
            detail.append("Earlier unscored replies/attempts preserved for review: " + json.dumps({k: session.get(k, []) for k in ("prior_unscored_attempts", "reviewed_unscored_responses")}, ensure_ascii=False, indent=2))
        results = session.get("results", [])
        if not results:
            detail.append("No completed item extraction was saved; inspect the pause and transcript.")
        for index, result in enumerate(results, 1):
            detail.append("Step " + str(index) + ": code=" + str(result.get("code")) + ", follow-up status=" + str(result.get("plan_status")))
            detail.append("Python criterion decisions: " + quoted(result.get("pattern_decisions", [])))
            if result.get("assessment") is not None:
                detail.append("Evidence: " + json.dumps(result["assessment"], ensure_ascii=False, indent=2))
            else:
                detail.append("Whole-item YES/NO shortcut; no evidence extraction needed.")
            if result.get("diagnostics"):
                detail.append("Output repairs/diagnostics: " + quoted(result["diagnostics"]))
            if result.get("human_safety_cleared"):
                detail.append("Clinical coding after HUMAN clearance; original model result (including its safety flag): " + json.dumps(result.get("model_result_before_human_clearance"), ensure_ascii=False, indent=2))
            try:
                count = result["clarifications_used"]
                history = session.get("clarifications", [])[:count]
                initial = session.get("initial_response", "")
                if result.get("decision_source") == "BARE_WHOLE_ITEM":
                    bare = re.fullmatch(r"\s*(yes|no)\s*[.!]?\s*", initial, re.I)
                    if not bare or count != 0 or result["code"] != bare.group(1).upper():
                        raise ValueError("Whole-item shortcut mismatch")
                else:
                    from mini_llm_classifier_v25 import validate_assessment_v25, derive_item_v25
                    combined = "\n".join([initial] + [turn["response"] for turn in history])
                    if result.get("human_safety_cleared"):
                        original = result["model_result_before_human_clearance"]["assessment"]
                        validate_assessment_v25(original, item, combined)
                        expected = dict(original, safety_flag=False)
                        if not original["safety_flag"] or expected != result["assessment"]:
                            raise ValueError("Clearance changed clinical evidence")
                        if not any(e.get("event") == "manual_human_safety_decision" and e.get("review_id") == result.get("human_clearance_review_id") and e.get("item_id") == item and e.get("disposition") == "CLEARED" for e in data.get("events", [])):
                            raise ValueError("Missing human disposition for clinical continuation")
                    validated = validate_assessment_v25(result["assessment"], item, combined)
                    if derive_item_v25(validated)[0] != result["code"]:
                        raise ValueError("Evidence and Python code disagree")
                checks += 1
            except Exception as exc:
                issues.append(item + " step " + str(index) + ": " + type(exc).__name__)
        if session.get("final_code") is not None and session["final_code"] != records.get(item, {}).get("code"):
            issues.append(item + ": session and stored final code disagree")
    detail += ["", "SAFETY CHECKS"]
    for check in data.get("safety_checks", []):
        detail.append(quoted(check))
    for event in data.get("events", []):
        if event.get("event") in ("safety_pause", "model_review_pause", "technical_pause"):
            detail.append(quoted(event))
    detail += ["", "EVIDENCE LOGGING COVERAGE",
        "Binary-item extraction details appear above when saved. A5_HISTORY and A6a currently save their transcript, result and classification metadata, but do not save the full extraction object in this run report.",
        "Consult the original JSON for every event and saved field."]
    overview += ["", "AUTOMATIC CONSISTENCY CHECK",
        str(checks) + " saved extraction/shortcut steps checked.",
        "Issues: " + (quoted(issues) if issues else "none found in the checked steps"),
        "This checks quote validity and Python/evidence agreement. It does not establish that the model interpreted the answer correctly."]
    return "\n".join(overview), "\n".join(overview + ["", *detail]) + "\n"


def main(project=PROJECT):
    project = project.resolve()
    sys.path.insert(0, str(project))
    folder = project / "results/full_interview"
    folder.resolve().relative_to(project)
    paths = []
    for path in folder.glob("*.json"):
        path.resolve().relative_to(project)
        if path.is_file():
            paths.append(path)
    if not paths:
        raise SystemExit("No saved manual run found in results/full_interview. Finish or pause an interview first.")
    path = max(paths, key=lambda p: p.stat().st_mtime_ns)
    data = json.loads(path.read_text())
    if not isinstance(data.get("records"), dict):
        raise SystemExit("The latest file is not an interview audit JSON")
    overview, report = build_report(data)
    review = path.with_suffix(".review.txt")
    review.resolve().relative_to(project)
    if review.exists():
        # Preserve earlier generated reviews; each display gets a new filename.
        number = 2
        while path.with_suffix(".review" + str(number) + ".txt").exists():
            number += 1
        review = path.with_suffix(".review" + str(number) + ".txt")
    with review.open("x", encoding="utf-8") as stream:
        stream.write(report)
    print("AUDIT_JSON", path.relative_to(project))
    print(overview)
    print("DETAILED_REVIEW", review.relative_to(project))


if __name__ == "__main__":
    main()
