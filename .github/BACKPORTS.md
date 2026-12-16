# Backports

Backports carry changes merged into `main` back to active development branches.
This repository follows a Gitflow-style process, using `main` as its production
branch.

## When a backport is created

When a pull request from a branch in this repository is merged into `main`, the
workflow creates backports if the source branch matches any of these patterns:

- `hotfix/*`
- `release/*`
- `revert-*`

For each qualifying merge, it opens a pull request into `develop` and one into
each `release/*` branch in this repository that has an open pull request. Each
target receives a separate backport branch and pull request.

## How backports work

Each backport branch starts at the commit resulting from the source pull
request's merge into `main`. Its name is `backport/<target>_MM.dd.HH.mm.ss`,
using the original merge time in UTC. For example, a merge on December 16 at
03:41:42 UTC produces `backport/develop_12.16.03.41.42` and, if active,
`backport/release/1.1_12.16.03.41.42`. All targets use the same timestamp,
regardless of their order or when the workflow is retried.

The workflow adds an empty commit, allowing a pull request to be created even
when it has no file changes. Review and merge each backport pull request:

- If there are no conflicts, it can be merged after the repository's normal
  review and checks.
- If there are conflicts, resolve them on that pull request's backport branch,
  then complete the review and merge.

Every backport must be merged into its target. If a production change needs
correction or reversal, merge a `hotfix/*` or `revert-*` pull request into
`main` and integrate its backports as well.

Closing a backport without merging leaves the target out of sync. The
workflow reports a failure on closure. Reopen the original pull request,
resolve any conflicts there and merge it. Restore its branch first if needed.

Backporting preserves work already present on the target branch. As a result,
`develop` and active releases can contain changes that are not yet in `main`.
A merge commit preserves the shared history from `main` in the target branch.

## Configuration and recovery

Under **Settings → Actions → General → Workflow permissions**, enable **Allow
GitHub Actions to create and approve pull requests**. Organization policies must
also allow this. The workflow requests `contents: write` and
`pull-requests: write`. Checks triggered by a pull request created with
`GITHUB_TOKEN` may require manual approval.

Each target runs as a separate job. If one fails, the others continue. Fix the
reported problem and rerun the failed jobs from the Actions tab.

- A retry skips an open or merged backport. A closed, unmerged backport
  fails that target's job and links to the original pull request.
- Keep the hidden `backport-source` marker in the pull request description.
  If the source cannot be verified, the job stops to avoid mistaking a
  timestamp collision for a successful backport.
- If no pull request exists, the job creates the branch if missing.
  It reuses an existing branch only if it still points to the expected empty
  commit on the source merge.
- If the branch has changed, the job fails for that target without overwriting
  any work. Inspect the branch and reopen the original pull request if you
  need to keep conflict resolutions.

The workflow must be available when the merge is processed; it does not
automatically handle earlier merges. For an earlier merge, create a branch from
its resulting commit on `main`, add an empty commit with `git commit
--allow-empty`, push the branch, and open a pull request for each target.
