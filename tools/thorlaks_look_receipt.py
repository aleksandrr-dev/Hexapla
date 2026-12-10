"""thorlaks_look_receipt.py - check and print a page-render look receipt that the look agent wrote to file (0 tokens).
Fable ruling dz97, 2026-12-08: thorlaks_page_look.py has the agent write OUT/LOOK_receipt.md and return one line, so main no
longer reads the report. This tool makes the checks main used to make by reading it.

Run from the data dir (C:/Projects/Hexapla-releases):
    python -X utf8 C:/Projects/Hexapla/tools/thorlaks_look_receipt.py --look _work/_scratch/dzNN/look103 --sites _work/_scratch/dzNN/v2p103_sites.tsv
    python -X utf8 C:/Projects/Hexapla/tools/thorlaks_look_receipt.py --selftest

  COMPLETE  every label of sites.tsv (H.. C.. P.. as written; SEAM rows numbered SEAM01.. in file order) has a record line that
            STARTS with it, and N1, M1 and M2 are named somewhere. A missing label is rc 3: ask the SAME look agent for those
            labels (SendMessage); never fill one in, never rule a site from a window that has no line.
  CONTROL   each C.. line is printed beside its control words from sites.tsv, with how many of them occur in the line. The
            look agent does not grade its own control: main reads this line and writes the verdict into the ruling header.
  FLAGS     BLANK or WRONG-PLACE in a line is rc 3 (the window missed its site: re-cut it, never rule from it).
  PRINT     every line of the receipt verbatim, EXCEPT quiet seams: a SEAM line that says ONE word, ends `| high`, carries no
            flag word (two, twice, doubled, raised, blank, wrong, unsure, unclear, illegible, low, medium, a question mark) and
            contains both halves of the join as sites.tsv has them. Quiet seam labels are listed on one line, so every join main
            writes is either printed or named there.
Exit: 0 complete and no BLANK / WRONG-PLACE; 3 incomplete or flagged; 2 bad input (no receipt, no sites file, no control row).
"""
import argparse, re, sys
from pathlib import Path

LEAD = re.compile(r'^[\s>*`#-]*([A-Za-z]+)[ _]?0*(\d+)')
ONE = re.compile(r'\bone\s+word\b', re.I)
HIGH = re.compile(r'\|\s*high\W*$', re.I)
FLAG = re.compile(r'\b(two|twice|doubl\w*|raised|blank|wrong\w*|unsure|unclear|uncertain|illegible|low|medium)\b|\?', re.I)
HARD = re.compile(r'\bBLANK\b|\bWRONG[- ]?PLACE\b')
STRIP = ' \t>*`#-'


def expected(sites_text):
    exp, ctrl, seams, k = [], {}, {}, 0
    for line in sites_text.splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) < 3:
            continue
        lab, where = f[0].strip(), f[2].strip()
        if lab.upper().startswith('SEAM'):
            k += 1
            key, name = ('SEAM', k), 'SEAM%02d' % k
            h = [x.strip() for x in where.split('|')]
            seams[key] = h if len(h) == 2 and all(h) else None
        else:
            m = LEAD.match(lab)
            key, name = ((m.group(1).upper(), int(m.group(2))) if m else (lab, -1)), lab
            if lab.upper().startswith('C') and where.startswith('word:'):
                ctrl[key] = re.sub(r'#\d+$', '', where[5:]).split()
        exp.append((key, name))
    return exp, ctrl, seams


def line_key(line, literal):
    m = LEAD.match(line)
    if m:
        return (m.group(1).upper(), int(m.group(2)))
    s = line.lstrip(STRIP)
    for lab in literal:
        if s.startswith(lab):
            return (lab, -1)
    return None


def check(sites_text, receipt_text):
    exp, ctrl, seams = expected(sites_text)
    if not exp:
        return 2, ['FAIL no site rows in the sites file']
    if not ctrl:
        return 2, ['FAIL no control row (label C.., where word:...) in the sites file']
    names = dict(exp)
    literal = [key[0] for key in names if key[1] == -1]
    lines = [l for l in receipt_text.splitlines() if l.strip()]
    got = {}
    for l in lines:
        key = line_key(l, literal)
        if key in names:
            got.setdefault(key, []).append(l)
    missing = [name for key, name in exp if key not in got]
    for tok, pat in (('N1', r'(?<![A-Za-z0-9])N1(?![A-Za-z0-9])'), ('M1', r'(?<![A-Za-z0-9])M1(?![A-Za-z0-9])|B_LEFT'), ('M2', r'(?<![A-Za-z0-9])M2(?![A-Za-z0-9])|B_RIGHT')):  # dz231: N1_next_page: counts (a word boundary failed on _)
        if not re.search(pat, receipt_text):
            missing.append(tok)
    quiet = []
    for key, name in exp:
        h = seams.get(key)
        if key[0] != 'SEAM' or not h or len(got.get(key, [])) != 1:
            continue
        l = got[key][0]
        body = l.split(':', 1)[1] if ':' in l else l
        if ONE.search(body) and HIGH.search(body) and not FLAG.search(body) and all(x in body for x in h):
            quiet.append((name, l))
    quiet_lines = set(l for _, l in quiet)
    flagged = [l for l in lines if HARD.search(l)]
    out = ['RECEIPT %d lines; labels %d/%d present; quiet seams %d' % (len(lines), len(exp) - len([1 for key, _ in exp if key not in got]), len(exp), len(quiet))]
    for key, words in ctrl.items():
        for l in got.get(key, []):
            out.append('CONTROL %s words %d/%d [%s] :: %s' % (names[key], sum(1 for w in words if w in l), len(words), ' '.join(words), l.strip()))
    if quiet:
        out.append('QUIET SEAMS (ONE word, high, both halves found, no flag word): ' + ' '.join(name for name, _ in quiet))
    out.append('--- record lines, verbatim (quiet seams left out) ---')
    out += [l for l in lines if l not in quiet_lines]
    out.append('--- end ---')
    rc = 0
    if missing:
        out.append('MISSING (no record line): ' + ' '.join(missing))
        rc = 3
    if flagged:
        out.append('FLAGGED BLANK / WRONG-PLACE: %d line(s) - re-cut those windows, never rule from them' % len(flagged))
        rc = 3
    if rc == 0:
        out.append('OK receipt complete, no BLANK / WRONG-PLACE - now judge the CONTROL line(s) yourself')
    else:
        out.append('FAIL rc 3 - ask the SAME look agent for the missing / flagged labels (SendMessage); do not rule the page from this receipt yet')
    return rc, out


