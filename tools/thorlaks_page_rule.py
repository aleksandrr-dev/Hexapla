"""thorlaks_page_rule.py - rule ONE Thorlaks volume-2 page from two small text files, one summary line per stage (dz97, owner order
2026-12-08 «one command per page»; replaces the per-page copies of dz9x/gen_Dnnn.py + hand-run dry/pin/apply/audit/witness).

Run from the data dir (C:/Projects/Hexapla-releases).

    python C:/Projects/Hexapla/tools/thorlaks_page_rule.py --page v2p103 --book jeremiah \
        --rows _work/_scratch/dzNN/v2p103_rows.tsv --header _work/_scratch/dzNN/v2p103_header.txt \
        --out _work/_scratch/dzNN/D103 --why "one-line ruling summary" [--apply]

rows.tsv   one edit per line: scope<TAB>rowid<TAB>old<TAB>new   (# comments, blank lines ignored; escapes \\n \\t \\\\).
           Every old must occur EXACTLY once in the candidate, every new exactly once in the ruled text (widen by a word).
header.txt the ruling header + `## Reader apparatus moved out of the verse text` block, i.e. everything that goes between the
           candidate's existing head and its first `## <Book> <ch>` heading. ASCII only (a header is part-checked like the body).

Stages (DEFAULT = DRY; nothing outside --out and a temp dir is written):
  GEN    rows parsed, every anchor unique, draft written to OUT/lean_<page>/DRAFT_rule.py (pin None)
  DRY1   the draft runs on a TEMP COPY of the candidate -> the counts dict
  PIN    OUT/pin.txt written (a different existing pin is reported as PIN-CHANGED, then overwritten); with --apply a missing or
         different pin is FAIL rc 5 before anything is applied: dry first, read the counts, then --apply
  DRY2   draft regenerated WITH the pin, runs again on a temp copy -> «counts OK»
  --apply only (and only on the live candidate):
  RULE   dz53/rule_page_v2.py <page> OUT why --book B --apply  (its own gates: predecessor, part exists, chain dry gate)
  AUDIT  thorlaks_corpus_audit.py: the book's row
  PCHK   thorlaks_part_check.py --book: summary line
  WIT    thorlaks_verse_length_witness.py --book --verses <page range>: scored / LOW
Exit code: the first failing stage's rc (never 0 on a failure); stage lines say FAIL with the reason.

Controls (dz97, receipts in _work/_scratch/dz97/): the dz96 v2p102 rows on `_work/jeremiah_v2p102_CANDIDATE.md.bak-rule`
(--candidate, dry only) reproduce `dz96/D102_pin.txt` byte-for-byte; one corrupted anchor -> GEN FAIL rc 3.
"""
import argparse, ast, re, shutil, subprocess, sys, tempfile
from pathlib import Path

PY = sys.executable
TOOLS = Path('C:/Projects/Hexapla/tools')
CLOUD = Path('C:/Projects/hexapla-thorlaks-cloud/drafts/_tools')
RULE_PAGE = Path('_work/_scratch/dz53/rule_page_v2.py')

TOKS = ('[?]', '[HN]', '[ornate initial: ?]', '[ornate initial:', 'ø', 'Ø', 'ſ', 'ß', 'ꝑ', 'ꝛ', 'ᵃ', 'ᵇ', 'ᶜ', 'ᵈ', 'ᵛ',
        '[the verse breaks off', '  ', '[margin', '[printed', 'blotch', '[unnumbered', 'XXXII')

