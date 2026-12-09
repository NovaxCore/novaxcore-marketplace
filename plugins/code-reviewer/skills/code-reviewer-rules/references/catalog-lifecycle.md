# Shared catalog lifecycle

## Storage and baseline

Bundled source: `code-reviewer-rules/references/default-rules.json`, schema version 1. It contains a positive `catalog_version`, purpose, and an ordered `rules` list. The current baseline contains eight shared criteria and six code-review protocol sections. The protocol introduction is `purpose`; the defaults are general unless an approved local update narrows a rule's scope.

User state: `~/.novaxcore/review-rules/state.json`, or the explicitly selected `NOVAXCORE_REVIEW_RULES_HOME` / `--state-dir`. `--state-dir` takes precedence over the environment variable. The same path is used by both clients. Reads do not initialize it; the first approved update creates a private user-owned directory and mode-0600 state. Do not redirect state into a cache or temporary directory to bypass permissions.

State holds per-ID overrides, the bundled rule digest each override was based on, approved proposal snapshots and their approval references, and publication metadata. Writes use an exclusive directory lock and atomic replacement; stale proposal digests and duplicate operations fail before mutation. A crash may leave `.write-lock`; establish that no process owns it before any explicit recovery. Read operations do not acquire the lock because they see complete old or new state files.

No temporary TTL applies to the catalog, approvals, or proposals. Raw PR captures remain separate private temporary artifacts. A private backup or deliberately configured synchronized store can transfer state across machines; plugin publication alone distributes the bundled rules, not private proposals or approval records.

## Effective rules and change detection

Canonical SHA-256 hashes use sorted JSON object keys, UTF-8, and compact separators. Effective-rule digests hash the complete rule list sorted by stable ID, including retired records; normalizing JSON indentation does not alter the digest. The approval digest hashes the entire proposal, including observations. Use `proposal-digest`, not a raw file checksum.

The effective catalog merges each override only when its captured base matches the installed bundled rule or the override already equals the bundle. Divergent changes to the same ID are conflicts. Unrelated bundle changes merge normally. Conflicts retain the bundled version for use and preserve the local version for explicit reconciliation; they must remain visible to the reviewer.

Status fields:

| Field | Meaning |
|---|---|
| `effective_sha256` | Current resolved rules, including retirements |
| `conflicts` | Local and bundled versions require reconciliation |
| `pending_publication` | Approved local rule versions differ from both this bundle and recorded publication |
| `published_not_bundled` | Local versions are recorded as published but this installed bundle differs |
| `last_publication` | Last locally recorded verified commit; not a live remote check |

A matching refreshed bundle needs no local reset. Applying a subsequent update creates a new pending digest. Publication acknowledgement neither deletes overrides nor approves new content. Run status against the latest source checkout as well as the installed bundle before publishing; local records cannot detect a remote revert or a change on another machine without reading that source.

## Proposal format

The interchange format is JSON so it works with Python's standard library on both clients. A mining report may retain YAML, but the executable update must contain its exact reviewed JSON representation. JSON is not automatically read from old project-local `team-rules.yaml` files.

Illustrative payload; replace the base digest and evidence with actual values before review:

```json
{
  "schema_version": 1,
  "base_effective_sha256": "<digest-from-read>",
  "operations": [
    {
      "operation": "add",
      "rule": {
        "id": "TEAM-ARCH-001",
        "version": 1,
        "status": "active",
        "scope": {
          "repositories": ["owner/application"],
          "paths": ["src/**"],
          "languages": ["java"]
        },
        "statement": "Adapters translate transport errors into business exceptions at the domain boundary.",
        "trigger": "An adapter or its gateway error contract changes.",
        "check": {
          "inspect": ["gateway", "adapter mapper", "consumers"],
          "violation": "A transport type leaks into the domain.",
          "non_violation": "Only a domain exception crosses the boundary."
        },
        "evidence": [],
        "exceptions": []
      }
    }
  ],
  "observations": []
}
```

This example is not an approved rule. The `active` target in an unapplied proposal is not activation. Before applying a mined rule, fill its scope, rationale, evidence, counterexamples, and other provenance required by `learn-review-rules`. Do not invent PR evidence for a directly requested user convention.

For `revise` or `retire`, provide `base_rule_version` in the operation and the complete replacement rule with version incremented exactly once from the highest effective or conflicting local version; `base_rule_version` still identifies the effective version being reconciled. `retire` requires `status: retired`; preserve the statement and reason as a tombstone, so retired versions remain traceable and are not accidentally resurrected. `revise` requires `active`. Reactivation is a new approved revision, never deletion of history. If an upstream bundle deletes a locally overridden ID instead of retiring it, the preserved local version is the reconciliation base for `revise` or `retire`; `add` cannot restart that known ID at version 1. One operation per ID is allowed.

Only `active` and `retired` target records are accepted by the executable store. Mining states such as `candidate`, `conflict`, and observations remain outside it until a specific update is approved. Scope requires a nonempty repositories list; `['*']` explicitly requests general scope. Paths and languages are optional nonempty lists. Stable IDs use uppercase letters, digits, and hyphens; additional fields from the learning schema are preserved.

## Approval and publication boundaries

Read and mine without an activation gate. To activate a concrete proposal, require human approval tied to exact IDs/versions and the digest of that content; preserve its reference. The CLI verifies digest/base/version consistency, not the identity or truth of an approval statement. An agent must never invent approval to satisfy CLI arguments.

`update-review-rules` activates locally after that approval and suggests `sync-review-rules`. Deferring publication leaves discoverable pending state on disk. New sessions can invoke sync without memory of the original conversation; they inspect the stored content and provenance. If a draft was never approved, it remains a proposal, not a pending active rule.

`export` creates a new bundle file exclusively and increments the source catalog version when its effective rules differ. It never edits a plugin cache, Git, or a marketplace. The sync skill prepares the source diff and plugin version bump, then publishes only within the authorized scope. `record-publication` requires a full verified commit, remote/ref reference, and snapshot equal to the current effective catalog. It is bookkeeping after verification, not a network or Git operation.