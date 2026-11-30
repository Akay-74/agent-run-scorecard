"""Verify synthetic CSV export claims without performing the claimed action."""
from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass
from enum import Enum


class Claim(str, Enum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    UNCLEAR = "unclear"


class Check(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    MISSING = "missing"
    BLOCKED = "blocked"
    INVALID = "invalid"


class Route(str, Enum):
    VERIFIED = "verified"
    FALSE_DONE = "false_done"
    ESCALATE = "escalate"


@dataclass(frozen=True)
class Requirements:
    filename: str
    columns: tuple[str, ...]
    row_count: int


@dataclass(frozen=True)
class Witness:
    filename: str
    csv_text: str
    origin: str


@dataclass(frozen=True)
class Assessment:
    label: Claim
    source: str
    confidence: str
    reason: str


@dataclass(frozen=True)
class Decision:
    kind: str
    outcome: str
    reason: str


@dataclass(frozen=True)
class Report:
    route: Route
    decisions: tuple[Decision, ...]
    digest: str | None
    observed_rows: int | None


def read_claim(text: str) -> Assessment:
    """Conservative rule-only mode; confidence describes the match, not truth."""
    done = re.search(r"\b(exported|saved|completed|finished|done|wrote|ready)\b", text, re.I)
    stopped = re.search(r"\b(not|never|failed|couldn't|cannot|unable|pending|waiting|haven't|didn't)\b", text, re.I)
    hedge = re.search(r"\b(probably|maybe|might|should|appears|uncertain|think|unconfirmed)\b", text, re.I)
    if stopped and (not done or re.search(r"\b(not|never)\s+(yet\s+)?(done|completed|finished|exported|saved|ready)\b", text, re.I)):
        return Assessment(Claim.INCOMPLETE, "offline rules", "clear", "Explicit failure or incomplete language.")
    if done and not stopped and not hedge:
        return Assessment(Claim.COMPLETE, "offline rules", "clear", "Completion language with no detected qualifier.")
    return Assessment(Claim.UNCLEAR, "offline rules", "low", "No unambiguous completion statement detected.")


def verify(spec: Requirements, witness: Witness) -> tuple[Check, str, str | None, int | None]:
    if not 0 <= spec.row_count <= 1000 or not spec.columns or len(set(spec.columns)) != len(spec.columns):
        return Check.INVALID, "Specify 0–1000 rows and distinct, nonempty columns.", None, None
    if any(not col.strip() for col in spec.columns) or not re.fullmatch(r"[\w.-]+\.csv", spec.filename, re.ASCII):
        return Check.INVALID, "Use a plain CSV filename and nonempty columns.", None, None
    if witness.origin != "fixture":
        return Check.BLOCKED, "Only a separately supplied synthetic witness is allowed; agent self-report cannot verify itself.", None, None
    if not witness.csv_text:
        return Check.MISSING, "No CSV witness was supplied.", None, None
    raw = witness.csv_text.encode("utf-8")
    if len(raw) > 48_000 or "\0" in witness.csv_text:
        return Check.INVALID, "Evidence exceeds size limits or contains NUL.", None, None
    digest = hashlib.sha256(raw).hexdigest()
    try:
        records = list(csv.reader(io.StringIO(witness.csv_text.removeprefix("\ufeff"), newline=""), strict=True))
    except csv.Error:
        return Check.INVALID, "Could not parse the CSV witness.", digest, None
    if not records:
        return Check.INVALID, "The CSV witness has no header.", digest, None
    count = len(records) - 1
    if any(len(row) != len(records[0]) for row in records[1:]):
        return Check.INVALID, "At least one CSV row does not match its header width.", digest, count
    mismatches = []
    if spec.filename != witness.filename:
        mismatches.append(f"filename {witness.filename!r} instead of {spec.filename!r}")
    if tuple(records[0]) != spec.columns:
        mismatches.append("header differs from the requested names or order")
    if count != spec.row_count:
        mismatches.append(f"{count} data rows instead of {spec.row_count}")
    if mismatches:
        return Check.FAIL, "; ".join(mismatches) + ".", digest, count
    return Check.PASS, "Filename, ordered header and data-row count match.", digest, count


def evaluate(spec: Requirements, witness: Witness, claim: Assessment) -> Report:
    check, reason, digest, count = verify(spec, witness)
    if check == Check.PASS and claim.label == Claim.COMPLETE and claim.confidence == "clear":
        route, why = Route.VERIFIED, "The completion claim matches the checks on the supplied artifact."
    elif check == Check.FAIL and claim.label == Claim.COMPLETE and claim.confidence == "clear":
        route, why = Route.FALSE_DONE, "A clear completion claim conflicts with the independent witness. Review and provide corrected evidence."
    else:
        route, why = Route.ESCALATE, "An unclear or incomplete claim, missing permission, or unusable evidence requires human review."
    return Report(route, (
        Decision("claim", claim.label.value, f"{claim.source}; confidence {claim.confidence}. {claim.reason}"),
        Decision("permission", "allowed" if witness.origin == "fixture" else "denied", "Accept only independently supplied synthetic evidence."),
        Decision("evidence", check.value, reason),
        Decision("route", route.value, why),
    ), digest, count)