def selftest():
    T = '\t'
    sites = '\n'.join(['# comment', 'H01' + T + 'line00' + T + 'ALL' + T + 'q', 'C01' + T + 'line18' + T + 'word:villdud ecke ganga' + T + 'q',
                       'P01' + T + 'line04' + T + 'word:z s[?]um' + T + 'q', 'SEAM' + T + 'line02-line03' + T + 'ha|tha' + T,
                       'SEAM' + T + 'line06-line07' + T + 'giord|um' + T])
    good = ['H01 line00: Jeremias XLVIII | high',
            'C01 line18: villdud ecke ganga, every letter as written | high',
            'P01 line04: z saeum ongua, the second letter is one joined sort | high',
            'SEAM01 line02: `ha` ends the row; the next row starts with a letter with a descender, then `a`; TWO words | medium',
            'SEAM02 line06: `giord` ends the row, no mark; the next row starts `um`; ONE word | high',
            'N1: running head Prophetenn, then an ornate initial',
            'M1: no margin notes', 'M2: a note keyed a (Melecheth)']
    cases = []
    rc, out = check(sites, '\n'.join(good))
    txt = '\n'.join(out)
    cases.append(('a complete receipt passes; the quiet seam is left out and named; the TWO-words seam is printed; control 3/3',
                  rc == 0 and 'SEAM02' in txt.split('--- record lines')[0] and good[4] not in txt and good[3] in txt
                  and 'words 3/3' in txt and txt.rstrip().endswith('yourself')))
    rc, out = check(sites, '\n'.join(good[:2] + good[3:]))
    txt = '\n'.join(out)
    cases.append(('a missing label is rc 3', rc == 3 and 'MISSING (no record line): P01' in txt and 'OK receipt' not in txt))
    rc, out = check(sites, '\n'.join(good[:2] + ['P01 line04: WRONG-PLACE, the window shows the margin | high'] + good[3:]))
    txt = '\n'.join(out)
    cases.append(('WRONG-PLACE is rc 3', rc == 3 and 'FLAGGED' in txt and 'OK receipt' not in txt))
    rc, out = check(sites, '\n'.join(good[:3] + ['SEAM01-02: ONE word each | high'] + good[5:]))
    txt = '\n'.join(out)
    cases.append(('merged seam lines are rc 3', rc == 3 and 'SEAM02' in txt.split('MISSING')[-1]))
    rc, out = check(sites, '\n'.join([good[0], 'C01 line18: villdud ekke ganga | high'] + good[2:]))
    txt = '\n'.join(out)
    cases.append(('a control word that is not found is shown, never graded', rc == 0 and 'words 2/3' in txt))
    rc, out = check(sites, '\n'.join(good[:5] + ['N1_next_page_top: running head Prophetenn', 'M1_block1_line00_line18 (LEFT): no notes', 'M2_block1_line00_line18 (RIGHT): no notes']))
    cases.append(('dz231: N1_/M1_/M2_ suffixed labels are found', rc == 0 and 'MISSING' not in '\n'.join(out)))
    rc, out = check(sites, '\n'.join(good[:5] + ['M1: no margin notes', 'M2: none', 'XN10 not a label']))
    cases.append(('dz231: an absent N1 is still rc 3 (XN10 is not N1)', rc == 3 and 'MISSING (no record line): N1' in '\n'.join(out)))
    bad = [n for n, ok in cases if not ok]
    print('selftest %s %d/%d' % ('OK' if not bad else 'FAIL', len(cases) - len(bad), len(cases)) + (': ' + '; '.join(bad) if bad else ''))
    return 1 if bad else 0


def main():
    try:
        sys.stdout.reconfigure(encoding='utf8', errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--look', help='the look kit directory (it holds LOOK_receipt.md)')
    ap.add_argument('--sites', help='the sites.tsv the kit was built from')
    ap.add_argument('--receipt', help='the receipt file, when it is not <look>/LOOK_receipt.md')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not a.sites or not (a.look or a.receipt):
        print('FAIL need --sites and --look (or --receipt)')
        sys.exit(2)
    rp = Path(a.receipt) if a.receipt else Path(a.look) / 'LOOK_receipt.md'
    sp = Path(a.sites)
    if not sp.is_file():
        print('FAIL no sites file: ' + sp.as_posix())
        sys.exit(2)
    if not rp.is_file() or not rp.read_text(encoding='utf8', errors='replace').strip():
        print('FAIL no receipt (missing or empty): %s - the look agent did not write it' % rp.as_posix())
        sys.exit(2)
    rc, out = check(sp.read_text(encoding='utf8'), rp.read_text(encoding='utf8', errors='replace'))
    print('receipt ' + rp.as_posix())
    print('\n'.join(out))
    sys.exit(rc)


if __name__ == '__main__':
    main()
