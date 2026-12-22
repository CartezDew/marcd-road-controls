"""Build USControls.bin from OSM TSV and Census state boundaries.

Run from native with Python 3.11+, numpy, shapely 2 and pyshp. See Map README.
OSM contributors, ODbL 1.0. Keep attribution with the database.
"""
import argparse
import csv
import math
import struct
from pathlib import Path

import numpy as np
import shapefile
import shapely
from shapely.geometry import shape

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("--output", type=Path, default=Path("Marcd/Resources/USControls.bin"))
args = parser.parse_args()
states = {item.record.STUSPS: shape(item.shape.__geo_interface__)
          for item in shapefile.Reader(str(args.source / "marcd-state.zip")).iterShapeRecords()
          if int(item.record.STATEFP) <= 56}
assert len(states) == 51 and "DC" in states
counts = {state: [0, 0] for state in states}
roads = set("motorway trunk primary secondary tertiary residential service unclassified living_street".split())


def read_nodes(filename):
    records = {}
    with filename.open() as stream:
        assert next(stream).strip() == "?node\t?pos\t?dir"
        for line in stream:
            node, point, direction = line.rstrip("\n").split("\t")
            if not point.startswith("POINT("):
                continue
            lon, lat = map(float, point[6:-1].split())
            records[int(node.split("/")[-1][:-1])] = (lon, lat, direction.strip('"'))
    return records


def within_states(records):
    # Vectorized bounding box prefilter, then polygon containment.
    ids = np.fromiter(records, dtype=np.int64)
    x = np.fromiter((p[0] for p in records.values()), dtype=float)
    y = np.fromiter((p[1] for p in records.values()), dtype=float)
    result = {}
    for state, polygon in states.items():
        left, bottom, right, top = polygon.bounds
        indices = np.flatnonzero((x >= left) & (x <= right) & (y >= bottom) & (y <= top))
        shapely.prepare(polygon)
        hits = shapely.intersects_xy(polygon, x[indices], y[indices])
        for key in ids[indices[hits]]:
            result[int(key)] = state
    return result


def approaches(filename, records, regions):
    masks = {}
    with filename.open() as stream:
        assert next(stream).strip() == "?node\t?line\t?road"
        for line in stream:
            node, path, road = line.rstrip("\n").split("\t")
            key = int(node.split("/")[-1][:-1])
            if key not in regions or road.strip('"').removesuffix("_link") not in roads:
                continue
            if "LINESTRING(" not in path:
                continue
            lon, lat, direction = records[key]
            points = path.split("(", 1)[1].split(")", 1)[0].split(",")
            for i, pair in enumerate(points):
                u, v = map(float, pair.split())
                if abs(u-lon) > 0.000002 or abs(v-lat) > 0.000002:
                    continue
                for j, excluded in ((i-1, "backward"), (i+1, "forward")):
                    if not 0 <= j < len(points) or direction == excluded:
                        continue
                    a, b = map(float, points[j].split())
                    angle = math.degrees(math.atan2((lon-a)*math.cos(math.radians(lat)), lat-b))
                    masks[key] = masks.get(key, 0) | (1 << (round(angle / 12) % 30))
                break
    return masks


tiles = {}
for stop, name in [(1, "stop"), (0, "signals")]:
    records = read_nodes(args.source / f"marcd-{name}.tsv")
    regions = within_states(records)
    print(name, len(records), len(regions), flush=True)
    masks = approaches(args.source / f"marcd-{name}-roads.tsv", records, regions)
    if not stop:
        # Atlanta DOT CAB-0383. Use the intersection rather than the cabinet.
        records.setdefault(5426225868, (-84.500695, 33.6840152, ""))
        regions[5426225868] = "GA"
        masks.setdefault(5426225868, sum(1 << i for i in (0, 7, 14, 22)))
    for key, mask in masks.items():
        lon, lat, _ = records[key]
        counts[regions[key]][stop] += 1
        row, col = round(lat*1e6), round(lon*1e6)
        tile = (row // 20000, col // 20000)
        tiles.setdefault(tile, []).append((key, row, col, mask | stop << 31))
    print("matched", len(masks), flush=True)
    del records, regions, masks

# A truncated provider response can still include all states. Hold unusually
# large drops for review rather than silently shipping the partial file.
report = Path("scripts/road-control-counts.csv")
previous = {}
if report.exists():
    with report.open() as stream:
        previous = {r["state"]: (int(r["signals"]), int(r["stop_signs"])) for r in csv.DictReader(stream)}
for state, values in counts.items():
    if state in previous and any(new < old * 0.9 for new, old in zip(values, previous[state])):
        raise ValueError(f"Review coverage drop in {state} before replacing the index")
    if min(values) == 0:
        raise ValueError(f"Missing controls for {state}")
with args.output.with_suffix(".tmp").open("wb") as stream:
    stream.write(b"MRC1")
    for tile in sorted(tiles):
        for row in sorted(tiles[tile]):
            stream.write(struct.pack("<QiiI", *row))
args.output.with_suffix(".tmp").replace(args.output)
with report.open("w") as stream:
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["state", "signals", "stop_signs"])
    for state, values in sorted(counts.items()):
        writer.writerow([state, *values])
