"""Single offline evidence entry point; candle estimates are never fills."""
from dataclasses import dataclass
from decimal import Decimal, localcontext
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile
from execution import replay

@dataclass(frozen=True)
class Conservative:
    reason: str
    blocks_entry: bool
    ambiguous: bool
    candle_net_estimate: Decimal | None
    stress_net_estimate: Decimal | None
    stress_exit_reference: Decimal | None
    executable_fill: bool = False

def worst_case(proposal, risk, candles, *, slip_bps=50, round_trip_fee=100):
    """Stop-first native replay plus an adverse-low execution stress, never a quoted fill."""
    last = None
    def stream():
        nonlocal last
        for bar in candles:
            last = bar
            yield bar
    r = replay(proposal,risk,stream(),slip_bps=slip_bps,round_trip_fee=round_trip_fee,
               target_first_stress=False)
    if r.net is None:
        return Conservative(r.reason,r.blocks_entry,r.ambiguous,None,None,None)
    # If an adverse stop is triggered, the candle low is a pessimistic fill
    # reference for stress only. Known next-open exits and capped targets keep
    # native timing and price; no contract or later candle can substitute.
    stress, ref = r.net, None
    if r.reason in ("stop","gap_stop"):
        with localcontext() as ctx:
            ctx.prec=50
            ref=Decimal(str(last.low))
            haircut=Decimal(slip_bps)/10000
            buy=Decimal(str(r.events[0].price))
            low_net=(ref*(1-haircut)-buy)*risk.quantity-r.fees
            stress=min(r.net,low_net)
    return Conservative(r.reason,r.blocks_entry,r.ambiguous,r.net,stress,ref)

ROOT = Path("/srv/gdv2-research")
SOURCE = ROOT / "inputs"
ARTIFACTS = {
 "claude_reference": (ROOT/"claude-integration-review.Is47PV/reference.zip","47b1d06d1015cb25a643584c15eb9dc6f3a8c1265ce410acbd1cec7da87c87dc","synthetic_fixture"),
 "index_candles": (SOURCE/"observed-index/nifty.json","bb3ffdc0e4dd7e21f5aa12a5cc38c35858117cdb5c48ca2dc9c6893c5334acb9","retrospective"),
 "vix_candles": (SOURCE/"observed-index/vix.json","31722ace8b08a22f5be7d6f29e2c8d777c014f224e238aeb07ca52cf77110364","retrospective"),
 "option_candles": (SOURCE/"observed-options/candles.json","c67ca41ff8015b3c6d1a93333d636159e7e9346828f8202ec76d8ba985320ec8","retrospective"),
}
def verified(path, digest):
    with path.open("rb") as f: raw=f.read(16000001)
    if len(raw)>16000000 or sha256(raw).hexdigest()!=digest:
        raise ValueError("unverified evidence bytes")
    return raw

def evidence_report():
    from io import BytesIO
    out={}
    for name,(path,digest,tier) in ARTIFACTS.items():
        raw=verified(path,digest)
        if tier=="synthetic_fixture":
            with ZipFile(BytesIO(raw)) as archive:
                samples=[n for n in archive.namelist() if n.endswith("_synthetic.json")]
                if len(samples)!=2:raise ValueError("unexpected reference fixture inventory")
            count=len(samples)
        else:
            count=len(json.loads(raw)["rows"])
        out[name]=dict(tier=tier,sha256=digest,count=count,training_eligible=False,
                       executable_quote_evidence=False)
    return {"sources":out,"decision_authority":False,
            "execution_stress":"stop_first_plus_adverse_low; no inferred fill if evidence is missing"}
if __name__=="__main__":
    print(json.dumps(evidence_report(),indent=2,sort_keys=True))

