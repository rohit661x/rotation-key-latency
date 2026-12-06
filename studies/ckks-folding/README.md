# CKKS folding and conjugation: evaluation latency under an output and precision contract

**Current decision: keep conjugation before rescaling for the tested configuration.** Moving it after rescaling makes the conjugation cheaper, but the estimated total-layer effect is small and the candidate fails the registered precision tolerance. The larger folding/replication result is promising as an isolated kernel: its output layout and the unmeasured repair composition prevent an end-to-end speedup claim.

This December 6, 2026 update integrates the archived S1 folding study and S2 conjugation follow-up through R044, together with the subsequent evaluation. It concerns **evaluation-time conjugation and key switching**. Key generation and plaintext encoding are recorded separately and excluded from the reported layer time. The [ConvMNIST client/server study](../../README.md#when-do-two-more-rotation-keys-pay-for-themselves) measures a different workload and clock.

## Test configuration

| Item | Archived configuration |
| --- | --- |
| Host | Apple M4 Pro laptop; shared, busy host |
| Software | Lattigo v6.1.1; Go 1.26.10; `GOMAXPROCS=1` |
| Ring and slots | N = 65,536; S = 32,768 complex slots |
| Moduli and scale | Q: 55 + 7×45 bits; P: 3×61 bits; scale 2^45 |
| Layer | 64 channels, 8×8 spatial shape, synthetic 3×3 convolution |
| Packing | n = 4,096; R = S/n = 8 repetitions; k = 576 diagonals |
| Tested input levels | 7 and 2 |

The [selected raw records](evidence/) preserve the measured values and parameter fields. These results describe one parameter set and one layer shape. The host was never quiet during the reported runs.

## S1: folding and replication change both work and output layout

`fold` returns the required values periodically across the slots. `foldpar384` combines folding with replication and guarantees the result only in block 0. The remaining blocks cannot be passed to a consumer that expects periodic output without restoration.

| Quantity | Input level 7 | Input level 2 | Status / output |
| --- | ---: | ---: | --- |
| Plain BSGS median | 849.599 ms | 362.144 ms | Measured; periodic |
| Fold median | 578.101 ms | 227.088 ms | Measured; periodic |
| Foldpar384 median | 302.840 ms | 102.251 ms | Measured; block 0 valid |
| Foldpar reduction relative to fold | 47.615% | 54.973% | Isolated kernels with different output contracts |
| Separate repair median | 40.371 ms | 12.312 ms | Measured on a separately prepared replicated output |
| Foldpar median + repair median | 343.210 ms | 114.562 ms | Component sum; composition not measured |
| Reduction of that component sum relative to fold | 40.631% | 49.552% | Estimate, conditional on a valid composition |
| Output level: fold / foldpar / repaired candidate | 6 / 6 / 5 | 1 / 1 / 0 | Repair consumes an additional level |

The full-precision quantities behind this table are replayed from the [S1 records](evidence/s1-records.jsonl) and reconciled with [expected results](expected-results.json). At level 7, the headline pools 25 plain timings from five processes, 15 fold timings and 15 foldpar timings from three processes, and 10 repair timings from two processes. At level 2, each reported component has 10 timings. A timing observation is not an independent device or workload replication. The folded replicated option was fixed before validation; the fold comparator was selected from the ratios run. S1 used a one-bit precision-loss tolerance, separate from S2's tighter 0.5-bit rule below.

The repair benchmark prepares a `par` result before timing the restoration. The archived headline then adds that median to the `foldpar` median. **The actual foldpar → repair → downstream-consumer chain was neither timed nor precision-checked.** Repair accuracy and the isolated foldpar accuracy also use different scoring scopes, so subtracting their reported worst-error fields would not give the composition's error.

The archive's approximately 0.908 s per recovered level is a bootstrap amortization proxy, not a measured incremental cost of this extra level. Its bootstrap uses a sparse ternary secret of weight 192, while the layer uses a dense ternary secret. A circuit with a spare level may need no additional bootstrap; another circuit may require a different bootstrap schedule. Measure the actual composition and schedule before subtracting a bootstrap proxy from the kernel saving. [Evaluation corrections and archive locators](corrections.md)

## S2: conjugation before or after rescaling

From the same not-yet-rescaled value `u` at level L:

| Order | Operations | Final level |
| --- | --- | --- |
| `before` | Conjugate at L, add, rescale | L−1 |
| `after` | Rescale, conjugate at L−1, add | L−1 |
| `omit` | Rescale; recipient takes 2·Re after decryption | L−1 |

Changing conjugation order saves no level. `omit` is a conditional ceiling: it is allowed only for a final encrypted layer whose recipient is permitted to receive the imaginary component.

### Direct component timings and paired layer savings

Each row uses 30 mirrored timing repetitions with shared keys, plaintexts and input. Each repetition evaluates each order twice, giving 60 evaluations per order. The direct conjugation columns are medians of those 60 component timings. For a paired saving, average each order's two layer timings within a repetition, subtract the candidate from `before`, and take the median of the 30 differences. For the percentage, first compute `100 * (T_before(r) - T_after(r)) / T_before(r)` within each repetition, then take the median of those 30 percentages. The intervals use the archived seeded 10,000-resample percentile bootstrap over repetitions.

| Run / arm | Input level | Direct conjugation median, before → after | Paired total-layer saving, 95% CI | Paired fractional saving | Worst-slot precision loss, seed 2 / seed 3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| R040 / fold | 7 | 28.509 → 25.831 ms | 1.995 ms [0.573, 3.427] | 0.33% | 0.887 / 0.570 bit |
| R040 / fold | 2 | 9.093 → 7.422 ms | 1.358 ms [0.510, 2.972] | 0.59% | 0.669 / 0.491 bit |
| R043 / fold | 7 | 28.876 → 26.042 ms | 0.804 ms [−1.590, 5.475] | 0.14% | 0.753 / 0.681 bit |
| R043 / fold | 2 | 9.179 → 7.424 ms | 1.959 ms [1.291, 6.063] | 0.86% | 0.504 / 0.555 bit |
| R044 / foldpar | 7 | 30.690 → 27.755 ms | 2.726 ms [1.052, 4.643] | 0.91% | 0.984 / unavailable |
| R044 / foldpar | 2 | 9.845 → 7.924 ms | 1.879 ms [1.524, 2.280] | 1.81% | 0.689 / unavailable |

[Raw S2 records](evidence/s2-records.jsonl) · [Expected full-precision statistics](expected-results.json) · [Verifier](verify.py)

Subtracting the two conjugation medians does not produce the paired layer saving. For example, R043's paired conjugation-only savings are 2.734 ms at level 7 and 1.751 ms at level 2; the corresponding paired total-layer savings are 0.804 ms and 1.959 ms. The layer includes work beyond conjugation, and medians do not distribute over sums.

### Decision and limitations

The rule fixed before the run requires a positive total-layer saving supported by both the bootstrap and order-statistic intervals, at most **0.5 bit of worst-slot precision loss on each of seeds 2 and 3**, and residual imaginary error below the lane-a worst-slot error. Timing repetitions reuse the same encrypted setup and do not constitute 60 independent precision trials. Precision is measured once per order in each step.

R040 and R043 retain `before` at both levels because the precision condition fails. In particular, R043's level-2 seed-2 loss is approximately **0.504 bit**, so rounding it to 0.50 must not turn it into a pass. R043's level-7 timing interval also includes zero. R044 is a secondary foldpar experiment with one seed and block-0 output; it has no complete two-seed adoption decision and already exceeds the tolerance on the measured seed.

| Run | Power classification | Consequence |
| --- | --- | --- |
| R040 | Battery | Retain the recorded deviation from the requested mains-powered run. |
| R043 | Primary timing step on mains throughout; second-seed step changed power source | Primary times are mains measurements. Second-seed timings are not pooled into the decision. |
| R044 | Correctness and foldpar steps on mains throughout | Secondary, one-seed foldpar evidence only. |

All three runs used a busy host. R043's generic report labels its power too coarsely; the detailed power note establishes that the complete primary timing step was on mains. Differences between runs cannot be attributed causally to power source. Interrupted R041 and unstarted R042 do not become completed replications. [Step observations](evidence/step-observations.json) · [Source mapping](provenance.json)

R040's `omit` path saved 28.693 ms (4.97%) at level 7 and 9.877 ms (4.33%) at level 2. **Both figures require a final encrypted layer and permission for the recipient to see the imaginary component.** Precision also falls relative to `before`; omission is not a general replacement for conjugation inside an encrypted circuit.

## Fitted rotation prices are a separate quantity

The frozen S1 operation-count model estimates the following contributions:

| Input level | Non-hoisted rotation equivalent | Incremental hoisted rotation contribution | Plaintext-product contribution |
| --- | ---: | ---: | ---: |
| 7 | 24.023966 ms | 3.488938 ms | 0.695700 ms |
| 2 | 7.573606 ms | 1.145846 ms | 0.380308 ms |

The non-hoisted equivalent combines fitted decomposition, gadget-product and modulus-down contributions. These are model coefficients derived from linear-layer observations, not direct microbenchmark medians. They must not replace the measured `conj_s` values or be described as rotation-key generation latency. The [frozen model](evidence/operation-prices.json) and source hashes identify their origin; the offline check validates the published coefficients rather than refitting the complete training set.

The fit also does not isolate each operation's physical cost. In its training design, `mod_down - decomp` is 1 for nonfolded arms and 3 for folded arms, so the modulus-down feature also distinguishes arm families and can absorb their overhead. Extrapolating these coefficients to a monomial-trace implementation or a different decomposition/modulus-down schedule needs a new validation.

## Corrections and next measurements

The [evaluation corrections](corrections.md) address two additional issues: the source archive's unrestricted plaintext-product lower bound is overstated, and its historical batch runner can report success after failed steps. A [standalone cleartext counterexample](math/check_complex_bound.py) checks the mathematical correction. Neither issue is a correction to this repository's earlier fixed-view stencil proof.

The next useful experiment is the actual candidate → repair → consumer chain, with matched output slots, accuracy, final level, key memory and complete time. A monomial-trace candidate also needs an encrypted implementation before its cost estimate can become a performance claim. Further sub-percent conjugation tuning should use independent process repetitions on a quiet mains-powered host, keeping timing repetition and precision trials distinct.

## Replay and provenance

From the repository root, use Python 3.11+ and the standard library:

```sh
python3 studies/ckks-folding/verify.py
python3 studies/ckks-folding/math/check_complex_bound.py
```

The evidence verifier checks the package manifest and recorded step status, validates paired-record completeness, recomputes the selected S1 medians and S2 statistics, and reconciles the expected results. Add `--self-test` to exercise five malformed-evidence rejection cases; CI includes that option. The second command checks a cleartext algebraic construction, including all 2,048 combinations of weight and input basis vectors. Both checks run offline in CI. They collect no fresh encrypted measurements.

The package retains selected original JSONL lines and their archive locators. It does not include the full native benchmark, every exploratory run, or the complete historical repository. If the source ZIP is available, additionally validate the package against it:

```sh
python3 studies/ckks-folding/verify.py --source-archive /path/to/ckks-study-full_2026-12-04.zip
```

Source archive: `ckks-study-full_2026-12-04.zip`. Scope: `CKKS-S1-20261129` and `CKKS-S2-20261201` through R044. SHA-256:

```text
4816693a775a3bd84c8ae8e794d581ffd6fa152db00c6f0366d332052becf77a
```

[Provenance and source selection](provenance.json) · [Package manifest](MANIFEST.sha256) · [Attribution](../../docs/attribution.md) · [Repository overview](../../README.md)
