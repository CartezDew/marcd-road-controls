"""Refresh national public OSM camera nodes. Never send driver locations."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
from count_changes import compare, records

def run(*args):
    subprocess.run(args,check=True)

query = """[out:json][timeout:160];area["ISO3166-1"="US"]["admin_level"="2"]->.us;
(node["highway"="speed_camera"](area.us);
node["surveillance:type"~"^(ALPR|ANPR)$",i]["manufacturer"~"flock",i](area.us););out body;"""
source = Path(os.environ["RUNNER_TEMP"]) / "cameras.json"
run("curl","-fsSLG","--retry","2","--retry-delay","90","--max-time","210",
    "-A","MarcdRoadControls/1.0 (+https://github.com/CartezDew/marcd-road-controls)",
    "--data-urlencode","data="+query,"https://overpass-api.de/api/interpreter","-o",str(source))
raw=json.loads(source.read_bytes())
if raw.get("remark") or not raw.get("elements"):
    raise ValueError("Incomplete Overpass response")
stamp=dt.datetime.fromisoformat(raw["osm3s"]["timestamp_osm_base"])
if not dt.timedelta() <= dt.datetime.now(dt.timezone.utc)-stamp <= dt.timedelta(days=7):
    raise ValueError("Stale or future camera snapshot")
version=int(stamp.timestamp())
run("python3","scripts/build-camera-index.py",str(source))
binary=Path("Marcd/Resources/USCameras.bin")
new=records(binary,True)
manifest=Path("cameras.json")
previous=json.loads(manifest.read_text()) if manifest.exists() else None
digest=hashlib.sha256(binary.read_bytes()).hexdigest()
if previous:
    if version < previous["version"]:
        raise ValueError("Camera source regressed")
    old=Path(os.environ["RUNNER_TEMP"])/"USCameras.bin"
    run("gh","release","download","cameras-"+str(previous["version"]),"-p",old.name,"-D",str(old.parent))
    if hashlib.sha256(old.read_bytes()).hexdigest()!=previous["sha256"]:
        raise ValueError("Prior camera hash mismatch")
    changes=compare(records(old,True),new)
    if any(row["removed"]>row["before"]*0.10 for row in changes.values()):
        raise ValueError("Camera removal guard exceeded")
else:
    changes={k:dict(now=len(v),before=None,added=None,removed=None,changed=None,net=None) for k,v in new.items()}
print(json.dumps(changes))
Path("camera-changes.json").write_text(json.dumps(changes,indent=2)+"\n")
if previous and digest==previous["sha256"]:
    print("Camera data unchanged")
    raise SystemExit
if previous and version<=previous["version"]:
    raise ValueError("Duplicate source version")
manifest.write_text(json.dumps(dict(version=version, bytes=binary.stat().st_size, sha256=digest))+"\n")
