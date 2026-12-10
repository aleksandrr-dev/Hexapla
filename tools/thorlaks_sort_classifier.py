#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""thorlaks_sort_classifier.py - a MEASURED f-family sort classifier for the Thorlaksbiblia v2 kits (0 tokens).

Why: docs/SETTLED.md 2026-11-10 (s14o ruling Q4, P1-P6): an f-family glyph (the tailed sort `ß`, `f`, `þ`, `p`)
is written only on pixel evidence, and the class is «reopened only by a MEASURED sort classifier with controls
both ways». This is that instrument. It makes NO model call and edits NO read, part, book or verdict: it prints a
table; the main session rules. Pre-registration and receipts: Hexapla-releases/_work/_scratch/dz88/sortclf/.

The sorts as this print has them (seen on the truth sheets): `ß` = the insular f, a descender stem with TWO stacked
bowls and no ascender; `p` = descender stem, ONE bowl; `þ` = ascender + descender + bowl; `f` = ascender, crossbar,
no bowl. `ꝑ` and `ſ` have no truth in the v2 reads (the reads write long s as `s`): NOT classified.

How (deterministic, numpy + Pillow):
  1. LOCATE. A read's row text is force-aligned to the kit crop `lineNN.png` (8.3x): a dynamic programme gives every
     grapheme a column span (character widths learned from Jeremiah, blank columns go to the spaces, cuts prefer
     ink valleys). ABSTAIN (lc) when the local alignment cost is high (woodcut initials, a row the read does not
     match); ABSTAIN (loc) when read A's and read B's independently aligned boxes do not overlap.
  2. MEASURE. The slot's main stem is found (strongest ink column); stem_top = how far the stem runs above the
     x-line, stem_bot = how far below the baseline, in x-heights (the ascender / descender / tail of the
     conventions); bowls = enclosed holes beside the stem; bar = ink run at the x-line.
  3. CLASSIFY. A stem-anchored 24x28 ink patch is compared with the truth patches (5 nearest, three x-shifts).
     DECIDED only when 5 of 5 agree, the nearest patch is not an outlier, AND the measured stem agrees with the
     class (ß/p: no ascender + descender; f: ascender; þ: ascender + descender). Otherwise ABSTAIN + reason.
     margin = votes/5 and the nearest distance.
     Round 2 (PREREG R2-3): `stacked` = two enclosed bowls one above the other right of the stem, measured directly.
     ß is DECIDED iff gate + not outlier + [(5/5 and (stacked or bars3 >= 0.3)) or (>= 4/5 and stacked)];
     p needs 5/5 and NOT stacked.
  4. WITNESS (PREREG R2-2; letter identity only, never ß vs f). The corpus word counts (research/thorlaks_*.md,
     model .lex.json) are asked whether the word is attested with the decided LETTER (f/ß = one letter, þ, p).
     Another letter attested >= 3 times and >= 10x more often turns the decision into ABSTAIN + FLAG.
  Truth overlay: `<work>/truth_overlay.jsonl` replaces a truth class settled by a page-render look (cls_now "?" =
  excluded). `HEXAPLA_SORTCLF_NO_OVERLAY=1` scores against the uncorrected truth.

Ground truth (derived, never hand-labelled): tier 1 = a token BOTH reads of a merged v2 page wrote identically,
carrying the glyph unhedged, and present in the merged part file; tier 2 = the part carries one read's token and
the other read differs (weaker; training only, reported apart). Dotted / apostrophised forms (þ̇, ß', þ') are
excluded (ruling s14o F2). Agreement of two reads is not correctness: the truth carries label noise.

Commands (run from C:/Projects/Hexapla-releases; --work defaults to _work/_scratch/dz88/sortclf):
  gt        --books jeremiah isaiah lamentations ezekiel   derive truth sites -> gt_<book>.jsonl
  widths    --book jeremiah                                learn the character width model -> model json
  features  --books ...                                    align + measure every truth site -> feat_<book>.jsonl
  train     --books ...                                    freeze patches + controls -> model json + npz
  eval      [--errors]                                     LEAVE-ONE-BOOK-OUT confusion / precision / abstain
  page      --page 144 --kit ot_v2_t56 --read-a GLOB --read-b GLOB --out TABLE.md
  --selftest                                               controls both ways; rc 1 on failure

Controls: `--selftest` classifies frozen tier-1 control sites with their own book's patches removed (known-ß must
come out ß; known-f and known-þ must NOT come out ß; recall floors so an abstain-everything tool fails), then
re-runs them with the stem measures disabled and with the patch pixels shuffled: both broken variants MUST fail.
`HEXAPLA_SORTCLF_NO_STEMS=1` (bare VAR=1 prefix, never `env`) disables the stem measures for the whole run, so
`--selftest` then exits 1: the known-bad switch.

