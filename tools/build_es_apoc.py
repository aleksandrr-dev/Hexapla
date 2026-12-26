# -*- coding: utf-8 -*-
"""Build the Spanish Apocrypha (Casiodoro de Reina, Basel 1569) for es_rv.json, app slots 66-82.

    python -X utf8 tools/build_es_apoc.py                 # DRY RUN (default): parse, check, print
    python -X utf8 tools/build_es_apoc.py --stage DIR     # also write the candidate asset + report.json to DIR
    python -X utf8 tools/build_es_apoc.py --apply         # back up and install in the working tree
    python -X utf8 tools/build_es_apoc.py --selftest      # known-bad controls, rc 1 if one is missed

SOURCE  Our own transcription of the print, 201 pages, two reads and an adjudication
        per page: hexapla-thorlaks-cloud, es/merged/n*.txt, commit 30070594c
        (joint SHA-256 pinned below). Copy read: archive.org labibliaqueeslos00base
        (BYU, 1569); doubtful places against the Bern and John Carter Brown copies.
        The text is in the public domain; no credit line is needed.

TEXT    The spelling of the print, never modernised (owner). Its misprints stay.
        Passages in square brackets stay, in their brackets (owner): the translator's
        preface and the note under the title of Tobias say that they are text taken
        from other versions, commonly the old Latin one. A bracket may open in one
        verse and close in a later one, as printed.
        Typography, as is_thorlaks and sv_karlxii already have it:
          long s                -> s
          tilde and bar abbreviations (q̃, cõ) -> kept as printed, never written out
          u/v, i/j, ç, accents, words run together (dela, loque) -> as printed
          second capital after a chapter initial («EL rey») -> as printed
        Italics (the translator's supplied words) lose the marking, not the words:
        the app has no sign for them. The space around points is made regular, for
        the print sets it at random. Dropped: note letters, * and †, ¶.
        Not verse text and left out: headings, chapter summaries, titles, side notes,
        running heads, catchwords and the translator's remarks (types H S T N R W P).

PREFACE  The preface of the first translator, which the print sets at the END of
        Ecclesiástico (page n750; its own side note on n707 says so), goes to
        rubrics_rv.json, shown above Sir 1:1 as the KJV's and Ali Bey's prologues are.
        Same typography rules; the title is the print's. Checked against the image.

GRID    Native verse numbers of the print (Vulgate division), like la_vulgata and
        sv_karlxii. Esther 10:4-16:24 stands under its own chapter numbers, as in
        en_kjv. Daniel 3:24-90 is «Oración de Azarías» 1-67. The letter of Jeremiah
        is Baruch 6, as printed.
"""
import argparse
import copy
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSET = ROOT / "app/src/main/assets/bibles/es_rv.json"
RUBRICS = ROOT / "app/src/main/assets/rubrics_rv.json"
SOURCE = Path("C:/Projects/hexapla-thorlaks-cloud/es/merged")
BACKUP = Path("C:/Projects/Hexapla-releases/asset-backups/es_rv.json.preapoc.bak")
SOURCE_SHA = "2009ece9b613ae3ca787213177a5636b14cc37e4d44538a9c09260f7d55cb5f5"
PAGES = 201

