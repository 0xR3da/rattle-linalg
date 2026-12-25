![rattle-linalg](assets/social-preview.png)

# rattle-linalg

Verified linear algebra in [Rattle](https://github.com/anthropics/rattle), starting with exact `u8`-to-`u32` widening kernels in [native/dense/src/lib.rt](native/dense/src/lib.rt): bounded slice dot products (`dot_slice`, `dot_bounded`, up to `MAX_DOT_LEN = 66051`) and a fixed 2 by 2 matrix-vector product (`matvec`).

```rattle
/// Checked exact dot product over the natural numbers for slices of any length.
/// Returns `Some(specs.dot a b)` when lengths match and are at most `MAX_DOT_LEN`, else `None`.
#[total]
pub fn dot_slice(a: &[u8], b: &[u8]) -> Option<u32>
    ensures {
        elim result [
          | Some total ↦ (length a.now ≡ length b.now) × (length a.now ≤ 66051) × (total ≡ specs.dot a.now b.now)
          | None ↦ ¬ ((length a.now ≡ length b.now) × (length a.now ≤ 66051))
        ]
    }
{
    let len = a.len();
    if len != b.len() {
        return None;
    }
    if len > MAX_DOT_LEN {
        return None;
    }
    Some(dot_bounded(a, b))
}
```

Practical slice examples (from [native/dense/src/tests.rt](native/dense/src/tests.rt)):

```rattle
assert!(dot_slice(&[], &[]) == Some(0));
assert!(dot_slice(&[255, 2, 1], &[255, 255, 1]) == Some(65536));
assert!(dot_bounded(&[1, 2, 3, 4], &[5, 6, 7, 8]) == 70);
assert!(dot_slice(&[1, 2], &[1]) == None);

let full: [u8; MAX_DOT_LEN] = [255; MAX_DOT_LEN];
assert!(dot_slice(&full, &full) == Some(4294966275));
let too_long: [u8; 66052] = [0; 66052];
assert!(dot_slice(&too_long, &too_long) == None);
```

- **Exact bounds:** `MAX_DOT_LEN = 66051` (`floor((2^32 - 1) / (255 * 255))`). At length `66051`, the worst-case dot product is `66051 * 65025 = 4294966275 <= 4294967295 = 2^32 - 1`; at length `66052`, the worst-case dot product is `4295031300 > 2^32 - 1`. The length check is independent of values, so length `66052` returns `None` even for all-zero slices.
- **Mismatch and precondition cases:** `dot_slice` returns `None` whenever slice lengths differ (for example `&[]` vs `&[1]`, `&[1, 2]` vs `&[1]`, or length `66051` vs `66052`) or exceed `66051`. `dot_bounded` returns `u32` directly when the caller proves `(length a.now ≡ length b.now) × (length a.now ≤ 66051)`.
- **Fixed 2 by 2 `matvec`:** `matvec([[255, 73], [255, 72]], [255, 7])` is `[65536, 65529]`, whose first entry would wrap to 0 in a `u16`. `matvec` is fixed to 2 by 2 arrays; there is no slice or generic matrix-vector product.

**What is proved:** `widening_mul`, 2D `dot`, 2D `matvec`, and `dot_slice` terminate without overflow or panic on every input, and `dot_bounded` does the same whenever its caller discharges matching lengths at most `66051`. `widening_mul`, `dot`, `matvec`, and `dot_bounded` return the exact natural-number result; `dot_slice` returns `Some(specs.dot a b)` when lengths match and are at most `66051`, and `None` otherwise. Rattle proved `//dense:dense` and passed `//dense:dense_test` in [a CI job](https://github.com/0xR3da/rattle-graph/actions/runs/51854750086/job/160315637317) at commit [`79059e0`](https://github.com/0xR3da/rattle-linalg/commit/79059e0) with upstream Rattle pinned to `3237c14`.

**What is not proved:** any matrix-vector product beyond fixed 2 by 2, dot products over length `66051`, the Python models, any `Rational` or floating-point code, and the Rattle compiler itself. No `f64` solver or upstream release of this repository exists yet (see [Installation](#installation) for the unofficial Bazel mirror of `dense`, which is still 2D only). [docs/native-dense.md](docs/native-dense.md) has the evidence and its limits.

This is an independent community project by `0xR3da`, not affiliated with Anthropic, developed alongside sibling repository [rattle-graph](https://github.com/0xR3da/rattle-graph).

## Checking the Native Crate

With an official Rattle clone at the pinned commit (`3237c14`), its bootstrapped compiler, and an x86-64 Linux machine with AVX2, run:

```bash
native/check.sh /path/to/rattle-clone
```

It builds `//dense:dense` with its proofs and runs `//dense:dense_test`. The CI job above is in `rattle-graph` because both repositories use the compiler cached there, which [an earlier run](https://github.com/0xR3da/rattle-graph/actions/runs/50955927716) bootstrapped from source. The job checks out this repository and runs the same script.

## Installation

The native `dense` crate is available via the unofficial [Rattle on Legs](https://rattle.onle.gs) Bazel registry mirror maintained by @papaonlegs; this is a third-party mirror, not an upstream release of `rattle-linalg`. It packages commit [`c109fdf`](https://github.com/0xR3da/rattle-linalg/commit/c109fdf) with a license and version (`0.0.0-20261222`) overlay (`native/` is unchanged from the proved [`5eff172`](https://github.com/0xR3da/rattle-linalg/commit/5eff172)). **This mirror version is still 2D only** and does not include `MAX_DOT_LEN`, `dot_bounded`, or `dot_slice` from [`79059e0`](https://github.com/0xR3da/rattle-linalg/commit/79059e0).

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

A verified [consumer example](https://github.com/0xR3da/rattle-graph/tree/36d8cfb/ci/consumer) passed in [this CI run](https://github.com/0xR3da/rattle-graph/actions/runs/51853531629). The package covers only the proved 2 by 2 `u8`-to-`u32` `dense` crate (`widening_mul`, `dot`, `matvec`), not the slice dot functions (`dot_bounded`, `dot_slice`), other dimensions, `Rational`, `f64`, or the Python models; as [docs/native-dense.md](docs/native-dense.md) notes, relying on its contracts still depends on verifying the consuming program.

## Why Separate Exact and Floating-Point Contracts

Consider $A = \begin{pmatrix} 1 & 1 \\ 1 & 1 + 2^{-54} \end{pmatrix}$ with $b = \begin{pmatrix} 2 \\ 2 + 2^{-54} \end{pmatrix}$. Over exact `Rational`, $\det(A) = 2^{-54} > 0$, so square-root-free $LDL^T$ solves $Ax = b$ exactly with $x = (1, 1)^T$. In IEEE 754 `f64` ($\mathrm{ulp}(1.0) = 2^{-52}$), $1.0 + 2^{-54}$ rounds to $1.0$ before factorization begins, turning a symmetric positive definite (SPD) matrix singular. Because exact fields and finite-precision arithmetic obey different laws, `rattle-linalg` separates exact algebraic identities (`Rational`) from backward-error proof targets (`f64`, unit roundoff $u = 2^{-53}$). See [examples/edge-cases.md](examples/edge-cases.md) for boundary cases under review.

## Python Reference Models (Tested, Not Proven)

[reference/exact_ldlt.py](reference/exact_ldlt.py) implements the exact $LDL^T$ contract with Python's standard `fractions` module, as an oracle to compare future Rattle code against. [reference/certificate.py](reference/certificate.py) shares no code with it and checks a witness $(L, D, x)$ from any implementation: unit lower-triangular $L$, positive $D$, exact $LDL^T = A$, and exact $Ax = b$. From the repository root, with a recent Python 3 (developed on 3.14) and nothing to install:

```bash
python3 -m examples.exact_spd
python3 -m unittest discover -s tests
```

The [example](examples/exact_spd.py) solves the exact `Rational` system from the pseudocode below and the $2^{-54}$ system above, then shows the latter failing once its input is rounded to `f64`. The models are tested, not proven, and are written for clarity rather than speed.

[reference/exact_widening.py](reference/exact_widening.py) models the widening dot and matrix-vector product ([contract](docs/contracts.md), section 5). Its [fixtures](tests/fixtures/widening_matvec.json) run with the same test command: the native crate's `matvec` tests match the 2D fixtures, and its `dot_slice` tests also cover every 3D fixture row dot product alongside varied lengths, mismatches, and the `66051`/`66052` length boundary.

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

- **Phase 0 (Current):** Finalize contracts, error taxonomies, and edge cases in `docs/` and `examples/`. The exact SPD and widening dot/matrix-vector contracts have executable Python reference models, and the second has a machine-checked Rattle crate for bounded slice dot products (up to length `66051`) and 2 by 2 `matvec`.
- **Phase 1:** Dimension-indexed dense types, views, and exact `Rational` triangular, `LDL^T`, and `LU` solvers.
- **Phase 2:** `f64` Cholesky, pivoted `LU`, Householder `QR`, and scaled norms with backward-error proof targets.
- **Phase 3:** Iterative solvers (CG, GMRES) and sparse kernels aligned with [rattle-graph](https://github.com/0xR3da/rattle-graph).

## Benchmarks and CI

A reproducible baseline benchmark for the Python exact reference model lives in [benchmarks/reference.py](benchmarks/reference.py) (see [benchmarks/README.md](benchmarks/README.md) for methodology and limits). Regular [CI](.github/workflows/tests.yml) runs only the Python tests and example (no Rattle compiler); native checks run separately against a pinned Rattle commit (`3237c14`) via [native/check.sh](native/check.sh), and proved `//dense:dense` and passed `//dense:dense_test` in [this job](https://github.com/0xR3da/rattle-graph/actions/runs/51854750086/job/160315637317) at commit [`79059e0`](https://github.com/0xR3da/rattle-linalg/commit/79059e0). Clone to review or run them:

```bash
git clone https://github.com/0xR3da/rattle-linalg.git
cd rattle-linalg
python3 -m benchmarks.reference --size 16 --repeat 5
```

Future native Rattle benchmarks will track proof-checking latency, numerical accuracy against exact references, and runtime overhead vs. BLAS/LAPACK. Planned CI will add contract verification, `f64` edge-case regressions, and exact-vs-`f64` differential tests once the Rattle toolchain stabilizes.

## Contributing and License

Design feedback and mathematical reviews are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the MIT License; see [LICENSE](LICENSE).
