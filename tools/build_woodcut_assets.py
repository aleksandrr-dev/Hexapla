#!/usr/bin/env python
"""
build_woodcut_assets.py - ship the print's own initials: woodcuts cut from the
scans become app assets the web reader and Android draw in place of a letter
drop cap (owner 2026-09-29: «Real woodcuts from scans»). 0 model cost.

THREE SETS
    kxii  Karl XII 1703, cut by kxii_initials_crop.py
    thl   Þorláksbiblía 1644, cut by thorlaks_woodcuts.py and addressed by
          thorlaks_woodcut_ocr.py (first test -> ship.json, second test ->
          ship2.json). The set id is the Translation id (`thl`, 2026-10-07;
          the crops dir keeps its old `thor_woodcuts` name).

    rv    Reina 1569 (Spanish Apocrypha), cut from the Bern copy (Public Domain
          Mark), lane WC2 2026-12.

    python tools/build_woodcut_assets.py --crops DIR --exclude LOOK.txt           # kxii, dry run
    python tools/build_woodcut_assets.py --crops DIR --exclude LOOK.txt --apply
    python tools/build_woodcut_assets.py --set thl                                # thl, dry run
    python tools/build_woodcut_assets.py --set thl --apply
    python tools/build_woodcut_assets.py --set thl|rv --list FINAL.json --crops DIR [--look-bad BAD.txt] [--apply]
    python tools/build_woodcut_assets.py --selftest

INPUT (kxii)
    DIR/crops.json + DIR/<slot>_<ch>_<v1>.png (grey+alpha, full scan res).
    --exclude: the crop-check look's result mapped to files (one crop file name
    per line, `#` comments) - a cell the look called CUT / TEXT / RULE / NONE /
    UNCLEAR is never shipped; that verse keeps its letter drop cap.
    Only rows with an empty flag list or GREW-OK ship without the look: a
    plain GREW row (detector box cut, possibly half a letter) ships only when
    it is NOT excluded AND --allow-grew names it (the look saw it whole).

INPUT (thl)
    --crops (default _work/_scratch/thor_woodcuts): --ship lists (default
    ship.json,ship2.json there; rows {book, addr "c:v", file}) and the
    crop-check look, read straight from LOOK_RESULT.txt + sheet_key.tsv in
    the same dir: any cell not OK is never shipped, whatever the list says.
    Two files claiming one book:c:v, or one file under two addresses, ship
    NEITHER (never guessed which is right).
    TEXT GATE: the woodcut replaces the verse's first letter, so it ships only
    where the shipped verse (bibles/is_thorlaks.json) is non-empty and opens
    with a capital or U+00B7 (an initial the transcription could not read,
    which the woodcut then supplies - ReaderScreen.kt/text.ts woodcutCapEnd).
    A verse opening lowercase has lost its initial in the text: shipping the
    woodcut there would eat a real letter, so it keeps its letter drop cap.

INPUT (--list, lane WC2: whole Bible + Apocrypha of thl, and rv)
    a json list of rows {book: key or 0-based slot, ch, v, file} or
    {book, addr: "c:v:offset", file}; offsets use cleaned UTF-16 text. Every row was
    addressed by two witnesses (wc1/finish_thl.py, wc1/es_final.py). --look-bad:
    file names (one per line) the crop look refused. The same gates as thl:
    one file per verse, one verse per file, TEXT GATE on the shipped text.

OUTPUT (--apply)
    app/src/main/assets/woodcuts/<set>/<book>_<c>_<v>.png   height <= MAX_H px
    app/src/main/assets/woodcuts.json   {"<set>": {"<book>": ["c:v", "c:v:offset", ...]}, ...}
    Only this set's dir and key are replaced; the other sets' entries stay.
    (book = the 0-based book index initials.json uses; c, v 1-based, the
    column's own versification). build_web_data.py --aux copies both.

CONTROL
    --selftest: the index and the files agree both ways on a fixture, an
    excluded crop is absent, a thl look-bad crop and a doubly-claimed
    address are absent, and writing one set keeps the other set's key.
    HEXAPLA_WOODCUT_BAD=1 ignores the exclusions; HEXAPLA_WOODCUT_CLOBBER=1
    writes woodcuts.json with only the current set - either must make the
    selftest fail.
"""
import argparse
import io
import json
import os
import re
import shutil
import sys
import tempfile