# == dz39/_tail.py with the dz96 token list, book-parameterised (BOOK_NAME set in the head) ==
TAIL = r'''PROTECTED_ROWS = ()


def transform(text):
    for scope, row, old, new in EDITS:
        matches = text.count(old)
        assert matches == 1 and old != new, (scope, row, old, matches)
        text = text.replace(old, new, 1)
        print(f"{row} {scope}: {old!r} -> {new!r}"[:200])
    return text


def counts(body):
    toks = TOKS
    return {t: body.count(t) for t in toks}


def assert_counts(text):
    assert text.count(FIRST_HEADING) == 1
    _, body = text.split(FIRST_HEADING)
    blocks = re.split(r"\n## " + re.escape(BOOK_NAME) + r" \d+\n", body)
    assert len(blocks) == len(VERSE_RUNS)
    for (chapter, start, end), block in zip(VERSE_RUNS, blocks):
        rows = [line for line in block.splitlines() if line]
        assert all(re.match(r"^\d+ \S", line) for line in rows), chapter
        assert [int(line.split()[0]) for line in rows] == list(range(start, end + 1)), chapter
    got = counts(body)
    if EXPECTED_COUNTS is not None:
        assert got == EXPECTED_COUNTS, (got, EXPECTED_COUNTS)
    for scope, row in PROTECTED_ROWS:
        assert body.splitlines().count(row) == 1, ("SEAM-MAIN", scope, row)
    for scope, row, _, new in EDITS:
        target = text if scope == "header" else body
        assert target.count(new) == 1, (scope, row, new)
    print("counts OK", VERSE_RUNS, got)


def check_alts(text):
    _, body = text.split(FIRST_HEADING)
    seen = set()
    for scope, row, old, new in ALT_ROWS:
        assert (scope, row) not in seen and old != new, (scope, row)
        seen.add((scope, row))
        assert body.count(old) == 1, (scope, row, old, body.count(old))
    print(f"ALT rows OK: {len(ALT_ROWS)} unique anchors, none applied")


if __name__ == "__main__":
    ruled = transform(c.read_text(encoding="utf8"))
    assert_counts(ruled)
    check_alts(ruled)
    import sys
    if '--apply' in sys.argv:
        assert EXPECTED_COUNTS is not None, 'pin EXPECTED_COUNTS before --apply'
        bak = Path(str(c) + '.bak-rule')
        assert not bak.exists(), bak
        bak.write_bytes(c.read_bytes())
        c.write_text(ruled, encoding='utf8', newline='\n')
        print('APPLIED', c)
    else:
        print("DRY RUN; no writes")
'''


def stage(name, ok, msg, rc=1):
    print(f'{name:<6}{"OK  " if ok else "FAIL"} {msg}', flush=True)
    if not ok:
        sys.exit(rc)


def unesc(s):
    out, i = [], 0
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s) and s[i + 1] in 'nt\\':
            out.append({'n': '\n', 't': '\t', '\\': '\\'}[s[i + 1]]); i += 2
        else:
            out.append(s[i]); i += 1
    return ''.join(out)


def read_rows(path):
    rows = []
    for k, line in enumerate(Path(path).read_text(encoding='utf8').splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) != 4:
            stage('GEN', False, f'{path}:{k}: {len(f)} tab fields, need 4 (scope rowid old new)', 3)
        rows.append(tuple(unesc(x) for x in f))
    return rows


def derive_runs(cand, book):
    m = re.search(r'\n\n## ' + re.escape(book) + r' (\d+)\n', cand)
    if not m:
        return None, None
    first = m.group(0)
    body = cand.split(first, 1)[1]
    chs = [int(m.group(1))] + [int(x) for x in re.findall(r'\n## ' + re.escape(book) + r' (\d+)\n', body)]
    blocks = re.split(r'\n## ' + re.escape(book) + r' \d+\n', body)
    runs = []
    for ch, blk in zip(chs, blocks):
        nums = [int(l.split()[0]) for l in blk.splitlines() if re.match(r'^\d+ \S', l)]
        if not nums:
            return first, None
        runs.append((ch, nums[0], nums[-1]))
    return first, tuple(runs)


