![rattle-linalg](assets/social-preview.png)

# rattle-linalg

A proposal for formally verified linear algebra and numerical computing in [Rattle](https://github.com/anthropics/rattle). **No runnable code, proofs, or releases exist yet.** This is an independent community project by `0xR3da`, not affiliated with Anthropic, developed alongside sibling repository [rattle-graph](https://github.com/0xR3da/rattle-graph).

## Why Separate Exact and Floating-Point Contracts

Consider $A = \begin{pmatrix} 1 & 1 \\ 1 & 1 + 2^{-54} \end{pmatrix}$ with $b = \begin{pmatrix} 2 \\ 2 + 2^{-54} \end{pmatrix}$. Over exact `Rational`, $\det(A) = 2^{-54} > 0$, so square-root-free $LDL^T$ solves $Ax = b$ exactly with $x = (1, 1)^T$. In IEEE 754 `f64` ($\mathrm{ulp}(1.0) = 2^{-52}$), $1.0 + 2^{-54}$ rounds to $1.0$ before factorization begins, turning a symmetric positive definite (SPD) matrix singular. Because exact fields and finite-precision arithmetic obey different laws, `rattle-linalg` separates exact algebraic identities (`Rational`) from backward-error proof targets (`f64`, unit roundoff $u = 2^{-53}$). See [examples/edge-cases.md](examples/edge-cases.md) for boundary cases under review.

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

- **Phase 0 (Current):** Finalize contracts, error taxonomies, and edge cases in `docs/` and `examples/`.
- **Phase 1:** Dimension-indexed dense types, views, and exact `Rational` triangular, `LDL^T`, and `LU` solvers.
- **Phase 2:** `f64` Cholesky, pivoted `LU`, Householder `QR`, and scaled norms with backward-error proof targets.
- **Phase 3:** Iterative solvers (CG, GMRES) and sparse kernels aligned with [rattle-graph](https://github.com/0xR3da/rattle-graph).

## Installation, Benchmarks, and CI

No package, benchmark suite, test suite, or CI workflow exists yet. Clone for review only:

```bash
git clone https://github.com/0xR3da/rattle-linalg.git
```

Planned benchmarks will track proof-checking latency, numerical accuracy against exact references, and runtime overhead vs. BLAS/LAPACK. Planned CI will run contract verification, edge-case regressions, and exact-vs-`f64` differential tests once the Rattle toolchain stabilizes.

## Contributing and License

Design feedback and mathematical reviews are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the MIT License; see [LICENSE](LICENSE).
