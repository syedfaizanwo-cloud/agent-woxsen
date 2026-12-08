import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import tempfile
import json

from invoice_cases import parse_cases
from invoice_pilot import ImportStudy, checked_import, metrics, score_route, EXAMPLES
from pilot_review import assignment, human_metrics
from test_gateway import GatewayTests as _GatewayTests

# Reuse the real migrated database and authenticated test client without inheriting its tests.
class PilotTests(TestCase):
    setUpBase = _GatewayTests.setUp
    headers = _GatewayTests.headers
    def setUp(self):
        self.setUpBase()
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,AGENTLOCK_PILOT_HOME=folder))
        self.cases=(EXAMPLES/"example_cases.csv").read_text()
        self.labels=(EXAMPLES/"example_labels.csv").read_text()
    def study(self,**kw):
        return checked_import(ImportStudy(cases=self.cases,labels=self.labels,**kw))["study_id"]
    def test_gateway_case_isolation_and_single_paise_change(self):
        key=self.study()
        r=score_route(key)
        self.assertEqual(r["planner"]["caught"],3)
        a,b=r["cases"][:2]
        self.assertEqual((a["planner"],b["planner"]),("matched","needs_human_review"))
        def receipts(row):
            return [self.client.get("/gateway/calls/"+i,headers=self.headers("operator")).json()["result"] for i in row["receipts"]]
        x,y=receipts(a),receipts(b)
        self.assertEqual(x[0]["records_hash"],y[0]["records_hash"])
        self.assertNotEqual(x[1]["records_hash"],y[1]["records_hash"])
        self.assertEqual(y[1]["total_paise"]-x[1]["total_paise"],1)
        self.assertEqual([v["case_id"] for v in y],["C0002"]*2)
        self.assertEqual(r,score_route(key))
        self.assertEqual(r["cases"][2]["planner"],"matched")
        self.assertEqual(r["cases"][3]["planner"],"insufficient_evidence")
    def test_freeze_import_and_leakage(self):
        self.assertEqual(self.study(),self.study())
        for raw in [self.cases+self.cases.splitlines()[1],self.cases.replace("125000","12.5"),self.cases.replace("L2=","L1="),self.cases.replace("case_id,","case_id,label,")]:
            with self.assertRaises(ValueError): parse_cases(raw)
        with self.assertRaises(ValueError): self.study(kind="pilot",independent_labels=True)
        key=self.study()
        self.labels=self.labels.replace("C0001,valid","C0001,discrepancy")
        orig,changed=score_route(key),score_route(self.study())
        self.assertEqual([c["planner"] for c in orig["cases"]],[c["planner"] for c in changed["cases"]])
        self.assertNotEqual(orig["planner"]["recall"],changed["planner"]["recall"])
    def test_policy_budget_auth_and_denominators(self):
        from sqlalchemy import text
        self.assertEqual(self.client.post("/soc/invoice-pilot/freeze",json={}).status_code,401)
        budget=score_route(self.study(budget=4))
        self.assertTrue(all(c["planner"]=="budget_exhausted" and not c["receipts"] for c in budget["cases"]))
        self.assertEqual(budget["planner"]["precision"],"not available (0/0)")
        with self.db.begin() as conn:
            conn.execute(text("UPDATE guardian_runtime SET status='quarantined' WHERE id='finance'"))
        denied=score_route(self.study())
        self.assertTrue(all(c["planner"]=="policy_stop" and len(c["receipts"])==1 for c in denied["cases"]))
    def test_counterbalance_and_timing(self):
        ids=list(parse_cases(self.cases))
        a,b=[dict(assignment(ids,"seed",i)) for i in range(2)]
        self.assertEqual(set(a),set(ids))
        self.assertTrue(all(a[k]!=b[k] for k in ids))
        self.assertEqual(human_metrics([], {})["manual_minus_assisted_seconds"],None)
        data=[dict(reviewer="R001",items=[dict(state="submitted",arm=arm,case_id=k,answer="valid",seconds=s)
               for arm,k,s in [("manual","C0001",20),("assisted","C0002",8)]])]
        r=human_metrics(data,{"C0001":"valid","C0002":"discrepancy"})
        self.assertEqual(r["manual_minus_assisted_seconds"],12)
        self.assertEqual(r["arms"]["assisted"]["accuracy"],0)

del _GatewayTests
