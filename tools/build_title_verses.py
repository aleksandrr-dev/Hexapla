#!/usr/bin/env python3
"""Chapters whose verse 1 is ONLY a title while a woodcut opens verse 2.

There the reader sets no big letter on verse 1 (owner, 2026-12-27): the
picture on verse 2 is the chapter's opening letter, as in the print, and two
big letters would stand one above the other.

A candidate is a chapter with a woodcut at the start of verse 2 and none on
verse 1 (woodcuts.json). Its verse 1 is only a title when
  - it is a psalm and versemap.json puts verse 1 and verse 2 both on the KJV's
    verse 1 (the KJV does not count the title), or
  - it is in TITLE below: read by hand, the map does not show it.
A title that fills verses 1 AND 2 with the woodcut on verse 3 (Luther Psalm 51)
counts by the same map rule, verses 1-3 all on the KJV's verse 1.
Every other candidate must be in TEXT, read by hand too. A candidate in
neither list is an error, never a guess.

    python -X utf8 tools/build_title_verses.py             # dry run
    python -X utf8 tools/build_title_verses.py --apply     # write title_verses.json
    python -X utf8 tools/build_title_verses.py --selftest

Output: app/src/main/assets/title_verses.json {id: {"<book>": [chapter, ...]}}
(book 0-based, chapter 1-based). The web reads the same file (build_web_data.py).
"""
import io
import json
import os
import sys

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main", "assets")
TEXTS = {"kxii": "sv_karlxii", "lut": "de_luther", "rv": "es_rv", "thl": "is_thorlaks"}
PSALMS = 18
OUT = "title_verses.json"

# (set, book, chapter): opening words of verse 1, so a changed text is noticed
TITLE = {
    ("lut", 18, 90): "Ein Gebet Moses",        # KJV 90:1-2 is Luther's verse 2, the map has them alike
    ("lut", 21, 1): "Das Hohelied Salomos",
}
TEXT = {
    ("kxii", 10, 6): "Uti fjerde hundrade", ("kxii", 17, 16): "Job svarade", ("kxii", 18, 104): "Lofva Herran",
    ("kxii", 21, 6): "Hvart", ("kxii", 79, 1): "MEn the gingo",
    ("lut", 0, 50): "Da fiel Joseph", ("lut", 1, 6): "Der HErr sprach", ("lut", 3, 22): "Danach zogen",
    ("lut", 3, 30): "Und Mose sagte", ("lut", 4, 13): "Alles, was ich", ("lut", 6, 5): "Da sang Debora",
    ("lut", 8, 24): "Und David zog", ("lut", 9, 19): "Da ward der König", ("lut", 11, 12): "Und Joas war",
    ("lut", 12, 22): "Und David sprach", ("lut", 12, 23): "Also machte David", ("lut", 15, 10): "Und in diesem",
    ("lut", 21, 7): "Kehre wieder", ("lut", 22, 4): "daß sieben Weiber", ("lut", 27, 14): "Samaria wird",
    ("lut", 31, 2): "Aber der HErr", ("lut", 33, 2): "Siehe, auf den", ("lut", 40, 9): "Und er sprach",
    ("lut", 50, 4): "Ihr Herren", ("lut", 69, 16): "DA sang Judith", ("lut", 70, 8): "Sie reicht",
    ("lut", 70, 12): "vnd dein", ("lut", 71, 6): "Las dich nicht",
    ("rv", 70, 6): "Mejor es la Sabiduria",
    ("thl", 0, 50): "Þa ßiell Joseph", ("thl", 1, 6): "Þa sagde", ("thl", 3, 22): "Epter þetta",
    ("thl", 40, 6): "Hann gieck", ("thl", 50, 4): "Þier Drottnar",
}


def to_kjv(vm, sid, book, c, v):
    """VerseMap.toKjv."""
    for r in vm.get(sid, {}).get(str(book), []):
        if r[3] == c and r[4] <= v <= r[5]:
            return (r[0], r[1] + v - r[4]) if r[2] - r[1] == r[5] - r[4] else (r[0], r[1])
    return c, v


