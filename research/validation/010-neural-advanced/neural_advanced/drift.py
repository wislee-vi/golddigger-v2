"""Fixed, descriptive checks on independent session summaries."""
from statistics import fmean, pstdev
from .calibration import check


def shifted(reference, recent):
    for group in (reference, recent):
        check(type(group) is tuple and 10 <= len(group) <= 4096 and
              all(type(x) in (int, float) and abs(x) <= 2**53 for x in group),
              'invalid drift evidence')
    return abs(fmean(recent)-fmean(reference)) > 3 * max(pstdev(reference), 1e-6)
