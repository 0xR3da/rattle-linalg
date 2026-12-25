"""Checks on the native Rattle crate that need no Rattle compiler.

They compare its #[test] cases with the shared fixtures and the exact oracle, look for proof
escape hatches, and run native/check.sh against stub tools. They compile and prove nothing.
"""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from reference.exact_widening import MAX_LEN, U32_MAX, exact_dot, exact_matvec

ROOT = Path(__file__).resolve().parent.parent
NATIVE = ROOT / "native"
CRATE = NATIVE / "dense"
COMMIT = "3237c1496bb7566637d2bacf51c67d8c984d4e56"

MATVEC_TEST = re.compile(
    r"#\[test\]\s*fn (\w+)\(\) \{\s*assert!\(matvec\((\[\[.*?\]\]), (\[[^\]]*\])\) == (\[[^\]]*\])\);\s*\}"
)
DOT_TEST = re.compile(r"assert!\(dot\((\[[^\]]*\]), (\[[^\]]*\])\) == (\d+)\);")
DOT_BOUNDED_LIT_TEST = re.compile(r"assert!\(dot_bounded\(&(\[[^\]]*\]), &(\[[^\]]*\])\) == (\d+)\);")
DOT_SLICE_LIT_SOME_TEST = re.compile(
    r"assert!\(dot_slice\(&(\[[^\]]*\]), &(\[[^\]]*\])\) == Some\((\d+)\)\);"
)
DOT_SLICE_LIT_NONE_TEST = re.compile(
    r"assert!\(dot_slice\(&(\[[^\]]*\]), &(\[[^\]]*\])\) == None\);"
)
REPEAT_ARRAY_DEF = re.compile(
    r"let (\w+): \[u8; (\w+)\] = \[(\d+); (\w+)\];"
)
DOT_BOUNDED_VAR_TEST = re.compile(r"assert!\(dot_bounded\(&(\w+), &(\w+)\) == (\d+)\);")
DOT_SLICE_VAR_SOME_TEST = re.compile(r"assert!\(dot_slice\(&(\w+), &(\w+)\) == Some\((\d+)\)\);")
DOT_SLICE_VAR_NONE_TEST = re.compile(r"assert!\(dot_slice\(&(\w+), &(\w+)\) == None\);")


def _resolve_len(token, max_dot_len):
    return max_dot_len if token == "MAX_DOT_LEN" else int(token)


