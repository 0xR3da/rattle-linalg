"""Tests for benchmarks/reference.py."""

import json
import platform
import socket
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path

from benchmarks.reference import build_workload, run_benchmark
from reference.certificate import CertificateError, check_certificate
from reference.exact_ldlt import LdltSolve, NonPositiveDefinite, solve_spd_exact

ROOT = Path(__file__).resolve().parent.parent


class BenchmarkTests(unittest.TestCase):
    def test_workload_deterministic_dense_spd_and_oracle(self):
        w = build_workload(6)
        self.assertEqual(w, build_workload(6))
        self.assertEqual((w.size, w.nonzero_entries, len(w.A), len(w.b)), (6, 36, 6, 6))

        for i in range(6):
            self.assertIs(type(w.expected_D[i]), Fraction)
            self.assertGreater(w.expected_D[i], 0)
            for j in range(6):
                self.assertIs(type(w.A[i][j]), Fraction)
                self.assertEqual(w.A[i][j], w.A[j][i])
                self.assertNotEqual(w.A[i][j], 0)
                entry = w.expected_L[i][j]
                self.assertIs(type(entry), Fraction)
                if j < i:
                    self.assertGreater(entry, 0)
                else:
                    self.assertEqual(entry, int(i == j))

        self.assertTrue(all(type(v) is Fraction and v != 0 for v in w.expected_x))
        self.assertTrue(any(v.denominator > 1 for v in w.expected_x))
        self.assertTrue(any(v < 0 for v in w.expected_x) and any(v > 0 for v in w.expected_x))
        check_certificate(w.A, w.b, w.expected_L, w.expected_D, w.expected_x)
        self.assertEqual(solve_spd_exact(w.A, w.b), LdltSolve(w.expected_L, w.expected_D, w.expected_x))

        w1 = build_workload(1)
        self.assertEqual((w1.size, w1.nonzero_entries), (1, 1))
        self.assertGreater(w1.expected_x[0].denominator, 1)
        check_certificate(w1.A, w1.b, w1.expected_L, w1.expected_D, w1.expected_x)

    def test_separate_timings_exclude_generation_and_warmup(self):
        events, now = [], [1000]

        def fake_solver(A, b):
            events.append("solve")
            now[0] += (50, 110, 130, 120)[events.count("solve") - 1]
            return solve_spd_exact(A, b)

        def fake_checker(A, b, L, D, x):
            events.append("check")
            now[0] += (70, 210, 250, 230)[events.count("check") - 1]
            return check_certificate(A, b, L, D, x)

        report = run_benchmark(4, 3, 1, solver=fake_solver, checker=fake_checker, clock=lambda: now[0])
        self.assertEqual(events, ["solve", "check"] * 4)
        self.assertEqual(report["timings"]["model"], {"samples_ns": [110, 130, 120], "median_ns": 120})
        self.assertEqual(report["timings"]["checker"], {"samples_ns": [210, 250, 230], "median_ns": 230})
        self.assertTrue(report["parameters"]["generation_excluded"])
        self.assertEqual(report["validation"]["samples_accepted"], 3)

    def test_rejects_bad_bounds_wrong_answer_and_checker_failure(self):
        for kwargs in (dict(size=0), dict(size=-2), dict(repeat=0), dict(warmup=0)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                run_benchmark(**kwargs)
        for kwargs in (dict(size=True), dict(repeat=False), dict(warmup=1.0)):
            with self.subTest(kwargs=kwargs), self.assertRaises(TypeError):
                run_benchmark(**kwargs)

        with self.assertRaises(RuntimeError):
            run_benchmark(3, 1, 1, solver=lambda A, b: NonPositiveDefinite(0))

        def wrong_answer(A, b):
            res = solve_spd_exact(A, b)
            return LdltSolve(res.L, res.D, (res.x[0] + 1, *res.x[1:]))

        with self.assertRaises(RuntimeError):
            run_benchmark(3, 1, 1, solver=wrong_answer)

        with self.assertRaises(CertificateError):
            run_benchmark(3, 1, 1, checker=lambda *_: (_ for _ in ()).throw(CertificateError("bad")))

    def test_schema_and_environment_exclude_private_hostname(self):
        report = run_benchmark(3, 2, 1)
        self.assertEqual(
            set(report.keys()),
            {"benchmark", "environment", "workload", "parameters", "validation", "timings"},
        )
        env = report["environment"]
        self.assertEqual(set(env.keys()), {"python_version", "python_implementation", "system", "machine"})
        self.assertEqual(env["python_version"], platform.python_version())
        self.assertEqual(env["system"], platform.system())
        self.assertEqual(env["machine"], platform.machine())
        self.assertEqual(set(report["timings"].keys()), {"model", "checker"})
        for phase in report["timings"].values():
            self.assertEqual(set(phase.keys()), {"samples_ns", "median_ns"})

        serialized = json.dumps(report)
        safe = {v.lower() for v in env.values()}
        for host in {socket.gethostname(), platform.node()}:
            if host and host.lower() not in safe:
                self.assertNotIn(host, serialized)

    def test_cli_json_and_nonpositive_bounds(self):
        run = subprocess.run(
            [sys.executable, "-m", "benchmarks.reference", "--size", "4", "--repeat", "3", "--warmup", "2"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        data = json.loads(run.stdout)
        self.assertEqual(data["workload"]["size"], 4)
        self.assertEqual(data["workload"]["matrix_shape"], [4, 4])
        self.assertEqual(data["workload"]["rhs_shape"], [4])
        self.assertEqual(data["workload"]["nonzero_entries"], 16)
        self.assertEqual(data["parameters"]["repeat"], 3)
        self.assertEqual(data["parameters"]["warmup"], 2)
        self.assertEqual(data["validation"]["samples_accepted"], 3)
        for phase in ("model", "checker"):
            samples = data["timings"][phase]["samples_ns"]
            median = data["timings"][phase]["median_ns"]
            self.assertEqual(len(samples), 3)
            self.assertTrue(all(type(v) is int and v >= 0 for v in samples))
            self.assertTrue(min(samples) <= median <= max(samples))

        for args in (["--size", "0"], ["--size", "-2"], ["--repeat", "0"], ["--warmup", "0"]):
            with self.subTest(args=args):
                bad = subprocess.run(
                    [sys.executable, "-m", "benchmarks.reference", *args],
                    cwd=ROOT, capture_output=True, text=True, timeout=30,
                )
                self.assertNotEqual(bad.returncode, 0)


if __name__ == "__main__":
    unittest.main()
