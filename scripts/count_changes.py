"""Compare unique OSM nodes by type, including moved nodes and changed bearings."""
from pathlib import Path
import struct
import json
import sys

def records(path, cameras):
    data = Path(path).read_bytes()
    if data[:4] != b'MRC1' or (len(data)-4)%20:
        raise ValueError('Invalid data')
    rows = {}
    for key, lat, lon, flags in struct.iter_unpack('<QiiI', memoryview(data)[4:]):
        group = ({1:'speed_camera', 2:'flock_camera'}[flags] if cameras else
                 'stop_sign' if flags >> 31 else 'traffic_light')
        group_rows = rows.setdefault(group, {})
        if key in group_rows:
            raise ValueError('Repeated ID')
        group_rows[key] = (lat, lon, flags)
    return rows

def compare(previous, current):
    result = {}
    for group in sorted(current.keys() | previous.keys()):
        a,b = previous.get(group, {}),current.get(group, {})
        result[group] = dict(before=len(a), now=len(b), net=len(b)-len(a),
            added=sum(k not in a for k in b), removed=sum(k not in b for k in a),
            changed=sum(v!=a[k] for k,v in b.items() if k in a))
    return result

if __name__ == '__main__':
    kind,old,new = sys.argv[1:]
    print(json.dumps(compare(records(old,kind=='cameras'), records(new,kind=='cameras')), indent=2))
