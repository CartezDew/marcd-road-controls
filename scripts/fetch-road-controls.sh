#!/bin/bash
# Optional offline refresh. Use a private staging directory for the large source files.
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"
cd "${1:?Pass a staging directory}"
agent='MarcdRoadControls/1.0 (+https://github.com/CartezDew/marcd-road-controls)'
function source_timestamp() {
    curl -fsSL -A "$agent" --retry 2 --max-time 30 'https://qlever.dev/api/osm-planet?cmd=stats' -o marcd-stats.json || return 1
        python3 -c 'import json, sys, datetime as dt
stamp = json.load(sys.stdin)["name-index"].split("updates until ")[-1]
observed = dt.datetime.strptime(stamp, "%Y-%m-%d %H:%M UTC").replace(tzinfo=dt.timezone.utc)
age = dt.datetime.now(dt.timezone.utc) - observed
if not dt.timedelta() <= age <= dt.timedelta(days=7):
    sys.exit("OSM source timestamp is stale or in the future. Keeping the existing index.")
print(stamp)' < marcd-stats.json
}
stamp=$(source_timestamp)
previous=$(cat "$root/Marcd/Resources/road-control-date.txt")
if [[ "$stamp" == "$previous" && -s "$root/Marcd/Resources/USControls.bin" ]]; then
    echo "Road controls already current for $stamp."
    exit 0
fi
if [[ "$stamp" < "$previous" ]]; then
    echo "Refusing to replace newer controls." >&2
    exit 1
fi
curl -fsSL https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_state_500k.zip -o marcd-state.zip
prefixes='PREFIX osmkey: <https://www.openstreetmap.org/wiki/Key:>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
PREFIX geof: <http://www.opengis.net/def/function/geosparql/>
PREFIX way: <https://www.openstreetmap.org/way/>'
for kind in stop traffic_signals; do
    name=${kind/traffic_signals/signals}
    for data in nodes roads; do
        file="marcd-$name.tsv"
        fields='?node ?pos ?dir'
        details='OPTIONAL { ?node osmkey:direction ?dir }'
        if [[ "$data" == roads ]]; then
            file="marcd-$name-roads.tsv"
            fields='?node ?line ?road'
            details='?member way:member_id ?node . ?way way:member ?member ; osmkey:highway ?road ; geo:hasGeometry/geo:asWKT ?line .'
        fi
        query="$prefixes SELECT $fields WHERE {
            ?node osmkey:highway \"$kind\" ; geo:hasGeometry/geo:asWKT ?pos .
            FILTER(geof:latitude(?pos) >= 17 && geof:latitude(?pos) <= 72 &&
                (geof:longitude(?pos) <= -65 || geof:longitude(?pos) > 170))
            $details }"
        curl -fsSLG -A "$agent" --compressed --retry 2 --retry-delay 65 --max-time 600 \
            -H 'Accept: text/tab-separated-values' --data-urlencode "query=$query" \
            https://qlever.dev/api/osm-planet -o "$file.partial"
        mv "$file.partial" "$file"
        if [[ "$kind:$data" != traffic_signals:roads ]]; then sleep 65; fi
    done
done

if [[ "$(source_timestamp)" != "$stamp" ]]; then
    echo "Source changed during extraction. Keeping the existing index." >&2
    exit 1
fi
stage="$PWD"
cd "$root"
python3 scripts/extract-road-controls.py "$stage"
printf '%s\n' "$stamp" > Marcd/Resources/road-control-date.txt
