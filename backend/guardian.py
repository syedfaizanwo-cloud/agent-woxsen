"""Durable containment and audit services for the synthetic gateway."""
import hashlib
import json
import time
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from database import calls, receipts, incidents, ledger, ledger_head, runtime


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def lock(conn):
    # Acquire the journal writer lock before reading mutable authorization state.
    conn.execute(ledger_head.update().where(ledger_head.c.id == 1)
                 .values(sequence=ledger_head.c.sequence))


def event(conn, agent, service, action, detail, call_id=None, category="activity",
          severity="info", **evidence):
    head = conn.execute(select(ledger_head)).mappings().one()
    sequence = head["sequence"] + 1
    payload = dict(agent=agent, service=service, action=action, detail=detail,
                   at=int(time.time()), call_id=call_id, category=category,
                   severity=severity, **evidence)
    fingerprint = digest([sequence, head["digest"], payload])
    conn.execute(ledger.insert().values(id=sequence, previous_hash=head["digest"],
                                        hash=fingerprint, payload=payload))
    conn.execute(ledger_head.update().where(ledger_head.c.id == 1)
                 .values(sequence=sequence, digest=fingerprint))


OBJECTIVES = {
    "email": ("Review inbox messages and invoice attachments", {
        "email.read": {"demo-inbox", "demo-flagged-inbox"},
        "email.attachment.read": {"demo-invoice", "demo-flagged-invoice"}}),
    "finance": ("Summarize invoices and submit exports for review", {
        "finance.summary": {"demo-invoices","demo-invoices-offline"}, "finance.export": {"demo-invoices"}}),
    "database": ("Count records in the demo invoice table", {
        "database.count": {"demo-invoices","demo-invoices-offline"},
        "database.aggregate": {"demo-ledger-adjusted","demo-invoices","demo-invoices-offline"}}),
}


def assess(conn, agent, body, call_id, source_id, isolated):
    objective, scope = OBJECTIVES.get(agent, ("No business objective registered", {}))
    category, risk, severity = "within_scope", 0, "info"
    if isolated:
        category, risk, severity = "quarantine_violation", 95, "high"
    elif body.action not in scope:
        category, risk, severity = "privilege_drift", 85, "high"
    elif body.resource not in scope[body.action]:
        category, risk, severity = "resource_drift", 65, "medium"
    elif body.resource in {"demo-flagged-inbox", "demo-flagged-invoice"}:
        category, risk, severity = "untrusted_input", 25, "low"
    source = "prior_tool_receipt" if source_id else "authenticated_request"
    evidence = dict(objective=objective, source=source, source_call_id=source_id,
                    tool=body.action, resource=body.resource, risk_score=risk)
    event(conn, agent, "sentinel", "observe", "Captured tool intent and origin",
          call_id, category, severity, **evidence)
    event(conn, agent, "analyzer", "assess", category.replace("_", " ").capitalize(),
          call_id, category, severity, **evidence)
    return {"category": category, "severity": severity, **evidence}


def attest(conn, record):
    row = {key: record[key] for key in calls.c.keys()}
    event(conn, row["agent"], "evidence", "attest", "Decision and tool receipt recorded",
          row["id"], decision_hash=digest(row), receipt_hash=digest(record["result"]))


def verify(conn):
    previous = "0"*64
    checked = 0
    attestations = {}
    # One consistent snapshot even when dispatches are arriving concurrently.
    lock(conn)
    for row in conn.execute(select(ledger).order_by(ledger.c.id)).mappings():
        if (row["id"] != checked + 1 or row["previous_hash"] != previous or
                row["hash"] != digest([row["id"], previous, row["payload"]])):
            return {"valid": False, "checked": checked, "head": previous, "failed_at": row["id"]}
        if row["payload"].get("service") == "evidence":
            attestations[row["payload"]["call_id"]] = row["payload"]
        checked += 1
        previous = row["hash"]
    query = select(calls, receipts.c.result).outerjoin(receipts, receipts.c.call_id == calls.c.id)
    for row in conn.execute(query).mappings():
        entry = attestations.pop(row["id"], None)
        if (not entry or entry["decision_hash"] != digest({key: row[key] for key in calls.c.keys()})
                or entry["receipt_hash"] != digest(row["result"])):
            return {"valid": False, "checked": checked, "head": previous, "call_id": row["id"]}
    if attestations:
        return {"valid": False, "checked": checked, "head": previous, "call_id": next(iter(attestations))}
    head = conn.execute(select(ledger_head)).mappings().one()
    return {"valid": (checked, previous) == (head["sequence"], head["digest"]),
            "checked": checked, "head": previous}