NAMES = {
    66: "3 Esdras", 67: "4 Esdras", 68: "Tobías", 69: "Judit", 70: "Sabiduría",
    71: "Eclesiástico", 72: "Baruc", 73: "Carta de Jeremías", 74: "Oración de Manasés",
    75: "1 Macabeos", 76: "2 Macabeos", 77: "3 Macabeos", 78: "Adiciones a Ester",
    79: "Oración de Azarías", 80: "Susana", 81: "Bel y el dragón", 82: "Laodicenses",
}
# (slot, first line, last line) in reading order. Everything outside is a neighbouring
# canon book of the same page and is reported as excluded.
SECTIONS = [
    (74, "n462 F1 7", "n463 F1 18"),
    (66, "n487 C1 1", "n501 C2 LAST"),
    (67, "n501 C3 1", "n527 C2 LAST"),
    (68, "n527 C3 1", "n540 C2 LAST"),
    (69, "n540 C3 1", "n556 C2 LAST"),
    (78, "n564 C1 6", "n568 C2 LAST"),
    (70, "n692 C3 1", "n707 C2 LAST"),
    (71, "n707 C3 1", "n750 C2 LAST"),
    (72, "n857 C3 1", "n864 C2 LAST"),
    (79, "n915 C1 6", "n916 C2 37"),
    (80, "n928 C2 3", "n930 C1 51"),
    (81, "n930 C1 52", "n931 C2 LAST"),
    (75, "n973 C3 1", "n1002 C2 LAST"),
    (76, "n1002 C3 1", "n1023 C2 LAST"),
]
TOTAL = 5963          # verse slots, the 4 empty ones included (Esther 10:1-3 and HOLES)
CHAPTERS = {66: 9, 67: 16, 68: 14, 69: 16, 70: 19, 71: 51, 72: 6, 74: 1, 75: 16, 76: 15, 78: 16, 79: 1, 80: 1, 81: 1}
# Verse numbers the print has wrong: place -> (printed, meant). Each stands alone
# between its right neighbours, so the count itself shows what is meant.
NUMBERS = {
    "n490 C2 50": ("9", 6), "n524 C2 17": ("39", 36), "n534 C2 3": ("28", 18),
    "n554 C1 31": ("t1", 11), "n692 C3 31": ("7", 8),
    "n739 C1 43": ("17", 18), "n915 C1 36": ("23", 32), "n929 C2 8": ("55", 35),
    "n984 C2 51": ("38", 58), "n986 C2 14": ("56", 50), "n991 C1 24": ("38", 37),
    "n1006 C1 22": ("50", 30), "n1007 C2 35": ("53", 33), "n1017 C1 58": ("35", 38),
    "n1023 C1 5": ("54", 34),
}
# Numbers the print leaves out: the slot stays empty, the words stand in the verse before.
HOLES = {(75, 15, 39): "the print goes from 38 to 40; what the Vulgate counts as 39 stands inside 38"}


class Bad(Exception):
    pass


# Verses the print opens with a woodcut initial and no number, inside a chapter.
UNNUMBERED = {"n695 C2 13": 2}       # Wisdom 6: the Latin verse 1 stands above the initial
# A one-line verse too long for its column: its end stands after a «(» at the end of
# the line ABOVE. The tail goes back behind the next line.
TURNOVERS = """n490 C1 49, n498 C2 41, n518 C2 55, n526 C2 12, n553 C2 7, n707 C4 18, n732 C1 46,
n742 C1 9, n742 C1 53, n974 C2 18, n975 C1 21, n979 C1 57, n979 C2 27, n986 C2 13, n993 C1 30,
n1000 C2 15, n1001 C2 7, n1002 C4 1, n1003 C2 37, n1011 C2 57, n1012 C1 31, n1019 C2 52"""
# Words broken at a line end with neither a printed hyphen nor the run-on sign: place -> why
RUN_ON = {"n975 C1 22": "«en grã ma» + turned-over «nera»: manera"}
# A chapter heading printed at the end of a verse line.
HEAD_IN_LINE = {"n1016 C1 40": "CAPIT. XI."}
# Stray marks the readers could not name, directly before a whole word (es/STATUS.md): dropped.
STRAY = {"n545 C1 28", "n985 C2 16"}
# A hyphen printed at the end of a whole verse, where nothing runs on: dropped.
END_HYPHEN = {"n492 C2 34", "n522 C1 44", "n529 C2 6", "n987 C2 40"}
# A hyphen printed at a line end between two whole words that the print sets apart
# everywhere else: the words stay apart. (Words it does run together, «dela», «enel»,
# «alabarte», are joined as at any line end.)
HYPHEN_SPACE = {
    "n499 C2 26", "n505 C1 3", "n506 C2 48", "n513 C2 34", "n524 C1 40", "n524 C1 46", "n539 C2 45",
    "n550 C1 11", "n695 C2 49", "n701 C2 38", "n704 C1 12", "n714 C2 55", "n859 C1 41",
    "n987 C2 16", "n1000 C2 34", "n1020 C1 50",
}
# place -> (transcribed, given, why). Points, spaces and signs; the one letter sign is ę.
MARK = "looked at in the image: a thin mark of a risen space, not a bracket; no bracket is open here"
WOODCUT = "the gap after the chapter initial, as in the other chapters that begin «Y Aconteció»"
SMALL = {
    "n514 C2 19": ("dixe·Heaqui", "dixe.Heaqui", "raised point = the point"),
    "n699 C1 1": ("Dios · y", "Dios . y", "raised point = the point"),
    "n698 C1 53": ("quiere ?]", "quiere ?", MARK),
    "n863 C1 18": ("ſidad ].", "ſidad .", MARK),
    "n863 C1 30": ("habla.]", "habla.", MARK),
    "n863 C2 8": ("todas] Gentes", "todas Gentes", MARK),
    "n1016 C2 59": ("cárę", "cáre", "looked at in the image: an e with ink or a tail below, «tocáre»"),
    "n709 C1 29": ("L[Os hijos", "[LOs hijos", "the woodcut L stands outside the bracket that opens the verse"),
    "n517 C2 42": ("YEchãdome", "Y Echãdome", WOODCUT),
    "n519 C1 19": ("YAconteció", "Y Aconteció", WOODCUT),
    "n522 C1 41": ("YAl tercero", "Y Al tercero", WOODCUT),
    "n857 C3 13": ("YEſtas", "Y Eſtas", WOODCUT),
}

