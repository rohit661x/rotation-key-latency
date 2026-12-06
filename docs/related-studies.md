# Rotation-key studies: setup thresholds and evaluation latency

## CKKS folding and conjugation follow-up

The [December 2026 Lattigo study](../studies/ckks-folding/) measures evaluator work on a synthetic 64-channel, 8×8 layer. The folded replicated kernel reduced isolated level-7 latency from 578.101 ms to 302.840 ms, while changing the valid output from periodic to block 0. Its 343.210 ms result after adding a separate repair timing is a component estimate. In the conjugation-order follow-up, moving conjugation after rescaling reduced its direct cost but failed the registered worst-slot precision requirement. The current decision remains `before` at both tested levels.

Run `python3 studies/ckks-folding/verify.py` for the recorded numerical evidence and `python3 studies/ckks-folding/math/check_complex_bound.py` for the independent cleartext counterexample. The [corrections](../studies/ckks-folding/corrections.md) distinguish the restricted mathematical bound from the erroneous universal claim in the source archive. This study concerns evaluation-time key switching; it does not measure key-generation or network-upload latency. Its output contracts and hypotheses are separate from the fixed-view stencil certificates below.

## Rotation-key thresholds in encrypted convolution

How many rotations are worth executing to reduce setup bytes? For a pitch-eight CKKS stencil with a fixed downstream inventory, all call caps from eight through twelve require three key promotions. Thirteen rotations reduce the minimum to two. At two measured levels this saved 4,194,368 and 6,291,552 cold setup bytes while increasing the time to produce the views. Replay the exact threshold with `python3 studies/rotation-threshold/verify.py` from the repository root. [Assumptions, lower bound, witnesses and measurements](../studies/rotation-threshold/README.md)

Two earlier experiments fix the number of rotated outputs at eight. The SEAL BFV experiment counts directed keys in an otherwise empty inventory. The OpenFHE CKKS experiment counts keys a ResNet20 stage adds to an existing bootstrap inventory. ConvMNIST measures the time a client waits for encrypted digit predictions. [ConvMNIST study](../README.md)

## Reproduce the two finite results

Run this command from the repository root with Python 3.9 or newer. It uses the standard library and works offline.

```sh
python3 studies/verify_thresholds.py
```

The command regenerates both certificates, compares the results with the archived JSON and runs an independent cut-based check on the three ResNet20 inventories. A successful run ends with `Both studies reproduced their published certificates.` The check takes no new latency measurements. [Replay program](../studies/verify_thresholds.py) · [BFV certificate](../studies/bfv-stencil/certificate.json) · [CKKS certificates and inventories](../studies/resnet20-stage/)

## BFV with an empty rotation inventory

Each SEAL batching row has 4,096 slots and image rows have pitch 64. The required offsets are ±1, ±63, ±64 and ±65. Because eight calls must materialize eight distinct views, every call has to produce one of those views. The verifier enumerates the directed differences between the input and target views and finds a shortest path to each target using only the selected keys. Depth is the longest sequence of dependent rotations.

| Directed keys available | Fewest rotation layers at eight calls |
| --- | --- |
| 0–2 | No feasible schedule |
| 3 | 3 |
| 4–7 | 2 |
| 8 or more | 1 |

The native timings also include a common weighted sum. On Apple M5 Pro, the three-key and eight-key schedules took 2.567 ms and 2.084 ms. On AMD EPYC 7763, they took 9.710 ms and 7.749 ms. These are medians of 16 process medians on each machine. The enumeration proves a key-count and depth threshold. The timings describe the two implementations on those hosts. [BFV note, raw observations and replay](https://github.com/rohit661x/research-lab/releases/tag/stencil-rotations-private-preview-1)

## CKKS with a ResNet20 bootstrap inventory

The first stage of Rovida and Leporati’s ResNet20 uses a different packing. The spatial offsets are ±1, ±31, ±32 and ±33. The operand repeats after 16,384 slots, while physical steps have period 32,768. Two distinct physical keys can supply the same logical edge. The verifier reads native OpenFHE automorphism indices, tests what can be reached using the bootstrap keys, and enumerates which missing keys can complete the tree. Fixed channel rotations of ±1,024 are accounted for separately. [Upstream classifier and weights](https://github.com/lorenzorovida/LowMemoryFHEResNet20/tree/c818bd3519794191dfcf78c252bc209ee30e3e4a) · [Published study](https://doi.org/10.1142/S0129065724500254)

| Bootstrap level budget | Existing map entries | Minimum new spatial keys | Additional channel keys | Minimum complete stage map |
| --- | ---: | ---: | ---: | ---: |
| 3/3 | 108 | 0 | 0 | 108 |
| 4/4 | 102 | 1 | 0 | 103 |
| 5/4 | 85 | 1 | 1 | 87 |

These are physical map-entry counts for fixed inventories. Changing the layout, allowing a ninth rotation, or sharing keys with later stages changes the optimization problem. The native benchmark in the full ZIP ends after the first seven convolutions and produces feature maps. The release reports 27 timed runs on one Apple M5 Pro, three fresh processes per arm and profile. A full-model client latency claim would require the remaining stages, their key reuse and the actual upload policy. [Native stage release and measurements](https://github.com/rohit661x/research-lab/releases/tag/resnet20-seven-conv-private-preview-1)

## Historical releases and provenance

The tagged releases remain in the research-lab repository under their original names. The ZIPs include the complete studies and their original instructions. The small files under `studies/bfv-stencil/` and `studies/resnet20-stage/` are byte-for-byte copies from `stencil-rotation-kit/math/` and `native-stage-study/extra-audit/` in the respective ZIPs. Only the replay wrapper is new.

| Historical release | When to use it | Full replay from the extracted kit directory |
| --- | --- | --- |
| [SEAL BFV stencil](https://github.com/rohit661x/research-lab/releases/tag/stencil-rotations-private-preview-1) | Inspect both exhaustive enumerations, physical key sizes and host timing records. | `python3 -B verify.py --enumerate` with Python 3.9+ and a C++17 compiler. |
| [SEAL encrypted filter bank](https://github.com/rohit661x/research-lab/releases/tag/filter-bank-private-preview-1) | Compare grouped and cached filtering for one to eight filters. The output contract calls for weighted filter results. Its OpenFHE observations are source-level estimates. | `python3 -B verify.py --search` with Python 3.9+, Git and a C++17 compiler. |
| [OpenFHE ResNet20 stage](https://github.com/rohit661x/research-lab/releases/tag/resnet20-seven-conv-private-preview-1) | Inspect measured execution of the first seven convolutions, plaintext references and checkpoint agreement. | `python3 -B verify.py` with Python 3.9+. |

The source ZIPs for the included certificates have these SHA-256 digests.

```text
58b41dfe692b2adddbf0eccd0818bf3f619ab83fad506d6477213ec5c91a06b3  stencil-rotation-kit.zip
95f1e648fbc196a3a4e7d6acb2c8c0bd40b97f4a0699af18bc801de079996a77  resnet20-native-study.zip
```
