"""Interpret A5_HISTORY with the shared V2.5 engine and preserve history codes."""
from dataclasses import dataclass

from mini_a5_history import A5_HISTORY_QUESTION
from mini_llm_classifier_v25 import derive_item_v25, validate_assessment_v25


@dataclass(frozen=True)
class A5HistoryInterpretation:
    code: str
    shared_code: str
    off_topic: bool
    safety_flag: bool
    assessment: dict
    result: dict


def history_interpretation_from_result(result, response):
    """Map validated relevant uncertainty to UNSURE, never a technical failure."""
    if not isinstance(result, dict) or result.get("code") not in ("YES", "NO", "UNCLEAR"):
        raise ValueError("A5_HISTORY requires a successful shared classification")
    if result.get("error_category"):
        raise ValueError("A5_HISTORY classification has a technical error")
    assessment = result.get("assessment")
    validate_assessment_v25(assessment, "A5_HISTORY", str(response))
    shared_code = derive_item_v25(assessment)[0]
    if result["code"] != shared_code:
        raise ValueError("A5_HISTORY classification disagrees with Python scoring")
    code = shared_code
    if (
        shared_code == "UNCLEAR"
        and assessment["coverage_complete"]
        and not assessment["off_topic"]
        and not assessment["safety_flag"]
    ):
        code = "UNSURE"
    return A5HistoryInterpretation(
        code=code, shared_code=shared_code,
        off_topic=assessment["off_topic"], safety_flag=assessment["safety_flag"],
        assessment=assessment, result=result,
    )


def interpret_history_response(classifier, response):
    """Use the shared extractor; the original history handler owns retries/routing."""
    result = classifier.classify_response(
        "A5_HISTORY", A5_HISTORY_QUESTION, str(response), plan_followup=False,
    )
    return history_interpretation_from_result(result, str(response))
