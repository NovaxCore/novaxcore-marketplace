---
name: update-review-rules
description: Apply explicitly approved additions, revisions, or retirements to the persistent shared review-rule catalog. Use after learn-review-rules, learn-from-pr, or a direct rule-change request; preserves versions and detects stale proposals without editing plugin caches.
---

# Update approved review rules

Read [code-reviewer-rules](../code-reviewer-rules/SKILL.md) and its [catalog lifecycle](../code-reviewer-rules/references/catalog-lifecycle.md). Use its catalog script, resolved from that skill's directory. Updates live in the persistent user store and are immediately available to later reviews and sessions using that store.

1. Read the effective catalog and publication status. Inspect the requested rules or mining proposal, evidence, scope, exceptions, and conflicts. Existing global rules are general; learned application conventions retain their supported scope. Do not broaden a rule merely to make it globally accessible.
2. Prepare an `update.json` with the current `base_effective_sha256` and concrete `add`, `revise`, or `retire` operations. Include all approved rule content and provenance; do not copy private raw datasets into the catalog. Preserve stable IDs and increase changed versions by one from the highest effective or conflicting local version. Keep proposal artifacts in a unique directory under the persistent store's `proposals/` unless the user chooses another destination.
3. Show the exact changes, affected versions/scopes, and proposal digest. Obtain explicit approval of that content. A prior approval in this conversation is sufficient only if it identifies this unchanged content; approval of mining or a tag alone is not approval to activate rules. If approval is missing, leave a reviewable proposal and stop before applying it. Cite this skill's explicit approval requirement when explaining the pause.
4. Apply only the approved content:

```bash
python3 scripts/catalog.py proposal-digest /absolute/path/update.json
python3 scripts/catalog.py apply /absolute/path/update.json \
  --approved-sha256 <approved-proposal-digest> \
  --approval-reference '<conversation or review reference identifying approval>'
```

The script checks content digest, effective base, operation, and rule versions, then atomically saves local overrides and an approval record. The reference records evidence supplied by the workflow; the script cannot independently authenticate human approval. Never manufacture it. Concurrent changes require reconciliation and approval of the changed proposal. If a write lock exists, report it; do not delete another session's lock.

5. Read back the affected IDs and versions. Report the persistent location, effective digest, and `pending_publication`. Suggest `code-reviewer:sync-review-rules` to publish approved rules into the marketplace. If publication is deferred or declined, leave state intact and explicitly give that skill name so another session can find and publish pending changes. A local update remains usable before publication; it does not distribute to another machine by itself.

Do not commit, push, publish reviews, change AGENTS, or edit plugin caches as part of local activation. Marketplace publication is a separate operation handled by the sync skill within the user's authorized scope.