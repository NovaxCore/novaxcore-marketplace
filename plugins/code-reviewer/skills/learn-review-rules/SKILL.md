---
name: learn-review-rules
description: Extract and refine team rules from comments and changes in open or merged PRs. Use to learn conventions, update a rule catalog, or audit its evidence. Produces traceable proposals for review; does not review or modify PRs or change the review skill.
---

# Learn review rules

Learn defensible conventions with applicability conditions and counterexamples. An addressed suggestion does not by itself establish a general rule. Keep GitHub facts, technical inferences, and team decisions separate.

For a retrospective of exactly one completed implementation, use [learn-from-pr](../learn-from-pr/SKILL.md), which analyzes one merged PR across its full recoverable history without this workflow's date window.

## Scope and sources

Use only repositories the user explicitly selects with `--repo owner/name`; never infer repositories from a fixed allowlist, organization, checkout remote, or prior session. The default window is the last 30 days in UTC, all authors, and exclusively PRs whose current state is `OPEN` or `MERGED`. Repeat `--repo` to include multiple repositories.

Open PRs include drafts, which must be identified as provisional. Exclude closed, unmerged PRs. `mine` restricts authorship; it does not establish a team convention.

Read [code-reviewer-rules](../code-reviewer-rules/SKILL.md) for the effective shared catalog, its digest, conflicts, and persistent store. Read applicable instructions. A user-selected project catalog may be additional evidence; it is not automatically active in the shared store. Record repositories, window, author scope, SHAs, and actual coverage. Selection by `updatedAt` finds candidate PRs; only comments/decisions within the window provide new support. Preserve earlier context labeled as historical. A recent reply does not make an entire old thread new evidence.

## Extract and enrich

Read [extraction and tools](references/extraction.md). After the user explicitly selects repository scope, prefer the GitHub connector if it provides the required connections and metadata; otherwise use authenticated `gh` and [the extractor](scripts/fetch_reviews.py). Run from this skill's directory, or resolve the script relative to it:

```bash
python3 scripts/fetch_reviews.py --repo owner/repository
```

The command requires at least one explicit repository and prints the temporary path of the private JSON. Use `--since` with an ISO date/time to override the default window. Use `--pr` only with one explicit repository to select specific PRs; `--scope mine` filters authorship but does not expand repository scope.

Paginate PRs, reviews, conversations, threads, and each thread's comments. Reject partial GraphQL errors, incomplete counts, and detected snapshot drift. If an application fails, report partial scope; do not infer that it has no rules. Do not commit raw data.

For substantive threads, retrieve code from the original revision and relevant subsequent commits; read callers, types, guards, tests, and policies to verify the reasoning. An isolated `diffHunk` is insufficient. Use immutable SHAs, never today's `develop` as a substitute for reviewed code. History lost through force-push remains a limitation.

## Interpret evidence

Read [classification and causality](references/evidence.md). Preserve relevant questions, replies, and decisions, including those in general conversation and review bodies.

- Separate `actor_type` from `content_origin`: human, automated, mixed, or unknown. A `User` account can publish AI output. Record markers and human endorsement without inventing authorship.
- `isResolved`, `isOutdated`, review approval, and merge are independent signals. None proves acceptance of each comment.
- Identify outcomes with evidence: verified change, explicit agreement without change, justified rejection, informative, pending, or unknown. Do not infer blocking intent from time to approval.
- Derive a bounded, falsifiable principle, considering alternative explanations when ambiguous. Mark an unstated rationale as inferred. Do not impose an artificial number of hypotheses.
- Rejection based on a false premise refutes the original finding. Only an explicit contextual decision can justify an exception to a rule.

## Synthesize and compare

Read [schema and lifecycle](references/rules.md). Group by principle and conditions, with stable identities. Deduplicate repeated comments, bot reruns, releases, backports, and cherry-picks of the same change. Preserve links but count independent change families as support.

Each proposal contains an observable condition, action, rationale, verification that includes related context, valid counterexample, smallest supported scope, and acceptance/contradiction evidence. Separate confidence, technical impact, and the reviewer's blocking preference. Do not turn bot severity into team policy.

Compare against approved rules, applicable AGENTS/CLAUDE instructions, path-specific rules, and effective CI checks. Do not duplicate what an enabled linter already verifies; identify its owner. Do not infer a convention merely because a tool is unconfigured. User-provided rules are declarative sources, not fabricated historical support.

By default, propose `candidate` with two independent PR families and verified substantive evidence. A single case with an explicit decision and technical rationale may remain a candidate with limited support; disclose that limitation. Everything else remains an observation. Two people in one PR do not equal two independent changes.

Do not extend a rule across repositories just because they share an organization or team. Require evidence or applicable policy for each scope. For contradictions, first check version, scope, and conditions: many rules belong to different contexts. A current applicable directive governs present use; preserve historical disagreement. Recency, comment count, or reviewer identity alone does not settle a conflict. Escalate unresolved conflicts without silently choosing a winner.

## Deliver and approve

Under the persistent store's `proposals/<run-id>/` directory, write `rules.yaml`, `report.md`, and a provenance/coverage manifest unless the user selects another destination. Record that absolute path. Include the effective catalog digest as the proposal base; use JSON for the executable `update.json` described in [catalog lifecycle](../code-reviewer-rules/references/catalog-lifecycle.md). A legacy `.agents/review-rules/team-rules.yaml` may be read as additional scoped evidence but is not imported implicitly. Do not overwrite or activate existing rules, modify AGENTS, or change review instructions during mining.

The report includes candidate rules and observations, decisions/counterexamples, conflicts, insufficient evidence, proposed changes to existing rules, specific links, and extraction limits. Distinguish observations from inferences. Repeating a run with the same IDs must not duplicate support. Do not publish comments, resolve threads, or modify GitHub.

When the user wants to activate a proposal, hand it to [update-review-rules](../update-review-rules/SKILL.md), which requires approval of the exact content and persists local updates. It then suggests [sync-review-rules](../sync-review-rules/SKILL.md); deferred publication remains discoverable across sessions. Mining alone never activates rules. Activation is a later human decision on specific IDs and versions. No activity for 90 days only suggests a currency review; it does not deactivate, downgrade, or replace approved rules. A modified rule requires renewed approval. Do not equate absence of evidence with evidence of absence.

To assess whether the catalog improves reviews, follow [temporal evaluation](references/evaluation.md). Do not claim measured improvement from extraction or structural validation of this skill.