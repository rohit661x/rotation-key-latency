"""Reproduce the pitch-eight CKKS rotation threshold with stock Python."""

from itertools import combinations, product
import json
from pathlib import Path


QUOTIENT = 64
LOGICAL_PERIOD = 4096
PHYSICAL_PERIOD = 32768
TARGETS = (0, -9, -8, -7, -1, 1, 7, 8, 9)
EARLY_CAP = 12

# Each pair specifies a parent already computed and the physical step to apply.
EIGHT = (
    (0, 4095), (0, 8184), (-1, 8184), (-9, 18),
    (9, 4095), (9, 8184), (8, 4095), (1, 8184),
)
THIRTEEN = (
    (0, 2), (0, 12279), (2, 2), (-9, 2), (4, 2), (6, 2),
    (8, 12279), (-1, 2), (1, 2), (1, 12279), (3, 2), (5, 2), (7, 2),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_witness(edges, count, key_count):
    reached = {0}
    directions = set()
    for parent, step in edges:
        require(parent % LOGICAL_PERIOD in reached, "Unmaterialized witness parent")
        require(0 < step < PHYSICAL_PERIOD, "Invalid physical step")
        child = (parent + step) % LOGICAL_PERIOD
        require(child not in reached, "Witness repeats a logical output")
        reached.add(child)
        directions.add(step)
    require(all(t % LOGICAL_PERIOD in reached for t in TARGETS), "Missing target")
    require(len(edges) == count and len(directions) == key_count, "Witness cost differs")
    return directions


def min_calls_through_twelve(period, first, second):
    """Find the least joint cost within the cap, allowing nontarget helpers."""
    universe = (1 << period) - 1
    targets = sum(1 << (target % period) for target in TARGETS)

    def successors(reached):
        # Rotate each bitset in both permitted forward directions.
        low = ((reached << first) | (reached << second)) & universe
        wrapped = (reached >> (period - first)) | (reached >> (period - second))
        return low | wrapped

    # Every target must at least be individually reachable in at most 12 steps.
    reachable = 1
    for _ in range(EARLY_CAP):
        reachable |= successors(reachable)
    if reachable & targets != targets:
        return None

    def add_available_targets(reached):
        while True:
            new_targets = successors(reached) & targets & ~reached
            if not new_targets:
                return reached
            reached |= new_targets

    target_calls = len(TARGETS) - 1
    frontier = {add_available_targets(1)}
    for helpers in range(EARLY_CAP - target_calls + 1):
        if any(reached & targets == targets for reached in frontier):
            return target_calls + helpers
        if helpers == EARLY_CAP - target_calls:
            break
        next_frontier = set()
        for reached in frontier:
            choices = successors(reached) & ~(reached | targets)
            while choices:
                helper = choices & -choices
                next_frontier.add(add_available_targets(reached | helper))
                choices ^= helper
        frontier = next_frontier
    return None


def classify_pairs():
    quotient_pairs = []
    for first, second in combinations(range(1, QUOTIENT), 2):
        calls = min_calls_through_twelve(QUOTIENT, first, second)
        if calls is not None:
            require(calls == EARLY_CAP, "A quotient pair succeeds before 12 calls")
            quotient_pairs.append((first, second))
    require(quotient_pairs == [(1, 54), (6, 57), (7, 58), (10, 63)], "Quotient pair mismatch")
    logical_pairs = []
    for first, second in quotient_pairs:
        lifts = product(range(first, LOGICAL_PERIOD, QUOTIENT),
                        range(second, LOGICAL_PERIOD, QUOTIENT))
        for x, y in lifts:
            if min_calls_through_twelve(LOGICAL_PERIOD, x, y) is not None:
                logical_pairs.append((x, y))
    require(set(logical_pairs) == {(6, LOGICAL_PERIOD - 7), (7, LOGICAL_PERIOD - 6)},
            "Logical pair mismatch")
    return {step % QUOTIENT for pair in logical_pairs for step in pair}


def entry_bytes(level):
    # Uncompressed Lattigo v5.0.2 Galois-key map entry at ring degree 65536.
    q_limbs = level + 1
    sizes = []
    for p_limbs in range(1, 6):
        blocks = (q_limbs + p_limbs - 1) // p_limbs
        entry = 40 + blocks * (48 + 2 * (q_limbs + p_limbs) * (8 * 65536 + 8))
        sizes.append(entry)
    return min(sizes)


def check_registers(directions, exceptional_residues):
    registers = json.loads(Path(__file__).with_name("registers.json").read_text())
    expected = {("RO", depth) for depth in range(2, 7)} | {("MP", 2)}
    require({(r["method"], r["second_depth"]) for r in registers} == expected
            and len(registers) == len(expected), "Unexpected layouts")
    require(all(entry_bytes(q) <= entry_bytes(q + 1) for q in range(24)),
            "Nonmonotone price table")
    cases = 0
    for register in registers:
        high, at, low = (set(register[k]) for k in ("above_B", "at_B", "below_B"))
        require(high.isdisjoint(at) and at.isdisjoint(low) and low.isdisjoint(high),
                "Overlapping highest-use tiers")
        held = high | at | low
        require(all(0 < s < PHYSICAL_PERIOD for s in held), "Invalid register direction")
        require(all(s % QUOTIENT == 0 for s in high), "Unexpected high-level residue")
        require(directions <= at, "Witness direction is absent at B")
        require(all(s % QUOTIENT not in exceptional_residues for s in held),
                "Held direction makes an exceptional pair cheaper")
        for b in range(register["second_depth"], 23):
            upper, lower = entry_bytes(b + 2), entry_bytes(b)
            require(upper > lower and 3 * lower >= upper, "Price hypothesis failed")
            cases += 1
    require(cases == 116, "Unexpected profile count")


def main():
    directions = check_witness(EIGHT, 8, 3) | check_witness(THIRTEEN, 13, 2)
    exceptional_residues = classify_pairs()
    check_registers(directions, exceptional_residues)
    print("116 profiles: three promotions at caps 8–12, two at caps 13–14.")
    for a, b, measured_eight, measured_thirteen in (
        (4, 2, 381694446, 377500078), (7, 5, 851463502, 845171950),
    ):
        delta = entry_bytes(a) - entry_bytes(b)
        require(measured_eight - measured_thirteen == delta, "Cold setup difference mismatch")
        print(f"Q{a}/Q{b}: one promotion saved = {delta:,} bytes.")


if __name__ == "__main__":
    main()
