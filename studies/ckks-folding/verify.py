#!/usr/bin/env python3
"""Offline replay of selected CKKS measurements; Python standard library only.

No ciphertext is evaluated or decrypted. Precision observations come from the
archive; their differences and the registered decisions are recomputed.
Run from any directory. All options are read-only.
"""
import argparse
import copy
import hashlib
import json
import math
import random
import re
import statistics as st
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = {
    "verify.py", "provenance.json", "expected-results.json",
    "evidence/s1-records.jsonl", "evidence/s2-records.jsonl",
    "evidence/operation-prices.json", "evidence/step-observations.json",
}
ORDERS = ("before", "after", "omit")
COMPONENTS = ("total_s", "lt_s", "conj_s", "add_s", "rescale_s")


class Invalid(Exception):
    pass


def need(ok, message):
    if not ok:
        raise Invalid(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate JSON object key: " + k)
        out[k] = v
    return out


def reject_constant(value):
    raise Invalid("non-finite JSON constant: " + value)


def decode(data):
    return json.loads(data, object_pairs_hook=unique_object, parse_constant=reject_constant)


def load(name):
    return decode((ROOT / name).read_bytes())


def manifest():
    seen = set()
    for line in (ROOT / "MANIFEST.sha256").read_text().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_./-]+)", line)
        need(m is not None, "malformed SHA256 manifest line")
        digest, name = m.groups()
        need(name in FILES and name not in seen, "unexpected/duplicate manifest path: " + name)
        need(sha((ROOT / name).read_bytes()) == digest, "SHA256 mismatch: " + name)
        seen.add(name)
    need(seen == FILES, "incomplete manifest")
    return len(seen)


def recid(q):
    return "|".join(map(str, (q["run"], q["arm"], q["option"], q["level"], q["seed"], q.get("conj_order", "default"))))


def records(provenance):
    out, seen = {}, set()
    for name, refs in provenance["selected_records"].items():
        lines = (ROOT / name).read_bytes().splitlines()
        need(len(lines) == len(refs), "missing/extra selected records: " + name)
        out[name] = []
        for line, ref in zip(lines, refs):
            need(sha(line) == ref["record_sha256"], "source-line digest mismatch: " + ref["record_id"])
            need(ref["source_path"] in provenance["source_files"], "source file is not fingerprinted")
            q = decode(line)
            need(recid(q) == ref["record_id"], "record identity differs from provenance")
            need(recid(q) not in seen, "duplicate record: " + recid(q))
            seen.add(recid(q))
            out[name].append(q)
    need(set(out) == {"evidence/s1-records.jsonl", "evidence/s2-records.jsonl"}, "incomplete record selection")
    return out


def equal(a, b, path="result"):
    if isinstance(a, dict):
        need(isinstance(b, dict) and set(a) == set(b), path + ": different object fields")
        for k in a:
            equal(a[k], b[k], path + "." + k)
    elif isinstance(a, list):
        need(isinstance(b, list) and len(a) == len(b), path + ": different list length")
        for i, (x, y) in enumerate(zip(a, b)):
            equal(x, y, path + "[" + str(i) + "]")
    elif isinstance(a, (int, float)) and not isinstance(a, bool):
        need(isinstance(b, (int, float)) and not isinstance(b, bool) and math.isfinite(b)
             and math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-12), "%s: expected %r, obtained %r" % (path, a, b))
    else:
        need(a == b, "%s: expected %r, obtained %r" % (path, a, b))


