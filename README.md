![rattle-linalg](assets/social-preview.png)

# rattle-linalg

Verified linear algebra in [Rattle](https://github.com/anthropics/rattle), starting with one small kernel: an exact 2 by 2 `u8` matrix-vector product, widened to `u32`. This is the code in [native/dense/src/lib.rt](native/dense/src/lib.rt):

```rattle
/// The product of `m`, given as rows, and `x`.
#[total]
pub fn matvec(m: [[u8; 2]; 2], x: [u8; 2]) -> [u32; 2]
    ensures { result ≡ specs.matvec m x }
{
    let [first, second] = m;
    prove! { args.m ≡ [ first, second ] };
    [dot(first, x), dot(second, x)]
}
```

For example, `matvec([[255, 73], [255, 72]], [255, 7])` is `[65536, 65529]`, whose first entry would wrap to 0 in a `u16`.

**What is proved:** for every input, `widening_mul`, `dot`, and `matvec` return the exact integer result, never overflow or panic, and terminate. Rattle checked this in [a CI job](https://github.com/0xR3da/rattle-graph/actions/runs/51067910551/job/157680685424) at commit [`5eff172`](https://github.com/0xR3da/rattle-linalg/commit/5eff172), and the crate's tests passed there.

**What is not proved:** the Python models, any other dimension, any floating-point code, and the Rattle compiler itself. No `f64` solver or upstream release of this repository exists yet (see [Installation](#installation) for the unofficial Bazel mirror of `dense`). [docs/native-dense.md](docs/native-dense.md) has the evidence and its limits.

This is an independent community project by `0xR3da`, not affiliated with Anthropic, developed alongside sibling repository [rattle-graph](https://github.com/0xR3da/rattle-graph).

## Checking the Native Crate

With an official Rattle clone at the pinned commit, its bootstrapped compiler, and an x86-64 Linux machine with AVX2, run:

```bash
native/check.sh /path/to/rattle-clone
```

It builds `//dense:dense` with its proofs and runs `//dense:dense_test`. The CI job above is in `rattle-graph` because both repositories use the compiler cached there, which [an earlier run](https://github.com/0xR3da/rattle-graph/actions/runs/50955927716) bootstrapped from source. The job checks out this repository and runs the same script.

## Installation

The native `dense` crate is available via the unofficial [Rattle on Legs](https://rattle.onle.gs) Bazel registry mirror maintained by @papaonlegs; this is a third-party mirror, not an upstream release of `rattle-linalg`. It packages commit [`c109fdf`](https://github.com/0xR3da/rattle-linalg/commit/c109fdf) with a license and version (`0.0.0-20261222`) overlay (`native/` is unchanged from the proved [`5eff172`](https://github.com/0xR3da/rattle-linalg/commit/5eff172)).

In your root `MODULE.bazel`:

```starlark
bazel_dep(name = "rattle")
bazel_dep(name = "rattle_linalg", version = "0.0.0-20261222")

single_version_override(
    module_name = "rattle_linalg",
    registry = "https://rattle.onle.gs",
)
```

Depend on `@rattle_linalg//dense:dense` in your `BUILD.bazel` target and import it in Rattle with `use dense::matvec;`.

With Bazel 9.3.1 and a bootstrapped upstream Rattle checkout pinned to `3237c14` (x86-64 Linux with AVX2), build or test with `--define=checked=off` so proofs are checked:

```bash
bazel build \
  --override_module=rattle=/path/to/bootstrapped-upstream/rattle \
  --define=checked=off \
  //your:target
```

A verified [consumer example](https://github.com/0xR3da/rattle-graph/tree/36d8cfb/ci/consumer) passed in [this CI run](https://github.com/0xR3da/rattle-graph/actions/runs/51853531629). The package covers only the proved 2 by 2 `u8`-to-`u32` `dense` crate (`widening_mul`, `dot`, `matvec`), not other dimensions, `Rational`, `f64`, or the Python models; as [docs/native-dense.md](docs/native-dense.md) notes, relying on its contracts still depends on verifying the consuming program.

## Why Separate Exact and Floating-Point Contracts

Consider $A = \begin{pmatrix} 1 & 1 \\ 1 & 1 + 2^{-54} \end{pmatrix}$ with $b = \begin{pmatrix} 2 \\ 2 + 2^{-54} \end{pmatrix}$. Over exact `Rational`, $\det(A) = 2^{-54} > 0$, so square-root-free $LDL^T$ solves $Ax = b$ exactly with $x = (1, 1)^T$. In IEEE 754 `f64` ($\mathrm{ulp}(1.0) = 2^{-52}$), $1.0 + 2^{-54}$ rounds to $1.0$ before factorization begins, turning a symmetric positive definite (SPD) matrix singular. Because exact fields and finite-precision arithmetic obey different laws, `rattle-linalg` separates exact algebraic identities (`Rational`) from backward-error proof targets (`f64`, unit roundoff $u = 2^{-53}$). See [examples/edge-cases.md](examples/edge-cases.md) for boundary cases under review.

## Python Reference Models (Tested, Not Proven)

[reference/exact_ldlt.py](reference/exact_ldlt.py) implements the exact $LDL^T$ contract with Python's standard `fractions` module, as an oracle to compare future Rattle code against. [reference/certificate.py](reference/certificate.py) shares no code with it and checks a witness $(L, D, x)$ from any implementation: unit lower-triangular $L$, positive $D$, exact $LDL^T = A$, and exact $Ax = b$. From the repository root, with a recent Python 3 (developed on 3.14) and nothing to install:

```bash
python3 -m examples.exact_spd
python3 -m unittest discover -s tests
```

The [example](examples/exact_spd.py) solves the exact `Rational` system from the pseudocode below and the $2^{-54}$ system above, then shows the latter failing once its input is rounded to `f64`. The models are tested, not proven, and are written for clarity rather than speed.

[reference/exact_widening.py](reference/exact_widening.py) models the widening dot and matrix-vector product ([contract](docs/contracts.md), section 5). Its [fixtures](tests/fixtures/widening_matvec.json) run with the same test command, and the native crate's `matvec` tests are the 2D ones.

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

- **Phase 0 (Current):** Finalize contracts, error taxonomies, and edge cases in `docs/` and `examples/`. The exact SPD and widening matrix-vector contracts have executable Python reference models, and the second has a machine-checked Rattle crate for dimension 2.
- **Phase 1:** Dimension-indexed dense types, views, and exact `Rational` triangular, `LDL^T`, and `LU` solvers.
- **Phase 2:** `f64` Cholesky, pivoted `LU`, Householder `QR`, and scaled norms with backward-error proof targets.
- **Phase 3:** Iterative solvers (CG, GMRES) and sparse kernels aligned with [rattle-graph](https://github.com/0xR3da/rattle-graph).

## Benchmarks and CI

A reproducible baseline benchmark for the Python exact reference model lives in [benchmarks/reference.py](benchmarks/reference.py) (see [benchmarks/README.md](benchmarks/README.md) for methodology and limits). Regular [CI](.github/workflows/tests.yml) runs only the Python tests and example (no Rattle compiler); native checks run separately against a pinned Rattle commit via [native/check.sh](native/check.sh), and passed in [this job](https://github.com/0xR3da/rattle-graph/actions/runs/51067910551/job/157680685424). Clone to review or run them:

```bash
git clone https://github.com/0xR3da/rattle-linalg.git
cd rattle-linalg
python3 -m benchmarks.reference --size 16 --repeat 5
```

Future native Rattle benchmarks will track proof-checking latency, numerical accuracy against exact references, and runtime overhead vs. BLAS/LAPACK. Planned CI will add contract verification, `f64` edge-case regressions, and exact-vs-`f64` differential tests once the Rattle toolchain stabilizes.

## Contributing and License

Design feedback and mathematical reviews are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the MIT License; see [LICENSE](LICENSE).
