"""Offline regression tests. Git pushes here only target a temporary local repository."""
import contextlib
import io
import json
import re
import tempfile
import unittest
from argparse import Namespace
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import sync_pr_stack as stack
from stack_github import Pull, git, parse_pull, snapshot


CONFIG = {"repository": "example/widgets", "base": "main", "headPrefixes": ["feature/"],
          "auxiliaries": {"feature/shared": [1, 2]}}


def github_row(number, head, base, tips, **overrides):
    """GitHub's PR-associated OIDs can differ from the current branch targets."""
    return dict(number=number, state="OPEN", headRepository={"nameWithOwner": CONFIG["repository"]},
                headRefName=head, baseRefName=base, headRefOid=tips[head], baseRefOid=tips[base],
                headRef={"target": {"oid": tips[head]}}, baseRef={"target": {"oid": tips[base]}}) | overrides


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tips = {"feature/a": "1" * 40, "feature/b": "2" * 40, "main": "3" * 40}
        self.parent = github_row(1, "feature/a", "main", self.tips)
        self.child = github_row(2, "feature/b", "feature/a", self.tips)

    def test_live_targets_survive_stale_pr_oids_and_repeated_parent_lookup(self):
        def request(access, document, variables):
            for field in ("headRef", "baseRef"):
                self.assertRegex(document, field + r"\s*\{\s*target\s*\{\s*oid\b")
            page = dict(totalCount=2, pageInfo={"hasNextPage": False},
                        nodes=[dict(self.parent, headRefOid="4" * 40), dict(self.child, baseRefOid="4" * 40)])
            return dict(nameWithOwner=CONFIG["repository"], defaultBranchRef={"name": "main"},
                        pullRequests=page, p1=self.parent)

        _, pulls = snapshot("", CONFIG["repository"], {1}, request)
        self.assertEqual(pulls[1].oid, self.tips["feature/a"])
        self.assertEqual(pulls[2].base_oid, self.tips["feature/a"])

    def test_missing_open_refs_and_targets_never_fall_back_to_recorded_oids(self):
        for side in ("headRef", "baseRef"):
            for value in (None, {"target": None}):
                with self.subTest(side=side, value=value), patch.object(stack, "git") as command:
                    pulls = {2: parse_pull(dict(self.child, **{side: value}))}
                    with self.assertRaisesRegex(RuntimeError, "unavailable"):
                        stack.fetch(None, None, set(self.tips), pulls)
                    command.assert_not_called()

    def test_conflicting_live_tips_from_two_prs_abort_discovery(self):
        child = dict(self.child, baseRef={"target": {"oid": "4" * 40}})
        with patch.object(stack, "git") as command:
            with self.assertRaisesRegex(RuntimeError, "feature/a.*discovery"):
                stack.fetch(None, None, set(self.tips), {1: parse_pull(self.parent), 2: parse_pull(child)})
            command.assert_not_called()

    def test_missing_refs_outside_the_selection_do_not_block_it(self):
        sibling = github_row(2, "feature/b", "main", self.tips, headRef=None)
        merged = dict(self.parent, number=3, state="MERGED", headRef=None, baseRef=None,
                      mergeCommit={"oid": "4" * 40})
        pulls = {1: parse_pull(self.parent), 2: parse_pull(sibling), 3: parse_pull(merged)}
        expected = {name: self.tips[name] for name in ("main", "feature/a")}
        self.assertEqual(stack.live_tips(set(expected), pulls), expected)


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.pulls = {i: Pull(i, "feature/" + name, base, "1" * 40, "2" * 40)
                      for i, name, base in [(1, "a", "main"), (2, "b", "main"),
                                            (3, "child", "feature/shared"), (4, "leaf", "feature/child"),
                                            (5, "solo", "main"), (6, "side", "feature/b")]}

    def test_pr_scope_preserves_unselected_parent_as_input(self):
        targets, *_ = stack.graph(CONFIG, "main", self.pulls, 1)
        self.assertEqual(list(targets), ["feature/a", "feature/shared", "feature/child", "feature/leaf"])
        self.assertEqual(targets["feature/shared"], ["feature/a", "feature/b"])
        full, *_ = stack.graph(CONFIG, "main", self.pulls, None)
        self.assertNotIn("feature/solo", full)
        self.assertIn("feature/side", full)

    def test_standalone_requires_explicit_selection_and_an_allowed_head(self):
        targets, numbers, *_ = stack.graph(CONFIG, "main", self.pulls, 5)
        self.assertEqual(targets, {"feature/solo": ["main"]})
        self.assertEqual(numbers, {"feature/solo": 5})
        for change in ({"head": "fix/solo"}, {"base": "other"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                stack.graph(CONFIG, "main", {**self.pulls, 5: replace(self.pulls[5], **change)}, 5)

    def test_disconnected_cycle_does_not_block_the_integration_stack(self):
        full, *_ = stack.graph(CONFIG, "main", self.pulls, None)
        self.pulls[7] = replace(self.pulls[1], number=7, head="feature/x", base="feature/y")
        self.pulls[8] = replace(self.pulls[2], number=8, head="feature/y", base="feature/x")
        targets, *_ = stack.graph(CONFIG, "main", self.pulls, 1)
        self.assertEqual(list(targets), ["feature/a", "feature/shared", "feature/child", "feature/leaf"])
        self.assertEqual(stack.graph(CONFIG, "main", self.pulls, None)[0], full)
        with self.assertRaisesRegex(ValueError, "Dependency cycle"):
            stack.graph(CONFIG, "main", self.pulls, 7)

    def test_cycle_in_a_required_co_parent_still_blocks_selection(self):
        self.pulls[2] = replace(self.pulls[2], base="feature/side")
        with self.assertRaisesRegex(ValueError, "Dependency cycle"):
            stack.graph(CONFIG, "main", self.pulls, 1)
        self.assertEqual(stack.graph(CONFIG, "main", self.pulls, 5)[0], {"feature/solo": ["main"]})

    def test_second_join_waits_for_both_paths(self):
        self.pulls[7] = Pull(7, "feature/end", "feature/second", "3" * 40, "2" * 40)
        config = dict(CONFIG, auxiliaries={**CONFIG["auxiliaries"], "feature/second": [4, 6]})
        targets, *_ = stack.graph(config, "main", self.pulls, 2)
        self.assertEqual(list(targets)[-2:], ["feature/second", "feature/end"])
        self.assertEqual(targets["feature/second"], ["feature/leaf", "feature/side"])

    def test_merged_parent_and_handoff(self):
        self.pulls[1] = replace(self.pulls[1], state="MERGED", merge="a" * 40)
        targets, _, merged, _ = stack.graph(CONFIG, "main", self.pulls, 1)
        self.assertEqual(merged, {1: "a" * 40})
        self.assertNotIn("feature/a", stack.branch_set(targets, "main"))
        self.assertEqual(targets["feature/shared"], [1, "feature/b"])
        self.pulls[2] = replace(self.pulls[2], state="MERGED", merge="b" * 40)
        targets, _, _, notices = stack.graph(CONFIG, "main", self.pulls, 1)
        self.assertEqual(targets["feature/shared"], ["main"])
        self.assertTrue(notices)

    def test_other_stack_does_not_require_unrelated_merged_or_closed_parents(self):
        self.pulls[7] = Pull(7, "feature/end", "feature/second", "3" * 40, "2" * 40)
        config = dict(CONFIG, auxiliaries={**CONFIG["auxiliaries"], "feature/second": [5, 6]})
        for state in ("CLOSED", "MERGED"):
            self.pulls[5] = replace(self.pulls[5], state=state, merge="a" * 40)
            targets, _, merged, notices = stack.graph(config, "main", self.pulls, 1)
            self.assertNotIn("feature/second", targets)
            self.assertEqual(merged, {})
            self.assertEqual(notices, [])

    def test_rejects_cycles_closed_parents_and_ambiguous_heads(self):
        for change in ({"base": "feature/child"}, {"state": "CLOSED"}, {"head": "feature/b"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                stack.graph(CONFIG, "main", {**self.pulls, 1: replace(self.pulls[1], **change)}, None)
        with self.assertRaises(ValueError):
            stack.graph(CONFIG, "feature/shared", self.pulls, None)

    def test_pagination_excludes_forks_and_includes_deleted_merged_heads(self):
        def row(n, state, owner):
            head = f"feature/{n}"
            data = github_row(n, head, "main", {head: "1" * 40, "main": "2" * 40},
                              state=state, headRepository={"nameWithOwner": owner})
            if state == "MERGED":
                data.update(headRef=None, mergeCommit={"oid": "3" * 40})
            return data

        def request(access, document, variables):
            first = variables["after"] is None
            page = dict(totalCount=2, pageInfo=dict(hasNextPage=first, endCursor="page2"),
                        nodes=[row(1, "OPEN", "fork/widgets") if first else row(2, "OPEN", "example/widgets")])
            return dict(nameWithOwner="example/widgets", defaultBranchRef={"name": "main"},
                        pullRequests=page, p3=row(3, "MERGED", "example/widgets"))

        _, pulls = snapshot("", "example/widgets", {3}, request)
        self.assertEqual(set(pulls), {2, 3})
        self.assertEqual(pulls[3].merge, "3" * 40)
        self.assertIsNone(pulls[3].oid)

    def test_config_rejects_wrong_repo_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "config.json"
            for content in (json.dumps(CONFIG), '{"base":"one","base":"two"}'):
                file.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    stack.read_config(file, "other/widgets")


class RepositoryTests(unittest.TestCase):
    """Exercise merge-tree, commit-tree, exact leases and atomic pushes with real Git."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="stack test ")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo = root / "dirty checkout"
        self.repo.mkdir()
        git(self.repo, "init", "--quiet", "-b", "main")
        git(self.repo, "config", "user.name", "Example")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "config", "commit.gpgSign", "false")
        git(self.repo, "config", "core.hooksPath", str(root / "no-hooks"))
        self.origin = root / "origin.git"
        git(root, "init", "--bare", "--quiet", str(self.origin))
        self.url = self.origin.as_posix()
        self.config = root / "local.json"
        self.config.write_text(json.dumps(CONFIG), encoding="utf-8")
        self.args = Namespace(repo=self.repo, config=self.config, pr=None, push=None)
        self.base = self.commit("base", "base")
        self.a = self.commit("a", "first", self.base)
        self.b = self.commit("b", "second", self.base)
        self.shared, _ = stack.integrate(self.repo, self.a, self.b, "join")
        self.child = self.commit("child", "child", self.shared)
        self.leaf = self.commit("leaf", "leaf", self.child)
        self.heads = {"main": self.base, "feature/a": self.a, "feature/b": self.b,
                      "feature/shared": self.shared, "feature/child": self.child, "feature/leaf": self.leaf}
        self.seed(self.heads)
        (self.repo / "keep").write_text("uncommitted", encoding="utf-8")

    def commit(self, file, text, parent=None):
        if parent:
            git(self.repo, "read-tree", parent)
        blob = git(self.repo, "hash-object", "-w", "--stdin", data=text).stdout.strip()
        git(self.repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{file}")
        tree = git(self.repo, "write-tree").stdout.strip()
        args = ["-p", parent] if parent else []
        return git(self.repo, "commit-tree", tree, *args, "-m", text).stdout.strip()

    def seed(self, heads):
        git(self.repo, "push", self.url, *(f"{oid}:refs/heads/{name}" for name, oid in heads.items()))
        self.heads.update(heads)

    def preview(self, plan=None, pulls=None, *, latest=None):
        if pulls is None:
            pulls = {i: Pull(i, head, base, self.heads[head], self.heads[base])
                     for i, head, base in [(1, "feature/a", "main"), (2, "feature/b", "main"),
                                           (3, "feature/child", "feature/shared"), (4, "feature/leaf", "feature/child")]}
        self.args.push = plan
        output = io.StringIO()
        with (patch.object(stack, "repository", return_value=(self.url, "example/widgets")),
              patch.object(stack, "token", return_value=""),
              patch.object(stack, "snapshot", side_effect=[("main", pulls), ("main", pulls if latest is None else latest)]),
              contextlib.redirect_stdout(output)):
            code = stack.run(self.args)
        return code, output.getvalue()

    def test_parent_hotfix_propagates_through_three_prs_with_stale_child_base_oid(self):
        self.config.write_text(json.dumps(dict(CONFIG, auxiliaries={})), encoding="utf-8")
        hotfix = self.commit("fix", "hotfix", self.a)
        self.seed({"feature/a": hotfix})
        self.args.pr = 1
        pulls = {
            1: parse_pull(github_row(1, "feature/a", "main", self.heads)),
            3: parse_pull(github_row(3, "feature/child", "feature/a", self.heads, baseRefOid=self.a)),
            4: parse_pull(github_row(4, "feature/leaf", "feature/child", self.heads)),
        }
        code, report = self.preview(pulls=pulls)
        self.assertEqual(code, 0)
        self.assertIn("UPDATE    #3 feature/child <- feature/a", report)
        self.assertIn("UPDATE    #4 feature/leaf <- feature/child", report)
        self.assertEqual(stack.remote_heads(self.repo, self.url, self.heads), self.heads)
        plan = re.search(r"--push ([a-f0-9]+)", report)[1]
        self.preview(plan, pulls)
        actual = stack.remote_heads(self.repo, self.url, self.heads)
        self.assertTrue(stack.ancestor(self.origin, hotfix, actual["feature/child"]))
        self.assertTrue(stack.ancestor(self.origin, actual["feature/child"], actual["feature/leaf"]))
        self.assertEqual(actual["feature/a"], hotfix)

    def test_real_move_between_discovery_and_fetch_aborts(self):
        row = github_row(1, "feature/a", "main", self.heads)
        self.seed({"main": self.commit("extra", "advanced", self.base)})
        # Even a PR-associated OID matching Git must not hide movement since discovery.
        pulls = {1: parse_pull(dict(row, baseRefOid=self.heads["main"]))}
        with tempfile.TemporaryDirectory() as tmp:
            stack.prepare(Path(tmp), self.repo, False)
            with self.assertRaisesRegex(RuntimeError, "main moved during discovery"):
                stack.fetch(Path(tmp), self.url, {"main", "feature/a"}, pulls)

    def test_pre_push_snapshot_checks_live_tips_even_with_unchanged_topology(self):
        self.seed({"feature/a": self.commit("fix", "hotfix", self.a)})
        self.args.pr = 1
        pulls = {i: parse_pull(github_row(i, head, base, self.heads))
                 for i, head, base in [(1, "feature/a", "main"), (2, "feature/b", "main"),
                                       (3, "feature/child", "feature/shared")]}
        plan = re.search(r"--push ([a-f0-9]+)", self.preview(pulls=pulls)[1])[1]
        for oid in (self.base, None):
            latest = {**pulls, 2: replace(pulls[2], oid=oid)}
            with self.subTest(oid=oid), patch.object(stack, "publish") as publish:
                with self.assertRaisesRegex(RuntimeError, "feature/b"):
                    self.preview(plan, pulls, latest=latest)
                publish.assert_not_called()

    def test_standalone_plan_is_bound_to_the_explicit_pr(self):
        self.config.write_text(json.dumps(dict(CONFIG, auxiliaries={})), encoding="utf-8")
        advanced = self.commit("base", "new base", self.base)
        self.seed({"main": advanced})
        pulls = {5: Pull(5, "feature/a", "main", self.a, advanced)}
        _, full = self.preview(pulls=pulls)
        self.assertIn("0 managed branches", full)
        self.assertNotIn("--push", full)
        self.args.pr = 5
        _, report = self.preview(pulls=pulls)
        self.assertIn("UPDATE    #5 feature/a <- main", report)
        plan = re.search(r"--push ([a-f0-9]+)", report)[1]
        self.args.pr = None
        with self.assertRaisesRegex(ValueError, "no remaining branches"):
            self.preview(plan, pulls)
        self.assertEqual(stack.remote_heads(self.repo, self.url, self.heads), self.heads)
        self.args.pr = 5
        self.preview(plan, pulls)
        actual = stack.remote_heads(self.repo, self.url, self.heads)
        self.assertEqual({k for k in actual if actual[k] != self.heads[k]}, {"feature/a"})
        self.assertTrue(stack.ancestor(self.origin, advanced, actual["feature/a"]))
        self.assertTrue(stack.ancestor(self.origin, self.a, actual["feature/a"]))

    def test_preview_publish_idempotence_and_dirty_checkout(self):
        new = self.commit("fix", "fix", self.a)
        self.seed({"feature/a": new})
        status = git(self.repo, "status", "--porcelain").stdout
        pulls = {1: parse_pull(github_row(1, "feature/a", "main", self.heads, headRefOid=self.a)),
                 2: parse_pull(github_row(2, "feature/b", "main", self.heads)),
                 3: parse_pull(github_row(3, "feature/child", "feature/shared", self.heads)),
                 4: parse_pull(github_row(4, "feature/leaf", "feature/child", self.heads))}
        code, report = self.preview(pulls=pulls)
        self.assertEqual(code, 0)
        self.assertIn("3 update(s)", report)
        self.assertEqual(stack.remote_heads(self.repo, self.url, self.heads), self.heads)
        plan = re.search(r"--push ([a-f0-9]+)", report)[1]
        code, report = self.preview(plan, pulls)
        self.assertEqual(code, 0)
        self.assertEqual(report.count("PUSHED"), 3)
        self.heads = stack.remote_heads(self.repo, self.url, self.heads)
        for parent in (new, self.b, self.shared, self.leaf):
            self.assertTrue(stack.ancestor(self.origin, parent, self.heads["feature/leaf"]))
        self.assertIn("Nothing to publish", self.preview()[1])
        self.assertEqual(git(self.repo, "status", "--porcelain").stdout, status)
        self.assertEqual((self.repo / "keep").read_text(), "uncommitted")

    def test_second_parent_conflict_discards_partial_join(self):
        self.seed({"feature/a": self.commit("collision", "left", self.a),
                   "feature/b": self.commit("collision", "right", self.b)})
        code, report = self.preview()
        self.assertEqual(code, 2)
        self.assertIn("CONFLICT  feature/shared", report)
        self.assertIn("collision", report)
        self.assertEqual(report.count("BLOCKED"), 2)
        self.assertIn("0 update(s)", report)

    def test_stale_preview_and_remote_race_refused(self):
        updated = self.commit("update", "one", self.a)
        self.seed({"feature/a": updated})
        plan = re.search(r"--push ([a-f0-9]+)", self.preview()[1])[1]
        old = self.heads.copy()
        self.seed({"feature/b": self.commit("other", "two", self.b)})
        with self.assertRaisesRegex(ValueError, "plan changed"):
            self.preview(plan)
        with self.assertRaisesRegex(RuntimeError, "moved"):
            stack.publish(self.repo, self.url, old, {"feature/child": self.leaf})
        with self.assertRaisesRegex(ValueError, "non-fast-forward"):
            stack.publish(self.repo, self.url, self.heads, {"feature/a": self.base})
        self.assertEqual(stack.remote_heads(self.repo, self.url, self.heads), self.heads)

    def test_merged_commit_must_be_integrated(self):
        with self.assertRaisesRegex(ValueError, "not in main"):
            stack.simulate(self.repo, {}, self.heads, {1: self.a}, "main", {})

    def test_late_remote_change_rejects_entire_atomic_push(self):
        before = self.heads.copy()
        updated = self.commit("update", "concurrent", self.b)
        self.seed({"feature/b": updated})
        # The last read still sees the previous value. The server must reject both writes.
        with patch.object(stack, "remote_heads", return_value=before):
            with self.assertRaisesRegex(RuntimeError, "Push or verification"):
                stack.publish(self.repo, self.url, before, {"feature/a": self.shared, "feature/b": self.shared})
        self.assertEqual(stack.remote_heads(self.repo, self.url, self.heads), self.heads)

    def test_conflict_does_not_block_sibling(self):
        left = self.commit("base", "left", self.base)
        right = self.commit("base", "right", self.base)
        targets = {"feature/a": ["main"], "feature/child": ["feature/a"], "feature/b": ["main"]}
        heads = {**self.heads, "main": left, "feature/a": right}
        changes, blocked, _ = stack.simulate(self.repo, targets, heads, {}, "main", {})
        self.assertEqual(blocked, {"feature/a", "feature/child"})
        self.assertEqual(list(changes), ["feature/b"])
        self.assertTrue(stack.ancestor(self.repo, left, changes["feature/b"]))


if __name__ == "__main__":
    unittest.main()
