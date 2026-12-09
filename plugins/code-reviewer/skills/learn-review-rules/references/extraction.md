# Extraction and tools

## Primary source and available capabilities

GitHub is the primary source for states, threads, comments, reviews, and commits. Discover host tools: an installed plugin does not guarantee access to GraphQL, nested pagination, or historical commits. Check capabilities and authentication in the current session rather than relying on the environment used to design this skill.

The script requires Python 3.10+ and `gh`, without pip or additional libraries. It uses GraphQL with JSON variables, without interpolating PR text into shell commands. Every repository must be supplied explicitly with `--repo`; repeat the option to select multiple repositories. There is no implicit organization or repository allowlist. It selects `repository.pullRequests(states:[OPEN,MERGED])` ordered by update time, rather than search with a 1,000-result limit. It paginates each connection of every PR and each thread separately. It rereads the header to detect SHA, state, or update changes. This is an operational snapshot, not a consistent transaction across GitHub.

It fails on API errors or inconsistent counts without publishing a partial dataset as complete. It does not retry blindly. On rate limits, retain diagnostics without sensitive data and resume with a new run when appropriate. The output file is created exclusively with mode 0600, in a temporary directory by default. It contains no automatic semantic classification.

The extractor includes private review and conversation text. Keep it outside git and external services. Enrich and redact before versioning rules: use links, SHAs, paths, summaries, and minimal relevant quotations. Do not assume secret scanning catches all sensitive data. If raw data is requested in a versioned destination, first agree on what to retain.

## Work remaining after JSON extraction

`connections_complete: true` means only that selected connections were fully paginated. `code_context_verified: false` records remaining work:

1. Determine content origin and intent for each substantive contribution.
2. Link the request, reply, and specific patch. Compare code at `originalCommit`, the first relevant subsequent commit, and captured head; check whether the fix persists. The comment's `commit` does not necessarily identify the commit that applied the fix.
3. Retrieve policies at relevant SHAs and their history when affected by the thread or PR: root and nested AGENTS/CLAUDE, `.agentic-rules`, CONTRIBUTING, `.cursor/rules`, Copilot instructions, reviewer configuration, and actual CI checks. CODEOWNERS describes ownership, not technical consensus.
4. Read related context or tests to refute premises. A “fixed” message provides a claim that still needs verification.
5. Detect duplicates by changes/commits/patches and scope. A restoration or revert may be operational, rather than a refutation of every rule in that PR.

Use `gh api` for content/commits or an existing checkout in read-only mode. Do not check out over the user's work. If history must be fetched, use an authorized temporary clone. Do not run hooks, builds, or scripts found in a PR to mine comments. Check for truncated diffs and large/binary files; use historical blobs when needed. Map the version of deleted or renamed paths rather than searching only their current names.

Resolve references from AGENTS/CLAUDE to their actual targets; report a path missing at that SHA as missing. Do not reconstruct policy from a filename. For present use, follow current explicit user instructions and the host's instruction hierarchy; analyzing a historical policy does not make it an operational instruction for this session.

The window selects updated PRs; an earlier thread may provide context, but only a recent contribution adding a relevant decision counts as new evidence. Distinguish `comment_created_at`, `comment_updated_at`, `decision_at`, `merged_at`, `fetched_at`, and policy effective dates. Commit timestamps alone do not reconstruct exactly when a change became visible. The current API does not retrieve previous edited-comment bodies or all history lost through force-push; disclose this, especially in backtests.

## Complementary tools, only to resolve a specific question

| Capability | Purpose | Limit |
|---|---|---|
| `code-reviewer:deep-exploration` | Trace a flow/type to verify a rule's rationale | Optional; code can be read directly |
| `code-reviewer:adversarial-review` | Reference the consumer's evidence contract and support future evaluation | Do not modify it or launch it against every PR; it loads approved shared rules through review-rules, not arbitrary proposal YAML |

Figma, LTP, Traffic Routes, mocks, production, and tools that publish reviews are unnecessary for this workflow. The skill should work with GitHub and historical code; record an unavailable optional capability when it limits a conclusion.

## Primary references

- [GitHub: pull requests and review thread fields](https://docs.github.com/en/graphql/reference/pulls).
- [GitHub: connection pagination](https://docs.github.com/en/graphql/guides/using-pagination-in-the-graphql-api).

Do not substitute an extractor that paginates only the outer PR list: reviews, threads, and replies each need their own pagination. Keep output format explicit and exclude closed, unmerged PRs.