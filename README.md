![rattle-linalg](assets/social-preview.png)

# rattle-linalg

A proposal for formally verified linear algebra and numerical computing in [Rattle](https://github.com/anthropics/rattle). **What runs today is two small Python reference models: the exact `Rational` SPD solve and a `u8` to `u32` widening dot and matrix-vector product. A first Rattle crate for the second is written, but it has not been compiled or proof-checked. No `f64` solver or releases exist yet.** This is an independent community project by `0xR3da`, not affiliated with Anthropic, developed alongside sibling repository [rattle-graph](https://github.com/0xR3da/rattle-graph).

## Why Separate Exact and Floating-Point Contracts

Consider $A = \begin{pmatrix} 1 & 1 \\ 1 & 1 + 2^{-54} \end{pmatrix}$ with $b = \begin{pmatrix} 2 \\ 2 + 2^{-54} \end{pmatrix}$. Over exact `Rational`, $\det(A) = 2^{-54} > 0$, so square-root-free $LDL^T$ solves $Ax = b$ exactly with $x = (1, 1)^T$. In IEEE 754 `f64` ($\mathrm{ulp}(1.0) = 2^{-52}$), $1.0 + 2^{-54}$ rounds to $1.0$ before factorization begins, turning a symmetric positive definite (SPD) matrix singular. Because exact fields and finite-precision arithmetic obey different laws, `rattle-linalg` separates exact algebraic identities (`Rational`) from backward-error proof targets (`f64`, unit roundoff $u = 2^{-53}$). See [examples/edge-cases.md](examples/edge-cases.md) for boundary cases under review.

## Exact Reference Model (Runnable)

[reference/exact_ldlt.py](reference/exact_ldlt.py) implements the exact $LDL^T$ contract with Python's standard `fractions` module, as an oracle to compare future Rattle code against. [reference/certificate.py](reference/certificate.py) shares no code with it and checks a witness $(L, D, x)$ from any implementation: unit lower-triangular $L$, positive $D$, exact $LDL^T = A$, and exact $Ax = b$. From the repository root, with a recent Python 3 (developed on 3.14) and nothing to install:

```bash
python3 -m examples.exact_spd
python3 -m unittest discover -s tests
```

The [example](examples/exact_spd.py) solves the exact `Rational` system from the pseudocode below and the $2^{-54}$ system above, then shows the latter failing once its input is rounded to `f64`. The model is tested, not proven, and is written for clarity rather than speed.

[reference/exact_widening.py](reference/exact_widening.py) models the widening dot and matrix-vector product ([contract](docs/contracts.md), section 5). Its [fixtures](tests/fixtures/widening_matvec.json) run with the same test command.

## Native Rattle Crate (Not Yet Compiled)

[native/dense](native/dense) implements that contract in Rattle for 2 by 2 matrices, with a postcondition and proof for each function. **Nobody has compiled it or checked its proofs yet.** With an official Rattle clone at the pinned commit, its bootstrapped compiler, and an AVX2 machine, run:

```bash
native/check.sh /path/to/rattle-clone
```

[docs/native-dense.md](docs/native-dense.md) has the requirements, the exact Bazel commands, and what each one checks.

## Illustrative API Pseudocode (Non-Runnable)

Pseudocode only, not valid Rattle syntax:

```text
A_q = Matrix<Rational>([[4, 2], [2, 10]]);  b_q = Vector<Rational>([8, 22])
// Expected: Ok({ L: [[1,0],[1/2,1]], D: [4,9], x: [1,2] }), exact A_q * x == b_q
res_q = solve_spd_exact(A_q, b_q)

A_f = Matrix<f64>([[4.0, 2.0], [2.0, 10.0]]);  b_f = Vector<f64>([8.0, 22.0])
// Expected: Ok({ L: [[2,0],[1,3]], x: [1.0, 2.0] })
// Target bound: (A_f + dA) * x == b_f, |dA| <= gamma(3*n + 1, u) * |L| * |L^T|
res_f = solve_spd_f64(A_f, b_f)
```

For $n = 2$, $\gamma_7 = \frac{7u}{1 - 7u} \approx 7.77 \times 10^{-16}$ (proof target conditional on standard unblocked Cholesky and substitution without overflow or subnormal underflow). Full draft specifications live in [docs/contracts.md](docs/contracts.md).

## Planned Features and Roadmap

- **Phase 0 (Current):** Finalize contracts, error taxonomies, and edge cases in `docs/` and `examples/`. The exact SPD and widening matrix-vector contracts have executable Python reference models, and the second has a Rattle crate that awaits its first proof check.
- **Phase 1:** Dimension-indexed dense types, views, and exact `Rational` triangular, `LDL^T`, and `LU` solvers.
- **Phase 2:** `f64` Cholesky, pivoted `LU`, Householder `QR`, and scaled norms with backward-error proof targets.
- **Phase 3:** Iterative solvers (CG, GMRES) and sparse kernels aligned with [rattle-graph](https://github.com/0xR3da/rattle-graph).

## Installation, Benchmarks, and CI

No package exists yet. A reproducible baseline benchmark for the Python exact reference model lives in [benchmarks/reference.py](benchmarks/reference.py) (see [benchmarks/README.md](benchmarks/README.md) for methodology and limits). Regular [CI](.github/workflows/tests.yml) runs only the Python tests and example (no Rattle compiler); native checks run separately against a pinned Rattle commit via [native/check.sh](native/check.sh), and native compilation and proof-checking results are still pending. Clone to review or run them:

```bash
git clone https://github.com/0xR3da/rattle-linalg.git
cd rattle-linalg
python3 -m benchmarks.reference --size 16 --repeat 5
```

Future native Rattle benchmarks will track proof-checking latency, numerical accuracy against exact references, and runtime overhead vs. BLAS/LAPACK. Planned CI will add contract verification, `f64` edge-case regressions, and exact-vs-`f64` differential tests once the Rattle toolchain stabilizes.

## Contributing and License

Design feedback and mathematical reviews are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the MIT License; see [LICENSE](LICENSE).
