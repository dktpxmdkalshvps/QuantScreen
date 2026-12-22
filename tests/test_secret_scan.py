"""Synthetic fixtures only: exercise the scanner without printing matching data."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).parents[1] / 'scripts/verify_no_sensitive_files.sh'
LOCAL = 'postgresql://qs_ci:fixture@127.0.0.1:5432/qs_ci_source'


class SecretScanTests(unittest.TestCase):
    def scan(self, value, tracked=True):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'scripts').mkdir()
            script = root / 'scripts/verify_no_sensitive_files.sh'
            shutil.copyfile(SCRIPT, script)
            (root / 'config.py').write_text(value)
            if tracked:
                subprocess.run(['git', 'init', '-q', folder], check=True)
                subprocess.run(['git', '-C', folder, 'add', '.'], check=True)
            return subprocess.run(['bash', str(script)], capture_output=True).returncode

    def test_loopback_only_is_allowed(self):
        self.assertEqual(self.scan('DATABASE_URL=' + LOCAL), 0)

    def test_other_secret_on_same_line_is_not_hidden(self):
        for tracked in (True, False):
            for value in ('API_' + 'KEY=FAKE_REVIEW_TOKEN; DATABASE_URL=' + LOCAL,
                          'DATABASE_URL=' + LOCAL + '; API_' + 'KEY=FAKE_REVIEW_TOKEN'):
                self.assertEqual(self.scan(value, tracked), 1)

    def test_nonlocal_url_is_rejected(self):
        self.assertEqual(self.scan('DATABASE_' + 'URL=postgresql://' + 'user:fixture@db.example:5432/database'), 1)
