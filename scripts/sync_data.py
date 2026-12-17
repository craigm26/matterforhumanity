#!/usr/bin/env python3
"""Sync tracks.json, board.json, times.json, and dryruns/*.json from craigm26/rtlab-runs and rebuild."""
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'site' / 'data'
DRYRUNS_OUT = DATA / 'dryruns'
RAW = 'https://raw.githubusercontent.com/craigm26/rtlab-runs/main/'
LOCAL_RUNS = ROOT.parent / 'rtlab-runs'
FILES = ('tracks.json', 'board.json', 'times.json', 'hypotheses.json')
DRYRUN_FILES = (
    'h3s-200gpa-dryrun.json',
    'feni-l10-dryrun.json',
    'nafeo2-pbe-dryrun.json',
    'si-diamond-dryrun.json',
    'pt-fcc-dryrun.json',
)


def main():
    use_remote = '--remote' in sys.argv
    DATA.mkdir(parents=True, exist_ok=True)
    DRYRUNS_OUT.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        if not use_remote and (LOCAL_RUNS / name).is_file():
            shutil.copy2(LOCAL_RUNS / name, DATA / name)
            print(f'copied local {LOCAL_RUNS / name} -> {DATA / name}')
        else:
            raw = urllib.request.urlopen(RAW + name, timeout=30).read()
            (DATA / name).write_bytes(raw)
            print(f'fetched {RAW + name} -> {DATA / name}')
    for name in DRYRUN_FILES:
        local_src = LOCAL_RUNS / 'dryruns' / name
        if not use_remote and local_src.is_file():
            shutil.copy2(local_src, DRYRUNS_OUT / name)
            print(f'copied local {local_src} -> {DRYRUNS_OUT / name}')
        else:
            raw = urllib.request.urlopen(RAW + 'dryruns/' + name, timeout=30).read()
            (DRYRUNS_OUT / name).write_bytes(raw)
            print(f'fetched {RAW}dryruns/{name} -> {DRYRUNS_OUT / name}')
    subprocess.run([sys.executable, str(ROOT / 'scripts' / 'build.py')], check=True)


if __name__ == '__main__':
    main()