A failed measure never returns a plausible class: a row that cannot be aligned, a crop that cannot be opened or a
missing model raises or yields ABSTAIN with its reason.
"""
import argparse, glob, json, math, os, re, sys, unicodedata, difflib, hashlib
import numpy as np
from PIL import Image

DATA = "C:/Projects/Hexapla-releases"
WORK = DATA + "/_work/_scratch/dz88/sortclf"
MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "thorlaks_sort_classifier.model.json")
THR = 140
CLASSES = ["ß", "f", "þ", "p"]
NO_STEMS = os.environ.get("HEXAPLA_SORTCLF_NO_STEMS") == "1"
NO_OVERLAY = os.environ.get("HEXAPLA_SORTCLF_NO_OVERLAY") == "1"   # score against the uncorrected truth
PW, PH, K, SHIFTS = 24, 28, 5, (-2, 0, 2)
LC_MAX = 2.5
ST_TOL = 4          # px: read A's and read B's independently located stems must agree within this (round 2)
LOC_RULE = "box"    # "box" = 60 % box overlap (rounds 1+2); "stem" was tried in round 2 design and changed nothing
GATE = dict(low_top=0.22, low_bot=0.20, tall_top=0.28, thorn_bot=0.25)

# ----------------------------------------------------------------------------- text
NOTE = re.compile(r"\[[^\]]* [^\]]*\]|\[[^\]]{5,}\]")


def read_lines(pattern):
    """({line_no: text}, files) from the `## LINES` sections of the chunk files matching pattern. First wins."""
    out, files = {}, sorted(glob.glob(pattern))
    for f in files:
        on = False
        for ln in open(f, encoding="utf-8").read().splitlines():
            if ln.startswith("## "):
                on = ln.strip() == "## LINES"
                continue
            if not on:
                continue
            m = re.match(r"^line(\d+)\s*\|\s?(.*)$", ln)
            if m and int(m.group(1)) not in out:
                out[int(m.group(1))] = m.group(2).strip()
    return out, files


def graphemes(tok):
    """A token as graphemes; `[HN]` and `[?]` are one unit each; combining marks ride on their base."""
    out, i = [], 0
    while i < len(tok):
        if tok.startswith("[HN]", i):
            out.append("[HN]"); i += 4; continue
        if tok.startswith("[?]", i):
            out.append("[?]"); i += 3; continue
        ch = tok[i]
        if unicodedata.combining(ch) and out:
            out[-1] += ch
        else:
            out.append(ch)
        i += 1
    return out


def units_of(text):
    """(units, tokens): units = graphemes with single ' ' between tokens; tokens = [(tok, first_unit)]."""
    units, toks = [], []
    for t in text.split():
        if units:
            units.append(" ")
        toks.append((t, len(units)))
        units.extend(graphemes(t))
    return units, toks


def class_slots(tok):
    """[(grapheme_offset, class)] for the unhedged, unmarked f-family graphemes of a token."""
    g = graphemes(tok)
    return [(k, x) for k, x in enumerate(g) if x in CLASSES and not (k + 1 < len(g) and g[k + 1] in ("'", "’"))]


# ----------------------------------------------------------------------------- pixels
_line_cache = {}


def load_line(path):
    if path in _line_cache:
        return _line_cache[path]
    g = np.asarray(Image.open(path).convert("L"))
    ink = g < THR
    rows = ink.sum(1).astype(float)
    if rows.max() <= 0:
        raise ValueError("blank crop " + path)
    sm = np.convolve(rows, np.ones(3) / 3, mode="same")
    pk = int(sm.argmax())
    lim = 0.6 * sm[pk]
    t = pk
    while t > 0 and sm[t - 1] >= lim:
        t -= 1
    b = pk
    while b < len(sm) - 1 and sm[b + 1] >= lim:
        b += 1
    xtop, base = t, b + 1
    H = base - xtop
    if H < 8 or H > 45:
        raise ValueError("no x-band (H=%d) in %s" % (H, path))
    z0, z1 = max(0, xtop - H), min(ink.shape[0], base + int(0.8 * H))
    colz = ink[z0:z1].sum(0)
    colx = ink[xtop:base].sum(0)
    nz = np.nonzero(colz > 0)[0]
    d = dict(ink=ink, xtop=xtop, base=base, H=H, z0=z0, z1=z1, colz=colz, colx=colx, x0=int(nz[0]), x1=int(nz[-1]) + 1)
    if len(_line_cache) > 400:
        _line_cache.clear()
    _line_cache[path] = d
    return d


NARROW = set("ijl.,:;'’/!tr|-()")
WIDE = set("mwMW")


def default_width(key, H):
    b = key[0]
    if key == "[HN]":
        return 1.05 * H, 0.25 * H
    if key == "[?]":
        return 0.8 * H, 0.3 * H
    if b in NARROW:
        return 0.38 * H, 0.18 * H
    if b in WIDE:
        return 1.0 * H, 0.2 * H
    if b.isupper():
        return 0.95 * H, 0.25 * H
    if b.isdigit():
        return 0.55 * H, 0.2 * H
    return 0.62 * H, 0.2 * H


LB, LI, LC, SP0, CAP, SPMAX, SDMIN = 0.4, 2.0, 0.15, 1.5, 12.0, 60, 2.0


def align(L, units, wm):
    """Force-align units to the columns [x0, x1) of a loaded line -> (spans, cost_per_unit, unit_costs) or (None, inf, None)."""
    x0, x1, H = L["x0"], L["x1"], L["H"]
    cz = L["colz"][x0:x1]
    cx = L["colx"][x0:x1].astype(float)
    n = len(cz)
    blank = (cz == 0)
    Bc = np.concatenate([[0], np.cumsum(blank)]).astype(float)
    Ic = np.concatenate([[0], np.cumsum(~blank)]).astype(float)
    cut = np.zeros(n + 1)
    cut[1:n] = np.minimum(cx[:-1], cx[1:])
    D = np.full(n + 1, np.inf)
    D[0] = 0.0
    bps, par = [], []
    for u in units:
        nd = np.full(n + 1, np.inf)
        bp = np.zeros(n + 1, dtype=np.int16)
        if u == " ":
            par.append(None)
            for w in range(0, min(SPMAX, n) + 1):
                c = D[:n + 1 - w] + LI * (Ic[w:] - Ic[:n + 1 - w]) + (SP0 if w < 3 else 0.0)
                seg = nd[w:]
                m = c < seg
                seg[m] = c[m]
                bp[w:][m] = w
        else:
            mu, sd = wm.get(u) or wm.get(u[0]) or default_width(u, H)
            sd = max(sd, SDMIN)
            par.append((mu, sd))
            lo, hi = max(1, int(mu - 3 * sd - 2)), min(n, int(mu + 4 * sd + 6))
            for w in range(lo, hi + 1):
                wc = min((w - mu) ** 2 / (2 * sd * sd), CAP)
                c = D[:n + 1 - w] + wc + LB * (Bc[w:] - Bc[:n + 1 - w]) + LC * cut[w:]
                seg = nd[w:]
                m = c < seg
                seg[m] = c[m]
                bp[w:][m] = w
        D = nd
        bps.append(bp)
    if not np.isfinite(D[n]):
        return None, float("inf"), None
    spans, x = [], n
    for bp in reversed(bps):
        w = int(bp[x])
        spans.append((x0 + x - w, x0 + x))
        x -= w
    spans.reverse()
    uc = []
    for pr, (s, e) in zip(par, spans):
        s, e = s - x0, e - x0
        if pr is None:
            uc.append(LI * (Ic[e] - Ic[s]) + (SP0 if e - s < 3 else 0.0))
        else:
            uc.append(min((e - s - pr[0]) ** 2 / (2 * pr[1] * pr[1]), CAP) + LB * (Bc[e] - Bc[s]) + LC * cut[e])
    return spans, float(D[n]) / max(1, len(units)), uc


def _holes(sub):
    """(count, area) of background regions of a small boolean ink array that do not touch its border."""
    h, w = sub.shape
    seen = sub.copy()
    cnt = area = 0
    for r0 in range(h):
        for c0 in range(w):
            if seen[r0, c0]:
                continue
            stack, a, border = [(r0, c0)], 0, False
            seen[r0, c0] = True
            while stack:
                r, c = stack.pop()
                a += 1
                if r == 0 or c == 0 or r == h - 1 or c == w - 1:
                    border = True
                for rr, cc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                    if 0 <= rr < h and 0 <= cc < w and not seen[rr, cc]:
                        seen[rr, cc] = True
                        stack.append((rr, cc))
            if not border and a >= 3:
                cnt += 1
                area += a
    return cnt, area


def _hole_list(sub):
    """[(area, cy, cx)] of the enclosed background regions (>= 3 px) of a small boolean ink array."""
    h, w = sub.shape
    seen = sub.copy()
    out = []
    for r0 in range(h):
        for c0 in range(w):
            if seen[r0, c0]:
                continue
            stack, pts, border = [(r0, c0)], [], False
            seen[r0, c0] = True
            while stack:
                r, c = stack.pop()
                pts.append((r, c))
                if r == 0 or c == 0 or r == h - 1 or c == w - 1:
                    border = True
                for rr, cc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                    if 0 <= rr < h and 0 <= cc < w and not seen[rr, cc]:
                        seen[rr, cc] = True
                        stack.append((rr, cc))
            if not border and len(pts) >= 3:
                out.append((len(pts), sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)))
    return out


def anchor(L, a, b):
    """The slot's main stem column: the strongest (smoothed) ink column of the box +-3 px over the tall zone."""
    ink, H, xt, bs = L["ink"], L["H"], L["xtop"], L["base"]
    hh, ww = ink.shape
    y0, y1 = max(0, xt - int(0.6 * H)), min(hh, bs + int(0.5 * H))
    lo, hi = max(0, a - 3), min(ww, b + 3)
    if hi - lo < 3:
        return (a + b) // 2
    col = ink[y0:y1, lo:hi].sum(0).astype(float)
    return lo + int(np.convolve(col, np.ones(3) / 3, mode="same").argmax())


