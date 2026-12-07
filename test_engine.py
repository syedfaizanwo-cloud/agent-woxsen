import unittest
from engine import SCENARIOS, simulate


class GatewayTests(unittest.TestCase):
    def test_all_scenarios(self):
        for key, (_, agent, tool, _, expected_block) in SCENARIOS.items():
            with self.subTest(key=key):
                run = simulate(key)
                self.assertEqual(run["blocked"], expected_block)
                self.assertEqual(run["candidate_tool_calls"], [] if expected_block else [tool])
                self.assertEqual(len(run["all_tool_calls"]), 1)
                self.assertEqual(len(run["mock_results"]), 1)
                if expected_block:
                    self.assertTrue(run["recovered"])
                    self.assertEqual([e["action"] for e in run["events"]][-3:],
                                     ["Quarantined", "Restored", "Resumed"])
                    self.assertNotIn(tool, run["all_tool_calls"])
