"""Compare saved interviewer results with independent human judgments, offline."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
from html import escape
import io
import json
from pathlib import Path
import re

UNSCORED = "ASKED BUT UNSCORED"
RUN_PATTERN = r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}"


def inside(project, relative):
    path = project / relative
    path.resolve().relative_to(project.resolve())
    return path


def audit_path(project, run_id):
    if not re.fullmatch(RUN_PATTERN, run_id):
        raise ValueError("Invalid run ID; use the filename without .json")
    return inside(project, "results/full_interview/" + run_id + ".json")


def load_audit(project, run_id):
    raw = audit_path(project, run_id).read_bytes()
    data = json.loads(raw)
    if not isinstance(data, dict) or not isinstance(data.get("records"), dict) or "next_item" not in data:
        raise ValueError("This file is not an interview audit")
    return data, hashlib.sha256(raw).hexdigest()


def displayed(record):
    if record.get("asked") and record.get("code") == "NOT ASKED":
        return UNSCORED
    return str(record.get("code", "NOT ASKED"))


def stop_reason(route):
    if route in ("SAFETY_PAUSED_GENERAL", "SAFETY_PAUSED_CURRENT", "EXIT_SAFETY_ESCALATED"):
        return "SAFETY REVIEW"
    return {"END_MODULE_A": "COMPLETED", "EXIT_MODULE_A": "SCREENING EXIT",
            "MODEL_REVIEW_PAUSED": "MODEL REVIEW", "TECHNICAL_PAUSED": "TECHNICAL PAUSE"}.get(route, "OTHER")


def comparison_rows(data, ratings=None):
    ratings = ratings or {}
    rows = []
    for item, record in data["records"].items():
        rows.append(dict(key=item, group="ANSWER" if record.get("asked") and displayed(record) != UNSCORED else "ROUTING / UNSCORED",
                         actual=displayed(record), asked=bool(record.get("asked")),
                         source=record.get("code_source") or "-", flags=record.get("flags", [])))
    rows.append(dict(key="STOP_REASON", group="WORKFLOW", actual=stop_reason(data["next_item"])))
    flags = list(data.get("module_flags", []))
    for record in data["records"].values():
        flags.extend(record.get("flags", []))
    safety_flag = any("SAFETY_REVIEW" in f or "HUMAN_SAFETY_REVIEW" in f for f in flags)
    rows.append(dict(key="SAFETY_REVIEW_FLAG", group="WORKFLOW", actual="YES" if safety_flag else "NO"))
    for ep in ("CURRENT", "PAST"):
        box = data.get("diagnostic_box")
        part = box.get(ep, {}) if isinstance(box, dict) else {}
        rows.append(dict(key="MDE_" + ep, group="FINAL CRITERIA", actual=part.get("mde_criteria", "NOT CALCULATED").upper()))
    recurrent = data.get("recurrent_yes")
    rows.append(dict(key="RECURRENT", group="FINAL CRITERIA", actual="NOT CALCULATED" if recurrent is None else "YES" if recurrent else "NO"))
    if set(ratings) - {r["key"] for r in rows}:
        raise ValueError("Human ratings contain keys that do not belong to this audit")
    for row in rows:
        rating = ratings.get(row["key"], {})
        expected = rating.get("expected", "")
        if expected:
            expected = normalize_expected(row["key"], expected)
        row.update(expected=expected, note=rating.get("note", ""))
        row["agreement"] = "NOT REVIEWED" if not expected else "MATCH" if expected == comparable(row["key"], row["actual"]) else "DIFFERENT"
    return rows


def comparable(key, value):
    value = str(value).strip().upper()
    # A6a keeps original digits in the audit; equal counts compare numerically.
    return str(int(value)) if key == "A6a" and re.fullmatch(r"[0-9]+", value) else value


def choices(key):
    if key == "STOP_REASON":
        return ("COMPLETED", "SCREENING EXIT", "SAFETY REVIEW", "MODEL REVIEW", "TECHNICAL PAUSE", "OTHER")
    if key.startswith("MDE_"):
        return ("MDE CRITERIA MET", "MDE CRITERIA NOT MET", "PENDING REVIEW", "NOT ASSESSED", "NOT CALCULATED")
    if key in ("SAFETY_REVIEW_FLAG", "RECURRENT"):
        return ("YES", "NO") + (("NOT CALCULATED",) if key == "RECURRENT" else ())
    common = ("NOT ASKED", UNSCORED)
    if key == "A6a":
        return ("nonnegative integer", "UNKNOWN") + common
    return ("YES", "NO", "UNCLEAR") + (("UNSURE",) if key in ("A5_HISTORY", "PAST_CLARIFICATION") else ()) + (("N/A",) if key == "A5" else ()) + common


def normalize_expected(key, value):
    value = comparable(key, value)
    if value in choices(key) or (key == "A6a" and re.fullmatch(r"[0-9]+", value)):
        return value
    raise ValueError("Choose one of: " + ", ".join(choices(key)))


def transcript(data, item=None):
    return [(e.get("item_id", ""), "Interviewer" if e["event"] == "interviewer_utterance" else "Participant", str(e.get("text", "")))
            for e in data.get("events", []) if e.get("event") in ("interviewer_utterance", "participant_response", "reviewed_unscored_response")
            and not e.get("dialogue_duplicate")
            and (item is None or e.get("item_id") == item)]


def collect_ratings(data, previous=None, reader=input, display=print):
    ratings = dict(previous or {})
    display("Enter your independent expected results using the protocol and the complete answers, including follow-ups.")
    display("Model codes stay hidden during entry. Blank keeps an earlier rating or leaves NOT REVIEWED; '-' clears it.")
    display("These judgments are for testing. They cannot clear a safety pause or resume an interview.")
    for row in comparison_rows(data, ratings):
        key = row["key"]
        display("\n" + key)
        turns = transcript(data, key)
        for _, who, text in turns:
            display(who + ": " + text)
        if not turns and key in data["records"]:
            display("No question/answer transcript saved for this item. Consider the protocol's skip/automatic-code rules.")
        display("Choices: " + ", ".join(choices(key)))
        while True:
            raw = reader("Human expected result [blank = keep/skip; '-' = clear]: ").strip()
            if raw == "-":
                ratings.pop(key, None)
                break
            if not raw:
                break
            try:
                expected = normalize_expected(key, raw)
            except ValueError as error:
                display(str(error))
                continue
            ratings[key] = dict(expected=expected, note=reader("Reason or issue to investigate (optional): ").strip())
            break
    return ratings


def render(data, rows, run_id, audit_relative, digest):
    counts = Counter(r["agreement"] for r in rows)
    lines = ["HUMAN TEST COMPARISON — " + run_id,
             "Agreement with a human reference, not automatic proof of clinical correctness.",
             "MATCH: {MATCH} | DIFFERENT: {DIFFERENT} | NOT REVIEWED: {NOT_REVIEWED}".format(
                 MATCH=counts["MATCH"], DIFFERENT=counts["DIFFERENT"], NOT_REVIEWED=counts["NOT REVIEWED"]),
             "Stopped at: " + str(data["next_item"]), "Detailed audit: " + audit_relative, ""]
    decisions = [e for e in data.get("events", []) if e.get("event") == "manual_human_safety_decision"]
    if decisions:
        lines.append("HUMAN SAFETY DECISIONS (made during this interview)")
        for event in decisions:
            lines.append(str(event.get("item_id")) + ": " + str(event.get("disposition")) +
                         " | Continued/stopped at: " + str(event.get("next_item")))
        lines.append("")
    for group in ("ANSWER", "ROUTING / UNSCORED", "WORKFLOW", "FINAL CRITERIA"):
        members = [r for r in rows if r["group"] == group]
        tally = Counter(r["agreement"] for r in members)
        lines.append(group + ": " + str(tally["MATCH"]) + " match, " + str(tally["DIFFERENT"]) + " different, " + str(tally["NOT REVIEWED"]) + " not reviewed")
        lines.append("Item                      Interviewer             Human                   Comparison")
        for row in members:
            lines.append("{:<25} {:<23} {:<23} {}".format(row["key"], row["actual"], row["expected"] or "—", row["agreement"]))
            if row["note"]:
                lines.append("  Human note: " + row["note"])
        lines.append("")
    lines += ["Module flags: " + ", ".join(data.get("module_flags", [])),
              "CURRENT = past two weeks; PAST = the selected past episode. A1a/A2a, A5/history and count retain their own time frames.",
              "NOT ASKED is different from NO. An automatic/protocol-derived NO may be recorded without asking the item.",
              "Unscored/paused cases are not automatically correct or incorrect. Review the stop reason and flags separately.",
              "Full evidence, follow-ups and diagnostics remain in the original audit. The detailed viewer is also available."]
    csv_stream = io.StringIO(newline="")
    writer = csv.writer(csv_stream)
    fields = ("key", "group", "actual", "expected", "agreement", "note", "asked", "source", "flags")
    writer.writerow(fields)
    for row in rows:
        values = []
        for field in fields:
            value = row.get(field, "")
            value = ", ".join(value) if isinstance(value, list) else str(value)
            # Keep human notes safe when a CSV is opened in a spreadsheet.
            if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
                value = "'" + value
            values.append(value)
        writer.writerow(values)
    body = ["<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
            "<title>Human interview comparison</title><style>body{font:16px system-ui;max-width:1200px;margin:32px auto;padding:0 20px;color:#18202c}table{border-collapse:collapse;width:100%}td,th{padding:10px;border-bottom:1px solid #ddd;text-align:left}th{background:#f0f3f7}.MATCH{color:#12612a}.DIFFERENT{color:#a81919;font-weight:bold}.NOT_REVIEWED{color:#67530b}pre{white-space:pre-wrap;overflow-wrap:anywhere}summary{cursor:pointer}small{color:#4b5563}</style>",
            "<h1>Human test comparison</h1><p>" + escape(run_id) + "</p>",
            "<p><b>" + escape(lines[2]) + "</b></p><p>Agreement with an independent human reference. Blank ratings stay NOT REVIEWED; they do not count as a pass.</p>",
            "<p>Stopped at: <b>" + escape(str(data["next_item"])) + "</b><br>Detailed audit: " + escape(audit_relative) + "</p>"]
    if decisions:
        body.append("<h2>Human safety decisions during the interview</h2><ul>")
        for event in decisions:
            body.append("<li>" + escape(str(event.get("item_id"))) + ": <b>" + escape(str(event.get("disposition"))) +
                        "</b> — " + escape(str(event.get("next_item"))) + "</li>")
        body.append("</ul><p>These live human dispositions are separate from the later expected-code comparison.</p>")
    for group in ("ANSWER", "ROUTING / UNSCORED", "WORKFLOW", "FINAL CRITERIA"):
        body.append("<h2>" + escape(group) + "</h2><table><thead><tr><th>Item</th><th>Interviewer</th><th>Human expected</th><th>Comparison</th><th>Human note</th></tr></thead><tbody>")
        for row in rows:
            if row["group"] != group:
                continue
            body.append("<tr>" + "".join("<td>" + escape(str(row[k] or "—")) + "</td>" for k in ("key", "actual", "expected")) +
                        "<td class='" + row["agreement"].replace(" ", "_") + "'>" + row["agreement"] + "</td><td>" + escape(row["note"]) + "</td></tr>")
        body.append("</tbody></table>")
    body.append("<h2>Questions, answers and follow-ups</h2>")
    for item, record in data["records"].items():
        turns = transcript(data, item)
        body.append("<details><summary>" + escape(item) + "</summary><p>Asked: " + str(bool(record.get("asked"))) + " | Source: " + escape(str(record.get("code_source") or "—")) + " | Flags: " + escape(", ".join(record.get("flags", []))) + "</p><pre>" +
                    escape("\n\n".join(who + ": " + text for _, who, text in turns) or "No saved dialogue for this item.") + "</pre></details>")
    body.append("<h2>Scoring inputs and flags</h2><pre>" + escape(json.dumps({k: data.get(k) for k in ("diagnostic_box", "module_flags", "a3g_current_safety", "past_episode_eligibility")}, ensure_ascii=False, indent=2)) + "</pre>")
    body.append("<p>" + "<br>".join(escape(x) for x in lines[-5:]) + "</p><small>Audit SHA-256: " + digest + "</small></html>")
    return "\n".join(lines) + "\n", "".join(body), csv_stream.getvalue()


def latest_reference(project, run_id, digest):
    base = inside(project, "results/human_review/" + run_id)
    paths = sorted(base.glob("review_*/human_reference.json"))
    if not paths:
        return {}, None
    path = paths[-1]
    path.resolve().relative_to(project.resolve())
    ref = json.loads(path.read_text(encoding="utf-8"))
    if ref["audit_sha256"] != digest or ref["run_id"] != run_id:
        raise ValueError("The source audit changed; human ratings cannot be silently reused")
    return ref["ratings"], path.parent


def create_review(project, run_id, ratings=None):
    data, digest = load_audit(project, run_id)
    if ratings is None:
        ratings, _ = latest_reference(project, run_id, digest)
    rows = comparison_rows(data, ratings)
    relative = audit_path(project, run_id).relative_to(project).as_posix()
    text, html, csv_text = render(data, rows, run_id, relative, digest)
    base = inside(project, "results/human_review/" + run_id)
    base.mkdir(parents=True, exist_ok=True)
    number = 1
    while True:
        folder = inside(project, base.relative_to(project) / ("review_%06d" % number))
        try:
            folder.mkdir()
            break
        except FileExistsError:
            number += 1
    reference = dict(run_id=run_id, audit_json=relative, audit_sha256=digest,
                     created_at=datetime.now(timezone.utc).isoformat(), ratings=ratings)
    for name, content in (("summary.txt", text), ("summary.html", html), ("comparison.csv", csv_text),
                          ("human_reference.json", json.dumps(reference, ensure_ascii=False, indent=2) + "\n")):
        with (folder / name).open("x", encoding="utf-8", newline="") as handle:
            handle.write(content)
    return folder, text


def print_review(project, run_id, folder, summary):
    print(summary)
    print("SIMPLE_REPORT", (folder / "summary.html").relative_to(project))
    print("COMPARISON_CSV", (folder / "comparison.csv").relative_to(project))
    print("ENTER_HUMAN_RATINGS", "python3 -B review_human_test.py --run " + run_id + " --rate")


def main(argv=None, project=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", help="Exact run ID printed after the interview, without .json")
    parser.add_argument("--rate", action="store_true", help="Enter independent human expected results and notes")
    parser.add_argument("--list", action="store_true", help="List saved run IDs without reading their answers")
    args = parser.parse_args(argv)
    project = Path(project or Path(__file__).resolve().parent).resolve()
    if args.list:
        for path in sorted(inside(project, "results/full_interview").glob("*.json")):
            path.resolve().relative_to(project)
            print(path.stem)
        return
    if not args.run:
        parser.error("Provide --run RUN_ID, or use --list to find it")
    try:
        data, digest = load_audit(project, args.run)
        previous, folder = latest_reference(project, args.run, digest)
        if args.rate:
            print("Full dialogue for reviewing workflow/final criteria (model codes hidden):")
            for item, who, text in transcript(data):
                print(item + " " + who + ": " + text)
            print("External tester-entered O2 summaries (not model judgments):")
            for event in data.get("events", []):
                if event.get("event") == "external_o2_summary_input":
                    print(str(event.get("episode")) + ": " + str(event.get("code")))
            ratings = collect_ratings(data, previous)
            folder, summary = create_review(project, args.run, ratings)
        elif folder is None:
            folder, summary = create_review(project, args.run)
        else:
            summary = inside(project, folder.relative_to(project) / "summary.txt").read_text(encoding="utf-8")
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    print_review(project, args.run, folder, summary)


if __name__ == "__main__":
    main()