def measure(L, st, broken=None):
    """Measured features at stem column st: stem_top / stem_bot (x-heights above the x-line / below the baseline),
    bowls (holes beside the stem), bar (longest ink run about the x-line, x-heights)."""
    ink, H, xt, bs = L["ink"], L["H"], L["xtop"], L["base"]
    hh, ww = ink.shape
    bt = bb = 0
    mid = (xt + bs) // 2
    for x in range(max(0, st - 2), min(ww, st + 3)):
        col = ink[:, x]
        r = None
        for s in range(mid - 3, mid + 4):
            if 0 <= s < hh and col[s]:
                r = s
                break
        if r is None:
            continue
        t = r
        while t - 1 >= 0 and (col[t - 1] or (t - 2 >= 0 and col[t - 2])):
            t -= 1
        b = r
        while b + 1 < hh and (col[b + 1] or (b + 2 < hh and col[b + 2])):
            b += 1
        bt, bb = max(bt, xt - t), max(bb, b - (bs - 1))
    wx0, wx1 = max(0, st - int(0.3 * H)), min(ww, st + int(0.95 * H))
    y0h = max(0, xt - 3)
    hl = _hole_list(ink[y0h:min(hh, bs + 3), wx0:wx1])
    holes = len(hl)
    # two STACKED bowls (the insular f): two holes right of the stem, one above the other
    stacked = 0
    for i in range(len(hl)):
        for j in range(i + 1, len(hl)):
            if abs(hl[i][2] - hl[j][2]) <= 0.3 * H and abs(hl[i][1] - hl[j][1]) >= 0.25 * H and min(hl[i][2], hl[j][2]) + wx0 > st:
                stacked = 1
    # bars: ink runs a vertical cut through the bowl zone crosses (ß: top arc, middle bar, bottom arc = 3; p / þ: 2; f: 0-1)
    cnts = []
    for x in range(min(ww - 1, st + int(0.2 * H)), min(ww, st + int(0.6 * H))):
        col = ink[y0h:min(hh, bs + 3), x]
        runs, run = 0, 0
        for v in col:
            if v:
                run += 1
            else:
                runs += run >= 2
                run = 0
        runs += run >= 2
        cnts.append(runs)
    bars = float(np.median(cnts)) if cnts else 0.0
    bars3 = float(np.mean([c >= 3 for c in cnts])) if cnts else 0.0
    best = 0
    for r in range(max(0, xt - 2), min(hh, xt + 4)):
        run = 0
        for x in range(wx0, wx1):
            run = run + 1 if ink[r, x] else 0
            best = max(best, run)
    f = dict(stem_top=bt / H, stem_bot=bb / H, bowls=float(holes), bar=best / H, stacked=float(stacked), bars=bars, bars3=bars3)
    if NO_STEMS or broken == "nostems":
        f["stem_top"] = f["stem_bot"] = 0.0
    return f


