# Draft Contract Proposal: Dense Linear Solvers

> **Status:** Draft specification for human review. Pseudocode below is illustrative and non-runnable. Only section 3 has an executable model, in Python.

> **Rattle review note:** Per the [Rattle Guide](https://github.com/anthropics/rattle/blob/main/rattle/docs/GUIDE.md), `requires` states proof obligations discharged by the caller, `ensures` states guarantees established on return, and mathematical definitions are expected to live as AnTT definitions under `specs/`. The contract notation in this document is conceptual and not real Rattle syntax.

This document proposes a minimal, rigorous contract style for dense linear algebra kernels in `rattle-linalg`, starting with triangular solves and symmetric positive definite (SPD) factorization. The core design principle is to separate **exact algebraic contracts** from **IEEE 754 floating-point contracts** while keeping failure modes total and explicit.

## 1. Conventions and Notation

- **Indexing:** Dimensions $m, n \ge 0$ are non-negative integers. When $n = 0$, empty sums equal $0$ and empty products equal $1$.
- **Scalar domains:**
  - `Rational`: Exact rational numbers $\mathbb{Q}$. Arithmetic is exact; division requires a nonzero divisor.
  - `f64`: IEEE 754 binary64 under round-to-nearest-even, with unit roundoff $u = 2^{-53}$ and smallest positive normal $2^{-1022}$.
- **Floating-point rounding factor:** For integer $k \ge 1$ with $ku < 1$, define
  $$\gamma_k = \frac{ku}{1 - ku}.$$
- **Elementwise order:** For matrices $X, Y \in \mathbb{R}^{m \times n}$, $|X|$ denotes the matrix with entries $|X_{ij}|$, and $X \le Y$ means $X_{ij} \le Y_{ij}$ for all $i, j$.
- **Symmetry policy:** Contracts below require full symmetry $A_{ij} = A_{ji}$ for all $i, j$ on `Matrix` inputs, rather than silently ignoring one triangle. A separate `LowerSymmetricView` type is reserved for callers that want half-storage semantics.

## 2. Exact Triangular Solve (`Rational`)

Solves $Lx = b$ where $L \in \mathbb{Q}^{n \times n}$ is lower triangular.

- **Preconditions:**
  1. `is_lower_triangular(L)`: $L_{ij} = 0$ for all $i < j$.
- **Result type:** `Result<Vector<Rational, n>, TriError>` where `TriError = { ZeroDiagonal(index) }`.
- **Postconditions:**
  1. If `Ok(x)`:
     - $L_{ii} \neq 0$ for all $0 \le i < n$.
     - $L x = b$ holds exactly in $\mathbb{Q}^n$.
     - $x$ is the unique solution to $L x = b$.
  2. If `Err(ZeroDiagonal(k))`:
     - $0 \le k < n$, $L_{kk} = 0$, and $L_{ii} \neq 0$ for all $0 \le i < k$ (first zero pivot).
- **Empty case ($n = 0$):** Always returns `Ok([])`.

## 3. Exact SPD Solve via $LDL^T$ (`Rational`)

Over $\mathbb{Q}$, standard Cholesky $LL^T$ is not closed because diagonal entries require square roots. Exact SPD solving therefore uses unit lower-triangular $L$ and positive diagonal $D$ such that $A = L D L^T$.

- **Preconditions:**
  1. `is_symmetric(A)`: $A_{ij} = A_{ji}$ for all $0 \le i, j < n$.
- **Result type:** `Result<LdltSolve<Rational, n>, SpdError>` where `SpdError = { NonPositiveDefinite(index) }`.
- **Postconditions:**
  1. If `Ok({ L, D, x })`:
     - `is_unit_lower_triangular(L)`: $L_{ii} = 1$ and $L_{ij} = 0$ for $i < j$.
     - $D_i > 0$ for all $0 \le i < n$.
     - $L \, \mathrm{diag}(D) \, L^T = A$ holds exactly in $\mathbb{Q}^{n \times n}$.
     - $A x = b$ holds exactly in $\mathbb{Q}^n$.
  2. If `Err(NonPositiveDefinite(k))`:
     - $0 \le k < n$ is the smallest index whose Schur complement pivot satisfies $D_k \le 0$, witnessing that $A$ is not SPD.
- **Empty case ($n = 0$):** Always returns `Ok({ L: (), D: [], x: [] })`.

### Executable Reference Model

[reference/exact_ldlt.py](../reference/exact_ldlt.py) models this section in Python; it is tested, not proven.

- **Results:** `Ok` is an `LdltSolve(L, D, x)` value and `Err` is a `NonPositiveDefinite(index)` value, with indices starting at 0.
- **Caller obligations:** Dimensions and symmetry are checked at run time. Violations raise `ValueError` and are never reported as `SpdError`. Entries other than `int` or `Fraction` raise `TypeError`; floats are refused because they may already have been rounded. Matrices, rows, and vectors must be plain `list` or `tuple` objects; subclasses (including named tuples) also raise `TypeError`, because they can iterate and index differently.
- **Certificate:** [reference/certificate.py](../reference/certificate.py) checks all four `Ok` postconditions by multiplication alone and raises `CertificateError` on any malformed or false witness, including `list` or `tuple` subclasses. It does not cover `Err` results; the tests compare those indices with the first nonpositive leading principal minor (Sylvester's criterion).

## 4. Floating-Point Cholesky Factorization and Solve (`f64`)

Solves $Ax = b$ for $A \in \text{f64}^{n \times n}$ and $b \in \text{f64}^n$ via Cholesky factorization $A \approx \hat{L}\hat{L}^T$, forward substitution $\hat{L}\hat{y} \approx b$, and back substitution $\hat{L}^T \hat{x} \approx \hat{y}$.

- **Preconditions:**
  1. `all_finite(A)` and `all_finite(b)`: no entry is `NaN`, `+Inf`, or `-Inf`.
  2. `is_symmetric(A)`: $A_{ij} = A_{ji}$ for all $0 \le i, j < n$ (well-defined because `all_finite(A)` excludes `NaN`).
  3. Dimension bound: $(3n + 1) u < 1$ (trivially satisfied for all practical matrix sizes in `f64`).
- **Result type:** `Result<CholeskySolve<n>, NumError>` where `NumError` distinguishes:
  - `NonPositiveDefinite(index)` (a computed pivot $s_k \le 0$ during factorization),
  - `OverflowOrUnderflow` (any intermediate value overflows to infinity or enters the subnormal range where pure relative-error bounds fail).
- **Postcondition proof targets (conditional on standard unblocked Cholesky factorization and forward/back substitution assumptions, under round-to-nearest-even with no overflow or subnormal underflow):**
  1. If `Ok({ L, x })`:
     - `all_finite(L)` and `all_finite(x)`.
     - `is_lower_triangular(L)` and $L_{ii} > 0$ for all $0 \le i < n$.
     - **Factorization backward-error target:** There exists $\Delta A_1 \in \mathbb{R}^{n \times n}$ such that
       $$L L^T = A + \Delta A_1, \quad |\Delta A_1| \le \gamma_{n+1} |L| |L^T|.$$
     - **Combined solve backward-error target:** There exists $\Delta A \in \mathbb{R}^{n \times n}$ such that
       $$(A + \Delta A) x = b, \quad |\Delta A| \le \gamma_{3n+1} |L| |L^T|.$$
  2. If `Err(NonPositiveDefinite(k))`:
     - Does **not** claim $A$ is mathematically non-SPD in $\mathbb{R}^{n \times n}$, because rounding can push a tiny positive Schur complement below zero on severely ill-conditioned inputs. Instead, it certifies that floating-point Cholesky broke down at step $k$.
- **Empty case ($n = 0$):** Always returns `Ok({ L: (), x: [] })`.

## 5. Open Design Questions for Review

1. **Subnormal handling:** Should the default `f64` contract reject subnormal intermediates via `OverflowOrUnderflow`, or include an additive underflow term $\eta = 2^{-1075}$ in the backward-error bound?
2. **Symmetry checking cost:** Should `is_symmetric(A)` be a static refinement on a `SymmetricMatrix` wrapper (avoiding repeated $O(n^2)$ runtime checks) while raw `Matrix` inputs expose a checked constructor?
3. **Residual certificates:** Should floating-point solvers optionally return an a posteriori residual norm $\|Ax - b\|_\infty$ computed in extended precision or with explicit rounding bounds?
