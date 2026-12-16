# Classification and causality

## Evidence unit

A thread can contain multiple requests, retractions, and outcomes. Split it into semantic units when needed, preserving comment IDs and chronology. A review with many findings is not many independent decisions. Remove only unambiguous noise; an author's reply without reviewer confirmation may contain valuable code or reasoning without proving consensus.

For each contribution, record the account (`User`, `Bot`, or null), content origin (`human`, `automated`, `mixed`, `unknown`) with an observable reason, intent, and whether it comes from the PR author. Bot markers, metadata HTML, signatures, and opt-out commands may reveal automation from a personal account. Do not classify by writing style alone. If origin is uncertain, do not count it as independent human endorsement.

A human reply applying an automated suggestion is evidence of local adoption, not a general rule. One hundred runs of the same automated reviewer on one PR provide one independent case for that principle.

## Intent and outcome

The taxonomy is operational, rather than a literal attribution to every standard: `issue`, `suggestion`, `question`, `nitpick`, `todo`, `decision`, `informative`, with `intent_source: explicit|inferred`. Additional original labels are allowed. Separate `blocking_signal: explicit|not_explicit|unknown` from technical severity. A `CHANGES_REQUESTED` review applies to the set; it does not establish that every comment is blocking. Silence and merge are not individual assent.

| Outcome | Required evidence | Insufficient evidence |
|---|---|---|
| `change_verified` | Request and semantically corresponding patch in identified commits; state whether it persists at head | `isOutdated`, “done,” resolution, or merge alone |
| `agreement_without_change` | Explicit agreement on a principle, explanation, or decision; rationale and scope | Thread resolution |
| `declined_with_reason` | Supported rejection or retraction, preserving reply/context | Absence of a code edit |
| `informative` | Clarified question or context without a demonstrated prescriptive rule | Labeling it a fix |
| `pending` | Explicitly outstanding request | `isResolved=false` alone |
| `unknown` | Insufficient information to attribute an outcome | Guessing from PR state |

Record `acceptance: explicit|inferred|unknown` separately, who expressed it, and in which comment. A verified fix may lack explicit acceptance; say so. Preserve `isResolved` and `isOutdated` as API facts. An open thread can have a fix, and a resolved thread can have been dismissed. A later-reverted improvement needs `persists_at_head: false` and a known/unknown reason.

## From case to rule

Classify the primary dimension: correctness, security, maintainability, performance, testing, reliability, or observability. Choose a concrete category; do not force study percentages onto team data. Secondary labels are optional.

Formulate: “When <condition>, do/do not <action>, because <rationale>.” Seek evidence that could invalidate it. A valid example for the user-provided architecture: when an adapter calls an HTTP client and its domain interface declares business exceptions, the adapter translates transport exceptions into domain exceptions. Inspect the gateway, catch/mapper, and actual propagation. Do not demand `try/catch` in every `@Service` or introduce HTTP dependencies into core to satisfy a text search.

A pattern of transport errors leaking into the domain may generalize. A quarantine threshold or strategy name does not extend to other applications without a contract. Distinguish desired intent, current implementation, local acceptance, and current policy.

## Sources and limits of the original proposal

[BitsAI-CR, section 3.4](https://arxiv.org/html/2501.15134v1) uses Outdated Rate as an aggregate proxy and acknowledges that it does not prove a comment caused the change. That metric does not justify labeling a GitHub thread as applied based on a boolean. Apply this lesson without transferring its percentages to the team.

[AutoCommenter](https://arxiv.org/abs/2405.13565) supports studying practices not covered by automated checks; it does not prescribe this skill's thresholds or lifecycle. [Conventional Comments](https://conventionalcomments.org/) provides useful intent vocabulary; do not invent explicit labels when the author did not use them.

Maintainability percentages and commercial claims from other reviewers are unnecessary to operate this skill and are not premises. Absence of a configuration file in git does not establish that teammates lack private instructions or an external reviewer. Describe only observable configuration.