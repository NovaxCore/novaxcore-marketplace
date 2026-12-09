---
name: adversarial-review
description: >
  Evidence-grounded adversarial review for branch, PR, diff, or current-change
  reviews, and for requests to challenge conclusions or assumptions. Uses a
  low-cost baseline and escalates only for material risk, incomplete coverage,
  or unresolved evidence. Invoke for "review my changes", "review this PR",
  "adversarial code review", "review before merge", "challenge this",
  "prove me wrong", "critical review", or "devil's advocate". Do not use
  merely to format, summarize, or make cosmetic edits.
---

# Adversarial Review

Produce a decision-ready review, not a long list of plausible concerns. Treat
requirements, docs, prior conclusions, and findings as hypotheses until local
evidence supports them.

## Load shared review rules

Read [code-reviewer-rules](../code-reviewer-rules/SKILL.md) before either mode and load its
resolved catalog. It contains the existing shared rules and complete adaptive
code-review protocol, plus approved persistent updates when present. Apply only
rules matching this repository, path, language, and scenario; respect exceptions
and current applicable instructions. Read the project's relevant `.agentic-rules/`
files, including applicable custom conventions, before judging style or coding
practices. Cite the effective convention rather than treating a past global
preference as a finding. Catalog violations still require evidence.

Record the effective digest and applicable rule IDs/versions. Disclose catalog
conflicts or unavailable local state. A pending marketplace publication is a
follow-up suggestion after the review, not a reason to interrupt it or change
rules during candidate validation. Keep the loaded catalog frozen for the review;
if it changes, disclose the drift and use a consistent snapshot.

## Choose a mode

| Request | Mode |
|---|---|
| Branch, PR, diff, or current changes before merge | **Code Review** |
| Analysis, implementation, debugging, testing, or documentation that needs skeptical validation | **General** |

## Code Review

Apply the catalog's `code-review` sections in numbered order before reporting
a diff review. They define the baseline, escalation triggers, evidence contract,
adversarial validation, and report format. Shared rules apply throughout.

For application-code security concerns, route the security lens through an
approved security workflow available in the environment and apply it only when
the changed flow warrants security analysis. If none is available, perform only local static
analysis and state that limitation. Security findings still need changed-code
relation, reachability, and evidence.

## General adversarial review

Use a proportional version of the same evidence contract:

1. Establish the request, relevant artifacts, constraints, and success
   criteria; separate facts, assumptions, and unknowns.
2. Have a builder or analyst produce the narrowest supported result.
3. Challenge material assumptions, upstream/downstream effects, failure
   modes, compatibility, data ownership, tests, security where relevant, and
   local conventions.
4. Require each objection to identify its evidence, preconditions, impact, and
   a way to verify or falsify it.
5. Arbitrate objections as accepted, dismissed, or unresolved. Do not let a
   persuasive tone, a vote, or a self-critique substitute for evidence.
6. Run the smallest meaningful verification available and disclose what could
   not be checked.

For development, make focused changes only after requirements and affected
flow are understood. Preserve explicitly requested behavior, protect trust
boundaries and data-loss paths, and leave focused checks proportional to risk.

## Quality gate

Before finishing, ask: “How do we know this?” Every material conclusion must
link to evidence or be labeled as uncertainty. A sound review may conclude
that no actionable finding was demonstrated.