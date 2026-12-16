"""Read-only evidence review. No promotion interface."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

MANIFEST = Path(__file__).resolve().parents[1] / "SHADOW-MANIFEST.json"
PIN = "d4e83da69a40290bb913038745e203ad2127a127c4323c13640385999009fc13"
GATES = tuple(f"G{i:02}" for i in range(1, 16))


def verify():
    raw = MANIFEST.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("manifest mismatch")
    record = json.loads(raw)
    pins = record["sha256"]
    for name, digest in pins.items():
        path = Path(name)
        if path.resolve(strict=True) != path or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"candidate mismatch {name}")
    for root in record["roots"].values():
        for path in Path(root).rglob("*"):
            if path.is_symlink() or (path.is_file() and not path.name.startswith(".")
                                     and str(path) not in pins):
                raise ValueError(f"unexpected candidate file {path}")
    return record


def require(ok, message):
    if not ok:
        raise ValueError(message)


def smoke():
    """Private isolated interpreter, disposable fixtures and separate clocks."""
    from dataclasses import replace
    from unittest.mock import patch

    require(sys.flags.isolated and sys.dont_write_bytecode, "worker isolation")
    roots = verify()["roots"]
    for key in ("035", "036", "003", "004", "005", "006", "007", "008",
                "009", "010", "011", "012", "013", "017", "021"):
        sys.path.append(roots[key])
        if key in ("009", "013", "017", "021", "036"):
            sys.path.append(roots[key] + "/tests")

    import test_hardening as hard
    import test_ml_shadow as ml
    from risk_reconciliation import HardenedCoordinator
    from core.contracts import Status

    case = hard.Hardening()
    try:
        case.setUp()
        with patch.object(hard, "Coordinator", HardenedCoordinator):
            study = case.start()
        args = (*hard.ARGS[:-1], hard.u.A)
        result = study.run(*args)
        held = study.book.position
        require(type(study) is HardenedCoordinator and result.reason == "unresolved"
                and result.net is None and held.state.status is Status.UNRESOLVED
                and study.state.unresolved and study.engine.blocked
                and not study.book.mark_valid, "unsafe cutoff")
        dev, queries = ml.fixture()
        shadow = ml.freeze(dev)
        rows = shadow.evaluate(queries)
        require(set(rows) == {f"ML{i:02}" for i in range(1, 13)}
                and rows == shadow.evaluate(queries), "incomplete or unstable ML")
        for key, row in rows.items():
            require(row.shadow_only and row.reason is None and row.baseline is not None
                    and row.challenger is not None
                    and row.source_sha256 == ml.REGISTRY[key].sha256, key)
        require(rows["ML12"].challenger.status == "manual_review_required", "adaptation")
        retry = study.run(replace(hard.u.F, at=hard.u.Z), *hard.ARGS[1:])
        require(retry.reason == "blocked" and study.book.position == held
                and study.engine.blocked, "unresolved retry")
    finally:
        require(case.doCleanups(), "fixture cleanup")
    return {"cutoff": "UNRESOLVED", "retry": "blocked", "shadow_models": len(rows)}


def worker():
    def guard(event, args):
        if event.startswith(("socket.", "subprocess.", "os.system", "os.exec", "os.spawn")):
            raise PermissionError(event)
    sys.addaudithook(guard)
    print(json.dumps(smoke()))


def run_smoke():
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker"],
            cwd=tmp, env={"TMPDIR": tmp}, capture_output=True, text=True, timeout=60)
        require(proc.returncode == 0, proc.stderr or "worker failed")
        evidence = json.loads(proc.stdout)
        require(evidence == {"cutoff": "UNRESOLVED", "retry": "blocked",
                             "shadow_models": 12}, "unexpected smoke output")
        return evidence


def check():
    report = dict(local_research="NO_GO", shadow_on_fresh_data="NO_GO",
                  certification="NOT_CERTIFIED", real_money_release="NO_GO",
                  manifest="UNVERIFIED", gates=dict.fromkeys(GATES, "UNVERIFIED"),
                  blockers=["labels unverified", "positions not reconciled",
                            "production approval absent", "no joint pipeline"])
    try:
        record = verify()
        report["manifest"] = "MATCH"
        report["gates"] = {key: record["gates"][key]["status"] for key in GATES}
        report["separate_smokes"] = run_smoke()
        report["local_research"] = "GO_SYNTHETIC_ONLY"
    except Exception as exc:
        report["error"] = f"{type(exc).__name__} {exc}"
    report["blockers"].extend(k for k, status in report["gates"].items() if status != "MET")
    return report


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        result = check()
        print(json.dumps(result, indent=2))
        sys.exit(2 if "error" in result else 1)
