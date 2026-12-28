# US road controls

Weekly snapshots of mapped stop signs and traffic signals across all 50 states and DC. Coverage varies. These points do not indicate current signal phases or determine driving obligations.

Database © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), distributed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Inputs include [QLever OSM](https://qlever.dev/osm), [Census state boundaries](https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_state_500k.zip) and [Atlanta DOT CAB-0383](https://dpwgis.atlantaga.gov/hostingserver/rest/services/Traffic_Signal_Controller_Cabinet/FeatureServer/0).

Releases include the full editable database, per-state counts and a JSON manifest with UTC Unix source timestamp, byte length and SHA-256. After the four ASCII bytes MRC1, read little-endian records with Python struct format `<QiiI` for OSM node ID, latitude and longitude in millionths of a degree and flags. Bit 31 identifies stops. Bits 0–29 mark approaching bearings in 12° steps. Sort by latitude and longitude each floor-divided by 20000.

Run `bash scripts/fetch-road-controls.sh /absolute/empty/staging/directory` with Python 3.12, numpy 2, shapely 2 and pyshp 2.3, then `python3 scripts/package.py`. Keep the large intermediate inputs outside this repository. Review failed coverage checks before changing the baseline.

## Camera snapshots

Tuesday at 09:43 UTC, an independent job checks United States speed cameras and Flock ALPR/ANPR nodes in OpenStreetMap via Overpass. The tags and exclusions are in scripts/build-camera-index.py. Coverage, direction and current operation are unverified. These are mapped objects, not live radar detections.

Camera releases use cameras-<UTC Unix timestamp>, leave the latest controls release in place and include USCameras.bin, cameras.json and camera-changes.json. Camera records use MRC1 with a final word of 1 for speed or 2 for Flock. The baseline has no prior counts. Later snapshots compare stable IDs within each category. An ID retained with a changed position or flags counts as changed. A change of category counts as a removal and an addition. Use python3 scripts/count_changes.py controls OLD NEW to compare two national control files.