COLS = re.compile(r"^([CF]\d)\|(\d+)\|([VHSTP])\|(.*)$")
OTHER = re.compile(r"^(?:HEAD|FOOT|NL|NR)\|\d+\|[NRWTPSHV]\|")
ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50}
LETTERS = "a-zA-ZçÇñÑáàâãéèêẽęíìîĩóòôõúùûũýÿ\u0303"


def pages(src):
    files = sorted(Path(src).glob("n*.txt"), key=lambda p: int(p.stem[1:]))
    if len(files) != PAGES:
        raise Bad("%d pages, expected %d" % (len(files), PAGES))
    h = hashlib.sha256()
    out = []
    for p in files:
        raw = p.read_bytes().replace(b"\r\n", b"\n")
        h.update(p.stem.encode() + b"\0" + raw)
        recs = []
        for line in raw.decode("utf-8").split("\n"):
            m = COLS.match(line)
            if m:
                recs.append((p.stem, m[1], int(m[2]), m[3], unicodedata.normalize("NFC", m[4])))
            elif line and not OTHER.match(line) and line not in ("PAGE " + p.stem, "END " + p.stem):
                raise Bad("%s: line outside the format: %r" % (p.stem, line[:80]))
        out += recs
    return out, h.hexdigest()


def roman(s):
    n = 0
    for a, b in zip(s, s[1:] + " "):
        n += -ROMAN[a] if ROMAN.get(b, 0) > ROMAN[a] else ROMAN[a]
    return n


def place(r):
    return "%s %s %d" % r[:3]


def section_slices(recs):
    """[(slot, records)] and the records outside every section."""
    pos = {}
    last = {}
    for i, r in enumerate(recs):
        pos[place(r)] = i
        last["%s %s" % r[:2]] = i
    out, used = [], set()
    for slot, a, b in SECTIONS:
        i = pos.get(a)
        j = last.get(b[:-5]) if b.endswith(" LAST") else pos.get(b)
        if i is None or j is None or j < i:
            raise Bad("slot %d: section %s - %s not found" % (slot, a, b))
        if used & set(range(i, j + 1)):
            raise Bad("slot %d: sections overlap" % slot)
        used |= set(range(i, j + 1))
        out.append((slot, recs[i:j + 1]))
    return out, [r for i, r in enumerate(recs) if i not in used]


def bare(t):
    """Transcription marks off: italics, note letters, reference signs, paragraph sign."""
    t = t.replace("<i>", "").replace("</i>", "")
    t = re.sub(r"\^(?:[^^]{1,2}|\[\?\])\^", "", t)
    return re.sub(r"[*†¶]", "", t)


def tidy(t):
    """Regular space around the points; long s to s; everything else as printed."""
    t = t.replace("ſ", "s")
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r" ([.,:;?!)\]])", r"\1", t)
    t = re.sub(r"([.,:;?!)\]])(?=[%s(\[])" % LETTERS, r"\1 ", t)
    t = re.sub(r"([(\[]) ", r"\1", t)
    t = re.sub(r"(?<=[%s])([(\[])" % LETTERS, r" \1", t)
    return unicodedata.normalize("NFC", t.strip())


