"""Run from the repository root: python3 -m examples.exact_spd"""

from fractions import Fraction

from reference.certificate import check_certificate
from reference.exact_ldlt import LdltSolve, solve_spd_exact


def show(title, A, b):
    print(title)
    result = solve_spd_exact(A, b)
    if isinstance(result, LdltSolve):
        check_certificate(A, b, *result)  # raises if any postcondition fails
        rows = ", ".join(f"[{', '.join(map(str, row))}]" for row in result.L)
        print(f"  L = [{rows}]")
        print(f"  D = [{', '.join(map(str, result.D))}]")
        print(f"  x = [{', '.join(map(str, result.x))}]")
        print("  certificate accepted")
    else:
        print(f"  {result}")


def main():
    show("README example", [[4, 2], [2, 10]], [8, 22])

    tiny = Fraction(1, 2**54)
    show("Exact input, 1 + 2^-54", [[1, 1], [1, 1 + tiny]], [2, 2 + tiny])

    # Only the input is rounded to binary64 here; the solve itself stays exact.
    a11, b1 = Fraction(1.0 + 2.0**-54), Fraction(2.0 + 2.0**-54)
    show("Same input rounded to binary64 first", [[1, 1], [1, a11]], [2, b1])


if __name__ == "__main__":
    main()
