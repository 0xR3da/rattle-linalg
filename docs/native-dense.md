# Native Rattle Crate: `dense`

> **Status: machine-checked in [release 0.1.0](https://github.com/0xR3da/rattle-linalg/releases/tag/v0.1.0) (commit [`46d9751`](https://github.com/0xR3da/rattle-linalg/commit/46d9751)).** All public functions in `native/dense` (2D `widening_mul`, `dot`, `matvec`, and bounded slice `dot_bounded`, `dot_slice` up to `MAX_DOT_LEN = 66051`) were proved (`//dense:dense`) and passed `//dense:dense_test` with official Rattle pinned to `3237c14`; see [the evidence](#evidence) and [its limits](#what-this-does-not-prove). `matvec` remains fixed to 2 by 2 arrays.

[`native/dense`](../native/dense) is a library that depends only on Rattle's `core`. It implements section 5 of [the contracts](contracts.md) for bounded-length slice dot products (up to `MAX_DOT_LEN = 66051`) and fixed 2 by 2 `dot` and `matvec`.

| Function / Constant | Contract | Status |
|---|---|---|
| `widening_mul(x: u8, y: u8) -> u32` | `ensures { (result ≡ x * y) × (result ≤ 255 * 255) }` | Machine-checked in 0.1.0 |
| `dot(a: [u8; 2], b: [u8; 2]) -> u32` | `ensures { result ≡ specs.dot a b }` | Machine-checked in 0.1.0 |
| `matvec(m: [[u8; 2]; 2], x: [u8; 2]) -> [u32; 2]` | `ensures { result ≡ specs.matvec m x }` | Machine-checked in 0.1.0 |
| `MAX_DOT_LEN: usize = 66051` | `floor((2^32 - 1) / (255 * 255))` | Checked in 0.1.0 |
| `dot_bounded(a: &[u8], b: &[u8]) -> u32` | `requires { (length a.now ≡ length b.now) × (length a.now ≤ 66051) }`, `ensures { result ≡ specs.dot a.now b.now }` | Machine-checked in 0.1.0 |
| `dot_slice(a: &[u8], b: &[u8]) -> Option<u32>` | `Some total`: matching lengths `≤ 66051` and `total ≡ specs.dot a.now b.now`; `None`: negation of those bounds | Machine-checked in 0.1.0 |

- Every function is `#[total]`, so it is proved to end without a panic. `widening_mul`, `dot`, `matvec`, and `dot_slice` have no `requires`; `dot_bounded` requires equal lengths at most `66051`.
- [`specs/Lib.antt`](../native/dense/specs/Lib.antt) defines `dot` and `matvec` on lists of natural numbers, so the equalities are exact and not modulo $2^{32}$. An entry of `specs.matvec` is `specs.dot` of that row and `x`.
- There are no axioms, unproved modules, or `unsafe` code.

## Slice Example, Bounds, and Mismatch Cases

These assertions are taken directly from [`src/tests.rt`](../native/dense/src/tests.rt) and ran in `//dense:dense_test`:

```rattle
assert!(dot_slice(&[], &[]) == Some(0));
assert!(dot_slice(&[255, 2, 1], &[255, 255, 1]) == Some(65536));
assert!(dot_bounded(&[1, 2, 3, 4], &[5, 6, 7, 8]) == 70);
assert!(dot_slice(&[1, 2], &[1]) == None);

let full: [u8; MAX_DOT_LEN] = [255; MAX_DOT_LEN];
assert!(dot_slice(&full, &full) == Some(4294966275));
assert!(dot_bounded(&full, &full) == 4294966275);

let too_long: [u8; 66052] = [0; 66052];
assert!(dot_slice(&too_long, &too_long) == None);
assert!(dot_slice(&full, &too_long) == None);
```

- **Tight length bound:** `MAX_DOT_LEN = 66051 = floor((2^32 - 1) / (255 * 255))`. Every `u8` product is at most `65025`, so at length `66051` the maximum dot product is `66051 * 65025 = 4294966275 <= 4294967295 = 2^32 - 1`. At length `66052`, the worst-case dot product is `66052 * 65025 = 4295031300 > 2^32 - 1`.
- **Value-independent rejection:** `dot_slice` checks length only, not element magnitudes, so any slice longer than `66051` returns `None` even when all entries are `0` (`[0; 66052]`).
- **Mismatch and precondition behavior:** `dot_slice` returns `None` on every unequal-length pair (`&[]` vs `&[1]`, `&[1]` vs `&[]`, `&[1, 2]` vs `&[1]`, `&[1, 2, 3]` vs `&[1, 2, 3, 4]`, or `66051` vs `66052`) and on any length `> 66051`. `dot_bounded` omits `Option` and requires the caller to prove `(length a.now ≡ length b.now) × (length a.now ≤ 66051)`.

## Evidence

[This GitHub Actions run](https://github.com/0xR3da/rattle-graph/actions/runs/52076044347) unpacked the release's `rattle_linalg-0.1.0.tar.gz` and ran its own `check.sh` with official Rattle pinned to `3237c1496bb7566637d2bacf51c67d8c984d4e56` (`3237c14`), proving `//dense:dense` and passing `//dense:dense_test`. It also proved and tested [a separate module](https://github.com/0xR3da/rattle-graph/tree/b705996/ci/release/consumer) that calls the archive's `matvec`, `dot_slice`, and `dot_bounded`.

- **Why it is in `rattle-graph`:** bootstrapping Rattle takes hours, so the two repositories share one cache of the compiler, which lives there. [An earlier run](https://github.com/0xR3da/rattle-graph/actions/runs/50955927716) built that compiler from source.
- **What it covers:** the archive, which is `native/` at `46d9751` plus `LICENSE`. If `git diff 46d9751 -- native` prints anything, run the check again before relying on the result. The separate module took the archive from a local registry, so the run didn't test the release's download URL.
- **Earlier source run:** [a job](https://github.com/0xR3da/rattle-graph/actions/runs/51854750086/job/160315637317) ran `native/check.sh` in this repository at [`79059e0`](https://github.com/0xR3da/rattle-linalg/commit/79059e0). From there to `46d9751`, `native/` changed only by the version in `MODULE.bazel`.
- **Earlier 2D-only run and mirror:** [an earlier job](https://github.com/0xR3da/rattle-graph/actions/runs/51067910551/job/157680685424) checked the 2D-only crate at [`5eff172`](https://github.com/0xR3da/rattle-linalg/commit/5eff172). The `0.0.0-20261222` package on the unofficial mirror (see [README.md](../README.md#installation)) has that 2D-only state, from `c109fdf`, and does not include `MAX_DOT_LEN`, `dot_bounded`, or `dot_slice`.

## What This Does Not Prove

- **The Python code.** The reference models, benchmarks, and Python tests are tested only. They are not part of the theorem.
- **Matrix dimensions beyond 2 by 2 and dot lengths beyond `66051`.** `specs.dot` and `specs.matvec` are defined on lists of any length, but the proved `matvec` remains fixed to `[[u8; 2]; 2]` and `[u8; 2]` (there is no slice or generic matrix-vector product), and `dot_bounded`/`dot_slice` cover only slice lengths up to `MAX_DOT_LEN = 66051`.
- **Floating point.** The crate has no `f32` or `f64` code, and the bounds in section 4 of the contracts remain proof targets.
- **Rattle itself.** The result relies on [upstream's trusted base](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), which includes the AnTT proof checker, the front end that lowers source to MIR, and the `rattle` executable. Bootstrapping it from source doesn't verify it.
- **Programs that use the crate.** Upstream advises relying on a library's contracts only from a verified program, since some checks run only on a whole program. The test harness is one such program, but it covers only the calls that the tests make.
- **Resources.** As in any Rattle program, a call can still run out of stack. Nothing is claimed about speed.

## How the Proof Works

[`proofs/Lib.antt`](../native/dense/proofs/Lib.antt) and [`proofs/Invariants.antt`](../native/dense/proofs/Invariants.antt) answer the non-automatic goals and leave the rest to upstream's `auto` tactic:

1. `widening_mul-prove`: each factor is at most 255, so the product is at most $255^2$. This is the only nonlinear step.
2. `dot-returns` and `matvec-returns`: `specs.dot` and `specs.matvec` are unfolded on the arrays' two elements.
3. `dot_bounded` uses a loop invariant in `proofs/Invariants.antt` (`index ≤ len`, `sum ≤ index * 65025`, and `sum + dot (drop index a) (drop index b) ≡ dot a b`) with measure `len - index`. Because `65025` is constant, `sum + widening_mul(...) < 2^32` is linear in `index ≤ 66050` and left to `auto`; `dot_bounded-loop-index-preserved` unfolds one step via `drop_next`, and `dot_bounded-returns` closes the empty tail via `drop_of_length-le`. `dot_slice` checks length equality and `MAX_DOT_LEN` before calling `dot_bounded`, leaving its goals to `auto`.

The goals left to `auto` are the casts, the overflow and slice-index bounds checks, `widening_mul`'s postcondition, the two `prove!` facts on 2D arrays, `dot_bounded`'s loop initialization and termination measure, and `dot_slice`'s branch/postcondition goals. If an edit breaks one, the build prints it with the facts that are known there.

The 2D functions follow upstream's `library/core/tests/sequences/arrays_apart` (`let [first, second] = items`) and `product` in `library/core/src/num/elementary/nearest/roots.rt`. The slice loop follows `library/core/proofs/Invariants/Hash.antt`, `library/core/proofs/Traits/Hash.antt`, `library/core/proofs/Traits/Cmp.antt`, and `library/core/specs/Lemmas/Unsafe/Elements.antt` (`drop_next`).

## Checking It

You need x86-64 Linux with AVX2, `git`, `lscpu`, `bazel` at version 9.3.1 (Bazelisk selects it from [`native/.bazelversion`](../native/.bazelversion)), and an official clone of Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`. Bootstrap the compiler there first, as upstream's README describes, so that `rattle/build/rattle` exists. Upstream says this takes four to six hours on 12 cores with 32 GiB of memory. Bazel may download upstream's own dependencies.

```bash
native/check.sh /path/to/rattle-clone
```

The argument is the clone's top folder, which has a `rattle/` folder in it. The script checks the platform, tools, and checkout, and then runs these from `native/`:

```bash
R=/path/to/rattle-clone/rattle
bazel --ignore_all_rc_files build --override_module=rattle=$R --define=checked=off \
    --lockfile_mode=off --symlink_prefix=/ //dense:dense
bazel --ignore_all_rc_files test --override_module=rattle=$R --define=checked=off \
    --lockfile_mode=off --symlink_prefix=/ --nocache_test_results --test_output=errors //dense:dense_test
```

- `//dense:dense` is a `rattle_library`. Building it checks its proofs, its tests' proofs, and `core`'s.
- `//dense:dense_test` is a `rattle_test` that runs the `#[test]` functions. Its harness also needs upstream's `std`, though the library doesn't.
- The only option is `--jobs=N`, as in `native/check.sh CLONE --jobs=2`, which goes to both commands. The script refuses anything else, and ignores every `.bazelrc`, since options like `--nobuild` or `--define=checked=take` could skip proofs or tests. So a cache or proxy that you set in a `.bazelrc` isn't used.
- The release archive has the same script. To check the released files, unpack it and run `rattle_linalg-0.1.0/check.sh /path/to/rattle-clone`.

**Setup:** [`native/MODULE.bazel`](../native/MODULE.bazel) follows upstream's `tests/outside`, a separate module that uses its rules. That example fixes Rattle's path with `local_path_override`, and the script gives it by `--override_module` instead. Like the example, it sets up no Rust toolchain. Upstream describes the example's check as `bazel build --nobuild`, which only analyzes it, so `check.sh` goes further than what that covers.

## What Is Tested Without a Compiler

`python3 -m unittest discover -s tests` includes [tests/test_native_dense.py](../tests/test_native_dense.py). It checks that:

- the crate's 2D `matvec` tests are exactly the 2D [fixtures](../tests/fixtures/widening_matvec.json), and they, the 2D `dot` tests, and the slice `dot_slice`/`dot_bounded` tests (empty, 3D fixture rows, varied lengths, mismatches, and tight `66051`/`66052` bounds) agree with the exact Python oracle;
- the sources and proofs use no escape hatch, each public function is `#[total]` with an `ensures`, and the slice contracts and proof/invariant exports match `specs.dot`;
- `check.sh` refuses wrong inputs and every option but `--jobs=N`, runs the two commands above, and fails if either does, using stub tools.

It reads the Rattle files as text. It doesn't run, type-check, or prove them.

## Not Included

There is no slice `matvec` or generic matrix-vector product, triangular solve, `Rational`, or `f64` code. Regular CI runs only the Python tests and example; native checks via `check.sh` are separate, on a pinned Rattle commit (`//dense:dense` and `//dense:dense_test`).
