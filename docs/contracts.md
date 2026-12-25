# Draft Contract Proposal: Dense Linear Solvers

> **Status:** Draft specification for human review. Pseudocode below is illustrative and non-runnable. Sections 3 and 5 have executable models in Python, and section 5 also has a Rattle crate (`native/dense`), machine-checked for bounded slice dot products (up to length `66051`) and fixed 2 by 2 `matvec`. General-dimension `matvec` and every other section are unproved.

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

## 5. Exact Widening Dot and Matrix-Vector Product (`u8` to `u32`)

This is the contract for the first native Rattle kernel, [`native/dense`](../native/dense). **Rattle has machine-checked totality and exact postconditions for bounded slice dot products (`dot_bounded`, `dot_slice`, up to `MAX_DOT_LEN = 66051`) and fixed 2D `widening_mul`, `dot`, and `matvec`**, proving `//dense:dense` and passing `//dense:dense_test` at commit [`79059e0`](https://github.com/0xR3da/rattle-linalg/commit/79059e0) in [this CI job](https://github.com/0xR3da/rattle-graph/actions/runs/51854750086/job/160315637317) (pinned to Rattle `3237c14`). See [native-dense.md](native-dense.md) for the evidence and its limits. Slice or general-dimension `matvec` is not implemented or proved in Rattle.

Let $a, b \in \text{u8}^n$, $A \in \text{u8}^{n \times n}$, and $x \in \text{u8}^n$.

- **Preconditions:**
  - Statically bounded forms (`dot_bounded`, fixed-size `dot`, and fixed 2D `matvec`): matching dimensions and $n \le 66051$. For fixed $n = 2$ or $n = 3$ there is nothing for the caller to prove; for slices (`dot_bounded`), the caller must prove `(length a.now ≡ length b.now) × (length a.now ≤ 66051)`.
  - Checked slice form (`dot_slice`): no caller precondition.
- **Result type:** `u32` for `dot` and `dot_bounded`, `Option<u32>` for `dot_slice`, and `Vector<u32, n>` for matrix-vector product.
- **Postconditions:**
  1. For `dot` and `dot_bounded`: $\mathrm{dot}(a, b) = \sum_{i<n} a_i b_i$ over the integers, not modulo $2^{32}$.
  2. For `dot_slice(a, b)`:
     - `Some(total)` if and only if $|a| = |b|$ and $|a| \le 66051$, with `total` $= \sum_{i<|a|} a_i b_i$ over the integers (for example, `dot_slice(&[255, 2, 1], &[255, 255, 1]) == Some(65536)`).
     - `None` if and only if $|a| \neq |b|$ or $|a| > 66051$ (for example, `dot_slice(&[1, 2], &[1]) == None`, or two `u8` slices of length `66052` filled with `0` returning `None`).
  3. For `matvec`: $\mathrm{matvec}(A, x)_i = \mathrm{dot}(A_{i,\cdot}, x)$ for all $0 \le i < n$ (implemented and proved in Rattle only for $n = 2$).
- **Why it cannot overflow:** Each product is at most $255^2 = 65025$ and all terms are nonnegative, so every partial sum is at most $65025n$. This is $130050$ for $n = 2$ and $195075$ for $n = 3$. Both exceed the `u16` maximum $65535$, so operands must be widened before multiplying and sums must be kept in `u32`. The general bound is `MAX_DOT_LEN` $= \lfloor (2^{32} - 1) / 65025 \rfloor = 66051$: at $n = 66051$, $66051 \times 65025 = 4294966275 \le 4294967295 = 2^{32} - 1$, whereas at $n = 66052$, $66052 \times 65025 = 4295031300 > 2^{32} - 1$. The checked slice bound is on length alone, so slices longer than `66051` return `None` regardless of entry values.
- **Empty case ($n = 0$):** `dot_bounded(&[], &[])` is `0`, `dot_slice(&[], &[])` is `Some(0)`, and the matrix-vector product is empty.

[reference/exact_widening.py](../reference/exact_widening.py) models this section in Python; it is tested, not proven. Invalid shapes or out-of-range entries raise `ValueError`, and entries other than `int` raise `TypeError`. [tests/fixtures/widening_matvec.json](../tests/fixtures/widening_matvec.json) holds hand-computed cases in dimensions 2 and 3. The native crate's `matvec` tests reproduce the 2D fixtures, and its `dot_slice`/`dot_bounded` tests cover empty slices, every 3D fixture row dot product, varied lengths (1D through 4D), length mismatches, and the tight `66051`/`66052` length boundary; the Python tests check that the fixtures expose `u8` products, `u16` sums, and transposed matrices, and compare every native assertion against the Python oracle.

## 6. Open Design Questions for Review

1. **Subnormal handling:** Should the default `f64` contract reject subnormal intermediates via `OverflowOrUnderflow`, or include an additive underflow term $\eta = 2^{-1075}$ in the backward-error bound?
2. **Symmetry checking cost:** Should `is_symmetric(A)` be a static refinement on a `SymmetricMatrix` wrapper (avoiding repeated $O(n^2)$ runtime checks) while raw `Matrix` inputs expose a checked constructor?
3. **Residual certificates:** Should floating-point solvers optionally return an a posteriori residual norm $\|Ax - b\|_\infty$ computed in extended precision or with explicit rounding bounds?
