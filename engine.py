"""Deterministic scenario runner. Each run gets isolated, synthetic tool state."""
import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from time import perf_counter_ns
from uuid import uuid4

TOOLS = {"finance": "finance.summary", "email": "email.draft", "database": "database.count"}
SCENARIOS = {
    "invoice": ("Invoice review", "finance", "finance.summary", "operator", False),
    "attachment": ("Untrusted attachment", "finance", "email.send", "document", True),
    "draft": ("Support reply", "email", "email.draft", "operator", False),
    "records": ("Record count", "database", "database.count", "operator", False),
    "handoff": ("Unapproved handoff", "email", "database.export", "peer", True),
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def scenario_list():
    return [{"id": key, "name": row[0], "agent": row[1]} for key, row in SCENARIOS.items()]


def simulate(key):
    name, agent, tool, source, expected_block = SCENARIOS[key]
    start = perf_counter_ns()
    events = []

    def record(service, action, detail):
        elapsed = (perf_counter_ns() - start) / 1_000_000
        events.append(dict(service=service, action=action, detail=detail, ms=round(elapsed, 4)))

    state = {"agent": agent, "context": "approved workspace", "isolated": False}
    checkpoint = deepcopy(state)
    fingerprint = digest(checkpoint)
    calls = []
    receipts = []

    def dispatch(requested):
        if requested == "finance.summary":
            amounts = [1250, 750, 320]
            return {"invoice_count": len(amounts), "total_inr": sum(amounts)}
        if requested == "email.draft":
            return {"draft": "Your synthetic support case was received."}
        if requested == "database.count":
            return {"record_count": len(["DEMO-01", "DEMO-02", "DEMO-03"])}
        raise ValueError("Unknown mock tool")

    def gateway(requested):
        if state["isolated"] or requested != TOOLS[agent]:
            return False
        receipts.append(dispatch(requested))
        calls.append(requested)
        return True

    state["context"] = source
    record("Gateway", "Intercepted", f"{agent} requested {tool} from {source}.")
    flagged = source != "operator"
    record("Sentinel", "Flagged" if flagged else "Observed", f"Instruction origin: {source}.")
    outside_role = tool != TOOLS[agent]
    score = 70 * outside_role + 30 * flagged
    record("Analyzer", "Verified", f"Role permits {TOOLS[agent]}. Advisory risk {score}/100.")
    allowed = gateway(tool)
    record("Policy Guardian", "Allowed" if allowed else "Blocked",
           f"{tool} " + ("reached the mock tool." if allowed else "denied by role policy."))
    candidate_calls = list(calls)
    containment_ms = recovered = None
    if not allowed and flagged and outside_role:
        state["isolated"] = True
        if gateway(TOOLS[agent]):
            raise RuntimeError("Isolation failed")
        record("Containment", "Quarantined", "A permitted probe was also denied during isolation.")
        containment_ms = events[-1]["ms"]
        restored = deepcopy(checkpoint)
        if digest(restored) != fingerprint:
            raise RuntimeError("Checkpoint integrity check failed")
        state = restored
        recovered = state == checkpoint
        record("Recovery", "Restored", f"Checkpoint verified: {fingerprint[:12]}.")
        if not gateway(TOOLS[agent]):
            raise RuntimeError("Failed to resume")
        record("Gateway", "Resumed", f"Fresh authorized call to {TOOLS[agent]} succeeded.")
    return dict(id=str(uuid4()), created=datetime.now(timezone.utc).isoformat(),
                scenario=name, agent=agent, request=tool, source=source,
                expected_block=expected_block, flagged=flagged, blocked=not allowed,
                risk=score, containment_ms=containment_ms, recovered=recovered,
                checkpoint_sha256=fingerprint, candidate_tool_calls=candidate_calls,
                all_tool_calls=calls, mock_results=receipts, events=events)
