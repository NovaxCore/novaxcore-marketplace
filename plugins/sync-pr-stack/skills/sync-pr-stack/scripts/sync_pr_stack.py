#!/usr/bin/env python3
"""Preview GitHub PR stack updates, or publish one reviewed plan."""
import argparse
import hashlib
import http.client
import json
import re
import subprocess
import sys
import tempfile
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from stack_github import git, repository, snapshot, token


def read_config(path, repo):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate configuration key {key!r}.")
            result[key] = value
        return result

    config = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(config, dict) or set(config) != {"repository", "base", "headPrefixes", "auxiliaries"}:
        raise ValueError("Expected repository, base, headPrefixes and auxiliaries in the local config.")
    if config["repository"] != repo:
        raise ValueError("The configured repository must match origin exactly.")
    prefixes = config["headPrefixes"]
    if (not isinstance(prefixes, list) or not prefixes or
            any(not isinstance(p, str) or not p.endswith("/") or p == "/" for p in prefixes)):
        raise ValueError("Specify allowed branch prefixes such as feature/.")
    if not isinstance(config["base"], str) or not isinstance(config["auxiliaries"], dict):
        raise ValueError("Specify a base branch and an object of auxiliary branches.")
    for name, numbers in config["auxiliaries"].items():
        if (not isinstance(numbers, list) or len(numbers) < 2 or
                any(type(n) is not int or n < 1 for n in numbers) or len(set(numbers)) != len(numbers)):
            raise ValueError(f"Expected at least two distinct positive PR numbers for {name!r}.")
    return config


def walk(roots, edges):
    """Collect the nodes reachable from roots, even when an edge leads back to a visited node."""
    seen = set(roots)
    pending = list(seen)
    while pending:
        for neighbor in edges.get(pending.pop(), ()):
            if neighbor not in seen:
                seen.add(neighbor)
                pending.append(neighbor)
    return seen


def graph(config, default, pulls, selected):
    """Compute direct dependencies. A merged parent is a pinned SHA, never a deleted branch."""
    base, aux = config["base"], config["auxiliaries"]
    prefixes = tuple(config["headPrefixes"])
    protected = {base, default, "master", "main", "develop"}
    parents, numbers, merged, notices = {}, {}, {}, {}
    open_heads = {pr.head for pr in pulls.values() if pr.state == "OPEN"}
    for pr in sorted(pulls.values(), key=lambda p: p.number):
        if pr.state != "OPEN" or not pr.head.startswith(prefixes) or pr.head in protected:
            continue
        if pr.head in parents or pr.head in aux:
            raise ValueError(f"Ambiguous PR head or auxiliary {pr.head!r}.")
        parents[pr.head] = [pr.base]
        numbers[pr.head] = pr.number
    for name, ids in aux.items():
        if name in protected or name in open_heads or not name.startswith(prefixes):
            raise ValueError(f"Unsafe auxiliary target {name!r}.")
        if not any(name in deps for deps in parents.values()):
            notices[name] = f"{name} has no managed child. Review the local configuration."
            continue
        parents[name] = []
        for n in ids:
            pr = pulls[n]
            if pr.state == "OPEN" and pr.head in numbers:
                parents[name].append(pr.head)
            elif pr.state == "MERGED" and pr.merge and re.fullmatch("[0-9a-f]{40}", pr.merge):
                merged[n] = pr.merge
                parents[name].append(n)
            else:
                # An unresolved edge blocks this stack without blocking a separate --pr selection.
                parents[name].append(n)
        if all(n in merged for n in ids):
            notices[name] = (f"All parents of {name} merged. Review retargeting its children to {base} "
                             "and retiring the unused auxiliary manually.")
            parents[name] = [base]

    children = {}
    for name, deps in parents.items():
        for parent in deps:
            children.setdefault(parent, []).append(name)
    if selected is None:
        # Configured joins still need validation if a parent is missing or cyclic.
        candidates = walk({base, *aux}, children) & parents.keys()
        active = {name for name in candidates if name in children or parents[name] != [base]}
    else:
        if selected not in numbers.values() and selected not in merged:
            raise ValueError(f"PR #{selected} is outside this stack.")
        # An explicit PR can stand alone. After handoff, merged parents only appear in the config.
        roots = {selected if selected in merged else pulls[selected].head}
        roots.update(name for name, ids in aux.items() if selected in ids)
        active = walk(roots, children) & parents.keys()

    # Validate all required ancestors, including co-parents, without selecting their other children.
    required = walk(active, parents)
    scoped = {name: deps for name, deps in parents.items() if name in required}
    try:
        order = list(TopologicalSorter(scoped).static_order())
    except CycleError as exc:
        raise ValueError("Dependency cycle in stack. Check PR bases and local configuration.") from exc
    reachable = {base, *merged}
    for name in order:
        if name in parents and set(parents[name]) <= reachable:
            reachable.add(name)
    for name in aux.keys() & active:
        if name not in reachable:
            raise ValueError(f"{name} has a closed or unresolved parent. Check PRs {aux[name]} and {base!r}.")
    if selected is not None and not active <= reachable:
        raise ValueError(f"PR #{selected} has no managed path to {base!r}.")
    targets = {k: parents[k] for k in order if k in active and k in reachable and k in parents}
    if selected is not None and not targets:
        raise ValueError(f"No managed branches for PR #{selected}.")
    # All-merged auxiliaries now depend on base, but their merge SHAs still need verification.
    merged = {n: merged[n] for name in targets for n in aux.get(name, []) if n in merged}
    notices = [text for name, text in notices.items() if selected is None or name in targets]
    return targets, {k: v for k, v in numbers.items() if k in targets}, merged, notices


