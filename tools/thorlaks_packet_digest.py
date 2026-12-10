#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""thorlaks_packet_digest.py - rule a Thorlaks page from a DIGEST, never from the whole packet.

    python -X utf8 C:/Projects/Hexapla/tools/thorlaks_packet_digest.py <RULING_PACKET.md> [--out FILE]
    python -X utf8 C:/Projects/Hexapla/tools/thorlaks_packet_digest.py --selftest [<RULING_PACKET.md>]

## WHY THIS EXISTS

A lean page's `deu_common/lean_<page>/RULING_PACKET.md` is ~55-60k chars
(~39k tokens: Icelandic tokenises badly). Main sessions read it whole to rule
the page, and two or three packets filled a session's context before its 180k
note (measured 2026-12-08, dz94). Almost all of it is repetition: the same diff
site appears once per worker (W1/W2/W3), every worker repeats the numeral run,
and the screen outputs re-print the candidate.

## WHAT THE DIGEST KEEPS

1. the candidate verse text ONCE (the `## <Book> N` blocks, no build header);
2. `ADJ_UNSETTLED`, each row without its `picks {...}` dict (the picks are
   the W verdicts on the site's `S` line);
3. ONE line per diff site, the three workers merged:
       S 43:10 l04-07 | A=hidañ B=hiedañ | W1: B m | W2: B h «hiedañ.»
   `Wn=<verdict> <conf h/m/l> [«seen»]` - «seen» is printed only where it is
   not simply the chosen read's text. A site is keyed by
   (chunk, lines, verse, A, B, occurrence), so a pair written twice in one
   verse (`uppa`/`vppa` x2) stays two sites. A worker that did not judge the
   site prints `Wn=-`. Prose under a verdict is kept only where the site is
   contested (the workers disagree, a verdict is NEITHER/ILLEGIBLE, or a
   confidence is low): the first prose line (cut to 140 chars) of the first
   worker per distinct verdict;
4. numerals ONLY where read A, read B or a worker disagree (keyed by
   (lineNN, number) inside each chunk's line range);
5. both reads' FINDINGS and NOTES verbatim (key letters, margin hints, running
   head / catchword lines) and every worker NOTES line once;
6. a screen section (`candidate_*.json rc N`) only when rc != 0, or for its
   JOIN / flag / KEEP / summary lines (wrap: JOIN lines; clean: the word-level
   change of each -/+ pair; merge: the header up to the candidate text, only when it
   lists a verdict applied to a dropped site (`->`);
   seam: F1/F2 lines always).

## THE CONTROL (built in, runs on every call)

Every line of the packet that carries `VERDICT:` must be accounted for in the
digest: the count of raw `VERDICT:` lines in the packet must equal the number
of `Wn=` verdict tokens re-parsed from the digest's `S` lines. A mismatch
prints `ACCOUNTING FAILED` and exits 1 - a verdict line the parser did not
recognise would otherwise vanish silently.

A `VERDICT:` line the parser cannot read (e.g. a correction row filed inside
prose: v2p083 «(corrected row, filed above by dz42: `line37-... | VERDICT: A
...`)») is echoed verbatim under «VERDICT LINES THE PARSER DID NOT READ» as a
`U ` line and counted there: read each by hand.

`--selftest` runs the real packet (must pass), checks a malformed line is
echoed, and three planted known-bad cases that must FAIL the accounting:
(a) one parsed verdict dropped from the digest's input mapping, (b) a
malformed VERDICT line with the echo disabled, (c) one `S` line cut from the
output. rc 0 only when the real run passes AND all three plants fail.

Exit codes: 0 ok; 1 accounting failed (or selftest failed); 2 usage / no packet.
Target size: <= 30 % of the packet's characters (printed on stderr).
"""
import argparse
import difflib
import os
import re
import sys

SEC_RE = re.compile(r'^===== (.+?) =====\s*$')
VERD_RE = re.compile(
    r'^\s*(line\d+(?:\s*-\s*line\d+)?)\s*\|\s*v([^|]*?)\s*\|\s*A=(.*?)\s*\|\s*B=(.*?)\s*\|\s*'
    r'VERDICT:\s*(.*?)\s*(?:\|\s*conf:\s*(\S+)\s*)?$')
SEEN_RE = re.compile(r'^\s*seen:\s*(.*)$')
WFILE_RE = re.compile(r'ADJ_RESULT_W(\d+)_CHUNK(\d+)')
RANGE_RE = re.compile(r'\((line\d+)-(line\d+)\)')
NUM_AB_RE = re.compile(r'^\s*(line\d+)\s*\|\s*(\d+)\s*\|')
NUM_W_RE = re.compile(r'^\s*NUMERAL:\s*(line\d+)\s*\|\s*printed\s+(\d+)')
CHAP_BREAK_RE = re.compile(r'(line\d+):\s*chapter break\s*->\s*Cap\.\s*(\d+)')
CAND_HEAD_RE = re.compile(r'^##\s+\S.*?\s(\d+)\s*$')
UNSET_RE = re.compile(r'^\S+\s+(c\d+\s.*?)\s+picks\s+\{.*\}\s*$')
CONF = {'high': 'h', 'medium': 'm', 'low': 'l'}
PROSE_CUT = 140
BOILER_RE = re.compile(r'(native (line )?crops? (were )?not available|composites? only|composite scale only)', re.I)


def lnum(tag):
    m = re.search(r'\d+', tag)
    return int(m.group()) if m else -1


def split_sections(text):
    secs, name, buf = [], None, []
    for ln in text.splitlines():
        m = SEC_RE.match(ln)
        if m:
            if name is not None:
                secs.append((name, buf))
            name, buf = m.group(1), []
        elif name is not None:
            buf.append(ln)
    if name is not None:
        secs.append((name, buf))
    return secs


def sub_section(lines, head):
    """Lines under a '## head...' heading up to the next '## ' heading."""
    out, on = [], False
    for ln in lines:
        if ln.startswith('## '):
            on = ln[3:].strip().upper().startswith(head)
            continue
        if on:
            out.append(ln)
    return out


def parse_worker(lines, unparsed):
    """-> list of verdict dicts, in order; prose lines attached.
    A VERDICT: line that does not parse goes to `unparsed` (echoed verbatim)."""
    out, cur = [], None
    for ln in lines:
        if 'VERDICT:' in ln:
            m = VERD_RE.match(ln)
            if not m:
                unparsed.append(ln)
                cur = None
                continue
            cur = dict(lines=re.sub(r'\s+', '', m.group(1)), v=m.group(2).strip(),
                       A=m.group(3), B=m.group(4), verdict=m.group(5).strip(),
                       conf=(m.group(6) or '?').strip().lower(), seen=None, prose=[])
            out.append(cur)
            continue
        if cur is None:
            continue
        if ln.startswith('#'):
            if ln.startswith('## '):
                cur = None
            continue
        s = SEEN_RE.match(ln)
        if s and cur['seen'] is None:
            cur['seen'] = s.group(1).strip()
            continue
        if ln.strip():
            cur['prose'].append(ln.strip())
    return out


def parse_packet(text):
    secs = split_sections(text)
    P = dict(cand=[], unsettled=[], reads={}, workers=[], wnotes=[], wnums={},
             ranges={}, screens=[], chapter_of=None, unparsed=[])
    for name, lines in secs:
        if not WFILE_RE.search(name):
            P['unparsed'] += [l for l in lines if 'VERDICT:' in l]
        if name.endswith('_CANDIDATE.md'):
            on = False
            for ln in lines:
                if ln.startswith('## '):
                    on = True
                if on:
                    P['cand'].append(ln)
        elif name.endswith('ADJ_UNSETTLED.txt'):
            P['unsettled'] = [l for l in lines if l.strip()]
        elif re.search(r'_read([AB])_', name):
            r = re.search(r'_read([AB])_', name).group(1)
            P['reads'][r] = dict(
                findings=[l for l in sub_section(lines, 'FINDINGS') if l.strip()],
                notes=[l for l in sub_section(lines, 'NOTES') if l.strip()],
                nums=[NUM_AB_RE.match(l).groups() for l in sub_section(lines, 'NUMERALS')
                      if NUM_AB_RE.match(l)])
        elif WFILE_RE.search(name):
            w, c = map(int, WFILE_RE.search(name).groups())
            hdr = next((l for l in lines if l.startswith('# ')), '')
            rm = RANGE_RE.search(hdr)
            if rm:
                P['ranges'][c] = (lnum(rm.group(1)), lnum(rm.group(2)))
            for d in parse_worker(lines, P['unparsed']):
                d['w'], d['chunk'] = w, c
                P['workers'].append(d)
            P['wnotes'] += [l.strip() for l in sub_section(lines, 'NOTES') if l.strip()]
            P['wnums'][(w, c)] = [NUM_W_RE.match(l).groups() for l in lines if NUM_W_RE.match(l)]
        elif name.startswith('candidate_'):
            m = re.search(r'rc\s+(-?\d+)', name)
            P['screens'].append((name, int(m.group(1)) if m else None, lines))
    # chapter of a line: first candidate heading, +1 at each read-A chapter break
    heads = [int(CAND_HEAD_RE.match(l).group(1)) for l in P['cand'] if CAND_HEAD_RE.match(l)]
    breaks = []
    for r in ('A', 'B'):
        if r in P['reads']:
            for f in P['reads'][r]['findings']:
                m = CHAP_BREAK_RE.search(f)
                if m:
                    breaks.append((lnum(m.group(1)), int(m.group(2))))
            if breaks:
                break
    if heads:
        first = heads[0]
        breaks.sort()

        def chapter_of(lines_tag, first=first, breaks=breaks):
            ch, start = first, lnum(lines_tag)
            for bl, bc in breaks:
                if start >= bl:
                    ch = bc
            return ch
        P['chapter_of'] = chapter_of
    return P


def build_sites(workers):
    """Merge the workers' verdicts per site -> ordered list of sites."""
    sites, index, occ = [], {}, {}
    for d in workers:
        base = (d['chunk'], d['lines'], d['v'], d['A'], d['B'])
        k = (d['w'],) + base
        occ[k] = occ.get(k, 0) + 1
        key = base + (occ[k],)
        if key not in index:
            index[key] = dict(key=key, chunk=d['chunk'], lines=d['lines'], v=d['v'],
                              A=d['A'], B=d['B'], W={})
            sites.append(index[key])
        index[key]['W'][d['w']] = d
    sites.sort(key=lambda s: (s['chunk'], lnum(s['lines'])))   # stable: page order kept
    return sites


def short_lines(t):
    """line04-line07 -> l04-07"""
    m = re.match(r'line(\d+)(?:-line(\d+))?$', t)
    if not m:
        return t
    return 'l%s' % m.group(1) + ('-%s' % m.group(2) if m.group(2) else '')


def fmt_w(d):
    v, c = d['verdict'], CONF.get(d['conf'], d['conf'])
    out = '%s %s' % (v, c)
    seen = d['seen']
    if seen:
        core = re.match(r'«(.*?)»', seen)
        first = v.split()[0] if v.split() else ''
        nm = re.match(r'NEITHER\s*-\s*(.*)$', v)
        chosen = d['A'] if first == 'A' else d['B'] if first == 'B' else nm.group(1) if nm else None
        if not (core and chosen is not None and core.group(1) == chosen and core.end() == len(seen)):
            out += ' ' + seen
    return out


def contested(site):
    ws = list(site['W'].values())
    verdicts = {re.sub(r'\s+', ' ', d['verdict']) for d in ws}
    return (len(verdicts) > 1 or any(d['conf'] == 'low' for d in ws)
            or any(re.match(r'(NEITHER|ILLEGIBLE)', d['verdict']) for d in ws))


def word_diff(a, b):
    """Word-level changes between two verse rows (- a, + b), each with 2 words of context."""
    aw, bw = a.split(), b.split()
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, aw, bw, autojunk=False).get_opcodes():
        if op != 'equal':
            out.append('«%s [%s -> %s]»' % (' '.join(aw[max(0, i1 - 2):i1]),
                                            ' '.join(aw[i1:i2]), ' '.join(bw[j1:j2])))
    return ' '.join(out) if out else '(no word change)'


