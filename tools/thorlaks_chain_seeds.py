# -*- coding: utf-8 -*-
# Verbatim copy (2026-11-06, s13o) of C:/Projects/Hexapla-releases/_work/_scratch/s12l/chain_seeds.py, moved beside thorlaks_page_driver.py; paths unchanged.
"""0 tokens. Chain seeds.json into per-page (book, chapter, first-verse A/B) from independent
derivations: the printed roman of the page's first heading, the carry from the adjacent previous
page, and the back-carry from the adjacent next page. Verse continuity checked both ways.
Anything that does not agree is HOLD, never guessed."""
import json, sys
import argparse
from pathlib import Path
from thorlaks_page_ids import (BOUNDARY_V2, OPEN_V2, VERIFIED_V2, V2_BOOKS,
                               is_v2, page_id)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("seeds")
ap.add_argument("out", nargs="?")
ap.add_argument("--apply", action="store_true")
ap.add_argument("--volume", type=int, choices=(1, 2), default=1)
args = ap.parse_args()
raw = json.loads(Path(args.seeds).read_text(encoding="utf-8"))
if args.volume == 2:
    if any(not is_v2(k) for k in raw):
        ap.error("volume 2 facts must use v2pNNN keys")
    rows = {int(k[3:]): v for k, v in raw.items()}
else:
    rows = {int(k): v for k, v in raw.items()}
BOOKS = [("Joshua", 206, 228), ("Judges", 229, 252), ("Ruth", 253, 256), ("1 Samuel", 257, 287),
         ("2 Samuel", 288, 312), ("1 Kings", 314, 342),
         ("2 Kings", 345, 371), ("1 Chronicles", 373, 396), ("2 Chronicles", 397, 428),
         ("Ezra", 429, 437), ("Nehemiah", 438, 450), ("Esther", 451, 458), ("Job", 460, 485), ("Psalms", 489, 564),
         ("Proverbs", 567, 590), ("Ecclesiastes", 591, 598), ("Song of Solomon", 599, 602)]  # dz130: END p602 (colophon, both reads; p603 blank)
# Text evidence: campaign pins 1 Kings 314; published heads identify 1 Kings
# 317-342, 2 Kings 345-371, 1 Chronicles 373-376. Unread boundary leaves
# 313/343/344/372 and pages beyond this verified range are HOLD, never guessed.
# 2026-11-24 (revive): 2 Chronicles / Ezra / Nehemiah rows = thorlaks_page_driver.VERIFIED (each
# range ruled by a T-session from both reads' running heads); keep the two tables equal - a page in
# VERIFIED but not here derives book None and the driver HOLDs (fails safe). Witness before install:
# this table re-derived the stitched seeds of p398-439 39/39, HOLDing only the 3 book openings and
# p400/p432 (scratchpad seedwit/witness.py). Book openings stay OPEN = main decides.
BOUNDARY = {313, 314, 343, 344, 372}
OPEN = {229: "Judges", 253: "Ruth", 257: "1 Samuel", 288: "2 Samuel",
        397: "2 Chronicles", 429: "Ezra", 438: "Nehemiah",
        567: "Proverbs", 591: "Ecclesiastes", 599: "Song of Solomon"}


if args.volume == 2:
    BOOKS = [(V2_BOOKS[b], lo, hi) for b, lo, hi in VERIFIED_V2]
    OPEN = {p: V2_BOOKS[b] for p, b in OPEN_V2.items()}
    BOUNDARY = BOUNDARY_V2 - OPEN.keys()


def book(p):
    for b, lo, hi in BOOKS:
        if lo <= p <= hi:
            return b


def opening(x):
    body0 = 1 if x["head"].startswith(("[running head", "[blank")) else 0
    return x["fv"] if x["fl"] <= body0 else x["fv"] - 1


info = {}
for p, r in rows.items():
    A, B = r["A"], r["B"]
    d = dict(why=[], note=[])
    if book(p) == "Psalms":
        d["why"].append("Psalms: use explicit printed seeds pending the numbering ruling")
        info[p] = d
        continue
    if p in BOUNDARY or book(p) is None:
        d["why"].append("unresolved/new-book boundary or outside verified book table")
        info[p] = d
        continue
    if "err" in A or "err" in B:
        d["why"].append("stitch error"); info[p] = d; continue
    if p in OPEN:
        d["why"].append(f"{OPEN[p]} opens on this page: book-boundary page"); info[p] = d; continue
    d.update(fv=A["fv"], fvb=B["fv"], open=opening(A))
    if A["fv"] != B["fv"]:
        if opening(A) == opening(B):
            d["note"].append(f"fv A {A['fv']}@l{A['fl']:02d} / B {B['fv']}@l{B['fl']:02d}: both open v{opening(A)}")
        else:
            d["why"].append(f"first numeral A {A['fv']}@l{A['fl']} vs B {B['fv']}@l{B['fl']}")
    brA = [(n, rm) for n, c, rm, _ in A["brk"]]; brB = [(n, rm) for n, c, rm, _ in B["brk"]]
    if [n for n, _ in brA] != [n for n, _ in brB]:
        d["why"].append(f"break lines A {brA} vs B {brB}")
    d["nb"] = len(brA)
    d["romA"] = brA[0][1] if brA else None; d["romB"] = brB[0][1] if brB else None
    d["lastrel"], d["lastv"] = A["last"]
    if A["last"] != B["last"]:
        d["why"].append(f"last verse A {A['last']} vs B {B['last']}")
    d["endhead"] = d["nb"] > 0 and A["last"][0] < d["nb"]
    # A chapter heading preceding the first numeral opens verse 1 on this
    # page, even if ornament-only crops precede the heading (p323 line03).
    d["starthead"] = bool(A["brk"] and B["brk"] and
        A["brk"][0][0] < A["fl"] and B["brk"][0][0] < B["fl"] and
        A["brk"][0][2] == B["brk"][0][2] and A["brk"][0][2] is not None and
        A["fv"] == B["fv"] == 2 and A["open"][1] == B["open"][1] == 1)
    info[p] = d

