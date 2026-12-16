"""Regression checks for completeness, state boundary and publication semantics."""
import base64
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location("fetch_reviews", Path(__file__).with_name("fetch_reviews.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ExtractionTests(unittest.TestCase):
    def test_main_requires_explicit_repository_before_network_access(self):
        for args in ([], ["--repo", "invalid repository"]):
            with patch.object(sys, "argv", ["fetch_reviews.py", *args]), patch.object(mod, "request") as request:
                with redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as raised:
                        mod.main()
            self.assertEqual(raised.exception.code, 2)
            request.assert_not_called()

    def test_graphql_partial_data_is_rejected(self):
        reply = SimpleNamespace(returncode=0, stdout=json.dumps({
            "data": {"repository": None}, "errors": [{"message": "partial failure"}]}))
        with patch.object(mod.subprocess, "run", return_value=reply):
            with self.assertRaises(RuntimeError):
                mod.request("query{viewer{login}}", {})

    def test_graphql_stdout_uses_utf8_for_accents_and_emoji(self):
        stdout = json.dumps({"data": {"text": "café 😀"}}, ensure_ascii=False)
        reply = SimpleNamespace(returncode=0, stdout=stdout)
        with patch.object(mod.subprocess, "run", return_value=reply) as run:
            result = mod.request("query{viewer{login}}", {})
        self.assertEqual(result["text"], "café 😀")
        self.assertEqual(run.call_args.kwargs["encoding"], "utf-8")

    def test_discovery_stops_at_window_and_requests_only_eligible_states(self):
        observed = []

        def api(query, variables):
            observed.append(query)
            return {"repository": {"pullRequests": {"nodes": [
                {"id": "new", "state": "MERGED", "updatedAt": "2026-10-10T00:00:00Z"},
                {"id": "old", "state": "OPEN", "updatedAt": "2026-09-01T00:00:00Z"}],
                "pageInfo": {"hasNextPage": True, "endCursor": "more"}}}}

        result = list(mod.discover("owner/repo", mod.stamp("2026-10-01"), api))
        self.assertEqual([p["id"] for p in result], ["new"])
        self.assertEqual(len(observed), 1)
        self.assertIn("states:[OPEN,MERGED]", observed[0])

    def test_paginates_nested_comments_past_first_page(self):
        calls = []

        def api(query, variables):
            calls.append(variables["cursor"])
            start = 0 if variables["cursor"] is None else 50
            stop = 50 if start == 0 else 73
            return {"node": {"comments": {"totalCount": 73,
                "nodes": [{"id": str(n)} for n in range(start, stop)],
                "pageInfo": {"hasNextPage": start == 0, "endCursor": "next"}}}}

        result = mod.connection("thread-1", "threadComments", api)
        self.assertEqual(len(result), 73)
        self.assertEqual(calls, [None, "next"])

    def test_rejects_silent_truncation(self):
        page = {"totalCount": 2, "nodes": [{"id": "1"}],
                "pageInfo": {"hasNextPage": False, "endCursor": None}}
        with self.assertRaises(RuntimeError):
            mod.pages(lambda cursor: page, lambda n: n["id"])

    def test_rejects_repeated_cursor_or_nodes(self):
        page = {"totalCount": 3, "nodes": [{"id": "1"}],
                "pageInfo": {"hasNextPage": True, "endCursor": "same"}}
        with self.assertRaises(RuntimeError):
            mod.pages(lambda cursor: page, lambda n: n["id"])

    def test_rejects_changing_count(self):
        def fetch(cursor):
            return {"totalCount": 2 if cursor is None else 3,
                    "nodes": [{"id": "1" if cursor is None else "2"}],
                    "pageInfo": {"hasNextPage": cursor is None, "endCursor": "next"}}
        with self.assertRaises(RuntimeError):
            mod.pages(fetch, lambda n: n["id"])

    def test_rejects_closed_unmerged_before_fetching_details(self):
        with self.assertRaises(ValueError):
            mod.extract("owner/repo", {"state": "CLOSED"}, lambda *_: self.fail("API called"))

    def test_rejects_drift_after_reading_connections(self):
        pr = {"state": "OPEN", "id": "pr", "number": 1,
              "headRefOid": "before", "baseRefOid": "base", "updatedAt": "date"}

        def api(query, variables):
            if "repository(" in query:
                return {"repository": {"pullRequest": dict(pr, headRefOid="after")}}
            field = next(k for k in ("reviewThreads", "reviews", "comments", "commits") if k + "(" in query)
            return {"node": {field: {"totalCount": 0, "nodes": [],
                "pageInfo": {"hasNextPage": False, "endCursor": None}}}}

        with self.assertRaises(RuntimeError):
            mod.extract("owner/repo", pr, api)

    def test_atomic_private_output_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "evidence.json"
            mod.write_private(path, {"complete": True})
            self.assertEqual(json.loads(path.read_text()), {"complete": True})
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                mod.write_private(path, {"complete": False})
            self.assertTrue(json.loads(path.read_text())["complete"])
            self.assertEqual(len(list(Path(tmp).iterdir())), 1)

    def test_private_permissions_are_applied_before_payload_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "evidence.json"
            original = mod.protect_private_file

            def protect_before_write(temporary):
                self.assertEqual(Path(temporary).stat().st_size, 0)
                original(temporary)

            with patch.object(mod, "protect_private_file", side_effect=protect_before_write) as protect:
                mod.write_private(path, {"synthetic": "content"})
            protect.assert_called_once()

    @unittest.skipUnless(os.name == "nt", "Windows ACL inheritance is platform-specific")
    def test_private_output_replaces_inherited_everyone_access(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            environment = os.environ.copy()
            environment["NOVAXCORE_TEST_DIRECTORY"] = str(root)
            script = r"""
$ErrorActionPreference = 'Stop'
$directory = $env:NOVAXCORE_TEST_DIRECTORY
$acl = Get-Acl -LiteralPath $directory
$everyone = [System.Security.Principal.SecurityIdentifier]::new('S-1-1-0')
$inheritance = [System.Security.AccessControl.InheritanceFlags]::ContainerInherit -bor
               [System.Security.AccessControl.InheritanceFlags]::ObjectInherit
$rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
    $everyone,
    [System.Security.AccessControl.FileSystemRights]::ReadAndExecute,
    $inheritance,
    [System.Security.AccessControl.PropagationFlags]::None,
    [System.Security.AccessControl.AccessControlType]::Allow)
$acl.AddAccessRule($rule)
Set-Acl -LiteralPath $directory -AclObject $acl
$probe = Join-Path $directory 'acl-probe'
[System.IO.File]::WriteAllText($probe, '')
$probeAcl = Get-Acl -LiteralPath $probe
$inherited = @($probeAcl.Access | Where-Object {
    $_.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value -eq 'S-1-1-0' -and
    $_.IsInherited
})
Remove-Item -LiteralPath $probe
if ($inherited.Count -eq 0) { throw 'Test setup did not create inherited Everyone access' }
"""
            encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                env=environment, text=True, capture_output=True, timeout=15, check=True)
            path = root / "evidence.json"
            mod.write_private(path, {"synthetic": "private"})
            mod.rules_catalog.check_private(path)


if __name__ == "__main__":
    unittest.main()