def screen_lines(name, rc, lines):
    body = [l for l in lines if l.strip()]
    if name.startswith('candidate_merge'):
        keep = []
        for l in body:
            if l.startswith('--- merge candidate') or l.startswith('---'):
                break
            keep.append(l)
        return keep if (rc != 0 or any('->' in l for l in keep)) else []
    if name.startswith('candidate_seam'):
        return [l for l in body if re.match(r'\s*(F\d|cand_seam)', l)] if rc == 0 else body
    if rc not in (0, None):
        if name.startswith('candidate_clean') or name.startswith('candidate_wrap'):
            pass        # fall through to the compact forms below
        else:
            return [l[:300] for l in body]
    if name.startswith('candidate_wrap'):
        return [l for l in body if re.match(r'\s*JOIN\b', l) or re.search(r'join\(s\)', l)]
    if name.startswith('candidate_clean'):
        out, pend = [], None
        for l in body:
            s = l.strip()
            if s.startswith('- ') and re.match(r'-\s+\d+\s', s):
                pend = s[1:].strip()
            elif s.startswith('+ ') and pend is not None:
                vn = pend.split()[0]
                out.append('  v%s %s' % (vn, word_diff(pend, s[1:].strip())))
                pend = None
            elif s.startswith('#') or s.startswith('KEEP') or 'would change' in s:
                out.append(l)
        return out
    return [l for l in body if re.search(r'\bflag|JOIN|KEEP|NONSORT|REFUSE|⛔', l)
            and not re.search(r'\b0 flag\(s\)', l)]


