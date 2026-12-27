# -*- coding: utf-8 -*-
"""Check of the Spanish Apocrypha's verse pairs in versemap.json (rv slots 66-81; tools/align_es_apoc.py).

    python -X utf8 tools/check_es_apoc_versemap.py              # check, rc 1 on any problem
    python -X utf8 tools/check_es_apoc_versemap.py --selftest   # planted wrong mappings must all be caught
    python -X utf8 tools/check_es_apoc_versemap.py --base REV   # also: every other id = the versemap.json of REV

1. The map holds what tools/es_apoc_pairs.json holds, and "rv" is the KJV table.
2. For every partner, every book: runs lie inside both texts; every verse of rv is taken there and back;
   every verse of the partner has a verse of rv or is listed as having none; a run that shifts verses ends
   where the next begins. A translation with apocrypha and no table fails.
3. The words. kjv and vul: tools/es_apoc_sites.tsv pins, for the first and the last verse of every chapter
   that is not verse for verse alike and for every place where the pairing shifts, splits, joins or leaves a
   verse alone, the place in the partner and the first words on both sides, read against the texts
   2026-12-25. The other partners have no pins: their pairing was scored by content and not read.
"""
import argparse
import copy
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "app/src/main/assets"
SITES = ROOT / "tools/es_apoc_sites.tsv"
FILES = dict(kjv="en_kjv", vul="la_vulgata", wyc="enm_wycliffe", csl="cu_elizabeth", syn="ru_synodal",
             glk="lv_gluck", zoh="hy_zohrab", bak="ka_bakar", kxii="sv_karlxii", kie="tr_kieffer")
NO_APOCRYPHA_CHECK = {"es_rv", "en_kjv_strongs"}


def load(name):
    d = json.loads((A / "bibles" / (name + ".json")).read_text(encoding="utf-8-sig"))
    return [b["chapters"] for b in (d if isinstance(d, list) else d["books"])]


def has(book):
    return any(t.strip() for c in book for t in c)


def out_of(runs, c, v):
    """rv verse -> partner verses, as VerseMap.positions / versemap.ts pairPositions."""
    for r in runs:
        if r[3] == c and r[4] <= v <= r[5]:
            if r[2] - r[1] == r[5] - r[4]:
                return [(r[0], r[1] + v - r[4])]
            return [(r[0], k) for k in range(r[1], r[2] + 1)]
    return [(c, v)]


def into(runs, c, v):
    """partner verse -> rv verses, as fromKjv."""
    hit = [r for r in runs if r[0] == c and r[1] <= v <= r[2]]
    if not hit:
        return [(c, v)]
    out = []
    for r in hit:
        if r[4] <= r[5]:
            out += [(r[3], r[4] + v - r[1])] if r[2] - r[1] == r[5] - r[4] else [(r[3], k) for k in range(r[4], r[5] + 1)]
    return out


def text(book, c, v):
    return book[c - 1][v - 1] if 0 < c <= len(book) and 0 < v <= len(book[c - 1]) else None


def first(t):
    return " ".join((t or "").split()[:4])


def sites(es, xx, runs, b):
    """The places to pin: chapter edges and every change of pairing, in the chapters that are not identical."""
    out = []
    for c, ch in enumerate(es, 1):
        if not has([ch]):
            continue
        at = {v: tuple(out_of(runs, c, v)) for v in range(1, len(ch) + 1)}
        own = [r for r in runs if r[3] == c or r[0] == c]
        if all(at[v] == ((c, v),) for v in at) and not own:
            continue
        for v in at:
            p, n = at.get(v - 1), at.get(v + 1)
            flows = p and len(p) == 1 == len(at[v]) and at[v][0] == (p[0][0], p[0][1] + 1)
            on = n and len(n) == 1 == len(at[v]) and n[0] == (at[v][0][0], at[v][0][1] + 1)
            if not (flows and on) and ch[v - 1].strip():
                out.append((b, c, v, at[v]))
    return out


def line(pid, s, es, xx):
    b, c, v, to = s
    return "\t".join([pid, str(b), "%d:%d" % (c, v), "+".join("%d:%d" % x for x in to) or "-",
                      first(text(es, c, v)), first(text(xx, *to[0])) if to else "-"])


