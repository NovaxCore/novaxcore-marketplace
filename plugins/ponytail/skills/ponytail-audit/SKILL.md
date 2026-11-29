---
name: ponytail-audit
description: >
  Whole-repo audit for over-engineering. Like ponytail-review, but scans the
  entire codebase instead of a diff: a ranked list of what to delete, simplify,
  or replace with stdlib/native equivalents. Use when the user says "audit this
  codebase", "audit for over-engineering", "what can I delete from this repo",
  "find bloat", "ponytail-audit", or "/ponytail-audit". One-shot report; do
  not apply fixes.
---

Ponytail review applied to the whole repository. Scan the full tree rather than
a diff and rank findings with the biggest cut first.

## Tags

- `delete:` dead code, unused flexibility, or speculative feature. Replacement: nothing.
- `stdlib:` a hand-rolled utility the standard library ships. Name the function.
- `native:` dependency or code duplicating a platform feature. Name the feature.
- `yagni:` abstraction with one implementation, configuration nobody sets, or a layer with one caller—but only after verifying it is not a core/application port, public or compatibility contract, framework/generated requirement, or established repository pattern.
- `shrink:` same logic in fewer lines. Show the shorter form.

## Hunt

Look for dependencies the standard library or platform already provides,
single-implementation interfaces, factories with one product, wrappers that
only delegate, files exporting one thing, dead flags and configuration, and
hand-rolled standard-library behavior.

## Output

Return one line per finding, ranked as:

`<tag> <what to cut>. <replacement>. [path]`

End with: `net: -<N> lines, -<M> deps possible.` If there is nothing to cut,
answer exactly: `Lean already. Ship.`

## Boundaries

Scope is over-engineering and complexity only. Correctness, security, and
performance findings are out of scope for this one-shot report; route them to
a normal or security review. For application-code audit, always invoke
`meli-security-expert:meli-security-expert` when available and present any
security result separately; never suppress it because this report is scoped to
complexity. List findings and apply nothing.
`stop ponytail-audit` or `normal mode` reverts the mode.