class NativeFixtureTests(unittest.TestCase):
    def setUp(self):
        self.lib_source = (CRATE / "src" / "lib.rt").read_text()
        self.source = (CRATE / "src" / "tests.rt").read_text()

    def _max_dot_len(self):
        match = re.search(r"pub const MAX_DOT_LEN: usize = (\d+);", self.lib_source)
        self.assertIsNotNone(match, "MAX_DOT_LEN constant missing from src/lib.rt")
        return int(match.group(1))

    def _repeat_arrays(self):
        max_dot_len = self._max_dot_len()
        arrays = {}
        for name, type_len, value, repeat_len in REPEAT_ARRAY_DEF.findall(self.source):
            self.assertEqual(type_len, repeat_len)
            length = _resolve_len(type_len, max_dot_len)
            entry = int(value)
            if name in arrays:
                self.assertEqual(arrays[name], (entry, length))
            arrays[name] = (entry, length)
        return arrays

    def test_matvec_cases_are_the_2d_fixtures_and_match_the_oracle(self):
        fixtures = json.loads((ROOT / "tests" / "fixtures" / "widening_matvec.json").read_text())
        expected = {c["name"]: (c["A"], c["x"], c["y"]) for c in fixtures if len(c["x"]) == 2}
        found = {
            name: tuple(json.loads(part) for part in parts)
            for name, *parts in MATVEC_TEST.findall(self.source)
        }
        self.assertEqual(found, expected)
        for name, (A, x, y) in found.items():
            with self.subTest(name):
                self.assertEqual(exact_matvec(A, x), tuple(y))

    def test_dot_cases_match_the_oracle(self):
        cases = DOT_TEST.findall(self.source)
        self.assertTrue(cases)
        for a, b, result in cases:
            with self.subTest(a=a, b=b):
                self.assertEqual(exact_dot(json.loads(a), json.loads(b)), int(result))

    def test_dot_slice_and_bounded_cover_empty_3d_fixtures_and_beyond_2d(self):
        slice_cases = [
            (tuple(json.loads(a)), tuple(json.loads(b)), int(res))
            for a, b, res in DOT_SLICE_LIT_SOME_TEST.findall(self.source)
        ]
        bounded_cases = [
            (tuple(json.loads(a)), tuple(json.loads(b)), int(res))
            for a, b, res in DOT_BOUNDED_LIT_TEST.findall(self.source)
        ]
        self.assertTrue(slice_cases)
        self.assertTrue(bounded_cases)

        for label, cases in (("dot_slice", slice_cases), ("dot_bounded", bounded_cases)):
            for a, b, result in cases:
                with self.subTest(fn=label, a=a, b=b):
                    self.assertEqual(exact_dot(a, b), result)

        # Empty case must be covered for both entry points.
        self.assertIn(((), (), 0), slice_cases)
        self.assertIn(((), (), 0), bounded_cases)

        # Every 3D fixture row dot product must be covered by dot_slice.
        fixtures = json.loads((ROOT / "tests" / "fixtures" / "widening_matvec.json").read_text())
        expected_3d = {
            (tuple(row), tuple(case["x"]), expected)
            for case in fixtures
            if len(case["x"]) == 3
            for row, expected in zip(case["A"], case["y"])
        }
        self.assertTrue(expected_3d.issubset(set(slice_cases)))

        # Lengths beyond 3D (e.g., 1D and >= 4D) are exercised as well.
        lengths = {len(a) for a, _, _ in slice_cases}
        self.assertIn(1, lengths)
        self.assertTrue(any(n >= 4 for n in lengths))

    def test_dot_slice_mismatch_cases_match_the_oracle(self):
        cases = [
            (tuple(json.loads(a)), tuple(json.loads(b)))
            for a, b in DOT_SLICE_LIT_NONE_TEST.findall(self.source)
        ]
        self.assertTrue(cases)
        for a, b in cases:
            with self.subTest(a=a, b=b):
                self.assertNotEqual(len(a), len(b))
                with self.assertRaises(ValueError):
                    exact_dot(a, b)
        self.assertTrue(any(len(a) == 0 and len(b) > 0 for a, b in cases))
        self.assertTrue(any(len(a) > 0 and len(b) == 0 for a, b in cases))
        self.assertTrue(any(len(a) > 0 and len(b) > 0 for a, b in cases))

    def test_dot_slice_bounds_are_tight_and_match_the_oracle(self):
        max_dot_len = self._max_dot_len()
        self.assertEqual(max_dot_len, MAX_LEN)
        self.assertLessEqual(max_dot_len * 255 * 255, U32_MAX)
        self.assertGreater((max_dot_len + 1) * 255 * 255, U32_MAX)

        arrays = self._repeat_arrays()
        slice_some = DOT_SLICE_VAR_SOME_TEST.findall(self.source)
        bounded_var = DOT_BOUNDED_VAR_TEST.findall(self.source)
        slice_none = DOT_SLICE_VAR_NONE_TEST.findall(self.source)
        self.assertTrue(slice_some)
        self.assertTrue(bounded_var)
        self.assertTrue(slice_none)

        saw_max_slice = False
        for left, right, result in slice_some:
            v1, n1 = arrays[left]
            v2, n2 = arrays[right]
            with self.subTest(fn="dot_slice", left=left, right=right):
                self.assertEqual(exact_dot([v1] * n1, [v2] * n2), int(result))
            if v1 == 255 and v2 == 255 and n1 == MAX_LEN and n2 == MAX_LEN:
                saw_max_slice = True
        self.assertTrue(saw_max_slice)

        saw_max_bounded = False
        for left, right, result in bounded_var:
            v1, n1 = arrays[left]
            v2, n2 = arrays[right]
            with self.subTest(fn="dot_bounded", left=left, right=right):
                self.assertEqual(exact_dot([v1] * n1, [v2] * n2), int(result))
            if v1 == 255 and v2 == 255 and n1 == MAX_LEN and n2 == MAX_LEN:
                saw_max_bounded = True
        self.assertTrue(saw_max_bounded)

        none_shapes = set()
        for left, right in slice_none:
            v1, n1 = arrays[left]
            v2, n2 = arrays[right]
            none_shapes.add((n1, n2))
            with self.subTest(fn="dot_slice_none", left=left, right=right):
                with self.assertRaises(ValueError):
                    exact_dot([v1] * n1, [v2] * n2)
        self.assertIn((MAX_LEN + 1, MAX_LEN + 1), none_shapes)
        self.assertIn((MAX_LEN, MAX_LEN + 1), none_shapes)
        self.assertIn((MAX_LEN + 1, MAX_LEN), none_shapes)

    def test_every_assertion_was_compared(self):
        compared = (
            len(MATVEC_TEST.findall(self.source))
            + len(DOT_TEST.findall(self.source))
            + len(DOT_BOUNDED_LIT_TEST.findall(self.source))
            + len(DOT_SLICE_LIT_SOME_TEST.findall(self.source))
            + len(DOT_SLICE_LIT_NONE_TEST.findall(self.source))
            + len(DOT_BOUNDED_VAR_TEST.findall(self.source))
            + len(DOT_SLICE_VAR_SOME_TEST.findall(self.source))
            + len(DOT_SLICE_VAR_NONE_TEST.findall(self.source))
        )
        self.assertEqual(self.source.count("assert!"), compared)