from PIL import Image

from build_web_data import strip_notes

REPO = os.environ.get("HEXAPLA_REPO") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(REPO, "app", "src", "main", "assets")
THOR_DIR = r"C:/Projects/Hexapla-releases/_work/_scratch/thor_woodcuts"
THL_TEXT = os.path.join(ASSETS, "bibles", "is_thorlaks.json")
MAX_H = 160   # 2-line drop cap at 3x DPR (~2.9 x 18 px x 3)

THOR_BOOK = {  # merged-file key -> 0-based KJV book index (= thorlaks_woodcuts.BOOK_IDX)
    "matthew": 39, "mark": 40, "luke": 41, "john": 42, "acts": 43, "romans": 44,
    "1corinthians": 45, "2cor": 46, "galatians": 47, "ephesians": 48,
    "philippians": 49, "colossians": 50, "1thessalonians": 51,
    "2thessalonians": 52, "1timothy": 53, "2timothy": 54, "titus": 55,
    "philemon": 56, "hebrews": 57, "james": 58, "1peter": 59, "2peter": 60,
    "1john": 61, "2john": 62, "3john": 63, "jude": 64, "revelation": 65}
OT_KEYS = ("genesis exodus leviticus numbers deuteronomy joshua judges ruth 1samuel 2samuel 1kings 2kings 1chronicles "
           "2chronicles ezra nehemiah esther job psalms proverbs ecclesiastes songofsolomon isaiah jeremiah lamentations "
           "ezekiel daniel hosea joel amos obadiah jonah micah nahum habakkuk zephaniah haggai zechariah malachi").split()
SLOT = dict({k: i for i, k in enumerate(OT_KEYS)}, **THOR_BOOK)
SLOT.update({"3ezra": 66, "4ezra": 67, "tobit": 68, "judith": 69, "wisdomofsolomon": 70, "sirach": 71, "baruch": 72,
             "epistleofjeremiah": 73, "prayerofmanasses": 74, "1maccabees": 75, "2maccabees": 76, "3maccabees": 77,
             "additionstoesther": 78, "prayerofazariah": 79, "susanna": 80, "belandthedragon": 81})
TEXTS = {"thl": THL_TEXT, "rv": os.path.join(ASSETS, "bibles", "es_rv.json"),
         "lut": os.path.join(ASSETS, "bibles", "de_luther.json"), "kxii": os.path.join(ASSETS, "bibles", "sv_karlxii.json")}


def plan(crops_dir, exclude, allow_grew):
    """kxii: crops.json rows -> (ship [(file, book, c, v)], skip [(file, why)])"""
    rows = json.load(io.open(os.path.join(crops_dir, "crops.json"), encoding="utf-8"))
    if os.environ.get("HEXAPLA_WOODCUT_BAD") == "1":
        exclude = set()
    ship, skip = [], []
    for r in rows:
        if r["kind"] not in ("opening", "mid"):
            continue
        fn = r["file"]
        grew = any(f.startswith("GREW ") for f in r["flags"])
        other = [f for f in r["flags"] if not f.startswith("GREW")]
        if fn in exclude:
            skip.append((fn, "look"))
        elif other:
            skip.append((fn, " ".join(other)))
        elif grew and fn not in allow_grew:
            skip.append((fn, "GREW (box cut) not named by --allow-grew"))
        else:
            ship.append((fn, r["slot"], r["ch"], r["v"] + 1))
    return ship, skip


