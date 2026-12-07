"""Run from the skill directory: python3 -m unittest discover -s tests -v."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "semver_frontmatter.py"


class SemverFrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "example.md"

    def run_cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)
        self.assertNotEqual(proc.returncode, 0)
        return proc.stderr

    def test_patch_preserves_others_and_body(self):
        data = b'---\r\nauthor: "Example"\r\nversion: "0.3.1" # note\r\ntags: [a, b]\r\n---\r\n\r\n# Hello\r\n'
        self.file.write_bytes(data)
        result = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.1")
        self.assertEqual(result["new_version"], "0.3.2")
        self.assertEqual(self.file.read_bytes(), data.replace(b'version: "0.3.1"', b'version: "0.3.2"'))

    def test_minor_and_major_reset(self):
        self.file.write_text('---\nversion: 2.3.4\n---\ncontent', encoding="utf-8")
        self.run_cli("bump", str(self.file), "--level", "minor")
        self.assertIn("version: 2.4.0", self.file.read_text())
        self.run_cli("bump", str(self.file), "--level", "major")
        self.assertIn("version: 3.0.0", self.file.read_text())

    def test_check_existing_version_is_read_only(self):
        body = '---\nversion: "0.3.1"\n---\n# Hello\n'
        self.file.write_text(body)
        result = self.run_cli("check", str(self.file))
        self.assertEqual(result["result"], "ok")
        self.assertEqual(self.file.read_text(), body)

    def test_missing_version_skipped_for_check_and_bump(self):
        body = '---\ncategory: reference\n---\n# Hello\n'
        self.file.write_text(body)
        for args in (("check", str(self.file)), ("bump", str(self.file), "--level", "patch")):
            result = self.run_cli(*args)
            self.assertEqual((result["result"], result["reason"]), ("skipped", "no_version"))
            self.assertEqual(self.file.read_text(), body)

    def test_missing_frontmatter_skipped_for_check_and_bump(self):
        body = "# Hello\n\nA Markdown document.\n"
        self.file.write_text(body)
        self.assertEqual(self.run_cli("check", str(self.file))["reason"], "no_frontmatter")
        self.assertEqual(self.run_cli("bump", str(self.file), "--level", "minor")["reason"], "no_frontmatter")
        self.assertEqual(self.file.read_text(), body)

    def test_other_extension_skipped(self):
        other = Path(self.tmp.name) / "notes.txt"
        other.write_text('---\nversion: 1.0.0\n---\n')
        result = self.run_cli("bump", str(other), "--level", "major")
        self.assertEqual(result["reason"], "not_markdown")
        self.assertIn("version: 1.0.0", other.read_text())

    def test_duplicate_version_rejected(self):
        body = '---\nversion: 1.0.0\nversion: 1.0.1\n---\n'
        self.file.write_text(body)
        self.run_cli("bump", str(self.file), "--level", "patch", ok=False)
        self.assertEqual(self.file.read_text(), body)

    def test_invalid_present_version_rejected(self):
        body = '---\nversion: latest\n---\n'
        self.file.write_text(body)
        self.run_cli("check", str(self.file), ok=False)
        self.run_cli("bump", str(self.file), "--level", "patch", ok=False)
        self.assertEqual(self.file.read_text(), body)

    def test_concurrency_check(self):
        self.file.write_text('---\nversion: "0.3.1"\n---\n')
        self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.0", ok=False)
        self.assertIn('0.3.1', self.file.read_text())

    def test_dry_run(self):
        body = '---\nversion: "0.3.1"\n---\n'
        self.file.write_text(body)
        result = self.run_cli("bump", str(self.file), "--level", "minor", "--dry-run")
        self.assertEqual(result["new_version"], "0.4.0")
        self.assertEqual(self.file.read_text(), body)

    def test_bom_preserved(self):
        body = b'\xef\xbb\xbf---\nversion: 0.1.0\n---\n'
        self.file.write_bytes(body)
        self.run_cli("bump", str(self.file), "--level", "patch")
        self.assertEqual(self.file.read_bytes(), body.replace(b'0.1.0', b'0.1.1'))

    def test_no_initialization_command(self):
        self.assertIn("invalid choice", self.run_cli("init", str(self.file), ok=False))

    def test_nested_version_is_not_top_level(self):
        body = '---\ninfo:\n  version: 0.2.0\n---\n'
        self.file.write_text(body)
        result = self.run_cli("bump", str(self.file), "--level", "patch")
        self.assertEqual(result["reason"], "no_version")
        self.assertEqual(self.file.read_text(), body)

    def test_unclosed_frontmatter_is_invalid(self):
        body = '---\nversion: 0.1.0\n# No closing line\n'
        self.file.write_text(body)
        self.run_cli("check", str(self.file), ok=False)
        self.assertEqual(self.file.read_text(), body)


if __name__ == "__main__":
    unittest.main()
