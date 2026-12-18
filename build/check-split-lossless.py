#!/usr/bin/env python3
"""Split-lossless check for AK Premium: app.js vs (unhashed core.js + unhashed tools/*.js).

Compares the MULTISET (Counter) of code lines, dropping blank lines and lines
whose stripped form starts with //, /*, */, *. Excludes hashed copies and
common.js (hand-maintained, not split from app.js). Compares Counters, not
sorted lists.
"""
import re
from collections import Counter
from pathlib import Path

BUILD = Path('/home/hatch/workspace/ak-premium-v4-build')
OUT = Path('/home/hatch/workspace/ak-premium-v4')


def code_lines(path):
    out = []
    for ln in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith('//') or s.startswith('/*') or s.startswith('*/') or s.startswith('*'):
            continue
        out.append(ln)
    return out


def main():
    src = Counter(code_lines(BUILD / 'app.js'))
    split = Counter(code_lines(OUT / 'assets/js/core.js'))
    hashed = re.compile(r'\.[0-9a-f]{10}\.js$')
    tools = sorted(OUT.glob('assets/js/tools/*.js'))
    n_tools = 0
    for p in tools:
        if hashed.search(p.name):
            continue
        split.update(code_lines(p))
        n_tools += 1
    print(f'app.js lines: {sum(src.values())} | split lines: {sum(split.values())} | tool files: {n_tools}')
    if src == split:
        print(f'SPLIT-LOSSLESS OK: {sum(src.values())} = {sum(split.values())}')
        return 0
    only_src = src - split
    only_split = split - src
    print(f'MISMATCH: only in app.js: {sum(only_src.values())} lines, only in split: {sum(only_split.values())} lines')
    for ln, c in list(only_src.items())[:10]:
        print(f'  APP-ONLY x{c}: {ln[:120]}')
    for ln, c in list(only_split.items())[:10]:
        print(f'  SPLIT-ONLY x{c}: {ln[:120]}')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
