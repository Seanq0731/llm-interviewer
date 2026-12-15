"""Run the original Module A interview with its accepted free-text adapters."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path

from mini_depression_interviewer import run_interview
from mini_shared_interview_v25 import SharedInterviewAdapterV25

DEFAULT_MODEL = "gpt-6-luna"


def build_full_interview_adapters(model=DEFAULT_MODEL, client=None):
    """Reuse one existing authenticated client for both accepted extractors."""
    from washu_model_adapter import WashUApiClient, WashUConfig
    from mini_llm_classifier_v25 import build_washu_classifier_v25
    from mini_a6a_count_classifier_v25 import build_washu_a6a_classifier
    if client is None:
        client = WashUApiClient(WashUConfig.from_env())
    binary = build_washu_classifier_v25(Path(__file__).resolve().parent, model=model, client=client)
    count = build_washu_a6a_classifier(model=model, client=client)
    return binary, count


def run_full_interview(
    answer_provider=input, display=print, return_state=False,
    classifier=None, count_classifier=None, model_name=DEFAULT_MODEL,
    o2_summary=None, include_a3g=False, safety_checker=None,
):
    """Use original routing, manual gates and external O2 handling unchanged."""
    if classifier is None and count_classifier is None:
        if include_a3g:
            from washu_model_adapter import WashUApiClient, WashUConfig
            from mini_response_safety_v25 import build_response_safety_checker
            client = WashUApiClient(WashUConfig.from_env())
            classifier, count_classifier = build_full_interview_adapters(model=model_name, client=client)
            if safety_checker is None:
                safety_checker = build_response_safety_checker(model=model_name, client=client)
        else:
            classifier, count_classifier = build_full_interview_adapters(model=model_name)
    if classifier is None or count_classifier is None:
        raise ValueError("Provide both binary/history and count classifiers, or neither")
    if include_a3g and safety_checker is None:
        raise ValueError("A3g free-text mode requires the independent response safety checker")
    state, result = run_interview(
        answer_provider=answer_provider, display=display, return_state=True,
        include_a6a=True, o2_summary=o2_summary,
        criteria_adapter=SharedInterviewAdapterV25(classifier, include_a3g=include_a3g),
        history_classifier=classifier, a6a_classifier=count_classifier,
        model_name=model_name, safety_checker=safety_checker,
    )
    result["criteria_sessions"] = deepcopy(getattr(state, "criteria_sessions", {}))
    result["safety_checks"] = deepcopy(getattr(state, "safety_checks", []))
    result["interview_mode"] = {
        "model_name": model_name,
        "manual_items": ["PAST_CLARIFICATION"] + ([] if include_a3g else ["A3g_CURRENT", "A3g_PAST"]),
        "a3g_free_text": include_a3g,
    }
    return (state, result) if return_state else result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--output", help="Audit JSON path inside this project")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = Path(args.output) if args.output else Path("results/full_interview") / (stamp + ".json")
    path = (root / path).resolve()
    try:
        path.relative_to(root)
    except ValueError:
        parser.error("The audit output must stay inside LLM Interviewer")
    if path.exists():
        parser.error("Choose a new audit output path")
    result = run_full_interview(model_name=args.model, include_a3g=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation preserves an earlier run even if names collide.
    with path.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print("Interview stopped at:", result["next_item"])
    print("Audit saved:", path.relative_to(root))


if __name__ == "__main__":
    main()
