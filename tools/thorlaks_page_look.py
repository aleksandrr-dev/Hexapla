"""thorlaks_page_look.py - ONE page-render look kit for a Thorlaks volume-2 page from a site list (dz97, owner order 2026-12-08;
generalises dz95/dz96 mk_windows.py + LOOK_v2pNNN_prompt.md, which were copied and hand-edited per page). 0 tokens.

Run from the data dir (C:/Projects/Hexapla-releases):
    python C:/Projects/Hexapla/tools/thorlaks_page_look.py --page v2p103 --sites _work/_scratch/dzNN/v2p103_sites.tsv \
        --out _work/_scratch/dzNN/look103 [--kit research/_prep/ot_v2_t40/p103] [--edge row_edge.txt] [--text-x 12,1993] [--passage "Jeremiah 46:1-.."]

sites.tsv  label<TAB>rows<TAB>where<TAB>question     (# comments and blank lines ignored)
   rows   lineNN  or  lineNN-lineMM (a block, e.g. the foot)
   where  word:<text>[#k] (k-th occurrence, 0-based; text as in read B, [?]/[HN]/ornate tags allowed)
          | START | END | ALL | 0.10-0.45 (fractions of the text block)
   label  H.. running head, C.. CONTROL (a word both reads agree on; at least one is required), P.. a disputed site,
          SEAM = a row-end join (rows lineNN-lineMM, where = the join as `ha|tha`; auto-numbered SEAM01..)
   An X in a label marks the letter in question (convention of the dz95/dz96 looks).
Outputs in OUT: S*.png (6 windows each), T*.png (6 seams each), M1/M2 (LEFT/RIGHT margins, 3 blocks), N1 (head of the next page),
LOOK_prompt.md (the agent writes OUT/LOOK_receipt.md itself and returns ONE line), windows.txt (geometry, 1 line per window).
Text block: --text-x (kit x) or AUTO = the column-coverage profile of the kit rows (plateau - 0.06; dz96 probe: 0.88-0.94 to the body edge,
then ~0.75 where a margin column sits inside the kit). The edge-ink file is made with dz45/row_edge_page.py when --edge is absent.
Exit: 0 ok; 2 bad input (unknown row, word not in the row, no control site); 3 a kit row does not match the render (diff >= 12).
"""
import argparse, glob, os, re, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import fitz

ZOOM = 8.3
EDGE_TOOL = '_work/_scratch/dz45/row_edge_page.py'
RULES = """Letter-sort words used below: f = tall letter with a crossbar, NO descender; long-s = tall, no crossbar (or a nub on the left only); þ (thorn) = an ascender AND a descender with a bowl on the stem; p = a descender with a bowl but NO ascender; ß = a letter with a descender and a bowl/loop that is not a p. For every f/long-s/þ/p/ß-position letter asked about («f-sort report»), state: ascender yes/no, descender yes/no, bowl yes/no, crossbar yes/no (a crossbar crossing the stem to the RIGHT, not just a nub on the left), mark above yes/no.
ij vs y: «ij» = two strokes, each with its own dot, the second with a tail below the line; «y» = one letter, two arms JOINED at the base, a tail; in this print a y often carries a dot or two dots above it - so report the dots you see AND whether the arms are JOINED (y) or SEPARATE strokes (ij). A tilde/bar over n is a nasal sign (ñ), not a dot. For every ij/y site say: JOINED or SEPARATE, the dots, and any tilde/bar over a following n.
a / æ: say whether the vowel is ONE plain a, or ONE joined æ sort (a and e fused, the e-eye on the right), or two separate letters.
c vs e: an e has a closed eye at the top (a small loop); a c is open with no cross-stroke.
Windows whose label says END show the end of a text row and the paper edge: report the LAST text word(s) of the row exactly, letter by letter, then SEPARATELY whatever ink lies right of it (margin small print?), and whether the last word looks complete."""
TAILQ = """- SEAM windows (sheets T*): each window = the END of one row, a black bar, then the START of the next row. For each: the last word of the first row letter by letter, any hyphen/division mark after it, then the first word of the next row letter by letter; say whether they look like ONE word broken across the row end (e.g. `Ste` + `ina` = `Steina`) or TWO words. Name any ornament between them.
- N1 (the TOP of the NEXT page): the running head, then the first two body rows left to right, word by word (the first eight words); any chapter heading or ornate initial.
- At EVERY ij/y site: JOINED or SEPARATE arms, the dots, any tilde/bar over a following n.
- In ANY window: if you see a small RAISED letter (a, b, c ...) between two words, report it with its position and the words either side.
- If a window shows the same word TWICE where the question names it once (a doubled word), say so and count it.

M1 = three blocks of the LEFT edge of the page, M2 = three blocks of the RIGHT edge, top to bottom (paper edge, any margin column, and the start/end of the body rows). For each margin note: the body rows it sits beside (nearest body words), its key letter if it starts with one (a, b, c ...), the lemma in brackets if any, and the words of the note as best you can (all of them if short). Also any reference such as `2. Reg. 25/25.`. Mark words low where unsure. If a block shows no margin notes at all, say so."""


