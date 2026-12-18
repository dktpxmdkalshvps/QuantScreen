"""Plan-only by default. Apply copies committed files; deletion is never automatic."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

EXCLUDED={'.git','node_modules','.next','.vercel','__pycache__','.venv','venv'}
ALLOW_FILE=Path(__file__).resolve().parent/'sync_drift_allow.txt'


def load_allow(path=None):
    """Read the intentional-divergence list shared with check_sync_drift.py."""
    allow={'extra':{},'missing':{}}
    path=Path(ALLOW_FILE if path is None else path)
    if not path.exists(): return allow
    for number,line in enumerate(path.read_text(encoding='utf-8').splitlines(),1):
        stripped=line.strip()
        if not stripped or stripped.startswith('#'): continue
        parts=stripped.split(None,2)
        if len(parts)<2 or parts[0] not in allow:
            raise ValueError(f'{path.name}:{number}: expected "<extra|missing> <path> [reason]"')
        allow[parts[0]][parts[1]]=parts[2] if len(parts)>2 else ''
    return allow


def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL)


def identity(root,repository):
    root=Path(root).resolve()
    if git(root,'rev-parse','--show-toplevel').decode().strip()!=str(root):
        raise ValueError('Each source/target must be a repository root')
    origin=git(root,'remote','get-url','origin').decode().strip().rstrip('/')
    allowed={f'https://github.com/dktpxmdkalshvps/{repository}',
             f'https://github.com/dktpxmdkalshvps/{repository}.git',
             f'git@github.com:dktpxmdkalshvps/{repository}.git'}
    if origin not in allowed:
        raise ValueError('Unexpected repository origin; refusing cross-project sync')
    return root


def included(name):
    path=Path(name)
    if path.is_absolute() or '..' in path.parts or any(p in EXCLUDED for p in path.parts): return False
    if any(p.startswith('.env') and p!='.env.example' for p in path.parts): return False
    return path.suffix not in {'.pyc','.db','.sqlite','.sqlite3'}


def no_symlink(root,relative):
    current=root
    for part in Path(relative).parts:
        current=current/part
        if current.is_symlink(): raise ValueError('Symlink in synchronization path')


def sha(data): return hashlib.sha256(data).hexdigest()
def content_sha(data): return hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()


def committed_files(root, area=None, include=included, strict=True):
    files={}
    paths=('--',area) if area else ()
    for entry in git(root,'ls-tree','-rz','--full-tree','HEAD',*paths).split(b'\0'):
        if not entry: continue
        metadata,name=entry.split(b'\t',1)
        mode,kind,blob=metadata.decode().split()
        name=name.decode()
        if not include(name): continue
        if mode not in {'100644','100755'} or kind!='blob':
            if strict: raise ValueError('Unsupported symlink/submodule entry')
            continue
        files[name]=(mode,git(root,'cat-file','blob',blob))
    return files


def make_plan(root,front,back):
    root=identity(root,'QuantScreen')
    allow=load_allow()
    entries=[]; sources={}; blobs={}
    for area,source,expected in [('frontend',front,'QS_front'),('backend',back,'QS_render')]:
        source=identity(source,expected)
        sources[area]={'repository':expected,'path':str(source),
                       'commit':git(source,'rev-parse','HEAD').decode().strip()}
        files=committed_files(source)
        if not files: raise ValueError('Empty source snapshot')
        if (area=='frontend' and 'package.json' not in files) or (area=='backend' and 'app/main.py' not in files):
            raise ValueError('Source is not the expected application')
        expected_names=set()
        for name,(mode,data) in files.items():
            target_name=area+'/'+name
            # An allowed divergence is neither created nor deleted here.
            expected_names.add(target_name)
            if target_name in allow['missing']: continue
            no_symlink(root,target_name)
            target=root/target_name
            if target.exists() and not target.is_file(): raise ValueError('Target path is not a file')
            before=content_sha(target.read_bytes()) if target.exists() else None
            after=content_sha(data)
            if before!=after:
                entries.append({'path':target_name,'action':'create' if before is None else 'update',
                                'before':before,'after':after,'mode':mode})
                blobs[target_name]=(mode,data)
        tracked=git(root,'ls-files','-z','--',area).decode().split('\0')
        for name in tracked:
            if name and included(name) and name not in expected_names and name not in allow['extra']:
                no_symlink(root,name)
                entries.append({'path':name,'action':'would_delete_but_apply_is_blocked'})
    plan={'target':str(root),'target_commit':git(root,'rev-parse','HEAD').decode().strip(),
          'sources':sources,'changes':sorted(entries,key=lambda x:x['path']),
          'deletion_policy':'never automatic; resolve on a separate reviewed change'}
    plan['plan_hash']=sha(json.dumps(plan,sort_keys=True,separators=(',',':')).encode())
    return plan,blobs


def apply(root,front,back,expected_hash):
    plan,blobs=make_plan(root,front,back)
    if not expected_hash or expected_hash!=plan['plan_hash']:
        raise ValueError('Run a fresh dry-run and supply its exact --plan-hash')
    root=Path(root).resolve()
    branch=git(root,'branch','--show-current').decode().strip()
    if not branch or branch in {'main','master'}:
        raise ValueError('Apply requires a dedicated feature branch')
    for repo in (root,Path(front).resolve(),Path(back).resolve()):
        if git(repo,'status','--porcelain').strip():
            raise ValueError('Apply requires clean sources and target, including untracked files')
    if any(c['action']=='would_delete_but_apply_is_blocked' for c in plan['changes']):
        raise ValueError('Deletion candidates exist; no files changed. Review unique research/migration files separately')
    if make_plan(root,front,back)[0]['plan_hash']!=expected_hash:
        raise ValueError('Snapshot changed during verification')
    no_symlink(root,"SYNC_MANIFEST.md")
    manifest_path=root/"SYNC_MANIFEST.md"
    if manifest_path.exists() and not manifest_path.is_file():
        raise ValueError("Sync manifest is not a regular file")
    for name,(mode,data) in blobs.items():
        no_symlink(root,name)
        target=root/name
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as stream:
            temporary=Path(stream.name); stream.write(data)
        temporary.chmod(0o755 if mode=='100755' else 0o644)
        os.replace(temporary,target)
    # This records source SHAs, never rewrites an executable shell heredoc.
    manifest='# Sync Manifest\n\nSources copied from committed snapshots. No automatic deletion.\n\n'
    for area,item in plan['sources'].items():
        manifest+=f"- {area}: {item['repository']} `{item['commit']}`\n"
    (root/'SYNC_MANIFEST.md').write_text(manifest)
    return plan


def main():
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group()
    modes.add_argument('--dry-run',action='store_true',help='Default: print a plan without writing files')
    modes.add_argument('--apply',action='store_true')
    p.add_argument('--plan-hash')
    a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    def source(name,default):
        path=Path(os.environ.get(name,str(root.parent/default)))
        return path if path.is_absolute() else root/path
    front=source('QS_FRONT_PATH','QS_front'); back=source('QS_RENDER_PATH','QS_render')
    try:
        plan=apply(root,front,back,a.plan_hash) if a.apply else make_plan(root,front,back)[0]
    except (ValueError,subprocess.CalledProcessError) as exc:
        p.exit(2,f'Sync refused: {exc}\n')
    print(json.dumps({'mode':'apply' if a.apply else 'dry-run','plan':plan},indent=2))

if __name__=='__main__': main()