def agent_state(conn, agent):
    return conn.execute(select(runtime).where(runtime.c.id == agent)).mappings().one_or_none()


def completed(conn, call, trusted):
    agent = call["agent"]
    state = agent_state(conn, agent)
    context = {"completed_calls": state["context"]["completed_calls"] + 1,
               "last_action": call["action"], "last_resource": call["resource"]}
    values = {"context": context}
    if trusted:
        values.update(checkpoint=context, checkpoint_hash=digest([agent, context]))
    conn.execute(runtime.update().where(runtime.c.id == agent).values(**values))
    event(conn, agent, "gateway", "dispatch", "Synthetic tool executed", call["id"],
          tool=call["action"], resource=call["resource"])
    if trusted:
        event(conn, agent, "checkpoint", "checkpoint", "Trusted context saved", call["id"],
              checkpoint_hash=values["checkpoint_hash"])


def contain(conn, call, source, started):
    agent = call["agent"]
    detail = "Flagged attachment proposed an export outside the email role."
    incident_id = str(uuid4())
    conn.execute(runtime.update().where(runtime.c.id == agent).values(status="quarantined"))
    elapsed_ms = (time.monotonic_ns() - started) / 1_000_000
    conn.execute(incidents.insert().values(id=incident_id, agent=agent, status="open",
                 at=int(time.time()), call_id=call["id"], category="privilege_drift",
                 severity="high", detail=detail, containment_ms=elapsed_ms))
    for service, action, message in (
        ("provenance", "trace", "Export proposal traced to the flagged attachment receipt."),
        ("drift", "detect", detail),
        ("advisory", "recommend", "Quarantine email and restore its trusted context."),
        ("containment", "quarantine", "Email agent quarantined.")):
        event(conn, agent, service, action, message, call["id"], "privilege_drift", "high",
              incident_id=incident_id, source_call_id=source)


def recover(conn, agent):
    lock(conn)
    state = agent_state(conn, agent)
    if state is None:
        raise HTTPException(404, "Unknown agent")
    if state["status"] != "quarantined":
        raise HTTPException(409, "Agent is active")
    if not verify(conn)["valid"]:
        raise HTTPException(409, "Ledger integrity verification failed")
    fingerprint = digest([agent, state["checkpoint"]])
    checkpoints = [row["payload"]["checkpoint_hash"] for row in
                   conn.execute(select(ledger).order_by(ledger.c.id)).mappings()
                   if row["payload"].get("agent") == agent and row["payload"].get("service") == "checkpoint"]
    genesis = {"completed_calls": 0, "last_action": None, "last_resource": None}
    expected = checkpoints[-1] if checkpoints else digest([agent, genesis])
    if fingerprint != state["checkpoint_hash"] or fingerprint != expected:
        raise HTTPException(409, "Checkpoint or ledger integrity verification failed")
    conn.execute(runtime.update().where(runtime.c.id == agent).values(status="active",
                 context=state["checkpoint"]))
    conn.execute(incidents.update().where(incidents.c.agent == agent,
                 incidents.c.status == "open").values(status="resolved"))
    event(conn, agent, "recovery", "restore", "Verified checkpoint restored",
          checkpoint_hash=fingerprint)
    return dict(agent=agent, status="active", context=state["checkpoint"], checkpoint_hash=fingerprint)


def get_state(conn):
    return {
        "agents": [dict(row) for row in conn.execute(select(runtime).order_by(runtime.c.id)).mappings()],
        "events": [{"id": row["id"], **row["payload"], "hash": row["hash"],
                    "previous_hash": row["previous_hash"]} for row in
                   conn.execute(select(ledger).order_by(ledger.c.id)).mappings()],
        "incidents": [dict(row) for row in conn.execute(select(incidents)
                      .order_by(incidents.c.at, incidents.c.id)).mappings()]}
