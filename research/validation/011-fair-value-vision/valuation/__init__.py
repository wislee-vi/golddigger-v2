"""Offline research only. No execution authority."""
from datetime import datetime
from math import isfinite


def aware(t):
    return isinstance(t, datetime) and t.utcoffset() is not None


def finite(*values):
    return all(type(x) in (int, float) and isfinite(x) for x in values)


def reject(reason):
    return {"abstain": True, "reason": reason}
