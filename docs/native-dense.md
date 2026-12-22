# Native Rattle Crate: `dense`

> **Status: machine-checked at commit [`5eff172`](https://github.com/0xR3da/rattle-linalg/commit/5eff172).** Rattle accepted the theorem of `//dense:dense`, `//dense:dense_test` passed, and `native/check.sh` exited with 0. See [the evidence](#evidence) and [its limits](#what-this-does-not-prove).

[`native/dense`](../native/dense) is a library that depends only on Rattle's `core`. It implements section 5 of [the contracts](contracts.md) for dimension 2.

| Function | Postcondition |
|---|---|
| `widening_mul(x: u8, y: u8) -> u32` | `(result ≡ x * y) × (result ≤ 255 * 255)` |
| `dot(a: [u8; 2], b: [u8; 2]) -> u32` | `result ≡ specs.dot a b` |
| `matvec(m: [[u8; 2]; 2], x: [u8; 2]) -> [u32; 2]` | `result ≡ specs.matvec m x` |

- Each function is `#[total]`, so it is proved to end without a panic. None has a `requires`, so this holds for every input.
- [`specs/Lib.antt`](../native/dense/specs/Lib.antt) defines `dot` and `matvec` on lists of natural numbers, so the equalities are exact and not modulo $2^{32}$. An entry of `specs.matvec` is `specs.dot` of that row and `x`.
- There are no axioms, unproved modules, or `unsafe` code.

## Evidence

[This GitHub Actions job](https://github.com/0xR3da/rattle-graph/actions/runs/51065416304/job/157672133969) checked out `rattle-linalg` at `5eff172` and ran `native/check.sh` with official Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`.

- **Why it is in `rattle-graph`:** bootstrapping Rattle takes hours, so the two repositories share one cache of the compiler, which lives there. [An earlier run](https://github.com/0xR3da/rattle-graph/actions/runs/50955927716) built that compiler from source.
- **Why the link is to one job:** the same workflow run has another, independent job, which failed. It isn't part of this result.
- **What it covers:** `native/` as of `5eff172`. If `git diff 5eff172 -- native` prints anything, run the check again before relying on the result.

## What This Does Not Prove

- **The Python code.** The reference models, benchmarks, and Python tests are tested only. They are not part of the theorem.
- **Other dimensions.** The specs are defined on lists of any length, but the proved functions take only `[u8; 2]` and `[[u8; 2]; 2]`.
- **Floating point.** The crate has no `f32` or `f64` code, and the bounds in section 4 of the contracts remain proof targets.
- **Rattle itself.** The result relies on [upstream's trusted base](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), which includes the AnTT proof checker, the front end that lowers source to MIR, and the `rattle` executable. Bootstrapping it from source doesn't verify it.
- **Programs that use the crate.** Upstream advises relying on a library's contracts only from a verified program, since some checks run only on a whole program. The test harness is one such program, but it covers only the calls that the tests make.
- **Resources.** As in any Rattle program, a call can still run out of stack. Nothing is claimed about speed.

## How the Proof Works

[`proofs/Lib.antt`](../native/dense/proofs/Lib.antt) answers three goals and leaves the rest to upstream's `auto` tactic:

1. `widening_mul-prove`: each factor is at most 255, so the product is at most $255^2$. This is the only nonlinear step.
2. `dot-returns` and `matvec-returns`: `specs.dot` and `specs.matvec` are unfolded on the arrays' two elements.

The goals left to `auto` are the casts, the overflow checks, `widening_mul`'s postcondition, and the two `prove!` facts that name the arrays' elements. If an edit breaks one, the build prints it with the facts that are known there.

The dimension is 2 because upstream's `library/core/tests/sequences/arrays_apart` proves the same `let [first, second] = items` pattern with `auto`. The multiplication follows `product` in `library/core/src/num/elementary/nearest/roots.rt`.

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

- the crate's `matvec` tests are exactly the 2D [fixtures](../tests/fixtures/widening_matvec.json), and that they and the `dot` tests agree with the exact Python oracle;
- the sources use no escape hatch, and each public function is `#[total]` with an `ensures`;
- `check.sh` refuses wrong inputs and every option but `--jobs=N`, runs the two commands above, and fails if either does, using stub tools.

It reads the Rattle files as text. It doesn't run, type-check, or prove them.

## Not Included

There is no 3D or generic size, triangular solve, `Rational`, or `f64` code. Regular CI runs only the Python tests and example; native checks via `check.sh` are separate, on a pinned Rattle commit.
