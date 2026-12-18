import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / 'scripts'
SPEC = importlib.util.spec_from_file_location('check_sync_drift', SCRIPTS / 'check_sync_drift.py')
D = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(D)


class DriftTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(); self.base = Path(self.directory.name)
        self.root = self.make('QuantScreen'); self.front = self.make('QS_front'); self.back = self.make('QS_render')
        self.write(self.root, 'frontend/package.json', '{"name":"app"}\n')
        self.write(self.front, 'package.json', '{"name":"app"}\n')
        self.write(self.root, 'backend/app/main.py', 'app = 1\n')
        self.write(self.back, 'app/main.py', 'app = 1\n')
        self.allow = self.base / 'allow.txt'
        self.allow.write_text('')
        self.previous = {k: os.environ.get(k) for k in ('QS_FRONT_PATH', 'QS_RENDER_PATH')}
        os.environ['QS_FRONT_PATH'] = str(self.front)
        os.environ['QS_RENDER_PATH'] = str(self.back)
        self.commit_all()

    def tearDown(self):
        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.directory.cleanup()

    def run_git(self, root, *args):
        return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.DEVNULL)

    def make(self, name):
        path = self.base / name; path.mkdir()
        self.run_git(path, 'init')
        self.run_git(path, 'remote', 'add', 'origin', 'https://github.com/dktpxmdkalshvps/' + name + '.git')
        return path

    def write(self, root, name, text, newline='\n'):
        path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.replace('\n', newline).encode())

    def commit(self, root):
        self.run_git(root, 'add', '.')
        self.run_git(root, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                     'commit', '-m', 'fixture')

    def commit_all(self):
        for repo in (self.root, self.front, self.back):
            self.commit(repo)

    def report(self):
        return D.compare(self.root, self.allow)

    def test_matching_snapshots_have_no_drift(self):
        report = self.report()
        self.assertEqual(report['drift'], 0)
        self.assertEqual([a['identical'] for a in report['areas']], [1, 1])

    def test_line_endings_are_not_drift(self):
        self.write(self.root, 'frontend/package.json', '{"name":"app"}\n', newline='\r\n')
        self.commit(self.root)
        self.assertEqual(self.report()['drift'], 0)

    def test_changed_file_is_drift(self):
        self.write(self.root, 'backend/app/main.py', 'app = 2\n')
        self.commit(self.root)
        report = self.report()
        self.assertEqual(report['drift'], 1)
        self.assertEqual(report['areas'][1]['missing'][0]['path'], 'backend/app/main.py')

    def test_stale_copy_is_drift(self):
        self.write(self.root, 'backend/legacy/old.py', 'old = 1\n')
        self.commit(self.root)
        report = self.report()
        self.assertEqual(report['drift'], 1)
        self.assertEqual(report['areas'][1]['extra'][0]['path'], 'backend/legacy/old.py')

    def test_allow_file_suppresses_listed_paths_only(self):
        self.write(self.root, 'backend/only_integration.py', 'migration\n')
        self.commit(self.root)
        self.assertEqual(self.report()['drift'], 1)
        self.allow.write_text('extra backend/only_integration.py integration only\n')
        self.assertEqual(self.report()['drift'], 0)

    def test_unlisted_source_only_file_is_drift(self):
        self.write(self.back, 'docs/new.md', 'new\n')
        self.commit(self.back)
        report = self.report()
        self.assertEqual(report['drift'], 1)
        self.assertEqual(report['areas'][1]['missing'][0]['path'], 'backend/docs/new.md')
        self.allow.write_text('missing backend/docs/new.md kept elsewhere\n')
        self.assertEqual(self.report()['drift'], 0)

    def test_duplicated_tree_is_drift(self):
        self.write(self.root, '.github/.github/workflows/verify.yml', 'name: Verify\n')
        self.commit(self.root)
        report = self.report()
        self.assertEqual(report['nested_duplicates'], ['.github/.github/workflows/verify.yml'])
        self.assertEqual(report['drift'], 1)

    def test_allow_file_rejects_bad_lines(self):
        self.allow.write_text('bogus backend/app/main.py reason\n')
        with self.assertRaises(ValueError):
            self.report()


if __name__ == '__main__':
    unittest.main()
