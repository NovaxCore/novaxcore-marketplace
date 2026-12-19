"""Read a consistent set of GitHub PR metadata using local Git credentials."""
import http.client
import json
import os
import re
import subprocess
from dataclasses import dataclass


def git(directory, *args, data=None, accepted=(0,), timeout=90):
    # Never inherit a hook's repository, index or object storage in the scratch repo.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    # Pass literal LF to Git's --stdin protocols on Windows as well as Unix.
    proc = subprocess.run(["git", *args], cwd=directory, env=env,
                          input=data.encode() if data is not None else None,
                          capture_output=True, timeout=timeout)
    proc.stdout = proc.stdout.decode("utf-8", errors="replace")
    if proc.returncode not in accepted:
        # Git diagnostics and credential-helper output can contain private data.
        raise RuntimeError(f"git {args[0]} failed (exit {proc.returncode}). Check access and Git configuration.")
    return proc


def repository(directory):
    def url(*options):
        lines = git(directory, "remote", "get-url", *options, "--all", "origin").stdout.splitlines()
        if len(lines) != 1:
            raise ValueError("Expected exactly one origin URL for fetch and push.")
        return lines[0]

    remote = url()
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                         r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?", remote)
    if not match or remote != url("--push") or any(p in (".", "..") for p in match[1].split("/")):
        raise ValueError("Use matching, credential-free GitHub.com origin URLs for fetch and push.")
    return remote, match[1]


def token(directory, repo, remote):
    for key in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(key):
            return os.environ[key]
    if remote.startswith("https:"):
        answer = git(directory, "credential", "fill",
                     data=f"protocol=https\nhost=github.com\npath={repo}.git\n\n", accepted=(0, 128))
        if not answer.returncode:
            for line in answer.stdout.splitlines():
                if line.startswith("password=") and line[9:]:
                    return line[9:]
    raise RuntimeError("Authenticate Git over HTTPS or provide GH_TOKEN for read access to GitHub PRs.")


@dataclass(frozen=True)
class Pull:
    """The two branch OIDs are live Ref targets, absent when the ref is unavailable."""

    number: int
    head: str
    base: str
    oid: str | None
    base_oid: str | None
    state: str = "OPEN"
    merge: str | None = None


# PR-associated headRefOid/baseRefOid can outlive a branch or lag behind its tip.
FIELDS = """number headRefName baseRefName state
            headRef { target { oid } } baseRef { target { oid } }
            headRepository { nameWithOwner } mergeCommit { oid }"""


def query(access, document, variables):
    connection = http.client.HTTPSConnection("api.github.com", timeout=45)
    try:
        connection.request("POST", "/graphql",
                           json.dumps({"query": document, "variables": variables}),
                           {"Authorization": "Bearer " + access, "User-Agent": "sync-pr-stack",
                            "Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"GitHub API returned HTTP {response.status}. Check credentials and rate limits.")
        payload = json.load(response)
    finally:
        connection.close()
    if payload.get("errors") or not (payload.get("data") or {}).get("repository"):
        raise RuntimeError("GitHub could not return complete PR data. Check repository access.")
    return payload["data"]["repository"]


def snapshot(access, repo, configured, request=query):
    """Follow every page. Also resolve closed or merged auxiliary parents by number."""
    owner, name = repo.split("/")
    variables = {"owner": owner, "name": name, "after": None}
    extras = " ".join(f"p{n}:pullRequest(number:{n}){{{FIELDS}}}" for n in sorted(configured))
    document = """query($owner:String!, $name:String!, $after:String) {
      repository(owner:$owner, name:$name) {
        nameWithOwner defaultBranchRef {name}
        pullRequests(first:100, after:$after, states:OPEN) {
          totalCount pageInfo { hasNextPage endCursor } nodes { """ + FIELDS + """ }
        } """ + extras + """
      }
    }"""
    pulls, seen, cursors = {}, set(), set()
    expected = default = None
    while True:
        result = request(access, document, variables)
        if result["nameWithOwner"].casefold() != repo.casefold():
            raise ValueError("Repository changed. Check origin and configuration.")
        page = result["pullRequests"]
        if expected is None:
            expected = page["totalCount"]
            default = result["defaultBranchRef"]["name"]
        if page["totalCount"] != expected or default != result["defaultBranchRef"]["name"]:
            raise RuntimeError("Repository changed during pagination. Run the preview again.")
        for row in page["nodes"]:
            number = row["number"]
            if number in seen:
                raise RuntimeError("Duplicate PR during pagination. Run the preview again.")
            seen.add(number)
            if (row.get("headRepository") or {}).get("nameWithOwner", "").casefold() != repo.casefold():
                continue
            pulls[number] = parse_pull(row)
        info = page["pageInfo"]
        if not info["hasNextPage"]:
            break
        cursor = info["endCursor"]
        if not cursor or cursor in cursors:
            raise RuntimeError("Invalid GitHub pagination cursor.")
        cursors.add(cursor)
        variables["after"] = cursor
    if len(seen) != expected:
        raise RuntimeError("Incomplete PR list. Run the preview again.")
    for number in configured:
        row = result.get(f"p{number}")
        if not row or (row.get("headRepository") or {}).get("nameWithOwner", "").casefold() != repo.casefold():
            raise ValueError(f"Parent #{number} must belong to this repository.")
        pr = parse_pull(row)
        if pr.number != number or (pr.state == "OPEN" and pulls.get(number) != pr) or (
                pr.state != "OPEN" and number in seen):
            raise RuntimeError(f"Parent #{number} changed. Run the preview again.")
        pulls[number] = pr
    return default, pulls


def parse_pull(row):
    def target_oid(ref):
        return ((ref or {}).get("target") or {}).get("oid")

    merge = (row.get("mergeCommit") or {}).get("oid") if row["state"] == "MERGED" else None
    return Pull(row["number"], row["headRefName"], row["baseRefName"],
                target_oid(row["headRef"]), target_oid(row["baseRef"]), row["state"], merge)
