# The thirteenth rotation reduces cold setup for a pitch-eight CKKS stencil

One packed ciphertext supplies the center of a 3×3 window. Its consumer needs eight translated ciphertexts at offsets ±1, ±7, ±8 and ±9. Across six downstream layouts and 116 choices of layout and level, producing those views with a cap of 8 through 12 rotations requires three key promotions. A cap of 13 or 14 requires two. The result concerns the extra bytes that the stencil adds to a cold setup packet when downstream operations also use the same physical keys.

From the repository root, run the finite check with Python 3.9+ and the standard library.

```sh
python3 studies/rotation-threshold/verify.py
```

The program checks both witness trees, classifies all affordable two-direction candidates, checks the six registers against the sufficient condition below, and compares the predicted byte reduction with two recorded packet-size differences. It starts from the supplied register fixtures. Regenerating those fixtures from the upstream neural-network code and collecting new native measurements are separate steps. [Checker](verify.py) · [Register fixtures](registers.json) · [Pinned RO-MPConv implementation](https://github.com/byeongseomin51/RO-MPConv/tree/7c3b09f5b4ae2e2f6e93790440dd820498a7f58e)

## What counts as a call and a byte

The input repeats every 4,096 logical slots in a physical cycle of 32,768 slots. A call adds one materialized view to the available set by rotating a previously available view. Intermediate offsets are unrestricted. Two physical steps can implement the same logical shift while requiring different evaluation keys.

Let the stencil run at level A. Let B be a lower downstream level, and let E(q) be the cost of an ordinary serialized key entry at level q, including its map index. An absent key costs E(A) to add. A key already required at B costs Δ = E(A) − E(B) to promote. A downstream demand at or above A needs no promotion. Costs are summed over distinct physical directions.

The sufficient condition has three parts. Every direction required above B is divisible by 64. The five physical directions 4095, 8184, 18, 12279 and 2 have highest downstream use at B. No held direction has residue ±6 or ±7 modulo 64. The price law must be nondecreasing, with Δ positive and 3E(B) ≥ E(A).

The fixtures combine the fixed part of the first embedding with each second embedding’s register, recording the highest-use tier of each physical direction relative to B. Five rotation-optimized layouts use depths 2 through 6. The conventional layout uses depth 2. For each layout, B runs from its depth through 22 and A = B + 2. These are 116 configurations of one geometry. The price check uses ring degree 65,536 and an uncompressed Lattigo v5.0.2 map with the lowest-cost default decomposition over one through five auxiliary primes. [Lattigo v5.0.2](https://github.com/tuneinsight/lattigo/tree/v5.0.2)

## Why the first saving occurs at 13

The eight-call witness uses physical steps 4095, 8184 and 18. The thirteen-call witness uses 12279 and 2. Their costs are 3Δ and 2Δ because all five steps are held at B. The checker follows each edge in order and verifies that its parent exists and its child is new. Both witnesses reach every target. At least eight calls are necessary to create eight distinct outputs.

For the lower bound, project every view modulo 64. Each physical direction with nonzero residue costs at least Δ. A single nonzero residue g cannot produce both +1 and −1 within 14 calls. The two paths would need positive counts k and j of this step with kg = 1 and jg = −1 modulo 64. Since g is invertible, 64 must divide k+j, which is at most 28. This proves the 2Δ lower bound at caps 13 and 14.

Beating 3Δ within twelve calls would therefore require precisely two different nonzero residues. For each of the 1,953 unordered residue pairs, the program first discards pairs that cannot reach every target even along separate twelve-step paths. It then searches for a joint schedule. Adding an already reachable target earlier never harms another path. After adding all such targets, the search branches on each possible nontarget helper. Four helpers exhaust the twelve-call budget.

Only (1,54), (6,57), (7,58) and (10,63) work modulo 64. Each needs all twelve calls. A step that projects to zero, or any repeated projected output, could be removed by redirecting its children to the earlier copy. A preimage using such a step would yield a quotient schedule of eleven calls or fewer. This rules out using free residue-zero keys to obtain a cheaper twelve-call witness.

Each of the four pairs has 64² possible representatives in the logical cycle. Of the 16,384 lifts, only (6,−7) and (7,−6) work. Every physical representative of their steps is absent from the register. Buying either pair costs 2E(A), which is at least 3Δ under the price condition. This completes the lower bound for caps 8 through 12.

## What was measured

| Level sequence | Cold setup with optimal eight | Cold setup with optimal thirteen | Bytes saved | Time for eight views, eight → thirteen calls |
| --- | ---: | ---: | ---: | ---: |
| Q4 → Q2 → Q0 | 381,694,446 B | 377,500,078 B | 4,194,368 B (1.10%) | 109.4 → 183.5 ms |
| Q7 → Q5 → Q0 | 851,463,502 B | 845,171,950 B | 6,291,552 B (0.74%) | 169.0 → 288.6 ms |

The byte columns are complete client setup packets measured over loopback TCP. They include the same context, public key, common key material and framing within each comparison. The percentage uses the optimal eight-call setup as its denominator. The separate stencil timings used single-threaded, sibling-hoisted execution on one Apple M5 Pro and report the median of three fresh-key cohort medians. In both cases the smaller upload took longer to evaluate. The finite proof establishes a byte optimum for ordinary keys, the fixed output interface and the stated inventory. Application response time also depends on the transport, later operators and key reuse.
