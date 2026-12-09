---
name: sync-review-rules
description: Discover persistent review-rule changes awaiting marketplace publication, prepare the shared defaults and version update, and publish when authorized. Use to resume deferred synchronization in another session or distinguish published rules from an outdated plugin cache.
---

# Synchronize review rules with the marketplace

Read [code-reviewer-rules](../code-reviewer-rules/SKILL.md) and [catalog lifecycle](../code-reviewer-rules/references/catalog-lifecycle.md). Resolve the catalog script from that skill's directory. Discovery and preparing a reviewable diff are part of this skill; commit/push follow the user's publication authorization. A request to check for pending changes alone does not authorize pushing them.

## Discover durable pending work

1. Run `status` using the persistent store. It works from any application repository and in a new session; no previous conversation is required. If a custom store was used, resolve that same path rather than inventing an empty replacement. Inspect `proposals/` for unapproved drafts separately: they are not pending approved updates and cannot be published as active rules.
2. Report `pending_publication`, conflicts, and `published_not_bundled`. If only the last exists, the recorded rules were published: suggest a marketplace/plugin refresh, not another publication. Missing state means bundled defaults only, not proof that another machine or another configured store has no changes.
3. Locate the actual `novaxcore-marketplace` source checkout from the current workspace, user-provided path, or available marketplace source configuration. Validate the catalogs and `plugins/code-reviewer` manifests. A plugin cache is not a source checkout. If the Git-backed marketplace has no local checkout, prepare an isolated temporary clone from the configured remote within the authorized scope. Do not guess the remote or modify the application repository.
4. Inspect branch, remote, dirty files, and the latest available remote revision. Preserve unrelated work. Use an isolated checkout when necessary. Fetch only the needed remote/ref; if unavailable, prepare what is possible and report that remote freshness is unverified before publishing.

## Reconcile and prepare

Run the installed script against the source checkout's bundle, using the same user store:

```bash
python3 scripts/catalog.py \
  --bundle /absolute/marketplace/plugins/code-reviewer/skills/code-reviewer-rules/references/default-rules.json \
  status
```

This detects conflicts with marketplace changes that the installed plugin may not yet contain. Reconcile conflicting rules through `update-review-rules`; do not overwrite a newer baseline or drop another user's rules. The source bundle may also contain unrelated, newly published rules; retain them.

Export a candidate bundle to a new temporary file with `export --out /absolute/new-file.json`, using that same source `--bundle`. Inspect its diff against the source defaults. Stage only approved, sanitized rule content, never the private state file, approval transcripts, raw reviews, or local paths. Check that the original approval covers each changed rule. Local publication records are bookkeeping, not proof that remote content still exists; when in doubt verify the recorded commit and current remote bundle.

Before replacing the source bundle, recheck its digest and local diff against the snapshot used to prepare the export; if either changed, reconcile and export again. Replace only the reviewed bundle and bump both `code-reviewer` plugin manifests above the source versions, preserving each host's version convention. Update documentation if behavior or usage changes. Existing marketplace catalog entries already discover the plugin's skills; a marketplace metadata version bump is not required for a plugin rule release.

Validate the bundle schema, effective rules, plugin manifests, and focused catalog tests. Present the exact diff and validation results. If publication is not authorized, leave the prepared diff and persistent pending state, give the checkout path and `code-reviewer:sync-review-rules` for resumption. Do not mark it published.

## Publish and record

When authorized, commit and push through the source checkout's normal workflow. Verify the resulting full commit against the intended remote/ref and verify the committed bundle contents. A local commit, failed push, or PR awaiting merge is not a published marketplace update. After a PR merges, verify the actual commit available on the marketplace's configured ref.

Only then record publication with the script pointed at the source bundle:

```bash
python3 scripts/catalog.py --bundle /absolute/source/default-rules.json \
  record-publication --snapshot /absolute/verified-published-default-rules.json \
  --commit <verified-full-commit-sha> --remote '<verified-remote-and-ref>'
```

The snapshot must be the bundle retrieved from that verified commit, not just the earlier export. The script requires an exact effective-rule match. If new local approvals occurred during publication, do not acknowledge the newer catalog as published; report the race and retain pending state for reconciliation. Do not discard overrides or reset the whole store to clear a warning.

Report the commit/ref, rule IDs/versions, remaining pending/conflicting IDs, and whether the installed plugin needs refreshing. Overrides remain durable and let old installations use local approved rules. After refresh, matching bundled rules naturally stop appearing as unpublished. No daemon, background network check, or cross-machine synchronization is implied.