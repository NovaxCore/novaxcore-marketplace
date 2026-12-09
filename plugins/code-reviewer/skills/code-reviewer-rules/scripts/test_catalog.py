"""Durable approval, merge, and publication behavior in isolated user stores."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("catalog.py")
spec = importlib.util.spec_from_file_location("catalog", SCRIPT)
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.store = self.root / "persistent"
        self.bundle = catalog.load(catalog.BUNDLE)
        self.rule = {"id": "TEAM-EXAMPLE-001", "version": 1, "status": "active",
                     "scope": {"repositories": ["owner/app"]},
                     "statement": "Inspect a real domain contract before reporting a mismatch.",
                     "evidence": [{"kind": "user-declarative", "reference": "test fixture"}]}

    def test_fresh_reader_uses_defaults_without_creating_state(self):
        output = self.cli("read")
        self.assertEqual(output["rules"], self.bundle["rules"])
        self.assertFalse(self.store.exists())
        self.assertEqual(output["pending_publication"], [])

    def test_approved_update_is_visible_to_another_process_and_pending(self):
        initial = self.cli("status")
        self.apply_cli(self.proposal())
        subsequent = self.cli("read")
        self.assertIn(self.rule, subsequent["rules"])
        self.assertNotEqual(initial["effective_sha256"], subsequent["effective_sha256"])
        self.assertEqual(subsequent["pending_publication"], [self.rule["id"]])
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(self.store.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((self.store / "state.json").stat().st_mode), 0o600)

    def test_stale_or_changed_approved_proposals_do_not_modify_state(self):
        proposal = self.proposal()
        self.apply_cli(proposal)
        before = (self.store / "state.json").read_bytes()
        self.apply_cli(proposal, success=False)
        changed = self.proposal(rule={**self.rule, "id": "TEAM-EXAMPLE-002"})
        self.apply_cli(changed, approved="0" * 64, success=False)
        self.assertEqual((self.store / "state.json").read_bytes(), before)

    def test_invalid_batch_does_not_apply_valid_prefix(self):
        state = catalog.read_state(self.store)
        before = copy.deepcopy(state)
        proposal = self.proposal()
        proposal["operations"].append({"operation": "add", "rule": {**self.rule, "status": "candidate"}})
        with self.assertRaises(ValueError):
            catalog.apply(self.bundle, state, proposal, catalog.digest(proposal), "fixture approval")
        self.assertEqual(state, before)

    def test_duplicate_operations_and_unknown_scope_are_rejected(self):
        for bad_rule in ({**self.rule, "scope": {"repositories": []}},
                         {**self.rule, "scope": {"repositories": ["*"], "unknown": ["*"]}}):
            self.apply_cli(self.proposal(rule=bad_rule), success=False)
        proposal = self.proposal()
        proposal["operations"] *= 2
        self.apply_cli(proposal, success=False)
        self.assertFalse((self.store / "state.json").exists())

    def test_revision_requires_current_version(self):
        self.apply_cli(self.proposal())
        revised = {**self.rule, "version": 2, "statement": "Revised reviewed content."}
        self.apply_cli(self.proposal(rule=revised, operation="revise", base_version=99), success=False)
        self.apply_cli(self.proposal(rule=revised, operation="revise", base_version=1))
        self.assertIn(revised, self.cli("read")["rules"])

    def test_retirement_is_persistent_but_not_applied_as_active(self):
        self.apply_cli(self.proposal())
        retired = {**self.rule, "version": 2, "status": "retired", "retirement_reason": "Explicit decision"}
        self.apply_cli(self.proposal(rule=retired, operation="retire", base_version=1))
        self.assertNotIn(self.rule["id"], [r["id"] for r in self.cli("read")["rules"]])
        output = self.root / "exported.json"
        self.cli("export", "--out", str(output))
        self.assertIn(retired, catalog.load(output)["rules"])

    def test_unrelated_new_defaults_merge_but_same_rule_divergence_is_visible(self):
        baseline = self.bundle["rules"][0]
        local = {**baseline, "version": baseline["version"] + 1, "statement": "Local approved wording."}
        self.apply_cli(self.proposal(rule=local, operation="revise", base_version=baseline["version"]))
        state = catalog.read_state(self.store)
        upstream = copy.deepcopy(self.bundle)
        upstream["rules"].append({**self.rule, "id": "TEAM-UPSTREAM-001"})
        _, resolved, conflicts = catalog.resolve(upstream, state)
        self.assertEqual(conflicts, [])
        self.assertEqual(resolved[baseline["id"]], local)
        self.assertIn("TEAM-UPSTREAM-001", resolved)
        upstream["rules"][0] = {**baseline, "version": baseline["version"] + 1,
                                "statement": "Different upstream wording."}
        _, resolved, conflicts = catalog.resolve(upstream, state)
        self.assertEqual(conflicts, [baseline["id"]])
        self.assertEqual(resolved[baseline["id"]], upstream["rules"][0])
        self.assertEqual(state["overrides"][baseline["id"]]["rule"], local)
        with self.assertRaises(ValueError):
            catalog.export_bundle(upstream, state)

    def test_unpublished_export_does_not_clear_pending_or_overwrite(self):
        self.apply_cli(self.proposal())
        output = self.root / "exported.json"
        self.cli("export", "--out", str(output))
        before = output.read_bytes()
        self.cli("export", "--out", str(output), success=False)
        self.assertEqual(output.read_bytes(), before)
        self.assertEqual(self.cli("status")["pending_publication"], [self.rule["id"]])
        self.assertEqual(catalog.load(output)["catalog_version"], self.bundle["catalog_version"] + 1)

    def test_publication_requires_exact_current_snapshot_and_verified_commit_format(self):
        self.apply_cli(self.proposal())
        snapshot = self.root / "snapshot.json"
        snapshot.write_text(json.dumps(self.bundle))
        args = ("record-publication", "--snapshot", str(snapshot), "--commit", "a" * 40,
                "--remote", "fixture-remote refs/heads/main")
        self.cli(*args, success=False)
        self.assertEqual(self.cli("status")["pending_publication"], [self.rule["id"]])
        self.cli("export", "--out", str(self.root / "complete.json"))
        snapshot.write_text((self.root / "complete.json").read_text())
        self.cli(*args)
        status = self.cli("status")
        self.assertEqual(status["pending_publication"], [])
        self.assertEqual(status["published_not_bundled"], [self.rule["id"]])
        state = catalog.read_state(self.store)
        refreshed = catalog.status(catalog.load(snapshot), state, self.store)
        self.assertEqual(refreshed["pending_publication"], [])
        self.assertEqual(refreshed["published_not_bundled"], [])
        self.assertIn(self.rule["id"], state["overrides"])

    def test_new_approval_after_publication_becomes_pending_again(self):
        self.apply_cli(self.proposal())
        state = catalog.read_state(self.store)
        snapshot = catalog.export_bundle(self.bundle, state)
        catalog.record_publication(self.bundle, state, snapshot, "a" * 40, "fixture-remote main")
        catalog.save_state(self.store, state)
        revised = {**self.rule, "version": 2, "statement": "Another approved decision."}
        self.apply_cli(self.proposal(rule=revised, operation="revise", base_version=1))
        self.assertEqual(self.cli("status")["pending_publication"], [self.rule["id"]])

    def test_conflict_resolution_does_not_reuse_an_approved_local_version(self):
        baseline = self.bundle["rules"][0]
        base_version = baseline["version"]
        state = catalog.read_state(self.store)
        for version in (base_version + 1, base_version + 2):
            _, effective, _ = catalog.resolve(self.bundle, state)
            proposal = {"schema_version": 1, "base_effective_sha256": catalog.rules_digest(effective),
                        "operations": [{"operation": "revise", "base_rule_version": version - 1,
                                        "rule": {**baseline, "version": version,
                                                 "statement": f"Local decision version {version}"}}]}
            catalog.apply(self.bundle, state, proposal, catalog.digest(proposal), "fixture approval")
        upstream = copy.deepcopy(self.bundle)
        upstream["rules"][0] = {**baseline, "version": base_version + 1, "statement": "Upstream decision"}
        _, effective, _ = catalog.resolve(upstream, state)
        proposal = {"schema_version": 1, "base_effective_sha256": catalog.rules_digest(effective),
                    "operations": [{"operation": "revise", "base_rule_version": base_version + 1,
                                    "rule": {**baseline, "version": base_version + 2,
                                             "statement": "Reconciled decision"}}]}
        with self.assertRaises(ValueError):
            catalog.apply(upstream, state, proposal, catalog.digest(proposal), "fixture approval")
        proposal["operations"][0]["rule"]["version"] = base_version + 3
        catalog.apply(upstream, state, proposal, catalog.digest(proposal), "fixture approval")
        _, effective, conflicts = catalog.resolve(upstream, state)
        self.assertEqual(conflicts, [])
        self.assertEqual(effective[baseline["id"]]["version"], base_version + 3)
        self.assertEqual([entry["proposal"]["operations"][0]["rule"]["version"]
                          for entry in state["approvals"]], [base_version + n for n in (1, 2, 3)])

    def test_lock_contention_does_not_mutate_existing_state(self):
        self.apply_cli(self.proposal())
        before = (self.store / "state.json").read_bytes()
        with catalog.state_lock(self.store):
            other = {**self.rule, "id": "TEAM-EXAMPLE-002"}
            self.apply_cli(self.proposal(rule=other), success=False)
        self.assertEqual((self.store / "state.json").read_bytes(), before)

    def test_source_deletion_cannot_restart_a_locally_approved_rule_at_version_one(self):
        baseline = self.bundle["rules"][0]
        local = {**baseline, "version": baseline["version"] + 1, "statement": "Approved local content."}
        self.apply_cli(self.proposal(rule=local, operation="revise", base_version=baseline["version"]))
        state = catalog.read_state(self.store)
        upstream = {**self.bundle, "rules": self.bundle["rules"][1:]}
        _, effective, conflicts = catalog.resolve(upstream, state)
        self.assertEqual(conflicts, [baseline["id"]])
        self.assertNotIn(baseline["id"], effective)
        proposal = {"schema_version": 1, "base_effective_sha256": catalog.rules_digest(effective),
                    "operations": [{"operation": "add", "rule": {**baseline, "version": 1}}]}
        with self.assertRaises(ValueError):
            catalog.apply(upstream, state, proposal, catalog.digest(proposal), "fixture approval")
        restored = {**local, "version": local["version"] + 1}
        proposal["operations"] = [{"operation": "revise", "base_rule_version": local["version"],
                                    "rule": restored}]
        catalog.apply(upstream, state, proposal, catalog.digest(proposal), "fixture approval")
        _, effective, conflicts = catalog.resolve(upstream, state)
        self.assertEqual(conflicts, [])
        self.assertEqual(effective[baseline["id"]], restored)

    def test_symlink_or_public_state_is_rejected(self):
        if os.name == "nt":
            self.skipTest("Windows ACL checks are covered separately; symlink creation may require elevation")
        other = self.root / "other"
        other.mkdir(mode=0o700)
        self.store.symlink_to(other, target_is_directory=True)
        self.cli("read", success=False)
        self.store.unlink()
        self.store.mkdir(mode=0o700)
        (self.store / "state.json").symlink_to(other / "missing.json")
        self.cli("read", success=False)
        (self.store / "state.json").unlink()
        self.store.chmod(0o755)
        self.cli("read", success=False)

    def test_windows_acl_rejects_access_granted_to_other_accounts(self):
        acl = {
            "owner": "S-1-user",
            "user": "S-1-user",
            "entries": [
                {"sid": "S-1-user", "type": "Allow", "rights": 2032127},
                {"sid": "S-1-1-0", "type": "Allow", "rights": 1},
            ],
        }
        with patch.object(catalog.subprocess, "run",
                          return_value=SimpleNamespace(stdout=json.dumps(acl))):
            with self.assertRaisesRegex(ValueError, "grants access outside"):
                catalog.check_windows_private(self.store, directory=False)

    def test_windows_acl_requires_current_user_ownership_and_read_write(self):
        acl = {
            "owner": "S-1-other",
            "user": "S-1-user",
            "entries": [
                {"sid": "S-1-user", "type": "Allow", "rights": 3},
            ],
        }
        with patch.object(catalog.subprocess, "run",
                          return_value=SimpleNamespace(stdout=json.dumps(acl))):
            with self.assertRaisesRegex(ValueError, "owned by the current Windows user"):
                catalog.check_windows_private(self.store, directory=False)

        acl["owner"] = "S-1-user"
        acl["entries"][0]["rights"] = 1
        with patch.object(catalog.subprocess, "run",
                          return_value=SimpleNamespace(stdout=json.dumps(acl))):
            with self.assertRaisesRegex(ValueError, "lacks required access"):
                catalog.check_windows_private(self.store, directory=False)

    def test_environment_store_selection_is_shared_across_commands(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "status"],
            env={**os.environ, "NOVAXCORE_REVIEW_RULES_HOME": str(self.store)},
            text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout)["state_directory"], str(self.store))

    def test_default_store_uses_novaxcore_path(self):
        with patch.dict(os.environ, {
            "NOVAXCORE_REVIEW_RULES_HOME": "",
        }), patch.object(catalog.Path, "home", return_value=self.root):
            current = self.root / ".novaxcore" / "review-rules"
            self.assertEqual(catalog.default_state_dir(), current)
            current.mkdir(parents=True)
            self.assertEqual(catalog.default_state_dir(), current)

    def proposal(self, rule=None, operation="add", base_version=None):
        item = {"operation": operation, "rule": self.rule if rule is None else rule}
        if base_version is not None:
            item["base_rule_version"] = base_version
        return {"schema_version": 1, "base_effective_sha256": self.cli("status")["effective_sha256"],
                "operations": [item], "observations": []}

    def apply_cli(self, proposal, approved=None, success=True):
        path = self.root / "proposal.json"
        path.write_text(json.dumps(proposal))
        return self.cli("apply", str(path), "--approved-sha256", approved or catalog.digest(proposal),
                        "--approval-reference", "test fixture approval, not a real user decision", success=success)

    def cli(self, *args, success=True):
        result = subprocess.run([sys.executable, str(SCRIPT), "--state-dir", str(self.store), *args],
                                text=True, capture_output=True)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()