def validate(rows, meta):
    groups, seen, wanted = defaultdict(dict), set(), set()
    for step, info in meta["steps"].items():
        need(info["exit_status"] == 0, step + ": nonzero/missing recorded exit status")
        need(info["recorded_check_failures"] == [], step + ": recorded CHECK FAILED")
    for q in rows:
        identity = recid(q)
        need(identity not in seen, "duplicate record: " + identity)
        seen.add(identity)
        need(q["run"] in meta["steps"], "unexpected step: " + q["run"])
        fields = ("logn", "nq", "np", "c", "w", "n", "R", "k", "weights", "lanes", "gomaxprocs", "out_log2_scale")
        need(tuple(q[f] for f in fields) == (16, 8, 3, 64, 8, 4096, 8, 576, "conv", "one", 1, 45), identity + ": unexpected parameters")
        need(q["level"] in (7, 2), identity + ": unexpected input level")
        need(q["out_level"] == q["level"] - (2 if q["arm"] == "repair" else 1), identity + ": incorrect output level")
        need(q["out_layout"] == ("block0" if q["arm"] in ("par", "foldpar") else "periodic"), identity + ": incorrect output layout")
        for field in ("prec_bits_worst_a", "prec_bits_mean_a", "prec_bits_worst_a_block0_fulldecode", "prec_bits_mean_a_block0_fulldecode"):
            need(math.isfinite(q[field]), identity + ": non-finite precision")
        need(q["prec_bits_worst_a"] >= 20, identity + ": original 20-bit correctness gate fails")
        key = (q["run"], q["arm"], q["option"], q["level"])
        order = q.get("conj_order", "default")
        need(order not in groups[key], identity + ": duplicate order")
        groups[key][order] = q
    for step, info in meta["steps"].items():
        for spec in info["expected_groups"]:
            key = (step, spec["arm"], spec["option"], spec["level"])
            need(key not in wanted, "duplicate group specification")
            wanted.add(key)
            need(key in groups, "missing timing group: " + str(key))
            orders = groups[key]
            need(set(orders) == set(spec["orders"]), str(key) + ": missing/extra order")
            for q in orders.values():
                need(q["seed"] == spec["seed"], str(key) + ": wrong seed")
                need(len(q["eval_s"]) == spec["timed_evaluations_per_order"] > 0, str(key) + ": incomplete timing samples")
                need(len(q["warm_s"] or []) == spec["warm_evaluations_per_order"], str(key) + ": wrong warm-up count")
                need(all(math.isfinite(v) and v > 0 for v in q["eval_s"]), str(key) + ": invalid evaluation time")
            if info["session"] == "S1":
                need(set(orders) == {"default"}, str(key) + ": unexpected paired S1 order")
            else:
                validate_pairs(key, orders)
    need(set(groups) == wanted, "unexpected timing group")
    return groups


