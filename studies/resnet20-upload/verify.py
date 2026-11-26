"""Reconcile public frame receipts and the six-phase index unions; no keys required."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(name):
    return json.loads((ROOT / name).read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    maps = load("public-map-indices.json")
    receipts = {s: load(s + "-receipt.json") for s in ("eight", "nine", "catalog")}
    expected_totals = {"eight": 33_674_088_188, "nine": 33_560_834_648, "catalog": 19_970_399_268}
    for s, receipt in receipts.items():
        frames = receipt["frames"]
        require(receipt["policy"] == s, "wrong receipt")
        for f in frames:
            require(f["sender_bytes"] == f["receiver_bytes"] > 0 and
                    f["sender_sha256"] == f["receiver_sha256"] and len(f["sender_sha256"]) == 64,
                    "sender/receiver mismatch")
        require(sum(f["receiver_bytes"] + 8 for f in frames) == receipt["client_stream_bytes"] == expected_totals[s],
                "framed total mismatch")
        require(sum(f["receiver_bytes"] for f in frames[3:]) == receipt["rotation_map_payload_bytes"],
                "rotation payload mismatch")
    eight, nine = (receipts[k]["frames"] for k in ("eight", "nine"))
    require(len(eight) == len(nine) == 9 and len(receipts["catalog"]["frames"]) == 4,
            "wrong number of frames")
    require(eight[:3] == nine[:3] == receipts["catalog"]["frames"][:3] and eight[4:] == nine[4:],
            "a frame outside the first rotation map changed")
    later = set().union(*(maps[f["name"].removeprefix("rot_")] for f in eight[4:]))
    m8, m9 = (set(maps[f[3]["name"]]) for f in (eight, nine))
    require(len(later) == 136 and len(m8) == 103 and len(m9) == 102 and m9 < m8,
            "unexpected stage inventory")
    require(m8 | later == m9 | later and len(m8 | later) == 175, "unequal catalog unions")
    savings = receipts["eight"]["client_stream_bytes"] - receipts["nine"]["client_stream_bytes"]
    require(savings == 113_253_540, "unexpected phase savings")
    print(f"Phase-wise saving: {savings:,} bytes. Both global unions: 175 keys.")
    print(f"One common catalog enrollment: {receipts['catalog']['client_stream_bytes']:,} bytes.")


if __name__ == "__main__":
    main()
