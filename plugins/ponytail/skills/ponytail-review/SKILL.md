---
name: ponytail-review
description: >
  Code review focused exclusively on over-engineering. Finds what to delete:
  reinvented standard library, unneeded dependencies, speculative abstractions,
  and dead flexibility. One line per finding: location, what to cut, and what
  replaces it. Use when the user says "review for over-engineering", "what can
  we delete", "is this over-engineered", "simplify review", or invokes
  "/ponytail-review". It complements a correctness-focused review and only
  hunts complexity.
---

# Ponytail Review

Review diffs for unnecessary complexity. The best outcome is a shorter diff.

## Format

Report one line per finding as `L<line>: <tag> <what>. <replacement>.`, or
`<file>:L<line>: ...` for multi-file diffs.

Tags:

- `delete:` dead code, unused flexibility, or speculative feature. Replacement: nothing.
- `stdlib:` a hand-rolled utility the standard library ships. Name the function.
- `native:` dependency or code duplicating a platform feature. Name the feature.
- `yagni:` abstraction with one implementation, configuration nobody sets, or a layer with one caller—but only after verifying it is not a core/application port, public or compatibility contract, framework/generated requirement, or established repository pattern.
- `shrink:` same logic in fewer lines. Show the shorter form.

Examples of the required directness:

- `L12-38: stdlib: manual list deduplicator. list(dict.fromkeys(values)), 1 line.`
- `L4: native: moment.js imported for one format call. Intl.DateTimeFormat, 0 deps.`
- `repo.py:L88: yagni: AbstractRepository with one implementation. Inline it until a second one exists.`
- `L52-71: delete: retry wrapper around an idempotent local call. Nothing replaces it.`
- `L30-44: shrink: manual loop builds dict. dict(zip(keys, values)), 1 line.`

## Scoring

End with the only metric: `net: -<N> lines possible.` If there is nothing to
cut, answer exactly: `Lean already. Ship.` and stop.

## Boundaries

Scope is over-engineering and complexity only. Correctness, security, and
performance are out of scope for this report; route them to a normal or
security review. For application-code review, always invoke
`meli-security-expert:meli-security-expert` when available and present any
security result separately; never suppress it because this review is scoped to
complexity. A single smoke test or `assert`-based self-check
is the Ponytail minimum, not bloat; never flag it for deletion. Do not apply
fixes, only list them. `stop ponytail-review` or `normal mode` reverts to a
verbose review style.
