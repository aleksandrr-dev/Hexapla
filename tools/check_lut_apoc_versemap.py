# -*- coding: utf-8 -*-
"""Check of the Luther apocrypha's verse pairs in versemap.json (lut slots 68-81; tools/align_lut_apoc.py).

    python -X utf8 tools/check_lut_apoc_versemap.py              # check, rc 1 on any problem
    python -X utf8 tools/check_lut_apoc_versemap.py --selftest   # planted wrong tables must all be caught

1. The map holds what tools/lut_apoc_pairs.json holds, for every translation that has the books; "lut" 66+ is
   the KJV table. Runs lie inside both texts, every verse goes there and back, none is lost
   (check_es_apoc_versemap.py, with lut in the place of rv).
2. A second way: Luther -> Reina -> partner, by Reina's own checked tables, must meet the direct pair for at
   least MIN of the verses that have a partner on both ways. The two are computed apart from each other.
"""
import copy
import json
import sys

import check_es_apoc_versemap as C

FILES = dict(C.FILES, rv="es_rv")
MIN = 0.93


def second_way(vm, books, pid):
    n = ok = 0
    for b, runs in vm["pair:lut:" + pid].items():
        one, two = vm["pair:lut:rv"].get(b), vm["pair:rv:" + pid].get(b)
        if one is None or two is None or b == "74":
            continue
        for c, ch in enumerate(books["lut"][int(b)], 1):
            for v in range(1, len(ch) + 1):
                a = set(C.out_of(runs, c, v))
                z = {y for r in C.out_of(one, c, v) for y in C.out_of(two, *r)}
                if a and z:
                    n += 1
                    ok += bool(a & z)
    return ok / n


def check(vm, books, words=True):
    bad = C.problems(vm, books, [], None, "lut", "lut_apoc_pairs.json")
    if {b: r for b, r in vm["lut"].items() if int(b) > 65} != {b: r for b, r in vm.get("pair:lut:kjv", {}).items() if r}:
        bad.append("lut 66+ is not the KJV table")
    if words:
        for p in FILES:
            if p != "rv":
                s = second_way(vm, books, p)
                print("  %-4s meets the way through Reina: %.1f %%" % (p, 100 * s))
                if s < MIN:
                    bad.append("%s: only %.1f %% meet the second way" % (p, 100 * s))
    return bad


def main():
    vm = json.loads((C.A / "versemap.json").read_text(encoding="utf-8"))
    books = {"lut": C.load("de_luther"), **{p: C.load(f) for p, f in FILES.items()}}
    bad = check(vm, books)
    for x in bad[:40]:
        print("  " + x)
    print("%d pair tables, %d problems" % (sum(k.startswith("pair:lut:") for k in vm), len(bad)))
    if bad or "--selftest" not in sys.argv:
        return 1 if bad else 0
    # planted: a table moved by one verse, structure read from the moved table itself; the words must catch it
    missed = 0
    for p in FILES:
        if p == "rv":
            continue
        t = copy.deepcopy(vm)
        for b, ch in ((b, books["lut"][int(b)]) for b in t["pair:lut:" + p]):
            t["pair:lut:" + p][b] = [[r[0], r[1] + 1, r[2] + 1, *r[3:]] for r in t["pair:lut:" + p][b]]
        s = second_way(t, books, p)
        missed += s >= MIN
        u = copy.deepcopy(vm)
        b = max(u["pair:lut:" + p], key=lambda k: len(u["pair:lut:" + p][k]))
        del u["pair:lut:" + p][b][len(u["pair:lut:" + p][b]) // 2]
        missed += not C.problems(u, books, [], None, "lut", "lut_apoc_pairs.json")
    print("selftest: %d planted, %d missed" % (2 * (len(FILES) - 1), missed))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