def branch_set(targets, base):
    return {base, *targets, *(p for deps in targets.values() for p in deps if isinstance(p, str))}


def live_tips(names, pulls):
    """Require consistent live observations for branches used by this plan."""
    tips = {}
    for pr in pulls.values():
        if pr.state != "OPEN":
            continue
        for name, oid in ((pr.head, pr.oid), (pr.base, pr.base_oid)):
            if name not in names:
                continue
            if not isinstance(oid, str) or not re.fullmatch("[0-9a-f]{40}", oid):
                raise RuntimeError(f"{name} is unavailable on PR #{pr.number}. "
                                   "Check the branch and run the preview again.")
            if tips.setdefault(name, oid) != oid:
                raise RuntimeError(f"{name} has conflicting targets during PR discovery. Run the preview again.")
    return tips


def verify_tips(heads, observed, phase):
    for name, oid in observed.items():
        if heads[name] != oid:
            raise RuntimeError(f"{name} moved {phase}. Run the preview again.")


def fetch(directory, remote, names, pulls):
    expected = live_tips(names, pulls)
    specs = []
    for name in sorted(names):
        ref = "refs/heads/" + name
        if git(directory, "check-ref-format", ref, accepted=(0, 1)).returncode:
            raise ValueError(f"Invalid Git branch {name!r}.")
        specs.append(f"{ref}:{ref}")
    git(directory, "fetch", "--no-tags", "--no-recurse-submodules", "--stdin", remote,
        data="\n".join(specs) + "\n", timeout=300)
    heads = {}
    lines = git(directory, "for-each-ref", "--format=%(refname:strip=2) %(objectname)", "refs/heads/").stdout
    for line in lines.splitlines():
        name, oid = line.split(" ")
        heads[name] = oid
    if set(heads) != names:
        raise RuntimeError("Missing or ambiguous branch in fetched snapshot.")
    verify_tips(heads, expected, "during discovery")
    return heads


def ancestor(directory, older, newer):
    return git(directory, "merge-base", "--is-ancestor", older, newer, accepted=(0, 1)).returncode == 0


def integrate(directory, current, incoming, message):
    if ancestor(directory, incoming, current):
        return current, []
    if ancestor(directory, current, incoming):
        return incoming, []
    result = git(directory, "merge-tree", "--write-tree", "--name-only", "-z",
                 current, incoming, accepted=(0, 1))
    tree, *details = result.stdout.split("\0")
    if result.returncode:
        files = details[:details.index("")] if "" in details else details
        return None, files or ["(unclassified merge conflict)"]
    commit = git(directory, "commit-tree", tree, "-p", current, "-p", incoming,
                 "-m", message).stdout.strip()
    return commit, []


def simulate(directory, targets, heads, merged, base, numbers):
    for n, oid in merged.items():
        if not ancestor(directory, oid, heads[base]):
            raise ValueError(f"Merge of #{n} is not in {base}. Review its base before syncing.")
    tips = {**heads, **merged}
    changes, blocked, report = {}, set(), []
    for name, deps in targets.items():
        label = f"#{numbers[name]} {name}" if name in numbers else name
        failed = [p for p in deps if p in blocked]
        if failed:
            blocked.add(name)
            report.append(f"BLOCKED   {label} <- {', '.join(failed)}")
            continue
        current = tips[name]
        sources = []
        for parent in deps:
            source = f"#{parent}" if isinstance(parent, int) else parent
            updated, conflicts = integrate(directory, current, tips[parent],
                                           f"Merge {source} into {name}")
            if conflicts:
                blocked.add(name)
                report.append(f"CONFLICT  {label} <- {source} {json.dumps(conflicts, ensure_ascii=True)}")
                break
            if updated != current:
                sources.append(source)
            current = updated
        if name in blocked:
            continue
        if current == tips[name]:
            report.append(f"CURRENT   {label}")
            continue
        if not all(ancestor(directory, tips[p], current) for p in [name, *deps]):
            raise RuntimeError(f"Inheritance verification failed for {name}.")
        tips[name] = changes[name] = current
        report.append(f"UPDATE    {label} <- {', '.join(sources)}")
    return changes, blocked, report


