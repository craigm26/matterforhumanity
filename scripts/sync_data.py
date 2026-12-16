#!/usr/bin/env python3
"""Sync tracks.json, board.json, and times.json from craigm26/rtlab-runs (local checkout or GitHub main) and rebuild."""
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'site' / 'data'
RAW = 'https://raw.githubusercontent.com/craigm26/rtlab-runs/main/'
LOCAL_RUNS = ROOT.parent / 'rtlab-runs'
FILES = ('tracks.json', 'board.json', 'times.json')


def main():
    use_remote = '--remote' in sys.argv
    DATA.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        if not use_remote and (LOCAL_RUNS / name).is_file():
            shutil.copy2(LOCAL_RUNS / name, DATA / name)
            print(f'copied local {LOCAL_RUNS / name} -> {DATA / name}')
        else:
            raw = urllib.request.urlopen(RAW + name, timeout=30).read()
            (DATA / name).write_bytes(raw)
            print(f'fetched {RAW + name} -> {DATA / name}')
    subprocess.run([sys.executable, str(ROOT / 'scripts' / 'build.py')], check=True)


if __name__ == '__main__':
    main()
