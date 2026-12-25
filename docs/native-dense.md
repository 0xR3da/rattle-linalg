# Native Rattle Crate: `dense`

> **Status: 2D crate machine-checked at commit [`5eff172`](https://github.com/0xR3da/rattle-linalg/commit/5eff172); arbitrary-length slice dot (`MAX_DOT_LEN`, `dot_bounded`, `dot_slice`) is a candidate pending real Rattle CI (`native/check.sh`).** Only the 2D state at `5eff172` has been checked by Rattle so far; see [the evidence](#evidence) and [its limits](#what-this-does-not-prove).

[`native/dense`](../native/dense) is a library that depends only on Rattle's `core`. It implements section 5 of [the contracts](contracts.md) for fixed dimension 2, plus a candidate arbitrary-length slice dot product up to `MAX_DOT_LEN = 66051`.

| Function / Constant | Contract | Status |
|---|---|---|
| `widening_mul(x: u8, y: u8) -> u32` | `ensures { (result ≡ x * y) × (result ≤ 255 * 255) }` | Machine-checked at `5eff172` |
| `dot(a: [u8; 2], b: [u8; 2]) -> u32` | `ensures { result ≡ specs.dot a b }` | Machine-checked at `5eff172` |
| `matvec(m: [[u8; 2]; 2], x: [u8; 2]) -> [u32; 2]` | `ensures { result ≡ specs.matvec m x }` | Machine-checked at `5eff172` |
| `MAX_DOT_LEN: usize = 66051` | `floor((2^32 - 1) / (255 * 255))` | Candidate (pending CI) |
| `dot_bounded(a: &[u8], b: &[u8]) -> u32` | `requires { (length a.now ≡ length b.now) × (length a.now ≤ 66051) }`, `ensures { result ≡ specs.dot a.now b.now }` | Candidate (pending CI) |
| `dot_slice(a: &[u8], b: &[u8]) -> Option<u32>` | `Some total`: matching lengths `≤ 66051` and `total ≡ specs.dot a.now b.now`; `None`: negation of those bounds | Candidate (pending CI) |

- Every function is `#[total]`, so it is proved to end without a panic. `widening_mul`, `dot`, `matvec`, and `dot_slice` have no `requires`; `dot_bounded` requires equal lengths at most `66051`.
- [`specs/Lib.antt`](../native/dense/specs/Lib.antt) defines `dot` and `matvec` on lists of natural numbers, so the equalities are exact and not modulo $2^{32}$. An entry of `specs.matvec` is `specs.dot` of that row and `x`.
- There are no axioms, unproved modules, or `unsafe` code.

## Evidence

[This GitHub Actions job](https://github.com/0xR3da/rattle-graph/actions/runs/51067910551/job/157680685424) checked out `rattle-linalg` at `5eff172` and ran `native/check.sh` with official Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`.

- **Why it is in `rattle-graph`:** bootstrapping Rattle takes hours, so the two repositories share one cache of the compiler, which lives there. [An earlier run](https://github.com/0xR3da/rattle-graph/actions/runs/50955927716) built that compiler from source.
- **What it covers:** `native/` as of `5eff172`. If `git diff 5eff172 -- native` prints anything, run the check again before relying on the result.

## What This Does Not Prove

- **The Python code.** The reference models, benchmarks, and Python tests are tested only. They are not part of the theorem.
- **Other dimensions and unverified candidate changes.** The specs are defined on lists of any length. Only the 2D functions at `5eff172` have been checked by Rattle CI; the candidate slice dot functions (`dot_bounded`, `dot_slice`) and their AnTT proofs have not yet been run through `native/check.sh`, and `matvec` remains fixed to 2D.
- **Floating point.** The crate has no `f32` or `f64` code, and the bounds in section 4 of the contracts remain proof targets.
- **Rattle itself.** The result relies on [upstream's trusted base](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), which includes the AnTT proof checker, the front end that lowers source to MIR, and the `rattle` executable. Bootstrapping it from source doesn't verify it.
- **Programs that use the crate.** Upstream advises relying on a library's contracts only from a verified program, since some checks run only on a whole program. The test harness is one such program, but it covers only the calls that the tests make.
- **Resources.** As in any Rattle program, a call can still run out of stack. Nothing is claimed about speed.

## How the Proof Works

[`proofs/Lib.antt`](../native/dense/proofs/Lib.antt) and [`proofs/Invariants.antt`](../native/dense/proofs/Invariants.antt) answer the non-automatic goals and leave the rest to upstream's `auto` tactic:

1. `widening_mul-prove`: each factor is at most 255, so the product is at most $255^2$. This is the only nonlinear step.
2. `dot-returns` and `matvec-returns`: `specs.dot` and `specs.matvec` are unfolded on the arrays' two elements.
3. **Candidate (pending CI):** `dot_bounded` uses a loop invariant in `proofs/Invariants.antt` (`index ≤ len`, `sum ≤ index * 65025`, and `sum + dot (drop index a) (drop index b) ≡ dot a b`) with measure `len - index`. Because `65025` is constant, `sum + widening_mul(...) < 2^32` is linear in `index ≤ 66050` and left to `auto`; `dot_bounded-loop-index-preserved` unfolds one step via `drop_next`, and `dot_bounded-returns` closes the empty tail via `drop_of_length-le`. `dot_slice` checks length equality and `MAX_DOT_LEN` before calling `dot_bounded`, leaving its goals to `auto`.

The goals left to `auto` are the casts, the overflow and slice-index bounds checks, `widening_mul`'s postcondition, the two `prove!` facts on 2D arrays, `dot_bounded`'s loop initialization and termination measure, and `dot_slice`'s branch/postcondition goals. If an edit breaks one, the build prints it with the facts that are known there.

The 2D functions follow upstream's `library/core/tests/sequences/arrays_apart` (`let [first, second] = items`) and `product` in `library/core/src/num/elementary/nearest/roots.rt`. The candidate slice loop follows `library/core/proofs/Invariants/Hash.antt`, `library/core/proofs/Traits/Hash.antt`, `library/core/proofs/Traits/Cmp.antt`, and `library/core/specs/Lemmas/Unsafe/Elements.antt` (`drop_next`).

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

**Setup:** [`native/MODULE.bazel`](../native/MODULE.bazel) follows upstream's `tests/outside`, a separate module that uses its rules. That example fixes Rattle's path with `local_path_override`, and the script gives it by `--override_module` instead. Like the example, it sets up no Rust toolchain. Upstream describes the example's check as `bazel build --nobuild`, which only analyzes it, so `check.sh` goes further than what that covers.

## What Is Tested Without a Compiler

`python3 -m unittest discover -s tests` includes [tests/test_native_dense.py](../tests/test_native_dense.py). It checks that:

- the crate's 2D `matvec` tests are exactly the 2D [fixtures](../tests/fixtures/widening_matvec.json), and they, the 2D `dot` tests, and the slice `dot_slice`/`dot_bounded` tests (empty, 3D fixture rows, varied lengths, mismatches, and tight `66051`/`66052` bounds) agree with the exact Python oracle;
- the sources and proofs use no escape hatch, each public function is `#[total]` with an `ensures`, and the slice contracts and proof/invariant exports match `specs.dot`;
- `check.sh` refuses wrong inputs and every option but `--jobs=N`, runs the two commands above, and fails if either does, using stub tools.

It reads the Rattle files as text. It doesn't run, type-check, or prove them.

## Not Included

There is no slice `matvec` or generic matrix-vector product, triangular solve, `Rational`, or `f64` code. Regular CI runs only the Python tests and example; native checks via `check.sh` are separate, on a pinned Rattle commit (`//dense:dense` and `//dense:dense_test`).
