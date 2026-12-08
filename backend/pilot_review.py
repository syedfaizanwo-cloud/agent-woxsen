"""Local reviewer worksheet, counterbalanced timing, and human-pilot summary."""
import argparse
import csv
import json
import random
import re
from pathlib import Path
from statistics import median
from time import monotonic

from invoice_cases import CASE_FIELDS, LABELS, parse_cases


def assignment(case_ids,study,slot):
    ordered = sorted(case_ids)
    random.Random(study).shuffle(ordered)
    items = [(key,"assisted" if (i+slot)%2 else "manual") for i,key in enumerate(ordered)]
    random.Random(study+str(slot)).shuffle(items)
    return items


def human_metrics(sessions,references):
    arms = {"manual":[],"assisted":[]}
    participants = set()
    distinct = set()
    for session in sessions:
        for item in session["items"]:
            if item.get("state")=="submitted":
                arms[item["arm"]].append(item)
                participants.add(session["reviewer"])
                distinct.add(item["case_id"])
    result = {}
    for arm,items in arms.items():
        correct = sum(i["answer"]==references[i["case_id"]] for i in items)
        result[arm] = dict(decisions=len(items),median_seconds=median(i["seconds"] for i in items) if items else None,
                           correct=correct,accuracy=correct/len(items) if items else None)
    difference = None
    if all(result[a]["decisions"] for a in arms):
        difference = round(result["manual"]["median_seconds"]-result["assisted"]["median_seconds"],3)
    return dict(reviewers=len(participants),unique_cases=len(distinct),arms=result,
                manual_minus_assisted_seconds=difference,
                summary=("Human review time savings: not measured." if difference is None else
                         f"Observed manual minus assisted median: {difference} seconds."))


def worksheet(source,dest):
    raw=Path(source).read_text(encoding="utf-8-sig")
    parse_cases(raw)
    with Path(dest).open("x",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=[*CASE_FIELDS,"label","reason"])
        writer.writeheader()
        writer.writerows(csv.DictReader(raw.splitlines()))


def labels(source,dest):
    from invoice_cases import LABEL_FIELDS
    with Path(source).open(encoding="utf-8-sig",newline="") as f, Path(dest).open("x",newline="",encoding="utf-8") as out:
        writer=csv.DictWriter(out,fieldnames=LABEL_FIELDS,extrasaction="ignore")
        writer.writeheader()
        for row in csv.DictReader(f):
            writer.writerow(row)


def timed(key,reviewer):
    from invoice_pilot import store
    if not re.fullmatch(r"R[0-9]{3,6}",reviewer):
        raise ValueError("Use a pseudonym such as R001.")
    with store() as db:
        study=db.execute("SELECT * FROM studies WHERE id=?",(key,)).fetchone()
        if not study or not study["report"]:
            raise ValueError("Freeze and score the study first.")
        cases=parse_cases(study["cases_csv"])
        if len(cases)<2:
            raise ValueError("At least two cases are needed for a two-arm comparison.")
        reports={r["case_id"]:r for r in json.loads(study["report"])["cases"]}
        existing=db.execute("SELECT * FROM sessions WHERE study=? AND reviewer=?",(key,reviewer)).fetchone()
        if existing:
            session=json.loads(existing["data"])
        else:
            slot=db.execute("SELECT COUNT(*) FROM sessions WHERE study=?",(key,)).fetchone()[0]
            session=dict(reviewer=reviewer,items=[dict(case_id=k,arm=a,state="new") for k,a in assignment(cases,key,slot)])
            db.execute("INSERT INTO sessions VALUES(?,?,?,?)",(key,reviewer,slot,json.dumps(session)))
    print("Use one reviewer ID throughout. Only participate if you have not seen these cases or reference labels.")
    if input("Confirm eligibility (yes): ").strip().lower()!="yes":
        return
    for ix in range(len(session["items"])):
        input("Press Enter when ready for the next unseen case (Ctrl+C to exit). ")
        with store() as db:
            def latest():
                return json.loads(db.execute("SELECT data FROM sessions WHERE study=? AND reviewer=?",(key,reviewer)).fetchone()[0])
            def save(data):
                db.execute("UPDATE sessions SET data=? WHERE study=? AND reviewer=?",(json.dumps(data),key,reviewer))
            session=latest()
            item=session["items"][ix]
            if item["state"]!="new":
                continue
            item["state"]="opened"
            save(session)
        case=cases[item["case_id"]]
        started=monotonic()
        print(case.case_id,item["arm"],"Claim (INR paise)",case.claim_paise,"Count",case.claim_count)
        print("Finance",case.finance,"Database",case.database,"(None = missing, () = verified empty)")
        if item["arm"]=="assisted":
            r=reports[case.case_id]
            print("Planner",r["planner"],r["reason"],"Gateway call IDs",r["receipts"])
        elapsed=0
        while True:
            answer=input("Enter valid, discrepancy, insufficient evidence, or pause: ").strip().lower()
            if answer in LABELS:
                elapsed+=monotonic()-started
                break
            if answer=="pause":
                elapsed+=monotonic()-started
                input("Paused. Press Enter to resume.")
                started=monotonic()
        with store() as db:
            session=latest()
            session["items"][ix].update(state="submitted",answer=answer,seconds=round(elapsed,3))
            save(session)
    print("Submitted decisions saved locally. Run the frozen evaluation again to export timing.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="cmd",required=True)
    for name in ("worksheet","labels"):
        p=sub.add_parser(name)
        p.add_argument("source")
        p.add_argument("destination")
    p=sub.add_parser("timed")
    p.add_argument("study")
    p.add_argument("reviewer")
    args=parser.parse_args()
    if args.cmd=="timed":
        timed(args.study,args.reviewer)
    else:
        (worksheet if args.cmd=="worksheet" else labels)(args.source,args.destination)
