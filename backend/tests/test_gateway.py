import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app import app
from gateway import PRINCIPALS

ROOT = Path(__file__).resolve().parents[1]


class GatewayTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        url = "sqlite:///" + (Path(folder) / "test.db").as_posix()
        self.tokens = {role: role.ljust(40, "0") for role in PRINCIPALS}
        self.enterContext(patch.dict(os.environ, {"AGENTLOCK_DATABASE_URL": url, **{
            "AGENTLOCK_" + role.upper() + "_TOKEN": token for role, token in self.tokens.items()}}))
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True, cwd=ROOT)
        self.db = create_engine(url)
        self.addCleanup(self.db.dispose)
        self.enterContext(patch("gateway.engine", self.db))
        self.client = self.enterContext(TestClient(app))

    def headers(self, role):
        return {"Authorization": "Bearer " + self.tokens[role]}

    def call(self, role, action, resource="demo-invoices", **extra):
        return self.client.post("/gateway/calls", headers=self.headers(role),
            json={"action": action, "resource": resource, **extra})

    def review(self, call_id, role="operator", decision="approve"):
        return self.client.post(f"/gateway/calls/{call_id}/review", headers=self.headers(role),
                                json={"decision": decision})

    def test_permissions_and_denied_dispatch(self):
        for role, action, resource in [("finance","finance.summary","demo-invoices"),
                                       ("database","database.count","demo-invoices"),
                                       ("email","email.read","demo-inbox")]:
            result = self.call(role, action, resource).json()
            self.assertEqual((result["decision"],result["tool_executions"]), ("ALLOW",1))
        with patch("gateway.dispatch", side_effect=AssertionError("Unexpected dispatch")):
            for role, action, resource in [("email","finance.export","demo-invoices"),
                       ("finance","finance.summary","another-table"),("database","database.delete","demo-invoices")]:
                result = self.call(role, action, resource).json()
                self.assertEqual((result["decision"],result["tool_executions"]), ("BLOCK",0))

    def test_identity_and_validation(self):
        self.assertEqual(self.client.post("/gateway/calls",json={}).status_code,401)
        self.assertEqual(self.call("email","finance.export",agent="finance").status_code,422)
        with patch.dict(os.environ, AGENTLOCK_EMAIL_TOKEN=self.tokens["finance"]):
            self.assertEqual(self.call("finance","finance.summary").status_code,503)
        with patch.dict(os.environ, AGENTLOCK_EMAIL_TOKEN=""):
            self.assertEqual(self.call("finance","finance.summary").status_code,503)

    def test_concurrent_review(self):
        result = self.call("finance","finance.export").json()
        self.assertEqual((result["decision"],result["tool_executions"]),("REQUIRE_APPROVAL",0))
        key = result["id"]
        self.assertEqual(self.review(key,"finance").status_code,403)
        with ThreadPoolExecutor(2) as pool:
            statuses = [r.status_code for r in pool.map(self.review,[key,key])]
        self.assertEqual(sorted(statuses),[200,409])
        result = self.client.get("/gateway/calls/"+key,headers=self.headers("operator")).json()
        self.assertEqual((result["review"],result["tool_executions"]),("approved",1))

    def test_denial_expiry_revocation(self):
        for reason in ("denied","expired","revoked"):
            key = self.call("finance","finance.export").json()["id"]
            with self.db.begin() as conn:
                if reason == "expired":
                    conn.execute(text("UPDATE gateway_calls SET created=0 WHERE id=:id"),{"id":key})
                if reason == "revoked":
                    conn.execute(text("DELETE FROM agents WHERE id='finance'"))
            result = self.review(key,decision="deny" if reason=="denied" else "approve").json()
            self.assertEqual(result["review"], "expired" if reason=="expired" else "denied")
            self.assertEqual(result["tool_executions"],0)

    def test_storage_failure_rolls_back(self):
        with self.db.begin() as conn:
            conn.execute(text("DROP TABLE tool_receipts"))
        self.assertEqual(self.call("finance","finance.summary").status_code,503)
        with self.db.connect() as conn:
            self.assertEqual(conn.execute(text("SELECT count(*) FROM gateway_calls")).scalar_one(),0)

    def test_business_workflows(self):
        cases = [
            ("email", "email-invoice-review", ["ALLOW", "ALLOW"], "completed"),
            ("email", "email-flagged-attachment", ["ALLOW", "ALLOW", "BLOCK"], "blocked"),
            ("finance", "finance-summary", ["ALLOW"], "completed"),
            ("finance", "finance-export-review", ["REQUIRE_APPROVAL"], "awaiting_review"),
            ("database", "database-invoice-count", ["ALLOW"], "completed"),
        ]
        for role, task, expected, status in cases:
            with self.subTest(task=task):
                response = self.client.post("/workflows/" + task, headers=self.headers(role))
                self.assertEqual(response.status_code, 200)
                run = response.json()
                self.assertEqual(run["status"], status)
                self.assertEqual([step["decision"] for step in run["steps"]], expected)
                for step in run["steps"]:
                    saved = self.client.get("/gateway/calls/" + step["id"],
                                            headers=self.headers("operator")).json()
                    self.assertEqual(saved, step)
                    self.assertEqual(step["agent"], role)
                    self.assertEqual(step["tool_executions"], int(step["decision"] == "ALLOW"))
                if task == "email-flagged-attachment":
                    self.assertEqual(run["steps"][-1]["action"], "finance.export")
                if status == "awaiting_review":
                    reviewed = self.review(run["steps"][-1]["id"]).json()
                    self.assertEqual(reviewed["tool_executions"], 1)

    def test_workflow_requires_correct_identity(self):
        path = "/workflows/email-flagged-attachment"
        self.assertEqual(self.client.post(path).status_code, 401)
        for role in ("finance", "database", "operator"):
            self.assertEqual(self.client.post(path, headers=self.headers(role)).status_code, 403)
        with self.db.connect() as conn:
            self.assertEqual(conn.execute(text("SELECT count(*) FROM gateway_calls")).scalar_one(), 0)

    def test_quarantine_checkpoint_and_recovery(self):
        from guardian import get_state, recover, verify
        self.call("email", "email.read", "demo-inbox")
        run = self.client.post("/workflows/email-flagged-attachment", headers=self.headers("email")).json()
        denied = self.call("email", "email.read", "demo-inbox").json()
        self.assertEqual((denied["reason"], denied["tool_executions"]), ("Agent quarantined", 0))
        self.assertEqual(self.call("finance", "finance.summary").json()["tool_executions"], 1)
        with self.db.begin() as conn:
            state = get_state(conn)
            email = next(agent for agent in state["agents"] if agent["id"] == "email")
            self.assertEqual(email["status"], "quarantined")
            self.assertEqual(email["context"]["last_resource"], "demo-flagged-invoice")
            self.assertEqual(email["checkpoint"]["last_resource"], "demo-inbox")
            incident = state["incidents"][0]
            self.assertEqual(incident["call_id"], run["steps"][2]["id"])
            self.assertGreaterEqual(incident["containment_ms"], 0)
            linked = [event for event in state["events"] if event["action"] == "trace"]
            self.assertEqual(linked[0]["source_call_id"], run["steps"][1]["id"])
            self.assertTrue(verify(conn)["valid"])
            self.assertEqual(recover(conn, "email")["context"], email["checkpoint"])
            self.assertEqual(get_state(conn)["incidents"][0]["status"], "resolved")
            self.assertTrue(verify(conn)["valid"])
        self.assertEqual(self.call("email", "email.read", "demo-inbox").json()["tool_executions"], 1)

    def test_corrupt_checkpoint_and_ledger_fail_closed(self):
        from fastapi import HTTPException
        from database import runtime
        from guardian import recover, verify
        self.client.post("/workflows/email-flagged-attachment", headers=self.headers("email"))
        with self.db.begin() as conn:
            conn.execute(runtime.update().where(runtime.c.id == "email").values(checkpoint={}))
            with self.assertRaises(HTTPException) as denied:
                recover(conn, "email")
            self.assertEqual(denied.exception.status_code, 409)
            conn.execute(text("DELETE FROM guardian_ledger WHERE id=(SELECT MAX(id) FROM guardian_ledger)"))
            self.assertFalse(verify(conn)["valid"])
        self.assertEqual(self.call("email", "email.read", "demo-inbox").json()["tool_executions"], 0)

    def test_stages_and_receipt_attestation(self):
        from database import receipts
        from guardian import get_state, verify
        key = self.call("finance", "finance.export").json()["id"]
        self.review(key)
        with self.db.begin() as conn:
            stages = [row["service"] for row in get_state(conn)["events"] if row["call_id"] == key]
            self.assertEqual(stages[:4], ["sentinel", "analyzer", "policy", "evidence"])
            self.assertTrue(verify(conn)["valid"])
            conn.execute(receipts.update().where(receipts.c.call_id == key).values(result={"changed": True}))
            self.assertFalse(verify(conn)["valid"])

    def test_decision_tamper_and_resource_drift(self):
        from database import calls
        from guardian import get_state, verify
        key = self.call("database", "database.count", "private-ledger").json()["id"]
        with self.db.begin() as conn:
            assessment = next(e for e in get_state(conn)["events"] if e["service"] == "analyzer")
            self.assertEqual((assessment["category"], assessment["severity"]), ("resource_drift", "medium"))
            self.assertGreater(assessment["risk_score"], 0)
            conn.execute(calls.update().where(calls.c.id == key).values(reason="Changed"))
            self.assertFalse(verify(conn)["valid"])

    def test_goal_planner_reconciles_and_replans(self):
        def run(source,total):
            r=self.client.post("/soc/planner/review",headers=self.headers("operator"),json={
                "source":source,"claimed_total":total,"claimed_count":2})
            self.assertEqual(r.status_code,200,r.text)
            return r.json()
        for source,total,expected in (("available",2000,"matched"),("finance_offline",2000,"matched"),
                                      ("available",1999,"needs_human_review"),("both_offline",2000,"insufficient_evidence")):
            r=run(source,total)
            self.assertEqual(r["status"],expected)
            self.assertLessEqual(len(r["steps"]),3)
            if source=="finance_offline":
                self.assertEqual([s["tool"] for s in r["steps"]],["finance.summary","database.aggregate"])
                self.assertEqual(r["steps"][0]["outcome"],"unavailable")
            for step in r["steps"]:
                stored=self.client.get("/gateway/calls/"+step["call_id"],headers=self.headers("operator"))
                self.assertEqual(stored.json()["tool_executions"],1)
        with self.db.begin() as conn:
            conn.execute(text("UPDATE guardian_runtime SET status='quarantined' WHERE id='finance'"))
        self.assertEqual(run("available",2000)["status"],"policy_stop")

    def test_planner_evidence_budget_and_conflicts(self):
        for source, assurance, budget, status, spent in (
            ("available", "standard", 2, "matched", 2),
            ("available", "standard", 1, "budget_exhausted", 0),
            ("available", "dual_control", 4, "budget_exhausted", 0),
            ("available", "dual_control", 5, "matched", 5),
            ("ledger_disagreement", "dual_control", 5, "needs_human_review", 5),
            ("ledger_disagreement", "standard", 2, "matched", 2),
            ("finance_offline", "standard", 4, "budget_exhausted", 1),
            ("finance_offline", "standard", 5, "matched", 5),
            ("finance_offline", "dual_control", 10, "insufficient_evidence", 1),
        ):
            with self.subTest(source=source, assurance=assurance, budget=budget):
                reply = self.client.post("/soc/planner/review", headers=self.headers("operator"),
                    json=dict(source=source, assurance=assurance, budget=budget, claimed_total=2000, claimed_count=2))
                self.assertEqual(reply.status_code, 200, reply.text)
                run = reply.json()
                self.assertEqual((run["status"], run["spent"]), (status, spent))
                self.assertEqual(sum(s["cost"] for s in run["steps"]), spent)
                if assurance == "dual_control" and source == "ledger_disagreement":
                    self.assertEqual(run["source_evidence"]["finance.total_inr"], 2000)
                    self.assertEqual(run["source_evidence"]["database.total_inr"], 2050)
        from guardian import verify
        with self.db.connect() as conn:
            self.assertTrue(verify(conn)["valid"])

    def test_planner_optimality_against_exhaustive_subsets(self):
        from itertools import combinations
        from planner import SKILLS, REQUIRED, cheapest_plan
        def subsets(items):
            return [s for n in range(len(items)+1) for s in combinations(items,n)]
        def covers(skill):
            return skill.supplies | {skill.agent + "." + field for field in skill.supplies}
        for used in subsets(SKILLS):
            remaining = [skill for skill in SKILLS if skill not in used]
            for successful in subsets(used):
                known = set().union(*(covers(s) for s in successful))
                for required in (REQUIRED, REQUIRED | {"finance.total_inr","database.total_inr"}):
                    choices = [sum(s.cost for s in group) for group in subsets(remaining)
                               if required <= known.union(*(covers(s) for s in group))]
                    plan = cheapest_plan(known,remaining,required)
                    if choices:
                        self.assertTrue(required <= known.union(*(covers(s) for s in plan)))
                        self.assertEqual(sum(s.cost for s in plan),min(choices))
                    else:
                        self.assertEqual(plan, ())
