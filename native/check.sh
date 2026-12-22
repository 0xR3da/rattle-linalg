#!/usr/bin/env bash
# Proves, builds and tests the native crates with an official Rattle checkout that you supply.
# See docs/native-dense.md for what that checkout needs.
set -euo pipefail

commit=3237c1496bb7566637d2bacf51c67d8c984d4e56

fail() {
    echo "check.sh: $*" >&2
    exit 1
}

usage="usage: native/check.sh RATTLE_CLONE [--jobs=N]"
[[ ($# -eq 1 || $# -eq 2) && $1 != -* ]] || fail "$usage"
# Other options, such as --nobuild or --define=checked=take, could skip proofs or tests.
[[ $# -eq 1 || $2 =~ ^--jobs=[1-9][0-9]*$ ]] || fail "$usage"
native=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
rattle=$(cd "$1/rattle" 2>/dev/null && pwd) || fail "no Rattle module at $1/rattle"
shift

found=$(git -C "$rattle" rev-parse HEAD) || fail "$rattle is not in a git checkout"
[[ $found == "$commit" ]] || fail "the checkout is at $found, not $commit"
changes=$(git -C "$rattle" status --porcelain --untracked-files=no) || fail "git status failed in $rattle"
[[ -z $changes ]] || fail "the checkout has local changes to tracked files"
cmp -s "$native/.bazelversion" "$rattle/.bazelversion" || fail "$rattle/.bazelversion differs from native/.bazelversion"
[[ -x $rattle/build/rattle ]] || fail "no $rattle/build/rattle, so run upstream's ./bootstrap.sh there first"
grep -qw avx2 <<< "$(lscpu)" || fail "Rattle needs a CPU with AVX2"

cd "$native"
version=$(<.bazelversion)
[[ $(bazel --version) == "bazel $version" ]] || fail "\`bazel\` must be Bazel $version, for example through Bazelisk"

# The checkout stays the caller's: no lockfile or bazel-* links are written beside our sources.
options=(--override_module=rattle="$rattle" --define=checked=off --lockfile_mode=off --symlink_prefix=/ "$@")
# A .bazelrc of the user or the machine could skip proofs or tests too.
bazel --ignore_all_rc_files build "${options[@]}" //dense:dense
bazel --ignore_all_rc_files test "${options[@]}" --nocache_test_results --test_output=errors //dense:dense_test
echo "check.sh: //dense:dense was proved and built, and //dense:dense_test passed, with Rattle $commit"
