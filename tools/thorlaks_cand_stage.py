#!/usr/bin/env python
"""Candidate + report screens for one combined Thorlaks page (0 tokens). Ported 2026-11-06 (s13o)
from _work/_scratch/s12m/cand_stage.py, minus its automatic packet (thorlaks_page_driver.py has a
packet stage) and made resumable: the ADJ_RESULT_ALL / CANDIDATE / wrap-vocabulary files are
created only when absent, and when present they must be the products of a candidate_merge.json
receipt with rc 0 (otherwise they are orphans and the stage refuses).

Chapter and read date come from the page's own stitch receipt (lean_pNNN/stitch_A.json), never typed.
The MERGE is strict (rc 0). Every SCREEN is report-only by the ruled method: its rc (0, 1 or 2) and
stdout are recorded in candidate_<name>.json and ride in the ruling packet; a screen never stops the
page (p220's ruled packet carries candidate_read rc 2, duplicate/fthorn rc 1). A crash (rc >= 3 or
a traceback) is the driver's HELD. The wrap screen uses the current merged book PLUS the Deuteronomy
fallback (union file in the page receipt dir); Deuteronomy itself uses its original file.

  python -X utf8 tools/thorlaks_cand_stage.py BOOK PAGE            # dry run: the plan
  python -X utf8 tools/thorlaks_cand_stage.py BOOK PAGE --apply    # merge + screens, exclusive receipts

stage(book, page, run) takes a run(rd, name, script, *args, allowed=(0,)) hook (the driver's skips
existing receipts); the standalone CLI uses an exclusive-receipt writer.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from thorlaks_page_ids import V2_BOOKS, is_v2, stage_page


def _run_hidden(*a, **k):
    """subprocess.run without a console window on Windows (owner 2026-12-10: flashing cmd windows)."""
    k.setdefault('creationflags', getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return subprocess.run(*a, **k)

R = Path('C:/Projects/Hexapla-releases'); W = R / '_work'; T = Path('C:/Projects/Hexapla/tools'); BT = W / 'batch_tools'
LEAN = W / '_scratch/deu_common'
SCREEN_RC = (0, 1, 2)
SCREENS = 'read nonsort gloss seam catchword duplicate wrap fthorn clean part'.split()


def witness_book(bk):
    m = re.fullmatch(r'([1-3])(samuel|kings|chronicles)', bk)  # s13h: the witness SLUG wants «1 Kings», not «1kings»
    if bk == 'songofsolomon':  # s18z24 candidate: witness/KJV name has spaces (thorlaks_witness_diff.py:36)
        return 'Song of Solomon'
    return f'{m[1]} {m[2].capitalize()}' if m else bk.capitalize()


def plan(bk, pg, read_date=None):
    """Every path the stage touches, derived from the page's receipts; no writes."""
    P = stage_page(pg); rd = LEAN / f'lean_{P}'
    st = json.loads((rd / 'stitch_A.json').read_text(encoding='utf-8'))['command']
    chapter = st[st.index('--chapter') + 1]
    ra = Path(st[st.index('--out') + 1]); rb = Path(str(ra).replace('_readA_', '_readB_'))
    if read_date:  # s13h: p314 receipt names _2026-11-04, disk _2026-11-05 (verified byte-identical by re-stitch)
        assert re.fullmatch(r'\d{4}-\d\d-\d\d', read_date), read_date
        ra = Path(re.sub(r'_\d{4}-\d\d-\d\d\.md$', f'_{read_date}.md', str(ra))); rb = Path(str(ra).replace('_readA_', '_readB_'))
    assert ra.exists() and rb.exists(), (ra, rb)
    book_file = R / f'research/thorlaks_{bk}.md'
    fallback = R / 'research/thorlaks_deuteronomy.md'
    vocab_sources = [book_file, fallback] if book_file.exists() and book_file != fallback else [fallback]
    vocab = rd / 'wrap_vocabulary.md' if len(vocab_sources) > 1 else fallback
    v = rd / f'{bk}_{P}_ADJ_RESULT_ALL.md'; c = W / f'{bk}_{P}_CANDIDATE.md'
    files = sorted(W.glob(f'{bk}_{P}_ADJ_RESULT_CHUNK[0-9]*.md'), key=lambda p: int(re.search(r"CHUNK(\d+)\.md$", str(p))[1]))
    nchunks = len(list(W.glob(f'{bk}_{P}_ADJ_CHUNK[0-9]*.md')))
    assert files and len(files) == nchunks, ('combined results', len(files), nchunks)
    label = V2_BOOKS[bk] if is_v2(pg) else bk.capitalize()
    heading = 'Prayer of Manasses' if is_v2(pg) and bk == 'prayerofmanasseh' else label
    witness = ('Wisdom' if bk == 'wisdomofsolomon' else label) if is_v2(pg) else witness_book(bk)
    return dict(P=P, rd=rd, chapter=chapter, ra=ra, rb=rb, vocab_sources=vocab_sources, vocab=vocab, v=v, c=c, files=files, Bk=label, WBk=witness, heading=heading)


