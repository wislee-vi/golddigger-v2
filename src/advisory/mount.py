"""Only the dedicated systemd unit loads this production preview."""
from pathlib import Path
import json
import os
from desk_binding import HOST, desk_controls
home = Path(__file__).resolve().parent
binding = json.loads((home / "owner-binding.json").read_text())
if binding.get("site") != HOST:
    raise RuntimeError("wrong advisory host binding")
state = Path(os.environ["STATE_DIRECTORY"])
app = desk_controls(state / "preferences.sqlite", owner_digest=binding["owner_identity_sha256"])
