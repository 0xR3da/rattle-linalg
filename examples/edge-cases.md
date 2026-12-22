# Review Edge Cases

This document collects concrete boundary cases for reviewing the contracts in [docs/contracts.md](../docs/contracts.md). Each case highlights a failure mode or subtle distinction between exact arithmetic (`Rational`) and IEEE 754 floating point (`f64`).

The exact (`Rational`) behavior in cases 1, 2, 3, and 7 is tested in [tests/test_exact_ldlt.py](../tests/test_exact_ldlt.py), and case 3 can be run with [exact_spd.py](exact_spd.py). No `f64` solver behavior is tested yet.

## 1. Empty Dimensions ($n = 0$)

- **Input:** $A \in \mathbb{F}^{0 \times 0}$, $b \in \mathbb{F}^0$.
- **Mathematical status:** Vacuously symmetric and positive definite (there is no nonzero $x \in \mathbb{F}^0$), with $\det(A) = 1$.
- **Expected contract behavior:** Both exact `LDL^T` and `f64` Cholesky return `Ok` with empty factors and empty solution $x = ()$.
- **Why it matters:** Generic block algorithms and loop invariants frequently fail at $n = 0$ if preconditions assume $n \ge 1$ or compute indices like $n - 1$ as unsigned integers.

## 2. Singular and Indefinite Symmetric Matrices

### 2a. Positive Semidefinite (Rank-Deficient)
$$A = \begin{pmatrix} 1 & 2 \\ 2 & 4 \end{pmatrix}, \quad \det(A) = 0.$$
- Step 0: pivot $d_0 = 1 > 0$, multiplier $L_{10} = 2$.
- Step 1: Schur complement $4 - 2^2 \cdot 1 = 0 \le 0$.
- **Expected behavior:** Both exact `LDL^T` and `f64` Cholesky return `Err(NonPositiveDefinite(1))`.

### 2b. Symmetric Indefinite
$$A = \begin{pmatrix} 1 & 2 \\ 2 & 3 \end{pmatrix}, \quad \det(A) = -1 < 0.$$
- Step 0: pivot $d_0 = 1 > 0$, multiplier $L_{10} = 2$.
- Step 1: Schur complement $3 - 4 = -1 < 0$.
- **Expected behavior:** Both exact `LDL^T` and `f64` Cholesky return `Err(NonPositiveDefinite(1))`.

## 3. Rounding Breakdown vs. Exact Positivity

Consider $\epsilon = 2^{-27}$, so $\epsilon^2 = 2^{-54}$:
$$A = \begin{pmatrix} 1 & 1 \\ 1 & 1 + 2^{-54} \end{pmatrix}, \quad b = \begin{pmatrix} 2 \\ 2 + 2^{-54} \end{pmatrix}.$$

- **Exact (`Rational`):** $\det(A) = 2^{-54} > 0$, so $A$ is strictly SPD. Exact `LDL^T` succeeds with $L = \begin{pmatrix} 1 & 0 \\ 1 & 1 \end{pmatrix}$, $D = \mathrm{diag}(1, 2^{-54})$, and exact solution $x = (1, 1)^T$.
- **Floating point (`f64`):** Because $\mathrm{ulp}(1.0) = 2^{-52}$ and $2^{-54} < \frac{1}{2}\mathrm{ulp}(1.0)$, the literal $1.0 + 2^{-54}$ rounds to $1.0$ before the solver is even called. The rounded input matrix is singular and triggers `Err(NonPositiveDefinite(1))`.
- **Contract takeaway:** An `f64` breakdown error certifies numerical breakdown of the floating-point algorithm, not mathematical non-positivity of the idealized real problem.

## 4. Exact-Input Ill-Conditioning in `f64`

Now take a perturbation that **is** exactly representable in `f64`, namely $\delta = 2^{-52}$:
$$A = \begin{pmatrix} 1 & 1 \\ 1 & 1 + 2^{-52} \end{pmatrix}.$$