def candidates(cuts):
    for sid, books in sorted(cuts.items()):
        for book, entries in sorted(books.items(), key=lambda kv: int(kv[0])):
            opened = {tuple(e.split(":")[:2]) for e in entries}
            for e in entries:
                c, v = e.split(":")[:2]
                if v == "2" and e.count(":") == 1 and (c, "1") not in opened:
                    yield sid, int(book), int(c)


def long_titles(cuts, vm):
    """Psalms with the first woodcut on verse 3, verses 1-3 all on the KJV's verse 1."""
    for sid, books in sorted(cuts.items()):
        entries = [e.split(":") for e in books.get(str(PSALMS), [])]
        for c in sorted({int(e[0]) for e in entries if e[1:] == ["3"]}):
            if any(int(e[0]) == c and e[1] in "12" for e in entries):
                continue
            at = [to_kjv(vm, sid, PSALMS, c, v) for v in (1, 2, 3)]
            if at[0][1] == 1 and at[0] == at[1] == at[2]:
                yield sid, PSALMS, c


def build(cuts, vm, verse1):
    """(index, problems)"""
    out, bad, seen = {}, [], set()
    for key in candidates(cuts):
        sid, book, c = key
        seen.add(key)
        words = verse1(sid, book, c)
        at = to_kjv(vm, sid, book, c, 1)
        by_map = book == PSALMS and at[1] == 1 and at == to_kjv(vm, sid, book, c, 2)
        listed = TITLE.get(key) or TEXT.get(key)
        if listed and not words.startswith(listed):
            bad.append("%s: verse 1 now reads %r, the list says %r" % (key, words[:40], listed))
        elif by_map and key in TEXT:
            bad.append("%s: the map says title, the list says text" % (key,))
        elif by_map or key in TITLE:
            out.setdefault(sid, {}).setdefault(str(book), []).append(c)
        elif key not in TEXT:
            bad.append("%s: not judged: %r" % (key, words[:80]))
    bad += ["%s: judged, but no longer a candidate" % (k,) for k in sorted((set(TITLE) | set(TEXT)) - seen)]
    for sid, book, c in long_titles(cuts, vm):
        out.setdefault(sid, {}).setdefault(str(book), []).append(c)
    for books in out.values():
        for k in books:
            books[k].sort()
    return out, bad


def load():
    def js(name):
        with io.open(os.path.join(ASSETS, name), encoding="utf-8") as fh:
            return json.load(fh)
    texts = {sid: js("bibles/%s.json" % f) for sid, f in TEXTS.items()}
    return js("woodcuts.json"), js("versemap.json"), lambda s, b, c: texts[s][b]["chapters"][c - 1][0]


def selftest(cuts, vm, verse1):
    out, bad = build(cuts, vm, verse1)
    ok = not bad and 21 in out["lut"]["18"] and 104 not in out["kxii"]["18"]
    print("real data:", "PASS" if ok else "FAIL")
    more = json.loads(json.dumps(cuts))
    more["lut"]["0"] = [e for e in more["lut"]["0"] if e != "3:1"] + ["3:2"]
    controls = (
        ("unjudged candidate", build(more, vm, verse1)[1]),
        ("empty verse map", build(cuts, {}, verse1)[1]),
        ("changed verse 1", build(cuts, vm, lambda s, b, c: "x" + verse1(s, b, c))[1]),
        ("woodcut gone", build(dict(cuts, rv={}), vm, verse1)[1]),
    )
    for name, found in controls:
        print("control %s: %s (%d)" % (name, "PASS" if found else "FAIL, not noticed", len(found)))
        ok = ok and bool(found)
    return ok


def main():
    data = load()
    if "--selftest" in sys.argv:
        return 0 if selftest(*data) else 1
    out, bad = build(*data)
    for line in bad:
        print("PROBLEM", line)
    print("title-only chapters:", {s: {b: len(c) for b, c in bs.items()} for s, bs in out.items()})
    if bad:
        return 1
    text = json.dumps(out, separators=(",", ":"))
    path = os.path.join(ASSETS, OUT)
    if "--apply" in sys.argv:
        with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("wrote", os.path.normpath(path))
    else:
        print("DRY RUN; the file on disk is", "the same" if os.path.exists(path) and io.open(path, encoding="utf-8").read() == text else "different or missing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
