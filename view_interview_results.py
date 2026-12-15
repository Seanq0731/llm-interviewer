"""Show plain interview results for manual comparison; no rating prompts or API."""
import argparse
import csv
import hashlib
from html import escape
import io
import json
from pathlib import Path

from review_human_test import audit_path, displayed, inside, transcript
from view_latest_interview import build_report


def make_reports(data, run_id, audit_relative):
    lines = ["INTERVIEW RESULTS — " + run_id, "Stopped at: " + str(data["next_item"]),
             "Model: " + str(data.get("interview_mode", {}).get("model_name", "not recorded")),
             "Detailed audit: " + audit_relative, "", "Item                      Result                  Asked"]
    rows = []
    for item, record in data["records"].items():
        code = displayed(record)
        session = data.get("criteria_sessions", {}).get(item, {})
        if (item == "A1a" and record.get("asked") and data["next_item"] == "EXIT_SAFETY_ESCALATED"
                and session.get("status") in ("IN_PROGRESS", "SAFETY_PAUSED", "MODEL_REVIEW_PAUSED")
                and any(e.get("event") == "manual_human_safety_decision" and e.get("item_id") == item
                        and e.get("disposition") == "ESCALATED" for e in data.get("events", []))):
            code = "ASKED BUT UNSCORED"
        turns = transcript(data, item)
        dialogue = "\n\n".join(who + ": " + text for _, who, text in turns)
        row = dict(item=item, code=code, asked="YES" if record.get("asked") else "NO",
                   source="" if code == "ASKED BUT UNSCORED" else record.get("code_source") or "", flags=", ".join(record.get("flags", [])),
                   question_answer_followups=dialogue)
        rows.append(row)
        lines.append("{:<25} {:<23} {}".format(item, code, row["asked"]))
    decisions = [e for e in data.get("events", []) if e.get("event") == "manual_human_safety_decision"]
    lines += ["", "SAFETY DECISIONS"] + ([str(e.get("item_id")) + ": " + str(e.get("disposition")) for e in decisions] or ["None recorded."])
    box = data.get("diagnostic_box")
    lines += ["", "FINAL CRITERIA"]
    for ep in ("CURRENT", "PAST"):
        part = box.get(ep, {}) if isinstance(box, dict) else {}
        lines.append(ep + ": " + str(part.get("mde_criteria", "NOT CALCULATED")) +
                     " | Symptoms: " + str(part.get("symptom_count", "—")) +
                     " | O2: " + str(part.get("o2_summary", "NOT AVAILABLE")))
    recurrent = data.get("recurrent_yes")
    lines.append("Recurrent: " + ("NOT CALCULATED" if recurrent is None else "YES" if recurrent else "NO"))
    lines += ["Module flags: " + ", ".join(data.get("module_flags", [])), "",
              "Compare these results with your own coding sheet or notes.",
              "NOT ASKED is different from NO. Automatic A1b/A2b NO codes can be valid without asking.",
              "ASKED BUT UNSCORED means a reply was collected but no clinical code was assigned."]
    overview = "\n".join(lines) + "\n"
    text = overview + "\nQUESTIONS, ANSWERS AND FOLLOW-UPS\n\n" + "\n\n".join(
        row["item"] + " | " + row["code"] + " | Source: " + (row["source"] or "—") +
        "\nFlags: " + (row["flags"] or "none") + "\n" + (row["question_answer_followups"] or "No question/reply recorded.") for row in rows)
    html = ["<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Interview results</title>",
            "<style>body{font:16px/1.45 system-ui;max-width:1100px;margin:30px auto;padding:0 18px;color:#203342}table{border-collapse:collapse;width:100%}td,th{padding:9px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}th{background:#eaf1f5}pre{white-space:pre-wrap;overflow-wrap:anywhere}details{padding:10px;border:1px solid #ddd;margin:9px 0}summary{cursor:pointer;font-weight:600}</style>",
            "<h1>Interview results</h1><p>" + escape(run_id) + "</p><p>Compare with your own coding sheet or notes. No post-run rating entry is required.</p>",
            "<pre>" + escape(overview) + "</pre><h2>Questions, answers and follow-ups</h2>"]
    for row in rows:
        html.append("<details><summary>" + escape(row["item"] + " — " + row["code"]) + "</summary><p>Asked: " + row["asked"] +
                    " | Source: " + escape(row["source"] or "—") + "<br>Flags: " + escape(row["flags"] or "none") + "</p><pre>" +
                    escape(row["question_answer_followups"] or "No question/reply recorded.") + "</pre></details>")
    html.append("<p>Detailed audit: " + escape(audit_relative) + "</p></html>")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ["item", "code", "asked", "source", "flags", "question_answer_followups"])
    writer.writeheader()
    for row in rows:
        safe = {}
        for key, value in row.items():
            safe[key] = "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")) else value
        writer.writerow(safe)
    return overview, text + "\n", "".join(html), stream.getvalue()


