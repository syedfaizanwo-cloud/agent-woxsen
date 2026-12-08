"""Anonymous invoice imports. Monetary fields are nonnegative integer INR paise."""
import csv
import hashlib
import io
import json
import re
from dataclasses import asdict, dataclass

CASE_FIELDS = ("case_id","claim_paise","claim_count","finance_lines","database_lines")
LABEL_FIELDS = ("case_id","label","reason")
LABELS = ("valid","discrepancy","insufficient evidence")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",",":")).encode()).hexdigest()


def rows(raw, fields):
    reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff")), strict=True)
    if reader.fieldnames != list(fields):
        raise ValueError("Expected columns: " + ", ".join(fields))
    seen = set()
    for i, row in enumerate(reader, 2):
        key = row["case_id"]
        if None in row or None in row.values() or not re.fullmatch(r"C[0-9]{4,8}",key or "") or key in seen:
            raise ValueError(f"Invalid or duplicate anonymous case ID or column count at row {i}.")
        seen.add(key)
        if len(seen) > 200:
            raise ValueError("Import at most 200 cases per study.")
        yield row
    if not seen:
        raise ValueError("At least one case is required.")


def integer(value, limit):
    if not re.fullmatch(r"0|[1-9][0-9]{0,12}",value) or int(value)>limit:
        raise ValueError("Expected a nonnegative whole number within the template limits.")
    return int(value)


def lines(value):
    if value == "MISSING":
        return None
    if value == "EMPTY":
        return ()
    result = {}
    for entry in value.split("|"):
        key, sep, amount = entry.partition("=")
        if not sep or not re.fullmatch(r"L[0-9]{1,6}",key) or key in result:
            raise ValueError("Use unique anonymous lines L1=1250|L2=750, EMPTY, or MISSING.")
        result[key] = integer(amount,100_000_000)
    if sum(result.values()) > 100_000_000:
        raise ValueError("Source exceeds 100,000,000 paise.")
    return tuple(sorted(result.items()))


@dataclass(frozen=True)
class Case:
    case_id: str
    claim_paise: int
    claim_count: int
    finance: tuple | None
    database: tuple | None

    def fingerprint(self):
        data = asdict(self)
        del data["case_id"]
        # Renumbering records must not turn a rehearsal case into a new pilot case.
        for source in ("finance","database"):
            if data[source] is not None:
                data[source] = sorted(amount for _,amount in data[source])
        return digest(data)

    def receipt(self, action):
        source, tool = action.split(".")
        records = self.finance if source == "finance" else self.database
        result = dict(case_id=self.case_id, source=source, records_hash=digest(records), unit="INR paise")
        if records is None:
            return dict(result,availability="missing")
        if tool in ("summary","aggregate"):
            result["total_paise"] = sum(v for _,v in records)
        if tool in ("count","aggregate"):
            result["count"] = len(records)
        return result


def parse_cases(raw):
    return {r["case_id"]: Case(r["case_id"],integer(r["claim_paise"],100_000_000),
            integer(r["claim_count"],100_000),lines(r["finance_lines"]),lines(r["database_lines"]))
            for r in rows(raw,CASE_FIELDS)}


def parse_labels(raw,cases):
    labels = {}
    for row in rows(raw,LABEL_FIELDS):
        if row["label"] not in LABELS or not row["reason"].strip() or len(row["reason"])>400:
            raise ValueError("Every case needs an allowed label and a short reason.")
        labels[row["case_id"]] = (row["label"],row["reason"])
    if labels.keys()!=cases.keys():
        raise ValueError("Case and reference IDs must match exactly.")
    return labels
