#!/usr/bin/env python
"""Controls for tools/thorlaks_page_driver.py. Default is a dry run that prints the fixture plan;
--suite NAME --run creates fixtures under _work/_scratch/driver_fixtures/NAME (never over an
existing suite), runs the planted controls FIRST, then the production page 220 dry run, and appends
everything to driver_fixtures/controls.txt. Fixtures only ever receive --apply; production is
dry-run only. Never opens or copies images. Ported 2026-11-06 (s13o) from
_work/_scratch/s13m/q/J5_out/run_controls.py with three controls added for the port (report-only
candidate screens, two-field batch lines, ruled seeds).

  python -X utf8 tools/test_page_driver.py --suite s13o --run
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
DRIVER = TOOLS / 'thorlaks_page_driver.py'
DATA = Path('C:/Projects/Hexapla-releases')
OUT = DATA / '_work/_scratch/driver_fixtures'
REAL = DATA / '_work/_scratch/deu_common/lean_p220'
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--run', action='store_true')
ap.add_argument('--dry-run', action='store_true')
ap.add_argument('--suite', default='initial')
aa = ap.parse_args()
if not aa.run or aa.dry_run:
    print('DRY RUN: no files written. Planned first three text copies:')
    for p in sorted(REAL.glob('*.json'))[:3]:
        print(p, '->', OUT / aa.suite / 'stitch/lean_p220' / p.name)
    print('Then: append controls.txt; fixture-only --apply; production dry-run only.')
    sys.exit(0)

spec = importlib.util.spec_from_file_location('page_driver', DRIVER)
d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
logs = []


def note(s):
    print(s, flush=True); logs.append(s)


def run(label, *args):
    cmd = [sys.executable, '-X', 'utf8', str(DRIVER), *map(str, args)]
    note('\nCONTROL ' + label + '\nCOMMAND ' + d.show(cmd))
    p = subprocess.run(cmd, cwd=DATA, capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    note(p.stdout); note('STDERR ' + p.stderr); note('RETURN CODE ' + str(p.returncode))
    return p


def check(condition, name):
    note(('PASS ' if condition else 'FAIL ') + name)
    if not condition: raise AssertionError(name)


def fixture(name, full=False):
    root = OUT / aa.suite / name
    root.mkdir(parents=True, exist_ok=False)
    rd = root / 'lean_p220'
    rd.mkdir()
    if full:
        for base, dirs, names in os.walk(REAL):
            for n in names:
                if Path(n).suffix.lower() not in {'.json', '.jsonl', '.txt', '.md', '.log', '.py'}: continue
                p = Path(base) / n
                if n.startswith('driver_'): continue
                d.put(rd / p.relative_to(REAL), p.read_text(encoding='utf-8'))
        for p in (DATA / '_work').glob('*p220*'):
            if p.suffix.lower() in {'.md', '.txt'} and p.is_file():
                d.put(root / '_fixture_work' / p.name, p.read_text(encoding='utf-8'))
    return root, rd


npass = 0
try:
    # Planted controls FIRST, before any real-data result is reported.
    root, rd = fixture('bad')
    for s in 'AB': d.put(rd / f'read{s}' / f'gen_p220_CROP_READ{"B" if s == "B" else ""}_CHUNK1.md', '## LINES\nline00 | safe text\n')
    a = d.parser().parse_args(['--book', 'joshua', '--page', '220', '--lean-root', str(root), '--chapter', '15', '--first-verse', '40'])
    p = d.Page(a)
    check(p.evidence('longs_check')[0], 'long-s clean positive control')
    bad = rd / 'readA/gen_p220_CROP_READ_CHUNK1.md'
    bad.write_text('## LINES\nline00 | bad \u017f text\n', encoding='utf-8', newline='\n')
    check(not p.evidence('longs_check')[0], 'planted long-s is rejected')
    check(not p.evidence('chunk_gates')[0], 'missing chunk receipts rejected')
    for x in p.chunks(): d.put(rd / ('chunk_' + x.stem + '.json'), dict(returncode=0))
    check(p.evidence('chunk_gates')[0], 'all chunk receipts accepted')
    for x in p.chunks(): d.put(root / '_fixture_work' / x.name, x.read_text(encoding='utf-8'))
    check(p.evidence('publish')[0], 'byte-identical published chunks accepted')
    target = root / '_fixture_work' / p.chunks()[0].name
    target.write_text('planted differing published chunk', encoding='utf-8', newline='\n')
    check(not p.evidence('publish')[0], 'differing published chunk cannot be SKIP')
    d.put(rd / 'numeral_seam.json', dict(returncode=1))
    try: p.gate_existing('seam_screen', [rd / 'numeral_seam.json']); caught = False
    except d.Held as e: caught = e.rc == 1
    check(caught, 'planted seam rc 1 is HELD')
    # s13o: candidate SCREENS are report-only (rc 0-2 ride in the packet); the MERGE stays strict.
    d.put(rd / 'candidate_read.json', dict(returncode=2, stdout='planted finding'))
    d.put(rd / 'candidate_fthorn.json', dict(returncode=1, stdout='planted finding'))
    p.gate_existing('cand_stage', [rd / 'candidate_read.json', rd / 'candidate_fthorn.json'])
    check(True, 'planted screen rc 2 / rc 1 receipts are report rows, not HELD')
    d.put(rd / 'candidate_merge.json', dict(returncode=1, stdout='planted merge failure'))
    try: p.gate_existing('cand_stage', [rd / 'candidate_merge.json']); caught = False
    except d.Held as e: caught = e.rc == 1
    check(caught, 'planted merge rc 1 is HELD')
    d.put(rd / 'candidate_gloss.json', dict(returncode=4, stdout='planted crash'))
    try: p.gate_existing('cand_stage', [rd / 'candidate_gloss.json']); caught = False
    except d.Held as e: caught = e.rc == 4
    check(caught, 'planted screen rc 4 (outside the report band) is HELD')
    a.first_verse_b = 41; p = d.Page(a)
    try: p.seed_guard(); caught = False
    except d.Held as e: caught = 'disagree' in str(e)
    check(caught, 'planted A/B seed disagreement is HELD')
    a.first_verse_b = 40; p = d.Page(a); p.seed_guard()
    check(True, 'equal seed positive control (fixture; no real seed derivation)')
    a.page = 229; p = d.Page(a)
    try: p.seed_guard(); caught = False
    except d.Held as e: caught = 'boundary' in str(e)
    check(caught, 'known boundary page is HELD')
    a.page = 397; p = d.Page(a)
    try: p.seed_guard(); caught = False
    except d.Held as e: caught = 'UNKNOWN' in str(e)
    check(caught, 'page outside verified book table is HELD')

    p = run('1 production page 220 dry run', '--book', 'joshua', '--page', '220')
    check(p.returncode == 0, 'real dry run rc 0')
    check(sum(f'p220 {s} SKIP' in p.stdout for s in d.STAGES) == 17, 'all 17 stages SKIP with named evidence')
    check('unchanged=True' in p.stdout, 'production page text-tree hash unchanged')
    check('PLAN p220 run=- paid=-' in p.stdout, 'plan line names no stage and no paid stage')

    root, rd = fixture('stitch', full=True)
    stub = 'python -c "import sys;sys.exit(0)"'
    p = run('2 injected stitch failure', '--book', 'joshua', '--page', '220', '--lean-root', root, '--inject-fail', 'stitch', '--worker-stub', stub, '--apply')
    state = d.load(rd / 'driver_status.json')
    check(p.returncode != 0 and state['status'] == 'HELD' and state['stage'] == 'stitch', 'injected failure HELD at stitch')
    check(state['stages']['stitch']['rc'] == 3, 'stitch rc 3 recorded')
    check(not any(s in state['stages'] for s in d.STAGES[d.STAGES.index('stitch') + 1:]), 'later stages did not run')
    # s13o: a page main already stitched (both receipts rc 0) keeps its seeds even when A/B differ.
    a = d.parser().parse_args(['--book', 'joshua', '--page', '220', '--lean-root', str(root), '--first-verse-b', '41'])
    pg = d.Page(a); pg.seed_guard()
    check(pg.stitched() and pg.fvb == 41 and pg.fv != pg.fvb, 'ruled seeds (stitch receipts rc 0) are not re-litigated')

    root, rd = fixture('read7')
    p = run('3 readA stub exits 7', '--book', 'joshua', '--page', '220', '--lean-root', root, '--from', 'readA', '--worker-stub', 'python -c "import sys;sys.exit(7)"', '--apply')
    state = d.load(rd / 'driver_status.json')
    check(state['status'] == 'HELD' and state['stage'] == 'readA' and state['stages']['readA']['rc'] == 7, 'worker rc 7 preserved at readA')
    check(list(state['stages']) == ['readA'], 'no later worker/stage launched')

    root, rd = fixture('empty')
    p = run('4 no receipt fixture dry run', '--book', 'joshua', '--page', '220', '--lean-root', root)
    check(p.returncode == 0 and sum(f'p220 {s} RUN' in p.stdout for s in d.STAGES) == 17, 'empty fixture lists all 17 stages RUN')
    check('unchanged=True' in p.stdout and not list(rd.iterdir()), 'empty fixture dry-run writes nothing')
    check('paid=readA,readB,lookW1,lookW2,lookW3' in p.stdout, 'plan line names the five paid stages')

    root, rd = fixture('zero_stub')
    p = run('5 zero stub cannot fake evidence', '--book', 'joshua', '--page', '220', '--lean-root', root, '--from', 'readA', '--worker-stub', stub, '--apply')
    state = d.load(rd / 'driver_status.json')
    check(state['status'] == 'HELD' and 'missing' in state['stages']['readA']['reason'], 'rc 0 without chunks HELD')

    root, rd = fixture('redo', full=True)
    before = d.tree_hash(rd)
    p = run('6 immutable receipts on redo', '--book', 'joshua', '--page', '220', '--lean-root', root, '--from', 'stitch', '--to', 'stitch', '--redo', 'stitch', '--apply')
    state = d.load(rd / 'driver_status.json')
    check(state['status'] == 'HELD' and 'overwrite' in state['reason'], 'redo refuses existing receipt')
    check((rd / 'stitch_A.json').read_bytes() == (REAL / 'stitch_A.json').read_bytes(), 'stitch receipt bytes preserved')
    p = run('7 status fixture', '--lean-root', root, '--status')
    check(p.returncode == 0 and 'HELD stitch' in p.stdout, 'status reports held stage')

    root, rd = fixture('batch')
    batch = OUT / aa.suite / 'batch_pages.txt'
    d.put(batch, '220 joshua 15 40\n221 joshua 17 7\n')
    p = run('8 batch continues after HELD', '--batch', batch, '--lean-root', root, '--from', 'readA', '--worker-stub', 'python -c "import sys;sys.exit(7)"', '--apply')
    check(all(d.load(root / f'lean_p{n}/driver_status.json')['stage'] == 'readA' for n in (220, 221)), 'both batch pages attempted serially despite first HELD')

    root, rd = fixture('batch2')
    batch = OUT / aa.suite / 'batch_pages2.txt'
    d.put(batch, '220 joshua   # seeds from the receipt or the derivation\n221 "joshua" 17 7\n')
    p = run('9 two-field batch lines plan', '--batch', batch, '--lean-root', root)
    check(p.returncode == 0 and 'PLAN p220' in p.stdout and 'PLAN p221' in p.stdout, 'two- and four-field batch lines both plan')
    d.put(OUT / aa.suite / 'batch_bad.txt', '220 joshua 15\n')
    p = run('9b three-field batch line refused', '--batch', OUT / aa.suite / 'batch_bad.txt', '--lean-root', root)
    check(p.returncode != 0 and 'batch line 1' in p.stderr, 'three-field line is an argparse error')
    # s13p: only long-s in a LINES text row holds; metadata is report-only.
    root, rd = fixture('longs_lines_b')
    for s in 'AB':
        d.put(rd / f'read{s}' / f'gen_p220_CROP_READ{"B" if s == "B" else ""}_CHUNK1.md',
              '## LINES\nline00 | ' + ('bad \u017f text' if s == 'B' else 'safe text') + '\n')
    bad = rd / 'readB/gen_p220_CROP_READB_CHUNK1.md'
    p = run('10 long-s in readB LINES row', '--book', 'joshua', '--page', '220', '--lean-root', root,
            '--from', 'longs_check', '--to', 'chunk_gates', '--apply')
    state = d.load(rd / 'driver_status.json')
    receipt = d.load(rd / 'driver_longs_check.json')
    check(p.returncode == 1 and state['status'] == 'HELD' and state['stage'] == 'longs_check'
          and state['stages']['longs_check']['rc'] == 1 and 'chunk_gates' not in state['stages']
          # revive 2026-11-24: the HELD text now names thorlaks_longs_reread.py (driver change between
          # 11-10 and 11-23); match its stable halves + the tool name, not one exact sentence.
          and 'long-s in a text row requires' in p.stdout and 'no automatic patch' in p.stdout
          and 'thorlaks_longs_reread.py' in p.stdout
          and receipt['returncode'] == 1 and receipt['scope'] == 'LINES'
          and receipt['files'] == [str(rd / 'readA/gen_p220_CROP_READ_CHUNK1.md'), str(bad)]
          and receipt['bad'] == [str(bad)] and receipt['by_section'][str(bad)]['LINES'] == 1,
          'readB LINES long-s HELD rc 1 with exact bad file')

    root, rd = fixture('longs_metadata')
    for s in 'AB':
        chunk = rd / f'read{s}' / f'gen_p220_CROP_READ{"B" if s == "B" else ""}_CHUNK1.md'
        metadata = '## NOTES\n- sort described as \u017f\n' if s == 'A' else '## HN\nline00 | \u017f | sort description\n'
        d.put(chunk, '## LINES\nline00 | safe text\n' + metadata)
        d.put(rd / ('chunk_' + chunk.stem + '.json'), dict(returncode=0))
    a = d.parser().parse_args(['--book', 'joshua', '--page', '220', '--lean-root', str(root)])
    pg = d.Page(a)
    complete = pg.evidence('longs_check')[0]
    pg.execute('longs_check')  # Exercise the reporting receipt even though the planner can SKIP.
    receipt_path = rd / 'driver_longs_check.json'
    before = receipt_path.read_bytes()
    receipt = d.load(receipt_path)
    p = run('11 long-s only in NOTES and HN', '--book', 'joshua', '--page', '220', '--lean-root', root,
            '--from', 'longs_check', '--to', 'chunk_gates', '--apply')
    state = d.load(rd / 'driver_status.json')
    check(complete and p.returncode == 0 and state['status'] == 'STOPPED' and state['stage'] == 'chunk_gates'
          and state['stages']['longs_check']['status'] == 'SKIP' and state['stages']['chunk_gates']['rc'] == 0
          and receipt['returncode'] == 0 and receipt['scope'] == 'LINES' and receipt['bad'] == []
          and receipt['by_section'][str(rd / 'readA/gen_p220_CROP_READ_CHUNK1.md')]['NOTES'] == 1
          and receipt['by_section'][str(rd / 'readB/gen_p220_CROP_READB_CHUNK1.md')]['HN'] == 1
          and receipt_path.read_bytes() == before,
          'NOTES and HN long-s reported rc 0; later chunk_gates reached')

    npass = sum(1 for l in logs if l.startswith('PASS '))
    note(f'ALL CONTROLS PASSED ({npass} PASS, 0 FAIL). Production was dry-run only; all apply targets are fixtures.')
finally:
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'controls.txt').open('a', encoding='utf-8', newline='\n') as f:
        f.write('\nSUITE ' + aa.suite + '\n' + '\n'.join(logs) + '\n')
    print('controls appended to', OUT / 'controls.txt')
