# Schema and lifecycle

## Separate artifacts

The shared approved catalog is resolved by [code-reviewer-rules](../../code-reviewer-rules/SKILL.md) from bundled defaults and durable user overrides. Mining reads it and writes proposals under the persistent store's `proposals/<run-id>/`; it never silently changes which rules are effective. Legacy project-local `team-rules.yaml` files are additional evidence, not automatic shared activation. A user can select another proposal destination.

Each mining proposal includes schema version, run ID, `base_effective_sha256`, operations, and observations. Preserve IDs and current versions; deduplicate evidence references by ID rather than extraction date. [Catalog lifecycle](../../code-reviewer-rules/references/catalog-lifecycle.md) defines the executable JSON delta used by `update-review-rules`, with the full rule for each add/revise/retire operation. A concurrent base change requires reconciliation and approval of changed content. Keep candidate content separate from effective active rules.

Rule schema without fabricated evidence values:

```yaml
id: TEAM-ARCH-001
version: 1
status: candidate
dimension: maintainability
category: transport-boundary
statement: "When an adapter translates an HTTP response, it must expose a business exception to the domain because core must be transport-independent."
trigger: "A gateway/adapter propagating HTTP client errors is added or changed."
check:
  inspect: ["gateway contract", "adapter catch or mapper", "propagated exception and consumers"]
  violation: "An HTTP type/code crosses the interface into core without applicable translation."
  non_violation: "The adapter translates the error into a domain exception, and core knows only that exception."
  unknown_when: "The effective mapper or contract is unavailable."
scope:
  repositories: []  # Fill only with supported scopes before proposing.
  paths: []
  languages: [java]
exceptions: []  # Each exception needs its own condition, rationale, and evidence.
severity: important  # blocker | important | minor; compatible with adversarial-review.
severity_reason: "Couples the domain interface to transport. Not automatically a blocker."
confidence: limited  # limited | supported; explain the basis.
confidence_reason: "Structural example; no PR evidence yet."
rationale_source: explicit  # explicit | inferred | mixed
declarative_sources: []
evidence: []
counterevidence: []
support:
  independent_change_families: 0
  distinct_prs: 0
  explicit_human_decisions: 0
  repositories: 0
deterministic_owner: null
first_seen: null
last_supported_at: null
last_evaluated_at: null
review_due_at: null
supersedes: []
approval: null
```

This is a declarative example, NOT a valid mined rule ready for activation. Before emitting a real candidate, populate scope, provenance, and support. For PR evidence, include:

- `repository`, `pr_url`, `pr_state_at_capture`, thread ID/comment URLs, and path.
- `content_origin` and observable reason; `decision_at` and capture date.
- Before/after SHAs and captured head; file/symbol and comparison verifying the change.
- `outcome`, `acceptance`, `persists_at_head`, `rationale_source`, and limitations.
- Stable `change_family_id` for deduplication and links to releases/backports.

Declarative sources include path/URL, SHA/version, and applicability. Global instructions received from the user are a session declarative source; do not invent a PR for them. Summarize private quotations with links. Do not version people's names as authority criteria; author IDs may remain in private evidence to deduplicate decisions, without rankings.

## Thresholds and conflicts

The default threshold is a configurable heuristic, not derived from a paper: two independent families with verified evidence; or one explicit, technically supported case with limited support disclosed. Two reviewers do not substitute for independence. Count bots and humans separately when relevant. Distinguish adoption support from support for a general convention. A candidate can always be rejected after reviewing its rationale or counterexample.

Apparently opposing rules may be correct in different layers, languages, or versions. Compare conditions and scope before resolving them. Current applicable explicit instructions take operational precedence; if a PR accepted something different, record the discrepancy or demonstrated contextual exception. Recency and ownership are investigation clues, not automatic tiebreakers. Rejecting a false finding does not create an exception to a true rule. Do not mark a rule superseded solely because a new comment appeared.

## States and approval

Mining may label proposals `candidate`, `conflict`, or `superseded`; the effective shared store accepts only approved `active` or `retired` versions. `review_due` is an orthogonal currency indicator, not automatic deletion. When proposing revision of an active rule, preserve the active version in the store and present the new candidate version separately.

Mining ends with reviewable proposals. Activation/retirement/replacement requires later explicit approval of IDs and versions or a content digest. Save the decision, version, scope, and verifiable approval reference without fabricating a reviewer. Silence does not approve anything. Do not request approval to read sources or produce candidates already within the authorized scope.

Ninety days without support may set `review_due_at` for human review; it does not imply obsolescence or prove low adoption when the trigger did not occur. Relevant policy changes produce a reevaluation proposal for affected scopes. Do not rewrite historical rules to make them appear effective earlier.

## Integration with the reviewer

`adversarial-review` loads the effective shared catalog through `review-rules` before reviewing. Only approved active rules with matching scope apply; catalog context does not replace current user/repository instructions, exceptions, deterministic checks, or the finding evidence contract.

Mining does not edit the reviewer or activate candidates. To apply an approved proposal, use [update-review-rules](../../update-review-rules/SKILL.md). That skill stores approved versions durably and suggests [sync-review-rules](../../sync-review-rules/SKILL.md) to distribute them through the marketplace. A deferred publication remains discoverable from the same persistent store in another session. Application-specific evidence must keep its scope even though the catalog is globally accessible.