def stage(bk, pg, run, read_date=None):
    p = plan(bk, pg, read_date); rd = p['rd']; v = p['v']; c = p['c']; vocab = p['vocab']
    print(f"{p['Bk']} {p['P']} chapter {p['chapter']} reads {p['ra'].name} {p['rb'].name} verdict chunks {len(p['files'])} vocab {vocab.name}")
    merge_receipt = rd / 'candidate_merge.json'
    union = len(p['vocab_sources']) > 1
    present = [x for x in ([v, c] + ([vocab] if union else [])) if x.exists()]
    if present:
        ok = merge_receipt.exists() and json.loads(merge_receipt.read_text(encoding='utf-8')).get('returncode') == 0
        if not ok or not (v.exists() and c.exists()):
            raise RuntimeError(f'orphan candidate files without a rc-0 merge receipt; refuse: {[str(x) for x in present]}')
        print('RESUME: candidate, ALL file and merge receipt exist; screens continue')
    else:
        if union:
            print('WRAP VOCAB:', ' + '.join(str(x) for x in p['vocab_sources']), '->', vocab)
            body = '\n'.join(x.read_text(encoding='utf8') for x in p['vocab_sources'])  # read every input before creating
            with vocab.open('x', encoding='utf8', newline='\n') as f:
                f.write(body)
        with v.open('x', encoding='utf8', newline='\n') as f:
            f.write('\n'.join(x.read_text(encoding='utf8') for x in p['files']))
    run(rd, 'candidate_merge', T / 'thorlaks_adjudicate_merge.py', '--a', p['ra'], '--b', p['rb'], '--verdicts', v, '--book', p['heading'], '--chapter', p['chapter'], '--page', p['P'], '--out', c, '--apply')
    assert c.exists(), ('merge rc 0 but no candidate', c)
    for name, script, args in [
            ('read', T / 'thorlaks_read_check.py', ['--file', c, '--page', p['P']]),
            ('nonsort', BT / 'nonsort_refuse.py', [c]),
            ('gloss', BT / 'gloss_row_screen.py', [str(pg), '--prefix', 'gen']),
            ('seam', BT / 'cand_seam_checks.py', [c, p['P'], v]),
            ('catchword', BT / 'strip_catchword_rows.py', [c]),
            ('duplicate', BT / 'dup_screen_f4.py', [c]),
            ('wrap', BT / 'join_wrap_splits.py', [c, str(W / f"gen_{p['P']}_CROP_READ_CHUNK*.md"), vocab]),
            ('fthorn', BT / 'fthorn_screen.py', [c]),
            ('clean', BT / 'cand_clean.py', ['--book', p['WBk'], c]),
            ('part', T / 'thorlaks_part_check.py', ['--file', c])]:
        run(rd, 'candidate_' + name, script, *args, allowed=SCREEN_RC)
    return c


def default_run(rd, name, script, *args, allowed=(0,)):
    dest = Path(rd) / (name + '.json'); assert not dest.exists(), dest
    cmd = [sys.executable, '-X', 'utf8', str(script), *map(str, args)]
    p = _run_hidden(cmd, cwd=R, capture_output=True, text=True, encoding='utf8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    with dest.open('x', encoding='utf8', newline='\n') as f:
        json.dump(dict(command=cmd, returncode=p.returncode, stdout=p.stdout, stderr=p.stderr), f, ensure_ascii=False, indent=2)
    tail = (p.stdout.strip().splitlines() or [''])[-1][:200]
    print(f'## {name} rc {p.returncode} | {tail}', p.stderr[-200:].strip(), flush=True)
    if p.returncode not in allowed or (p.returncode and 'Traceback' in p.stderr):
        raise RuntimeError(f'{name} rc {p.returncode}')
    return p.stdout


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    bk = sys.argv[1].lower()
    pg = sys.argv[2] if is_v2(sys.argv[2]) else int(sys.argv[2]); apply = '--apply' in sys.argv
    rdate = sys.argv[sys.argv.index('--read-date') + 1] if '--read-date' in sys.argv else None
    if not apply:
        p = plan(bk, pg, rdate)
        print(f"{p['Bk']} {p['P']} chapter {p['chapter']} reads {p['ra'].name} {p['rb'].name} verdict chunks {len(p['files'])} vocab {p['vocab'].name}")
        print('DRY RUN: merge (strict) then screens', ' '.join(SCREENS), '(report-only, rc 0-2)'); return 0
    stage(bk, pg, default_run, rdate)
    return 0


if __name__ == '__main__':
    sys.exit(main())