def fix_line(at, t, todo):
    """One Bible line with its declared repairs. -> (text, turned-over tail, heading or None)"""
    head = None
    if at in HEAD_IN_LINE:
        if not t.endswith(HEAD_IN_LINE[at]):
            raise Bad("%s: heading not at the line end" % at)
        t, head = t[:-len(HEAD_IN_LINE[at])], HEAD_IN_LINE[at]
        todo.discard(("heading in line", at))
    if at in SMALL:
        old, new, _ = SMALL[at]
        if t.count(old) != 1:
            raise Bad("%s: %r not found once" % (at, old))
        t = t.replace(old, new)
        todo.discard(("small", at))
    t = bare(t)
    if "[?]" in t:
        if at not in STRAY or not re.search(r" \[\?\]\w", t) or t.count("[?]") != 1:
            raise Bad("%s: unread place" % at)
        t = t.replace("[?]", "")
        todo.discard(("stray", at))
    nums = re.findall(r"#([^#]*)#", t)
    if t.count("#") != 2 * len(nums) or len(nums) > 1 and at in NUMBERS:
        raise Bad("%s: verse number marks" % at)
    if at in NUMBERS:
        if nums != [NUMBERS[at][0]]:
            raise Bad("%s: printed number is %s" % (at, nums))
        t = t.replace("#%s#" % NUMBERS[at][0], "#%d#" % NUMBERS[at][1])
        todo.discard(("numbers", at))
    elif not all(n.isdigit() for n in nums):
        raise Bad("%s: verse number %s" % (at, nums))
    if at in UNNUMBERED:
        t = "#%d# " % UNNUMBERED[at] + t
        todo.discard(("unnumbered", at))
    tail = ""
    if ("turnovers", at) in todo:
        m = re.search(r"\s\(([^()]+)$", t)
        if not m:
            raise Bad("%s: no turned-over tail" % at)
        t, tail = t[:m.start()], m[1].strip()
        todo.discard(("turnovers", at))
    # a bracket opened just before a verse number belongs to the verse it opens
    return re.sub(r"\[\s*(#\d+#)", r"\1 [", t).strip(), tail, head


def split_verses(slot, chno, text, first, holes):
    """Text of one chapter -> list of verses. first = number of the first verse."""
    parts = re.split(r"#(\d+)#", text)
    out = []
    n = first
    if parts[0].strip():
        out.append(parts[0])
        n += 1
    for num, words in zip(parts[1::2], parts[2::2]):
        num = int(num)
        while num > n and (slot, chno, n) in HOLES:
            out.append("")
            holes.discard(("holes", (slot, chno, n)))
            n += 1
        if num != n:
            raise Bad("slot %d ch %d: verse %d where %d is due (%s)" % (slot, chno, num, n, words[:40]))
        out.append(words)
        n += 1
    return out


