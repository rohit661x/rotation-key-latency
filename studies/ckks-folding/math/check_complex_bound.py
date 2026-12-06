#!/usr/bin/env python3
"""Independent cleartext counterexample to note.tex lines 170-171.

The claim checked is the universal P >= k/R count, NOT Proposition 1.
This construction is outside that proposition's restricted operation class:
it uses complex plaintexts, conjugation, and exact ring monomial products.

Fixed parameters: N=128, S=64 complex slots, n=16, R=4, k=8.
The layer has 128 independently variable real weights m_t[p], t=0,...,7.
Every rotation, monomial, and scalar below is fixed independently of weights
and input. The only weight-dependent object is one complex plaintext D.

Algebra (rho_t(v)[s] = v[s+t]):
  Z = X + i*rho_1(X), where X repeats the real input with period n.
  F_j = (m_(2j) - i*m_(2j+1))/2, extended periodically.
  E_j = rho_(-2j)(F_j).
  D = (1/R) sum_j xi^j E_j; U = D*Z.  [ONE plaintext product]
  V_j = Tr(xi^(-j) U) = E_j*Z, since Tr(xi^q)=0 for q not divisible by R.
  Y = 2 Re(sum_j rho_(2j)(V_j)) = the desired generic layer, in every block.

The factors 1/R and 1/2 are absorbed into the offline encoded D. Subsequent
ring monomial multiplications have integral coefficients and require no
CKKS rescale in principle. This script is a slot-domain algebra check only;
it does not establish encrypted accuracy, security, runtime, or key memory.

Run: python3 -I check_complex_bound.py
     python3 -I check_complex_bound.py --out complex_bound_results.json
"""

import argparse
import cmath
import json
import random
from pathlib import Path

N, S, n, R, k = 128, 64, 16, 4, 8
giants = (0, 2, 4, 6)
embedding_exponents = [pow(5, s, 2 * N) for s in range(S)]


def monomial(j):
    return [cmath.exp(1j * cmath.pi * ((j * g) % (2 * N)) / N)
            for g in embedding_exponents]


positive_phases = [monomial(j) for j in range(R)]
negative_phases = [monomial(-j) for j in range(R)]


def compile_plaintext(weights):
    """All weight dependence is confined to this single complex vector."""
    D = [0j] * S
    for j, tau in enumerate(giants):
        for s in range(S):
            p = (s - tau) % n
            E = complex(weights[tau][p], -weights[tau + 1][p]) / 2
            D[s] += positive_phases[j][s] * E / R
    return D


def evaluate(D, x):
    X = [x[s % n] for s in range(S)]
    Z = [X[s] + 1j * X[(s + 1) % S] for s in range(S)]
    U = [D[s] * Z[s] for s in range(S)]
    Y = [0j] * S
    for j, tau in enumerate(giants):
        V = [negative_phases[j][s] * U[s] for s in range(S)]
        trace = [sum(V[(s + b * n) % S] for b in range(R))
                 for s in range(S)]
        Y = [Y[s] + trace[(s + tau) % S] for s in range(S)]
    return [z + z.conjugate() for z in Y]


def reference(weights, x):
    return [sum(weights[t][p] * x[(p + t) % n] for t in range(k))
            for p in range(n)]


def error(actual, expected):
    return max(abs(actual[s] - expected[s % n]) for s in range(S))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    random_checks = []
    for seed in range(20261204, 20261209):
        rng = random.Random(seed)
        x = [rng.uniform(-1, 1) for _ in range(n)]
        weights = [[rng.uniform(-1, 1) for _ in range(n)] for _ in range(k)]
        random_checks.append({'seed': seed, 'max_abs_error_all_slots':
                              error(evaluate(compile_plaintext(weights), x),
                                    reference(weights, x))})

    # Exhaust all 128 real weight coordinates and all 16 input basis vectors.
    # Evaluation is bilinear in weights and input, so these are every coefficient
    # of the layer identity (tested numerically; the docstring gives the algebra).
    basis_max_error = 0.0
    basis_checks = 0
    for t in range(k):
        for p in range(n):
            weights = [[0.0] * n for _ in range(k)]
            weights[t][p] = 1.0
            D = compile_plaintext(weights)
            for q in range(n):
                x = [0.0] * n
                x[q] = 1.0
                basis_max_error = max(basis_max_error,
                                      error(evaluate(D, x), reference(weights, x)))
                basis_checks += 1

    result = {
        'scope': 'cleartext algebra only; no encrypted implementation or benchmark',
        'claim_location': 'repo/paper/note.tex:170-171',
        'restricted_proposition_refuted': False,
        'N': N, 'S_complex_slots': S, 'n': n, 'R': R, 'k': k,
        'independent_real_weights': n * k,
        'complex_plaintext_products': 1,
        'claimed_universal_lower_bound_k_over_R': k / R,
        'complex_parameter_count_lower_bound_k_over_2R': k / (2 * R),
        'output_layout': 'periodic and real, all S slots valid',
        'weight_dependence': 'one complex plaintext D only; all other operations fixed',
        'random_checks': random_checks,
        'basis_checks': basis_checks,
        'basis_max_abs_error_all_slots': basis_max_error,
    }
    result['all_checks_pass'] = max(
        basis_max_error,
        max(r['max_abs_error_all_slots'] for r in random_checks)
    ) < 1e-12
    body = json.dumps(result, indent=2) + '\n'
    if args.out:
        args.out.write_text(body)
    print(body, end='')
    return 0 if result['all_checks_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
