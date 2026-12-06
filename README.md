# Rotation-key latency in encrypted inference

This repository studies how rotation-key choices affect setup bytes, client response time, and CKKS evaluation latency. Each experiment identifies its workload, output contract, and measurement unit.

**December 6, 2026 update — CKKS folding and conjugation.** The new [Lattigo study](studies/ckks-folding/) adds the November 29–December 4 folding and conjugation-order results, selected raw observations, an offline verifier, and the evaluation's corrections. A folded replicated kernel had 47.6% lower layer latency than the periodic fold at input level 7, but only block 0 was valid; restoring the layout remains a component estimate. Moving conjugation after rescaling produced estimated total-layer latency reductions of 0.14–1.81% across the reported rows, with one interval including zero, and did not meet the registered precision requirement. **Keep conjugation before rescaling for this configuration.** These are evaluation-time measurements; key generation is outside their timed region.

**Explore:** [CKKS folding and conjugation](studies/ckks-folding/) · [Evaluation corrections](studies/ckks-folding/corrections.md) · [ConvMNIST measurements](#when-do-two-more-rotation-keys-pay-for-themselves) · [Stencil and ResNet20 studies](docs/related-studies.md) · [Research lab](https://github.com/rohit661x/research-lab)

## Four questions, four kinds of evidence

| Question | What the evidence establishes |
| --- | --- |
| How many rotations first reduce the minimum upload for a fixed stencil? | [Exact threshold](studies/rotation-threshold/): on the specified pitch-eight register, the first cheaper schedule needs 13 calls. |
| Does a smaller stage map reduce the whole client setup? | [Whole-model ResNet20 upload](studies/resnet20-upload/): the nine-call schedule saved 113,253,540 bytes with phase files. The saving disappeared with one shared catalog. |
| Do extra keys improve response time on a real client/server pair? | [ConvMNIST latency](#two-physical-macs): the request-12 payoff seen on one Mac did not reproduce on two. |
| Does reducing or moving evaluator work improve a CKKS layer? | [Folding and conjugation](studies/ckks-folding/): large isolated-kernel gains change the output layout; smaller conjugation-order gains fail the precision requirement. |

These are different workloads and endpoints. A rotation-call budget, provisioned key count, request number, and evaluation-time key switch answer different questions. The Lattigo results do not change the ConvMNIST request-12 finding or the finite stencil certificate.

## When do two more rotation keys pay for themselves?

In the tested ConvMNIST configuration, a client using CKKS homomorphic encryption can send 17 rotation keys up front and upload two more if an encrypted inference session continues. The extra keys let the evaluator rearrange encrypted values in fewer steps. The client pays for the upload immediately and recovers that cost only if enough later predictions finish sooner.

In this ConvMNIST experiment, **the prepared-key upgrade recovered its cost by prediction 12 on one Mac**. On a separate M5 Pro client and M5 MacBook Air evaluator, **the same upgrade was still 161 ms slower at prediction 12**. At prediction 24 it was 9 ms faster on average, with a 95% interval ranging from 114 ms faster to 127 ms slower. The single-Mac cutoff did not carry over to this pair.

![Time since the fifth prediction, adaptive policy minus fixed 17. At request 12 the upgrade was 161 ms slower, with a 95% interval of 92 to 237 ms slower. At request 24 it was 9 ms faster, with an interval from 114 ms faster to 127 ms slower.](figures/two-mac-recovery.svg)

## Replay the measurements

From the checkout root, run this with **Python 3.11 or newer**. It uses the standard library, works offline, and reads the recorded timings.

```sh
python3 verify.py
```

The verifier reconciles the single-Mac client and evaluator journals, rebuilds scalar predictions from the images and weights, and regenerates the HTML report byte for byte. For the two-Mac prepared cohort it recomputes the four policy means, paired comparisons and three bootstrap intervals from the published timing table. A successful replay prints two lines beginning with `PASS`. [Verifier](verify.py) · [Artifact checksums](SHA256SUMS)

The other studies have their own offline checks. All six commands, including the ConvMNIST replay above, run in [continuous integration](.github/workflows/replay.yml).

```sh
python3 -B studies/verify_thresholds.py
python3 studies/resnet20-upload/verify.py
python3 studies/rotation-threshold/verify.py
python3 studies/ckks-folding/verify.py
python3 studies/ckks-folding/math/check_complex_bound.py
```

The new CKKS verifier recomputes the selected S1 medians and S2 paired statistics from archived records. The mathematical check is a cleartext identity check. Neither command collects new encrypted timings. [Replay scope and provenance](studies/ckks-folding/#replay-and-provenance)

## The experiment

The client encrypted eight MNIST test images, cycling through them across 24 requests. The evaluator ran the trained TenSEAL classifier, and the client decrypted the predictions. Each independently generated client key defines a block. Within a block, four policies received the same freshly encrypted input at each request position. Three held their rotation-key counts fixed at 17, 18 or 19. The adaptive policy started at 17, then uploaded the keys for rotations +512 and +2048 and waited for the evaluator’s acknowledgment before serving request six. Knowing the session had reached that request was enough to trigger the upgrade.

The **primary comparison** weights sessions ending at prediction five by 80% and sessions ending at prediction 24 by 20%. The prepared-key clock runs from the first setup write through decryption. The on-demand clock also includes generating the initial public catalog and the later keys. Both exclude shared secret-key setup, input encryption, process startup and connection establishment.

The **recovery comparison** asks a different question. For a client that has already received five predictions with 17 keys, how much time does upgrading save or cost from then on? Each policy’s elapsed time through its fifth decryption is subtracted before comparing it with the other policy.

### One Mac, two processes

The M5 Pro ran the client and evaluator in separate processes over local TCP. The client paced writes at 500 Mbit/s, replies were unpaced, and the evaluator used one thread. All 1,536 encrypted predictions from the two cohorts agreed with both scalar inference and the digit labels.

| Upgrade compared with staying at 17 keys after prediction five | Prepared keys | On-demand keys |
| --- | ---: | ---: |
| Independent client keys | 12 | 4 |
| Encrypted predictions | 1,152 | 384 |
| Extra mean wait to receive prediction six | 125.6 ms | 177.0 ms |
| First prediction with a mean lead sustained through 24 | 12 | 13 |
| Mean time saved through prediction 24 | 221.2 ms | 337.8 ms |

On the primary session mix, the prepared adaptive policy averaged 13.456 s. Fixed 19 was the fastest fixed policy at 13.469 s. The estimated 12.5 ms adaptive advantage had an exploratory 95% paired bootstrap interval ranging from 28.3 ms faster to 5.8 ms slower. When the session length was known in advance to be 24, starting with 19 keys was 121.6 ms faster on average than upgrading. On the primary mix, framed client uploads averaged 76.05 MB for the adaptive policy, 74.50 MB for fixed 17 and 82.44 MB for fixed 19. MB is decimal. The downloaded HTML report includes an interactive session-length control. [Single-Mac report](report.html) · [Replay archive](replay.zip)

### Two physical Macs

The M5 Pro client reached an M5 MacBook Air evaluator over an authenticated SSH tunnel. All 12 prepared-key blocks completed. Local verification checked 11,520 decrypted logits across eight images. All 1,152 predictions agreed with the scalar classifier and the digit label.

| Prepared-key comparison | Adaptive minus comparator | 95% paired bootstrap interval |
| --- | ---: | ---: |
| Primary session mix, versus fastest fixed policy (17 keys) | +194.2 ms | −92.4 to +584.9 ms |
| After prediction 5 through prediction 12, versus fixed 17 | +161.1 ms | +92.4 to +236.6 ms |
| After prediction 5 through prediction 24, versus fixed 17 | −9.4 ms | −114.2 to +127.0 ms |

Positive values mean the adaptive policy took longer. Its primary average was 14.243 s, and fixed 17 averaged 14.049 s. One of 12 blocks favored the upgrade at prediction 12. Eight favored it at prediction 24. The intervals use 20,000 resamples of whole client-key blocks from this pair. Each primary resample reselects the fastest fixed policy. [Block-level timing data](two-mac/prepared-prefixes.csv) · [Results and source digests](two-mac/results.json)

**On-demand replication remains partial.** At the November 26, 2026, 02:17 UTC snapshot, two of four blocks had completed, with 192 prediction receipts. A connection interruption left 15 further receipts in an incomplete block, excluded under the protocol. The snapshot contains no on-demand latency estimate. An earlier checkpoint documents an interruption during prepared-key collection. [Current snapshot](two-mac/results.json) · [Historical checkpoint](partial/two-mac-checkpoint.json)

## Evidence and reuse

The ZIP contains the single-Mac journals, model and fixtures, protocol, and offline replay. To collect new single-Mac measurements, extract it and follow `work/second-trained/patched/README.md` for the native build and `work/switchtrial/harness/README.md` for the benchmark. The two-Mac CSV contains only the selected setup-to-decryption endpoints, in nanoseconds, for each of the 12 anonymized prepared blocks. Those endpoints support the timing comparisons above. The two-Mac correctness counts come from local verification of the complete cross-host journals. Those journals are outside this release. Eight repeated images establish correctness on these inputs. The results describe the tested packing, model, software, and hardware.

To regenerate the chart, install `reportlab==4.4.9` in a plotting environment and run `python3 figures/plot_recovery.py`. The one-command study replay works independently of that plotting package. [Figure source](figures/plot_recovery.py)

Rohit Suryadevara maintains these studies. Research preparation and code were predominantly AI-generated. Cite the commit, study, hardware and cohort when quoting a timing. The attribution guide identifies the model, data licenses, and provenance of each evidence package. [Citation metadata](CITATION.cff) · [Attribution and reuse](docs/attribution.md) · [Related studies](docs/related-studies.md) · [Research portfolio](https://github.com/rohit661x/research-lab)
