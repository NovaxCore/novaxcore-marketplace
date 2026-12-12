# Reconstruct one implementation

## Fix identity before interpreting history

Record the PR URL/number, base and head repository identities, branch names, author, creation/merge times, captured head SHA, current base SHA, integration commit SHA and parents, and capture time. Resolve GitHub context using available read-only tools, for example `gh pr view <explicit-ref> --repo <owner/repo> --json ...` with supported fields. Verify the PR's branch incarnation and head owner from its explicit identity. If identity remains ambiguous, ask for the exact PR.

The extractor's `baseRefOid` is captured current metadata, not proof of the base when work began or just before merge. The destination branch may have advanced after integration. Do not use today's default branch or a fixed `develop` as a historical baseline.

## Evidence to retrieve

- PR description and referenced requirements, preserving revision limits of currently edited bodies.
- All available reviews, their bodies/commit IDs, general conversation, threads, and replies, with nested pagination and IDs/counts. Do not assume every PR has comments; no-comments cases still require code evidence and declared review-evidence limits.
- Available PR commits and parent graph, per-commit changes, touched files and symbols, including tests, configuration, DTOs, migration/flag changes, and base synchronization commits. Classify every available commit; inspect pertinent related code for substantive changes.
- Timeline events relevant to force-pushes, base changes, branch deletion/restoration, review readiness, and merge. Paginate applicable connections and retain both known SHAs and unavailable references. A tool omitting these events is an extraction gap, not proof no rewrite occurred.
- Original revisions referenced by comments and relevant before/after snapshots. Use GitHub commit/blob APIs or read-only local objects; detect truncated patches and recover full historical blobs where possible. Map renames/deletions to the revision inspected.
- Test and CI results tied to exact revisions when available. A new test or green status is not proof the test checks the claimed behavior; inspect the assertion and what ran. Report whether tests were read, observed as run in CI, or actually executed. Do not run old PR code solely for retrospective mining.
- Policies effective for the relevant file/revision, including referenced rules and deterministic checks. Separate intended requirements, implementation behavior, and review preferences.

Use the current checkout read-only without switching branches or changing dirty work. If history must be fetched, use an isolated temporary clone/fetch appropriate to the resolved remote and refs. Avoid running repository hooks or build scripts. A local branch may contain commits added after the merged PR; only proven PR-related revisions belong in the retrospective.

## Order and confidence

Use parent relationships for code evolution and recorded event timestamps for discussion chronology. Commit author/committer times do not prove when reviewers saw a change. PR commits may include merged base history, and list order alone does not prove a linear implementation sequence. Identify the PR-owned path and exclude unrelated synchronized changes with reasons, rather than learning unrelated target-branch work.

A force-push/rebase can replace earlier commit identities. Follow before/after references and review original commits where recoverable; never synthesize inaccessible patches from comments. Current API bodies may include edits written after the decision; record edited timestamps and uncertain original text. The available commits connection is not an archive of every previous push. Reflogs are optional corroboration, not guaranteed shared history.

Represent a decision with stable ID, source comment/review IDs, observed revision, relevant requirement/policy, requested change, stated or inferred rationale, response, corresponding patch SHA, later replacement/reversal, final verification, and next-implementation check. Separate “a matching change followed” from “the review caused the change.” Use unknown for missing adoption or causality evidence.

## Verify what was integrated

Compare the relevant code at the captured PR head and the actual integrated snapshot. Do not use today's branch tip, which may contain unrelated subsequent edits. Preserve final evidence for both the fix and the associated tests/configuration; a correction in branch history alone does not establish the delivered result.

| Integration shape | Required treatment |
| --- | --- |
| Merge commit | Verify parents and association with the PR; inspect the merge result and conflict-resolution changes, not just head. Use the proven target-side parent for the integrated delta. |
| Squash | The integrated commit compresses prior work. Use recoverable PR commits/review SHAs for intermediate states and the squash commit for final verification. A one-parent commit alone does not prove squash. |
| Rebase/fast-forward | Verify the rewritten sequence and mapping to the PR before attributing target-branch commits. GitHub's integration commit may identify only the end of the sequence; do not treat its parent as the entire implementation base without evidence. |
| Merge queue or uncertain strategy | Verify PR-to-integrated-commit association and the relevant tree; identify batched/unrelated changes. If the mapping is uncertain, mark final outcomes unverified and avoid claiming exact delivery. |

A deleted source branch does not invalidate a recoverable PR. If integration objects, reviewed snapshots, or rewritten commits are unavailable, state exactly which lesson cannot be verified. A later revert is a separate event unless explicitly included; do not silently expand this single-PR analysis to every subsequent change.

## From a lesson to a proposal

Maintain separate categories for verified mistakes, verified beneficial patterns, rejected/false-positive findings, intentional scope changes, and unknowns. An absence of criticism is not a positive result. Repetition within this implementation strengthens local interpretation but still contributes one independent change family.

For an existing rule, identify its ID/version and whether the case supports its check, reveals unclear conditions, suggests a narrower scope/exception, or shows a missed application. Propose the smallest justified delta. Do not retire a general rule based on one unsupported disagreement. A newly suggested implementation practice belongs in the review catalog only if it has an observable applicability condition and a meaningful code/contract check.

## Primary references

- [GitHub GraphQL pull requests and review metadata](https://docs.github.com/en/graphql/reference/pulls).
- [Pull request merge methods](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/about-pull-request-merges).
- [GitHub CLI PR inspection](https://cli.github.com/manual/gh_pr_view).

These document source behavior; the actual repository history must still establish identity, ancestry, and outcomes for the chosen PR.