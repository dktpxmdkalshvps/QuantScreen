import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SPEC=importlib.util.spec_from_file_location('sync_snapshot',Path(__file__).parents[1]/'scripts/sync_snapshot.py')
S=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(S)


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory(); self.base=Path(self.directory.name)
        self.root=self.make('QuantScreen'); self.front=self.make('QS_front'); self.back=self.make('QS_render')
        self.write(self.root,'frontend/package.json','old')
        self.write(self.front,'package.json','new')
        self.write(self.back,'app/main.py','# backend')
        for repo in (self.root,self.front,self.back): self.commit(repo)
        self.run_git(self.root,'switch','-c','fix/sync-test')

    def tearDown(self): self.directory.cleanup()

    def run_git(self,root,*args):
        return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL)

    def make(self,name):
        path=self.base/name; path.mkdir()
        self.run_git(path,'init')
        self.run_git(path,'remote','add','origin','https://github.com/dktpxmdkalshvps/'+name+'.git')
        return path

    def write(self,root,name,text):
        path=root/name; path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)

    def commit(self,root):
        self.run_git(root,'add','.')
        self.run_git(root,'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','fixture')

    def plan(self): return S.make_plan(self.root,self.front,self.back)[0]

    def test_dry_run_does_not_write(self):
        before=self.run_git(self.root,'status','--porcelain')
        plan=self.plan()
        self.assertTrue(plan['changes'])
        self.assertEqual((self.root/'frontend/package.json').read_text(),'old')
        self.assertFalse((self.root/'backend').exists())
        self.assertFalse((self.root/'SYNC_MANIFEST.md').exists())
        self.assertEqual(before,self.run_git(self.root,'status','--porcelain'))

    def test_research_file_deletion_blocks_all_apply(self):
        self.write(self.root,'backend/alembic/research.py','# must survive');self.commit(self.root)
        plan=self.plan()
        self.assertTrue(any(c['action'].startswith('would_delete') for c in plan['changes']))
        with self.assertRaisesRegex(ValueError,'Deletion candidates'):
            S.apply(self.root,self.front,self.back,plan['plan_hash'])
        self.assertEqual((self.root/'frontend/package.json').read_text(),'old')
        self.assertTrue((self.root/'backend/alembic/research.py').exists())

    def test_changed_or_missing_review_hash_and_dirty_tree_refused(self):
        for expected in ('', 'stale'):
            with self.assertRaises(ValueError): S.apply(self.root,self.front,self.back,expected)
        plan=self.plan();self.write(self.front,'untracked.txt','new')
        with self.assertRaisesRegex(ValueError,'clean sources'):
            S.apply(self.root,self.front,self.back,plan['plan_hash'])

    def test_explicit_reviewed_apply_copies_but_never_deletes(self):
        plan=self.plan();S.apply(self.root,self.front,self.back,plan['plan_hash'])
        self.assertEqual((self.root/'frontend/package.json').read_text(),'new')
        self.assertEqual((self.root/'backend/app/main.py').read_text(),'# backend')
        self.assertIn(self.run_git(self.back,'rev-parse','HEAD').decode().strip(),
                      (self.root/'SYNC_MANIFEST.md').read_text())

    def test_wrong_project_and_symlink_refused(self):
        self.run_git(self.front,'remote','set-url','origin','https://github.com/other/project.git')
        with self.assertRaises(ValueError): self.plan()
        self.run_git(self.front,'remote','set-url','origin','https://github.com/dktpxmdkalshvps/QS_front.git')
        outside=self.base/'outside';outside.write_text('keep')
        (self.root/'frontend/package.json').unlink();(self.root/'frontend/package.json').symlink_to(outside)
        with self.assertRaisesRegex(ValueError,'Symlink'): self.plan()
        self.assertEqual(outside.read_text(),'keep')

    def test_repo_allow_missing_path_is_not_copied(self):
        self.write(self.root,'frontend/.env.example','local value\n');self.commit(self.root)
        self.write(self.front,'.env.example','upstream value\n');self.commit(self.front)
        allow=self.root/'scripts'/'sync_drift_allow.txt'
        allow.parent.mkdir(exist_ok=True);allow.write_text('missing frontend/.env.example documents the live origin\n')
        self.commit(self.root)
        with mock.patch.object(S,'ALLOW_FILE',allow):
            plan=self.plan()
            self.assertEqual([c for c in plan['changes'] if c['path']=='frontend/.env.example'],[])
            S.apply(self.root,self.front,self.back,plan['plan_hash'])
        self.assertEqual((self.root/'frontend/.env.example').read_text(),'local value\n')

    def test_custom_allow_missing_path_is_not_copied_or_deleted(self):
        self.write(self.root,'frontend/.env.example','local value\n');self.commit(self.root)
        self.write(self.front,'.env.example','upstream value\n');self.commit(self.front)
        allow=self.base/'allow.txt';allow.write_text('missing frontend/.env.example documents the live origin\n')
        with mock.patch.object(S,'ALLOW_FILE',allow):
            plan=self.plan()
            self.assertEqual([c for c in plan['changes'] if c['path']=='frontend/.env.example'],[])
            S.apply(self.root,self.front,self.back,plan['plan_hash'])
        self.assertEqual((self.root/'frontend/.env.example').read_text(),'local value\n')

    def test_allowed_extra_path_is_excluded_from_deletion_candidates(self):
        self.write(self.root,'backend/integration_only.py','keep = 1\n');self.commit(self.root)
        before=self.plan()
        self.assertTrue(any(c['path']=='backend/integration_only.py' and
                            c['action'].startswith('would_delete') for c in before['changes']))
        allow=self.base/'allow.txt';allow.write_text('extra backend/integration_only.py CI migration only\n')
        with mock.patch.object(S,'ALLOW_FILE',allow):
            plan=self.plan()
            self.assertEqual([c for c in plan['changes'] if c['path']=='backend/integration_only.py'],[])
            self.assertFalse(any(c['action'].startswith('would_delete') for c in plan['changes']))
            S.apply(self.root,self.front,self.back,plan['plan_hash'])
        self.assertEqual((self.root/'backend/integration_only.py').read_text(),'keep = 1\n')

    def test_cli_default_is_dry_run(self):
        scripts=self.root/'scripts';scripts.mkdir()
        source=Path(__file__).parents[1]/'scripts/sync_snapshot.py'
        (scripts/'sync_snapshot.py').write_bytes(source.read_bytes());self.commit(self.root)
        env=dict(os.environ,QS_FRONT_PATH=str(self.front),QS_RENDER_PATH=str(self.back))
        p=subprocess.run(['python',str(scripts/'sync_snapshot.py')],env=env,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertIn('"mode": "dry-run"',p.stdout)
        self.assertEqual((self.root/'frontend/package.json').read_text(),'old')

if __name__=='__main__': unittest.main()
