"""Enumerate physical spatial-key additions over native bootstrap-index snapshots."""
from collections import deque
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
SLOTS, PERIOD, MODULUS = 16384, 32768, 131072
NODES = tuple(32*y+x for y in (-1,0,1) for x in (-1,0,1))
CHANNELS = (-1024,1024)
INDEX = {shift: pow(5,shift,MODULUS) for shift in range(PERIOD)}
assert len(set(INDEX.values())) == PERIOD

def signed(shift):
    return (shift + PERIOD//2) % PERIOD - PERIOD//2

def graph():
    edges = {x: [] for x in NODES}
    for source in NODES:
        for dest in NODES:
            if dest == source:
                continue
            delta = dest - source
            for physical in sorted({signed(delta), signed(delta + SLOTS)}):
                edges[source].append((dest,physical))
    return edges

def traverse(edges, allowed):
    queue = deque([0])
    depths = {0: 0}
    tree = []
    while queue:
        source = queue.popleft()
        for dest, shift in edges[source]:
            if dest in depths or shift not in allowed:
                continue
            depths[dest] = depths[source]+1
            queue.append(dest)
            tree.append(dict(source=source,destination=dest,physical_shift=shift,
                             key_index=INDEX[shift%PERIOD],depth=depths[dest]))
    return depths,tree

def solve(profile):
    f = HERE/"inventories"/f"p{profile}.txt"
    raw = f.read_bytes()
    indices = list(map(int,raw.split()))
    assert len(indices)==len(set(indices))
    assert set(indices)-set(INDEX.values()) == {MODULUS-1}
    boot = {signed(k) for k,i in INDEX.items() if i in indices}
    edges = graph()
    candidates = {k for options in edges.values() for _,k in options}
    assert candidates.isdisjoint(CHANNELS)
    free = candidates & boot
    missing = sorted(candidates-free)
    free_depths,_ = traverse(edges,free)
    by_size = []
    for size in range(len(missing)+1):
        winners = []
        tried = 0
        for additions in combinations(missing,size):
            tried += 1
            distances,tree = traverse(edges,free.union(additions))
            if len(distances) == len(NODES):
                winners.append((max(distances.values()),additions,tree))
        by_size.append(dict(additional_keys=size,inventories_tested=tried,
                            inventories_reaching_all=len(winners)))
        if winners:
            break
    best_depth, additions, tree = min(winners,key=lambda w:(w[0],sum(map(abs,w[1])),w[1]))
    assert len(tree)==8
    extra_channels = sorted(set(CHANNELS)-boot)
    return dict(profile=profile,native_bootstrap_keys=len(indices),
                inventory_sha256=sha256(raw).hexdigest(),
                mandatory_channel_indices={k:INDEX[k%PERIOD] for k in CHANNELS},
                mandatory_channel_shifts_missing=extra_channels,
                physical_spatial_candidates=len(candidates),
                free_spatial_shifts=sorted(free),
                free_distances={str(k):free_depths[k] for k in sorted(free_depths)},
                exhaustive_counts=by_size, minimum_spatial_additions=size,
                minimum_depth_at_minimum_additions=best_depth,
                minimum_full_map_size=len(indices)+size+len(extra_channels),
                minimum_original_declaration_size=len(indices)+size+int(-1024 not in boot),
                winning_additions=[list(a) for _,a,_ in winners],
                witness_additions=list(additions),witness=tree)

if __name__ == "__main__":
    print(json.dumps([solve(p) for p in (1,2,3)],indent=2))
