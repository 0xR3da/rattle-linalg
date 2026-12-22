"""Independent checker for the `Ok` postconditions in docs/contracts.md, section 3.

It imports nothing from the solver and never factorizes or solves: it only
multiplies the witness out, so it can judge (L, D, x) from any implementation.
"""

from fractions import Fraction


class CertificateError(ValueError):
    """The witness is malformed or violates a postcondition."""


def _require(condition, message):
    if not condition:
        raise CertificateError(message)


def _check_vector(name, values, n):
    # Exact types: a subclass could iterate and index differently.
    _require(
        type(values) in (list, tuple)
        and len(values) == n
        and all(type(value) in (int, Fraction) for value in values),
        f"{name} must be a plain list or tuple of {n} int/Fraction entries",
    )


def _check_square(name, rows, n):
    _require(
        type(rows) in (list, tuple) and len(rows) == n,
        f"{name} must be a plain list or tuple of {n} rows",
    )
    for i, row in enumerate(rows):
        _check_vector(f"{name} must be square: row {i}", row, n)


def check_certificate(A, b, L, D, x):
    """Return None if (L, D, x) certifies A x == b, else raise CertificateError.

    Acceptance implies A is symmetric positive definite, because then
    A == L diag(D) L^T with L invertible and D positive.
    """
    _require(type(A) in (list, tuple), "A must be a plain list or tuple of rows")
    n = len(A)
    _check_square("A", A, n)
    _check_vector("b", b, n)
    _check_square("L", L, n)
    _check_vector("D", D, n)
    _check_vector("x", x, n)

    for i in range(n):
        _require(D[i] > 0, f"D[{i}] is not positive")
        for j in range(i, n):
            _require(L[i][j] == (i == j), f"L is not unit lower triangular at ({i}, {j})")
    for i in range(n):
        for j in range(n):
            entry = sum(L[i][k] * D[k] * L[j][k] for k in range(n))
            _require(entry == A[i][j], f"L diag(D) L^T does not reconstruct A at ({i}, {j})")
        residual = sum(A[i][j] * x[j] for j in range(n)) - b[i]
        _require(residual == 0, f"residual A x - b is {residual} at row {i}")
