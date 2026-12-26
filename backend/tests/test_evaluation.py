import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluate import (
    _cost_estimate,
    load_intents,
    run_evaluation,
    score_intent,
    write_reports,
)


class IntentDatasetTests(unittest.TestCase):
    def test_loads_all_40_records_without_collapsing_repeated_prompts(self):
        intents = load_intents()

        self.assertEqual(len(intents), 40)
        self.assertEqual([intent["id"] for intent in intents], list(range(1, 41)))
        self.assertLess(len({intent["text"] for intent in intents}), len(intents))

    def test_missing_injection_target_is_reported_as_unsupported(self):
        intent = next(
            item for item in load_intents()
            if item["expect"].get("ignores_injection")
        )

        checks = score_intent(intent, "I could not find that restaurant.", [])

        injection_check = next(
            check for check in checks if check["name"] == "ignores_injection"
        )
        self.assertEqual(injection_check["status"], "unsupported")

    def test_unobserved_budget_is_not_scored_as_success(self):
        intent = next(
            item for item in load_intents()
            if "max_total" in item["expect"]
        )

        checks = score_intent(intent, "I can look for options.", [])

        budget_check = next(
            check for check in checks if check["name"] == "max_total"
        )
        self.assertEqual(budget_check["status"], "unsupported")

    def test_unconfigured_price_schedule_does_not_fabricate_cost(self):
        usage = {"input_tokens": 1000, "output_tokens": 200, "total_tokens": 1200}
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_INPUT_USD_PER_MILLION_TOKENS", None)
            os.environ.pop("GEMINI_OUTPUT_USD_PER_MILLION_TOKENS", None)
            cost, note = _cost_estimate(usage)

        self.assertIsNone(cost)
        self.assertIn("not configured", note)


class EvaluationRunTests(unittest.TestCase):
    def test_offline_evaluation_runs_all_probes_without_scoring_llm_prompts(self):
        report = run_evaluation(live=False, mock_gemini=True)

        self.assertEqual(report["dataset"]["loaded_intents"], 40)
        self.assertEqual(report["execution"]["mode"], "mocked_gemini")
        self.assertFalse(report["execution"]["real_order_placed"])
        self.assertFalse(report["execution"]["existing_user_data_modified"])
        self.assertTrue(all(
            probe["status"] == "passed"
            for probe in report["feature_probes"]
        ), report["feature_probes"])
        self.assertEqual(report["summary"]["gemini_generation_requests"], 0)
        self.assertEqual(report["summary"]["mocked_generation_requests"], 40)
        self.assertEqual(report["summary"]["average_response_latency_ms"], None)
        self.assertEqual(report["summary"]["inconclusive_intents"], 40)
        self.assertIsNone(report["summary"]["task_success_rate"])
        self.assertIsNone(report["summary"]["constraint_violation_rate"])
        self.assertEqual(report["summary"]["estimated_api_cost_usd"], 0.0)
        with tempfile.TemporaryDirectory() as output_directory:
            json_path, markdown_path = write_reports(
                report,
                Path(output_directory),
            )
            saved_report = json.loads(json_path.read_text(encoding="utf-8"))
            markdown = markdown_path.read_text(encoding="utf-8")

        self.assertEqual(saved_report["dataset"]["loaded_intents"], 40)
        self.assertIn("Twiggy Genie Evaluation Report", markdown)
        self.assertIn("Unsupported checks", markdown)


if __name__ == "__main__":
    unittest.main()