def thor_look(crops_dir):
    """file -> the look's verdict, for every cell the look did not call OK."""
    key = {}
    for ln in io.open(os.path.join(crops_dir, "sheet_key.tsv"), encoding="utf-8"):
        p = ln.rstrip("\n").split("\t")
        if len(p) >= 3:
            key[p[0]] = p[2]
    bad = {}
    for ln in io.open(os.path.join(crops_dir, "LOOK_RESULT.txt"), encoding="utf-8"):
        p = ln.split()
        if len(p) >= 2 and not ln.startswith("#") and p[0] in key and p[1] != "OK":
            bad[key[p[0]]] = p[1]
    return bad


def thl_text(path=THL_TEXT):
    """(book, c, v) 0-based book, 1-based c:v -> the shipped verse, or None."""
    books = json.load(io.open(path, encoding="utf-8"))

    def get(b, c, v):
        try:
            return books[b]["chapters"][c - 1][v - 1]
        except (IndexError, KeyError, TypeError):
            return None
    return get


def parse_address(addr):
    """Return (chapter, verse, offset) from a canonical index entry."""
    if not isinstance(addr, str) or not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*(?::[1-9][0-9]*)?", addr):
        raise ValueError("bad woodcut address %r" % (addr,))
    fields = [int(s) for s in addr.split(":")]
    if len(fields) == 2:
        fields.append(0)
    if fields[2] > 2147483647:
        raise ValueError("offset exceeds reader range: %s" % addr)
    return tuple(fields)


def read_index(assets):
    path = os.path.join(assets, "woodcuts.json")
    if not os.path.exists(path):
        return {}
    with io.open(path, encoding="utf-8") as fh:
        return json.load(fh)


def indexed_addresses(index):
    """Map by book and c:v, rejecting duplicates even at different offsets."""
    addresses = {}
    for book, entries in index.items():
        for addr in entries:
            c, v, offset = parse_address(addr)
            key = (int(book), c, v)
            if key in addresses:
                raise ValueError("duplicate woodcut address %s:%d:%d" % key)
            addresses[key] = offset
    return addresses


def text_gate(t, offset=0):
    """None when a woodcut may replace this verse's first letter, else why not."""
    if offset:
        clean = strip_notes(t or "")
        prefix = clean.encode("utf-16-le")[:2 * offset]
        try:
            pos = len(prefix.decode("utf-16-le"))
        except UnicodeDecodeError:
            return "offset splits a UTF-16 character"
        if pos >= len(clean) or not clean[pos - 1].isspace() or not clean[pos].isupper():
            return "offset must point to a capital after whitespace"
        return None
    t = (t or "").lstrip()
    if not t:
        return "no verse text"
    if os.environ.get("HEXAPLA_WOODCUT_BAD") == "1":
        return None
    if t[0] == "\u00B7" or t[0].isupper():
        return None
    return "text opens lowercase %r: the woodcut would eat a letter" % t[:12]


def plan_thor(crops_dir, ship_files, text=None, existing=None):
    """thl: ship lists -> (ship [(file, book, c, v)], skip [(file, why)])"""
    bad = thor_look(crops_dir)
    if os.environ.get("HEXAPLA_WOODCUT_BAD") == "1":
        bad = {}
    rows = []
    for sf in ship_files:
        rows += json.load(io.open(os.path.join(crops_dir, sf), encoding="utf-8"))
    # The two legacy lists can contain the same row. Different rows for
    # the same book/chapter/verse still compete, whatever their offsets.
    unique = {}
    for r in rows:
        unique.setdefault((r["book"], r["addr"], r["file"]), r)
    eligible = [r for r in unique.values() if r["book"] in THOR_BOOK]
    ship, skip = plan_list(crops_dir, eligible, bad, text, existing)
    skip.extend((r["file"], "unknown book key %r" % r["book"])
                for r in unique.values() if r["book"] not in THOR_BOOK)
    return ship, skip


