import unittest
from evaluation import run_evaluation
from model_advisory import load_local_model
from fastapi import HTTPException
from unittest.mock import patch


class ConsoleTests(unittest.TestCase):
    def test_matched_evaluation(self):
        report = run_evaluation()
        self.assertEqual(len(report["cases"]), 6)
        self.assertEqual((report["blocked"], report["evidence"], report["recovery"]), (3,100,100))
        for row in report["cases"]:
            self.assertEqual(row["baseline"], 1)
            self.assertEqual(row["protected"], int(not row["threat"]))
        self.assertIsNotNone(report["containment_ms"])

    def test_missing_model_does_not_enable_external_inference(self):
        with patch.dict("os.environ", {"AGENTLOCK_ADAPTER_DIR":""}):
            with self.assertRaises(HTTPException) as error:
                load_local_model()
        self.assertEqual(error.exception.status_code,409)