def problems(vm, books, pins, only=None, pv="rv", pairs="es_apoc_pairs.json"):
    """pv: the translation whose pair tables are checked (check_lut_apoc_versemap.py: lut)"""
    bad = []
    rv = books[pv]
    src = json.loads((ROOT / "tools" / pairs).read_text(encoding="utf-8"))
    if set(k for k in vm if k.startswith("pair:" + pv + ":")) != {"pair:" + pv + ":" + p for p in src}:
        bad.append("pair tables in the map are not those of " + pairs)
    if pv == "rv" and vm.get("rv") != {b: r for b, r in vm.get("pair:rv:kjv", {}).items() if r}:
        bad.append("rv is not the KJV table")
    seen = []
    for pid, x in books.items():
        if pid == pv or only and pid != only:
            continue
        table = vm.get("pair:" + pv + ":" + pid)
        for b in range(66, min(len(x), len(rv))):
            if not has(x[b]) or not has(rv[b]):
                if table is not None and str(b) in table:
                    bad.append("%s %d: table for a book one of the two lacks" % (pid, b))
                continue
            if table is None or str(b) not in table:
                bad.append("%s %d: no pair table" % (pid, b))
                continue
            runs = table[str(b)]
            if runs != src.get(pid, {}).get(str(b)):
                bad.append("%s %d: differs from es_apoc_pairs.json" % (pid, b))
            for r in runs:
                a_ok = r[1] >= 1 and text(x[b], r[0], max(r[1], r[2])) is not None
                e_ok = r[4] > r[5] or r[4] >= 1 and text(rv[b], r[3], r[5]) is not None
                if len(r) != 6 or not a_ok or not e_ok or r[2] < r[1] - 1:
                    bad.append("%s %d: run outside the text %s" % (pid, b, r))
            # a verse of rv without partner is hung on the partner of the verse before it (at a chapter's
            # beginning, of the first one that has any); notes and the place of its row go by that
            for r in runs:
                if r[2] < r[1]:
                    prev = [out_of(runs, r[3], v)[-1:] for v in range(r[4] - 1, 0, -1)]
                    nxt = [out_of(runs, r[3], v)[:1] for v in range(r[5] + 1, len(rv[b][r[3] - 1]) + 1)]
                    near = next((y[0] for y in prev + nxt if y), None)
                    if near is None:
                        n = [(c, len(x[b][c - 1])) for c in range(1, r[3] + 1) if c <= len(x[b]) and x[b][c - 1]]
                        near = n[-1] if n else next((c, 1) for c, ch in enumerate(x[b], 1) if ch)
                    if (r[0], r[1]) != near:
                        bad.append("%s %d: verses alone %s hang on the wrong place, not %s" % (pid, b, r, near))
            for c, ch in enumerate(rv[b], 1):
                for v, t in enumerate(ch, 1):
                    to = out_of(runs, c, v)
                    for y in to:
                        if text(x[b], *y) is None:
                            bad.append("%s %d %d:%d -> %s, which is not there" % (pid, b, c, v, y))
                        elif (c, v) not in into(runs, *y):
                            bad.append("%s %d %d:%d -> %s, but not back" % (pid, b, c, v, y))
            for c, ch in enumerate(x[b], 1):
                for v, t in enumerate(ch, 1):
                    if not t.strip():
                        continue
                    back = into(runs, c, v)
                    if not back and not any(r[0] == c and r[1] <= v <= r[2] and r[4] > r[5] for r in runs):
                        bad.append("%s %d: partner verse %d:%d lost" % (pid, b, c, v))
                    for y in back:
                        if text(rv[b], *y) is None:
                            bad.append("%s %d: partner verse %d:%d -> rv %s, which is not there" % (pid, b, c, v, y))
                        elif (c, v) not in out_of(runs, *y):
                            bad.append("%s %d: partner verse %d:%d -> rv %s, but not back" % (pid, b, c, v, y))
            if pv == "rv" and pid in ("kjv", "vul"):
                seen += [line(pid, s, rv[b], x[b]) for s in sites(rv[b], x[b], runs, b)]
    if only is None or only in ("kjv", "vul"):
        want = [p for p in pins if only is None or p.startswith(only + "\t")]
        for k in sorted(set(want) ^ set(seen)):
            bad.append("%s: %s" % ("pinned, not met" if k in want else "not pinned", k))
    return bad


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--base")
    ap.add_argument("--write-sites", action="store_true", help="write the pins from the map, AFTER reading them")
    a = ap.parse_args()
    vm = json.loads((A / "versemap.json").read_text(encoding="utf-8"))
    books = {"rv": load("es_rv"), **{p: load(f) for p, f in FILES.items()}}
    known = set(FILES.values()) | NO_APOCRYPHA_CHECK
    rest = [p.stem for p in sorted((A / "bibles").glob("*.json")) if p.stem not in known]
    if a.write_sites:
        out = [line(p, s, books["rv"][b], books[p][b]) for p in ("kjv", "vul") for b in range(66, 82)
               if str(b) in vm["pair:rv:" + p] for s in sites(books["rv"][b], books[p][b], vm["pair:rv:" + p][str(b)], b)]
        SITES.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
        print("wrote %d sites" % len(out))
    pins = SITES.read_text(encoding="utf-8").splitlines()
    bad = problems(vm, books, pins)
    for name in rest:
        if name == "de_luther" and "pair:lut:rv" in vm:
            continue                    # its own tables: check_lut_apoc_versemap.py
        x = load(name)
        if any(has(b) for b in x[66:]):
            bad.append("%s has apocrypha and no pair table with rv: add it to FILES here and in align_es_apoc.py" % name)
    if a.base:
        rel = (A / "versemap.json").relative_to(ROOT).as_posix()
        old = json.loads(subprocess.run(["git", "-C", str(ROOT), "show", a.base + ":" + rel], capture_output=True, check=True).stdout)
        own = lambda k: k == "rv" or k.startswith("pair:rv:") or k.startswith("pair:lut:")
        d = sorted(k for k in set(old) | set(vm) if not own(k) and old.get(k) != vm.get(k))
        print("other ids: %d, changed against %s: %s" % (sum(not own(k) for k in vm), a.base, d or "none"))
        if d or any(own(k) for k in old) and a.base == "HEAD~0":
            bad += ["changed: " + k for k in d]
    for x in bad[:40]:
        print("  " + x)
    n = sum(len(r) for k, t in vm.items() if k.startswith("pair:rv:") for r in t.values())
    print("%d pair tables, %d runs, %d pinned sites, %d problems" % (sum(k.startswith("pair:rv:") for k in vm), n, len(pins), len(bad)))
    if bad or not a.selftest:
        return 1 if bad else 0

    # planted wrong mappings: each must be caught by the words or by the structure, not by the file compare
    missed = total = 0
    kinds = {}
    for pid in FILES:
        table = vm["pair:rv:" + pid]
        for b, runs in table.items():
            for i, r in enumerate(runs):
                for kind, f in (
                    ("one verse on", lambda q: q.__setitem__(slice(0, 3), [q[0], q[1] + 1, q[2] + 1])),
                    ("one verse back", lambda q: q.__setitem__(slice(0, 3), [q[0], q[1] - 1, q[2] - 1])),
                    ("rv side one on", lambda q: q.__setitem__(slice(4, 6), [q[4] + 1, q[5] + 1])),
                    ("next chapter", lambda q: q.__setitem__(0, q[0] + 1)),
                    ("run lost", None),
                ):
                    if pid not in ("kjv", "vul") and i % 5 or kind == "run lost" and r[0] == r[3] and r[1:3] == r[4:6]:
                        continue            # a run that says «same verses» may be left out: identity is the default
                    if kind == "rv side one on" and r[4] > r[5]:
                        continue            # an omission stays one, whatever verse it names
                    t = copy.deepcopy(table)
                    if f:
                        f(t[b][i])
                    else:
                        del t[b][i]
                    one = {"pair:rv:" + pid: {b: t[b]}}
                    lim = {k: ([[]] * int(b) + [x[int(b)]] + [[]] * (81 - int(b))) for k, x in books.items() if k in ("rv", pid)}
                    p = [q for q in pins if q.startswith("%s\t%s\t" % (pid, b))]
                    got = [m for m in problems(one, lim, p, pid)
                           if "es_apoc_pairs" not in m and not m.startswith("rv is")]
                    total += 1
                    k = kinds.setdefault((kind, "read" if pid in ("kjv", "vul") else "scored"), [0, 0])
                    k[0] += 1
                    if not got:
                        missed += 1
                        k[1] += 1
                        if missed < 15:
                            print("  MISSED", pid, b, kind, r)
    for k, v in sorted(kinds.items()):
        print("  planted «%s» (%s partners): %d, missed %d" % (*k, *v))
    print("selftest: %d planted, %d missed" % (total, missed))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