def plan_list(crops_dir, rows, bad=frozenset(), text=None, existing=None):
    """Plan addressed rows, preserving vetted offsets when the list omits them."""
    broken = os.environ.get("HEXAPLA_WOODCUT_BAD") == "1"
    existing = existing or {}
    by_addr, by_file, ship, skip, parsed = {}, {}, [], [], []
    for r in rows:
        fn, book = r["file"], r["book"]
        slot = book if isinstance(book, int) else SLOT.get(book)
        if slot is None:
            skip.append((fn, "unknown book key %r" % book))
            continue
        try:
            addr = r["addr"] if "addr" in r else "%s:%s" % (r["ch"], r["v"])
            c, v, offset = parse_address(addr)
        except (ValueError, KeyError) as exc:
            skip.append((fn, str(exc)))
            continue
        key = (slot, c, v)
        parsed.append((fn, key, offset or existing.get(key, 0)))
        by_addr[key] = by_addr.get(key, 0) + 1
        by_file.setdefault(fn, set()).add(key)
    for fn, key, offset in parsed:
        if fn in bad and not broken:
            skip.append((fn, "look"))
        elif by_addr[key] > 1 and not broken:
            skip.append((fn, "duplicate verse address"))
        elif len(by_file[fn]) > 1 and not broken:
            skip.append((fn, "one file under several verses"))
        elif not os.path.isfile(os.path.join(crops_dir, fn)):
            skip.append((fn, "crop file missing"))
        else:
            why = text_gate(text(*key) if text is not None else None, offset) if text is not None or offset else None
            if why:
                skip.append((fn, why))
            else:
                ship.append((fn, *key, offset))
    return ship, skip


