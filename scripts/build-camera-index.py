"""Offline OSM snapshot. © OpenStreetMap contributors, ODbL 1.0.

Run with two Overpass JSON exports (speed, Flock) from the US admin area.
node["highway"="speed_camera"](area.us);
node["surveillance:type"~"^(ALPR|ANPR)$",i]["manufacturer"~"flock",i](area.us);
Use out body. Keep raw source files outside source control.
"""
import json
import struct
import sys
from collections import Counter
from pathlib import Path

records = {}
for path in sys.argv[1:]:
    result = json.loads(Path(path).read_text())
    for node in result if isinstance(result, list) else result["elements"]:
        tags = node["tags"]
        if node["type"] != "node" or any(tags.get(k) not in (None, "no") for k in
                ("proposed", "construction", "disused", "abandoned", "removed", "demolished", "inactive")):
            continue
        if tags.get("operational_status", "operational") != "operational":
            continue
        if tags.get("highway") == "speed_camera":
            kind = 1
        elif (tags.get("surveillance:type", "").upper() in ("ALPR", "ANPR") and
              tags.get("manufacturer", "").lower().strip() in
              ("flock safety", "flock group inc.", "flock", "flock safety inc", "flocksafety")):
            kind = 2
        else:
            continue
        lat, lon = round(node["lat"] * 1e6), round(node["lon"] * 1e6)
        records[node["id"]] = (lat, lon, kind)
counts = Counter(r[2] for r in records.values())
if counts[1] < 1000 or counts[2] < 90000:
    raise ValueError("Incomplete camera source")
print(counts)
# Same cell search as USControls, separate file so older apps cannot
# interpret a camera as a traffic light. Last word holds the camera type.
data = bytearray(b"MRC1")
for key, (lat, lon, kind) in sorted(records.items(), key=lambda r:
        (r[1][0] // 20000, r[1][1] // 20000, r[0])):
    data.extend(struct.pack("<QiiI", key, lat, lon, kind))
Path("Marcd/Resources/USCameras.bin").write_bytes(data)
