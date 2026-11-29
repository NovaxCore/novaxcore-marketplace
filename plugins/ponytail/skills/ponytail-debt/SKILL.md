---
name: ponytail-debt
description: >
  Harvest every `ponytail:` comment in the codebase into a debt ledger, so the
  deliberate shortcuts and deferrals Ponytail leaves behind get tracked instead
  of rotting into "later means never". Use when the user says "ponytail debt",
  "/ponytail-debt", "what did ponytail defer", "list the shortcuts", "ponytail
  ledger", or "what did we mark to do later". One-shot report; changes nothing.
---

Every deliberate Ponytail shortcut is marked with a `ponytail:` comment naming
its ceiling and upgrade path. Collect them into one ledger so a deferral cannot
quietly become permanent.

## Scan

Search the repository for comment markers, skipping `node_modules`, `.git`, and
build output. Prefer `rg` when available; the equivalent grep pattern is:

`grep -rnE '(#|//) ?ponytail:' .`

Add other comment prefixes when the stack uses them. Each hit is one ledger row;
requiring a comment prefix keeps prose merely mentioning the convention out of
the ledger.

## Output

Group one row per marker by file:

`<file>:<line>, <what was simplified>. ceiling: <the limit named>. upgrade: <the trigger to revisit>.`

The convention is `ponytail: <ceiling>, <upgrade path>`; pull the ceiling and
trigger directly from the comment. If the user requests an owner per row, use
`git blame -L<line>,<line>`.

Tag any comment without an upgrade path or trigger as `no-trigger`; do not guess
its intent. End with `<N> markers, <M> with no trigger.` If no markers exist,
answer exactly: `No ponytail: debt. Clean ledger.`

## Boundaries

Read and report only; make no changes. If the user asks to persist the result,
obtain authorization before writing a ledger file such as `PONYTAIL-DEBT.md`.
This is one-shot; `stop ponytail-debt` or `normal mode` reverts the mode.