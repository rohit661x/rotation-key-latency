"""Verify minimum added key counts by enumerating directed cuts instead of using a traversal."""
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
VIEWS = (-33, -32, -31, -1, 0, 1, 31, 32, 33)
AUX = (-1024, 1024)
PERIOD = 32768

def key(offset):
    return pow(5, offset % PERIOD, 131072)

def all_cuts():
    cuts = []
    for mask in range(1 << len(VIEWS)):
        inside = {v for bit, v in enumerate(VIEWS) if mask & (1 << bit)}
        if 0 not in inside or inside == set(VIEWS):
            continue
        outside = set(VIEWS) - inside
        cuts.append({key(v-u+alias) for u in inside for v in outside for alias in (0, 16384)})
    assert len(cuts) == 255
    return cuts

def verify():
    cuts = all_cuts()
    records = json.loads((HERE/'certificates.json').read_text())
    for rec in records:
        p = rec['profile']
        data = (HERE/'inventories'/f'p{p}.txt').read_bytes()
        assert sha256(data).hexdigest() == rec['inventory_sha256']
        held = set(map(int, data.split()))
        assert len(held) == rec['native_bootstrap_keys']
        blocked = [options for options in cuts if held.isdisjoint(options)]
        mandatory = {key(k) for k in AUX} - held
        if blocked:
            # A single key works iff it crosses every otherwise blocked cut.
            winners = set.intersection(*blocked)
            reported = {key(step) for (step,) in rec['winning_additions']}
            assert winners and winners == reported
            added = 1
        else:
            assert rec['winning_additions'] == [[]]
            added = 0
        assert added == rec['minimum_spatial_additions']
        assert not mandatory & set.union(*cuts)
        assert len(held) + len(mandatory) + added == rec['minimum_full_map_size']
        print(f"Profile {p}: {len(blocked)} blocked cuts, {added} added spatial keys, {len(mandatory)} added channel keys, {rec['minimum_full_map_size']} total.")
if __name__ == '__main__':
    verify()
