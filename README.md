# LLM Interviewer

A text-based research prototype for MINI Module A interview administration. An LLM extracts structured evidence from free-text answers; Python validates the evidence and controls interview order, skip rules, item codes, and internal scoring. Separate paths handle episode history, episode counts, safety review, and externally supplied O2 summaries.

This portfolio copy contains source code and entirely fictional offline examples. It contains no saved interviews, participant records, lab datasets, API credentials, historical model responses, or evaluation-result files. The examples demonstrate software behavior; they do not establish clinical validity or real-model accuracy. This prototype is not a clinical deployment.

## Run the offline examples

Python 3.9 or newer; no third-party packages, API key, RIS connection, or paid service is needed for these commands:

```sh
python3 demo_offline.py
python3 -m unittest discover -s tests -v
```

The demo shows three paths:

- Two invented free-text screening answers processed by the real V2.5 classifier and controllers, using canned extraction responses in place of a model.
- An invented pre-coded current-episode interview through A6a, retaining `PENDING REVIEW` when O2 is unavailable.
- An invented safety-trigger response that pauses before A4.

HTTP and socket connections are blocked during the demo and tests. The demo prints a summary and writes no interview files. Its canned responder recognizes only two specific invented answers; it is not an NLP classifier.

## Code map

| Area | Main files |
| --- | --- |
| Full free-text entry point | `mini_full_interview_v25.py` |
| Interview controller and state | `mini_depression_interviewer.py`, `mini_common.py`, `mini_a1.py` through `mini_a6a.py` and related routing modules |
| Structured evidence and validation | `mini_llm_classifier_v25.py`, `mini_item_criteria_v25.py`, `item_specs/` |
| Controller/classifier bridge | `mini_shared_interview_v25.py` |
| Specialized history/count extraction | `mini_a5_history_interpreter_v25.py`, `mini_a6a_count_classifier_v25.py` |
| Safety checks and review transitions | `mini_response_safety_v25.py`, `mini_a3g.py`, `mini_safety_review.py` |
| Internal scoring and external O2 | `mini_a_diagnostic_box.py`, `manual_o2_test.py` |
| Supervised fictional testing | `human_test.py`, `manual_safety_review.py` |
| Result viewing and human comparison | `view_interview_results.py`, `view_latest_interview.py`, `review_human_test.py` |
| Configurable API transport | `washu_llm_client.py`, `washu_model_adapter.py` |
| New offline portfolio examples/checks | `demo_offline.py`, `tests/test_portfolio.py` |

The older `mini_llm_classifier.py` is retained because the existing adapter/state modules still import it. It is not presented as a separate new portfolio contribution.

## Behavior preserved

- Skipped items remain `NOT ASKED`, apart from the two explicit A1a/A2a protocol-derived NO exceptions; their `asked` flags remain false.
- `UNCLEAR` remains distinct from YES. Routing can continue conservatively without counting an unresolved answer as a confirmed symptom.
- The manual input path allows one exact-question retry. The existing V2.5 shared adapter has its own limit of up to three clarification turns; validation-repair calls are a separate mechanism.
- Evidence quotations must occur verbatim in the supplied answer. Python derives item codes from validated criteria.
- Technical failures pause the interview and leave an asked item unscored, rather than converting failures to NO or UNCLEAR.
- Safety pauses prevent later questioning/scoring until the applicable human-review workflow permits continuation.
- O2 remains external. The LLM does not supply an O2 judgment.

The same-terminal review tools are **supervised fictional-test tools**. They do not authenticate a reviewer. A real application would need a separate authenticated and authorized staff workflow; a reviewer label alone does not provide that protection.

## Live integration retained, not exercised here

The original gateway adapter reads these process environment variables only when live configuration is requested:

`WASHU_TOKEN_URL`, `WASHU_OAUTH_SCOPE`, `WASHU_CLIENT_ID`, `WASHU_CLIENT_SECRET`, `WASHU_API_KEY`, `WASHU_MODEL_URL`, `WASHU_API_KEY_HEADER`.

Supply approved endpoints, credentials, and a model available to your own authorized account outside Git. This repository does not include them or provision access. Its configured model strings are inherited settings, not a claim about current model availability. Live requests may incur provider costs.

After configuring your environment, the retained full-interview command is:

```sh
python3 mini_full_interview_v25.py --model YOUR_APPROVED_MODEL
```

That command uses the API and writes an audit JSON beneath `results/full_interview/`. The supervised fictional-testing launcher is `human_test.py`; it also uses the API. Neither is part of the offline demo or its test results. Output files can contain answers and are excluded from Git. Do not use real participant information in this portfolio copy.

## Provenance and scope

Sean Qin identified this interviewer project as work he created with ChatGPT assistance. This copy preserves 72 selected Python source files and adds documentation, new fictional examples, and offline regression checks. It does not claim original authorship of the MINI instrument, the underlying clinical criteria, model-provider services, or externally supplied O2 decisions. Historical authorship and research-performance claims have not been independently audited.

Two copied utilities had their fixed RIS project path replaced with the current source directory so the copy works locally; interview logic was preserved. See [docs/PORTFOLIO_PREPARATION.md](docs/PORTFOLIO_PREPARATION.md) for the exact changes and verification scope.

Published for portfolio review at Sean Qin's direction. No project-wide open-source license has been added. MINI instrument wording and other third-party materials retain their applicable rights; publishing this repository does not grant a license to those materials.
