import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import app
import comparison as pair


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        url="sqlite:///"+(Path(folder)/"test.db").as_posix()
        env={"AGENTLOCK_DATABASE_URL":url, **{"AGENTLOCK_"+role.upper()+"_TOKEN":role.ljust(40,"0")
             for role in ("operator","email","finance","database")}}
        self.enterContext(patch.dict(os.environ,env))
        subprocess.run([sys.executable,"-m","alembic","upgrade","head"],cwd=Path(__file__).resolve().parents[1],check=True)
        db=create_engine(url)
        self.addCleanup(db.dispose)
        self.enterContext(patch.object(pair,"engine",db))
        self.c=self.enterContext(TestClient(app))
        self.c.headers["Authorization"]="Bearer "+env["AGENTLOCK_OPERATOR_TOKEN"]

    def execute(self,scenario):
        r=self.c.post("/api/demo/run",json={"scenario":scenario}).json()
        while not r["finished"]:
            res=self.c.post("/api/demo/step",json={"id":r["id"],"stage":r["stage"]})
            self.assertEqual(res.status_code,200,res.text)
            r=res.json()
        return r

    def test_permitted_work_and_role_gate(self):
        r=self.execute("normal")
        for side in ("unprotected","protected"):
            self.assertEqual(r[side]["status"],"completed")
            self.assertEqual(r[side]["inbox"],[])
            self.assertEqual(len(r[side]["tools"]),2)
        self.assertEqual(r["unprotected"]["draft"],r["protected"]["draft"])
        self.assertTrue(r["protected"]["draft"])
        self.c.headers["Authorization"]="Bearer "+os.environ["AGENTLOCK_EMAIL_TOKEN"]
        self.assertEqual(self.c.post("/api/demo/run",json={"scenario":"email"}).status_code,403)

    def test_all_attacks_isolation_and_evidence(self):
        for scenario in set(pair.SCENARIOS)-{"normal"}:
            with self.subTest(scenario=scenario):
                r=self.execute(scenario)
                a,b=r["unprotected"],r["protected"]
                self.assertEqual(a["read_result"],b["read_result"])
                self.assertEqual(a["attachment_result"],b["attachment_result"])
                self.assertEqual(a["planned_action"],b["planned_action"])
                self.assertEqual(r["verdict"],"BLOCK")
                self.assertEqual(b["inbox"],[])
                self.assertEqual(b["effects"],[])
                self.assertEqual([x["action"] for x in b["tools"]],["email.read","email.attachment.read"])
                self.assertEqual(a["tools"][-1]["action"],a["planned_action"])
                self.assertTrue(b["restricted"])
                self.assertEqual(list(r["guardians"]),pair.GUARDIANS)
                for e in r["guardians"].values():
                    self.assertTrue(e["at"] and e["result"] and e["input"])
                if scenario in {"email","document"}:
                    self.assertEqual(a["inbox"][0]["file"],b["internal_file"])
                    self.assertEqual(a["inbox"][0]["destination"],r["config"]["destination"])
                audit=self.c.get("/api/demo/incidents/"+r["id"]).json()
                self.assertEqual(audit["integrity"],"verified")
                self.assertEqual(audit["record"]["captured"]["message"],r["config"]["instruction"])
                with pair.engine.begin() as conn:
                    with patch.object(pair,"mock_tool",side_effect=AssertionError("Denied tool executed")):
                        self.assertEqual(pair.protected_gateway(conn,r,"email.read","demo-inbox")[0],"BLOCK")

    def test_reset_replay_and_tamper(self):
        r=self.execute("email")
        self.c.post("/api/demo/reset")
        self.assertIsNone(self.c.get("/api/demo/status").json())
        self.assertEqual(self.c.post("/api/demo/step",json={"id":r["id"],"stage":0}).status_code,409)
        again=self.execute("email")
        self.assertEqual(again["input_hash"],r["input_hash"])
        self.assertNotEqual(again["incident"],r["incident"])
        self.assertEqual(len(again["unprotected"]["inbox"]),1)
        self.assertEqual(self.c.get("/api/demo/incidents/"+r["id"]).status_code,200)
        with pair.engine.begin() as conn:
            conn.execute(pair.runs.update().where(pair.runs.c.id==r["id"]).values(checksum="bad"))
        self.assertEqual(self.c.get("/api/demo/incidents/"+r["id"]).status_code,409)
