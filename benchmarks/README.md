# Reference Exact LDL^T Benchmarks

Baseline benchmarks for the existing Python exact `Rational` (`fractions.Fraction`) reference solver ([reference/exact_ldlt.py](../reference/exact_ldlt.py)) and independent certificate checker ([reference/certificate.py](../reference/certificate.py)). These measurements establish a reproducible reference point for future native Rattle implementations; no Rattle, `f64`, or BLAS/LAPACK benchmarks exist yet.

## Running

From the repository root, using only the Python standard library:

```bash
python3 -m benchmarks.reference --size 16 --repeat 5
```

All numeric arguments require positive integers (`>= 1`):

- `--size` (default `16`): dense matrix dimension `n` (`n x n`).
- `--repeat` (default `5`): number of measured samples per phase.
- `--warmup` (default `1`): number of unrecorded warmup iterations run before measurement.

## Deterministic Workload (`planted_positive_ldlt_v1`)

To stay deterministic across Python versions and directly reproducible in future native Rattle code without RNG coupling, `build_workload(n)` constructs a dense exact SPD system $A x = b$ from closed-form exact `Fraction` factors:

- Unit lower-triangular $L$ with strictly positive subdiagonal entries:
  - $L_{i,i} = 1$, $L_{i,j} = 0$ for $j > i$
  - $L_{i,j} = \dfrac{1 + ((3i + 5j) \bmod 7)}{2 + ((i + 2j) \bmod 5)}$ for $j < i$
- Strictly positive diagonal factor $D_k = \dfrac{2k + 3}{k + 2}$ (lowest terms for all $k \ge 0$).
- Known nontrivial rational solution $x_i = (-1)^i \dfrac{2i + 3}{i + 2}$ (nonzero, alternating signs, non-integer rationals).
- Matrix $A = L \operatorname{diag}(D) L^T$ (100% dense exact SPD: all $n^2$ entries are strictly positive) and right-hand side $b = A x$.

Because $LDL^T$ of an SPD matrix is unique, the planted $(L, D, x)$ is the exact expected output.

## Methodology

1. **Generation excluded:** `build_workload(n)` runs once before warmup and is excluded from all timings.
2. **Warmup:** `--warmup` full solve + validation + certificate-check iterations execute before measurement and their timings are discarded.
3. **Separate timings:** `solve_spd_exact(A, b)` and `check_certificate(A, b, L, D, x)` are timed independently with `time.perf_counter_ns()`.
4. **Validation before acceptance:** Each sample is accepted only after confirming `solve_spd_exact` returns `LdltSolve` matching `(expected_L, expected_D, expected_x)` (checked outside both timed intervals) and `check_certificate` accepts `(A, b, L, D, x)`.
5. **Output:** Prints a single JSON object with top-level keys `benchmark`, `environment` (`python_version`, `python_implementation`, `system`, `machine` — no private hostname, username, or local paths), `workload` (`name`, `size`, `construction`, `exact_scalar`, `matrix_shape`, `rhs_shape`, `nonzero_entries`), `parameters` (`repeat`, `warmup`, `clock`, `generation_excluded`), `validation` (`expected_answer_checked`, `certificate_checked`, `samples_accepted`), and `timings` (`model` and `checker`, each with `samples_ns` and `median_ns`, warmups excluded).

## Limits

- **Reference-only performance:** The Python reference model is written for clarity rather than speed and uses arbitrary-precision `fractions.Fraction` objects in pure Python loops.
- **Bounded coefficient growth:** Because $A$ is built from small-denominator planted factors $(L, D)$, exact rational denominators stay controlled during elimination. Unstructured exact rational matrices can exhibit much larger intermediate bit-length growth.
- **Checker cost:** `check_certificate` multiplies $L \operatorname{diag}(D) L^T$ directly in $O(n^3)$ exact operations, which typically takes longer than the $LDL^T$ solve itself.
- **Measurement noise and portability:** Wall-clock timings (`time.perf_counter_ns`) include OS scheduling and interpreter/GC jitter. No timing thresholds are enforced in tests, and raw numbers are only meaningful when comparing runs on the same machine and environment.
- **Tested, not proven:** Acceptance checks validate concrete runs against the contract; they are not formal proofs.
