"""Closed schemas for already decoded, local research records."""
from dataclasses import dataclass
import math
import re
import unicodedata

MAX_FACTS = 64
MAX_CLAIMS = 8
MAX_PROPOSALS = 3
ACTIONS = ("check_data_quality", "replicate_analysis", "review_assumptions")


class Invalid(ValueError):
    """Only fixed reason codes should reach the audit log."""


def record(obj, *fields):
    if (type(obj) is not dict or len(obj) != len(fields)
            or any(type(k) is not str or k not in fields for k in obj)):
        raise Invalid("invalid_record")
    return obj.copy()


def identifier(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        raise Invalid("invalid_identifier")
    return value


def sanitize_text(value):
    """Normalize untrusted plain text for isolation. Never interpret instructions."""
    if type(value) is not str or len(value) > 2048:
        raise Invalid("invalid_text")
    normalized = unicodedata.normalize("NFKC", value)
    clean = "".join(c if c.isprintable() else " " for c in normalized)
    clean = " ".join(clean.split())
    if len(clean) > 2048:
        raise Invalid("invalid_text")
    return clean


def items(values, limit):
    if type(values) is not list or len(values) > limit:
        raise Invalid("invalid_list")
    return tuple(values)


@dataclass(frozen=True)
class Fact:
    fact_id: str
    evidence_id: str
    metric: str
    unit: str
    value: int | float


def facts(values, limit):
    result = {}
    for row in items(values, limit):
        data = record(row, "fact_id", "evidence_id", "metric", "unit", "value")
        value = data.pop("value")
        if type(value) not in (int, float) or abs(value) > 10**15 or not math.isfinite(value):
            raise Invalid("invalid_value")
        fact = Fact(value=value, **{k: identifier(v) for k, v in data.items()})
        if fact.fact_id in result:
            raise Invalid("duplicate_fact")
        result[fact.fact_id] = fact
    return result


@dataclass(frozen=True)
class Proposal:
    action: str
    fact_ids: tuple[str, ...]


def proposals(values):
    result = []
    for row in items(values, MAX_PROPOSALS):
        data = record(row, "action", "fact_ids")
        action = identifier(data["action"])
        refs = tuple(sorted(identifier(v) for v in items(data["fact_ids"], MAX_CLAIMS)))
        if action not in ACTIONS or not refs or len(set(refs)) != len(refs):
            raise Invalid("invalid_proposal")
        proposal = Proposal(action, refs)
        if proposal in result:
            raise Invalid("duplicate_proposal")
        result.append(proposal)
    return tuple(result)
