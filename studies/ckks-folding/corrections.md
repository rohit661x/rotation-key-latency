# Corrections carried into the December 2026 integration

These qualifications belong beside the latency results. They concern the archived Lattigo folding study and its evaluation; they do not revise the separate fixed-view stencil certificates in this repository. Archive paths below are locators inside the identified source ZIP, relative to its `repo/` directory. They are not links to files published here.

## Plaintext-product lower bounds depend on the permitted operations

The archive's Proposition 1 proves a bound within its restricted rotation/addition/one-product-layer class. Its later statement that every one-level circuit requires P ≥ k/R plaintext products is too broad when arbitrary complex plaintexts, conjugation and fixed monomial operations are allowed.

Suppose the layer has kn independently variable real diagonal weights, S = Rn complex slots, all weight dependence is in P plaintext vectors, and the remaining operations are fixed independently of the weights. A real plaintext vector carries at most S real parameters, giving P ≥ k/R. A complex vector carries at most 2S real parameters, so the corresponding parameter-count bound is **P ≥ k/(2R)**. This count alone proves neither attainability in every circuit class nor a runtime or key-memory optimum.

The independent [cleartext construction](math/check_complex_bound.py) uses N = 128, S = 64, n = 16, R = 4 and k = 8. One weight-dependent complex plaintext product, together with fixed rotations, monomial operations and conjugation, produces the desired real result periodically in all slots. It violates the claimed universal P ≥ 2 while meeting the complex parameter count P ≥ 1. The check covers all 128 real weight coordinates against all 16 input basis vectors: 2,048 combinations, plus five random instances, with numerical error below 10^-12.

This does not refute the explicitly restricted proposition. It also supplies no encrypted timing, noise budget, security estimate or key-memory comparison. The implementation cost of its additional rotations and keys remains to be measured. Archive locators: `paper/note.tex` (Proposition 1 and the later universal claim), `runs/R031_validate/v12_R8_random_weights_seed4_p1/raw.jsonl` (the archive's k = 576, R = 8, P = 54 folded replicated control).

## Restoration and bootstrap arithmetic are component estimates

The archived repair benchmark prepares a `par` result before timing restoration. The analysis then adds its median to a separately measured `foldpar` median. This is the source of the 343.210 ms level-7 component sum. It does not establish that the composed candidate has the same time or precision. Archive locators: `work/foldrep/main.go`, function `mkRepair`; `scripts/analyze.py`, repair addition used in the headline.

The approximately 0.908 s-per-level bootstrap proxy divides a measured full bootstrap by seven recovered levels. Its sparse ternary secret of weight 192 differs from the layer's dense ternary secret. The proxy is neither a matched marginal price nor evidence of a measured end-to-end slowdown. Archive locators: `runs/R010_btp_slots/g_layerparams_logslots15/raw.jsonl`, `work/btp/v2/main.go`, and `review/W4_bootstrap_component.md`.

## The historical batch runner does not reliably propagate failure

The archive's `scripts/validate_batch.sh` does not aggregate failed step statuses, and its status message can print the status of a command substitution instead of the recorder's status. Its final successful command allows the batch to exit zero. An isolated audit replaced the recorder with a stub returning 7: all 14 attempted calls were logged as status 0 and the batch returned 0. No encrypted evaluations were executed in that audit.

The downstream `scripts/analyze.py` reads raw records without requiring a successful saved step status. Future native collection should capture each recorder status immediately, propagate failure, and reject failed or incomplete steps during analysis. The existing R031 and R032 archives do have zero in all 44 saved per-step status files; this failure-propagation defect is not evidence that those recorded runs failed.

The new [offline verifier](verify.py) checks the selected steps' recorded exit status and required observation structure. It replays the curated evidence; it is not a repair or rerun of the historical collection harness.

## Power and precision labels must retain the recorded detail

R043's complete primary timing step ran on mains. Its second-seed step changed power source; its foldpar step did not start. The generic report's blanket battery wording should not be applied to the primary timing table. R044's secondary foldpar step ran on mains. Every reported run remained on a busy host. Archive locators: `analysis/R043_conjorder_mains/READ_FIRST_power.md` and `analysis/R044_conjorder_foldpar_mains/READ_FIRST_power.md`.

The registered precision condition applies to the unrounded worst-slot losses on both decision seeds. R043's level-2 seed-2 loss is approximately 0.504 bit, exceeding 0.5 bit despite rounding to 0.50 in a two-decimal display. R044 has only one foldpar seed and cannot supply a two-seed adoption decision. The [study table](README.md#direct-component-timings-and-paired-layer-savings) preserves these distinctions.

## Provenance

Source: `ckks-study-full_2026-12-04.zip`, SHA-256 `4816693a775a3bd84c8ae8e794d581ffd6fa152db00c6f0366d332052becf77a`. Numerical observations are archived evidence. The counterexample, failure-path check and these corrections come from the subsequent evaluation; no new encrypted benchmarks were run for this integration. [Selection and hashes](provenance.json) · [Main study](README.md)
