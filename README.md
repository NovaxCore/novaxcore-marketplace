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

### [PSD Editing](./plugins/psd-editing/)

Layered PSD/PSB inspection and editing without Photoshop, including portable Python helpers and manual mask handoffs. Authored by **MaxDecapitars**.

- `psd-editing` — inspect layers, assemble raster artwork, preserve editable content, prepare manual-edit copies, and integrate pixel-mask changes into the latest master.
- Includes pinned Python dependencies, technical references, and synthetic regression checks; no private assets or machine-specific paths.
- Advanced native text, vector, smart-object, and effect edits are documented workflows rather than a claim of full Photoshop parity.

### [Sync PR Stack](./plugins/sync-pr-stack/)

Preview and propagate changes through stacked GitHub pull requests and shared integration branches. Authored by **MaxDecapitars**.

- `sync-pr-stack` — discover dependencies, simulate merges locally and publish a reviewed plan on request.
- Requires Git 2.38+ and Python 3.10+. Keep each repository's configuration outside its working tree. See the [skill](./plugins/sync-pr-stack/skills/sync-pr-stack/SKILL.md) for setup and examples.

## Marketplace catalogs

Both marketplace catalogs currently list **ICM Architect**, **Ponytail**, **Code Reviewer**, **PSD Editing**, and **Sync PR Stack**.

- [Claude Code catalog](./.claude-plugin/marketplace.json)
- [Codex catalog](./.agents/plugins/marketplace.json)