def die(msg, rc=2):
    print('FAIL', msg)
    sys.exit(rc)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--page', required=True)
    ap.add_argument('--sites', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--kit')
    ap.add_argument('--edge')
    ap.add_argument('--reads', help='glob of read-B crop chunks (row text for word anchors); default _work/gen_<page>_CROP_READB_CHUNK*.md')
    ap.add_argument('--text-x', help='kit x of the text block, e.g. 12,1993 (default AUTO)')
    ap.add_argument('--indent', help='rows set indented (wider word windows), e.g. line10,line11 (default AUTO: first ink > median + 40 px, plus an ornate-initial row and the 5 after it)')
    ap.add_argument('--passage', default='', help='e.g. "Jeremiah 46:1-46:20" for the prompt')
    a = ap.parse_args()
    if not Path('research/thorlaks_v2.pdf').exists():
        die('run from the data dir C:/Projects/Hexapla-releases')
    idx = int(re.fullmatch(r'v2p(\d+)', a.page).group(1))
    kit = a.kit or f'research/_prep/ot_v2_t40/p{idx:03d}'
    if not Path(kit).is_dir():
        die(f'no kit {kit}')
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    edge = a.edge
    if not edge:
        edge = str(out / 'row_edge.txt')
        p = subprocess.run([sys.executable, '-X', 'utf8', EDGE_TOOL, f'fw/p{idx:03d}', kit], capture_output=True, text=True, encoding='utf8', errors='replace')
        Path(edge).write_text(p.stdout + p.stderr, encoding='utf8')
        if p.returncode:
            die(f'edge tool rc {p.returncode}: {edge}', 3)
    et = Path(edge).read_text(encoding='utf8')
    m = re.search(r'kit x offset (\d+) px.*?kit width (\d+) px', et)
    if not m:
        die(f'no kit x offset/width in {edge}')
    KX, KW = int(m.group(1)), int(m.group(2))
    EDGE_Y = {m.group(1): int(m.group(2)) for m in re.finditer(r'^(line\d\d) y +(\d+)', et, re.M)}
    summ = ' '.join(l.strip() for l in et.splitlines() if l.startswith(('SUMMARY', 'UNMATCHED')))
    ROWS = {}
    for f in sorted(glob.glob(a.reads or f'_work/gen_{a.page}_CROP_READB_CHUNK*.md')):
        for mm in re.finditer(r'^(line\d\d) \| (.*)$', open(f, encoding='utf8').read(), re.M):
            ROWS.setdefault(mm.group(1), mm.group(2))
    if not ROWS:
        die('no read-B rows found')
    pm = fitz.open('research/thorlaks_v2.pdf')[idx].get_pixmap(matrix=fitz.Matrix(ZOOM, ZOOM), colorspace=fitz.csGRAY)
    page = np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width, pm.n)[:, :, 0].astype(np.int16)
    PH, PW = page.shape
    kitrows = sorted(Path(p).stem for p in glob.glob(f'{kit}/line*.png'))

    def load(n):
        return np.asarray(Image.open(f'{kit}/{n}.png').convert('L'), dtype=np.int16)

    # text block: AUTO column-coverage profile over the body rows (not the head, not the last 3 rows)
    if a.text_x:
        x0, x1 = (int(v) for v in a.text_x.split(','))
        how = 'given'
    else:
        body = kitrows[1:-3] if len(kitrows) > 8 else kitrows
        W = min(load(n).shape[1] for n in body)
        ink = np.array([(load(n)[:, :W] < 140).any(axis=0) for n in body], dtype=float)
        k = 25
        cs = np.concatenate([np.zeros((ink.shape[0], 1)), np.cumsum(ink, axis=1)], axis=1)
        win = ((cs[:, k:] - cs[:, :-k]) > 0).mean(axis=0)  # share of rows with ink in [x, x+k)
        plateau = float(np.median(win[int(0.3 * len(win)):int(0.6 * len(win))]))
        thr = plateau - 0.06
        above = np.where(win >= thr)[0]
        x0, x1 = int(above[0]), int(above[-1] + k)
        # a margin column inside the kit at ~plateau coverage would hide the drop: walk left from the right end to the last fall
        drop = [x for x in range(int(0.6 * len(win)), len(win) - 40) if win[x] >= thr and win[x + 40] < thr - 0.08]
        if drop:
            x1 = int(drop[-1] + k)
        how = f'AUTO plateau {plateau:.2f} thr {thr:.2f}'
    TX0, TX1 = KX + x0, KX + x1
    TW = TX1 - TX0
    geo = [f'{a.page} kit {kit} x offset {KX} width {KW}; text block kit x {x0}..{x1} ({how}); page {PW}x{PH}; edge: {summ}']

    if a.indent:
        indent = set(a.indent.split(','))
    else:
        starts = {}
        for n in kitrows:
            colink = (load(n) < 140).any(axis=0)
            if colink.any():
                starts[n] = int(np.argmax(colink))
        med = float(np.median(list(starts.values())))
        indent = {n for n, v in starts.items() if v > med + 40}
        # rows beside an ornate initial (read B tags it) and the next 5 rows: the initial skews the char->x mapping (dz96 list ⊂ this)
        for n, t in ROWS.items():
            if '[ornate initial' in t:
                k0 = int(n[4:])
                indent |= {'line%02d' % (k0 + d) for d in range(6) if 'line%02d' % (k0 + d) in kitrows}
    geo.append('indent rows: ' + ','.join(sorted(indent)))

    def place(ln):
        if ln not in kitrows:
            die(f'row {ln} not in the kit')
        c = load(ln)
        h, w = c.shape
        if ln not in EDGE_Y:
            k = int(ln[4:])
            nb = [EDGE_Y.get('line%02d' % (k + d)) for d in (-1, 1)]
            nb = [v for v in nb if v is not None]
            return KX, sum(nb) // len(nb), h, w, -1.0
        y0, r = EDGE_Y[ln], 6
        best = (1e9, 0, 0)
        for y in range(max(0, y0 - r), min(PH - h, y0 + r) + 1):
            for x in range(max(0, KX - 4), min(PW - w, KX + 4) + 1):
                d = np.abs(page[y:y + h, x:x + w] - c).mean()
                if d < best[0]:
                    best = (d, x, y)
        d, x, y = best
        if d >= 12:
            die(f'kit row {ln} does not match the render (diff {d:.1f})', 3)
        return x, y, h, w, d

    def clean(t):
        t = re.sub(r'\[ornate initial: [^]]*\]', 'OOOOOO', t)
        return t.replace('[HN]', 'N')

    def word(ln, w, k=0):
        if ln not in ROWS:
            die(f'no read-B text for {ln}')
        t, w = clean(ROWS[ln]), clean(w)
        i = -1
        for _ in range(k + 1):
            i = t.find(w, i + 1)
            if i < 0:
                die(f'{ln}: `{w}` (occurrence {k}) not in read B `{t}`')
        c = (i + len(w) / 2) / len(t)
        hw = 0.24 if ln in indent else (0.2 if len(t) > 80 else 0.17)
        return max(0.0, c - hw), min(1.0, c + hw)

    WIN, SEAMS, Q = {}, [], {}
    for k, line in enumerate(Path(a.sites).read_text(encoding='utf8').splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) < 3:
            die(f'{a.sites}:{k}: need label<TAB>rows<TAB>where[<TAB>question]')
        lab, rows, where = f[0].strip(), f[1].strip(), f[2].strip()
        q = f[3].strip() if len(f) > 3 else ''
        rr = rows.split('-')
        if any(not re.fullmatch(r'line\d\d', r) for r in rr):
            die(f'{a.sites}:{k}: bad rows {rows!r}')
        if lab.upper().startswith('SEAM'):
            SEAMS.append((rr[0], rr[-1], where, q)); continue
        if where.startswith('word:'):
            w = where[5:]
            kk = 0
            if re.search(r'#\d+$', w):
                w, kk = w.rsplit('#', 1); kk = int(kk)
            f0, f1 = word(rr[0], w, kk)
        elif where == 'START':
            f0, f1 = 0.0, 0.3
        elif where == 'END':
            f0, f1 = 0.7, 1.0
        elif where == 'ALL':
            f0, f1 = 0.0, 1.0
        elif re.fullmatch(r'[01](\.\d+)?-[01](\.\d+)?', where):
            f0, f1 = (float(v) for v in where.split('-'))
        else:
            die(f'{a.sites}:{k}: bad where {where!r}')
        name = f'{lab}_{rr[0]}' + (f'_{rr[-1]}' if len(rr) > 1 else '') + ('_START' if where == 'START' else '_END' if where == 'END' else '')
        WIN[name] = (rr[0], rr[-1], f0, f1)
        Q[name] = q
    if not any(n.startswith('C') for n in WIN):
        die('no CONTROL site (label C..): every look carries one word both reads agree on')
    pos, ims = {}, {}

    def P(ln):
        if ln not in pos:
            pos[ln] = place(ln)
        return pos[ln]

    def put(img, sc_max=1.4):
        sc = min(sc_max, 1560 / img.shape[1])
        return Image.fromarray(img).resize((int(img.shape[1] * sc), int(img.shape[0] * sc)), Image.LANCZOS)

    for name, (l0, l1, f0, f1) in WIN.items():
        x, y, h, w, d = P(l0)
        P(l1)
        xa = max(0, TX0 + int(f0 * TW) - (60 if f0 == 0 else 0))
        xb = min(PW, TX0 + int(f1 * TW) + (480 if f1 == 1.0 else 0))
        ya, yb = max(0, y - 10), min(PH, pos[l1][1] + pos[l1][2] + 10)
        ims[name] = put(page[ya:yb, xa:xb].clip(0, 255).astype(np.uint8))
        geo.append(f'{name} {ims[name].size} page x{xa}-{xb} y{ya}-{yb} diff {d:.1f}')
    names = list(WIN)
    GROUPS = [('S%d' % (k // 6 + 1), names[k:k + 6]) for k in range(0, len(names), 6)]
    SEAMN = []
    for k, (l0, l1, lab, q) in enumerate(SEAMS):
        parts = []
        for ln, f0, f1 in ((l0, 0.8, 1.0), (l1, 0.0, 0.32 if l1 in indent else 0.2)):
            x, y, h, w, d = P(ln)
            xa = max(0, TX0 + int(f0 * TW) - (60 if f0 == 0 else 0))
            xb = min(PW, TX0 + int(f1 * TW) + (300 if f1 == 1.0 else 0))
            parts.append(page[max(0, y - 10):min(PH, y + h + 10), xa:xb].clip(0, 255).astype(np.uint8))
        hh = max(p.shape[0] for p in parts)
        gap = np.full((hh, 50), 255, np.uint8); gap[:, 22:28] = 0
        cat = np.hstack([np.pad(parts[0], ((0, hh - parts[0].shape[0]), (0, 0)), constant_values=255), gap,
                         np.pad(parts[1], ((0, hh - parts[1].shape[0]), (0, 0)), constant_values=255)])
        n = 'SEAM%02d_%s_END_then_%s_START' % (k + 1, l0, l1)  # Fable ruling dz97 row B5: no join text in the window label - the look reports what it SEES
        ims[n] = put(cat)
        SEAMN.append(n)
        Q[n] = q
        geo.append(f'{n} {ims[n].size}')
    GROUPS += [('T%d' % (k // 6 + 1), SEAMN[k:k + 6]) for k in range(0, len(SEAMN), 6)]
    n3 = len(kitrows) // 3
    cuts = [kitrows[0], kitrows[n3], kitrows[2 * n3], kitrows[-1]]
    BLOCKS = []
    for l0, l1 in zip(cuts, cuts[1:]):
        BLOCKS.append((f'B_LEFT_margin_{l0}_{l1}', l0, l1, 0, TX0 + 200))
        BLOCKS.append((f'B_RIGHT_margin_{l0}_{l1}', l0, l1, TX1 - 200, PW))
    for bn, l0, l1, xa, xb in BLOCKS:
        ya, yb = max(0, P(l0)[1] - 10), min(PH, P(l1)[1] + P(l1)[2] + 10)
        ims[bn] = put(page[ya:yb, xa:xb].clip(0, 255).astype(np.uint8), 1.2)
        geo.append(f'{bn} {ims[bn].size} page x{xa}-{xb} y{ya}-{yb}')
    SIDE = [('M1', [b[0] for b in BLOCKS if 'LEFT' in b[0]]), ('M2', [b[0] for b in BLOCKS if 'RIGHT' in b[0]])]
    sheets = []
    for g, ns in GROUPS + SIDE:
        side = g.startswith('M')
        W = sum(ims[n].size[0] + 20 for n in ns) if side else max(ims[n].size[0] for n in ns)
        Ht = max(ims[n].size[1] + 34 for n in ns) if side else sum(ims[n].size[1] + 34 for n in ns)
        sheet = Image.new('L', (max(W, 420), Ht), 255)
        dr = ImageDraw.Draw(sheet)
        xx = yy = 0
        for n in ns:
            if side:
                dr.rectangle([xx, 0, xx + max(ims[n].size[0], 400), 30], fill=200); dr.text((xx + 6, 8), n, fill=0)
                sheet.paste(ims[n], (xx, 32)); xx += ims[n].size[0] + 20
            else:
                dr.rectangle([0, yy, W, yy + 30], fill=200); dr.text((6, yy + 8), n, fill=0)
                sheet.paste(ims[n], (0, yy + 32)); yy += ims[n].size[1] + 34
        sheet.save(out / f'{g}.png')
        sheets.append(g)
        geo.append(f'{g} {sheet.size} {ns}')
    doc = fitz.open('research/thorlaks_v2.pdf')
    if idx + 1 < len(doc):
        pm2 = doc[idx + 1].get_pixmap(matrix=fitz.Matrix(ZOOM, ZOOM), colorspace=fitz.csGRAY)
        p2 = np.frombuffer(pm2.samples, dtype=np.uint8).reshape(pm2.height, pm2.width, pm2.n)[:, :, 0]
        put(p2[60:560, 150:2200]).save(out / 'N1.png')
        sheets.append('N1')
    (out / 'windows.txt').write_text('\n'.join(geo) + '\n', encoding='utf8', newline='\n')
    base = out.resolve().as_posix()
    rcpt = f'{base}/LOOK_receipt.md'
    qs = '\n'.join(f'- {n}: {Q[n]}' for n in names + SEAMN if Q.get(n))
    prompt = (f"You are reading windows cut from a scan of an Icelandic Bible printed in 1644 (Þorláksbiblía{', ' + a.passage if a.passage else ''}). "
              "Report ONLY what you see in the pixels. Do not correct spelling, do not modernise, do not guess from the meaning.\n\n"
              f"Read these {len(sheets)} images with the Read tool, in this order, and nothing else:\n"
              + ''.join(f'{base}/{g}.png\n' for g in sheets) +
              "Each sheet holds labelled windows (the grey bar above each window carries its label). An X in a label marks the letter in question. "
              "Do not open any other file.\n\n"
              f"Write ONE record line per window label, in label order, to the file {rcpt} with the Write tool, in this form:\n"
              "LABEL lineNN: what you see | high/medium/low\n"
              "(If a window is blank or does not show the words named, say BLANK or WRONG-PLACE and what it shows instead.) Then the margin section "
              "(see M1/M2). Write no other file.\n"
              "Then RETURN exactly ONE line and nothing else: `RECEIPT written: <N> record lines`. Do not grade the control or any other window yourself; start every record line with its window label.\n\n"
              + RULES + "\n\nWhat to report per window:\n" + qs + "\n" + TAILQ + "\n")
    (out / 'LOOK_prompt.md').write_text(prompt, encoding='utf8', newline='\n')
    print(f'OK {a.page}: {len(names)} windows + {len(SEAMN)} seams + M1/M2' + (' + N1' if 'N1' in sheets else '') + f' -> {len(sheets)} sheets; '
          f'text block kit x {x0}..{x1} ({how}); edge {summ or "?"}; prompt {(out / "LOOK_prompt.md").as_posix()} ({len(prompt)} chars)')


if __name__ == '__main__':
    main()