def parse(src):
    recs, sha = pages(src)
    if SOURCE_SHA and sha != SOURCE_SHA:
        raise Bad("source SHA-256 is %s, not the pinned one" % sha)
    secs, outside = section_slices(recs)
    todo = {(k, x) for k, xs in (
        ("numbers", NUMBERS), ("unnumbered", UNNUMBERED), ("turnovers", re.split(r",\s*", TURNOVERS)),
        ("run-on", RUN_ON), ("heading in line", HEAD_IN_LINE), ("stray", STRAY), ("small", SMALL),
        ("end hyphen", END_HYPHEN), ("hyphen between words", HYPHEN_SPACE), ("holes", HOLES)) for x in xs}
    rep = {"sha": sha, "seams": [], "left_out": {}, "outside": {}}
    for r in outside:
        k = "%s %s %s" % (r[0], r[1], r[3])
        rep["outside"][k] = rep["outside"].get(k, 0) + 1
    books = {s: [] for s in NAMES}
    for slot, rows in secs:
        # chapter texts; a section that begins inside a chapter has no heading of its own
        begins = {74: (1, 1), 78: (10, 4), 79: (1, 24)}.get(slot)
        chapters = [[begins[0], begins[1], ""]] if begins else []
        glue, tail = " ", ""
        for r in rows:
            at, typ, t = place(r), r[3], r[4]
            head = t if typ == "H" else None
            if typ == "V":
                t, hold, head = fix_line(at, t, todo)
                if t:
                    if at in END_HYPHEN and t[-1] == "-":
                        t = t[:-1]
                        todo.discard(("end hyphen", at))
                    if at in HYPHEN_SPACE and t[-1] == "-":
                        t = t[:-1]
                        todo.discard(("hyphen between words", at))
                    broken = t[-1] in "-¬"
                    if broken:
                        t = t[:-1]
                    if tail:                       # the end of this verse stood in the line above
                        if at in RUN_ON:
                            broken = True
                            todo.discard(("run-on", at))
                        t += ("" if broken else " ") + tail
                        broken = False
                    if not chapters:
                        raise Bad("%s: verse text before the first heading" % at)
                    if not glue:
                        if t[0] == "#":
                            raise Bad("%s: a verse number inside a broken word" % at)
                        rep["seams"].append((at, chapters[-1][2].split()[-1], t.split()[0]))
                    chapters[-1][2] += glue + t
                    glue, tail = ("" if broken else " "), hold
            elif typ != "H":
                rep["left_out"][typ] = rep["left_out"].get(typ, 0) + 1
            if head:
                if not glue or tail:
                    raise Bad("%s: a broken word or a turned-over tail is still open" % at)
                m = re.fullmatch(r"CAP(?:IT(?:VLO)?)?\.? ([IVXL]+)\.", head.strip())
                if not m:
                    raise Bad("%s: heading %r" % (at, head))
                n = roman(m[1].replace("IIII", "IV")) - {80: 12, 81: 13}.get(slot, 0)
                if n != (chapters[-1][0] + 1 if chapters else 1):
                    raise Bad("%s: chapter %d out of order" % (at, n))
                chapters.append([n, 1, ""])
        if not glue or tail:
            raise Bad("slot %d ends inside a word" % slot)
        done = [[] for _ in range(chapters[0][0] - 1)]
        for n, first, text in chapters:
            vs = [tidy(v) for v in split_verses(slot, n, text, first, todo)]
            done.append([""] * 3 + vs if slot == 78 and n == 10 else vs)
        books[slot] = done
    if todo:
        raise Bad("declared places not met, or places not declared: %s" % sorted(map(str, todo)))
    return books, rep


def preface(src):
    """rubrics_rv.json: [title, text] of the preface to Ecclesiástico at 71:1:1."""
    recs, sha = pages(src)
    if SOURCE_SHA and sha != SOURCE_SHA:
        raise Bad("source SHA-256 is %s, not the pinned one" % sha)
    rows = [r for r in recs if r[:2] == ("n750", "F1")]
    if [r[3] for r in rows] != ["T"] * 2 + ["P"] * 23 + ["T"] * 2:
        raise Bad("n750 F1: not 2 title lines, 23 lines of preface and 2 closing lines")
    title = tidy(" ".join(bare(r[4]) for r in rows[:2]))
    text, glue = "", ""
    for r in rows[2:25]:
        t = bare(r[4]).strip()
        broken = t[-1] in "-¬"
        text += glue + (t[:-1] if broken else t)
        glue = "" if broken else " "
    if not glue:
        raise Bad("n750 F1: the preface ends inside a word")
    text = tidy(text)
    odd = re.search(r"[^ .,:;?()A-Z%s]" % LETTERS, title + text)
    raw = letters("".join(re.sub(r"</?i>", "", r[4]) for r in rows[:25]))
    if odd or raw != letters(title + text):
        raise Bad("preface: sign %s, or letters differ from the transcription" % (odd and odd[0]))
    return {"71:1:1": [[0, title], [0, text]]}


def letters(t):
    return re.sub(r"[^\w\u0300-\u036f]|[\d_]", "", t.replace("ſ", "s"))


