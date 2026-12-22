# Contributing to rattle-linalg

Thank you for your interest in `rattle-linalg`.

This repository is at an **early stage**: one small Rattle crate, [native/dense](native/dense), is machine-checked, and the rest is specifications and tested Python models. It is an independent community project by `0xR3da`, unrelated to Anthropic, aimed at formally verified linear algebra and numerical computing for [Rattle](https://github.com/anthropics/rattle).

## What Is Helpful Right Now

The highest-value contributions are:

- **Contract reviews:** Critique preconditions, postconditions, error taxonomies, and proof obligations in [docs/contracts.md](docs/contracts.md).
- **Numerical edge cases:** Add or refine tricky cases in [examples/edge-cases.md](examples/edge-cases.md) (singular inputs, ill-conditioning, overflow, subnormals, empty dimensions, or symmetry conventions).
- **Mathematical verification:** Check every inequality, error bound, rounding constant, and worked example for soundness.
- **Reference model checks:** Report or add a test for any input where [reference/](reference/) disagrees with sections 3 or 5 of the contracts.
- **Alignment with Rattle:** Note updates to [Rattle](https://github.com/anthropics/rattle) or sibling project [rattle-graph](https://github.com/0xR3da/rattle-graph) that affect contract expressiveness or shared sparse/matrix interfaces.
- **Rechecking the native crate:** Reproduce the result with `native/check.sh` as [docs/native-dense.md](docs/native-dense.md) describes, and report any difference, including open goals.

Before you write further Rattle or any `f64` implementation code, CI workflows, or build scripts, please open an issue to agree on the contract and scope.

## Changing the Reference Model

- Use only the Python standard library and exact `int`/`Fraction` arithmetic; never convert floats silently.
- Keep `reference/certificate.py` independent: it must not import the solver, factorize, or solve.
- Compute expected values in `tests/fixtures/` by hand; never copy them from the oracle's output.
- Write the failing test first, then run both commands from the repository root:

```bash
python3 -m unittest discover -s tests
python3 -m examples.exact_spd
```

- Describe results as tested, not proven or verified.

## Changing the Native Crate

- Follow syntax and lemmas that upstream uses at the pinned commit. Leave no unproved module, axiom, or hole.
- Keep `native/dense/src/tests.rt` equal to the 2D cases of `tests/fixtures/widening_matvec.json`; the Python tests compare them.
- Call the crate verified only for a revision of `native/` where `native/check.sh` exits with 0. After any edit there, run it again and update the evidence in `docs/native-dense.md`. The Python tests don't compile or prove it.
- Keep claims narrow: name the functions, the dimension, and the scalar types that the theorem covers.
- To change the pinned commit, update `native/check.sh`, `native/.bazelversion`, `docs/native-dense.md`, and `tests/test_native_dense.py` together.

## Standards for Specification Proposals

1. **Be explicit about the scalar model.** Clearly state whether a contract applies to exact arithmetic (such as `Rational`) or IEEE 754 floating point (`f32`/`f64`). Never claim exact algebraic equality for floating-point outputs unless every operation is proven exact.
2. **State all assumptions.** Floating-point error bounds must declare rounding mode (default: IEEE 754 round-to-nearest-even), unit roundoff $u$, dimension constraints (such as $ku < 1$), and overflow/underflow exclusions.
3. **Define boundary behavior.** Explicitly cover $n = 0$, non-finite values (`NaN`, `Inf`), and breakdown conditions instead of leaving them implicit.
4. **Verify worked examples.** Every numerical example in documentation must be checked by hand or exact arithmetic so that all entries, factorizations, residuals, and constants are accurate.
5. **Keep pseudocode labeled.** Until real Rattle syntax is settled, mark all API snippets clearly as illustrative and non-runnable.

## Pull Request Checklist

- Changes are focused and concise, with no unrelated files or generated artifacts.
- Links between `README.md`, `docs/`, and `examples/` stay consistent.
- Mathematical statements and numerical examples are double-checked.
- Reference model tests and the runnable example pass.
- Contributions are submitted under the repository's MIT License (see [LICENSE](LICENSE)).
