"""Exact u8 -> u32 dot product and square matrix-vector product.

Models docs/contracts.md, section 5, as an oracle for a future Rattle kernel.
Python integers do not wrap, so results are exact. Tested, not proven.
"""

U8_MAX = 2**8 - 1
U32_MAX = 2**32 - 1

# Largest length for which every u8 dot product fits in u32.
MAX_LEN = U32_MAX // (U8_MAX * U8_MAX)


def _check_u8_vector(name, values):
    if type(values) not in (list, tuple):
        raise TypeError(f"{name} must be a plain list or tuple")
    if len(values) > MAX_LEN:
        raise ValueError(f"{name} is longer than {MAX_LEN}")
    for i, value in enumerate(values):
        if type(value) is not int:
            raise TypeError(f"{name}[{i}] must be an int")
        if not 0 <= value <= U8_MAX:
            raise ValueError(f"{name}[{i}] is not a u8 value")


def exact_dot(a, b):
    """Return the sum of a[i] * b[i]; it always fits in u32."""
    _check_u8_vector("a", a)
    _check_u8_vector("b", b)
    if len(a) != len(b):
        raise ValueError("a and b must have the same length")
    return sum(a[i] * b[i] for i in range(len(a)))


def exact_matvec(A, x):
    """Return A x for square A given as rows: entry i is exact_dot(A[i], x)."""
    if type(A) not in (list, tuple):
        raise TypeError("A must be a plain list or tuple of rows")
    _check_u8_vector("x", x)
    if len(A) != len(x):
        raise ValueError("A must be square and match x")
    return tuple(exact_dot(row, x) for row in A)
