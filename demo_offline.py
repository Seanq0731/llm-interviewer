"""Fictional, deterministic portfolio examples. No credentials or network calls."""
from contextlib import contextmanager
from copy import deepcopy
import json
from unittest.mock import patch

from item_specs import get_option_field
from mini_depression_interviewer import run_interview
from mini_full_interview_v25 import run_full_interview
from mini_llm_classifier_v25 import MiniCriteriaClassifierV25, make_template_v25


@contextmanager
def network_disabled():
    """Fail immediately if an offline example attempts an HTTP/socket connection."""
    with patch("urllib.request.urlopen", side_effect=AssertionError("Offline: HTTP disabled")), \
         patch("socket.socket.connect", side_effect=AssertionError("Offline: sockets disabled")), \
         patch("socket.create_connection", side_effect=AssertionError("Offline: sockets disabled")):
        yield


class ScriptedAnswers:
    def __init__(self, answers):
        self.answers = list(answers)
        self.index = 0

    def __call__(self, prompt):
        if self.index >= len(self.answers):
            raise AssertionError("Unexpected extra interview question")
        answer = self.answers[self.index]
        self.index += 1
        return answer

    def assert_consumed(self):
        if self.index != len(self.answers):
            raise AssertionError("The example did not consume its scripted answers")


SCREENING_ANSWERS = (
    "In this invented example, I have never felt depressed, down, sad, empty, or hopeless.",
    "In this invented example, I have never lost interest or enjoyment in my usual activities.",
)


class FictionalScreeningModel:
    """A two-case fixture, NOT an NLP model or replacement for the live classifier.

    The real V2.5 parser, evidence validation, Python scoring and interview
    controllers process these canned extraction packets. Unknown inputs fail.
    """
    def __init__(self):
        self.calls = 0

    def __call__(self, messages):
        packet = json.loads(messages[-1]["content"])
        item = packet["item_id"]
        expected = {"A1a": SCREENING_ANSWERS[0], "A2a": SCREENING_ANSWERS[1]}
        if packet["task"] != "V25_CLASSIFY" or packet["participant_response"] != expected.get(item):
            raise AssertionError("This fixture only supports the two fictional screening answers")
        self.calls += 1
        result = make_template_v25(item)
        pattern = result["patterns"][0]
        pattern["context"] = "Wholly fictional lifetime screening example"
        pattern["same_pattern"] = True
        for part in pattern[get_option_field(item)].values():
            part.update(status="NOT_MET", evidence_quotes=[expected[item]])
        result["reason"] = "The fictional response explicitly denies the item symptom."
        return json.dumps(result)


class UnusedCountClassifier:
    def classify_response(self, *args, **kwargs):
        raise AssertionError("The screening-exit example must never reach the count classifier")


def screening_example():
    model = FictionalScreeningModel()
    answers = ScriptedAnswers(SCREENING_ANSWERS)
    with network_disabled():
        result = run_full_interview(
            answer_provider=answers, display=lambda text: None,
            classifier=MiniCriteriaClassifierV25(model),
            count_classifier=UnusedCountClassifier(), model_name="OFFLINE_CANNED_FIXTURE",
        )
    answers.assert_consumed()
    return result, model.calls


def current_example(a3g="NO", o2_summary=None):
    # Entirely invented pre-coded responses. Four A3 symptoms plus A1b = five.
    # No A3e example is requested because the fictional A3e answer is NO.
    answers = ["YES", "YES", "NO", "YES", "YES", "YES", "YES", "NO", "NO", a3g]
    if a3g == "UNCLEAR":
        answers.append("UNCLEAR")  # Preserve the original manual one-retry rule.
    if a3g == "NO":
        answers.extend(["YES", "NO", "NO", "1"])  # A4, distinct past, history, A6a.
    provider = ScriptedAnswers(answers)
    with network_disabled():
        result = run_interview(answer_provider=provider, display=lambda text: None,
                               include_a6a=True, o2_summary=deepcopy(o2_summary))
    provider.assert_consumed()
    return result


def main():
    screening, calls = screening_example()
    completed = current_example()
    paused = current_example(a3g="YES")
    print("FICTIONAL OFFLINE DEMONSTRATION — no live model or clinical validation")
    print("Free-text screening:", screening["next_item"], "| canned model calls:", calls)
    print("Manual complete path:", completed["next_item"])
    print("Missing external O2:", completed["diagnostic_box"]["CURRENT"]["mde_criteria"])
    print("Safety-trigger path:", paused["next_item"], "| A4 asked:", paused["records"]["A4_CURRENT"]["asked"])
    print("HTTP/socket access blocked. No interview files written.")


if __name__ == "__main__":
    main()