class NoEscapeHatchTests(unittest.TestCase):
    def test_nothing_is_left_unproved_or_assumed(self):
        files = [p for p in CRATE.rglob("*") if p.suffix in (".rt", ".antt", ".bazel")]
        self.assertEqual(
            {str(p.relative_to(CRATE)) for p in files},
            {
                "BUILD.bazel",
                "src/lib.rt",
                "src/tests.rt",
                "specs/Lib.antt",
                "proofs/Lib.antt",
                "proofs/Invariants.antt",
            },
        )
        banned = r"unproved|proved\s*=|axiom|admit|sorry|unsafe|partial|dialect|ignore|\?|\{!"
        for path in files:
            with self.subTest(path.name):
                self.assertIsNone(re.search(banned, path.read_text()))

    def test_every_public_function_is_total_with_a_postcondition(self):
        source = (CRATE / "src" / "lib.rt").read_text()
        contracted = re.findall(
            r"#\[total\]\npub fn (\w+)\([^)]*\) -> [^\n]+\n(?:    requires \{[^\n]+\}\n)?    ensures \{",
            source,
        )
        self.assertEqual(contracted, ["widening_mul", "dot", "matvec", "dot_bounded", "dot_slice"])
        self.assertEqual(re.findall(r"\bfn (\w+)", source), contracted)

    def test_slice_contracts_and_proof_structure_match_natural_spec(self):
        lib = (CRATE / "src" / "lib.rt").read_text()
        specs = (CRATE / "specs" / "Lib.antt").read_text()
        invariants = (CRATE / "proofs" / "Invariants.antt").read_text()
        proofs = (CRATE / "proofs" / "Lib.antt").read_text()

        # Existing natural spec stays intact.
        self.assertIn("abbrev pub dot : List ℕ → List ℕ → ℕ", specs)
        self.assertIn("dot (x ∷ xs) (y ∷ ys) = x * y + dot xs ys", specs)

        # dot_bounded requires matching lengths <= 66051 and ensures specs.dot.
        self.assertIn(
            "pub fn dot_bounded(a: &[u8], b: &[u8]) -> u32\n"
            "    requires { (length a.now ≡ length b.now) × (length a.now ≤ 66051) }\n"
            "    ensures { result ≡ specs.dot a.now b.now }",
            lib,
        )
        # dot_slice has no requires and characterizes both Some and None against specs.dot.
        self.assertIn(
            "pub fn dot_slice(a: &[u8], b: &[u8]) -> Option<u32>\n"
            "    ensures {",
            lib,
        )
        self.assertIn(
            "| Some total ↦ (length a.now ≡ length b.now) × (length a.now ≤ 66051) × (total ≡ specs.dot a.now b.now)",
            lib,
        )
        self.assertIn(
            "| None ↦ ¬ ((length a.now ≡ length b.now) × (length a.now ≤ 66051))",
            lib,
        )

        # Loop invariant and termination measure for dot_bounded.
        self.assertIn("abbrev pub dot_bounded : dot_bounded-given", invariants)
        self.assertIn("now.index ≤ now.len", invariants)
        self.assertIn("now.sum ≤ now.index * 65025", invariants)
        self.assertIn(
            "now.sum + dot (drop now.index now.a.now) (drop now.index now.b.now)",
            invariants,
        )
        self.assertIn("loop-index-measure = λ now. now.len - now.index;", invariants)

        # Proofs discharge loop preservation and return goal alongside existing 2D goals.
        for export in (
            "pub widening_mul-prove : needs.widening_mul-prove-goal",
            "pub dot-returns : needs.dot-returns-goal",
            "pub matvec-returns : needs.matvec-returns-goal",
            "pub dot_bounded-loop-index-preserved : needs.dot_bounded-loop-index-preserved-goal",
            "pub dot_bounded-returns : needs.dot_bounded-returns-goal",
            "pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic",
        ):
            with self.subTest(export=export):
                self.assertIn(export, proofs)


