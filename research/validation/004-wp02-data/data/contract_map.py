"""Session-specific NIFTY monthly allowlist from a separately pinned master."""
from datetime import date

from core.contracts import Instrument, require


def contract_map(master, day):
    indices = master["indices"]
    monthly = master["monthly"]
    require(type(indices) is list and type(monthly) is list, "master")
    result = {}
    for name in indices:
        require(name in ("NIFTY", "VIX") and name not in result, "index")
        result[name] = None
    listings = set()
    for fields in monthly:
        inst = Instrument.from_dict(fields)
        require(inst.expiry >= date.fromisoformat(day), "expired")
        key = inst.expiry, inst.strike, inst.side
        require(key not in listings, "ambiguous listing")
        listings.add(key)
        result[inst.instrument_id] = inst
    require(result, "empty master")
    return result


def resolve(row, listings):
    name = row["instrument_id"]
    expected = listings[name]
    if expected is None:
        require(row["instrument"] is None, "index")
    else:
        require(Instrument.from_dict(row["instrument"]) == expected, "identity")
    return name
