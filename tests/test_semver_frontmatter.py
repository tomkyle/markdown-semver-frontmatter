"""Behaviour tests for scripts/semver_frontmatter.py.

Run from the skill directory: python3 -m unittest discover -s tests -v.
"""
import contextlib
import importlib.util
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "semver_frontmatter.py"
SPEC = importlib.util.spec_from_file_location("semver_frontmatter", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SemverFrontmatterTests(unittest.TestCase):
    """CLI behaviour tests: bumps, preservation, skips, errors, safe writes."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "example.md"

    def doc(self, version="0.3.1", raw=None):
        """Write a frontmatter fixture with the given version."""
        if raw is None:
            raw = f'---\nversion: "{version}"\n---\n\n# Body\n'.encode("utf-8")
        self.file.write_bytes(raw)
        return raw

    def run_cli(self, *args, ok=True):
        """Run the CLI, assert the expected exit code and return the output."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = MODULE.main(list(args))
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 1
        if ok:
            self.assertEqual(code, 0, err.getvalue())
            return json.loads(out.getvalue())
        self.assertEqual(code, 2, err.getvalue())
        return err.getvalue()

    def test_patch_preserves_others_and_body(self):
        data = b'---\r\nauthor: "Example"\r\nversion: "0.3.1" # note\r\ntags: [a, b]\r\n---\r\n\r\n# Hello\r\n'
        self.file.write_bytes(data)
        result = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.1")
        self.assertEqual(result["new_version"], "0.3.2")
        self.assertTrue(result["version_changed"])
        self.assertEqual(self.file.read_bytes(), data.replace(b'version: "0.3.1"', b'version: "0.3.2"'))

    def test_minor_and_major_reset(self):
        self.doc(version="2.3.4")
        self.run_cli("bump", str(self.file), "--level", "minor", "--expect", "2.3.4")
        self.assertIn('version: "2.4.0"', self.file.read_text())
        self.run_cli("bump", str(self.file), "--level", "major", "--expect", "2.4.0")
        self.assertIn('version: "3.0.0"', self.file.read_text())

    def test_check_existing_version_is_read_only(self):
        body = '---\nversion: "0.3.1"\n---\n# Hello\n'
        self.file.write_text(body)
        result = self.run_cli("check", str(self.file))
        self.assertEqual(result["result"], "ok")
        self.assertEqual(result["old_version"], "0.3.1")
        self.assertFalse(result["version_changed"])
        self.assertEqual(self.file.read_text(), body)

    def test_missing_version_skipped_for_check_and_bump(self):
        body = "---\ncategory: reference\n---\n# Hello\n"
        self.file.write_text(body)
        for args in (("check", str(self.file)),
                     ("bump", str(self.file), "--level", "patch", "--expect", "0.3.1")):
            result = self.run_cli(*args)
            self.assertEqual((result["result"], result["reason"]), ("skipped", "no_version"))
            self.assertFalse(result["version_changed"])
            self.assertEqual(self.file.read_text(), body)

    def test_missing_frontmatter_skipped_for_check_and_bump(self):
        body = "# Hello\n\nA Markdown document.\n"
        self.file.write_text(body)
        self.assertEqual(self.run_cli("check", str(self.file))["reason"], "no_frontmatter")
        self.assertEqual(
            self.run_cli("bump", str(self.file), "--level", "minor", "--expect", "0.3.1")["reason"],
            "no_frontmatter",
        )
        self.assertEqual(self.file.read_text(), body)

    def test_other_extension_skipped_without_reading(self):
        other = self.file.with_suffix(".txt")
        content = b"\xff\xfe\x00not UTF-8"
        other.write_bytes(content)
        result = self.run_cli("bump", str(other), "--level", "major", "--expect", "1.0.0")
        self.assertEqual((result["result"], result["reason"]), ("skipped", "not_markdown"))
        self.assertEqual(other.read_bytes(), content)
        missing = self.file.with_suffix(".svg")
        self.assertEqual(self.run_cli("check", str(missing))["reason"], "not_markdown")
        self.assertFalse(missing.exists())

    def test_markdown_extensions_remain_case_insensitive(self):
        for suffix in (".MD", ".markdown", ".MARKDOWN"):
            with self.subTest(suffix=suffix):
                path = self.file.with_suffix(suffix)
                content = b"---\nversion: 0.3.1\n---\n"
                path.write_bytes(content)
                self.assertEqual(self.run_cli("check", str(path))["old_version"], "0.3.1")
                self.assertEqual(path.read_bytes(), content)

    def test_duplicate_version_rejected(self):
        body = "---\nversion: 1.0.0\nversion: 1.0.1\n---\n"
        self.file.write_text(body)
        err = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "1.0.0", ok=False)
        self.assertIn("Duplicate", err)
        self.assertEqual(self.file.read_text(), body)

    def test_invalid_present_version_rejected(self):
        body = "---\nversion: latest\n---\n"
        self.file.write_text(body)
        self.run_cli("check", str(self.file), ok=False)
        self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "latest", ok=False)
        self.assertEqual(self.file.read_text(), body)

    def test_expect_conflict(self):
        body = '---\nversion: "0.3.1"\n---\n'
        self.file.write_text(body)
        err = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.0", ok=False)
        self.assertIn("conflict", err)
        self.assertEqual(self.file.read_text(), body)

    def test_dry_run(self):
        body = '---\nversion: "0.3.1"\n---\n'
        self.file.write_text(body)
        result = self.run_cli("bump", str(self.file), "--level", "minor", "--expect", "0.3.1", "--dry-run")
        self.assertEqual(result["new_version"], "0.4.0")
        self.assertTrue(result["would_change"])
        self.assertFalse(result["version_changed"])
        self.assertTrue(result["dry_run"])
        self.assertEqual(self.file.read_text(), body)

    def test_dry_run_still_checks_expect(self):
        body = '---\nversion: "0.3.1"\n---\n'
        self.file.write_text(body)
        self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.0", "--dry-run", ok=False)
        self.assertEqual(self.file.read_text(), body)

    def test_bom_preserved(self):
        body = b"\xef\xbb\xbf---\nversion: 0.1.0\n---\n"
        self.file.write_bytes(body)
        self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.1.0")
        self.assertEqual(self.file.read_bytes(), body.replace(b"0.1.0", b"0.1.1"))

    def test_no_initialization_command(self):
        self.assertIn("invalid choice", self.run_cli("init", str(self.file), ok=False))

    def test_nested_version_is_not_top_level(self):
        body = "---\ninfo:\n  version: 0.2.0\n---\n"
        self.file.write_text(body)
        result = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.2.0")
        self.assertEqual(result["reason"], "no_version")
        self.assertEqual(self.file.read_text(), body)

    def test_unclosed_frontmatter_is_invalid(self):
        body = "---\nversion: 0.1.0\n# No closing line\n"
        self.file.write_text(body)
        self.run_cli("check", str(self.file), ok=False)
        self.assertEqual(self.file.read_text(), body)

    def test_cr_only_line_endings_preserved(self):
        content = b"---\rversion: 0.3.1\r---\rBody\r"
        self.doc(raw=content)
        result = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.1")
        self.assertEqual(result["new_version"], "0.3.2")
        self.assertEqual(self.file.read_bytes(), content.replace(b"0.3.1", b"0.3.2"))

    def test_version_without_space_is_not_a_field(self):
        content = b"---\nversion:1.0.0\n---\nbody\n"
        self.doc(raw=content)
        for args in (("check", str(self.file)),
                     ("bump", str(self.file), "--level", "patch", "--expect", "1.0.0")):
            result = self.run_cli(*args)
            self.assertEqual((result["result"], result["reason"]), ("skipped", "no_version"))
        self.assertEqual(self.file.read_bytes(), content)

    def test_hash_without_space_is_rejected_without_touching(self):
        content = b"---\nversion: 0.3.1#next\n---\nbody\n"
        self.doc(raw=content)
        self.run_cli("check", str(self.file), ok=False)
        self.assertEqual(self.file.read_bytes(), content)

    def test_block_scalars_and_empty_value_are_errors(self):
        for raw in (b"---\nversion: >\n  0.3.1\n---\nB\n",
                    b"---\nversion:\n  current: 0.3.1\n---\nB\n",
                    b"---\nversion:\n---\nB\n"):
            with self.subTest(raw=raw):
                self.doc(raw=raw)
                self.run_cli("check", str(self.file), ok=False)
                self.assertEqual(self.file.read_bytes(), raw)

    def test_unicode_line_separator_in_version_rejected_without_touching(self):
        content = "---\nversion: 0.3.1\u2028---\nBody\n".encode("utf-8")
        self.doc(raw=content)
        self.run_cli("check", str(self.file), ok=False)
        self.assertEqual(self.file.read_bytes(), content)

    def test_missing_file_reports_not_found_not_utf8(self):
        missing = self.file.with_name("does-not-exist.md")
        err = self.run_cli("check", str(missing), ok=False)
        self.assertIn("not found", err)
        self.assertNotIn("UTF-8", err)

    def test_directory_reports_not_a_file(self):
        folder = self.file.parent / "folder.md"
        folder.mkdir()
        err = self.run_cli("check", str(folder), ok=False)
        self.assertIn("Not a file", err)

    def test_permission_bits_preserved(self):
        for mode in (0o600, 0o755, 0o640):
            with self.subTest(mode=oct(mode)):
                content = self.doc(version="0.3.1")
                self.file.chmod(mode)
                self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.1")
                self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), mode)
                self.assertEqual(self.file.read_bytes(), content.replace(b"0.3.1", b"0.3.2"))

    def test_read_only_file_refused_without_touching(self):
        content = self.doc(version="0.3.1")
        self.file.chmod(0o444)
        err = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.1", ok=False)
        self.assertIn("read-only", err)
        self.assertEqual(self.file.read_bytes(), content)

    def test_check_on_read_only_file_still_works(self):
        content = self.doc(version="0.3.1")
        self.file.chmod(0o444)
        result = self.run_cli("check", str(self.file))
        self.assertEqual(result["old_version"], "0.3.1")
        self.assertEqual(self.file.read_bytes(), content)

    @unittest.skipIf(not hasattr(os, "symlink"), "symlinks are not supported")
    def test_symlink_refused_without_touching_link_or_target(self):
        content = self.doc(version="0.3.1")
        link = self.file.with_name("link.md")
        os.symlink(self.file.name, link)
        self.addCleanup(link.unlink)
        self.assertEqual(self.run_cli("check", str(link))["old_version"], "0.3.1")
        err = self.run_cli("bump", str(link), "--level", "patch", "--expect", "0.3.1", ok=False)
        self.assertIn("symlink", err)
        self.assertTrue(link.is_symlink())
        self.assertEqual(os.readlink(link), self.file.name)
        self.assertEqual(self.file.read_bytes(), content)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0,
                     "root bypasses directory permissions")
    def test_unwritable_directory_reported_as_error_without_touching(self):
        content = self.doc(version="0.3.1")
        self.file.parent.chmod(0o555)
        self.addCleanup(self.file.parent.chmod, 0o755)
        err = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.1", ok=False)
        self.assertIn("Cannot write file", err)
        self.assertEqual(self.file.read_bytes(), content)
        self.assertEqual([p.name for p in self.file.parent.iterdir()], [self.file.name])

    def test_failed_replace_leaves_file_and_no_temp_files(self):
        content = self.doc(version="0.3.1")
        with mock.patch.object(MODULE.os, "replace", side_effect=OSError("disk full")):
            err = self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.1", ok=False)
        self.assertIn("Cannot write file", err)
        self.assertEqual(self.file.read_bytes(), content)
        self.assertEqual([p.name for p in self.file.parent.iterdir()], [self.file.name])

    def test_write_replaces_file_atomically_without_leftovers(self):
        self.doc(version="0.3.1")
        before_inode = self.file.stat().st_ino
        self.run_cli("bump", str(self.file), "--level", "patch", "--expect", "0.3.1")
        self.assertNotEqual(self.file.stat().st_ino, before_inode)
        self.assertEqual([p.name for p in self.file.parent.iterdir()], [self.file.name])


if __name__ == "__main__":
    unittest.main()
