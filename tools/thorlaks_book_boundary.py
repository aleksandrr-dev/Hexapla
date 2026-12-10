"""Volume 2 BOOK-BOUNDARY test (dz48 RULING Q3, 2026-12-07; built by dz53).

The predecessor gate (`thorlaks_merge_page.require_predecessor`) stops a page
gap INSIDE a book file. The FIRST page of a book has its physical predecessor
in a different book; that page may skip the gate only when ALL of these hold
(checked here, in code; anything else REFUSES exactly as before):

 (a) its physical predecessor is owned by a DIFFERENT book
     (`OWNERS[first-1] != slug`) and `first` is the book's first mapped page;
 (b) the predecessor's reads (read A AND read B, ALL chunks, in order) end the
     previous book: a book-end colophon row (`Ender ...` or `Ending ...`), and
     after the LAST such row only (dz185, from dz184 RULING_v2p218 R4):
       - at most ONE single-word row (the catchword), or the colophon's own
         continuation row (<= 2 words, e.g. `Amos.`) plus a catchword; or
       - the NEW BOOK'S PREFACE: a `Formale(n) yfer ...` heading row AFTER the
         colophon, then preface prose, bracketed notes and a catchword.
     REFUSE if any row after the colophon is scripture of the new book: a row
     whose lineNN is listed in that chunk's NUMERALS table, a
     `[chapter heading: ...]` row, or a title row starting `Propheten `.
     Prose after the colophon with no `Formale` heading after it REFUSES.
     Reads are taken from `_work/gen_<pp>_CROP_READ[B]_CHUNK*.md`, else from
     `_work/_scratch/deu_common/lean_<pp>/read{A,B}/` (v2p218 has only those);
 (c) the candidate's first chapter heading is `## <Book> 1` and its first
     verse line starts `1 ` (no carried verse).

Used by `_work/_scratch/dz53/rule_page_v2.py --book-boundary` and, for the
chain's second call of the gate, by `thorlaks_merge_parts.py` only when
`HEXAPLA_BOOK_BOUNDARY=<that part's basename>` is set. One page per use.

usage: thorlaks_book_boundary.py PART_BASENAME TEXT_FILE   (rc 0 pass, 1 refuse)
       thorlaks_book_boundary.py --selftest              (needs the data dir)
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from thorlaks_merge_page import OWNERS, RANGES, V2_BOOKS, page_id, part_range

DATA = Path(r"C:\Projects\Hexapla-releases")
ROW = re.compile(r"^line(\d+) \| (.*)$")
TAG = re.compile(r"^\[(?:colophon|catchword)[^\]]*\]\s*")


NUMROW = re.compile(r"^line(\d+) \| \d+ \|")
FORMALE = re.compile(r"^(?:\[ornate initial: F\] ?)?F?ormalen?\b")


def _all_rows(files):
    """(lineNN, text, numeral_listed) for every LINES row of every chunk, in chunk order."""
    files = sorted(files, key=lambda p: int(re.search(r"CHUNK(\d+)", p.name)[1]))
    if not files:
        return None
    out = []
    for f in files:
        rows, nums, sec = [], set(), None
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.startswith("## "):
                sec = ln.strip()
                continue
            if sec == "## LINES":
                m = ROW.match(ln)
                if m:
                    rows.append((int(m[1]), m[2].strip()))
            elif sec == "## NUMERALS":
                m = NUMROW.match(ln)
                if m:
                    nums.add(int(m[1]))
        out += [(n, t, n in nums) for n, t in rows]
    return out


def _read_files(pp, read):
    """Chunk files of one read: _work first (as before), else the lean dir."""
    suf = "READ" if read == "A" else "READB"
    files = list(DATA.glob(f"_work/gen_{pp}_CROP_{suf}_CHUNK*.md"))
    if not files:
        files = list(DATA.glob(f"_work/_scratch/deu_common/lean_{pp}/read{read}/gen_{pp}_CROP_{suf}_CHUNK*.md"))
    return files


def _ends_book(rows):
    """rows: [(lineNN, text, numeral_listed)] or bare strings. None = ends the book."""
    if not rows:
        return "no LINES rows"
    rows = [r if isinstance(r, tuple) else (i, r, False) for i, r in enumerate(rows)]
    bare = [TAG.sub("", t) for _, t, _ in rows]
    hits = [i for i, t in enumerate(bare) if t.startswith(("Ender ", "Ending "))]
    if not hits:
        return "no book-end colophon (`Ender ...` / `Ending ...`) row"
    after = rows[hits[-1] + 1:]
    for n, t, isnum in after:
        b = TAG.sub("", t)
        if isnum:
            return f"line{n:02d} after the colophon is a verse-numeral row: {t[:50]!r}"
        if b.startswith("[chapter heading") or b.startswith("Propheten "):
            return f"line{n:02d} after the colophon is new-book scripture/title: {t[:50]!r}"
    # dz215: a `[ornate initial: F]ormale ...` heading row starts with `[` but is text (FORMALE expects that prefix)
    text = [(n, TAG.sub("", t)) for n, t, _ in after if not TAG.sub("", t).startswith("[")
            or TAG.match(t) or FORMALE.match(TAG.sub("", t))]
    if any(FORMALE.match(b) for _, b in text):
        return None
    # no preface heading: colophon continuation (<= 2 words) and/or a one-word catchword only
    if len(text) > 2:
        return f"{len(text)} text rows after the colophon and no `Formale` preface heading"
    if len(text) == 2 and (len(text[0][1].split()) > 2 or len(text[1][1].split()) != 1):
        return f"rows after the colophon are not continuation + catchword: {[b for _, b in text]!r}"
    if len(text) == 1 and len(text[0][1].split()) != 1:
        return f"row after the colophon is not one word: {text[0][1]!r}"
    return None


def boundary_check(part_name, text):
    """Return a list of refusal reasons; empty = the book-boundary rule holds."""
    why = []
    try:
        slug, first, _ = part_range(part_name)
    except ValueError as exc:
        return [str(exc)]
    prev = first - 1
    owner = OWNERS.get(prev)
    # (a)
    if owner is None or owner == slug:
        why.append(f"(a) predecessor {page_id(prev, 2)} is owned by {owner!r}, not another book")
    if first != RANGES[slug][0]:
        why.append(f"(a) {page_id(first, 2)} is not {slug}'s first page ({page_id(RANGES[slug][0], 2)})")
    # (b)
    pp = page_id(prev, 2)
    for read in ("A", "B"):
        rows = _all_rows(_read_files(pp, read))
        if rows is None:
            why.append(f"(b) {pp} read {read}: no chunk files")
            continue
        bad = _ends_book(rows)
        if bad:
            why.append(f"(b) {pp} read {read}: {bad}")
    # (c)
    lines = text.splitlines()
    heads = [i for i, ln in enumerate(lines) if re.fullmatch(r"## .+ \d+", ln.strip())]
    want = f"## {V2_BOOKS[slug]} 1"
    if not heads or lines[heads[0]].strip() != want:
        why.append(f"(c) first chapter heading is {lines[heads[0]].strip() if heads else None!r}, not {want!r}")
    else:
        body = [ln for ln in lines[heads[0] + 1:] if ln.strip()]
        if not body or not body[0].startswith("1 "):
            why.append(f"(c) first verse line does not start '1 ': {body[0][:40] if body else None!r}")
    return why


def selftest():
    good = DATA / "_work/lamentations_v2p113_CANDIDATE.md"
    t = good.read_text(encoding="utf-8")
    cases = [
        ("lamentations v2p113 candidate", "lamentations_v2p113.md", t, True),
        # known-bad: mid-book page whose predecessor is not live (v2p098 absent)
        ("jeremiah v2p099 mid-book", "jeremiah_v2p099.md",
         t.replace("## Lamentations 1", "## Jeremiah 40"), False),
        # known-bad: second Lamentations page (predecessor is Lamentations)
        ("lamentations v2p114", "lamentations_v2p114.md", t, False),
        # known-bad (c): a carried verse at the head
        ("v2p113 carried verse", "lamentations_v2p113.md",
         t.replace("\n1 [ornate", "\n22 carried tail\n1 [ornate", 1), False),
        # known-bad (c): wrong first chapter
        ("v2p113 chapter 2 head", "lamentations_v2p113.md",
         t.replace("\n## Lamentations 1\n", "\n## Lamentations 2\n", 1), False),
    ]
    # known-bad (b): a predecessor that does not end a book (Jeremiah v2p096 -> v2p097 slot)
    # is covered by (a) failing too, so (b) is exercised directly here:
    b_bad = _ends_book(["text one", "Ender Prophetans", "Harmagratur Jeremie", "1 more"])
    b_good = _ends_book(["text", "[colophon, not body text] Ender Prophetans Jeremiæ",
                         "[catchword, not body text] [HN]armagræt[?]"])
    # dz185 planted known-bads (K481 brief) + the shapes of the live minor-prophet ends
    b_num = _ends_book([(40, "IN Gud þinn.", False), (43, "Ending Prophetans", False),
                        (44, "Formale yfer Pro", False), (45, "phetañ Abdias", False),
                        (47, "Og DROTTIN talade", True)])
    b_prose = _ends_book(["IN Gud þinn.", "Ending Prophetans Amos.", "Og þetta er eitt", "huad ed seiger"])
    b_before = _ends_book(["Formale yfer Pro", "phetañ Abdias", "Ending Prophetans Amos.",
                           "preface prose one", "preface prose two"])
    b_chap = _ends_book(["Ending Prophetans / Abdias.", "Formale yfer Pro=", "phetañ Jonam.",
                         "prose", "[chapter heading: I]", "[ornate initial: E]Ita"])
    b_title = _ends_book(["Ending Prophetans / Abdias.", "Formale yfer Pro=", "prose", "Propheten Jonas"])
    b_216 = _ends_book(["IN Gud þinn.", "Ending Prophetans", "Amos.", "[blank paper, no legible text]",
                        "Formale y[?]er Pro", "[lower part of the display line]", "phetañ Abdias"])
    b_244 = _ends_book(["Ending Prophetans / Sachariæ.", "[ornate initial: F]ormale yfer Pro",
                        "[blank paper, no legible text]", "phetañ Malachiam.",
                        "[catchword, not body text] [HN]ebres[?]", "[blank paper, no legible text]"])
    b_cont = _ends_book(["text", "Ending Prophetans", "Amos.", "[catchword, not body text] Formale"])
    fail = 0
    for name, part, text, expect in cases:
        why = boundary_check(part, text)
        ok = not why
        flag = "ok" if ok == expect else "FAIL"
        fail += flag == "FAIL"
        print(f"{flag:4} {name}: {'PASS' if ok else 'REFUSE'} {why}")
    for name, got, expect in (("(b) text after colophon", b_bad, False), ("(b) colophon+catchword", b_good, True),
                              ("(b) PLANTED verse numeral after Ending", b_num, False),
                              ("(b) PLANTED Ending + 2 prose rows, no Formale", b_prose, False),
                              ("(b) PLANTED Formale BEFORE the colophon", b_before, False),
                              ("(b) PLANTED chapter heading in preface", b_chap, False),
                              ("(b) PLANTED Propheten title row", b_title, False),
                              ("(b) v2p216 shape (Ending/Amos./Formale)", b_216, True),
                              ("(b) v2p244 shape (Ending/Formale/catchword)", b_244, True),
                              ("(b) colophon continuation + catchword", b_cont, True)):
        flag = "ok" if (got is None) == expect else "FAIL"
        fail += flag == "FAIL"
        print(f"{flag:4} {name}: {got}")
    print("SELFTEST", "PASS" if not fail else f"FAIL ({fail})")
    return 1 if fail else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    reasons = boundary_check(sys.argv[1], Path(sys.argv[2]).read_text(encoding="utf-8"))
    print("BOOK-BOUNDARY", "PASS" if not reasons else "REFUSE", *reasons, sep="\n  ")
    sys.exit(1 if reasons else 0)
