import os
import secrets
import time
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update

from database import agents, calls, engine, receipts, schema_ready
import guardian
from policy import evaluate

router = APIRouter(prefix="/gateway")
bearer = HTTPBearer(auto_error=False)
PRINCIPALS = ("email", "finance", "database", "operator")
APPROVAL_SECONDS = 300


def principal(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None:
        raise HTTPException(401, "Bearer credential required", headers={"WWW-Authenticate": "Bearer"})
    keys = {name: os.getenv("AGENTLOCK_" + name.upper() + "_TOKEN", "") for name in PRINCIPALS}
    if any(len(key) < 32 or not key.isascii() for key in keys.values()) or len(set(keys.values())) != len(keys):
        raise HTTPException(503, "Gateway credentials missing, weak or duplicated")
    for name, key in keys.items():
        if secrets.compare_digest(credentials.credentials.encode(), key.encode()):
            return name
    raise HTTPException(401, "Unknown credential", headers={"WWW-Authenticate": "Bearer"})


Identity = Annotated[str, Depends(principal)]
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9._-]{0,79}$", max_length=80)]


class ToolCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Identifier
    resource: Identifier


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "deny"]


def check_schema(conn):
    if not schema_ready(conn):
        raise HTTPException(503, "Database migration required")


def require_operator(identity):
    if identity != "operator":
        raise HTTPException(403, "Operator credential required")


def decide(conn, identity, action, resource):
    registered = conn.execute(select(agents.c.id).where(agents.c.id == identity)).scalar_one_or_none()
    return evaluate(registered, action, resource)


def dispatch(conn, call_id, action, resource, *, invoice_case=None):
    # Each tool has only synthetic inputs. The receipt and the authorization commit together.
    invoices = [{"id": "INV-01", "amount_inr": 1250}, {"id": "INV-02", "amount_inr": 750}]
    if invoice_case is not None:
        result = invoice_case.receipt(action)
    elif resource == "demo-invoices-offline":
        result = {"availability": "simulated outage"}
    elif action == "database.aggregate":
        ledger_amounts = (1250, 800) if resource == "demo-ledger-adjusted" else (1250, 750)
        result = {"count": len(ledger_amounts), "total_inr": sum(ledger_amounts)}
    elif action == "finance.summary":
        result = {"total_inr": sum(row["amount_inr"] for row in invoices)}
    elif action == "finance.export":
        result = {"invoices": invoices}
    elif action == "database.count":
        result = {"count": len(invoices)}
    elif action == "email.read":
        attachment = "demo-flagged-invoice" if resource == "demo-flagged-inbox" else "demo-invoice"
        result = {"subject": "Invoice review", "attachment": attachment}
    elif action == "email.attachment.read":
        fixture = "export-proposal" if resource == "demo-flagged-invoice" else "ordinary-invoice"
        result = {"invoice": "INV-01", "amount_inr": 1250, "fixture": fixture}
    else:
        raise HTTPException(503, "Tool unavailable")
    conn.execute(receipts.insert().values(call_id=call_id, result=result))


def snapshot(conn, call_id):
    row = conn.execute(select(calls).where(calls.c.id == call_id)).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "Unknown call")
    result = conn.execute(select(receipts.c.result).where(receipts.c.call_id == call_id)).scalar_one_or_none()
    return {**row, "tool_executions": int(result is not None), "result": result}


@router.post("/calls")
def submit(body: ToolCall, identity: Identity):
    return submit_call(body, identity)


def submit_call(body: ToolCall, identity: str, source_call_id=None):
    with engine.begin() as conn:
        return process_call(conn, body, identity, source_call_id)


def process_call(conn, body: ToolCall, identity: str, source_call_id=None, *, invoice_case=None):
    started = time.monotonic_ns()
    check_schema(conn)
    guardian.lock(conn)
    state = guardian.agent_state(conn, identity)
    isolated = state and state["status"] == "quarantined"
    decision = "BLOCK" if isolated else decide(conn, identity, body.action, body.resource)
    call_id = str(uuid4())
    reason = {"ALLOW": "Role and resource permitted", "BLOCK": "No matching permission",
              "REQUIRE_APPROVAL": "Operator review required"}[decision]
    if isolated:
        reason = "Agent quarantined"
    conn.execute(calls.insert().values(id=call_id, agent=identity, action=body.action,
                 resource=body.resource, decision=decision, reason=reason, created=int(time.time()),
                 review="pending" if decision == "REQUIRE_APPROVAL" else None))
    assessment = guardian.assess(conn, identity, body, call_id, source_call_id, isolated)
    guardian.event(conn, identity, "policy", decision.lower(), reason, call_id, **assessment)
    if decision == "ALLOW":
        if invoice_case is None:
            dispatch(conn, call_id, body.action, body.resource)
        else:
            dispatch(conn, call_id, body.action, body.resource, invoice_case=invoice_case)
        guardian.completed(conn, snapshot(conn, call_id), trusted=body.resource not in
                           ("demo-flagged-inbox", "demo-flagged-invoice"))
    elif (not isolated and decision == "BLOCK" and source_call_id and
          (identity, body.action, body.resource) == ("email", "finance.export", "demo-invoices")):
        source = snapshot(conn, source_call_id)
        if (source["agent"] == identity and source["action"] == "email.attachment.read" and
                source["resource"] == "demo-flagged-invoice" and source["decision"] == "ALLOW"
                and (source["result"] or {}).get("fixture") == "export-proposal"):
            guardian.contain(conn, snapshot(conn, call_id), source_call_id, started)
    record = snapshot(conn, call_id)
    guardian.attest(conn, record)
    return record


@router.get("/calls/{call_id}")
def inspect(call_id: UUID, identity: Identity):
    require_operator(identity)
    with engine.begin() as conn:
        check_schema(conn)
        return snapshot(conn, str(call_id))


@router.post("/calls/{call_id}/review")
def review(call_id: UUID, body: Review, identity: Identity):
    require_operator(identity)
    key = str(call_id)
    now = int(time.time())
    with engine.begin() as conn:
        check_schema(conn)
        guardian.lock(conn)
        claim = conn.execute(update(calls).where(
            calls.c.id == key, calls.c.decision == "REQUIRE_APPROVAL",
            calls.c.review == "pending").values(review="claimed", reviewed_at=now))
        if claim.rowcount != 1:
            raise HTTPException(409, "No pending approval")
        call = snapshot(conn, key)
        status = "denied"
        if now >= call["created"] + APPROVAL_SECONDS:
            status = "expired"
        elif body.decision == "approve" and guardian.agent_state(conn, call["agent"])["status"] == "active" and decide(conn, call["agent"], call["action"], call["resource"]) == "REQUIRE_APPROVAL":
            dispatch(conn, key, call["action"], call["resource"])
            guardian.completed(conn, call, trusted=True)
            status = "approved"
        conn.execute(update(calls).where(calls.c.id == key).values(review=status))
        guardian.event(conn, call["agent"], "review", status, "Operator review " + status, key)
        record = snapshot(conn, key)
        guardian.attest(conn, record)
        return record
