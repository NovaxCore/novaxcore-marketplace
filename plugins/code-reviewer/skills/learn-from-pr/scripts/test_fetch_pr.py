"""Single-PR lifetime capture using isolated GraphQL fixtures, without network access."""
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("fetch_pr", Path(__file__).with_name("fetch_pr.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class FixtureAPI:
    def __init__(self, state="MERGED", thread_count=1):
        self.pr = {"id": "PR_fixture", "number": 17, "title": "Historical implementation",
                   "url": "https://github.com/example/project/pull/17", "state": state,
                   "createdAt": "2019-01-01T00:00:00Z", "updatedAt": "2019-02-01T00:00:00Z",
                   "mergedAt": "2019-02-01T00:00:00Z", "headRefOid": "head-sha",
                   "baseRefOid": "current-base-sha", "baseRefName": "release/2019",
                   "headRefName": "feature/deleted-branch", "headRepository": None,
                   "body": "Historical requirements", "mergeCommit": {
                       "oid": "integration-sha", "parents": {"nodes": [{"oid": "target-parent"}]}}}
        self.calls = []
        self.context_reads = 0
        self.drift = None
        self.thread_count = thread_count

    def __call__(self, query, variables):
        self.calls.append((query, variables))
        if "repository(" in query:
            pr = copy.deepcopy(self.pr)
            if "headRepository" in query:
                self.context_reads += 1
                if self.context_reads > 1 and self.drift:
                    pr.update(self.drift)
            return {"repository": {"pullRequest": pr}}
        field = next(name for name in ("reviewThreads", "reviews", "comments", "commits")
                     if name + "(" in query)
        if field == "reviewThreads":
            nodes = [{"id": "thread-1"}] if self.thread_count else []
        elif field == "comments" and variables["id"] == "thread-1":
            start = 0 if variables["cursor"] is None else 50
            stop = min(start + 50, 73)
            return {"node": {field: {"nodes": [{"id": f"comment-{n}", "body": "fixture"}
                                               for n in range(start, stop)],
                                     "totalCount": 73, "pageInfo": {
                                         "hasNextPage": stop < 73, "endCursor": "next-comments"}}}}
        elif field == "commits":
            nodes = [{"commit": {"oid": "first-change"}}, {"commit": {"oid": "review-fix"}}]
        else:
            nodes = []
        return {"node": {field: {"nodes": nodes, "totalCount": len(nodes),
                                 "pageInfo": {"hasNextPage": False, "endCursor": None}}}}


class CaptureTests(unittest.TestCase):
    def test_old_merged_pr_has_no_date_cutoff_and_paginates_nested_replies(self):
        api = FixtureAPI()
        result = mod.capture("example/project", 17, api)
        self.assertIsNone(result["window"])
        self.assertEqual(result["pull_request"]["mergedAt"], "2019-02-01T00:00:00Z")
        self.assertEqual(len(result["pull_request"]["reviewThreads"][0]["comments"]), 73)
        self.assertEqual(len(result["pull_request"]["commits"]), 2)
        self.assertTrue(result["connections_complete"])
        self.assertFalse(result["implementation_history_verified"])
        self.assertFalse(result["merged_code_verified"])
        self.assertTrue(all("pullRequests(" not in query for query, _ in api.calls))
        self.assertEqual({v["number"] for _, v in api.calls if "number" in v}, {17})

    def test_deleted_head_repository_and_no_review_comments_do_not_invent_evidence(self):
        result = mod.capture("example/project", 17, FixtureAPI(thread_count=0))
        self.assertIsNone(result["pull_request"]["headRepository"])
        self.assertEqual(result["pull_request"]["reviewThreads"], [])
        self.assertEqual(result["pull_request"]["reviews"], [])
        self.assertEqual(result["pull_request"]["comments"], [])

    def test_unmerged_or_missing_pr_is_rejected_before_connection_queries(self):
        for state in ("OPEN", "CLOSED"):
            api = FixtureAPI(state)
            with self.assertRaises(ValueError):
                mod.capture("example/project", 17, api)
            self.assertEqual(len(api.calls), 1)
        with self.assertRaises(ValueError):
            mod.capture("example/project", 17, lambda *_: {"repository": None})

    def test_missing_integration_identity_is_rejected(self):
        for field in ("mergeCommit", "mergedAt"):
            api = FixtureAPI()
            api.pr[field] = None
            with self.assertRaises(ValueError):
                mod.capture("example/project", 17, api)
            self.assertEqual(len(api.calls), 1)

    def test_context_drift_after_collection_is_rejected(self):
        api = FixtureAPI()
        api.drift = {"headRefName": "renamed-during-capture"}
        with self.assertRaises(RuntimeError):
            mod.capture("example/project", 17, api)

    def test_partial_nested_connection_is_rejected(self):
        api = FixtureAPI()

        def truncated(query, variables):
            result = api(query, variables)
            if variables.get("id") == "thread-1":
                result["node"]["comments"]["pageInfo"]["hasNextPage"] = False
            return result

        with self.assertRaises(RuntimeError):
            mod.capture("example/project", 17, truncated)

    def test_invalid_scope_is_rejected_without_querying_github(self):
        for repo, number in (("owner/repo/extra", 17), ("owner/repo\n", 17), ("owner/repo", 0)):
            with self.assertRaises(ValueError):
                mod.capture(repo, number, lambda *_: self.fail("API must not be called"))

    def test_cli_publishes_private_json_and_only_a_summary_to_stdout(self):
        payload = mod.capture("example/project", 17, FixtureAPI())
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "capture.json"
            with patch.object(mod, "capture", return_value=payload), patch.object(
                    mod.sys, "argv", ["fetch_pr.py", "--repo", "example/project", "--pr", "17",
                                      "--out", str(out)]), patch("sys.stdout", new_callable=io.StringIO) as stdout:
                mod.main()
            self.assertEqual(json.loads(out.read_text()), payload)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
            self.assertEqual(json.loads(stdout.getvalue())["pr"], payload["pull_request"]["url"])
            self.assertNotIn("Historical requirements", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()