def check(books, src):
    """List of problems in the candidate books. Empty list = clean."""
    bad = []
    seen = {}
    empty_ok = {(78, 10, 1), (78, 10, 2), (78, 10, 3)} | set(HOLES)
    odd = re.compile(r"[^ .,:;?()\[\]A-Z%s-]" % LETTERS)
    for slot, chapters in books.items():
        name = NAMES[slot]
        if len(chapters) != CHAPTERS.get(slot, 0):
            bad.append("%s: %d chapters, expected %d" % (name, len(chapters), CHAPTERS.get(slot, 0)))
        for ci, ch in enumerate(chapters, 1):
            if not ch and not (slot == 78 and ci < 10):
                bad.append("%s %d: no verses" % (name, ci))
            for vi, t in enumerate(ch, 1):
                at = "%s %d:%d" % (name, ci, vi)
                if not t:
                    if (slot, ci, vi) not in empty_ok:
                        bad.append(at + ": empty")
                    continue
                if (slot, ci, vi) in empty_ok:
                    bad.append(at + ": text in a slot declared empty")
                if len(t) < 15:
                    bad.append(at + ": very short: " + t)
                m = odd.search(t)
                if m:
                    bad.append(at + ": sign %r (markup, number, unread place or note left in)" % m[0])
                if t != re.sub(r"\s+", " ", t).strip() or re.search(r" [.,:;?)\]]|[(\[] |[.,:;?][A-Za-z]", t):
                    bad.append(at + ": spacing")
                if re.match(r"[\[(]?[a-zç]", t):
                    bad.append(at + ": begins with a small letter")
                if re.search(r"-( |$)", t):
                    bad.append(at + ": open hyphen")
                if re.search(r"\bCAP(?:IT)?\b|\bFIN DE", t):
                    bad.append(at + ": heading left in")
                k = letters(t).lower()
                if k in seen and len(k) > 45:
                    bad.append(at + ": same text as " + seen[k])
                seen.setdefault(k, at)
    n = sum(len(c) for b in books.values() for c in b)
    if n != TOTAL:
        bad.append("total %d verses, expected %d" % (n, TOTAL))
    # Every letter of every Bible line of the sections stands in the verses, and no other.
    secs, _ = section_slices(pages(src)[0])
    for slot, rows in secs:
        raw = {}
        for r in rows:
            if r[3] == "V":
                t = r[4].replace(HEAD_IN_LINE.get(place(r), "\0"), "").replace("ę", "e")
                for c in letters(re.sub(r"</?i>|\^[^^]*\^|#[^#]*#", "", t)):
                    raw[c] = raw.get(c, 0) + 1
        got = {}
        for c in letters("".join(v for ch in books[slot] for v in ch)):
            got[c] = got.get(c, 0) + 1
        if raw != got:
            d = {c: got.get(c, 0) - raw.get(c, 0) for c in set(raw) | set(got) if got.get(c, 0) != raw.get(c, 0)}
            bad.append("%s: letters differ from the transcription: %s" % (NAMES[slot], d))
    return bad


def assemble(books, old):
    """The 66 canon books as they are + slots 66-82."""
    if len(old) < 66:
        raise Bad("asset has only %d books" % len(old))
    return old[:66] + [{"name": NAMES[s], "chapters": books[s]} for s in range(66, 83)]


