"""Freeze and evaluate local, anonymized studies using the production gateway."""
import csv
import json
import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
import gateway
import guardian
from invoice_cases import LABELS, digest, parse_cases, parse_labels
from planner import ReviewGoal, reconcile
from soc import operator

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT.parent / "pilot"
STATUSES = ("matched","needs_human_review","insufficient_evidence","budget_exhausted","policy_stop")
EXPECTED = dict(zip(LABELS,STATUSES[:3]))
RULES = "v1: dual-source totals and database count; finance-only amount baseline; all reference discrepancies in recall"
router = APIRouter(prefix="/soc/invoice-pilot",dependencies=[Depends(operator)])


class ImportStudy(BaseModel):
    cases: str = Field(max_length=500_000)
    labels: str = Field(max_length=150_000)
    kind: Literal["rehearsal","pilot"] = "rehearsal"
    independent_labels: bool = False
    budget: int = Field(default=5,ge=1,le=10,strict=True)


@contextmanager
def store():
    folder = Path(os.environ.get("AGENTLOCK_PILOT_HOME",Path.home()/".agentlock-pilot"))
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    conn = sqlite3.connect(folder/"studies.db",timeout=60)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS studies (id TEXT PRIMARY KEY, manifest TEXT, cases_csv TEXT, labels_csv TEXT, report TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS sessions (study TEXT, reviewer TEXT, slot INTEGER, data TEXT, PRIMARY KEY(study,reviewer), UNIQUE(study,slot))")
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    finally:
        conn.close()


def code_version():
    files = list(ROOT.glob("*.py")) + [p for p in (ROOT/"models").glob("*") if p.is_file()]
    return digest({str(p.relative_to(ROOT)):digest(p.read_bytes().hex()) for p in sorted(files)})


def checked_import(body):
    cases = parse_cases(body.cases)
    parse_labels(body.labels,cases)
    fingerprints = {c.fingerprint() for c in cases.values()}
    if body.kind == "pilot" and not body.independent_labels:
        raise ValueError("Confirm independently collected labels before freezing a pilot.")
    manifest = dict(kind=body.kind,code=code_version(),cases_hash=digest(body.cases),
                    labels_hash=digest(body.labels),rules=RULES,assurance="dual_control",budget=body.budget,
                    independent_labels=body.independent_labels,count=len(cases))
    key = digest(manifest)
    with store() as conn:
        if conn.execute("SELECT id FROM studies WHERE id=?",(key,)).fetchone():
            return dict(study_id=key,manifest=manifest)
        demo = parse_cases((EXAMPLES/"example_cases.csv").read_text())
        if body.kind=="pilot" and fingerprints & {c.fingerprint() for c in demo.values()}:
            raise ValueError("Pilot overlaps packaged development cases.")
        for prior in conn.execute("SELECT cases_csv,manifest FROM studies"):
            previous = json.loads(prior["manifest"])
            if previous["kind"]=="pilot" or body.kind=="pilot":
                if fingerprints & {c.fingerprint() for c in parse_cases(prior["cases_csv"]).values()}:
                    raise ValueError("These cases overlap a frozen study involving pilot data.")
        conn.execute("INSERT INTO studies VALUES(?,?,?,?,NULL)",(key,json.dumps(manifest),body.cases,body.labels))
    return dict(study_id=key,manifest=manifest)


@router.post("/freeze")
def freeze(body:ImportStudy):
    try:
        return checked_import(body)
    except (ValueError,csv.Error) as exc:
        raise HTTPException(422,str(exc)) from None


def ratio(n,d):
    return f"{n}/{d} ({100*n/d:.1f}%)" if d else "not available (0/0)"


def metrics(results, field):
    matrix = {label:dict.fromkeys(STATUSES,0) for label in LABELS}
    for row in results:
        matrix[row["reference"]][row[field]] += 1
    counts = {label:sum(vals.values()) for label,vals in matrix.items()}
    caught = matrix["discrepancy"]["needs_human_review"]
    flagged = sum(row["needs_human_review"] for row in matrix.values())
    decided = sum(row["matched"]+row["needs_human_review"] for row in matrix.values())
    return dict(matrix=matrix,reference_counts=counts,caught=caught,missed=counts["discrepancy"]-caught,
                valid_flagged=matrix["valid"]["needs_human_review"],undecided=len(results)-decided,
                precision=ratio(caught,flagged),recall=ratio(caught,counts["discrepancy"]),
                coverage=ratio(decided,len(results)),errors=[dict(case_id=r["case_id"],reference=r["reference"],
                outcome=r[field],receipts=r["receipts"] if field=="planner" else []) for r in results
                if EXPECTED[r["reference"]]!=r[field]])


def score(key):
    with store() as local:
        row = local.execute("SELECT * FROM studies WHERE id=?",(key,)).fetchone()
        if row is None:
            raise HTTPException(404,"Unknown frozen study")
        if row["report"]:
            return json.loads(row["report"])
        manifest = json.loads(row["manifest"])
        if (digest(manifest)!=key or digest(row["cases_csv"])!=manifest["cases_hash"] or
                digest(row["labels_csv"])!=manifest["labels_hash"] or code_version()!=manifest["code"]):
            raise HTTPException(409,"Inputs, rules or executable code differ from the frozen version.")
        cases = parse_cases(row["cases_csv"])
        labels = parse_labels(row["labels_csv"],cases)
        results = []
        with gateway.engine.begin() as conn:
            for case in cases.values():
                start = perf_counter()
                review = reconcile(ReviewGoal(claimed_total=case.claim_paise,claimed_count=case.claim_count,
                                   budget=manifest["budget"],assurance="dual_control"),case,conn)
                duration = (perf_counter()-start)*1000
                base = "insufficient_evidence" if case.finance is None else (
                    "matched" if sum(n for _,n in case.finance)==case.claim_paise else "needs_human_review")
                receipts = [s["call_id"] for s in review["steps"]]
                results.append(dict(case_id=case.case_id,reference=labels[case.case_id][0],planner=review["status"],
                                    baseline=base,receipts=receipts,
                                    gateway_evidence=[{k:v for k,v in gateway.snapshot(conn,i).items()
                                                      if k in ("id","agent","action","decision","result")} for i in receipts],backend_ms=round(duration,3),reason=review["reason"]))
            if not guardian.verify(conn)["valid"]:
                raise HTTPException(409,"Evidence verification failed.")
        report = dict(study_id=key,manifest=manifest,total=len(cases),planner=metrics(results,"planner"),
                      baseline=metrics(results,"baseline"),cases=results,
                      timing="Human review time savings: not measured.")
        local.execute("UPDATE studies SET report=? WHERE id=?",(json.dumps(report),key))
        return report


@router.post("/{key}/score")
def score_route(key:str):
    from pilot_review import human_metrics
    report = score(key)
    with store() as local:
        sessions = [json.loads(row[0]) for row in local.execute("SELECT data FROM sessions WHERE study=?",(key,))]
    report["human_review"] = human_metrics(sessions,{r["case_id"]:r["reference"] for r in report["cases"]})
    report["timing"] = report["human_review"]["summary"]
    return report
