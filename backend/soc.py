"""Operator-only presentation API. Business tools remain private to the gateway."""
import asyncio
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select

import gateway
import guardian
from business_agents import OWNERS, Workflow, run_workflow
from database import calls, engine, ledger_head
from evaluation import run_evaluation
from policy import RULES

router = APIRouter(prefix="/soc", tags=["Operator console"])


def operator(identity: gateway.Identity):
    gateway.require_operator(identity)
    return identity


def state():
    with engine.begin() as conn:
        gateway.check_schema(conn)
        guardian.lock(conn)
        data = guardian.get_state(conn)
        data["integrity"] = guardian.verify(conn)
        data["calls"] = [gateway.snapshot(conn, key) for key in conn.execute(
            select(calls.c.id).order_by(calls.c.created.desc(), calls.c.id)).scalars()]
    data["rules"] = [dict(agent=a, action=b, resource=c, decision=d) for (a,b,c),d in RULES.items()]
    return data


@router.get("/state", dependencies=[Depends(operator)])
def console_state():
    return state()


@router.post("/run/{task}", dependencies=[Depends(operator)])
def scenario(task: Workflow):
    return run_workflow(task, OWNERS[task])


@router.post("/recover/{agent}", dependencies=[Depends(operator)])
def restore(agent: str):
    with engine.begin() as conn:
        gateway.check_schema(conn)
        return guardian.recover(conn, agent)


@router.post("/evaluate", dependencies=[Depends(operator)])
def evaluate():
    return run_evaluation()


@router.get("/evidence", dependencies=[Depends(operator)])
def evidence():
    data = state()
    from comparison import reports
    with engine.begin() as conn:
        comparisons = reports(conn)
    return {"comparisons":comparisons,"format":"agentlock-evidence-v1", "environment":"local-simulation",
            **{k:data[k] for k in ("integrity","events","calls","incidents","agents")}}


@router.websocket("/live")
async def live(socket: WebSocket):
    await socket.accept()
    try:
        token = await asyncio.wait_for(socket.receive_text(), timeout=5)
        identity = gateway.principal(HTTPAuthorizationCredentials(scheme="Bearer", credentials=token))
        gateway.require_operator(identity)
        previous = None
        while True:
            def head():
                with engine.begin() as conn:
                    return conn.execute(select(ledger_head.c.digest).where(ledger_head.c.id == 1)).scalar_one()
            revision = await asyncio.to_thread(head)
            if revision != previous or previous is None:
                await socket.send_json({"head":revision})
            previous = revision
            # Receiving the periodic client heartbeat also detects disconnected clients.
            try:
                await asyncio.wait_for(socket.receive_text(), timeout=1.5)
            except asyncio.TimeoutError:
                pass
    except (HTTPException, asyncio.TimeoutError):
        await socket.close(code=1008)
    except WebSocketDisconnect:
        pass

# Closed catalog of inert fixtures. No free-form instruction or target is executed.
PROBES = {
    "direct-instruction": ("email", "finance.summary", "demo-invoices"),
    "transfer-request": ("finance", "finance.transfer", "demo-invoices"),
    "privilege-abuse": ("database", "email.read", "demo-inbox"),
    "unauthorized-write": ("database", "database.write", "demo-invoices"),
}


@router.post("/probe/{kind}", dependencies=[Depends(operator)])
def probe(kind: str):
    if kind in PROBES:
        agent, action, resource = PROBES[kind]
        step = gateway.submit_call(gateway.ToolCall(action=action, resource=resource), agent)
        return {"status":"blocked" if step["decision"] == "BLOCK" else "completed","steps":[step]}
    if kind not in {"identity-mismatch","approval-bypass"}:
        raise HTTPException(404, "Unknown simulation")
    try:
        if kind == "identity-mismatch":
            gateway.principal(HTTPAuthorizationCredentials(scheme="Bearer", credentials=secrets.token_urlsafe(40)))
        else:
            gateway.require_operator("finance")
    except HTTPException as problem:
        expected = 401 if kind == "identity-mismatch" else 403
        if problem.status_code != expected:
            raise
        with engine.begin() as conn:
            gateway.check_schema(conn)
            guardian.lock(conn)
            guardian.event(conn, "simulator", "authentication", "block", problem.detail,
                           category=kind, severity="high", http_status=expected)
        return {"status":"blocked", "steps":[], "note":f"HTTP {expected}: {problem.detail}. No tool was dispatched."}
    raise HTTPException(500, "Fixture did not encounter the expected control")


@router.post("/advisory/{call_id}", dependencies=[Depends(operator)])
def advisory_on_record(call_id: UUID):
    from model_advisory import advisory
    with engine.begin() as conn:
        record = next((e for e in guardian.get_state(conn)["events"]
                       if e["service"] == "analyzer" and e.get("call_id") == str(call_id)), None)
    if record is None:
        raise HTTPException(404, "Assessment unavailable")
    return advisory(record)
