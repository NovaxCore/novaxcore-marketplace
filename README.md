# NovaxCore Marketplace

Reusable plugins and agent skills for **Codex** and **Claude Code**.

## Plugins

### [ICM Architect](./plugins/icm-architect/)

Designs or restructures processes, knowledge bases, repositories, and vaults into auditable ICM workspaces, using folder structure to guide agent context. Includes reusable templates and optional scripts for link checks, indexes, visualizations, and source-quote verification.

### [Code Reviewer](./plugins/code-reviewer/)

Workflows for evidence-based code review, deeper code exploration, and review-rule management.

Skills:

- `adversarial-review` — review diffs and challenge assumptions.
- `deep-exploration` — trace flows, dependencies, and technical debt.
- `review-rules` — read the shared review catalog.
- `learn-review-rules` — analyze review history for candidate rules.
- `learn-from-pr` — retrospect one explicitly selected merged PR.
- `update-review-rules` and `sync-review-rules` — apply approved rule changes and publish them when authorized.

PR-learning workflows require an explicitly selected repository and PR scope. Rule changes require approval; marketplace publication requires authorization.

### [Ponytail](./plugins/ponytail/)

A focused development workflow that favors simple, minimal solutions and challenges over-engineering.

Skills:

- `ponytail` — apply the simplicity-first development approach.
- `ponytail-review` — identify over-engineering in changes.
- `ponytail-audit` — audit a repository for removable complexity.
- `ponytail-debt` — collect `ponytail:` comments into a debt ledger.
- `ponytail-help` — show Ponytail modes and skills.

## Marketplace catalogs

Both marketplace catalogs currently list **ICM Architect**, **Ponytail**, and **Code Reviewer**:

- [Claude Code catalog](./.claude-plugin/marketplace.json)
- [Codex catalog](./.agents/plugins/marketplace.json)
