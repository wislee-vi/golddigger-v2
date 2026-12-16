"""Offline review of precomputed synthetic evidence and JSON proposals."""
import hmac
import json
import re
import sqlite3
from datetime import datetime, timedelta

from .audit import VERSION, digest

CHECKS = ("leakage", "selection_bias", "largest_winner_removal", "cost_slippage",
          "regime_coverage", "parameter_fragility", "state_machine_risk",
          "whole_lot_budget", "provenance_expiry", "independent_sessions",
          "baseline_consistency", "untested_changes")
RESULTS = ("PASS", "CONCERN", "BLOCK_RECOMMENDED", "NOT_ASSESSABLE")


class Invalid(ValueError):
    pass


def require(condition, reason="invalid_schema"):
    if not condition:
        raise Invalid(reason)


def fields(row, names):
    require(type(row) is dict and set(row) == set(names.split()))
    return row


def unique(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def decode(raw):
    require(type(raw) is str and len(raw) <= 65536)
    parsed = json.loads(raw, object_pairs_hook=unique)
    require(not re.search(r"(?i)bearer |sk-|AKIA[A-Z0-9]{16}|account[_ -]?id|"
                          r"api[_ -]?key|password|token\s*[=:]|(?<![a-zA-Z0-9])\d{9,}(?![a-zA-Z0-9])", json.dumps(parsed, ensure_ascii=False)),
            "redaction")
    return parsed


def label(value):
    require(type(value) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", value))
    return value


def note(value):
    require(type(value) is str and 3 <= len(value.strip()) <= 300 and value.isprintable())
    return value


def prose(value):
    require(not any(c.isnumeric() for c in note(value)), "unstructured_number")


def number(value):
    require(type(value) in (float, int) and abs(value) <= 10**15)


def rows(value, limit, minimum=0):
    require(type(value) is list and minimum <= len(value) <= limit)
    return value


def facts(values, limit):
    result = {}
    for fact in rows(values, limit, 1):
        fields(fact, "fact_id evidence_id metric unit value")
        for key in ("fact_id", "evidence_id", "metric", "unit"):
            label(fact[key])
        number(fact["value"])
        require(fact["fact_id"] not in result)
        result[fact["fact_id"]] = fact
    return result


def validate_refs(refs, claims, minimum=1):
    keys = [label(key) for key in rows(refs, 8, minimum)]
    require(len(set(keys)) == len(keys) and set(keys) <= claims.keys())
    return set(keys)


def hypothesis(item, prior):
    fields(item, "id statement mechanism falsifiable_metric dataset_spec preregistered_threshold "
           "expected_sign quick_test_level multiple_testing_increment depends_on_player "
           "risk_of_overfit prior_related_failures")
    for key in ("id", "falsifiable_metric", "dataset_spec", "depends_on_player"):
        label(item[key])
    for key in ("statement", "mechanism", "risk_of_overfit"):
        prose(item[key])
    number(item["preregistered_threshold"])
    require(item["expected_sign"] in ("positive", "negative"))
    require(item["quick_test_level"] in ("L0", "L1", "L2", "L3", "L4"))
    require(type(item["multiple_testing_increment"]) is int and item["multiple_testing_increment"] == 1)
    failures = [label(x) for x in rows(item["prior_related_failures"], 32)]
    require(len(set(failures)) == len(failures))
    require(item["id"] not in CHECKS)
    for old in prior:
        require(old["id"] != item["id"], "duplicate_id")
        require(any(old[k].casefold().strip() != item[k].casefold().strip()
                    for k in ("statement", "mechanism", "dataset_spec")), "repeat_hypothesis")


class Review:
    def __init__(self, audit, *, enabled=False, pins=None, reviewers=()):
        if type(enabled) is not bool:
            raise TypeError("boolean required")
        self.audit = audit
        self.enabled = enabled
        self.pins = dict(pins or {})
        self.reviewers = frozenset(reviewers)

    def _run(self, operation):
        if self.enabled is not True:
            return {"status": "disabled"}

        def build(history, now):
            try:
                return operation(history, now)
            except Invalid as error:
                return dict(status="gap", reason=str(error),
                            claim_mismatches=int(str(error) == "claim_mismatch"))
            except (ValueError, TypeError, RecursionError, OverflowError):
                return dict(status="gap", reason="invalid_input")
        try:
            return self.audit._append(build)
        except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RecursionError):
            return dict(status="abstained", reason="audit_unavailable")

    def submit(self, evidence, candidate):
        def build(history, now):
            source = fields(decode(evidence), "schema_version snapshot_id candidate_id "
                            "partition available_at facts")
            require(source["schema_version"] == VERSION and source["partition"] == "derived")
            pin = self.pins.get(label(source["snapshot_id"]))
            fingerprint = digest(source)
            require(type(pin) is str and hmac.compare_digest(pin, fingerprint), "untrusted")
            available = datetime.fromisoformat(source["available_at"])
            require(timedelta() <= now - available <= timedelta(days=1), "stale_or_future")
            trusted = facts(source["facts"], 64)
            data = fields(decode(candidate), "schema_version input_hash model_id prompt_hash "
                          "ts_ist candidate_id claims checks hypotheses residual_risks questions_for_approver")
            require(data["schema_version"] == VERSION and data["input_hash"] == fingerprint)
            require(label(data["candidate_id"]) == source["candidate_id"])
            label(data["model_id"])
            require(re.fullmatch("[0-9a-f]{64}", data["prompt_hash"]))
            stamp = datetime.fromisoformat(data["ts_ist"])
            require(stamp.utcoffset() == timedelta(hours=5, minutes=30) and available <= stamp <= now)
            claims = facts(data["claims"], 8)
            for key, claim in claims.items():
                require(key in trusted and digest(claim) == digest(trusted[key]), "claim_mismatch")
            pending, used, names = [], set(), set()
            for check in rows(data["checks"], len(CHECKS), len(CHECKS)):
                fields(check, "name result reasoning evidence_refs")
                name = label(check["name"])
                require(name in CHECKS and name not in names and check["result"] in RESULTS)
                names.add(name)
                prose(check["reasoning"])
                used.update(validate_refs(check["evidence_refs"], claims,
                                          int(check["result"] != "NOT_ASSESSABLE")))
                if check["result"] != "PASS":
                    pending.append(name)
            require(used == claims.keys())
            for key in ("residual_risks", "questions_for_approver"):
                for text in rows(data[key], 12):
                    prose(text)
            prior = []
            today = 0
            for event in history:
                if event["status"] == "review_only":
                    items = event["record"]["hypotheses"]
                    prior.extend(items)
                    if event["ts_ist"][:10] == now.date().isoformat():
                        today += len(items)
            items = rows(data["hypotheses"], 3)
            require(today + len(items) <= 3, "daily_limit")
            failed = {e["target"] for e in history if e.get("disposition") in ("failed", "rejected")}
            for item in items:
                hypothesis(item, prior)
                require(set(item["prior_related_failures"]) <= failed, "unknown_failure")
                prior.append(item)
            version = digest([VERSION, data["model_id"], data["prompt_hash"]])
            return dict(status="review_only", record=data, output_hash=digest(data),
                        review_version=version, pending=pending, multiple_testing_count=len(prior),
                        claim_mismatches=0)
        return self._run(build)

    def respond(self, seq, target, reviewer, disposition, rationale):
        def build(history, now):
            require(label(reviewer) in self.reviewers, "unknown_reviewer")
            require(type(seq) is int and 1 <= seq <= len(history))
            entry = history[seq - 1]
            require(entry["status"] == "review_only")
            label(target)
            if target in entry["pending"]:
                require(disposition in ("resolved", "accepted_risk"))
            else:
                require(target in [h["id"] for h in entry["record"]["hypotheses"]])
                require(disposition in ("failed", "rejected"))
            require(not any(e.get("parent") == seq and e["target"] == target for e in history),
                    "already_answered")
            note(rationale)
            decode(json.dumps([reviewer, rationale]))
            return dict(status="response", parent=seq, target=target, reviewer=reviewer,
                        disposition=disposition, rationale=rationale)
        return self._run(build)
