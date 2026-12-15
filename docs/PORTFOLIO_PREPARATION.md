# Portfolio preparation record

## Source selection

Source files were copied from the authorized LLM Interviewer project only. Static Python import analysis identified the full-interview dependencies; the item-specification package and seven supervised review/viewing utilities were included. No research or interviewer entry point was executed on RIS. Only source-inspection and source-only packaging commands ran there. Two source-only ZIP files were created in that folder; existing source files were not modified.

Excluded: saved interviews, outputs, result folders, archives, caches, environment files, root JSON challenge/case/key files, and pre-existing test/validation data. The original challenge and validation harnesses were not copied because their data fixtures were outside this source-only selection. New examples and tests were written independently using invented strings and pre-coded answers, without consulting lab records or outputs.

## Exact local changes

| Copied file | Change |
| --- | --- |
| `manual_o2_test.py` | Replace the fixed RIS `PROJECT` path with `Path(__file__).resolve().parent`; update its location-related error message. |
| `view_latest_interview.py` | Replace the fixed RIS `PROJECT` path with `Path(__file__).resolve().parent`. |
| Other 70 copied Python files | Retained byte for byte from the source-only transfer. |

`source_origin.sha256` records the 72 incoming source hashes. `source_manifest.sha256` records the corresponding local source hashes after the two portability edits. The new demo, tests, and documentation are portfolio additions and are not part of those source manifests.

## Verification performed

The offline demo and 15 unit/integration checks use invented inputs with HTTP/socket access blocked. Checks cover real V2.5 parsing/scoring with canned model packets, printed skip exceptions, unresolved-answer routing, a complete manual current-episode path, unasked past items, A5 applicability, external O2 handling, safety stops, synthetic human-review continuation/escalation, verbatim-evidence rejection, technical-failure behavior, item-spec imports, portable review paths, and source-file hashes.

These checks are not an exhaustive protocol audit. No live model performance, safety-detector sensitivity, clinical agreement, diagnostic accuracy, provider connectivity, or production authentication was validated. The supervised same-terminal review launcher and result viewers were copied and statically reviewed; they were not run against saved interviews or live API responses.

## Credential and output handling

Selected source was screened for common credential token patterns and hardcoded credential assignments before transfer. The Git selection was reviewed again locally. These checks found no stored credentials; they are not a guarantee against every possible secret format.

Only explicitly selected source, documentation, manifests, and new synthetic tests are committed. `.gitignore` excludes output directories, JSON/CSV records, logs, local configuration, ZIP archives, and common credential-file formats. Ignore rules are an additional safeguard, not a substitute for reviewing future staged changes.

## Research representation

This repository demonstrates interview orchestration, structured extraction, evidence validation, and human-review integration. It does not reproduce historical evaluation scores, include the original validation fixtures, or substantiate claims that every interview route has been clinically validated. Authorship is based on Sean Qin's statement; instrument content and lab-related rights are distinct from code contribution.
