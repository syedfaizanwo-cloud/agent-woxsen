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
    source: Literal["available","finance_offline","both_offline"] = "available"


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


def cheapest_plan(known, unused):
    """Uniform-cost search over attainable sets of facts; costs are demo preferences."""
    serial=count()
    queue=[(0,next(serial),frozenset(known),())]
    expanded=set()
    while queue:
        cost,_,facts,path=heappop(queue)
        if REQUIRED <= facts:
            return path
        if facts in expanded:
            continue
        expanded.add(facts)
        for skill in unused:
            if skill.supplies-facts:
                heappush(queue,(cost+skill.cost,next(serial),facts|skill.supplies,path+(skill,)))
    return ()


router=APIRouter(prefix="/soc/planner",dependencies=[Depends(operator)])


@router.post("/review")
def review(goal:ReviewGoal):
    trace=[]
    facts={}
    available=list(SKILLS)
    run_id=str(uuid4())
    status="insufficient_evidence"
    with gateway.engine.begin() as conn:
        gateway.check_schema(conn)
        while REQUIRED-facts.keys():
            plan=cheapest_plan(facts,available)
            if not plan:
                break
            skill=plan[0]
            available.remove(skill)
            # The fixture simulates source availability, never a policy exception.
            offline=(goal.source=="both_offline" or
                     (goal.source=="finance_offline" and skill.agent=="finance"))
            resource="demo-invoices-offline" if offline else "demo-invoices"
            start=perf_counter()
            result=gateway.process_call(conn,gateway.ToolCall(action=skill.tool,resource=resource),skill.agent)
            output=result["result"] or {}
            observed={k:output[k] for k in skill.supplies if type(output.get(k)) is int and output[k]>=0}
            outcome="observed" if observed else "unavailable"
            if result["decision"]!="ALLOW":
                outcome="denied"
            trace.append(dict(plan=[s.tool for s in plan],agent=skill.agent,tool=skill.tool,
                              outcome=outcome,decision=result["decision"],call_id=result["id"],
                              observed=observed,missing_before=sorted(REQUIRED-facts.keys()),
                              duration_ms=round((perf_counter()-start)*1000,3)))
            if outcome=="denied":
                status="policy_stop"
                break
            facts.update(observed)
        if REQUIRED<=facts.keys():
            status="matched" if (facts["total_inr"],facts["count"])==(goal.claimed_total,goal.claimed_count) else "needs_human_review"
        guardian.event(conn,"operator","planner",status,"Read-only synthetic invoice reconciliation",
                       run_id=run_id,goal=goal.model_dump(),facts=facts,trace=trace)
    return dict(run_id=run_id,status=status,facts=facts,steps=trace,missing=sorted(REQUIRED-facts.keys()))