def build_draft(page, book_name, first, runs, edits, pin, preface_rows):
    tail = TAIL
    if preface_rows:
        tail = tail.replace('scope == "header"', f'scope == "header" or row in {preface_rows!r}')
    head = (f'"""Page-local {book_name} {page} rule (generated by tools/thorlaks_page_rule.py). The default invocation is a read-only dry run."""\n'
            'import re\nfrom pathlib import Path\n\n'
            f"c = Path({CAND_REL!r})\n"
            f"BOOK_NAME = {book_name!r}\n"
            f"FIRST_HEADING = {first!r}\n"
            "FOOTPL = ' [the verse breaks off at the page foot]'\n"
            f"TOKS = {TOKS!r}\n\n"
            'EDITS = (\n' + ''.join(f'    {r!r},\n' for r in edits) + ')\n\n'
            'ALT_ROWS = ()\n\n'
            f'VERSE_RUNS = {runs!r}\n'
            f'EXPECTED_COUNTS = {pin}  # pinned by thorlaks_page_rule.py DRY1\n')
    return head + '\n' + tail


def dry(draft_src, cand_text):
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / CAND_REL).parent.mkdir(parents=True)
        (t / CAND_REL).write_text(cand_text, encoding='utf8', newline='\n')
        (t / 'rule.py').write_text(draft_src, encoding='utf8', newline='\n')
        p = subprocess.run([PY, '-B', '-X', 'utf8', 'rule.py'], cwd=t, capture_output=True, text=True, encoding='utf8', errors='replace')
        after = (t / CAND_REL).read_text(encoding='utf8')
    assert after == cand_text, 'dry run changed the temp candidate'
    return p.returncode, p.stdout + p.stderr


