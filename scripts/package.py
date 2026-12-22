"""Create the release manifest from a verified national extraction."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

resources = Path("Marcd/Resources")
date = (resources / "road-control-date.txt").read_text().strip()
version = int(dt.datetime.strptime(date, "%Y-%m-%d %H:%M UTC").replace(tzinfo=dt.timezone.utc).timestamp())
with Path("scripts/road-control-counts.csv").open() as f:
    states = list(csv.DictReader(f))
if len(set(r["state"] for r in states)) != 51 or len(states) != 51:
    raise ValueError("Missing state coverage")
counts = [int(row[key]) for row in states for key in ("signals", "stop_signs")]
data = (resources / "USControls.bin").read_bytes()
if (min(counts) <= 0 or data[:4] != b"MRC1" or len(data) != 4 + 20 * sum(counts)
        or not 20_000_004 <= len(data) <= 64_000_004):
    raise ValueError("Unexpected national control file")
manifest = dict(version=version, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
Path("manifest.json").write_text(json.dumps(manifest) + "\n")
