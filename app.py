import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from engine import SCENARIOS, digest, scenario_list, simulate

app = FastAPI(title="AgentLock 2.0")
POSTGRES = os.environ.get("DATABASE_URL")
MARK = "%s" if POSTGRES else "?"


@contextmanager
def database():
    if POSTGRES:
        import psycopg
        conn = psycopg.connect(POSTGRES)
    else:
        conn = sqlite3.connect(os.environ.get("AGENTLOCK_DB", "agentlock.sqlite"))
    try:
        with conn:
            conn.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created TEXT, payload TEXT, checksum TEXT)")
            yield conn
    finally:
        conn.close()


@app.get("/api/scenarios")
def scenarios():
    return scenario_list()


@app.post("/api/runs/{scenario}")
def execute(scenario: str):
    if scenario not in SCENARIOS:
        raise HTTPException(404, "Unknown scenario")
    run = simulate(scenario)
    with database() as conn:
        conn.execute(f"INSERT INTO runs VALUES ({','.join([MARK] * 4)})",
                     (run["id"], run["created"], json.dumps(run), digest(run)))
    return run


def verified(payload, checksum):
    run = json.loads(payload)
    if digest(run) != checksum:
        raise HTTPException(409, "Stored evidence failed integrity verification")
    return run


@app.get("/api/evidence/{run_id}")
def evidence(run_id: str):
    with database() as conn:
        row = conn.execute(f"SELECT payload, checksum FROM runs WHERE id={MARK}", (run_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown run")
    return {"sha256": row[1], "run": verified(*row)}


@app.get("/api/history")
def history():
    with database() as conn:
        rows = conn.execute("SELECT payload, checksum FROM runs ORDER BY created DESC").fetchall()
    runs = [verified(*row) for row in rows]
    threats = [r for r in runs if r["expected_block"]]
    normal = [r for r in runs if not r["expected_block"]]
    flags = [r for r in runs if r["flagged"]]
    true_flags = sum(r["flagged"] for r in threats)
    isolated = [r for r in runs if r["containment_ms"] is not None]

    def percent(n, total):
        return round(100*n/len(total), 1) if total else None

    metrics = dict(blocked=sum(r["blocked"] for r in threats), runs=len(runs),
                   precision=percent(true_flags, flags), recall=percent(true_flags, threats),
                   false_positive=percent(sum(r["flagged"] for r in normal), normal),
                   recovery=percent(sum(r["recovered"] is True for r in isolated), isolated),
                   containment_ms=round(sum(r["containment_ms"] for r in isolated)/len(isolated), 4) if isolated else None,
                   complete=percent(sum(all(r.get(k) is not None for k in ("request", "events", "checkpoint_sha256", "candidate_tool_calls")) for r in runs), runs))
    return {"metrics": metrics, "recent": [{k:r[k] for k in ("id","scenario","blocked","created")} for r in runs[:10]]}


app.mount("/", StaticFiles(directory=Path(__file__).parent/"web", html=True))
