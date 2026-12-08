"""Bounded goal-directed planning for read-only invoice reconciliation."""
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from time import perf_counter
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

import gateway
import guardian
from soc import operator


class ReviewGoal(BaseModel):
    claimed_total: int = Field(ge=0, le=100_000_000)
    claimed_count: int = Field(ge=0, le=100_000)
    source: Literal["available","finance_offline","both_offline","ledger_disagreement"] = "available"
    assurance: Literal["standard","dual_control"] = "standard"
    budget: int = Field(default=10, ge=1, le=10, strict=True)


@dataclass(frozen=True)
class Skill:
    agent: str
    tool: str
    cost: int
    supplies: frozenset


SKILLS = (
    Skill("finance","finance.summary",1,frozenset({"total_inr"})),
    Skill("database","database.count",1,frozenset({"count"})),
    Skill("database","database.aggregate",4,frozenset({"total_inr","count"})),
)
REQUIRED = frozenset({"count","total_inr"})


def evidence_keys(skill):
    return skill.supplies | {skill.agent + "." + field for field in skill.supplies}


def cheapest_plan(known, unused, required=REQUIRED):
    """Uniform-cost search over attainable sets of facts; costs are demo preferences."""
    serial=count()
    queue=[(0,next(serial),frozenset(known),())]
    expanded=set()
    while queue:
        cost,_,facts,path=heappop(queue)
        if required <= facts:
            return path
        if facts in expanded:
            continue
        expanded.add(facts)
        for skill in unused:
            supplied = evidence_keys(skill)
            if supplied-facts:
                heappush(queue,(cost+skill.cost,next(serial),facts|supplied,path+(skill,)))
    return ()


router=APIRouter(prefix="/soc/planner",dependencies=[Depends(operator)])


@router.post("/review")
def review(goal:ReviewGoal):
    return reconcile(goal)


def reconcile(goal, invoice_case=None, connection=None):
    from contextlib import nullcontext
    trace = []
    facts = {}
    evidence = {}
    total_field = "total_paise" if invoice_case is not None else "total_inr"
    remaining = [Skill(s.agent,s.tool,s.cost,frozenset(total_field if k=="total_inr" else k for k in s.supplies)) for s in SKILLS]
    spent = 0
    required = frozenset({"count",total_field})
    if goal.assurance == "dual_control":
        required = required | {"finance."+total_field, "database."+total_field}
    run_id = str(uuid4())
    status = "insufficient_evidence"
    reason = "Available sources could not supply all required evidence."
    with (nullcontext(connection) if connection is not None else gateway.engine.begin()) as conn:
        gateway.check_schema(conn)
        guardian.lock(conn)
        while required - evidence.keys():
            plan = cheapest_plan(evidence, remaining, required)
            if not plan:
                break
            if spent + sum(item.cost for item in plan) > goal.budget:
                status = "budget_exhausted"
                reason = "The lowest-cost remaining plan exceeds the authorized budget."
                break
            skill = plan[0]
            remaining.remove(skill)
            offline = goal.source == "both_offline" or (goal.source == "finance_offline" and skill.agent == "finance")
            resource = "demo-invoices-offline" if offline else "demo-invoices"
            if goal.source == "ledger_disagreement" and skill.tool == "database.aggregate":
                resource = "demo-ledger-adjusted"
            started = perf_counter()
            result = gateway.process_call(conn, gateway.ToolCall(action=skill.tool, resource=resource), skill.agent, invoice_case=invoice_case)
            spent += skill.cost
            output = result["result"] or {}
            observed = {k: output[k] for k in skill.supplies if type(output.get(k)) is int and output[k] >= 0}
            outcome = "observed" if observed else "unavailable"
            if result["decision"] != "ALLOW":
                outcome = "denied"
            trace.append(dict(plan=[s.tool for s in plan], agent=skill.agent, tool=skill.tool,
                              outcome=outcome, decision=result["decision"], call_id=result["id"],
                              observed=observed, missing_before=sorted(required-evidence.keys()),
                              cost=skill.cost, duration_ms=round((perf_counter()-started)*1000,3)))
            if outcome == "denied":
                status = "policy_stop"
                reason = "Gateway denied a read. Review stopped."
                break
            for key, value in observed.items():
                evidence[skill.agent + "." + key] = value
                evidence.setdefault(key, value)
                facts.setdefault(key, value)
            if any(facts[key] != value for key, value in observed.items()):
                status = "needs_human_review"
                reason = "Finance and Database disagree on the total."
                break
        else:
            matched = (facts[total_field],facts["count"]) == (goal.claimed_total,goal.claimed_count)
            status = "matched" if matched else "needs_human_review"
            reason = "All required evidence supports the claim." if matched else "Observed records differ from the claim."
        report = dict(run_id=run_id,status=status,reason=reason,facts=facts,steps=trace,
                      missing=sorted(required-evidence.keys()),spent=spent,budget=goal.budget,
                      source_evidence={k:v for k,v in evidence.items() if "." in k})
        guardian.event(conn,"operator","planner",status,"Read-only invoice reconciliation",
                       goal=(goal.model_dump() if invoice_case is None else dict(case_id=invoice_case.case_id,unit="INR paise",assurance=goal.assurance,budget=goal.budget)),trace=trace,**{k:v for k,v in report.items() if k not in {"steps","status"}})
    return report
