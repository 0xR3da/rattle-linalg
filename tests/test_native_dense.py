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

from reference.exact_widening import exact_dot, exact_matvec

ROOT = Path(__file__).resolve().parent.parent
NATIVE = ROOT / "native"
CRATE = NATIVE / "dense"
COMMIT = "3237c1496bb7566637d2bacf51c67d8c984d4e56"

MATVEC_TEST = re.compile(
    r"#\[test\]\s*fn (\w+)\(\) \{\s*assert!\(matvec\((\[\[.*?\]\]), (\[[^\]]*\])\) == (\[[^\]]*\])\);\s*\}"
)
DOT_TEST = re.compile(r"assert!\(dot\((\[[^\]]*\]), (\[[^\]]*\])\) == (\d+)\);")


class NativeFixtureTests(unittest.TestCase):
    def setUp(self):
        self.source = (CRATE / "src" / "tests.rt").read_text()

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

    def test_every_assertion_was_compared(self):
        compared = len(MATVEC_TEST.findall(self.source)) + len(DOT_TEST.findall(self.source))
        self.assertEqual(self.source.count("assert!"), compared)


class NoEscapeHatchTests(unittest.TestCase):
    def test_nothing_is_left_unproved_or_assumed(self):
        files = [p for p in CRATE.rglob("*") if p.suffix in (".rt", ".antt", ".bazel")]
        self.assertEqual(
            {str(p.relative_to(CRATE)) for p in files},
            {"BUILD.bazel", "src/lib.rt", "src/tests.rt", "specs/Lib.antt", "proofs/Lib.antt"},
        )
        banned = r"unproved|proved\s*=|axiom|admit|sorry|unsafe|partial|dialect|ignore|\?|\{!"
        for path in files:
            with self.subTest(path.name):
                self.assertIsNone(re.search(banned, path.read_text()))

    def test_every_public_function_is_total_with_a_postcondition(self):
        source = (CRATE / "src" / "lib.rt").read_text()
        contracted = re.findall(r"#\[total\]\npub fn (\w+)\([^)]*\) -> [^\n]+\n    ensures \{", source)
        self.assertEqual(contracted, ["widening_mul", "dot", "matvec"])
        self.assertEqual(re.findall(r"\bfn (\w+)", source), contracted)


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
