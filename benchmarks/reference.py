"""Reproducible baseline benchmark for the Python exact LDL^T reference solver.

Run from the repository root: python3 -m benchmarks.reference --size 16 --repeat 5
"""

import argparse
import json
import platform
import statistics
import time
from fractions import Fraction
from typing import NamedTuple

from reference.certificate import check_certificate
from reference.exact_ldlt import LdltSolve, solve_spd_exact


class Workload(NamedTuple):
    name: str
    construction: str
    size: int
    A: tuple[tuple[Fraction, ...], ...]
    b: tuple[Fraction, ...]
    expected_L: tuple[tuple[Fraction, ...], ...]
    expected_D: tuple[Fraction, ...]
    expected_x: tuple[Fraction, ...]
    nonzero_entries: int


def _positive_int(name: str, value: int) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < 1:
        raise ValueError(f"{name} must be >= 1, got {value}")
    return value


def _positive_int_arg(text: str) -> int:
    try:
        return _positive_int("value", int(text))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def build_workload(size: int) -> Workload:
    """Build deterministic dense exact SPD A x = b with known positive (L, D) and x."""
    n = _positive_int("size", size)
    L = tuple(
        tuple(
            Fraction(1 + ((3 * i + 5 * j) % 7), 2 + ((i + 2 * j) % 5)) if j < i else Fraction(i == j)
            for j in range(n)
        )
        for i in range(n)
    )
    D = tuple(Fraction(2 * k + 3, k + 2) for k in range(n))
    x = tuple(Fraction((1 if i % 2 == 0 else -1) * (2 * i + 3), i + 2) for i in range(n))
    A = tuple(
        tuple(sum((L[i][k] * D[k] * L[j][k] for k in range(min(i, j) + 1)), Fraction(0)) for j in range(n))
        for i in range(n)
    )
    b = tuple(sum((A[i][j] * x[j] for j in range(n)), Fraction(0)) for i in range(n))
    nnz = sum(entry != 0 for row in A for entry in row)
    return Workload("dense_spd_exact_ldlt", "planted_positive_ldlt_v1", n, A, b, L, D, x, nnz)


def run_benchmark(
    size: int = 16, repeat: int = 5, warmup: int = 1, *,
    solver=solve_spd_exact, checker=check_certificate, clock=time.perf_counter_ns,
) -> dict:
    """Benchmark the exact reference solver and independent checker separately."""
    n, repeats, warmups = _positive_int("size", size), _positive_int("repeat", repeat), _positive_int("warmup", warmup)
    workload = build_workload(n)  # Excluded from all timed regions.
    expected = LdltSolve(workload.expected_L, workload.expected_D, workload.expected_x)

    def run_once() -> tuple[int, int]:
        t0 = clock()
        result = solver(workload.A, workload.b)
        model_ns = clock() - t0
        if not isinstance(result, LdltSolve) or result != expected:
            raise RuntimeError(f"solver output mismatch: got {result!r}")
        t1 = clock()
        checker(workload.A, workload.b, result.L, result.D, result.x)
        return model_ns, clock() - t1

    for _ in range(warmups):
        run_once()
    samples = [run_once() for _ in range(repeats)]
    model_ns = [m for m, _ in samples]
    checker_ns = [c for _, c in samples]

    return {
        "benchmark": "reference_exact_ldlt",
        "environment": {
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "system": platform.system(),
            "machine": platform.machine(),
        },
        "workload": {
            "name": workload.name,
            "size": workload.size,
            "construction": workload.construction,
            "exact_scalar": "fractions.Fraction",
            "matrix_shape": [workload.size, workload.size],
            "rhs_shape": [workload.size],
            "nonzero_entries": workload.nonzero_entries,
        },
        "parameters": {
            "repeat": repeats, "warmup": warmups,
            "clock": "time.perf_counter_ns", "generation_excluded": True,
        },
        "validation": {
            "expected_answer_checked": True, "certificate_checked": True,
            "samples_accepted": len(samples),
        },
        "timings": {
            "model": {"samples_ns": model_ns, "median_ns": statistics.median(model_ns)},
            "checker": {"samples_ns": checker_ns, "median_ns": statistics.median(checker_ns)},
        },
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m benchmarks.reference")
    parser.add_argument("--size", type=_positive_int_arg, default=16)
    parser.add_argument("--repeat", type=_positive_int_arg, default=5)
    parser.add_argument("--warmup", type=_positive_int_arg, default=1)
    args = parser.parse_args(argv)
    print(json.dumps(run_benchmark(args.size, args.repeat, args.warmup), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
