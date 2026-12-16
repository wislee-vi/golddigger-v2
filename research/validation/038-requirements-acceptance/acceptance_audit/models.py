"""Verify a reviewed snapshot. Never import candidate code or infer promotions."""
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path("/srv/gdv2-research")
FILE = Path(__file__).resolve().parents[1] / "ACCEPTANCE-MANIFEST.json"
BRIEF = "OPUS-BRIEF-extracted.txt"
EXTENSIONS = """AUTONOMOUS-MARKET-INTELLIGENCE DATA-ANALYSIS-QA DATA-SCOPE-DECISION
DIRECTIONAL-INTELLIGENCE DYNAMIC-DECISION EXPONENTIAL-LEARNING FAIR-VALUE-FORWARD-VISION
MILESTONES PATTERN-INTELLIGENCE QUANTUM-ML SELF-SUFFICIENT-NEURAL UNIFIED-ML-MEMORY
WHAT-IF-MATHEMATICS""".split()
LEVELS = ("code_present", "synthetic_tested", "integrated", "observed_data_tested",
          "empirically_validated", "accepted")
# Manual review findings, scoped to the pinned files and independent reruns.
PAIRS = (
    ("fidelity vs logistic", "mature regime labels and stability by session"),
    ("fidelity vs RBF SVC", "CE opportunities including rejections and net barriers"),
    ("fidelity vs RBF", "PE cohorts and confirmation coverage"),
    ("mapped vs plain CUSUM", "separate exit and opposite-entry outcomes"),
    ("fidelity kernel vs linear logistic", "timestamped eligible and rejected decisions"),
    ("QUBO vs enumeration", "simultaneous eligible chain and executable costs"),
    ("fidelity vs RBF ridge", "independent IV vintages and exact premium paths"),
    ("mapped vs classical quantiles", "action paths beyond fixed-horizon giveback proxy"),
    ("weighted vs ordinary Kaplan-Meier", "duration endpoints and censoring provenance"),
    ("projector vs Euclidean medoids", "adjudicated errors and unknown cases"),
    ("held-out temperature scaling of paired scores", "reliability and abstention under drift"),
    ("annealing vs random search", "fresh post-selection evaluation under equal budgets"),
)
# A missing demonstration stays untested. Explicit contrary evidence is separate.
GAPS = (
    ("NOT_MET", [14, 26], "Selective disputes and cutoff regression remain red"),
    ("NOT_MET", [22, 27], "Original vintage, expiry identity and continuous held quotes unverified"),
    ("UNTESTED", [19, 23], "Need end-to-end availability, purge and leakage audit"),
    ("UNTESTED", [22, 23], "No independent stateful net sample with uncertainty"),
    ("NOT_MET", [18, 23], "Previously inspected dates cannot serve as final holdout"),
    ("UNTESTED", [22, 27], "Need matched spread, delay, gap and cost stress"),
    ("UNTESTED", [26], "Need all planned lots, budgets, exposures and realized gap ledger"),
    ("UNTESTED", [22], "Need concentration and largest-winner removal on eligible ledger"),
    ("UNTESTED", [], "No verified forward session ledger"),
    ("UNTESTED", [], "No reconciled forward trade ledger"),
    ("NOT_MET", [15, 17, 21, 26], "Reconciliation failed and system recovery remains undemonstrated"),
    ("NOT_MET", [], "Research authorization only"),
    ("UNTESTED", [24], "No integrated absent/failure byte comparison"),
    ("UNTESTED", [24], "No complete concern dispositions and independent decision audit"),
    ("UNTESTED", [24], "No forward flag cohort, lift uncertainty or independent approval"),
)
PIN = "18924113edf5c016edd9ecb7622c52d601fca0823406ba40e42746c92bd02a93"


def snapshot():
    hashes = {}

    def read(path):
        key = str(path.relative_to(ROOT))
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(key)
        with path.open("rb") as stream:
            data = stream.read(1_000_001)
        if not data.strip() or len(data) > 1_000_000:
            raise ValueError(key)
        hashes[key] = sha256(data).hexdigest()
        return data.decode()

    inputs = ROOT / "inputs"
    lines = read(inputs / BRIEF).splitlines()
    extensions = {name: read(inputs / (name + ".md")) for name in EXTENSIONS}
    challengers = re.split(r"ML\d\d ", extensions["QUANTUM-ML"].splitlines()[2])[1:]
    challengers[1] = "bull: quantum kernel SVC"  # shared ML02 and ML03 clause
    notes, runs = {}, {}
    for n in (14, 15, 17, 18, 19, 21, 22, 23, 24, 26, 27, 28, *range(29, 35)):
        directory, = (ROOT / "validation").glob(f"{n:03}-*")
        note, = directory.glob("*.md")
        read(note)
        key = str(note.relative_to(ROOT))
        notes[str(n)] = key
        if n == 26:
            read(directory / "tests/test_risk_stress.py")
        if n >= 29:
            code, = directory.glob("ml_*/models.py")
            test, = directory.glob("tests/test_ml_*.py")
            files = [code, code.with_name("__init__.py"), test]
            for path in files:
                read(path)
            runs[str(n)] = dict(note=key, files=[str(p.relative_to(ROOT)) for p in files],
                                independent_synthetic_passes=(9, 8, 10, 7, 8, 8)[n-29])

    models = {}
    for i, (comparison, missing) in enumerate(PAIRS):
        line = 523 + 2*i
        ident, name, method, stage = re.split(r"\s{2,}", lines[line-1].strip())
        if ident != f"ML{i+1:02}":
            raise ValueError(ident)
        models[ident] = dict(brief_line=line, name=name, method=method, stage=stage,
                             quantum_requirement=challengers[i].rstrip("; ."),
                             comparison=comparison, missing=missing, run=str(29+i//2),
                             evidence={level: j < 2 for j, level in enumerate(LEVELS)})
    gates = {}
    for i, (status, refs, gap) in enumerate(GAPS):
        line = 919 + 2*i if i < 12 else (1226, 1228, 1230)[i-12]
        ident = f"G{i+1:02}"
        raw = " ".join(" ".join(lines[line-1:line+(2 if i == 14 else 0)]).split())
        if ident not in raw:
            raise ValueError(ident)
        gates[ident] = dict(brief_line=line, requirement=raw.replace(ident, "").replace("  ", " ").strip(),
                            status=status, gap=gap, sources=[notes[str(n)] for n in refs])
    return dict(scope="GD-001–GD-019 research only", certification="NOT_CERTIFIED",
                brief="inputs/"+BRIEF, quantum_source="inputs/QUANTUM-ML.md#L3",
                wp09_dependencies=["WP02", "WP03", "WP07", "WP08"],
                runs=runs, models=models, gates=gates, notes=notes, sha256=hashes)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode()+b"\n"


def check(manifest):
    actual = canonical(manifest)
    if sha256(actual).hexdigest() != PIN:
        raise ValueError("Manifest differs from reviewed record")
    expected = snapshot()
    if canonical(expected) != actual:
        raise ValueError("Source or evidence drift. Independent review required")
    return "Reviewed snapshot matches. NOT_CERTIFIED"


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON key")
    return result


if __name__ == "__main__":
    print(check(json.loads(FILE.read_text(encoding="utf8"), object_pairs_hook=unique)))
