"""Exact rational LDL^T solve: executable model of docs/contracts.md, section 3.

This is a tested Python reference, not Rattle code and not a proof. Results can be
checked with `reference.certificate`, which shares no code with this module.
"""

from fractions import Fraction
from typing import NamedTuple


class LdltSolve(NamedTuple):
    """`Ok({ L, D, x })`: A == L diag(D) L^T and A x == b, exactly."""

    L: tuple[tuple[Fraction, ...], ...]
    D: tuple[Fraction, ...]
    x: tuple[Fraction, ...]


class NonPositiveDefinite(NamedTuple):
    """`Err(NonPositiveDefinite(index))`: the first pivot that is <= 0."""

    index: int


def _vector(name, values):
    # Exact type: a subclass could iterate and index differently.
    if type(values) not in (list, tuple):
        raise TypeError(f"{name} must be a plain list or tuple")
    for value in values:
        # Floats are refused, not converted: they may already have been rounded.
        if type(value) not in (int, Fraction):
            raise TypeError(f"{name} entries must be int or Fraction, got {type(value).__name__}")
    return [Fraction(value) for value in values]


def solve_spd_exact(A, b):
    """Return `LdltSolve`, or `NonPositiveDefinite` if symmetric A is not SPD.

    Violated preconditions raise instead: TypeError for anything but plain lists/tuples
    of int/Fraction, ValueError for mismatched dimensions or an asymmetric A.
    """
    if type(A) not in (list, tuple):
        raise TypeError("A must be a plain list or tuple of rows")
    A = [_vector("A row", row) for row in A]
    b = _vector("b", b)
    n = len(A)
    if any(len(row) != n for row in A):
        raise ValueError("A must be square")
    if len(b) != n:
        raise ValueError(f"b must have length {n}, got {len(b)}")
    if any(A[i][j] != A[j][i] for i in range(n) for j in range(i)):
        raise ValueError("A must be symmetric")

    L = [[Fraction(i == j) for j in range(n)] for i in range(n)]
    D = []
    for k in range(n):
        pivot = A[k][k] - sum(L[k][j] ** 2 * D[j] for j in range(k))
        if pivot <= 0:
            return NonPositiveDefinite(k)
        D.append(pivot)
        for i in range(k + 1, n):
            L[i][k] = (A[i][k] - sum(L[i][j] * D[j] * L[k][j] for j in range(k))) / pivot

    # Solve L y = b, then L^T x = D^-1 y.
    y = []
    for i in range(n):
        y.append(b[i] - sum(L[i][j] * y[j] for j in range(i)))
    x = [y[i] / D[i] for i in range(n)]
    for i in reversed(range(n)):
        x[i] -= sum(L[j][i] * x[j] for j in range(i + 1, n))

    return LdltSolve(tuple(map(tuple, L)), tuple(D), tuple(x))
