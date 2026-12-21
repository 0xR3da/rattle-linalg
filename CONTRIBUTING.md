# Contributing to rattle-linalg

Thank you for your interest in `rattle-linalg`.

This repository is currently in the **early design and specification phase**. It is an independent community project by `0xR3da`, unrelated to Anthropic, aimed at formally verified linear algebra and numerical computing for [Rattle](https://github.com/anthropics/rattle).

## What Is Helpful Right Now

Because there is no runnable codebase yet, the highest-value contributions are:

- **Contract reviews:** Critique preconditions, postconditions, error taxonomies, and proof obligations in [docs/contracts.md](docs/contracts.md).
- **Numerical edge cases:** Add or refine tricky cases in [examples/edge-cases.md](examples/edge-cases.md) (singular inputs, ill-conditioning, overflow, subnormals, empty dimensions, or symmetry conventions).
- **Mathematical verification:** Check every inequality, error bound, rounding constant, and worked example for soundness.
- **Alignment with Rattle:** Note updates to [Rattle](https://github.com/anthropics/rattle) or sibling project [rattle-graph](https://github.com/0xR3da/rattle-graph) that affect contract expressiveness or shared sparse/matrix interfaces.

Please do not submit speculative implementation code, CI workflows, or build scripts until the specification and target Rattle toolchain are agreed upon.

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
- Contributions are submitted under the repository's MIT License (see [LICENSE](LICENSE)).