def save_ink(im, path):
    """black ink, 16 opacity levels, as a 4-bit palette PNG (about a third of
    the grey+alpha file; every pixel within 9 of 255 of the original opacity)"""
    a = im.convert("LA").split()[1].point([(v * 15 + 127) // 255 for v in range(256)])
    p = Image.frombytes("P", a.size, a.tobytes())
    p.putpalette([0] * 48)
    p.save(path, optimize=True, bits=4, transparency=bytes(i * 17 for i in range(16)))


def write(crops_dir, ship, assets, set_id, add=False):
    """add: the set's present files and index entries stay as they are, only new verses are written"""
    allsets = read_index(assets)
    out = os.path.join(assets, "woodcuts", set_id)
    index = {}
    if add:
        old = allsets.get(set_id, {})
        present = indexed_addresses(old)
        index = {k: list(v) for k, v in old.items()}
        ship = [s for s in ship if s[1:4] not in present]
        print("add: %d present stay, %d new" % (sum(map(len, old.values())), len(ship)))
    elif os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out, exist_ok=add)
    for fn, book, c, v, *position in ship:
        im = Image.open(os.path.join(crops_dir, fn))
        if im.size[1] > MAX_H:
            im = im.resize((max(1, round(im.size[0] * MAX_H / im.size[1])), MAX_H), Image.LANCZOS)
        fp = os.path.join(out, "%d_%d_%d.png" % (book, c, v))
        if set_id == "kxii" and not add:        # shipped since 2026-09, files stay as they are
            im.save(fp, optimize=True)
        else:
            save_ink(im, fp)
        addr = "%d:%d" % (c, v)
        if position and position[0]:
            addr += ":%d" % position[0]
        index.setdefault(str(book), []).append(addr)
    for k in index:
        index[k].sort(key=lambda s: tuple(int(x) for x in s.split(":")))
    jp = os.path.join(assets, "woodcuts.json")
    if os.environ.get("HEXAPLA_WOODCUT_CLOBBER") == "1":
        allsets = {}
    allsets[set_id] = dict(sorted(index.items(), key=lambda kv: int(kv[0])))
    with io.open(jp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(dict(sorted(allsets.items())), fh, separators=(",", ":"))
    return out


def verify(assets, set_id, text=None):
    """Check the index, files and positive offsets for one set."""
    try:
        addresses = indexed_addresses(read_index(assets).get(set_id, {}))
    except ValueError as exc:
        print("verify %s: %s" % (set_id, exc))
        return 1
    want = {"%d_%d_%d.png" % key for key in addresses}
    folder = os.path.join(assets, "woodcuts", set_id)
    have = {name for name in os.listdir(folder) if os.path.isfile(os.path.join(folder, name))} if os.path.isdir(folder) else set()
    bad = len(want - have) + len(have - want)
    if text is None and any(addresses.values()):
        text = thl_text(TEXTS[set_id])
    for key, offset in addresses.items():
        if offset:
            why = text_gate(text(*key), offset)
            if why:
                print("verify %s %s:%s: %s" % (set_id, key, offset, why))
                bad += 1
    print("verify %s: index %d, files %d, missing %d, unindexed %d" % (
        set_id, len(want), len(have), len(want - have), len(have - want)))
    return bad


def offset_selftest(tmp):
    """Text and filename controls using an empty stand-in for the file."""
    from pathlib import Path

    assets = Path(tmp)
    folder = assets / "woodcuts" / "lut"
    folder.mkdir(parents=True)
    picture = folder / "18_15_1.png"
    picture.touch()
    text = lambda *_: "Title. {Note: gloss} Halleluja und weiter"
    index = assets / "woodcuts.json"
    for label, entries, expected in (
        ("valid", ["15:1:7"], 0),
        ("wrong offset", ["15:1:8"], 1),
        ("doubled address", ["15:1:7", "15:1"], 1),
        ("missing file", ["15:1:7"], 1),
    ):
        if label == "missing file":
            picture.unlink()
        index.write_text(json.dumps({"lut": {"18": entries}}), encoding="utf-8")
        actual = verify(assets, "lut", text=text)
        print("offset control %s: %s" % (label, "PASS" if actual == 0 else "FAIL"))
        if actual != expected:
            return False
    picture.touch()
    existing = indexed_addresses(read_index(assets)["lut"])
    ship, skip = plan_list(folder, [{"book": 18, "ch": 15, "v": 1, "file": picture.name}],
                           text=text, existing=existing)
    return ship == [(picture.name, 18, 15, 1, 7)] and not skip


def selftest():
    tmp = tempfile.mkdtemp()
    try:
        cd, ad = os.path.join(tmp, "crops"), os.path.join(tmp, "assets")
        os.makedirs(cd)
        os.makedirs(ad)
        rows = []
        for i, (fl, kind) in enumerate([([], "opening"), ([], "mid"), (["GREW-OK 1x1>1x1"], "mid"),
                                        (["GREW 9x9>1x1"], "mid"), ([], "mid")]):
            fn = "70_1_%d.png" % (i + 1)
            Image.new("LA", (40, 300 if i == 0 else 50), (0, 200)).save(os.path.join(cd, fn))
            rows.append({"slot": 70, "ch": 1, "v": i, "kind": kind, "flags": fl, "file": fn})
        json.dump(rows, open(os.path.join(cd, "crops.json"), "w"))
        ship, skip = plan(cd, {"70_1_5.png"}, set())
        write(cd, ship, ad, "kxii")
        got = sorted(json.load(open(os.path.join(ad, "woodcuts.json")))["kxii"]["70"])
        h0 = Image.open(os.path.join(ad, "woodcuts", "kxii", "70_1_1.png")).size[1]
        ok1 = got == ["1:1", "1:2", "1:3"] and verify(ad, "kxii") == 0 and h0 == MAX_H

        # thor: t3 is look-bad, t4 + t5 both claim john 3:16, t6 sits under two addresses
        td = os.path.join(tmp, "thor")
        os.makedirs(os.path.join(td, "small"))
        names = ["small/john_p1_%d.png" % i for i in range(1, 8)]
        for n in names:
            Image.new("LA", (30, 40), (0, 200)).save(os.path.join(td, n))
        with io.open(os.path.join(td, "sheet_key.tsv"), "w", encoding="utf-8") as fh:
            fh.write("cell\tsheet\tfile\n" + "".join("C%d\t1\t%s\n" % (i + 1, n) for i, n in enumerate(names)))
        with io.open(os.path.join(td, "LOOK_RESULT.txt"), "w", encoding="utf-8") as fh:
            fh.write("# fixture\nC3 CUT\n")
        json.dump([{"book": "john", "addr": "1:6", "file": names[0]},
                   {"book": "mark", "addr": "2:1", "file": names[1]},
                   {"book": "john", "addr": "2:1", "file": names[2]},
                   {"book": "john", "addr": "3:16", "file": names[3]},
                   {"book": "john", "addr": "3:16", "file": names[4]},
                   {"book": "john", "addr": "4:1", "file": names[5]}], open(os.path.join(td, "s1.json"), "w"))
        json.dump([{"book": "john", "addr": "4:2", "file": names[5]},
                   {"book": "john", "addr": "4:3", "file": names[6]}], open(os.path.join(td, "s2.json"), "w"))
        verses = {(42, 1, 6): "\u00B7Ar var", (40, 2, 1): "Og", (42, 4, 3): "mun Himnarijke"}
        ship, skip = plan_thor(td, ["s1.json", "s2.json"], text=lambda b, c, v: verses.get((b, c, v), "X"))
        write(td, ship, ad, "thl")
        allsets = json.load(open(os.path.join(ad, "woodcuts.json")))
        thor = allsets.get("thl", {})
        ok2 = thor == {"40": ["2:1"], "42": ["1:6"]} and verify(ad, "thl") == 0
        ok3 = sorted(allsets.get("kxii", {}).get("70", [])) == ["1:1", "1:2", "1:3"]
        # --list: one good, one refused by the look, two files on one verse, one empty verse, one lowercase
        ld = os.path.join(tmp, "list")
        os.makedirs(ld)
        for i in range(1, 8):
            Image.new("LA", (30, 40), (0, 200)).save(os.path.join(ld, "e%d.png" % i))
        lr = [dict(book=b, ch=c, v=v, file="e%d.png" % f) for b, c, v, f in
              ((68, 1, 1, 1), (68, 2, 1, 2), (70, 3, 1, 3), (70, 3, 1, 4), (71, 1, 1, 5), (71, 2, 1, 6), ("tobit", 5, 1, 7))]
        lt = {(71, 1, 1): "", (71, 2, 1): "minuscula"}
        ship, skip = plan_list(ld, lr, {"e2.png"}, text=lambda b, c, v: lt.get((b, c, v), "Libro"))
        write(ld, ship, ad, "rv")
        allsets = json.load(open(os.path.join(ad, "woodcuts.json")))
        ok4 = allsets.get("rv") == {"68": ["1:1", "5:1"]} and len(skip) == 5 and verify(ad, "rv") == 0 \
            and allsets.get("thl") == thor and len(SLOT) == 39 + 27 + 16
        g = Image.linear_gradient("L").resize((40, 50))
        save_ink(Image.merge("LA", (Image.new("L", g.size, 0), g)), os.path.join(tmp, "g.png"))
        q = Image.open(os.path.join(tmp, "g.png")).convert("RGBA")
        err = max(abs(x - y) for x, y in zip(q.split()[3].tobytes(), g.tobytes()))
        ok4 = ok4 and err <= 9 and q.convert("RGB").getextrema() == ((0, 0),) * 3
        print("   --list fixture %s, ink levels off by at most %d" % ("ok" if ok4 else "BAD", err))
        ok_offsets = offset_selftest(os.path.join(tmp, "offsets"))
        ok = ok1 and ok2 and ok3 and ok4 and ok_offsets
        print("SELFTEST woodcuts %s (kxii %s, thl %s %s, kxii kept after thl write %s)" % (
            "PASS" if ok else "FAIL", got, "ok" if ok2 else "BAD", thor, ok3))
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=("kxii", "thl", "rv", "lut"), default="kxii")
    ap.add_argument("--crops")
    ap.add_argument("--exclude", help="kxii: the look's excluded files")
    ap.add_argument("--allow-grew", default="")
    ap.add_argument("--ship", default="ship.json,ship2.json", help="thl: ship lists in --crops")
    ap.add_argument("--list", dest="final", help="thl / rv: json list of addressed crops (needs --crops)")
    ap.add_argument("--look-bad", help="with --list: file names the crop look refused, one per line")
    ap.add_argument("--add", action="store_true", help="with --list: keep every picture the set has, only add verses")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    g = ap.parse_args()
    if g.selftest:
        return selftest()
    try:
        existing = indexed_addresses(read_index(ASSETS).get(g.set, {}))
    except ValueError as exc:
        ap.error(str(exc))
    if g.final:
        if not g.crops or g.set not in TEXTS:
            ap.error("--list needs --crops and a --set of TEXTS")
        if g.apply and not g.look_bad:
            ap.error("--apply with --list needs --look-bad (the crop look must have run; an empty file is allowed)")
        if g.set == "kxii" and not g.add:
            ap.error("--set kxii --list needs --add (the shipped Apocrypha pictures stay)")
        crops = g.crops
        bad = {l.strip() for l in io.open(g.look_bad, encoding="utf-8")} - {""} if g.look_bad else set()
        ship, skip = plan_list(crops, json.load(io.open(g.final, encoding="utf-8")), bad, text=thl_text(TEXTS[g.set]), existing=existing)
    elif g.set in ("rv", "lut"):
        ap.error("--set %s needs --list" % g.set)
    elif g.set == "thl":
        crops = g.crops or THOR_DIR
        lists = [s.strip() for s in g.ship.split(",") if s.strip()]
        missing = [s for s in lists if not os.path.exists(os.path.join(crops, s))]
        if missing:
            ap.error("ship list(s) not found in %s: %s" % (crops, missing))
        ship, skip = plan_thor(crops, lists, text=thl_text(), existing=existing)
        print("thl: lists %s" % lists)
    else:
        if not (g.crops and g.exclude):
            ap.error("--crops and --exclude are required (the crop-check look must have run)")
        crops = g.crops
        exclude = {l.split("#")[0].strip() for l in io.open(g.exclude, encoding="utf-8")} - {""}
        allow = {s.strip() for s in g.allow_grew.split(",")} - {""}
        ship, skip = plan(crops, exclude, allow)
        if any(existing.values()):
            text = thl_text(TEXTS[g.set])
            preserved = []
            for fn, *key in ship:
                offset = existing.get(tuple(key), 0)
                why = text_gate(text(*key), offset) if offset else None
                if why:
                    skip.append((fn, why))
                else:
                    preserved.append((fn, *key, offset))
            ship = preserved
        print("exclude list %d" % len(exclude))
    print("ship %d, skip %d" % (len(ship), len(skip)))
    if g.final:
        n = {}
        for _, why in skip:
            w = why.split("'")[0].split('"')[0]
            n[w] = n.get(w, 0) + 1
        print("   skipped by reason: %s" % n)
    for fn, why in skip if not g.final else []:
        print("   skip %-40s %s" % (fn, why))
    if not g.apply:
        print("DRY RUN - --apply writes %s/woodcuts/%s/ + the %s key of woodcuts.json" % (ASSETS, g.set, g.set))
        return 0
    write(crops, ship, ASSETS, g.set, add=g.add)
    return 1 if verify(ASSETS, g.set) else 0


if __name__ == "__main__":
    sys.exit(main())
