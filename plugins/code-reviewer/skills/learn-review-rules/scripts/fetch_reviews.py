#!/usr/bin/env python3
"""Read-only GitHub extraction. Requires Python 3.10+ and authenticated gh."""
import argparse
import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

RULES_CATALOG_PATH = (
    Path(__file__).resolve().parents[3] / "skills" / "review-rules" / "scripts" / "catalog.py"
)
catalog_spec = importlib.util.spec_from_file_location("review_rules_catalog", RULES_CATALOG_PATH)
if catalog_spec is None or catalog_spec.loader is None:
    raise ImportError(f"Could not load review-rules security helpers from {RULES_CATALOG_PATH}")
rules_catalog = importlib.util.module_from_spec(catalog_spec)
catalog_spec.loader.exec_module(rules_catalog)

ACTOR = "author{login __typename}"
HEADER = """id number title url state isDraft createdAt updatedAt mergedAt
headRefOid baseRefOid baseRefName author{login __typename} mergeCommit{oid}"""
PAGE = "pageInfo{hasNextPage endCursor} totalCount"
COMMENT = """id body createdAt updatedAt url author{login __typename}
diffHunk path line originalLine originalCommit{oid} commit{oid}
replyTo{id} pullRequestReview{id}"""
CONNECTIONS = {
    "reviewThreads": ("PullRequest", """id isResolved isOutdated path line
        originalLine startLine originalStartLine diffSide resolvedBy{login}"""),
    "reviews": ("PullRequest", """id body state submittedAt updatedAt url
        author{login __typename} commit{oid}"""),
    "comments": ("PullRequest", "id body createdAt updatedAt url " + ACTOR),
    "commits": ("PullRequest", "commit{oid committedDate url}"),
    "threadComments": ("PullRequestReviewThread", COMMENT),
}


def stamp(value):
    value = value.replace("Z", "+00:00")
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def request(query, variables):
    # Arguments and variables are serialized as data, never interpolated into shell code.
    result = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=json.dumps({"query": query, "variables": variables}),
        encoding="utf-8",
        text=True, capture_output=True, timeout=90)
    if result.returncode:
        # Do not echo potentially sensitive API response bodies or subprocess stderr.
        raise RuntimeError("gh API failed; check authentication, permissions and rate limits")
    payload = json.loads(result.stdout)
    if payload.get("errors") or not payload.get("data"):
        raise RuntimeError("GraphQL returned errors or no data; extraction is incomplete")
    return payload["data"]


def pages(fetch, identity):
    """Fully traverse one connection, rejecting silent loss or changing totals."""
    cursor, seen_cursors, seen_ids, nodes, expected = None, set(), set(), [], None
    while True:
        page = fetch(cursor)
        if expected is None:
            expected = page["totalCount"]
        if page["totalCount"] != expected:
            raise RuntimeError("Connection changed during extraction; rerun")
        for node in page["nodes"]:
            key = identity(node)
            if key in seen_ids:
                raise RuntimeError("Duplicate node across pages; unstable snapshot")
            seen_ids.add(key)
            nodes.append(node)
        info = page["pageInfo"]
        if not info["hasNextPage"]:
            break
        cursor = info["endCursor"]
        if not cursor or cursor in seen_cursors:
            raise RuntimeError("Invalid/repeated pagination cursor")
        seen_cursors.add(cursor)
    if len(nodes) != expected:
        raise RuntimeError("Connection count mismatch; extraction is incomplete")
    return nodes


def connection(node_id, kind, api=request):
    typename, fields = CONNECTIONS[kind]
    field = "comments" if kind == "threadComments" else kind
    query = ("query($id:ID!,$cursor:String){node(id:$id){... on " + typename
             + "{" + field + "(first:50,after:$cursor){" + PAGE
             + " nodes{" + fields + "}}}}}")

    def fetch(cursor):
        node = api(query, {"id": node_id, "cursor": cursor})["node"]
        if node is None:
            raise RuntimeError("Node is unavailable")
        return node[field]

    identity = (lambda n: n["commit"]["oid"]) if kind == "commits" else (lambda n: n["id"])
    return pages(fetch, identity)


def header(repo, number, api=request):
    owner, name = repo.split("/")
    query = ("query($owner:String!,$name:String!,$number:Int!){"
             "repository(owner:$owner,name:$name){pullRequest(number:$number){"
             + HEADER + "}}}")
    return api(query, {"owner": owner, "name": name, "number": number})["repository"]["pullRequest"]


