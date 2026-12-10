# -*- coding: utf-8 -*-
# Verbatim copy (2026-11-06, s13o) of C:/Projects/Hexapla-releases/_work/_scratch/s12l/derive_seeds.py, moved beside thorlaks_page_driver.py; paths unchanged.
"""0 tokens. Per published page (A+B chunks in _work): first printed numeral, chapter breaks
(with the roman numeral the read gives, if any), last verse, running head. Read-only."""
import argparse, sys, re, json, io, contextlib
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, "C:/Projects/Hexapla/tools")
import thorlaks_crop_read_stitch as S
from thorlaks_page_ids import page_id
W = Path("C:/Projects/Hexapla-releases/_work")
ROM = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def roman(s):
    m = re.findall(r"\b([IVXLC]{1,7})\b", s)
    if not m:
        return None
    r = m[-1]; v = 0
    for i, c in enumerate(r):
        n = ROM[c]; v += -n if i + 1 < len(r) and ROM[r[i + 1]] > n else n
    return v


ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("lo", type=int)
ap.add_argument("hi", type=int)
ap.add_argument("out")
ap.add_argument("--volume", type=int, choices=(1, 2), default=1)
args = ap.parse_args()
rows = {}
for p in range(args.lo, args.hi + 1):
    pg = page_id(p, args.volume)
    if not (W / f"gen_{pg}_CROP_READ_CHUNK1.md").exists() or not (W / f"gen_{pg}_CROP_READB_CHUNK1.md").exists():
        continue
    r = {}
    for s in "AB":
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                f, l, ap = S.load_chunks("gen", pg, s)
                t, u = S.numeral_table(ap["NUMERALS"])
                first = min(t)
                fv = t[first][0][0]
                v, fi, ch = S.stitch(l, 0, fv, t)
            head = l.get(0, "")[:70]
            r[s] = dict(fv=fv, fl=first, open=v[0][:2], last=v[-1][:2], n=len(v),
                        brk=[(n, c, roman(x), x[:60]) for n, c, x in ch], head=head, unparsed=len(u))
        except Exception as e:
            r[s] = dict(err=repr(e)[:120])
    rows[pg if args.volume == 2 else p] = r
    a, b = r["A"], r["B"]
    def fmt(x):
        if "err" in x:
            return "ERR " + x["err"]
        return (f"fv{x['fv']}@l{x['fl']:02d} last{x['last']} brk" +
                ",".join(f"l{n}:{c}/{rm}" for n, c, rm, _ in x["brk"]))
    print(f"{pg} A[{fmt(a)}] B[{fmt(b)}] | {a.get('head','')[:50]}")
Path(args.out).write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