def run(args, timeout=1800):
    p = subprocess.run(args, capture_output=True, text=True, encoding='utf8', errors='replace', timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def main():
    global CAND_REL
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--page', required=True, help='v2pNNN')
    ap.add_argument('--book', required=True, help='book key, e.g. jeremiah')
    ap.add_argument('--rows', required=True)
    ap.add_argument('--header', required=True)
    ap.add_argument('--out', required=True, help='draft dir (rule_page_v2 DRAFT_DIR); OUT/lean_<page>/DRAFT_rule.py')
    ap.add_argument('--why', default='', help='one-line ruling summary for rule_page_v2 (required with --apply)')
    ap.add_argument('--candidate', help='CONTROL ONLY: dry-run against this file instead of the live candidate')
    ap.add_argument('--book-boundary', action='store_true', help='pass --book-boundary to rule_page_v2 (dz48 Q3)')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--readdress', default='', help='dz219: REASON the rows re-address the page (printed -> KJV numbers, '
                    'e.g. Haggai v2p235); accepts the ruled verse runs only when the number of verse rows is unchanged')
    a = ap.parse_args()
    if not Path('research/_parts').is_dir():
        stage('GEN', False, 'run from the data dir C:/Projects/Hexapla-releases', 2)
    sys.path.insert(0, str(CLOUD))
    from thorlaks_merge_page import V2_BOOKS
    bn = V2_BOOKS.get(a.book)
    if not bn:
        stage('GEN', False, f'unknown book key {a.book!r}', 2)
    CAND_REL = f'_work/{a.book}_{a.page}_CANDIDATE.md'
    if a.apply and a.candidate:
        stage('GEN', False, '--candidate is a dry-run control; --apply always rules the live candidate', 2)
    if a.apply and not a.why:
        stage('GEN', False, '--apply needs --why', 2)
    cpath = Path(a.candidate or CAND_REL)
    cand = cpath.read_text(encoding='utf8')
    chapter_zero = re.compile(r'^## ' + re.escape(bn) + r' 0[ \t]*$', re.M)
    has_preface = chapter_zero.search(cand) is not None
    _, runs = derive_runs(cand, bn)
    if not has_preface and not runs:
        stage('GEN', False, f'no `## {bn} <ch>` heading / verse rows in {cpath}', 3)
    rows = read_rows(a.rows)
    hdr = Path(a.header).read_text(encoding='utf8').strip('\n')
    if not hdr.isascii():
        stage('GEN', False, f'header not ASCII: {sorted(set(ch for ch in hdr if not ch.isascii()))}', 3)
    for ch in ('ſ',):
        if ch in hdr:
            stage('GEN', False, f'forbidden sort {ch!r} in header', 3)
    if any(r[1] == 'C01' for r in rows):
        stage('GEN', False, 'row id C01 is reserved for the header edit: rename that row (it used to be dropped silently)', 3)
    ids = [r[1] for r in rows]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        stage('GEN', False, f'duplicate row ids {dup}', 3)
    bad = [(r[1], r[2][:40], cand.count(r[2])) for r in rows if cand.count(r[2]) != 1 or r[2] == r[3]]
    if bad:
        stage('GEN', False, f'anchors not exactly once in the candidate (or old == new): {bad}', 3)
    ruled = cand  # body edits only (the header may quote ruled words; the draft's tail checks body rows against the body)
    for _, _, old, new in rows:
        ruled = ruled.replace(old, new, 1)
    if chapter_zero.search(ruled) or chapter_zero.search(hdr):
        stage('GEN', False, f'chapter 0 survives the ruling for {bn}; remove the preface block with a row', 3)
    first, ruled_runs = derive_runs(ruled, bn)
    if not first or (has_preface and not ruled_runs):
        stage('GEN', False, f'no surviving {bn} chapter heading / verse rows in {cpath}', 3)
    if has_preface:
        runs = ruled_runs
    elif ruled_runs and ruled_runs != runs:
        # dz216: a row that pins a verse printed with no numeral (`N [unnumbered ...`) adds that verse to the run.
        unre = re.compile(r'^\d+ \[unnumbered', re.M)
        added_un = len(unre.findall(ruled)) - len(unre.findall(cand))
        same_ch = [r[0] for r in ruled_runs] == [r[0] for r in runs]
        added_v = sum(r[2] - r[1] for r in ruled_runs) - sum(r[2] - r[1] for r in runs)
        if added_un > 0 and same_ch and added_v == added_un:
            runs = ruled_runs
        elif a.readdress:
            # dz219: a documented re-address keeps every verse row and only renumbers / moves a chapter heading.
            n_rows = lambda rr: sum(r[2] - r[1] + 1 for r in rr)
            if n_rows(ruled_runs) != n_rows(runs):
                stage('GEN', False, f'--readdress refused: verse rows {n_rows(runs)} -> {n_rows(ruled_runs)} (must be unchanged)', 3)
            print(f'READDRESS {runs} -> {ruled_runs} ({n_rows(runs)} verse rows kept): {a.readdress}')
            runs = ruled_runs
    # A preface edit can leave its replacement at the heading, outside the verse body.
    preface_rows = tuple(row for _, row, old, _ in rows if chapter_zero.search(old))
    header_new = '\n\n' + hdr + first
    edits = rows + [('header', 'C01', first, header_new)]
    badn = [(r, n[:40], ruled.count(n)) for _, r, _, n in rows if ruled.count(n) != 1]
    if badn:
        stage('GEN', False, f'new text not exactly once in the ruled text (widen by a word): {badn}', 3)
    nq = ruled.split(first, 1)[1].count('[?]')
    out = Path(a.out) / f'lean_{a.page}'
    out.mkdir(parents=True, exist_ok=True)
    draft = out / 'DRAFT_rule.py'
    draft.write_text(build_draft(a.page, bn, first, runs, edits, 'None', preface_rows), encoding='utf8', newline='\n')
    stage('GEN', True, f'{len(edits)} rows ({len(edits) - 1} edits + header), runs {runs}, [?] in ruled body {nq}, draft {draft.as_posix()}')
    rc, o = dry(draft.read_text(encoding='utf8'), cand)
    m = re.search(r'^counts OK .*? (\{.*\})$', o, re.M)
    if rc or not m:
        stage('DRY1', False, f'rc {rc}: {o.strip()[-600:]}', rc or 4)
    pin = ast.literal_eval(m.group(1))
    pin_s = repr(pin)
    stage('DRY1', True, f'rc 0, counts {{{", ".join(f"{k!r}: {v}" for k, v in pin.items() if v)}}}')
    pf = Path(a.out) / 'pin.txt'
    old = pf.read_text(encoding='utf8').strip() if pf.exists() else None
    if a.apply and old != pin_s:
        # Fable ruling dz97 row B1: --apply only on the pin of a reviewed DRY run of these very rows (dry first, then apply)
        stage('PIN', False, f'--apply needs the pin of a reviewed dry run: {pf.as_posix()} is ' + ('absent' if old is None else 'different')
              + '; run without --apply, read the DRY1 counts, then --apply. Nothing was applied', 5)
    pf.write_text(pin_s + '\n', encoding='utf8', newline='\n')
    stage('PIN', True, f'{pf.as_posix()}' + ('' if old in (None, pin_s) else ' PIN-CHANGED from the previous run'))
    draft.write_text(build_draft(a.page, bn, first, runs, edits, pin_s, preface_rows), encoding='utf8', newline='\n')
    rc, o = dry(draft.read_text(encoding='utf8'), cand)
    if rc or 'counts OK' not in o or 'DRY RUN; no writes' not in o:
        stage('DRY2', False, f'rc {rc}: {o.strip()[-600:]}', rc or 4)
    stage('DRY2', True, 'pinned draft rc 0, counts OK, DRY RUN')
    if not a.apply:
        print('DONE  dry only; add --apply (with --why) to rule the live candidate')
        return
    args = [PY, '-X', 'utf8', str(RULE_PAGE), a.page, a.out, a.why, '--book', a.book, '--apply']
    if a.book_boundary:
        args.append('--book-boundary')
    rc, o = run(args)
    rcpt = Path(a.out) / 'rule_apply.txt'
    rcpt.write_text(o, encoding='utf8')
    gate = 'chain apply rc 0' in o and 'GATE FAILED' not in o and 'REFUSE' not in o
    stage('RULE', rc == 0 and gate, f'rule_page_v2 --apply rc {rc}, chain apply rc 0: {gate}; receipt {rcpt.as_posix()}'
          + ('' if rc == 0 and gate else ' :: ' + ' | '.join(l for l in o.splitlines() if 'rc' in l or 'REFUSE' in l or 'GATE' in l)[-500:]), rc or 5)
    rc, o = run([PY, '-X', 'utf8', str(TOOLS / 'thorlaks_corpus_audit.py')])
    line = next((l.strip() for l in o.splitlines() if re.match(r'\s*' + re.escape(bn) + r'\s{2,}', l)), None)
    # the audit exits 1 while ANY book is partial ('!!' = a partial last chapter, expected mid-book); the row itself is the check
    stage('AUDIT', line is not None, f'rc {rc} (1 = some book partial): {line}', 6)
    rc, o = run([PY, '-X', 'utf8', str(TOOLS / 'thorlaks_part_check.py'), '--book', bn])
    line = next((l.strip() for l in o.splitlines() if 'problem' in l), o.strip()[-200:])
    stage('PCHK', rc == 0, f'rc {rc}: {line}', rc or 7)
    (c0, v0, _), (c1, _, v1) = runs[0], runs[-1]
    rc, o = run([PY, '-X', 'utf8', str(TOOLS / 'thorlaks_verse_length_witness.py'), '--book', a.book, '--verses', f'{c0}:{v0}-{c1}:{v1}'])
    (Path(a.out) / 'witness.txt').write_text(o, encoding='utf8')
    rng = next((l.strip() for l in o.splitlines() if l.strip().startswith('range ')), None)
    lows = [l.strip()[:120] for l in o.splitlines() if 'LOW' in l and 'book-wide' not in l and not l.strip().startswith('range ')][:6]
    stage('WIT', rc == 0 and rng is not None, f'rc {rc}: {rng}' + (' :: ' + ' | '.join(lows) if lows else ''), rc or 8)
    print('DONE  ruled + merged; explain any witness LOW at a page-foot verse in the header, never fix it')


if __name__ == '__main__':
    main()
