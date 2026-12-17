#!/usr/bin/env python3
"""Read-only drift check between this monorepo and the deployment repositories.

Compares the committed snapshot of QS_front with frontend/ and of QS_render with
backend/, and reports:

  missing  a file of the deployment repository that the monorepo lacks or has an
           older version of  -> the review copy is stale
  extra    a tracked file under frontend/ or backend/ that the deployment
           repository does not have  -> stale copy or hand-edited monorepo file

Nothing is written and no network access is used. Exit 0 means in sync, 1 means
drift, 2 means the check could not run. Line endings are normalized (CRLF -> LF)
before comparing, so a file that only differs in line endings is not drift.

Paths listed in scripts/sync_drift_allow.txt are reported as allowed, not drift.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sync_snapshot import committed_files, identity, load_allow  # noqa: E402

AREAS = (
    ('frontend', 'QS_front', 'QS_FRONT_PATH'),
    ('backend', 'QS_render', 'QS_RENDER_PATH'),
)
ALLOW_FILE = Path(__file__).resolve().parent / 'sync_drift_allow.txt'
# Duplicated trees that came from unpacking an archive into the wrong directory.
NESTED_DUPLICATES = (re.compile(r'(^|/)\.github/\.github(/|$)'), re.compile(r'backend/backend(/|$)'))


def normalize(data: bytes) -> bytes:
    return data.replace(b'\r\n', b'\n')


def tracked_files(root: Path, area: str) -> dict[str, bytes]:
    listing = subprocess.check_output(
        ['git', '-C', str(root), 'ls-tree', '-r', '-z', '--full-tree', 'HEAD', '--', area],
        stderr=subprocess.DEVNULL,
    )
    files: dict[str, bytes] = {}
    for entry in listing.split(b'\0'):
        if not entry:
            continue
        meta, name = entry.split(b'\t', 1)
        mode, kind, blob = meta.decode().split()
        if mode not in {'100644', '100755'} or kind != 'blob':
            continue
        files[name.decode()] = subprocess.check_output(
            ['git', '-C', str(root), 'cat-file', 'blob', blob], stderr=subprocess.DEVNULL
        )
    return files


def all_tracked(root: Path) -> list[str]:
    listing = subprocess.check_output(
        ['git', '-C', str(root), 'ls-tree', '-r', '-z', '--name-only', 'HEAD'], stderr=subprocess.DEVNULL)
    return [name.decode() for name in listing.split(b'\0') if name]


def nested_duplicates(root: Path) -> list[str]:
    return [name for name in all_tracked(root)
            if any(pattern.search(name) for pattern in NESTED_DUPLICATES)]


def head_sha(root: Path) -> str:
    return subprocess.check_output(
        ['git', '-C', str(root), 'rev-parse', '--short=7', 'HEAD'], stderr=subprocess.DEVNULL
    ).decode().strip()


def compare(root: Path, allow_path: Path = ALLOW_FILE) -> dict:
    allow = load_allow(allow_path)
    nested = set(nested_duplicates(root))
    report: dict = {'areas': [], 'drift': 0, 'allowed': 0}
    for area, expected, env_name in AREAS:
        source = Path(os.environ.get(env_name, str(root.parent / expected)))
        if not source.is_dir():
            raise ValueError(f'{env_name} points at a missing directory: {source}')
        source = identity(source, expected)
        wanted = committed_files(source)
        have = tracked_files(root, area)
        wanted_names = {f'{area}/{name}' for name in wanted}
        missing, extra, same = [], [], 0
        for name, (_, data) in sorted(wanted.items()):
            target_name = f'{area}/{name}'
            if target_name not in have:
                missing.append({'path': target_name, 'reason': 'absent in monorepo'})
            elif normalize(have[target_name]) != normalize(data):
                missing.append({'path': target_name, 'reason': 'content differs'})
            else:
                same += 1
        for name in sorted(have):
            # A duplicated tree is reported once, as a structure problem.
            if name in wanted_names or name in nested:
                continue
            extra.append({'path': name, 'reason': 'not in deployment repository'})
        allowed_here = []
        for bucket, items in (('missing', missing), ('extra', extra)):
            kept = []
            for item in items:
                reason = allow[bucket].get(item['path'])
                if reason is None:
                    kept.append(item)
                else:
                    allowed_here.append({'path': item['path'], 'side': bucket, 'reason': reason})
            if bucket == 'missing':
                missing = kept
            else:
                extra = kept
        report['areas'].append({
            'area': area, 'repository': expected, 'source_sha': head_sha(source),
            'identical': same, 'missing': missing, 'extra': extra, 'allowed': allowed_here,
        })
        report['drift'] += len(missing) + len(extra)
        report['allowed'] += len(allowed_here)
    report['monorepo_sha'] = head_sha(root)
    report['nested_duplicates'] = sorted(nested)
    report['drift'] += len(report['nested_duplicates'])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--format', choices=('text', 'github'), default='text',
                        help='github adds ::error annotations and a step summary table')
    parser.add_argument('--json', action='store_true', help='print the raw report as JSON')
    parser.add_argument('--allow-file', type=Path, default=ALLOW_FILE)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    try:
        report = compare(root, args.allow_file)
    except (ValueError, subprocess.CalledProcessError) as exc:
        print(f'error: drift check could not run: {exc}')
        return 2

    if args.json:
        print(json.dumps(report, indent=2))
        return 1 if report['drift'] else 0

    sources = ', '.join(f"{a['repository']} {a['source_sha']}" for a in report['areas'])
    print(f"Sync drift check — QuantScreen {report['monorepo_sha']} vs {sources}")
    print()
    for area in report['areas']:
        print(f"{area['area']}/ vs {area['repository']} ({area['source_sha']}): "
              f"{area['identical']} identical, {len(area['missing'])} missing, "
              f"{len(area['extra'])} extra, {len(area['allowed'])} allowed")
        for item in area['missing']:
            print(f"  DRIFT missing  {item['path']}  ({item['reason']})")
        for item in area['extra']:
            print(f"  DRIFT extra    {item['path']}  ({item['reason']})")
        print()
        for item in area['allowed']:
            print(f"  ok    {item['path']}  ({item['reason']})")
    for path in report['nested_duplicates']:
        print(f"  DRIFT nested   {path}  (duplicated tree inside the repository)")
    print()
    print(f"in sync ({report['allowed']} allowed exception(s))" if not report['drift']
          else f"drift: {report['drift']} file(s)")

    if args.format == 'github':
        for path in report['nested_duplicates']:
            print(f'::error file={path}::duplicated tree inside the repository')
        for area in report['areas']:
            for item in area['missing'] + area['extra']:
                print(f"::error file={item['path']}::{item['reason']} vs {area['repository']}")
        summary = os.environ.get('GITHUB_STEP_SUMMARY')
        if summary:
            with open(summary, 'a', encoding='utf-8') as stream:
                stream.write('| area | deployment repo | identical | missing | extra | allowed |\n')
                stream.write('|---|---|---|---|---|---|\n')
                for area in report['areas']:
                    stream.write(f"| `{area['area']}/` | `{area['repository']}`@`{area['source_sha']}` "
                                 f"| {area['identical']} | {len(area['missing'])} "
                                 f"| {len(area['extra'])} | {len(area['allowed'])} |\n")
                if report['drift']:
                    stream.write('\nDrift:\n\n```\n')
                    for path in report['nested_duplicates']:
                        stream.write(f'{path}  (duplicated tree inside the repository)\n')
                    for area in report['areas']:
                        for item in area['missing'] + area['extra']:
                            stream.write(f"{item['path']}  ({item['reason']})\n")
                    stream.write('```\n')
    return 1 if report['drift'] else 0


if __name__ == '__main__':
    sys.exit(main())