def numeral_disagreements(P):
    out = []
    srcs = {}
    for r in ('A', 'B'):
        if r in P['reads']:
            srcs[r] = set((l, int(n)) for l, n in P['reads'][r]['nums'])
    for c, (lo, hi) in sorted(P['ranges'].items()):
        have = {}
        for r, s in srcs.items():
            have[r] = set(k for k in s if lo <= lnum(k[0]) <= hi)
        for (w, cc), lst in sorted(P['wnums'].items()):
            if cc == c:
                have['W%d' % w] = set((l, int(n)) for l, n in lst)
        allk = set().union(*have.values()) if have else set()
        for k in sorted(allk, key=lambda k: (lnum(k[0]), k[1])):
            missing = [s for s, ks in have.items() if k not in ks]
            if missing:
                out.append('  c%d %s | %d | has: %s | lacks: %s' % (
                    c, k[0], k[1], ','.join(s for s in have if k in have[s]), ','.join(missing)))
    return out


def digest(text, drop_one=False, echo_unparsed=True, drop_site_line=False):
    """-> (digest_text, n_packet_verdict_lines, n_accounted).
    drop_one / echo_unparsed=False / drop_site_line are the selftest's planted faults."""
    P = parse_packet(text)
    if drop_one and P['workers']:
        P['workers'] = P['workers'][1:]          # planted known-bad: one verdict lost
    if not echo_unparsed:
        P['unparsed'] = []                       # planted known-bad: unparsed lines lost
    n_raw = sum(1 for l in text.splitlines() if 'VERDICT:' in l)
    sites = build_sites(P['workers'])
    wids = sorted({d['w'] for d in P['workers']}) or [1, 2, 3]
    o = []
    o.append('# DIGEST of a RULING_PACKET (tools/thorlaks_packet_digest.py) - rule from this; '
             'grep the packet for one site only when this is not enough')
    o.append('')
    o.append('## CANDIDATE')
    o += [l for l in P['cand'] if l.strip()]
    o.append('')
    o.append('## UNSETTLED (the W picks are on the S line)')
    for u in P['unsettled']:
        m = UNSET_RE.match(u)
        o.append(m.group(1) if m else u)
    if not P['unsettled']:
        o.append('(none)')
    o.append('')
    o.append('## SITES (%d): S ch:v lNN-MM | A= B= | W<ids>: verdict conf(h/m/l) [«seen» when not the chosen read]; '
             'a worker not listed did not judge the site' % len(sites))
    for s in sites:
        ch = P['chapter_of'](s['lines']) if P['chapter_of'] else None
        addr = '%s:%s' % (ch, s['v']) if ch is not None else 'v' + s['v']
        parts = ['S %s %s' % (addr, short_lines(s['lines'])), 'A=%s B=%s' % (s['A'], s['B'])]
        groups = {}
        for w in sorted(s['W']):
            groups.setdefault(fmt_w(s['W'][w]), []).append(w)
        for f, ws in groups.items():
            parts.append('W%s: %s' % (','.join(str(w) for w in ws), f))
        o.append(' | '.join(parts))
        if contested(s):
            # one prose line per distinct verdict (the first worker that wrote any)
            done = set()
            for w in sorted(s['W']):
                d = s['W'][w]
                vkey = re.sub(r'\s+', ' ', d['verdict'])
                if vkey in done or not d['prose']:
                    continue
                done.add(vkey)
                p = d['prose'][0]
                o.append('    W%d: %s' % (w, p[:PROSE_CUT] + ('...' if len(p) > PROSE_CUT else '')))
    if P['unparsed']:
        o.append('')
        o.append('## VERDICT LINES THE PARSER DID NOT READ (%d, verbatim - read each by hand)' % len(P['unparsed']))
        o += ['U ' + l.strip() for l in P['unparsed']]
    o.append('')
    nd = numeral_disagreements(P)
    o.append('## NUMERALS - disagreements only (%d)' % len(nd))
    o += nd or ['  (A, B and every W agree)']
    for r in ('A', 'B'):
        if r in P['reads']:
            o.append('')
            o.append('## READ %s FINDINGS' % r)
            o += P['reads'][r]['findings']
            o.append('## READ %s NOTES (verbatim)' % r)
            o += P['reads'][r]['notes']
    if P['wnotes']:
        o.append('')
        o.append('## WORKER NOTES (each once)')
        seen = set()
        for n in P['wnotes']:
            if n not in seen and not (len(n) < 140 and BOILER_RE.search(n)):
                seen.add(n)
                o.append(n[:300])
    o.append('')
    o.append('## SCREENS (rc != 0, or JOIN/flag/summary lines)')
    for name, rc, lines in P['screens']:
        kept = screen_lines(name, rc, lines)
        if rc not in (0, None) or kept:
            o.append('== %s' % name)
            o += kept
    if drop_site_line:
        i = next((k for k, l in enumerate(o) if l.startswith('S ')), None)
        if i is not None:
            del o[i]                             # planted known-bad: a site line lost in output
    out = '\n'.join(o) + '\n'
    # accounting re-parsed from the digest text itself
    n_acc = 0
    for l in out.splitlines():
        if l.startswith('U ') and 'VERDICT:' in l:
            n_acc += 1
        if l.startswith('S '):
            for g in re.findall(r' \| W(\d+(?:,\d+)*): ', l):
                n_acc += len(g.split(','))
    return out, n_raw, n_acc