- Every entry of $A$ is exact in `f64`, and $\det(A) = 2^{-52} > 0$.
- Its eigenvalues satisfy $\lambda_{\max} \approx 2$ and $\lambda_{\min} \approx 2^{-53}$, giving 2-norm condition number $\kappa_2(A) \approx 2^{54} \approx 1.8 \times 10^{16}$.
- **Contract takeaway:** Even with a small backward error $|\Delta A| \le \gamma_{3n+1} |L||L^T|$ (for $n = 2$, $\gamma_7 \approx 7.77 \times 10^{-16}$), the forward error $\|\hat{x} - x\| / \|x\|$ can still be $O(\kappa_2(A) u) = O(1)$. Floating-point solver postconditions must promise **backward stability**, never unconditional forward accuracy without a condition-number bound.

## 5. Non-Finite Inputs (`NaN`, `Inf`) and Symmetry Checks

$$A = \begin{pmatrix} 1.0 & \text{NaN} \\ \text{NaN} & 1.0 \end{pmatrix}.$$

- In IEEE 754, `NaN == NaN` evaluates to `false`, so a naive equality check catches `NaN` on off-diagonals only accidentally and does **not** catch `NaN` on the diagonal if a loop only checks $i > j$.
- Likewise, $A = \begin{pmatrix} +\infty & 0 \\ 0 & 1 \end{pmatrix}$ passes `A[i, j] == A[j, i]` and has positive diagonal entries, yet produces `Inf` or `NaN` during subtraction and division.
- **Contract takeaway:** `all_finite(A)` and `all_finite(b)` must be explicit preconditions checked across all entries (including diagonals).

## 6. Intermediate Overflow and Subnormal Underflow

### 6a. Scaling Overflow
$$A = \begin{pmatrix} 10^{200} & 0 \\ 0 & 10^{200} \end{pmatrix}.$$
- Every entry is finite in `f64` (since `f64::MAX` $\approx 1.7977 \times 10^{308}$), and $L = \mathrm{diag}(10^{100}, 10^{100})$ is also finite.
- However, a naive Frobenius norm $\sqrt{\sum A_{ij}^2}$ overflows to `+Inf` because $(10^{200})^2 = 10^{400} > 1.7977 \times 10^{308}$.
- **Contract takeaway:** Auxiliary norm and residual routines must use scaled algorithms (such as Blue's algorithm or max-entry scaling) rather than raw sums of squares.

### 6b. Subnormal Underflow
$$A = \begin{pmatrix} 9 & 0 \\ 0 & 9 \end{pmatrix}, \quad b = \begin{pmatrix} 2^{-1021} \\ 2^{-1021} \end{pmatrix}.$$
- Every nonzero input entry is normal in `f64` (the smallest positive normal is $2^{-1022}$), and $L = \mathrm{diag}(3, 3)$ is exact.
- During forward and back substitution, $y_i = 2^{-1021} / 3 = \frac{2}{3} \cdot 2^{-1022}$ and $x_i = \frac{2}{9} \cdot 2^{-1022}$ fall into the subnormal range and lose significand bits.
- Relative error bounds $|\mathrm{fl}(a \circ b) - (a \circ b)| \le u |a \circ b|$ no longer hold without an additive underflow term $\eta \le 2^{-1075}$ for multiplication, division, and square root.
- **Contract takeaway:** Floating-point backward-error contracts must either guard against subnormal intermediates or include the additive underflow constant explicitly.

## 7. Asymmetric Matrix Passed to an SPD Solver

$$A = \begin{pmatrix} 4 & 2 \\ 99 & 10 \end{pmatrix}.$$

- Traditional BLAS/LAPACK routines accept a `uplo` flag and silently ignore the unused triangle. Passing this matrix with `uplo = 'U'` reads the SPD matrix $\begin{pmatrix} 4 & 2 \\ 2 & 10 \end{pmatrix}$ ($\det = 36 > 0$) and solves it, whereas `uplo = 'L'` induces the indefinite matrix $\begin{pmatrix} 4 & 99 \\ 99 & 10 \end{pmatrix}$ ($\det = -9761 < 0$), causing Cholesky factorization to fail at step 1 ($10 - 99^2 / 4 = -2440.25 < 0$) rather than solving a system.
- **Contract takeaway:** `rattle-linalg` contracts require explicit symmetry on dense `Matrix` inputs and reserve half-triangle reads for a dedicated symmetric view type so silent triangle mismatch cannot occur.