def plan_id(directory, config, selected, targets, heads, merged, report, changes):
    # The same merge can produce a different commit timestamp on the next invocation.
    trees = {name: git(directory, "rev-parse", oid + "^{tree}").stdout.strip()
             for name, oid in changes.items()}
    payload = [config, selected, targets, heads, merged, report, trees]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def remote_heads(directory, remote, heads):
    lines = git(directory, "ls-remote", "--heads", remote).stdout.splitlines()
    refs = {ref.removeprefix("refs/heads/"): oid for oid, ref in (line.split("\t") for line in lines)}
    return {name: refs.get(name) for name in heads}


def publish(directory, remote, heads, changes):
    if not changes:
        raise ValueError("No branch updates to publish.")
    leases, specs = [], []
    for name, oid in changes.items():
        # Exact leases also reject a concurrent deletion. Only allow fast-forward updates.
        if not ancestor(directory, heads[name], oid):
            raise ValueError(f"Refusing a non-fast-forward update to {name}.")
        ref = "refs/heads/" + name
        leases.append(f"--force-with-lease={ref}:{heads[name]}")
        specs.append(f"{oid}:{ref}")
    if remote_heads(directory, remote, heads) != heads:
        raise RuntimeError("A remote branch moved. Run the preview again.")
    try:
        git(directory, "push", "--atomic", "--no-follow-tags", "--recurse-submodules=no",
            *leases, remote, *specs, timeout=300)
        actual = remote_heads(directory, remote, heads)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Push or verification failed. Inspect remote heads and branch protections "
                           "before retrying.") from exc
    if actual != {**heads, **changes}:
        raise RuntimeError("Remote state changed after push. Verify the stack before continuing.")


def prepare(directory, repo_dir, pushing):
    git(directory, "init", "--bare", "--quiet")
    # A bare repo has no checkout. Disable template hooks and keep preview identity local.
    git(directory, "config", "core.hooksPath", str(directory / "disabled-hooks"))
    for key, fallback in (("user.name", "Stack preview"), ("user.email", "preview@example.invalid")):
        value = git(repo_dir, "config", "--get", key, accepted=(0, 1)).stdout.strip() if pushing else fallback
        if not value or "\n" in value:
            raise ValueError("Set your Git name and email before publishing.")
        git(directory, "config", key, value)


def run(args):
    repo_dir = args.repo.resolve()
    remote, repo = repository(repo_dir)
    file = args.config or Path.home() / ".novaxcore" / "pr-stack" / (repo + ".json")
    config = read_config(file, repo)
    configured = {n for group in config["auxiliaries"].values() for n in group}
    access = token(repo_dir, repo, remote)
    default, pulls = snapshot(access, repo, configured)
    targets, numbers, merged, notices = graph(config, default, pulls, args.pr)
    print(f"{repo} | {config['base']} | {len(targets)} managed branches")
    for notice in notices:
        print(f"REVIEW    {notice}")
    if not targets:
        if args.push:
            raise ValueError("The selected plan has no remaining branches.")
        return 0
    with tempfile.TemporaryDirectory(prefix="sync-pr-stack-") as tmp:
        directory = Path(tmp)
        prepare(directory, repo_dir, bool(args.push))
        base = config["base"]
        heads = fetch(directory, remote, branch_set(targets, base), pulls)
        changes, blocked, report = simulate(directory, targets, heads, merged, base, numbers)
        print(*report, sep="\n")
        print(f"{len(changes)} update(s), {len(blocked)} blocked (including conflicts).")
        plan = plan_id(directory, config, args.pr, targets, heads, merged, report, changes)
        if args.push:
            if args.push != plan:
                raise ValueError("The plan changed. Review a new preview before publishing.")
            latest_default, latest = snapshot(access, repo, configured)
            if latest_default != default or graph(config, latest_default, latest, args.pr) != (
                    targets, numbers, merged, notices):
                raise RuntimeError("PR metadata changed. Review a new preview before publishing.")
            verify_tips(heads, live_tips(heads, latest), "before publication")
            publish(directory, remote, heads, changes)
            for name, oid in changes.items():
                print(f"PUSHED    {name} {oid}")
        elif changes:
            print(f"Preview only. To publish the UPDATE rows, repeat with --push {plan}")
        else:
            print("Preview only. Nothing to publish.")
    return 2 if blocked else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Local Git checkout (default: current directory)")
    parser.add_argument("--config", type=Path, help="Path to trusted local JSON config")
    parser.add_argument("--pr", type=int, help="Select one PR (including a standalone PR) and its descendants")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Preview only (default)")
    mode.add_argument("--push", metavar="PLAN", help="Publish only the reviewed plan matching this ID")
    args = parser.parse_args()
    if args.pr is not None and args.pr < 1:
        parser.error("--pr must be positive")
    try:
        return run(args)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, http.client.HTTPException,
            subprocess.TimeoutExpired) as exc:
        print(f"Stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