def validate_pairs(key, orders):
    step, arm, _, level = key
    desired = {"before", "after"} if arm == "foldpar" else set(ORDERS)
    need(set(orders) == desired, str(key) + ": incomplete order set")
    reps = 1 if step.endswith("/c01_correctness") else 30
    positions = defaultdict(dict)
    for order, q in orders.items():
        need(set(q["conj_orders"]) == desired and len(q["conj_orders"]) == len(desired), str(key) + ": bad declared orders")
        fields = ["eval_s", "total_s", "lt_s", "rescale_s", "rep_index", "pair_index", "seq_pos"]
        if order != "omit":
            fields += ["conj_s", "add_s"]
        else:
            need("conj_s" not in q and "add_s" not in q, str(key) + ": omit contains conjugation work")
        need(all(isinstance(q[f], list) and len(q[f]) == 2 * reps for f in fields), str(key) + ": truncated/misaligned timing arrays")
        halves = defaultdict(list)
        for i in range(2 * reps):
            r, h, p = q["rep_index"][i], q["pair_index"][i], q["seq_pos"][i]
            need(all(type(v) is int for v in (r, h, p)), str(key) + ": noninteger pairing coordinate")
            need(0 <= r < reps and h in (0, 1) and 0 <= p < 2 * len(orders), str(key) + ": invalid pairing coordinate")
            need(h == int(p >= len(orders)), str(key) + ": wrong mirrored half")
            need(p not in positions[r], str(key) + ": duplicate sequence position")
            positions[r][p] = order
            halves[r].append(h)
            parts = [q[f][i] for f in COMPONENTS[1:] if f in q]
            need(all(math.isfinite(v) and v >= 0 for v in parts), str(key) + ": invalid component time")
            need(abs(sum(parts) - q["total_s"][i]) < 1e-9, str(key) + ": component/total mismatch")
            need(abs(q["eval_s"][i] - q["total_s"][i]) < 1e-4, str(key) + ": outer/inner timer mismatch")
        need(set(halves) == set(range(reps)) and all(sorted(v) == [0, 1] for v in halves.values()), str(key) + ": incomplete/duplicate mirrored pair")
        need(q.get("outputs_identical") is True, str(key) + ": first/last ciphertext differs")
        need(q.get("conj_level") == {"before": level, "after": level - 1, "omit": None}[order], str(key) + ": wrong conjugation level")
    sequences = []
    for r in range(reps):
        need(set(positions[r]) == set(range(2 * len(orders))), str(key) + ": incomplete sequence")
        seq = tuple(positions[r][p] for p in range(2 * len(orders)))
        need(seq == seq[::-1] and set(seq[:len(orders)]) == desired, str(key) + ": not a mirrored permutation")
        sequences.append(seq)
    counts, factorial = Counter(sequences), math.factorial(len(orders))
    if reps % factorial == 0:
        need(len(counts) == factorial and set(counts.values()) == {reps // factorial}, str(key) + ": unbalanced order permutations")
    b = orders["before"]
    need(orders["after"]["ops"] == b["ops"], str(key) + ": after operation counts differ")
    for q in orders.values():
        need(all(q[f] == b[f] for f in ("keys", "key_bytes", "pt_bytes", "seed", "max_abs_want_a")), str(key) + ": orders do not share configuration")
    if "omit" in orders:
        a, b = orders["omit"]["ops"], b["ops"]
        need((b["decomp"] - a["decomp"], b["gadget"] - a["gadget"], b["mod_down"] - a["mod_down"]) == (1, 1, 2)
             and a["ptmul"] == b["ptmul"] and a["rescale"] == b["rescale"], str(key) + ": omit operation counts differ")


def boot_gain(a, b):
    # Original S1: analyze.py:81-91. Independent within-arm resampling.
    rng, values = random.Random(12345), []
    for _ in range(20000):
        aa = [a[rng.randrange(len(a))] for _ in a]
        bb = [b[rng.randrange(len(b))] for _ in b]
        values.append(1 - st.median(aa) / st.median(bb))
    values.sort()
    return values[500], values[19499]


def replay_s1(rows, expected, model):
    pooled = defaultdict(list)
    for q in rows:
        pooled[(q["level"], q["arm"], q["option"])].append(q)
    samples = {k: [v for q in group for v in q["eval_s"]] for k, group in pooled.items()}
    output = {}
    for level in (7, 2):
        best = {arm: min((k for k in pooled if k[:2] == (level, arm)), key=lambda k: st.median(samples[k]))
                for arm in ("plain", "fold", "par", "foldpar", "repair")}
        need(best["par"][2] == 320 and best["foldpar"][2] == 384, "S1 candidate differs from frozen selection")
        med = {arm: st.median(samples[k]) for arm, k in best.items()}
        output[str(level)] = {"medians_s": med, "n": {a: len(samples[k]) for a, k in best.items()},
                             "out_levels": {a: pooled[k][0]["out_level"] for a, k in best.items()},
                             "foldpar_gain_vs_fold": 1 - med["foldpar"] / med["fold"],
                             "foldpar_plus_separate_repair_s": med["foldpar"] + med["repair"],
                             "gain_with_separate_repair": 1 - (med["foldpar"] + med["repair"]) / med["fold"]}
        for row in (r for r in expected if int(r["level"]) == level):
            arm = row["arm"]
            key, plain, fold = best[arm], best["plain"], best["fold"]
            x, p, f = samples[key], samples[plain], samples[fold]
            lo, hi = boot_gain(x, p)
            actual = {"option": key[2], "n_obs": len(x), "median_s": (med[arm], 6), "min_s": (min(x), 6), "max_s": (max(x), 6),
                      "plain_option": plain[2], "plain_n_obs": len(p), "plain_median_s": (med["plain"], 6),
                      "ratio_to_plain": (med[arm] / med["plain"], 5), "ratio_lo": (1 - hi, 5), "ratio_hi": (1 - lo, 5),
                      "fold_option": fold[2], "fold_median_s": (med["fold"], 6),
                      "prec_worst_block0_full": (min(q["prec_bits_worst_a_block0_fulldecode"] for q in pooled[key]), 3),
                      "prec_mean_block0_full": (st.fmean(q["prec_bits_mean_a_block0_fulldecode"] for q in pooled[key]), 3),
                      "plain_prec_worst": (min(q["prec_bits_worst_a_block0_fulldecode"] for q in pooled[plain]), 3),
                      "fold_prec_worst": (min(q["prec_bits_worst_a_block0_fulldecode"] for q in pooled[fold]), 3),
                      "out_layout": pooled[key][0]["out_layout"], "pt_bytes": pooled[key][0]["pt_bytes"]}
            ops, coef = pooled[key][0]["ops"], model["levels"][str(level)]["coef"]
            actual.update({k: ops[k] for k in ("decomp", "gadget", "ptmul")})
            actual["predicted_s"] = (sum(coef[k] * ops[k] for k in ("decomp", "gadget", "ptmul", "mod_down")) + coef["intercept"], 6)
            if arm != "fold":
                lo, hi = boot_gain(x, f)
                actual.update(gain_vs_fold=(1 - med[arm] / med["fold"], 5), gain_vs_fold_lo=(lo, 5), gain_vs_fold_hi=(hi, 5),
                              repair_median_s=(med["repair"], 6), ratio_with_repair=((med[arm] + med["repair"]) / med["plain"], 5),
                              gain_vs_fold_with_repair=(1 - (med[arm] + med["repair"]) / med["fold"], 5))
            for field, value in actual.items():
                rendered = format(value[0], ".%df" % value[1]) if isinstance(value, tuple) else str(value)
                need(rendered == row[field], "S1 L%d %s %s: %s != archived %s" % (level, arm, field, rendered, row[field]))
    return output


def per_rep(q, field):
    acc = defaultdict(list)
    for r, v in zip(q["rep_index"], q[field]):
        acc[r].append(v)
    return {r: sum(v) / len(v) for r, v in acc.items()}


def binom_cdf(k, n):
    return sum(math.comb(n, i) for i in range(k + 1)) / 2.0 ** n if k >= 0 else 0.0


def summarize(values, key):
    # Exact S2 seed, repetition-level sampling, percentile indices and sign CI.
    n, ci_boot = len(values), None
    need(n > 0, "empty paired statistic")
    if n >= 2:
        rng = random.Random("20261201|" + key)
        draws = sorted(st.median([values[int(rng.random() * n)] for _ in range(n)]) for _ in range(10000))
        ci_boot = [draws[250], draws[9749]]
    k = 0
    while k + 1 <= n // 2 and 2 * binom_cdf(k, n) <= 0.05:
        k += 1
    ordered = sorted(values)
    pos, neg = sum(v > 0 for v in values), sum(v < 0 for v in values)
    return {"n": n, "median": st.median(values), "min": min(values), "max": max(values), "mean": sum(values) / n,
            "ci_boot": ci_boot, "ci_sign": [ordered[k - 1], ordered[n - k]] if k else None,
            "ci_sign_coverage": 1 - 2 * binom_cdf(k - 1, n) if k else None,
            "pos": pos, "neg": neg, "zero": n - pos - neg,
            "p_sign": min(1.0, 2 * binom_cdf(min(pos, neg), pos + neg)) if pos + neg else 1.0}


def side(summary):
    intervals = (summary["ci_boot"], summary["ci_sign"])
    if any(ci is None for ci in intervals):
        return "not evaluable", True
    signs = ["positive" if ci[0] > 0 else "negative" if ci[1] < 0 else "includes zero" for ci in intervals]
    return (signs[0], True) if signs[0] == signs[1] else ("includes zero", False)


def analyze_group(key, orders):
    step, arm, option, level = key
    tag = "%s|%s|%s|%s" % (step.split("/", 1)[1], arm, option, level)
    before = per_rep(orders["before"], "total_s")
    reps = sorted(before)
    out = {"arm": arm, "option": option, "level": level, "n_reps": len(reps),
           "before_total_per_rep_median": st.median([before[r] for r in reps]), "orders": {}, "paired": {}}
    for order in ORDERS:
        if order not in orders:
            continue
        q = orders[order]
        e = {"conj_level": q.get("conj_level"), "ops": q["ops"], "keys": q["keys"], "n_eval": len(q["total_s"]),
             "n_warm": len(q["warm_s"] or []), "seed": q["seed"], "out_level": q["out_level"],
             "prec_worst_a": q["prec_bits_worst_a"], "prec_mean_a": q["prec_bits_mean_a"],
             "prec_worst_a_full": q["prec_bits_worst_a_block0_fulldecode"], "prec_mean_a_full": q["prec_bits_mean_a_block0_fulldecode"],
             "resid_imag_bits": q.get("resid_imag_bits"), "resid_imag_bits_mean": q.get("resid_imag_bits_mean"),
             "imag_max_abs": q.get("imag_max_abs"), "max_abs_want_a": q.get("max_abs_want_a"), "outputs_identical": q.get("outputs_identical")}
        for field in COMPONENTS:
            if field in q:
                e[field] = {"n": len(q[field]), "median": st.median(q[field]), "min": min(q[field]), "max": max(q[field])}
        out["orders"][order] = e
        if order == "before":
            continue
        other = per_rep(q, "total_s")
        paired = {"total_s": summarize([before[r] - other[r] for r in reps], tag + "|" + order + "|total_s"),
                  "total_rel": summarize([(before[r] - other[r]) / before[r] for r in reps], tag + "|" + order + "|total_rel")}
        if order == "after":
            a, b = per_rep(q, "conj_s"), per_rep(orders["before"], "conj_s")
            paired["conj_ratio"] = summarize([a[r] / b[r] for r in reps], tag + "|after|conj_ratio")
        out["paired"][order] = paired
    return out


def adoption(main, seed3):
    # Registered precision metric: worst logical slot (sparse decode), not full decode.
    timing, agree = side(main["paired"]["after"]["total_s"])
    drops, residual = [], []
    for name, group in (("c02_paired_main", main), ("c03_paired_seed3", seed3)):
        b, a = group["orders"]["before"], group["orders"]["after"]
        drops.append([name, b["seed"], b["prec_worst_a"] - a["prec_worst_a"], b["prec_mean_a"] - a["prec_mean_a"]])
        residual.append([name, a["resid_imag_bits"] > a["prec_worst_a"]])
    fail, resid_ok = any(d[2] > 0.5 for d in drops), all(r[1] for r in residual)
    out = {"timing": timing, "intervals_agree": agree, "drops": drops, "precision_fail": fail, "precision_ok": not fail,
           "resid": residual, "resid_ok": resid_ok, "missing_steps": [], "reasons": []}
    if fail:
        out.update(label="KEEP before")
        out["reasons"].append("precision condition fails")
    if timing == "negative":
        out.update(label="KEEP before")
        out["reasons"].append("the interval of the paired saving excludes zero on the wrong side")
    if "label" in out:
        return out
    if timing == "positive" and resid_ok:
        out.update(label="ADOPT after", reasons=["saving positive with both intervals excluding zero, precision and residual conditions met"])
    elif timing == "positive":
        out.update(label="KEEP before", reasons=["residual-imaginary condition fails (a case the rule does not name; read as a precision failure, as fixed in the plan)"])
    else:
        out.update(label="NO DETECTABLE DIFFERENCE", reasons=["the interval of the paired saving includes zero" + ("" if agree else " (the two intervals disagree; the cautious reading is taken)")])
    return out


def replay_s2(groups, expected):
    result = {}
    for run, recorded in expected.items():
        out, index = {"steps": {}, "decisions": {}}, {}
        for step, old_groups in recorded["steps"].items():
            out["steps"][step] = []
            for old in old_groups:
                key = (run + "/" + step, old["arm"], old["option"], old["level"])
                current = analyze_group(key, groups[key])
                equal(old, current, "S2." + str(key))
                out["steps"][step].append(current)
                index[(step, old["arm"], old["option"], old["level"])] = current
        if run != "R044_conjorder_foldpar_mains":
            for level in (2, 7):
                out["decisions"]["fold|4|level" + str(level)] = adoption(
                    index[("c02_paired_main", "fold", 4, level)], index[("c03_paired_seed3", "fold", 4, level)])
        equal(recorded["decisions"], out["decisions"], run + ".decisions")
        result[run] = out
    return result


def power(meta):
    parse = lambda text: datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    out = {}
    for step, data in meta["steps"].items():
        snap = data["snapshots"]
        need(set(snap) == {"before", "after"}, step + ": missing environment snapshot")
        start, end = (parse(snap[p]["time"]) for p in ("before", "after"))
        need(end > start, step + ": invalid recorder interval")
        log = meta["power_logs"].get(step.split("/", 1)[0])
        if log is None:
            out[step] = {"evidence": "start/end snapshots only", "before": snap["before"]["power_source"], "after": snap["after"]["power_source"]}
            continue
        need(parse(log["observed_through"]) >= end, step + ": power log ends before step")
        events = [(parse(e["time"]), e["source"]) for e in log["events"]]
        need(events == sorted(events) and events[0][0] <= start, step + ": incomplete power log")
        seconds = {"AC Power": 0.0, "Battery Power": 0.0}
        for i, (when, source) in enumerate(events):
            until = events[i + 1][0] if i + 1 < len(events) else parse(log["observed_through"])
            left, right = max(start, when), min(end, until)
            if right > left:
                seconds[source] += (right - left).total_seconds()
        need(sum(seconds.values()) == (end - start).total_seconds(), step + ": incomplete power coverage")
        for part, moment in (("before", start), ("after", end)):
            need([s for t, s in events if t <= moment][-1] == snap[part]["power_source"], step + ": recorder and system log disagree")
        out[step] = {"evidence": "system log and snapshots", "seconds": seconds,
                     "classification": "mains throughout" if seconds["Battery Power"] == 0 else "battery throughout" if seconds["AC Power"] == 0 else "mixed power"}
    for step, ac, batt in (("R043_conjorder_mains/c02_paired_main", 167, 0), ("R043_conjorder_mains/c03_paired_seed3", 26, 141),
                           ("R044_conjorder_foldpar_mains/c04_foldpar", 62, 0)):
        need(out[step]["seconds"] == {"AC Power": ac, "Battery Power": batt}, step + ": archived power result changed")
    return out


def model_prices(model):
    result = {}
    for level in (7, 2):
        c = model["levels"][str(level)]["coef"]
        derived = {"a_non_hoisted_rotation": 1000 * (c["decomp"] + c["gadget"] + c["mod_down"]),
                   "b_hoisted_rotation": 1000 * c["gadget"], "c_plaintext_product": 1000 * c["ptmul"]}
        equal(model["levels"][str(level)]["three_price_equivalent_ms"], derived, "model L" + str(level))
        result[str(level)] = derived
    return result


def source_archive(path, provenance, meta):
    need(sha(path.read_bytes()) == provenance["archive"]["sha256"], "original ZIP SHA256 differs")
    with zipfile.ZipFile(path) as archive:
        need(len(archive.namelist()) == len(set(archive.namelist())), "duplicate ZIP member names")
        original = {}
        for name, digest in provenance["source_files"].items():
            data = archive.read(provenance["archive"]["repository_prefix"] + name)
            need(sha(data) == digest, "original source hash mismatch: " + name)
            original[name] = data
        for name, refs in provenance["selected_records"].items():
            for line, ref in zip((ROOT / name).read_bytes().splitlines(), refs):
                need(original[ref["source_path"]].splitlines()[ref["source_line"] - 1] == line, "selected line differs from ZIP")
        for name, src in provenance["whole_files"].items():
            need((ROOT / name).read_bytes() == original[src], "whole-file copy differs from ZIP")
        for step, data in meta["steps"].items():
            need(int(original[data["exit_status_source"]]) == data["exit_status"], step + ": exit status differs from ZIP")
            for ex in data["recorder_excerpt"]:
                need(original[data["environment_source"]].decode().splitlines()[ex["source_line"] - 1] == ex["text"], step + ": recorder excerpt differs from ZIP")
            failed = [line for line in original[data["stdout_source"]].decode().splitlines() if line.startswith("CHECK FAILED")]
            need(failed == data["recorded_check_failures"], step + ": correctness messages differ from ZIP")
        for log in meta["power_logs"].values():
            for event in log["events"]:
                need(original[log["source_path"]].decode().splitlines()[event["source_line"] - 1] == event["text"], "power event differs from ZIP")
    return len(original)


def self_test(rows, meta):
    tests = []
    changed = copy.deepcopy(rows)
    changed.append(copy.deepcopy(changed[0]))
    tests.append(("duplicate record", changed, meta))
    changed = copy.deepcopy(rows)
    next(q for q in changed if "conj_order" in q and q["run"].endswith("/c02_paired_main"))["total_s"].pop()
    tests.append(("truncated timing array", changed, meta))
    changed = copy.deepcopy(rows)
    q = next(q for q in changed if "conj_order" in q and q["run"].endswith("/c02_paired_main"))
    q["pair_index"][1] = q["pair_index"][0]
    tests.append(("duplicate mirrored half", changed, meta))
    tests.append(("missing order", rows[:-1], meta))
    changed_meta = copy.deepcopy(meta)
    next(iter(changed_meta["steps"].values()))["exit_status"] = 2
    tests.append(("nonzero exit status", rows, changed_meta))
    for name, data, metadata in tests:
        try:
            validate(data, metadata)
        except Invalid:
            continue
        raise Invalid("self-test did not reject " + name)
    return len(tests)


def print_results(result):
    integ = result["integrity"]
    print("PASS: %d manifest files; %d exact selected records; %d complete groups; all recorded step exits are zero." %
          (integ["manifest_files"], integ["records"], integ["groups"]))
    for level in (7, 2):
        s = result["s1"][str(level)]
        m, n = s["medians_s"], s["n"]
        print("S1 R8 L%d: plain %.6f s (n=%d), fold %.6f s (n=%d), foldpar %.6f s (n=%d), separate repair %.6f s." %
              (level, m["plain"], n["plain"], m["fold"], n["fold"], m["foldpar"], n["foldpar"], m["repair"]))
    print("S2: 30 mirrored timing units, 60 evaluations/order; saving = median paired before-minus-after.")
    for run, step in (("R040_conjorder", "c02_paired_main"), ("R043_conjorder_mains", "c02_paired_main"), ("R044_conjorder_foldpar_mains", "c04_foldpar")):
        for g in sorted(result["s2"][run]["steps"][step], key=lambda g: -g["level"]):
            b, a = g["orders"]["before"], g["orders"]["after"]
            s, rel = g["paired"]["after"]["total_s"], g["paired"]["after"]["total_rel"]
            print("%s %s L%d: conjugation %.3f -> %.3f ms; saving %.3f ms [%.3f, %.3f], %.3f%%." %
                  (run.split("_")[0], g["arm"], g["level"], b["conj_s"]["median"] * 1000, a["conj_s"]["median"] * 1000,
                   s["median"] * 1000, s["ci_boot"][0] * 1000, s["ci_boot"][1] * 1000, rel["median"] * 100))
            d = result["s2"][run]["decisions"].get("fold|4|level" + str(g["level"]))
            if d:
                print("  Worst-slot precision loss, seeds 2/3: %.6f / %.6f bits; %s." % (d["drops"][0][2], d["drops"][1][2], d["label"]))
            else:
                print("  One foldpar seed; no registered adoption decision for R044.")
    for g in sorted(result["s2"]["R040_conjorder"]["steps"]["c02_paired_main"], key=lambda g: -g["level"]):
        omit = g["paired"]["omit"]
        print("R040 omit L%d: %.3f ms, %.2f%%; terminal-decryption case only." % (g["level"], 1000 * omit["total_s"]["median"], 100 * omit["total_rel"]["median"]))
    for level in (7, 2):
        p = result["model_prices_ms"][str(level)]
        print("Fitted equivalent prices L%d (ms): non-hoisted %.6f, hoisted %.6f, plaintext product %.6f." %
              (level, p["a_non_hoisted_rotation"], p["b_hoisted_rotation"], p["c_plaintext_product"]))
    print("Power: R043 main 167 s mains; seed3 26 s mains / 141 s battery; R044 foldpar 62 s mains. Hosts were busy.")
    print("PASS: selected S1 headline values, S2 statistics/registered decisions and price identities match archived expectations.")
    if "source_files" in integ:
        print("PASS: original ZIP SHA256, %d source-file hashes and exact selected lines verified." % integ["source_files"])
    if "self_tests" in integ:
        print("PASS: %d malformed-evidence rejection self-tests." % integ["self_tests"])
    print("Scope: archived-record replay only; no new CKKS run, decryption, model refit, security estimate or end-to-end network benchmark.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-archive", type=Path, help="optional original ckks-study-full_2026-12-04.zip")
    parser.add_argument("--self-test", action="store_true", help="also check rejection of malformed evidence")
    parser.add_argument("--json", action="store_true", help="write recomputed results as JSON to stdout")
    args = parser.parse_args()
    try:
        count = manifest()
        prov, expected, meta, model = load("provenance.json"), load("expected-results.json"), load("evidence/step-observations.json"), load("evidence/operation-prices.json")
        need(prov["schema_version"] == expected["schema_version"] == meta["schema_version"] == 1, "unsupported schema")
        recs = records(prov)
        rows = recs["evidence/s1-records.jsonl"] + recs["evidence/s2-records.jsonl"]
        groups = validate(rows, meta)
        result = {"integrity": {"manifest_files": count, "records": len(rows), "groups": len(groups)},
                  "power": power(meta), "model_prices_ms": model_prices(model)}
        if args.source_archive:
            result["integrity"]["source_files"] = source_archive(args.source_archive, prov, meta)
        if args.self_test:
            result["integrity"]["self_tests"] = self_test(rows, meta)
        result["s1"] = replay_s1(recs["evidence/s1-records.jsonl"], expected["s1_headline"], model)
        result["s2"] = replay_s2(groups, expected["s2"])
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)) if args.json else print_results(result)
    except (Invalid, OSError, KeyError, ValueError, TypeError, IndexError, zipfile.BadZipFile) as error:
        print("FAIL: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
