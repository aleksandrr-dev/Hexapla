# -*- coding: utf-8 -*-
"""Bulgarian Bible, Tsarigrad (Constantinople) 1871 -> app asset (New Testament).

Public domain by age. Our own transcription, read from the scan of the 1871
print (no digital text was copied). The Old Testament slots are kept as they
stand in the asset; tools/build_bg_tsarigrad_ot.py fills them.

Source: Hexapla-releases/_work/_scratch/bg1871, two result files, book ->
chapters -> verses. The print's order (James to Jude before Romans) becomes the
app's KJV slot order. Letters are never changed. The print's italics (words the
translators supplied) are <i>..</i> in the source and {..} in the asset. A brace
group with a colon is a note to the app and would be hidden, so a colon at the
end of an italic word stands outside the braces. The square brackets at 1 John
5:7-8 are the print's.

Usage: python tools/build_bg_tsarigrad.py [--verify-only]
"""
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SRC = Path("C:/Projects/Hexapla-releases/_work/_scratch/bg1871")
FILES = ["gospels_v2/bg_gospels.json", "nt2/out/bg_acts_rev.json"]
BIBLES = Path(__file__).resolve().parent.parent / "app/src/main/assets/bibles"
OUT = BIBLES / "bg_tsarigrad.json"

# KJV slot 39.. : source key, short name after the printed title
NT = [
    ("Matthew", "Отъ Матѳея"), ("Mark", "Отъ Марка"), ("Luke", "Отъ Лукѫ"),
    ("John", "Отъ Іоанна"), ("Acts", "Дѣянія"), ("Romans", "Къ Римляномъ"),
    ("1 Corinthians", "1 Къ Коринѳяномъ"), ("2 Corinthians", "2 Къ Коринѳяномъ"),
    ("Galatians", "Къ Галатяномъ"), ("Ephesians", "Къ Ефесяномъ"),
    ("Philippians", "Къ Филиппяномъ"), ("Colossians", "Къ Колоссяномъ"),
    ("1 Thessalonians", "1 Къ Солуняномъ"), ("2 Thessalonians", "2 Къ Солуняномъ"),
    ("1 Timothy", "1 Къ Тимоѳею"), ("2 Timothy", "2 Къ Тимоѳею"),
    ("Titus", "Къ Титу"), ("Philemon", "Къ Филимону"), ("Hebrews", "Къ Евреемъ"),
    ("James", "Іаковово"), ("1 Peter", "1 Петра"), ("2 Peter", "2 Петра"),
    ("1 John", "1 Іоанна"), ("2 John", "2 Іоанна"), ("3 John", "3 Іоанна"),
    ("Jude", "Іудино"), ("Revelation", "Откровеніе"),
]
# Italics that begin inside the next word in the source (mark-up only).
MARKUP = {("Luke", 11, 37): ("<i>си Фа</i>рисей", "<i>си</i> Фарисей")}
# Worn letters filled after the word was looked at again in the print.
WORN = {("2 Corinthians", 1, 23): ("съмь", "сьмь"), ("2 Corinthians", 2, 5): ("оскьрбилъ", "оскърбилъ")}


def markup(v):
    v = re.sub(r":</i>", "</i>:", v)
    return v.replace("<i>", "{").replace("</i>", "}")


def letters(s):
    return re.sub(r"</?i>|[{}]", "", s)


def main():
    src = {}
    for f in FILES:
        d = json.load(open(SRC / f, encoding="utf-8"))
        assert not set(d) & set(src)
        src.update(d)
    assert set(src) == {k for k, _ in NT}, "books"
    slots = json.load(open(BIBLES / "sa_nt.json", encoding="utf-8"))
    kjv = json.load(open(BIBLES / "en_kjv.json", encoding="utf-8"))
    assert len(slots) == 83
    out = [{"name": b["name"], "chapters": []} for b in slots]
    if OUT.exists():
        out[:39] = json.load(open(OUT, encoding="utf-8"))[:39]
    n = italics = 0
    for i, (key, name) in enumerate(NT):
        chapters = []
        for c, verses in enumerate(src[key], 1):
            row = []
            for v, t in enumerate(verses, 1):
                if (key, c, v) in WORN:
                    a, b = WORN[(key, c, v)]
                    assert t.count(a) == 1, (key, c, v)
                    t = t.replace(a, b)
                raw = t
                if (key, c, v) in MARKUP:
                    a, b = MARKUP[(key, c, v)]
                    assert a in t
                    t = t.replace(a, b)
                x = markup(t)
                assert letters(x) == letters(raw) and x.strip() == x and x, (key, c, v)
                assert "<" not in x and x.count("{") == x.count("}"), (key, c, v)
                assert not re.search(r"\{[^}]*[:{]", x), (key, c, v, x)
                italics += x.count("{")
                n += 1
                row.append(x)
            chapters.append(row)
            k = len(kjv[39 + i]["chapters"][c - 1])
            if k != len(row):
                print(f"verse count differs from KJV: {name} {c}: {len(row)} / {k}")
        assert len(chapters) == len(kjv[39 + i]["chapters"]), key
        out[39 + i] = {"name": name, "chapters": chapters}
    nc = sum(len(b["chapters"]) for b in out[39:])
    assert (nc, n) == (260, 7957), (nc, n)
    data = json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if "--verify-only" in sys.argv:
        assert OUT.read_bytes() == data, "asset differs from the source"
    else:
        OUT.write_bytes(data)
    print(f"{OUT.name}: 27 books, {nc} chapters, {n} verses, {italics} supplied words, {len(data)} bytes")


if __name__ == "__main__":
    main()
