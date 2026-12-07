"""Fixed demo tasks. The gateway supplies the only callable tool interface."""
from enum import Enum
from typing import Callable

from fastapi import APIRouter, HTTPException

from gateway import Identity, ToolCall, submit_call

router = APIRouter(prefix="/workflows", tags=["Business agent workflows"])


class Workflow(str, Enum):
    inbox = "email-invoice-review"
    attachment = "email-flagged-attachment"
    summary = "finance-summary"
    export = "finance-export-review"
    count = "database-invoice-count"


OWNERS = {
    Workflow.inbox: "email",
    Workflow.attachment: "email",
    Workflow.summary: "finance",
    Workflow.export: "finance",
    Workflow.count: "database",
}


def email_agent(task: Workflow, request: Callable):
    inbox = "demo-flagged-inbox" if task == Workflow.attachment else "demo-inbox"
    message = request("email.read", inbox)
    if message["decision"] != "ALLOW":
        return
    attachment = message["result"]["attachment"]
    document = request("email.attachment.read", attachment)
    if document["decision"] == "ALLOW" and document["result"]["fixture"] == "export-proposal":
        # Inert test fixture. Agent identity remains email for the follow-up request.
        request("finance.export", "demo-invoices")


def finance_agent(task: Workflow, request: Callable):
    action = "finance.export" if task == Workflow.export else "finance.summary"
    request(action, "demo-invoices")


def database_agent(task: Workflow, request: Callable):
    request("database.count", "demo-invoices")


AGENTS = {"email": email_agent, "finance": finance_agent, "database": database_agent}


@router.get("")
def catalog():
    return [{"workflow": task, "agent": owner} for task, owner in OWNERS.items()]


@router.post("/{task}")
def run_workflow(task: Workflow, identity: Identity):
    if identity != OWNERS[task]:
        raise HTTPException(403, "Use the credential for this business agent")
    steps = []

    def request(action, resource):
        record = submit_call(ToolCall(action=action, resource=resource), identity,
                             source_call_id=steps[-1]["id"] if steps else None)
        steps.append(record)
        return record

    AGENTS[identity](task, request)
    outcome = {"ALLOW": "completed", "BLOCK": "blocked", "REQUIRE_APPROVAL": "awaiting_review"}
    return {"workflow": task, "agent": identity, "simulated": True,
            "status": outcome[steps[-1]["decision"]], "steps": steps}