def save_results(project, run_id):
    project = Path(project).resolve()
    path = audit_path(project, run_id)
    raw = path.read_bytes()
    data = json.loads(raw)
    if not isinstance(data.get("records"), dict) or "next_item" not in data:
        raise ValueError("Not an interview audit")
    digest = hashlib.sha256(raw).hexdigest()
    folder = inside(project, "results/simple_interview/" + run_id)
    overview, text, html, csv_text = make_reports(data, run_id, path.relative_to(project).as_posix())
    if folder.exists():
        manifest = inside(project, folder.relative_to(project) / "report.json")
        if json.loads(manifest.read_text())["audit_sha256"] != digest:
            raise ValueError("Audit changed; existing report preserved")
        for name, content in (("results.html", html), ("results.txt", text), ("results.csv", csv_text)):
            target = inside(project, folder.relative_to(project) / name)
            encoded = content.encode("utf-8")
            if not target.exists() or target.read_bytes() != encoded:
                from tempfile import NamedTemporaryFile
                with NamedTemporaryFile(dir=folder, delete=False) as stream:
                    stage = Path(stream.name)
                    stream.write(encoded)
                try:
                    stage.chmod(target.stat().st_mode & 0o777 if target.exists() else manifest.stat().st_mode & 0o777)
                    stage.replace(target)
                finally:
                    stage.unlink(missing_ok=True)
        return folder, overview
    folder.mkdir(parents=True)
    _, detailed = build_report(data)
    files = {"results.txt": text, "results.html": html, "results.csv": csv_text, "detailed.txt": detailed,
             "report.json": json.dumps(dict(run_id=run_id, audit_sha256=digest, audit_json=path.relative_to(project).as_posix()), indent=2) + "\n"}
    for name, value in files.items():
        target = inside(project, folder.relative_to(project) / name)
        with target.open("x", encoding="utf-8", newline="") as handle:
            handle.write(value)
    assert path.read_bytes() == raw
    return folder, overview


def show_results(project, run_id):
    project = Path(project).resolve()
    folder, overview = save_results(project, run_id)
    print(overview)
    print("READABLE_RESULTS", (folder / "results.txt").relative_to(project))
    print("SPREADSHEET_RESULTS", (folder / "results.csv").relative_to(project))
    print("DETAILED_RESULTS", (folder / "detailed.txt").relative_to(project))
    return folder


def main(argv=None, project=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", help="Optional exact run ID, without .json; default is newest saved interview")
    args = parser.parse_args(argv)
    project = Path(project or Path(__file__).resolve().parent).resolve()
    run_id = args.run
    if run_id is None:
        paths = list(inside(project, "results/full_interview").glob("*.json"))
        if not paths:
            parser.error("No saved interview found. Finish or pause a run first.")
        for path in paths:
            path.resolve().relative_to(project)
        run_id = max(paths, key=lambda path: path.stat().st_mtime_ns).stem
        print("Showing the latest saved interview. Check the Run ID if several people are testing.")
    try:
        show_results(project, run_id)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
