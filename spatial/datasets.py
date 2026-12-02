#!/usr/bin/env python3
"""Fetch or verify the inputs listed in research/spatial/data/*.tsv."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'research/spatial/data'
UA = 'fsr4-handheld-dataset/1.0 (research reproduction)'


def rows(name):
    with (DATA/name).open(newline='') as stream:
        yield from csv.DictReader(stream, delimiter='\t')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def check(path, size, sha):
    if not path.is_file():
        return False, 'missing'
    actual = path.stat().st_size
    if actual != int(size):
        return False, f'size {actual} != {size}'
    if digest(path) != sha:
        return False, 'sha256 mismatch'
    return True, 'ok'


def verify_screenshots(dest):
    failed = 0
    for row in rows('screenshots.tsv'):
        path = dest/row['title']/row['filename']
        ok, why = check(path, row['bytes'], row['sha256'])
        print(('ok   ' if ok else 'FAIL ') + str(path) + ('' if ok else f' ({why})'))
        failed += not ok
    return failed


def fetch_screenshots(dest):
    failed = 0
    for row in rows('screenshots.tsv'):
        path = dest/row['title']/row['filename']
        ok, _ = check(path, row['bytes'], row['sha256'])
        if ok:
            print('cached', path)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(row['source_url'], headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                data = response.read()
        except Exception as error:
            print('FAIL  ', path, error)
            failed += 1
            continue
        if len(data) != int(row['bytes']) or hashlib.sha256(data).hexdigest() != row['sha256']:
            print('FAIL  ', path, 'downloaded bytes do not match the manifest')
            failed += 1
            continue
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            stream.write(data)
            temporary = stream.name
        os.replace(temporary, path)
        print('saved ', path)
    return failed


def verify_clips(root):
    failed = 0
    for row in rows('clips.tsv'):
        path = root/row['file']
        ok, why = check(path, row['bytes'], row['sha256'])
        print(('ok   ' if ok else 'FAIL ') + str(path) + ('' if ok else f' ({why})'))
        failed += not ok
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('fetch', 'verify'))
    parser.add_argument('dataset', choices=('screenshots', 'clips'))
    parser.add_argument('--dest', type=Path, help='screenshot root (default: .cache/ls1/screenshots/public)')
    parser.add_argument('--root', type=Path, default=ROOT, help='clip root (default: repository root)')
    args = parser.parse_args()
    if args.dataset == 'clips':
        if args.action != 'verify':
            parser.error('clip downloads are intentionally not automated; see research/spatial/DATASETS.md')
        failed = verify_clips(args.root)
    else:
        dest = args.dest or ROOT/'.cache/ls1/screenshots/public'
        failed = (fetch_screenshots(dest) if args.action == 'fetch' else verify_screenshots(dest))
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
