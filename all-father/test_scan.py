import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import scan


class ScannerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "service.py").write_text(
            "raise RuntimeError()\ndef approve_revision(): pass\n")

    def search(self, **options):
        return scan.investigate(str(self.root), ["approve", "revision"], **options)

    def test_source_is_parsed_and_evidence_is_separated(self):
        (self.root / "test_service.py").write_text("def test_approve(): pass")
        (self.root / "ui.js").write_text("approveRevision('omit this line')")
        result = self.search()
        self.assertEqual({hit.group for hit in result.hits},
                         {"py-code", "py-test", "text-code"})
        _, report = scan.report(1, 1, "demo", result)
        self.assertIn("service.py:2", report)
        self.assertNotIn("omit this line", report)

    def test_skip_hidden_and_sensitive_names(self):
        for name in [".local.py", "credentials.py"]:
            (self.root / name).write_text("def approve(): pass")
        self.assertEqual(len(self.search().hits), 1)

    def test_no_symlink(self):
        try:
            (self.root / "alias.py").symlink_to(self.root / "service.py")
        except OSError:
            self.skipTest("Symbolic links unavailable")
        self.assertEqual(len(self.search().hits), 1)

    def test_invalid_syntax_does_not_hide_valid_results(self):
        (self.root / "broken.py").write_text("def ???")
        result = self.search()
        self.assertEqual(len(result.hits), 1)
        self.assertEqual(result.skipped["Python that didn't parse"], 1)

    def test_budget_before_read(self):
        with patch.object(scan, "MAX_TOTAL_BYTES", 5):
            result = self.search()
        self.assertTrue(result.truncated)
        self.assertFalse(result.files)

    def test_last_moment_cancellation(self):
        with self.assertRaises(scan.Stop):
            self.search(check=lambda done, total: done < total)
