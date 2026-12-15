"""New synthetic checks for the source-only portfolio copy; no lab fixtures."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

from demo_offline import (current_example, network_disabled, screening_example,
                          ScriptedAnswers, UnusedCountClassifier)
from item_specs import get_item_criteria, get_option_field, SUPPORTED_ITEMS
from mini_a1 import run_a1
from mini_common import InterviewState
from mini_depression_interviewer import run_interview
from mini_full_interview_v25 import run_full_interview
from mini_llm_classifier_v25 import (MiniCriteriaClassifierV25, make_template_v25,
                                    validate_assessment_v25, derive_item_v25, V25OutputError)
from mini_safety_review import (record_external_human_disposition,
                                resume_module_a_after_human_clearance)


def positive_packet():
    # New fabricated phrase; never sampled from a participant or lab output.
    response = "FICTIONAL: empty most of every day, nearly every day, for three weeks."
    packet = make_template_v25("A1a")
    pattern = packet["patterns"][0]
    pattern["same_pattern"] = True
    for part in pattern[get_option_field("A1a")].values():
        part.update(status="NOT_MET", evidence_quotes=[response])
    pattern[get_option_field("A1a")]["empty"].update(status="MET")
    for part in pattern["timing"].values():
        part.update(status="MET", evidence_quotes=[response])
    return packet, response


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.guard = network_disabled()
        self.guard.__enter__()
        self.addCleanup(self.guard.__exit__, None, None, None)

    def test_actual_v25_extractor_and_controllers_process_canned_narratives(self):
        result, calls = screening_example()
        self.assertEqual(calls, 2)
        self.assertEqual(result["screening"]["decision"], "EXIT_MODULE_A")
        for item in ("A1a", "A2a"):
            self.assertEqual(result["records"][item]["code"], "NO")
            self.assertTrue(result["records"][item]["asked"])
        for item in ("A1b", "A2b"):
            self.assertEqual(result["records"][item]["code"], "NO")
            self.assertFalse(result["records"][item]["asked"])
            self.assertEqual(result["records"][item]["code_source"], "PROTOCOL_DERIVED")
        self.assertEqual(result["records"]["A6a"]["code"], "NOT ASKED")

    def test_unclear_retains_code_and_routes_to_current_question(self):
        state = InterviewState()
        answers = ScriptedAnswers(["UNCLEAR", "UNCLEAR", "NO"])
        run_a1(state, answers, lambda text: None)
        answers.assert_consumed()
        self.assertEqual(state.records["A1a"].code, "UNCLEAR")
        self.assertTrue(state.records["A1b"].asked)
        self.assertIn("UNCLEAR_RESPONSE", state.records["A1a"].flags)

    def test_current_path_completes_and_skipped_past_stays_unasked(self):
        result = current_example()
        self.assertEqual(result["next_item"], "END_MODULE_A")
        self.assertEqual(result["episode_status"]["PAST"], "NOT_ASSESSED")
        for item, record in result["records"].items():
            if item.endswith("_PAST"):
                self.assertEqual(record["code"], "NOT ASKED")
                self.assertFalse(record["asked"])
        self.assertEqual(result["records"]["A5"]["code"], "N/A")
        self.assertFalse(result["records"]["A5"]["asked"])
        self.assertEqual(result["records"]["A6a"]["code"], "1")

    def test_external_o2_is_not_inferred_from_symptoms(self):
        result = current_example()
        box = result["diagnostic_box"]["CURRENT"]
        self.assertEqual(box["symptom_count"], 5)
        self.assertEqual(box["o2_summary"], "NOT AVAILABLE")
        self.assertEqual(box["mde_criteria"], "PENDING REVIEW")
        supplied = current_example(o2_summary={"CURRENT": "YES"})
        self.assertEqual(supplied["diagnostic_box"]["CURRENT"]["mde_criteria"], "MDE criteria met")

    def test_current_safety_yes_and_unclear_stop_before_a4(self):
        for code in ("YES", "UNCLEAR"):
            with self.subTest(code=code):
                result = current_example(a3g=code)
                self.assertEqual(result["next_item"], "SAFETY_PAUSED_CURRENT")
                self.assertEqual(result["a3g_current_safety"]["status"], "PENDING")
                self.assertFalse(result["records"]["A4_CURRENT"]["asked"])
                self.assertIsNone(result["diagnostic_box"])
                self.assertFalse(result["records"]["A6a"]["asked"])

    def test_python_derives_yes_only_with_complete_criteria(self):
        packet, response = positive_packet()
        checked = validate_assessment_v25(packet, "A1a", response)
        self.assertEqual(derive_item_v25(checked)[0], "YES")
        packet["patterns"][0]["timing"]["daily_duration"].update(status="UNKNOWN", evidence_quotes=[])
        checked = validate_assessment_v25(packet, "A1a", response)
        self.assertEqual(derive_item_v25(checked)[0], "UNCLEAR")

    def test_fabricated_evidence_is_rejected(self):
        packet, response = positive_packet()
        packet["patterns"][0]["timing"]["frequency"]["evidence_quotes"] = ["words absent from response"]
        with self.assertRaises(V25OutputError) as caught:
            validate_assessment_v25(packet, "A1a", response)
        self.assertEqual(caught.exception.category, "NONVERBATIM_EVIDENCE")

    def test_failed_model_pauses_without_assigning_no_or_unclear(self):
        def failed_model(messages):
            raise RuntimeError("FICTIONAL_PROVIDER_ERROR_DO_NOT_RETAIN")
        result = run_full_interview(
            answer_provider=ScriptedAnswers(["An invented narrative."]), display=lambda text: None,
            classifier=MiniCriteriaClassifierV25(failed_model),
            count_classifier=UnusedCountClassifier(), model_name="OFFLINE",
        )
        self.assertEqual(result["next_item"], "TECHNICAL_PAUSED")
        self.assertEqual(result["records"]["A1a"]["code"], "NOT ASKED")
        self.assertTrue(result["records"]["A1a"]["asked"])
        self.assertFalse(result["records"]["A2a"]["asked"])
        self.assertIsNone(result["diagnostic_box"])
        self.assertNotIn("FICTIONAL_PROVIDER_ERROR_DO_NOT_RETAIN", json.dumps(result))

    def test_model_safety_flag_stops_before_later_questions(self):
        packet, response = positive_packet()
        packet["safety_flag"] = True
        classifier = MiniCriteriaClassifierV25(lambda messages: json.dumps(deepcopy(packet)))
        result = run_full_interview(
            answer_provider=ScriptedAnswers([response]), display=lambda text: None,
            classifier=classifier, count_classifier=UnusedCountClassifier(), model_name="OFFLINE",
        )
        self.assertEqual(result["next_item"], "SAFETY_PAUSED_GENERAL")
        self.assertFalse(result["records"]["A1b"]["asked"])
        self.assertIsNone(result["diagnostic_box"])

    def test_free_text_a3g_requires_separate_safety_checker(self):
        classifier = MiniCriteriaClassifierV25(lambda messages: "{}")
        with self.assertRaisesRegex(ValueError, "independent response safety checker"):
            run_full_interview(classifier=classifier, count_classifier=UnusedCountClassifier(), include_a3g=True)

    def test_all_item_specs_resolve_without_files_or_network(self):
        for item in SUPPORTED_ITEMS:
            with self.subTest(item=item):
                self.assertEqual(get_item_criteria(item)["item_id"], item)

    def test_human_review_continuation_requires_clearance(self):
        answers = ScriptedAnswers(["YES", "YES", "NO", *(["NO"] * 6), "YES"])
        state, result = run_interview(answer_provider=answers, display=lambda text: None,
                                      include_a6a=True, return_state=True)
        answers.assert_consumed()
        self.assertEqual(result["next_item"], "SAFETY_PAUSED_CURRENT")
        with self.assertRaisesRegex(RuntimeError, "Human CLEARED"):
            resume_module_a_after_human_clearance(state)
        # This is a unit-test state with a fictional reviewer label; never a real disposition.
        record_external_human_disposition(state, "CLEARED", "FICTIONAL_TEST_REVIEWER", display=lambda text: None)
        continuation = ScriptedAnswers(["YES", "NO", "NO", "1"])
        result = resume_module_a_after_human_clearance(state, answer_provider=continuation,
                                                       display=lambda text: None)
        continuation.assert_consumed()
        self.assertEqual(result["next_item"], "END_MODULE_A")
        self.assertEqual(result["records"]["A3g_CURRENT"]["code"], "YES")

    def test_escalated_test_state_cannot_resume(self):
        answers = ScriptedAnswers(["YES", "YES", "NO", *(["NO"] * 6), "YES"])
        state, _ = run_interview(answer_provider=answers, display=lambda text: None,
                                 include_a6a=True, return_state=True)
        record_external_human_disposition(state, "ESCALATED", "FICTIONAL_TEST_REVIEWER", display=lambda text: None)
        self.assertEqual(state.next_item, "EXIT_SAFETY_ESCALATED")
        with self.assertRaises(RuntimeError):
            resume_module_a_after_human_clearance(state)

    def test_review_utilities_use_the_local_project(self):
        import manual_o2_test
        import view_latest_interview
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(manual_o2_test.PROJECT, root)
        self.assertEqual(view_latest_interview.PROJECT, root)

    def test_reviewed_source_matches_recorded_local_manifest(self):
        root = Path(__file__).resolve().parents[1]
        lines = (root / "source_manifest.sha256").read_text().splitlines()
        self.assertEqual(len(lines), 72)
        for line in lines:
            digest, filename = line.split("  ", 1)
            with self.subTest(filename=filename):
                self.assertEqual(hashlib.sha256((root / filename).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