def discover(repo, since, api=request):
    # Repository connection avoids the search API's 1,000-result ceiling.
    owner, name = repo.split("/")
    query = ("query($owner:String!,$name:String!,$cursor:String){"
             "repository(owner:$owner,name:$name){pullRequests(first:50,after:$cursor,"
             "states:[OPEN,MERGED],orderBy:{field:UPDATED_AT,direction:DESC}){"
             + PAGE + " nodes{" + HEADER + "}}}}")
    cursor, seen = None, set()
    while True:
        data = api(query, {"owner": owner, "name": name, "cursor": cursor})
        repo_data = data["repository"]
        if repo_data is None:
            raise RuntimeError("Repository is unavailable")
        page = repo_data["pullRequests"]
        for pr in page["nodes"]:
            if pr["state"] not in ("OPEN", "MERGED"):
                raise RuntimeError("Unexpected PR state")
            if stamp(pr["updatedAt"]) < since:
                return
            if pr["id"] in seen:
                raise RuntimeError("PR list changed during pagination; rerun")
            seen.add(pr["id"])
            yield pr
        if not page["pageInfo"]["hasNextPage"]:
            return
        next_cursor = page["pageInfo"]["endCursor"]
        if not next_cursor or next_cursor == cursor:
            raise RuntimeError("Invalid PR pagination cursor")
        cursor = next_cursor


def extract(repo, pr, api=request):
    if pr is None or pr["state"] not in ("OPEN", "MERGED"):
        raise ValueError("Only OPEN or MERGED PRs are eligible")
    result = dict(pr)
    for kind in ("reviewThreads", "reviews", "comments", "commits"):
        result[kind] = connection(pr["id"], kind, api)
    for thread in result["reviewThreads"]:
        thread["comments"] = connection(thread["id"], "threadComments", api)
    after = header(repo, pr["number"], api)
    if after is None or any(after[k] != pr[k] for k in ("headRefOid", "updatedAt", "state", "baseRefOid")):
        raise RuntimeError("PR changed during extraction; rerun")
    result["repository"] = repo
    result["snapshot_checked"] = True
    return result


def write_private(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Publish only complete output, with exclusive creation and private permissions.
    descriptor, temporary = tempfile.mkstemp(prefix=".reviews-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as out:
            protect_private_file(temporary)
            json.dump(payload, out, ensure_ascii=False, indent=2)
            out.write("\n")
        os.link(temporary, path)
    finally:
        os.unlink(temporary)


def protect_private_file(path):
    path = Path(path)
    if os.name == "nt":
        rules_catalog.set_windows_private(path, directory=False)
    rules_catalog.check_private(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", help="Explicit repository owner/name; repeat for each repository")
    parser.add_argument("--since", help="ISO date/time, UTC when timezone is absent")
    parser.add_argument("--scope", choices=("all", "mine"), default="all")
    parser.add_argument("--pr", type=int, action="append", help="Explicit sample; requires one repo")
    parser.add_argument("--out", type=Path, help="New private JSON path; default: temporary directory")
    args = parser.parse_args()
    if not args.repo:
        parser.error("at least one explicit --repo owner/name is required")
    if any(not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) for repo in args.repo):
        parser.error("--repo must use owner/name format")
    repos = list(dict.fromkeys(args.repo))
    if args.pr and len(repos) != 1:
        parser.error("--pr requires exactly one --repo")
    now = dt.datetime.now(dt.timezone.utc)
    since = stamp(args.since) if args.since else now - dt.timedelta(days=30)
    if since > now:
        parser.error("--since must not be in the future")
    login = request("query{viewer{login}}", {})["viewer"]["login"] if args.scope == "mine" else None
    records = []
    for repo in repos:
        candidates = [header(repo, n) for n in dict.fromkeys(args.pr)] if args.pr else discover(repo, since)
        for pr in candidates:
            if pr is None or pr["state"] not in ("OPEN", "MERGED"):
                raise ValueError("Explicit PR is unavailable or closed without merge")
            if stamp(pr["updatedAt"]) < since:
                continue
            if login and (pr.get("author") or {}).get("login") != login:
                continue
            records.append(extract(repo, pr))
    payload = {"schema_version": 1, "captured_at": now.isoformat(),
               "since": since.isoformat(), "scope": args.scope,
               "repositories": list(repos), "selection": "sample" if args.pr else "window",
               "connections_complete": True, "code_context_verified": False,
               "limitations": ["Current API snapshot, not historical state at --since",
                               "PR updatedAt selects candidates; classify evidence dates separately",
                               "Code changes, policy history and causal outcomes require enrichment",
                               "No isolation across repositories or after each PR snapshot check"],
               "pull_requests": records}
    output = args.out or Path(tempfile.mkdtemp(prefix="review-rules-")) / "reviews.json"
    write_private(output, payload)
    print(json.dumps({"output": str(output), "prs": len(records),
                      "selection": payload["selection"], "connections_complete": True}))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, KeyError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"Extraction failed ({type(exc).__name__}); no complete output was written.", file=sys.stderr)
        sys.exit(1)