def patch(L, st, dx=0):
    """The stem-anchored ink patch (PW x PH, values 0..1): x from st-0.3H to st+0.95H, y from x-line-0.75H to baseline+0.6H."""
    ink, H, xt, bs = L["ink"], L["H"], L["xtop"], L["base"]
    x0, x1 = int(round(st + dx - 0.3 * H)), int(round(st + dx + 0.95 * H))
    y0, y1 = xt - int(0.75 * H), bs + int(0.6 * H)
    hh, ww = ink.shape
    pad = np.zeros((y1 - y0, x1 - x0), dtype=np.uint8)
    sx0, sx1, sy0, sy1 = max(0, x0), min(ww, x1), max(0, y0), min(hh, y1)
    if sx1 > sx0 and sy1 > sy0:
        pad[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = ink[sy0:sy1, sx0:sx1] * 255
    return np.asarray(Image.fromarray(pad).resize((PW, PH), Image.BOX), dtype=np.float32).ravel() / 255.0


def gate(cls, f):
    """Does the measured stem agree with the class? (thresholds frozen in PREREG.md)"""
    if cls in ("ß", "p"):
        return f["stem_top"] <= GATE["low_top"] and f["stem_bot"] >= GATE["low_bot"]
    if cls == "f":
        return f["stem_top"] >= GATE["tall_top"]
    return f["stem_top"] >= GATE["tall_top"] and f["stem_bot"] >= GATE["thorn_bot"]


# ----------------------------------------------------------------------------- model
def load_model(path=None):
    p = path or MODEL
    if not os.path.exists(p):
        raise SystemExit("NO MODEL at %s - run widths/train first (a missing model is never a class)" % p)
    m = json.load(open(p, encoding="utf-8"))
    nz = os.path.splitext(p)[0] + ".npz"
    if os.path.exists(nz):
        z = np.load(nz, allow_pickle=False)
        m["_P"] = z["P"].astype(np.float32) / 255.0
        m["_y"] = z["y"]
        m["_book"] = z["book"]
        m["_P2"] = (m["_P"] ** 2).sum(1)
    lx = os.path.splitext(p)[0] + ".lex.json"
    m["_lex"] = json.load(open(lx, encoding="utf-8")) if os.path.exists(lx) else None
    return m


def save_model(m, path=None):
    with open(path or MODEL, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({k: v for k, v in m.items() if not k.startswith("_")}, fh, ensure_ascii=False, indent=1, sort_keys=True)


def wm_of(model):
    return {k: tuple(v) for k, v in model.get("widths", {}).items()}


def knn(model, Q, exclude_book=None, mask=None):
    """Q = (n, shifts, PW*PH) query patches -> (class index, votes/K, nearest distance) per query."""
    P, y = model["_P"], model["_y"]
    m = np.ones(len(y), dtype=bool) if mask is None else mask.copy()
    if exclude_book is not None:
        m &= model["_book"] != exclude_book
    P, y, P2 = P[m], y[m], model["_P2"][m]
    if len(y) < K:
        raise SystemExit("too few truth patches (%d) for k=%d" % (len(y), K))
    pred, conf, dist = np.zeros(len(Q), dtype=int), np.zeros(len(Q)), np.zeros(len(Q))
    for s in range(0, len(Q), 512):
        q = Q[s:s + 512]
        best = None
        for k in range(q.shape[1]):
            d = (q[:, k] ** 2).sum(1)[:, None] + P2[None, :] - 2.0 * q[:, k] @ P.T
            best = d if best is None else np.minimum(best, d)
        nn = np.argpartition(best, K, axis=1)[:, :K]
        votes = np.zeros((len(q), len(CLASSES)))
        for j in range(K):
            votes[np.arange(len(q)), y[nn[:, j]]] += 1
        pred[s:s + 512] = votes.argmax(1)
        conf[s:s + 512] = votes.max(1) / K
        dist[s:s + 512] = np.sqrt(np.maximum(best.min(1), 0))
    return pred, conf, dist


def decide(model, cls, conf, dist, f):
    """'' when DECIDED, else the abstain reason."""
    if dist > model["dmax"]:
        return "outlier d=%.2f" % dist
    if not gate(cls, f):
        return "features: stem_top %.2f stem_bot %.2f do not fit %s" % (f["stem_top"], f["stem_bot"], cls)
    if cls == "ß":                                  # PREREG R2-3, rule D
        if conf >= 1.0 and (f["stacked"] > 0 or f["bars3"] >= 0.3):
            return ""
        if conf >= 0.8 and f["stacked"] > 0:
            return ""
        return "margin %d/%d" % (round(conf * K), K) if conf < 1.0 else "bowls: two stacked bowls not measured"
    if conf < 1.0:
        return "margin %d/%d" % (round(conf * K), K)
    if cls == "p" and f["stacked"] > 0:
        return "bowls: two stacked bowls measured under a p vote"
    return ""


# ----------------------------------------------------------------------------- witness (letter identity only)
LETTER = {"f": "F", "ß": "F", "þ": "TH", "p": "P"}
FORMS = {"F": ("f", "ß"), "TH": ("þ",), "P": ("p",)}


def _wordchar(ch):
    return ch.isalnum() or unicodedata.combining(ch) != 0


def words_of(text):
    out, cur = [], []
    for ch in text:
        if _wordchar(ch):
            cur.append(ch)
        elif cur:
            out.append("".join(cur)); cur = []
    if cur:
        out.append("".join(cur))
    return out


def build_lexicon():
    """{word: {book: n}} over research/thorlaks_*.md (lower-case file names only), words holding an f-family letter;
    tokens carrying `[?]` are skipped."""
    lex = {}
    files = [f for f in sorted(glob.glob(DATA + "/research/thorlaks_*.md")) if os.path.basename(f) == os.path.basename(f).lower()]
    for f in files:
        book = os.path.basename(f)[len("thorlaks_"):-3]
        for ln in open(f, encoding="utf-8"):
            for tok in ln.split():
                if "[?]" in tok:
                    continue
                for w in words_of(tok.lower()):
                    if any(c in w for c in "fßþp"):
                        d = lex.setdefault(w, {})
                        d[book] = d.get(book, 0) + 1
    return lex, len(files)


def witness(lex, tok, off, cls, exclude_book=None):
    """(flag, counts): flag != '' when the corpus attests the word with ANOTHER letter (never between ß and f)."""
    g = graphemes(tok)
    if off >= len(g) or cls not in LETTER:
        return "", {}
    pre = "".join(g[:off]).lower()
    n = {}
    for L_, forms in FORMS.items():
        tot = 0
        for x in forms:
            v = pre + x + "".join(g[off + 1:]).lower()
            pos, w, k = len(pre), None, 0
            cur_start = None
            for i, ch in enumerate(v + " "):
                if _wordchar(ch):
                    if cur_start is None:
                        cur_start = i
                else:
                    if cur_start is not None and cur_start <= pos < i:
                        w = v[cur_start:i]
                    cur_start = None
            if w:
                tot += sum(c for b, c in lex.get(w, {}).items() if b != exclude_book)
        n[L_] = tot
    me = LETTER[cls]
    oth = max((k for k in n if k != me), key=lambda k: n[k])
    if n[oth] >= 3 and n[oth] >= 10 * n[me]:
        return "witness: word attested with %s x%d, with %s x%d" % (oth, n[oth], me, n[me]), n
    return "", n


# ----------------------------------------------------------------------------- pages / truth
def kit_of(page):
    ki = "%s/_work/_scratch/deu_common/lean_v2p%03d/kit_identity.json" % (DATA, page)
    if not os.path.exists(ki):
        return None
    return json.load(open(ki, encoding="utf-8")).get("kit")


def crop_path(kit, page, line):
    return "%s/research/_prep/%s/p%d/line%02d.png" % (DATA, kit, page, line)


def book_pages(book):
    return [int(re.search(r"_v2p(\d+)\.md$", p).group(1)) for p in sorted(glob.glob("%s/research/_parts/%s_v2p*.md" % (DATA, book)))]


def cmd_gt(a):
    for book in a.books:
        sites, stat = [], dict(pages=0, skipped_pages=[], lines=0, tokens_equal=0, not_in_part=0, disagree_sort=0, both_sort=0)
        for pg in book_pages(book):
            if a.max_page and pg > a.max_page:
                continue
            kit = kit_of(pg)
            if kit is None or not kit.startswith("ot_v2_t"):
                stat["skipped_pages"].append("v2p%03d kit=%s" % (pg, kit)); continue
            A, fa = read_lines("%s/_work/gen_v2p%03d_CROP_READ_CHUNK*.md" % (DATA, pg))
            B, fb = read_lines("%s/_work/gen_v2p%03d_CROP_READB_CHUNK*.md" % (DATA, pg))
            if not A or not B:
                stat["skipped_pages"].append("v2p%03d no reads" % pg); continue
            part = set(open("%s/research/_parts/%s_v2p%03d.md" % (DATA, book, pg), encoding="utf-8").read().split())
            stat["pages"] += 1
            for ln in sorted(set(A) & set(B)):
                ta, tb = A[ln], B[ln]
                if NOTE.search(ta) or NOTE.search(tb) or not os.path.exists(crop_path(kit, pg, ln)):
                    continue
                stat["lines"] += 1
                ua, ka = units_of(ta)
                ub, kb = units_of(tb)
                wa, wb = [t for t, _ in ka], [t for t, _ in kb]
                for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
                    if tag == "replace" and i2 - i1 == j2 - j1:
                        for i, j in zip(range(i1, i2), range(j1, j2)):
                            ga, gb = graphemes(wa[i]), graphemes(wb[j])
                            same = len(ga) == len(gb)
                            if same:                                   # same slot, both name a sort: read reliability
                                for x, y in zip(ga, gb):
                                    if x in CLASSES and y in CLASSES:
                                        stat["both_sort"] += 1
                                        stat["disagree_sort"] += x != y
                            # tier 2: the merged part carries ONE read's token (adjudicated / policy P4), the other differs
                            for me, tok, kk, idx, oth, okk, oidx, tx, ox in (("A", wa[i], ka, i, gb, kb, j, ta, tb), ("B", wb[j], kb, j, ga, ka, i, tb, ta)):
                                if tok in part and (wb[j] if me == "A" else wa[i]) not in part:
                                    for off, cls in class_slots(tok):
                                        sites.append(dict(book=book, page=pg, kit=kit, line=ln, tok=tok, cls=cls, off=off, tier=2, src=me,
                                                          other=(oth[off] if same else None),
                                                          ua=kk[idx][1] + off, ub=(okk[oidx][1] + off if same else None),
                                                          ta=tx, tb=(ox if same else None)))
                    if tag != "equal":
                        continue
                    for i, j in zip(range(i1, i2), range(j1, j2)):
                        sl = class_slots(wa[i])
                        if not sl:
                            continue
                        stat["tokens_equal"] += 1
                        stat["both_sort"] += len(sl)
                        if wa[i] not in part:
                            stat["not_in_part"] += 1; continue
                        for off, cls in sl:
                            sites.append(dict(book=book, page=pg, kit=kit, line=ln, tok=wa[i], cls=cls, off=off, tier=1, src="AB", other=cls,
                                              ua=ka[i][1] + off, ub=kb[j][1] + off, ta=ta, tb=tb))
        out = os.path.join(a.work, "gt_%s.jsonl" % book)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            for s in sites:
                fh.write(json.dumps(s, ensure_ascii=False) + "\n")
        cnt = {t: {c: sum(1 for s in sites if s["cls"] == c and s["tier"] == t) for c in CLASSES} for t in (1, 2)}
        print("GT %s: sites %d tier1 %s tier2 %s | %s -> %s" % (book, len(sites), cnt[1], cnt[2], stat, out))


def load_jsonl(p):
    if not os.path.exists(p):
        raise SystemExit("MISSING " + p)
    return [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]


def cmd_widths(a):
    """Learn mu/sd per grapheme from read A rows of the training book: 3 rounds of align -> re-estimate."""
    rows = []
    for pg in book_pages(a.book):
        kit = kit_of(pg)
        if kit is None or not kit.startswith("ot_v2_t"):
            continue
        A, _ = read_lines("%s/_work/gen_v2p%03d_CROP_READ_CHUNK*.md" % (DATA, pg))
        for ln, t in sorted(A.items()):
            p = crop_path(kit, pg, ln)
            if NOTE.search(t) or not os.path.exists(p) or len(t) < 30:
                continue
            rows.append((p, t))
    rows = rows[::max(1, len(rows) // a.max_rows)]
    wm, Hs = {}, []
    for rnd in range(3):
        acc, costs = {}, []
        for p, t in rows:
            try:
                L = load_line(p)
            except ValueError:
                continue
            Hs.append(L["H"])
            u, _ = units_of(t)
            sp, c, _ = align(L, u, wm)
            if sp is not None:
                costs.append((c, u, sp))
        med = float(np.median([c for c, _, _ in costs]))
        for c, u, sp in costs:
            if c > med * 1.3:
                continue
            for x, (s, e) in zip(u, sp):
                if x != " ":
                    acc.setdefault(x, []).append(e - s)
        wm = {}
        for k, v in acc.items():
            if len(v) >= 8:
                m = float(np.median(v))
                wm[k] = (m, max(SDMIN, 1.4826 * float(np.median(np.abs(np.array(v) - m)))))
        print("widths round %d: rows %d aligned %d median cost/unit %.3f keys %d" % (rnd, len(rows), len(costs), med, len(wm)))
    model = json.load(open(a.model, encoding="utf-8")) if os.path.exists(a.model) else {}
    model["widths"] = {k: [round(v[0], 2), round(v[1], 2)] for k, v in wm.items()}
    model["widths_src"] = dict(book=a.book, rows=len(rows), median_H=float(np.median(Hs)))
    save_model(model, a.model)
    print("f-family widths:", {k: model["widths"].get(k) for k in CLASSES}, "median H", np.median(Hs))


def locate(model, kit, page, line, ta, ua, tb=None, ub=None, raw=False):
    """(box, L, lc, why): the slot at unit ua of read A's row (cross-checked against unit ub of read B's row)."""
    wm = wm_of(model)
    p = crop_path(kit, page, line)
    if not os.path.exists(p):
        return None, None, None, "no crop"
    try:
        L = load_line(p)
    except ValueError as e:
        return None, None, None, "crop: %s" % e
    sa, _, uc = align(L, units_of(ta)[0], wm)
    if sa is None:
        return None, L, None, "row not alignable"
    box = sa[ua]
    lc = float(np.mean(uc[max(0, ua - 4):ua + 5]))
    L["_st"], L["_stb"], L["_bb"] = anchor(L, box[0], box[1]), None, None
    if tb is not None:
        sb, _, _ = align(L, units_of(tb)[0], wm)
        if sb is None:
            return None, L, lc, "loc: other read's row not alignable"
        bb = sb[ub]
        L["_stb"], L["_bb"] = anchor(L, bb[0], bb[1]), bb
    why = loc_reason(lc, box, L["_st"], L["_bb"], L["_stb"])
    if why and not raw:
        return None, L, lc, why
    return box, L, lc, why or "ok"


def loc_reason(lc, box, st, bb, stb):
    """'' when the slot is located well enough to measure, else the abstain reason."""
    if bb is not None:
        if LOC_RULE == "box":
            inter = min(box[1], bb[1]) - max(box[0], bb[0])
            if inter < 0.6 * max(box[1] - box[0], bb[1] - bb[0], 1):
                return "loc: boxes %d-%d vs %d-%d" % (box[0], box[1], bb[0], bb[1])
        elif abs(st - stb) > ST_TOL:
            return "loc: stems %d vs %d" % (st, stb)
    if lc > LC_MAX:
        return "lc %.1f > %.1f" % (lc, LC_MAX)
    return ""


def cmd_features(a):
    model = load_model(a.model)
    for book in a.books:
        sites = load_jsonl(os.path.join(a.work, "gt_%s.jsonl" % book))
        out = os.path.join(a.work, "feat_%s.jsonl" % book)
        n_ok, P = 0, []
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            for s in sites:
                box, L, lc, why = locate(model, s["kit"], s["page"], s["line"], s["ta"], s["ua"], s["tb"], s["ub"], raw=True)
                r = {k: s[k] for k in ("book", "page", "kit", "line", "tok", "cls", "off", "ua", "ub", "tier", "src", "other")}
                r["why"], r["lc"] = why, (round(lc, 3) if lc is not None else None)
                if box is not None:
                    st = L["_st"]
                    r["box"], r["st"], r["f"], r["pi"] = [int(box[0]), int(box[1])], int(st), measure(L, st), n_ok
                    r["stb"] = int(L["_stb"]) if L["_stb"] is not None else None
                    r["bb"] = [int(L["_bb"][0]), int(L["_bb"][1])] if L["_bb"] is not None else None
                    P.append([patch(L, st, dx) for dx in SHIFTS])
                    n_ok += 1
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        np.savez_compressed(os.path.join(a.work, "patch_%s.npz" % book), P=(np.array(P) * 255).astype(np.uint8))
        print("FEATURES %s: sites %d located %d (%.1f %%) -> %s" % (book, len(sites), n_ok, 100.0 * n_ok / max(1, len(sites)), out))


def load_book(work, book):
    """(all rows, located rows, their patches (n, shifts, d) as float)."""
    allr = load_jsonl(os.path.join(work, "feat_%s.jsonl" % book))
    ov = load_overlay(work)
    for r in allr:
        r["cls_raw"] = r["cls"]
        k = (r["page"], r["line"], r["tok"], r["off"])
        if k in ov and not NO_OVERLAY:
            r["cls"] = ov[k]
            if ov[k] == "?":
                r["tier"] = "x"                    # disputed by the witness: excluded from truth, never scored or used
        if r["tier"] == 2 and r["other"] == r["cls_raw"]:
            r["tier"] = "1b"                       # both reads name this sort at this slot; the tokens differ elsewhere
    P = np.load(os.path.join(work, "patch_%s.npz" % book))["P"].astype(np.float32) / 255.0
    if len(P) != sum(1 for r in allr if "f" in r):
        raise SystemExit("patch/feature count mismatch for %s" % book)
    rows = [r for r in allr if "f" in r and r["tier"] != "x" and loc_reason(r["lc"], r["box"], r["st"], r.get("bb"), r.get("stb")) == ""]
    return allr, rows, P[[r["pi"] for r in rows]]


def load_overlay(work):
    """{(page, line, tok, off): corrected class} from truth_overlay.jsonl (sites settled by a page-render look)."""
    p = os.path.join(work, "truth_overlay.jsonl")
    if not os.path.exists(p):
        return {}
    return {(o["page"], o["line"], o["tok"], o["off"]): o["cls_now"] for o in load_jsonl(p)}


def wilson_lo(k, n, z=1.96):
    if n == 0:
        return 0.0
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def report(rows, dec, title):
    """dec[i] = class index or -1 (abstain). Prints the confusion matrix; returns the stats dict."""
    k = len(CLASSES)
    M = np.zeros((k, k + 1), dtype=int)
    for r, d in zip(rows, dec):
        M[CLASSES.index(r["cls"]), d if d >= 0 else k] += 1
    print("%s  (located n=%d)" % (title, len(rows)))
    print("  true\\dec " + " ".join("%6s" % c for c in CLASSES) + " ABSTAIN")
    for i, c in enumerate(CLASSES):
        print("  %7s  " % c + " ".join("%6d" % v for v in M[i, :k]) + " %7d" % M[i, k])
    st = {}
    for j, c in enumerate(CLASSES):
        d, ok, tot = int(M[:, j].sum()), int(M[j, j]), int(M[j].sum())
        st[c] = dict(decided_as=d, correct=ok, precision=(ok / d if d else None), wilson_lo=wilson_lo(ok, d), n_true=tot, abstain=int(M[j, k]))
        print("  %s: precision %s (%d/%d, Wilson95 lo %.4f) | true n %d: decided right %.1f %%, abstain %.1f %%" % (
            c, "%.4f" % (ok / d) if d else "n/a", ok, d, wilson_lo(ok, d), tot, 100.0 * ok / tot if tot else 0, 100.0 * M[j, k] / tot if tot else 0))
    neg = int(M[1:, :k].sum())
    fp = int(M[1:, 0].sum())
    print("  f/þ/p truth decided as ß: %d of %d decided (%.3f %%)" % (fp, neg, 100.0 * fp / max(1, neg)))
    st["_fp_ss"], st["_neg_decided"], st["_M"] = fp, neg, M.tolist()
    return st


def cmd_train(a):
    """Freeze the neighbour set (all located truth sites of the books), dmax and the selftest controls."""
    model = load_model(a.model)
    Ps, ys, bs, n = [], [], [], {}
    ctl = []
    for bi, book in enumerate(a.books):
        allr, rows, P = load_book(a.work, book)
        ov = load_overlay(a.work)
        Ps.append(P[:, SHIFTS.index(0)])
        ys += [CLASSES.index(r["cls"]) for r in rows]
        bs += [bi] * len(rows)
        n[book] = {c: sum(1 for r in rows if r["cls"] == c) for c in CLASSES}
        gt = load_jsonl(os.path.join(a.work, "gt_%s.jsonl" % book))
        for c in ("ß", "f", "þ"):                     # controls: tier-1 truth, evenly spread, frozen with their row texts
            t1 = [dict(s, cls=ov.get((s["page"], s["line"], s["tok"], s["off"]), s["cls"])) for s in gt if s["tier"] == 1]
            t1 = [s for s in t1 if s["cls"] == c]
            want = a.per_class if c != "ß" else 10 ** 6
            for s in t1[::max(1, len(t1) // want)][:want]:
                ctl.append(dict(kit=s["kit"], page=s["page"], line=s["line"], ta=s["ta"], ua=s["ua"], tb=s["tb"], ub=s["ub"],
                                cls=c, tok=s["tok"], off=s["off"], book=bi))
    P = np.vstack(Ps)
    y = np.array(ys, dtype=np.int8)
    b = np.array(bs, dtype=np.int8)
    np.savez_compressed(os.path.splitext(a.model)[0] + ".npz", P=(P * 255).astype(np.uint8), y=y, book=b)
    # dmax: 99th percentile of each truth patch's nearest OTHER patch
    P2 = (P ** 2).sum(1)
    nd = np.zeros(len(P))
    for s in range(0, len(P), 512):
        d = P2[s:s + 512, None] + P2[None, :] - 2.0 * P[s:s + 512] @ P.T
        d[np.arange(d.shape[0]), np.arange(s, s + d.shape[0])] = np.inf
        nd[s:s + 512] = np.sqrt(np.maximum(d.min(1), 0))
    lex, nfiles = build_lexicon()
    with open(os.path.splitext(a.model)[0] + ".lex.json", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(lex, fh, ensure_ascii=False, sort_keys=True)
    print("witness lexicon: %d corpus files, %d f-family word forms" % (nfiles, len(lex)))
    for k in ("clf", "tau", "train"):
        model.pop(k, None)
    model.update(dmax=float(np.percentile(nd, 99)), books=a.books, n_patches=n, controls=ctl,
                 params=dict(K=K, PW=PW, PH=PH, shifts=list(SHIFTS), lc_max=LC_MAX, gate=GATE))
    save_model(model, a.model)
    print("TRAIN: neighbours %d %s dmax %.3f; controls %s -> %s (+.npz)" % (
        len(P), n, model["dmax"], {c: sum(1 for x in ctl if x["cls"] == c) for c in ("ß", "f", "þ")}, a.model))


def cmd_eval(a):
    """Leave-one-book-out: every site is classified with its own book's patches removed."""
    model = load_model(a.model)
    res, pool = {}, {1: ([], []), "1b": ([], []), 2: ([], [])}
    print("truth: %s" % ("ROUND-1 truth, overlay OFF [HEXAPLA_SORTCLF_NO_OVERLAY=1]" if NO_OVERLAY else "overlay ON (%d rows of truth_overlay.jsonl)" % len(load_overlay(a.work))))
    for bi, book in enumerate(model["books"]):
        allr, rows, P = load_book(a.work, book)
        pred, conf, dist = knn(model, P, exclude_book=bi)
        dec = np.array([p if decide(model, CLASSES[p], c, d, r["f"]) == "" else -1 for p, c, d, r in zip(pred, conf, dist, rows)])
        nw = 0
        for i, r in enumerate(rows):
            if dec[i] >= 0 and witness(model["_lex"], r["tok"], r["off"], CLASSES[dec[i]], exclude_book=book)[0]:
                wrong = CLASSES[dec[i]] != r["cls"]
                print("    WITNESS-ABSTAIN v2p%03d line%02d «%s» off %d tool %s truth %s (%s)" % (
                    r["page"], r["line"], r["tok"], r["off"], CLASSES[dec[i]], r["cls"], "tool was wrong" if wrong else "tool was right"))
                dec[i] = -1
                nw += 1
        na = sum(1 for r in allr if r["tier"] != "x") - len(rows)
        print("\nHELD-OUT BOOK %s (neighbours from %s): truth sites %d, located %d, loc/lc-abstain %d (%.1f %%)" % (
            book, "+".join(x for x in model["books"] if x != book), len(allr), len(rows), na, 100.0 * na / max(1, len(allr))))
        res[book] = {}
        for tier in (1, "1b", 2):
            ix = [i for i, r in enumerate(rows) if r["tier"] == tier]
            rr, dd = [rows[i] for i in ix], dec[ix]
            res[book]["tier%s" % tier] = report(rr, dd, "  %s tier %s" % (book, tier))
            res[book]["tier%s" % tier]["_all_sites"] = {c: sum(1 for r in allr if r["tier"] == tier and r["cls"] == c) for c in CLASSES}
            pool[tier][0].extend(rr); pool[tier][1].extend(dd.tolist())
            if a.errors:
                for i in ix:
                    if dec[i] >= 0 and CLASSES[dec[i]] != rows[i]["cls"]:
                        r = rows[i]
                        print("    ERR v2p%03d line%02d «%s» off %d true %s (other read %s) -> %s %d/5 d=%.2f stem %.2f/%.2f stacked %d box %s" % (
                            r["page"], r["line"], r["tok"], r["off"], r["cls"], r["other"], CLASSES[dec[i]], round(conf[i] * K), dist[i],
                            r["f"]["stem_top"], r["f"]["stem_bot"], r["f"]["stacked"], r["box"]))
    print("")
    for tier in (1, "1b", 2):
        res["POOLED_tier%s" % tier] = report(pool[tier][0], np.array(pool[tier][1]), "POOLED leave-one-book-out, tier %s" % tier)
    res["POOLED_tier1+1b"] = report(pool[1][0] + pool["1b"][0], np.array(pool[1][1] + pool["1b"][1]), "POOLED leave-one-book-out, tier 1 + 1b (secondary)")
    if a.json:
        json.dump(res, open(a.json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


_ctl_cache = {}


def run_controls(model, broken=None):
    """(ok, lines). Known-ß must come out ß; known-f / known-þ must NOT come out ß; recall floors both ways."""
    rng = np.random.RandomState(20261208)
    n, as_b, right, dec = ({c: 0 for c in CLASSES} for _ in range(4))
    for k, s in enumerate(model["controls"]):
        n[s["cls"]] += 1
        if k not in _ctl_cache:
            _ctl_cache[k] = locate(model, s["kit"], s["page"], s["line"], s["ta"], s["ua"], s["tb"], s["ub"])
        box, L, lc, why = _ctl_cache[k]
        if box is None:
            continue
        st = anchor(L, box[0], box[1])
        Q = np.array([[patch(L, st, dx) for dx in SHIFTS]])
        if broken == "shuffle":
            Q = Q[:, :, rng.permutation(Q.shape[2])]
        p, c, d = knn(model, Q, exclude_book=s["book"])
        cls = CLASSES[int(p[0])]
        if decide(model, cls, c[0], d[0], measure(L, st, broken)) != "":
            continue
        if witness(model["_lex"], s["tok"], s.get("off", 0), cls, exclude_book=model["books"][s["book"]])[0]:
            continue
        dec[s["cls"]] += 1
        as_b[s["cls"]] += cls == "ß"
        right[s["cls"]] += cls == s["cls"]
    if min(n["ß"], n["f"], n["þ"]) < 20:
        return False, ["  CONTROL CANNOT RUN: control set too small %s" % n]
    c1 = bool(dec["ß"]) and right["ß"] / dec["ß"] >= 0.97 and right["ß"] / n["ß"] >= 0.30
    lines, ok = ["  known-ß: %d sites, decided %d, came out ß %d -> %s (need >= 97 %% of decided and >= 30 %% of all)" % (
        n["ß"], dec["ß"], right["ß"], "PASS" if c1 else "FAIL")], c1
    for c in ("f", "þ"):
        c2 = as_b[c] <= 0.01 * n[c] and right[c] / n[c] >= 0.30
        lines.append("  known-%s: %d sites, decided %d, came out ß %d, came out %s %d -> %s (need ß <= 1 %% and own class >= 30 %% of all; registered 70 %% floor MISSED at 50 %% / 45 %%, substituted by ruling dz92 Q1)" % (
            c, n[c], dec[c], as_b[c], c, right[c], "PASS" if c2 else "FAIL"))
        ok = ok and c2
    return bool(ok), lines


def cmd_selftest(a):
    model = load_model(a.model)
    if "controls" not in model or "_P" not in model:
        print("SELFTEST CANNOT RUN: model has no controls / patches")
        return 1
    rc = 0
    ok, lines = run_controls(model)
    print("controls, instrument as run%s (own book's patches removed):" % (" [HEXAPLA_SORTCLF_NO_STEMS=1]" if NO_STEMS else ""))
    print("\n".join(lines))
    if not ok:
        print("FAIL: the instrument fails its controls")
        rc = 1
    for br in ("nostems", "shuffle"):
        ok2, lines2 = run_controls(model, br)
        print("controls, deliberately broken variant «%s» (must FAIL):" % br)
        print("\n".join(lines2))
        if ok2:
            print("FAIL: broken variant «%s» PASSED - the control cannot fire" % br)
            rc = 1
    def wit_ctl(lex):
        return bool(witness(lex, "epter", 1, "ß")[0]) and not witness(lex, "fyrer", 0, "ß")[0]
    w1, w2 = wit_ctl(model["_lex"] or {}), wit_ctl({})
    print("witness control: «epter» decided ß flagged AND «fyrer» decided ß not flagged -> %s; with an empty lexicon -> %s (must FAIL)" % (
        "PASS" if w1 else "FAIL", "PASS" if w2 else "FAIL"))
    if not w1 or w2:
        rc = 1
    print("thorlaks_sort_classifier selftest rc %d" % rc)
    return rc


def cmd_page(a):
    model = load_model(a.model)
    A, fa = read_lines(a.read_a)
    B, fb = read_lines(a.read_b) if a.read_b else ({}, [])
    if not A:
        raise SystemExit("NO read A rows from %s" % a.read_a)
    sha = hashlib.sha256(open(a.model, "rb").read() + open(os.path.splitext(a.model)[0] + ".npz", "rb").read()).hexdigest()[:12]
    out = ["# thorlaks_sort_classifier - v2p%03d, kit %s (model %s, neighbours %d, k=%d, rule PREREG R2-3, dmax %.2f)" % (
        a.page, a.kit, sha, len(model["_y"]), K, model["dmax"]), "",
        "read A files %d, read B files %d. A site = an f-family glyph (ß f þ p) or `[?]` in either read's token; tokens paired by diff." % (len(fa), len(fb)),
        "`slot` = read A's glyph / read B's glyph at that position. margin = neighbours agreeing / nearest distance. Nothing here is applied.",
        "", "| row | token A | token B | slot | tool | margin | stem_top | stem_bot | bowls | stacked | decision |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    HED = set(CLASSES) | {"[?]"}
    tally, rows_json = {}, []
    for ln in sorted(A):
        ta, tb = A[ln], B.get(ln)
        if NOTE.search(ta) or (tb is not None and NOTE.search(tb)):
            continue
        ua, ka = units_of(ta)
        pairs, kb = [], []
        if tb is not None:
            ub, kb = units_of(tb)
            wa, wb = [t for t, _ in ka], [t for t, _ in kb]
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
                if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                    pairs += list(zip(range(i1, i2), range(j1, j2)))
                elif tag in ("replace", "delete"):
                    pairs += [(i, None) for i in range(i1, i2)]
        else:
            pairs = [(i, None) for i in range(len(ka))]
        for i, j in pairs:
            ga = graphemes(ka[i][0])
            gb = graphemes(kb[j][0]) if j is not None else None
            same = gb is not None and len(ga) == len(gb)
            for off, g in enumerate(ga):
                gB = gb[off] if same else None
                if g not in HED and gB not in HED:
                    continue
                if same:
                    box, L, lc, why = locate(model, a.kit, a.page, ln, ta, ka[i][1] + off, tb, kb[j][1] + off)
                else:
                    box, L, lc, why = locate(model, a.kit, a.page, ln, ta, ka[i][1] + off)
                slot = "%s/%s" % (g, gB if gB is not None else "-")
                cls, mg, f = "-", "-", None
                if box is None:
                    dec = "ABSTAIN (%s)" % why
                else:
                    st = anchor(L, box[0], box[1])
                    f = measure(L, st)
                    p, c, d = knn(model, np.array([[patch(L, st, dx) for dx in SHIFTS]]))
                    cls, mg = CLASSES[int(p[0])], "%d/%d d=%.2f" % (round(c[0] * K), K, d[0])
                    why2 = decide(model, cls, c[0], d[0], f)
                    if not why2:
                        tokw = ka[i][0] if (g in CLASSES or not same) else kb[j][0]   # the read that names a sort, else read A
                        why2 = witness(model["_lex"], tokw, off, cls)[0]
                        if why2:
                            why2 = "FLAG " + why2
                    named = set(x for x in (g, gB) if x in CLASSES)
                    other = [x for x in (g, gB) if x is not None and x not in HED]
                    if why2:
                        dec = "ABSTAIN (%s)" % why2
                    elif other:
                        dec = "NO CLASS (a read names «%s», not an f-family sort; tool sees %s-like)" % (other[0], cls)
                    elif not named:
                        dec = "TOOL-ONLY %s (both reads hedge)" % cls
                    elif named == {cls}:
                        dec = "CONFIRMS %s (%s)" % (cls, "both reads" if g == gB else "the one read that names it")
                    else:
                        dec = "CONFLICT (tool %s vs read %s)" % (cls, "/".join(sorted(named)))
                key = dec.split(" (")[0]
                tally[(slot, key)] = tally.get((slot, key), 0) + 1
                out.append("| line%02d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    ln, ka[i][0], kb[j][0] if j is not None else "-", slot, cls, mg,
                    "%.2f" % f["stem_top"] if f else "-", "%.2f" % f["stem_bot"] if f else "-", "%d" % f["bowls"] if f else "-",
                    "%d" % f["stacked"] if f else "-", dec))
                rows_json.append(dict(page=a.page, kit=a.kit, line=ln, tok=ka[i][0], tokB=kb[j][0] if j is not None else None, slot=slot,
                                      cls=cls, margin=mg, box=list(map(int, box)) if box else None, f=f, decision=dec))
    out += ["", "## Tally (slot A/B -> decision)", ""]
    tl = ["- %s -> %s: %d" % (slot, key, v) for (slot, key), v in sorted(tally.items())]
    out += tl
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(out) + "\n")
        with open(os.path.splitext(a.out)[0] + ".jsonl", "w", encoding="utf-8", newline="\n") as fh:
            for r in rows_json:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("\n".join(tl))
    print("sites %d -> %s" % (len(rows_json), a.out))


def cmd_debug(a):
    """A composite PNG of located slots (one sanity look): rows of a feature / page jsonl file, boxes drawn."""
    from PIL import ImageDraw
    rows = [r for r in load_jsonl(a.feat) if r.get("box")]
    if a.cls:
        rows = [r for r in rows if r["cls"] == a.cls]
    if a.grep:
        rows = [r for r in rows if a.grep in r.get("slot", "") + " " + r.get("decision", "")]
    rows = rows[::max(1, len(rows) // a.n)][:a.n]
    tiles = []
    for r in rows:
        im = Image.open(crop_path(r["kit"], r["page"], r["line"])).convert("RGB")
        L = load_line(crop_path(r["kit"], r["page"], r["line"]))
        x0, x1 = r["box"]
        c0, c1 = max(0, x0 - 110), min(im.size[0], x1 + 110)
        d = ImageDraw.Draw(im)
        d.rectangle([x0, 1, x1 - 1, im.size[1] - 2], outline=(255, 0, 0))
        d.line([c0, L["xtop"], c1, L["xtop"]], fill=(0, 160, 255))
        d.line([c0, L["base"], c1, L["base"]], fill=(0, 160, 255))
        tiles.append(im.crop((c0, 0, c1, im.size[1])).resize(((c1 - c0) * 2, im.size[1] * 2)))
    cols = a.cols
    W = max(t.size[0] for t in tiles)
    Hh = max(t.size[1] for t in tiles)
    sheet = Image.new("RGB", (cols * (W + 6), ((len(tiles) + cols - 1) // cols) * (Hh + 6)), (255, 255, 255))
    for k, t in enumerate(tiles):
        sheet.paste(t, ((k % cols) * (W + 6), (k // cols) * (Hh + 6)))
    sheet.save(a.out)
    print("debug sheet %s: %d tiles: %s" % (a.out, len(tiles), " ".join("%s@p%d.%d" % (r["tok"], r["page"], r["line"]) for r in rows)))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--work", default=WORK)
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("gt"); s.add_argument("--books", nargs="+", required=True); s.add_argument("--max-page", type=int, default=0)
    s = sub.add_parser("widths"); s.add_argument("--book", required=True); s.add_argument("--max-rows", type=int, default=500)
    s = sub.add_parser("features"); s.add_argument("--books", nargs="+", required=True)
    s = sub.add_parser("train"); s.add_argument("--books", nargs="+", required=True); s.add_argument("--per-class", type=int, default=30)
    s = sub.add_parser("eval"); s.add_argument("--errors", action="store_true"); s.add_argument("--json")
    s = sub.add_parser("page"); s.add_argument("--page", type=int, required=True); s.add_argument("--kit", required=True)
    s.add_argument("--read-a", required=True); s.add_argument("--read-b"); s.add_argument("--out")
    s = sub.add_parser("debug"); s.add_argument("--feat", required=True); s.add_argument("--cls"); s.add_argument("--grep"); s.add_argument("--n", type=int, default=24)
    s.add_argument("--cols", type=int, default=4); s.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.selftest:
        sys.exit(cmd_selftest(a))
    if not a.cmd:
        ap.print_help(); sys.exit(2)
    {"gt": cmd_gt, "widths": cmd_widths, "features": cmd_features, "train": cmd_train, "eval": cmd_eval,
     "page": cmd_page, "debug": cmd_debug}[a.cmd](a)


if __name__ == "__main__":
    main()
