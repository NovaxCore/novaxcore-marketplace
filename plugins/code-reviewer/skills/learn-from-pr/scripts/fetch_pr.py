#!/usr/bin/env python3
"""Capture one merged PR's available conversations and commits without a date window."""
import argparse
import datetime as dt
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


SHARED_PATH = Path(__file__).resolve().parents[2] / "learn-review-rules/scripts/fetch_reviews.py"
spec = importlib.util.spec_from_file_location("review_extraction", SHARED_PATH)
shared = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shared)


def context_header(repo, number, api):
    owner, name = repo.split("/")
    fields = shared.HEADER.replace("mergeCommit{oid}",
                                   "mergeCommit{oid parents(first:2){nodes{oid}}}")
    query = ("query($owner:String!,$name:String!,$number:Int!){"
             "repository(owner:$owner,name:$name){pullRequest(number:$number){"
             + fields + " body headRefName headRepository{nameWithOwner}}}}")
    repository = api(query, {"owner": owner, "name": name, "number": number})["repository"]
    return repository["pullRequest"] if repository else None


def capture(repo, number, api=shared.request):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or number < 1:
        raise ValueError("Require an explicit owner/repository and positive PR number")
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    pr = context_header(repo, number, api)
    if (not pr or pr["state"] != "MERGED" or not pr.get("mergedAt")
            or not (pr.get("mergeCommit") or {}).get("oid")):
        raise ValueError("A confirmed MERGED PR with an identifiable integration commit is required")
    record = shared.extract(repo, pr, api)
    after = context_header(repo, number, api)
    fields = ("headRefOid", "baseRefOid", "state", "updatedAt", "mergedAt",
              "mergeCommit", "headRefName", "headRepository")
    if after is None or any(pr.get(key) != after.get(key) for key in fields):
        raise RuntimeError("PR context changed during capture; rerun")
    return {"schema_version": 1, "selection": "single-merged-pr",
            "capture_started_at": started, "captured_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "window": None, "connections_complete": True,
            "implementation_history_verified": False, "merged_code_verified": False,
            "limitations": [
                "All currently available selected connections, not a historical archive",
                "Commit patches, relevant timeline events and historical policies require enrichment",
                "Force-pushed commits or earlier edited/deleted comments may be unavailable",
                "Current baseRefOid is not proof of the original or pre-merge base",
                "Merge metadata does not prove merge strategy, acceptance or runtime correctness",
                "Header checks detect some drift; the capture is not transactional"],
            "pull_request": record}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="Exact base repository owner/name")
    parser.add_argument("--pr", type=int, required=True, help="One merged PR number")
    parser.add_argument("--out", type=Path, help="New private JSON path; default: temporary directory")
    args = parser.parse_args()
    payload = capture(args.repo, args.pr)
    output = args.out or Path(tempfile.mkdtemp(prefix="learn-from-pr-")) / "pr.json"
    shared.write_private(output, payload)
    print(json.dumps({"output": str(output.absolute()), "pr": payload["pull_request"]["url"],
                      "selection": payload["selection"], "connections_complete": True}))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, KeyError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"PR capture failed ({type(exc).__name__}); no complete output was written.", file=sys.stderr)
        sys.exit(1)