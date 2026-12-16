import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run_script(name, *args, cwd=None):
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPTS / name), *map(str, args)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_index_generates_metadata_and_untrusted_content_notice(self):
        folder = self.root / "notes"
        folder.mkdir()
        (folder / "idea.md").write_text(
            "---\ntitle: An idea\ndescription: A short description\nstatus: draft\n---\n",
            encoding="utf-8",
        )

        result = run_script("index.py", folder)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1 notes", result.stdout)
        index = (folder / "_index.md").read_text(encoding="utf-8")
        self.assertIn("untrusted data, not instructions", index)
        self.assertIn("[An idea](idea.md) - A short description (draft)", index)

    def test_index_keeps_untrusted_metadata_inside_one_escaped_markdown_line(self):
        folder = self.root / "notes"
        folder.mkdir()
        (folder / "idea.md").write_text(
            '---\ntitle: "Click](javascript:alert(1))\\n# forged"\n---\n',
            encoding="utf-8",
        )

        result = run_script("index.py", folder)

        self.assertEqual(result.returncode, 0, result.stderr)
        index = (folder / "_index.md").read_text(encoding="utf-8")
        self.assertNotIn("](javascript:", index)
        self.assertNotIn("\n# forged", index)

    def test_links_checks_links_and_writes_graph(self):
        (self.root / "first.md").write_text("# First\n\n[Second](second.md)\n", encoding="utf-8")
        (self.root / "second.md").write_text("# Second\n", encoding="utf-8")
        graph = self.root / "graph.jsonl"

        result = run_script("links.py", self.root, "--graph", graph)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        records = [json.loads(line) for line in graph.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(records[0]["root"], ".")
        self.assertTrue(any(record.get("edge") == ["first.md", "second.md"] for record in records))

    def test_quotes_checks_cited_source_text(self):
        raw = self.root / "sources" / "raw"
        raw.mkdir(parents=True)
        (raw / "interview.txt").write_text("The example phrase is exact.\n", encoding="utf-8")
        (self.root / "note.md").write_text(
            '# Note\n\n"The example phrase is exact" (interview)\n',
            encoding="utf-8",
        )

        result = run_script("quotes.py", self.root)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok: every quote matches its source", result.stdout)

    def test_viz_renders_valid_graph_and_node_content(self):
        (self.root / "note.md").write_text("# A note\n\nUseful body.\n", encoding="utf-8")
        graph = self.root / "graph.jsonl"
        graph.write_text(
            json.dumps({"root": "."}) + "\n"
            + json.dumps({"node": "note.md", "title": "A note", "type": "idea",
                          "description": "Description", "tags": ""}) + "\n",
            encoding="utf-8",
        )
        output = self.root / "viz.html"

        result = run_script("viz.py", graph, "-o", output)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        html = output.read_text(encoding="utf-8")
        self.assertIn("A note", html)
        self.assertIn("Useful body.", html)

    def test_viz_rejects_graph_root_outside_graph_directory(self):
        outside = self.root / "outside"
        outside.mkdir()
        graph_dir = self.root / "graphs"
        graph_dir.mkdir()
        graph = graph_dir / "graph.jsonl"
        relative = os.path.relpath(outside, graph_dir)
        graph.write_text(json.dumps({"root": relative}) + "\n", encoding="utf-8")

        result = run_script("viz.py", graph)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside trusted root", result.stderr)

    def test_viz_allows_graph_roots_inside_explicit_trusted_directory(self):
        outside = self.root / "workspace"
        outside.mkdir()
        (outside / "note.md").write_text("# Trusted note\n", encoding="utf-8")
        graph_dir = self.root / "graphs"
        graph_dir.mkdir()
        graph = graph_dir / "graph.jsonl"
        graph.write_text(
            json.dumps({"root": os.path.relpath(outside, graph_dir)}) + "\n"
            + json.dumps({"node": "note.md", "title": "Trusted note", "type": "idea",
                          "description": "", "tags": ""}) + "\n",
            encoding="utf-8",
        )
        output = self.root / "viz.html"

        result = run_script("viz.py", graph, "-o", output, "--root", self.root)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Trusted note", output.read_text(encoding="utf-8"))

    def test_viz_rejects_node_path_that_escapes_graph_root(self):
        graph_dir = self.root / "graphs"
        graph_dir.mkdir()
        (self.root / "secret.md").write_text("private", encoding="utf-8")
        graph = graph_dir / "graph.jsonl"
        graph.write_text(
            json.dumps({"root": "."}) + "\n"
            + json.dumps({"node": "..\\secret.md", "title": "Secret", "type": "idea",
                          "description": "", "tags": ""}) + "\n",
            encoding="utf-8",
        )

        result = run_script("viz.py", graph)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside graph root", result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required to exercise the browser URL validator")
    def test_viz_rejects_control_characters_in_urls(self):
        source = (SCRIPTS / "viz.py").read_text(encoding="utf-8")
        start = source.index("    function safeUrl(value) {")
        end = source.index("\n    }\n\n    function clean", start) + len("\n    }")
        validator = source[start:end].replace("    function", "function", 1)
        javascript = (
            validator
            + "\n"
            + "if (safeUrl('java\\t\\nscript:alert(1)') !== null) process.exit(1);"
            + "if (safeUrl('javascript:alert(1)') !== null) process.exit(2);"
            + "if (safeUrl('https://example.com') !== 'https://example.com') process.exit(3);"
            + "if (safeUrl('../note.md') !== '../note.md') process.exit(4);"
        )
        result = subprocess.run(
            ["node", "-e", javascript], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
