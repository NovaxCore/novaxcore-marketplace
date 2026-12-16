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
request's merge into `main`. Its name follows the format
`backport/main_MM.dd.HH.mm.ss`, using UTC. The workflow uses the source merge
time and increments the seconds for each target so the branches have distinct
names.

The workflow adds an empty commit, allowing a pull request to be created even
when it has no file changes. Review and merge each backport pull request:

- If there are no conflicts, it can be merged after the repository's normal
  review and checks.
- If there are conflicts, resolve them on that pull request's backport branch,
  then complete the review and merge.

Backporting preserves work already present on the target branch. As a result,
`develop` and active releases can contain changes that are not yet in `main`.
A merge commit preserves the shared history from `main` in the target branch.

## Configuration and recovery

Under **Settings → Actions → General → Workflow permissions**, enable **Allow
GitHub Actions to create and approve pull requests**. Organization policies must
also allow this. The workflow requests `contents: write` and
`pull-requests: write`. Checks triggered by a pull request created with
`GITHUB_TOKEN` may require manual approval.

If a run fails, fix the reported problem and rerun it from the Actions tab. The
workflow skips existing backport pull requests and reuses a matching branch. If a
branch name belongs to a different backport, it stops instead of overwriting it;
resolve the collision before rerunning.

The workflow must be available when the merge is processed; it does not
automatically handle earlier merges. For an earlier merge, create a branch from
its resulting commit on `main`, add an empty commit with `git commit
--allow-empty`, push the branch, and open a pull request for each target.