class CheckScriptTests(unittest.TestCase):
    """Stub git, bazel and lscpu stand in for the real ones."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.top = Path(folder.name)
        self.log = self.top / "log"
        self.clone = self.top / "clone"
        (self.clone / "rattle" / "build").mkdir(parents=True)
        (self.clone / "rattle" / ".bazelversion").write_text("9.3.1\n")
        self.stub(self.clone / "rattle" / "build" / "rattle", "exit 1")
        self.bin = self.top / "bin"
        self.bin.mkdir()
        self.stub_git(COMMIT)
        self.stub(self.bin / "lscpu", "echo 'Flags: sse2 avx2'")
        self.stub_bazel()

    def stub(self, path, body):
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def stub_git(self, commit, changes=""):
        self.stub(self.bin / "git", f'case "$*" in *rev-parse*) echo {commit};; *) printf "{changes}";; esac')

    def stub_bazel(self, version="9.3.1", status=0):
        self.stub(
            self.bin / "bazel",
            f'[ "$1" = --version ] && echo "bazel {version}" && exit\n'
            f'echo "$PWD $*" >> "{self.log}"\nexit {status}',
        )

    def run_check(self, *arguments):
        environment = os.environ | {"PATH": f"{self.bin}:{os.environ['PATH']}"}
        return subprocess.run(
            ["bash", str(NATIVE / "check.sh"), *map(str, arguments)],
            env=environment, capture_output=True, text=True,
        )

    def assert_refused(self, reason, *arguments):
        result = self.run_check(*(arguments or (self.clone,)))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(reason, result.stderr)
        self.assertFalse(self.log.exists(), "Bazel ran anyway")

    def test_builds_with_proofs_and_then_tests(self):
        flags = f"--override_module=rattle={self.clone}/rattle --define=checked=off --lockfile_mode=off --symlink_prefix=/"
        for extra in ([], ["--jobs=2"]):
            with self.subTest(extra):
                self.log.unlink(missing_ok=True)
                result = self.run_check(self.clone, *extra)
                self.assertEqual(result.returncode, 0, result.stderr)
                common = " ".join([flags, *extra])
                self.assertEqual(
                    self.log.read_text().splitlines(),
                    [
                        f"{NATIVE} --ignore_all_rc_files build {common} //dense:dense",
                        f"{NATIVE} --ignore_all_rc_files test {common} --nocache_test_results"
                        " --test_output=errors //dense:dense_test",
                    ],
                )

    def test_refuses_every_option_but_jobs(self):
        for option in (
            "--nobuild", "--define=checked=take", "--test_filter=none", "--output_groups=code", "--build_tests_only",
            "--runs_per_test=0", "--jobs", "--jobs=", "--jobs=0", "--jobs=2 --nobuild", "--jobs=auto", "--", "-k", "//x", "",
        ):
            with self.subTest(option):
                self.assert_refused("usage", self.clone, option)
        self.assert_refused("usage", self.clone, "--jobs=2", "--nobuild")
        self.assert_refused("usage", self.clone, "--jobs", "2")

    def test_failed_tests_fail_the_check(self):
        self.stub_bazel(status='$([ "$2" = test ] && echo 3 || echo 0)')
        self.assertNotEqual(self.run_check(self.clone).returncode, 0)
        self.assertEqual(len(self.log.read_text().splitlines()), 2)

    def test_script_is_executable(self):
        self.assertTrue(os.access(NATIVE / "check.sh", os.X_OK))

    def test_a_failed_build_fails_the_check_and_skips_the_tests(self):
        self.stub_bazel(status=1)
        self.assertNotEqual(self.run_check(self.clone).returncode, 0)
        self.assertEqual(len(self.log.read_text().splitlines()), 1)

    def test_refuses_the_wrong_inputs(self):
        self.assert_refused("usage", "--help")
        self.assert_refused("no Rattle module", self.top / "missing")
        self.stub_git("0" * 40)
        self.assert_refused(COMMIT)
        self.stub_git(COMMIT, changes=" M rattle/README.md")
        self.assert_refused("local changes")

    def test_refuses_the_wrong_tools(self):
        self.stub_bazel(version="9.0.0")
        self.assert_refused("Bazel 9.3.1")
        self.stub_bazel()
        self.stub(self.bin / "lscpu", "echo 'Flags: sse2'")
        self.assert_refused("AVX2")
        (self.clone / "rattle" / "build" / "rattle").unlink()
        self.assert_refused("bootstrap.sh")

    def test_refuses_another_bazelversion(self):
        (self.clone / "rattle" / ".bazelversion").write_text("9.0.0\n")
        self.assert_refused(".bazelversion")


if __name__ == "__main__":
    unittest.main()