def dump(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def selftest(src):
    """Plant one fault of each kind; every one must be reported."""
    import tempfile
    books, _ = parse(src)
    base = check(books, src)
    if base:
        print("selftest: the candidate itself is not clean (%d)" % len(base))
        return 1

    def plant(f):
        b = copy.deepcopy(books)
        f(b[69][4])                                         # Judith 5
        return check(b, src)

    cases = {
        "empty verse": lambda c: c.__setitem__(2, ""),
        "doubled verse": lambda c: c.__setitem__(2, c[3]),
        "merged verses": lambda c: c.__setitem__(slice(2, 4), [c[2] + " " + c[3]]),
        "verse lost": lambda c: c.pop(),
        "one letter changed": lambda c: c.__setitem__(2, c[2].replace("e", "o", 1)),
        "one word lost": lambda c: c.__setitem__(2, c[2].split(" ", 1)[1]),
        "long s": lambda c: c.__setitem__(2, c[2].replace("s", "ſ", 1)),
        "verse number": lambda c: c.__setitem__(2, "3 " + c[2]),
        "note letter": lambda c: c.__setitem__(2, "^a^ " + c[2]),
        "unread place": lambda c: c.__setitem__(2, c[2] + " [?]*"),
        "reference sign": lambda c: c.__setitem__(2, "† " + c[2]),
        "open hyphen": lambda c: c.__setitem__(2, c[2] + "-"),
        "heading": lambda c: c.__setitem__(2, c[2] + " CAPIT. XI."),
    }
    missed = [k for k, f in cases.items() if not plant(f)]
    global SOURCE_SHA
    pin, SOURCE_SHA = SOURCE_SHA, ""
    try:
        with tempfile.TemporaryDirectory() as d:
            for k, page, old, new in (
                ("number out of order", "n1000", "#39#", "#49#"),
                ("chapter heading lost", "n1000", "CAPIT. XV.", "CAPIT. XVI."),
                ("unread word", "n1000", "Ieruſalem", "[?]"),
                ("turned-over tail gone", "n1000", " (tu prouincia.", ""),
                ("column line of unknown form", "n1000", "C1|3|V|", "C1|3|Q|"),
                ("line of the preface gone", "n750", "F1|9|P|", "FOOT|9|N|"),
                ("unread word in the preface", "n750", "Iſrael", "[?]"),
            ):
                shutil.copytree(src, Path(d) / k)
                p = Path(d) / k / (page + ".txt")
                t = p.read_text(encoding="utf-8")
                if old not in t:
                    raise Bad("selftest anchor missing: " + k)
                p.write_text(t.replace(old, new, 1), encoding="utf-8")
                cases[k] = None
                try:
                    parse(Path(d) / k)
                    preface(Path(d) / k)
                    missed.append(k)
                except Bad:
                    pass
            SOURCE_SHA = pin
            cases["source changed"] = None
            try:
                parse(Path(d) / "number out of order")
                missed.append("source changed")
            except Bad as e:
                if "SHA" not in str(e):
                    missed.append("source changed")
    finally:
        SOURCE_SHA = pin
    print("selftest: %d planted faults, %d missed %s" % (len(cases), len(missed), missed))
    return 1 if missed else 0


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", default=str(SOURCE))
    ap.add_argument("--stage", metavar="DIR", help="write the candidate and the report here")
    ap.add_argument("--apply", action="store_true", help="install in the working tree (default: dry run)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    try:
        if a.selftest:
            return selftest(a.source)
        books, rep = parse(a.source)
        bad = check(books, a.source)
        for s in range(66, 83):
            if books[s]:
                n = [len(c) for c in books[s]]
                print("  slot %d %-22s %2d ch %4d v  %s" % (s, NAMES[s], sum(map(bool, n)), sum(1 for c in books[s] for v in c if v), n))
        print("  total %d verses; left out inside the books: %s; %d words joined over a line end"
              % (sum(1 for b in books.values() for c in b for v in c if v), rep["left_out"], len(rep["seams"])))
        print("  problems: %d" % len(bad))
        for x in bad[:25]:
            print("    " + x)
        old_bytes = ASSET.read_bytes()
        old = json.loads(old_bytes.decode("utf-8"))
        if dump(old) != old_bytes:
            raise Bad("asset does not round-trip byte for byte - writer format differs")
        front = dump(preface(a.source))
        print("  preface to Ecclesiástico: %d characters, %s" % (len(json.loads(front)["71:1:1"][1][1]),
              "as installed" if RUBRICS.exists() and RUBRICS.read_bytes() == front else "NOT YET INSTALLED"))
        new = assemble(books, old)
        out = dump(new)
        if a.stage:
            d = Path(a.stage)
            d.mkdir(parents=True, exist_ok=True)
            (d / "es_rv.json").write_bytes(out)
            (d / "rubrics_rv.json").write_bytes(front)
            (d / "report.json").write_text(json.dumps({"problems": bad, **rep}, ensure_ascii=False, indent=1), encoding="utf-8")
            print("  staged in", d)
        if bad:
            print("NOT INSTALLABLE: %d problems" % len(bad))
            return 1
        if not a.apply:
            print("DRY RUN - nothing installed")
            return 0
        if not BACKUP.exists():
            shutil.copy2(ASSET, BACKUP)
        ASSET.write_bytes(out)
        back = json.loads(ASSET.read_bytes().decode("utf-8"))
        if back != new or dump(back[:66]) != dump(old[:66]):
            ASSET.write_bytes(old_bytes)
            raise Bad("read-back differs - the previous file was put back")
        RUBRICS.write_bytes(front)
        print("INSTALLED %s (backup %s)" % (ASSET, BACKUP))
        return 0
    except Bad as e:
        print("FATAL:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