# seed candidates
for p, d in info.items():
    if d["why"] and "nb" not in d:
        continue
    c = {}
    if d.get("romA") and d["romA"] == d.get("romB"):
        c["roman"] = d["romA"] - 1
    elif d.get("romA") or d.get("romB"):
        c["roman?"] = {x - 1 for x in (d.get("romA"), d.get("romB")) if x}
    q = info.get(p - 1)
    if q and not q["why"] and "nb" in q and book(p - 1) == book(p):
        c["prev"] = ("prevpage", q)
    n = info.get(p + 1)
    if n and not n["why"] and "nb" in n and book(p + 1) == book(p):
        c["next"] = ("nextpage", n)
    d["cand"] = c

# iterate: fix seeds where roman agrees, then propagate by carry until stable
seed = {p: d["cand"]["roman"] for p, d in info.items() if "cand" in d and "roman" in d["cand"] and not d["why"]}
for _ in range(10):
    for p, d in info.items():
        if "cand" not in d or d["why"] or p in seed:
            continue
        got = set()
        if p - 1 in seed and "prev" in d["cand"]:
            q = info[p - 1]; got.add(seed[p - 1] + q["nb"])
        if p + 1 in seed and "next" in d["cand"]:
            got.add(seed[p + 1] - d["nb"])
        if len(got) == 1:
            s = got.pop()
            r = d["cand"].get("roman?")
            if r is None or s in r:      # a split roman label must contain the carried seed
                seed[p] = s
                if r:
                    d["note"].append(f"heading roman A {d['romA']} / B {d['romB']}: label differs, seed by carry")
            else:
                d["why"].append(f"carry {s} not in roman {r}")
        elif len(got) > 1:
            d["why"].append(f"carry disagrees {got}")

# KJV counts are a continuity guard, never a source for printed text. Used
# only for the new-book-table region; historical p206-287 plans stay unchanged.
KJV = json.loads(Path("C:/Projects/Hexapla/app/src/main/assets/bibles/en_kjv.json").read_text(encoding="utf-8"))
BOOK_INDEX = {"2 Samuel": 9, "1 Kings": 10, "2 Kings": 11,
              "2 Chronicles": 13, "Ezra": 14, "Nehemiah": 15}  # en_kjv.json order, checked 2026-11-24
# 1 Chronicles is deliberately absent: its print chapters do not follow the KJV (driver COORD_BOOKS),
# and this plan's 1 Chronicles seeds run one chapter ahead of what main stitched (p376-396).

if args.volume == 2:
    BOOK_INDEX = {KJV[i]["name"]: i for i in range(22, 39)}
    if list(BOOK_INDEX) != [V2_BOOKS[b] for b, _, _ in VERIFIED_V2[:17]]:
        raise ValueError("KJV Isaiah–Malachi book order does not match the intake")

# continuity with each adjacent seeded page
for p in sorted(seed):
    d = info[p]
    if p - 1 in seed and book(p - 1) == book(p):
        q = info[p - 1]
        end = seed[p - 1] + q["lastrel"]
        if seed[p - 1] + q["nb"] != seed[p]:
            d["why"].append(f"chapter carry {seed[p-1]}+{q['nb']} != {seed[p]}")
        if (args.volume == 2 or p >= 288) and d["starthead"]:
            bi = BOOK_INDEX.get(book(p))
            if bi is None or not (1 <= end <= len(KJV[bi]["chapters"])):
                d["why"].append("cannot verify preceding chapter at opening heading")
            elif q["lastv"] != len(KJV[bi]["chapters"][end - 1]):
                d["why"].append(f"heading follows incomplete chapter {end}:{q['lastv']}")
            # Seed still denotes the chapter BEFORE the page's first heading;
            # the stitcher increments it on the heading. Do not add one here.
            continue
        want = 2 if q["endhead"] else q["lastv"] + 1
        if want not in (d["fv"], d["fvb"]) and not (q["endhead"] and d["open"] == 1):
            d["why"].append(f"continuity: {page_id(p - 1, args.volume)} ended {end}:{q['lastv']}{' +heading' if q['endhead'] else ''}, fv {d['fv']}/{d['fvb']}")

plan = {}
for p in sorted(info):
    d = info[p]
    st = "OK" if p in seed and not d["why"] else "HOLD"
    plan[p] = dict(st=st, book=book(p), ch=seed.get(p), fv=d.get("fv"), fvb=d.get("fvb"),
                   why=d["why"] + ([] if p in seed else ["no seed"]) if st == "HOLD" else [], note=d["note"])
    x = plan[p]
    print(f"{page_id(p, args.volume)} {st:4} {str(x['book']):9} ch {x['ch']} fv {x['fv']}/{x['fvb']} " + "; ".join(x["why"] + x["note"]))  # s15p: book None (p343/p344 boundary) crashed the :9 format
print("OK", sum(x["st"] == "OK" for x in plan.values()), "/", len(plan))
if args.apply:
    if not args.out:
        ap.error("--apply needs an output path")
    with Path(args.out).open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({page_id(k, 2): v for k, v in plan.items()} if args.volume == 2 else plan, indent=0))
else:
    print("DRY RUN: no plan written")