def run(path, out_path=None, quiet=False):
    text = open(path, encoding='utf-8').read()
    d, n_raw, n_acc = digest(text)
    if out_path:
        with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(d)
    elif not quiet:
        sys.stdout.write(d)
    ratio = len(d) / max(1, len(text))
    ok = n_raw == n_acc
    sys.stderr.write('%s: packet %d chars -> digest %d chars (%.1f %%); VERDICT lines %d, accounted %d -> %s\n'
                     % (path, len(text), len(d), 100 * ratio, n_raw, n_acc,
                        'ok' if ok else 'ACCOUNTING FAILED'))
    return (0 if ok else 1), len(text), len(d)


DEFAULT_PACKET = r'C:/Projects/Hexapla-releases/_work/_scratch/deu_common/lean_v2p101/RULING_PACKET.md'


def selftest(path):
    text = open(path, encoding='utf-8').read()
    _, n_raw, n_acc = digest(text)
    real_ok = n_raw == n_acc and n_raw > 0
    print('real   : VERDICT lines %d, accounted %d -> %s' % (n_raw, n_acc, 'PASS' if real_ok else 'FAIL'))
    _, r1, a1 = digest(text, drop_one=True)
    p1 = r1 != a1
    print('plant a: one parsed verdict dropped    -> %d vs %d -> %s' % (r1, a1, 'FAILED as it must' if p1 else 'NOT CAUGHT'))
    lines = text.splitlines()
    idx = next(i for i, l in enumerate(lines) if 'VERDICT:' in l)
    lines[idx] = lines[idx].replace(' | B=', ' ; B=', 1)       # malformed separator
    bad = '\n'.join(lines)
    d_e, r_e, a_e = digest(bad)
    echoed = r_e == a_e and any(l.startswith('U ') for l in d_e.splitlines())
    print('check  : malformed line is echoed under U -> %d vs %d -> %s' % (r_e, a_e, 'PASS' if echoed else 'FAIL'))
    _, r2, a2 = digest(bad, echo_unparsed=False)
    p2 = r2 != a2
    print('plant b: malformed line, echo disabled -> %d vs %d -> %s' % (r2, a2, 'FAILED as it must' if p2 else 'NOT CAUGHT'))
    _, r3, a3 = digest(text, drop_site_line=True)
    p3 = r3 != a3
    print('plant c: one S line cut from the output -> %d vs %d -> %s' % (r3, a3, 'FAILED as it must' if p3 else 'NOT CAUGHT'))
    ok = real_ok and echoed and p1 and p2 and p3
    print('selftest:', 'rc 0' if ok else 'rc 1')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('packet', nargs='?')
    ap.add_argument('--out')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        p = a.packet or DEFAULT_PACKET
        if not os.path.isfile(p):
            print('no packet: %s' % p, file=sys.stderr)
            return 2
        return selftest(p)
    if not a.packet or not os.path.isfile(a.packet):
        print('usage: thorlaks_packet_digest.py <RULING_PACKET.md> [--out FILE]', file=sys.stderr)
        return 2
    return run(a.packet, a.out)[0]


if __name__ == '__main__':
    sys.exit(main())
