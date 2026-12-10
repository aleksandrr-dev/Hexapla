"""Text-only structure for the 1644 Psalter. Crop addresses remain physical."""
import csv
import difflib
import hashlib
import json
import math
import re
from copy import deepcopy
from pathlib import Path

HEAD = re.compile(r"\[chapter heading:\s*(?:Cap\.\s*)?([IVXLC]+)\.?\s*\]", re.I)
INIT = re.compile(r"\[ornate initial", re.I)
LINE = re.compile(r"^line(\d{2,3})\s*\|\s*(.*)$")
NUMROW = re.compile(r"^line(\d{2,3})\s*\|\s*(\d{1,3})(\[\?\])?[^|]*\|\s*(.*)$")
RUNHEAD = "[running head, not body text]"
CATCH = re.compile(r"\[(?:catchword(?:, not body text)?|signature[^\]]*)\]", re.I)
SKIP = re.compile(r"^\[(catchword|running head|signature|blank|page|foot)", re.I)
TOKEN = re.compile(r"\[[^\]]+\]|\S+")
F1 = (546, "B", 82, 2)
L3 = {546: (101, "CXI"), 559: (1, "CXXXIX")}
L2_QUARANTINE = "K439 L2 quarantine; merge-blocked"
MAIN_SETTLED = "dz14-K443"
MAIN_SETTLED_PAGES = (492, 493, 494, 512, 522, 538, 540, 543, 552, 554)
KIT = "ot_psalms_c4"
PAGES = range(489, 565)
R11_RECEIPT_PAGES = {505, 519, 523}

# The corpus verifier records the corresponding evidence and merge scope.
PENDING = {}
# Q01 RULED dz5 2026-12-04 (Opus main): p489 line53 is col R at y 18.9-34.1 pt = the same band as line00 (the left
# running head), i.e. the right half of the running head «Psalltare»; THORLAKS_CONVENTIONS psalm-heading row: running
# heads (`Psalltare CCLV`) are never verse text. Apparatus, out of Psalm 2:8. Undo: restore PENDING = {(489, 53): "Q01"}.
RULED_APPARATUS = {(489, 53): "running head right half (Q01 ruled dz5 2026-12-04, apparatus, in no verse)"}
OPENING_SITES = {
    22: (497, 99, "ONE-SIDED"),
    40: (508, 19, "ONE-SIDED"),
    60: (517, 76, "L1"),
    66: (520, 8, "F2"),
    72: (524, 1, "L2"),
    82: (531, 1, "L2"),
    105: (542, 1, "L2"),
}


def roman(label):
    values = [{"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}[c] for c in label.upper()]
    return sum(-v if i + 1 < len(values) and v < values[i + 1] else v for i, v in enumerate(values))


def section_rows(files):
    lines, nums, inits = {}, {}, set()
    for file in files:
        section = ""
        for raw in file.read_text(encoding="utf-8").splitlines():
            if raw.startswith("## "):
                section = raw[3:].strip().upper()
            elif section == "LINES" and (row := LINE.fullmatch(raw)):
                n, text = int(row[1]), row[2].strip()
                if n in lines:
                    raise ValueError(f"{file}: duplicate line{n:02d}")
                lines[n] = text
            elif section == "NUMERALS" and (row := NUMROW.fullmatch(raw)):
                n, v = int(row[1]), int(row[2])
                nums[n, v] = n, v, bool(row[3]), row[4].strip()
            elif section == "INITIALS" and (row := LINE.fullmatch(raw)):
                inits.add(int(row[1]))
    return {"lines": lines, "nums": sorted(nums.values()), "inits": inits}


def staged_files(data, page, side):
    tag = "CROP_READ" if side == "A" else "CROP_READB"
    folder = data / f"_work/_scratch/deu_common/lean_p{page}/read{side}"
    files = sorted(folder.glob(f"*_{tag}_CHUNK*.md"),
                   key=lambda f: int(re.search(r"CHUNK(\d+)\.md$", f.name)[1]))
    if not files:
        raise FileNotFoundError(f"{folder}/*_{tag}_CHUNK*.md")
    return files


def load_page(data, page, files=None, kit=KIT):
    geometry = {}
    path = data / f"research/_prep/{kit}/p{page}/columns.json"
    for row in json.loads(path.read_text(encoding="utf-8"))["lines"]:
        n = int(row["line"][4:])
        if n in geometry:
            raise ValueError(f"{path}: duplicate {row['line']}")
        geometry[n] = row
    files = files if files is not None else {s: staged_files(data, page, s) for s in "AB"}
    reads = {s: section_rows(files[s]) for s in "AB"}
    for s, read in reads.items():
        if read["lines"].keys() != geometry.keys():
            raise ValueError(f"p{page} read {s}: crop census differs from {path}")
    return geometry, reads


def pos(text, numeral):
    match = re.search(r"(?<![\w\d])%d(?:\[\?\])?(?!\d)" % numeral, text)
    return None if match is None else match.start()


def numbers(read, line):
    return [v for n, v, _, _ in read["nums"] if line == n]


def centre(row):
    return (row["rect_pt"][1] + row["rect_pt"][3]) / 2


def cut_coordinate(geometry, line):
    row = geometry[line]
    y = centre(row)
    candidates = [r for r in geometry.values() if r["col"] == "L"
                  and type(r.get("cut_pt")) in (int, float)]
    if not candidates:
        return None
    cut = min(candidates, key=lambda r: (abs(centre(r) - y), centre(r)))["cut_pt"]
    x0, _, x1, _ = row["rect_pt"]
    return cut if x0 < cut < x1 else None


def pixel_cut(rect, cut, width):
    x0, _, x1, _ = rect
    if not x0 < cut < x1 or width < 2:
        raise ValueError("gutter or crop width out of range")
    return min(width - 1, max(1, math.floor((cut - x0) * width / (x1 - x0) + 0.5)))


def contained(geometry):
    for n, row in sorted(geometry.items()):
        x0, y0, x1, y1 = row["rect_pt"]
        for h, head in sorted(geometry.items()):
            if n == h:
                continue
            a, b, c, d = head["rect_pt"]
            if a - .05 <= x0 and b - .05 <= y0 and c + .05 >= x1 and d + .05 >= y1:
                yield n, h


def normalize_heads(page, geometry, reads):
    receipts = []
    for n, h in contained(geometry):
        def plain(text):
            return re.sub(r"\s+|\[\?\]", "", text.removeprefix(RUNHEAD)).casefold()

        if any(not r["lines"][h].startswith(RUNHEAD) or numbers(r, h) or HEAD.search(r["lines"][h])
               for r in reads.values()):
            continue
        texts = {s: r["lines"][n].removeprefix(RUNHEAD).strip() for s, r in reads.items()}
        finding = (f"line{n:02d} contained in line{h:02d} running head: "
                   f"A={texts['A']} | B={texts['B']} (apparatus, in no verse)")
        c = {s: plain(r["lines"][n]) in plain(r["lines"][h]) for s, r in reads.items()}
        d = {s: not (numbers(r, n) or HEAD.search(r["lines"][n]) or re.search(r"\d", texts[s]))
             for s, r in reads.items()}
        ok = all(c.values()) and all(d.values())
        for s, r in reads.items():
            prior = r["lines"][n]
            if ok and not prior.startswith(RUNHEAD):
                r["lines"][n] = f"{RUNHEAD} {prior}".rstrip()
            after = r["lines"][n]
            receipts.append((page, n, h, s, prior, after, True, True, c[s], d[s],
                             ("yes" if prior != after else "no-op") if ok else "HOLD", finding))
    return receipts


def adjacent_values(geometry, read, line, col):
    """Find nearest placed numeral-bearing rows either side, stopping at headings."""
    key = lambda n: (geometry[n]["rect_pt"][1], n)
    y = key(line)
    placed = sorted((n for n in read["lines"] if geometry[n]["col"] == col), key=key)
    before = [n for n in placed if key(n) < y]
    after = [n for n in placed if key(n) > y]
    result = []
    for order, reverse in ((reversed(before), True), (iter(after), False)):
        value = None
        for n in order:
            text = read["lines"][n]
            nums = inline_numbers(read, n, text)
            headings = list(HEAD.finditer(text))
            if headings:
                edge = headings[-1].end() if reverse else headings[0].start()
                nums = [v for v in nums if (pos(text, v) >= edge if reverse else pos(text, v) < edge)]
            if nums:
                value = nums[-1 if reverse else 0]
                break
            if headings:
                break
        result.append(value)
    return result


def inline_numbers(read, line, text):
    return sorted((v for v in numbers(read, line) if pos(text, v) is not None), key=lambda v: pos(text, v))


def split_row(geometry, reads, line):
    texts = {s: read["lines"][line] for s, read in reads.items()}
    if cut_coordinate(geometry, line) is None:
        return {}, "cut outside crop or missing"
    headings = {s: list(HEAD.finditer(t)) for s, t in texts.items()}
    if any(headings.values()):
        if all(len(headings[s]) == 1 and headings[s][0].end() == len(texts[s])
               and headings[s][0].start() > 0 for s in "AB"):
            a, b = headings["A"][0], headings["B"][0]
            if a[1] == b[1]:
                return {s: (texts[s][:headings[s][0].start()].strip(), headings[s][0][0])
                        for s in "AB"}, "heading"
        return {}, "heading branch disagrees or tag not terminal"
    a, b = (list(TOKEN.finditer(texts[s])) for s in "AB")
    if [x[0] for x in a] != [x[0] for x in b]:
        return {}, "token sequences differ; no terminal heading"
    neighbors = {s: {c: adjacent_values(geometry, reads[s], line, c) for c in "LR"} for s in "AB"}
    valid = []
    for index, (left, right) in enumerate(zip(a, a[1:])):
        pieces = texts["A"][:left.end()], texts["A"][right.start():]
        good = True
        for s in "AB":
            for col, text in zip("LR", pieces):
                before, after = neighbors[s][col]
                seq = ([before] if before is not None else []) + inline_numbers(reads[s], line, text)
                if after is not None:
                    seq.append(after)
                good &= all(v == u + 1 for u, v in zip(seq, seq[1:]))
        if good:
            valid.append((index, left.end(), right.start()))
    if len(valid) != 1:
        return {}, f"numeral continuity: {len(valid)} cuts"
    index, end, start = valid[0]
    b_end, b_start = b[index].end(), b[index + 1].start()
    return {"A": (texts["A"][:end], texts["A"][start:]),
            "B": (texts["B"][:b_end], texts["B"][b_start:])}, "numeral continuity"


def page_stream(page, geometry, reads, *, normalize=True, r7=True, settled=None, l3=None):
    """Return provisional streams, forced sites, apparatus, and normalization receipts."""
    receipts = normalize_heads(page, geometry, reads) if normalize else []
    order = {s: [] for s in "AB"}
    forced, splits, apparatus = {}, {}, {}
    last = max(geometry)

    def place(side, n, col, text, state="placed", offset=0):
        y = geometry[n]["rect_pt"][1]
        order[side].append((("LRF".index(col), y, n, offset), n, col, text, state))

    for n, row in sorted(geometry.items()):
        texts = {s: r["lines"][n] for s, r in reads.items()}
        if (page, n) in PENDING:
            apparatus[n] = f"PENDING_MAIN {PENDING[page, n]} A={texts['A']} | B={texts['B']}"
            continue
        if (page, n) in RULED_APPARATUS:
            apparatus[n] = f"{RULED_APPARATUS[page, n]}: A={texts['A']} | B={texts['B']}"
            continue
        if (page, n) == (526, 37):
            texts = {s: t.removeprefix("Neginoth ") for s, t in texts.items()}
        if (page, n) == (512, 103) and all(CATCH.sub("", t).strip() == "L" for t in texts.values()):
            for s in "AB":
                place(s, n, "F", "[chapter heading: L]")
            continue
        if page == 564 and 55 <= n <= 60 and row["rect_pt"][1] > geometry[54]["rect_pt"][1]:
            clean = all(not numbers(reads[s], n) and not HEAD.search(t) for s, t in texts.items())
            verified = (all(" ".join(t.split()) == "Ender Psalltarans" for t in texts.values()) if n == 55
                        else all(not t or re.search(r"ornament|no text|tailpiece", t, re.I) for t in texts.values()))
            if clean and verified:
                apparatus[n] = "colophon (apparatus, in no verse): Ender Psalltarans" if n == 55 else "tailpiece ornament, no text"
                continue
        if all(not t or SKIP.match(t) for t in texts.values()) and (page, n) != (550, 104):
            if any(texts.values()):
                for s, t in texts.items():
                    place(s, n, "L" if row["col"] != "R" else "R", t, "apparatus")
            continue
        if (page, n) == (550, 104):
            if not r7:
                continue
            above = max((item for item in order["A"] if item[2] == "L"), default=None)
            if (above and above[1] == 103 and (103 in forced or settled and 103 in settled)
                    and cut_coordinate(geometry, n) is not None
                    and all(t.count("[catchword, not body text]") == 1
                            and all(part.strip() for part in t.split("[catchword, not body text]"))
                            for t in texts.values())):
                for s, t in texts.items():
                    body, catch = t.split("[catchword, not body text]")
                    place(s, n, "L", body.strip(), "foot-prefix")
                    apparatus[n] = "catchword: " + catch.strip()
                continue
        unruled_foot = n == last and (page, n) != (550, 104)
        if row["col"] == "full" and (not unruled_foot or any(
                (tag := CATCH.search(t)) and tag[0].lower().startswith("[catchword") and t[:tag.start()].strip()
                for t in texts.values())):
            if unruled_foot:
                pieces, reason = None, "unruled full-width foot prefix"
            else:
                pieces, reason = ((settled[n], "L2") if settled and n in settled
                                  else split_row(geometry, reads, n))
            if pieces:
                splits[n] = (pieces, reason)
                for s in "AB":
                    for c, part in zip("LR", pieces[s]):
                        if c == "R" and L3.get(page, (None,))[0] == n and l3 is not None:
                            expected = L3[page][1]
                            tag = f"[chapter heading: {expected}]" if l3 else f"[chapter heading: SEQUENCE {roman(expected)}]"
                            part = tag + " " + HEAD.sub("", part).strip()
                        place(s, n, c, part, "split")
                continue
            forced[n] = {"reason": reason, "cut_x": cut_coordinate(geometry, n),
                         "look": "L2+L3" if (page, n) in {(546, 101), (559, 1)} else "L2",
                         "text": texts}
            for s, t in texts.items():
                # Pending column ownership may not create a spurious left-stream heading.
                if (page, n) in {(546, 101), (559, 1)}:
                    heading = 111 if page == 546 else 139
                    t = HEAD.sub("", t).strip()
                    tag = (f"[chapter heading: {L3[page][1]}]" if l3
                           else f"[chapter heading: SEQUENCE {heading}]")
                    place(s, n, "R", tag, "sequence", -1)
                place(s, n, "L", t, "forced")
            continue
        for s, t in texts.items():
            if m := CATCH.search(t):
                apparatus[n] = t[m.start():]
                t = t[:m.start()].strip()
            place(s, n, "R" if row["col"] == "R" else "L", t)
    for n, h in contained(geometry):
        if any(r[1] == n and r[10] == "HOLD" for r in receipts):
            apparatus[n] = f"CONTAINMENT_HOLD line{n:02d} in line{h:02d}"
    return {s: sorted(rows) for s, rows in order.items()}, forced, splits, apparatus, receipts


# Opening shape derived from s18z15/opening_account.py, independent of the fixture TSV.
def nums_on(data, p, n):
    return [(v, h, w) for (ln, v, h, w) in data[p]["nums"] if ln == n]

def numpos(text, v):
    m = re.search(r"(?<![\w\d])%d(?:\[\?\])?(?![\d])" % v, text)
    return m.start() if m else None

def account(data, ps, rec, xinit=frozenset()):
    items = [it for it in rec["items"] if INIT.search(it[3]) or not re.fullmatch(r"\[[^\]]*\]", it[3].strip())]
    allnums = []
    for idx, (p, n, piece, t, span, after_tag) in enumerate(items):
        for v, h, w in nums_on(data, p, n):
            pos = numpos(t, v)
            if after_tag and pos is None:
                continue  # numeral of a heading row that sits before the tag: previous psalm
            allnums.append((idx, pos or 0, v, h))
    allnums.sort()
    r = dict(head="p%d/line%02d%s" % (rec["head"][0], rec["head"][1], "R" if rec["head"][2].startswith("R") else ""),
             head_kind=rec["head"][3], last=max((v for i, _, v, _ in allnums if not items[i][4]), default=0),
             span_nums=" ".join("p%d/line%02d:%d" % (items[i][0], items[i][1], v) for i, _, v, _ in allnums if items[i][4]),
             span_any=any(it[4] for it in items), why="", k=0, U=-1, title="", title_ref="", body="", title_rows=-1,
             body_numbered="", tnums="", cls="HOLD_SHAPE", open_span=False)
    if not allnums:
        r["why"] = "no numeral"; return r
    def strip_init(t):
        return re.sub(r"\[ornate initial[^\]]*\]\s*", "", t).strip()
    def num_only(i):
        return re.fullmatch(r"\d{1,3}(\[\?\])?", strip_init(items[i][3])) is not None
    first_num_idx = allnums[0][0]
    marked = [i for i, it in enumerate(items) if (INIT.search(it[3]) or (it[1] in data[it[0]]["inits"] and not it[5])
                                                   or (it[0], it[1]) in xinit)]
    body, how = (marked[0], "initial") if marked else (None, "")
    if marked and (items[body][0], items[body][1]) in xinit and not INIT.search(items[body][3]):
        how = "initial from the other read"
    if body is None:  # fallback: a line opening on a lost capital «[?]», before any body numeral
        lost = [i for i, it in enumerate(items[:12]) if it[3].lstrip().startswith("[?]")]
        if lost:
            body, how = lost[0], "lost-capital [?]"
    if body is None:  # fallback: the first crop after a title line that OPENS on a printed numeral
        lead = [i for i, it in enumerate(items[:12]) if i > 0 and re.match(r"^\d{1,3}(?!\d)", it[3].lstrip())]
        if lead:
            body, how = lead[0], "numeral-led line"
    if body is not None and body > 0 and num_only(body - 1):
        body -= 1  # «2» set on its own crop beside a two-line initial (Ps 5 B)
    if body is None:
        r["why"] = "no body-opening marker"; return r
    r["why"] = "" if how == "initial" else "body by " + how
    bt = strip_init(items[body][3])
    bodynums = [(i, pos, v) for i, pos, v, _ in allnums if i >= body]
    body_numbered = bool(bodynums) and bodynums[0][0] == body and re.match(r"^%d(?!\d)" % bodynums[0][2], bt) is not None
    if not body_numbered and bodynums and bodynums[0][0] == body + 1 and num_only(body):
        body_numbered = True
    tnums = [(i, pos, v) for i, pos, v, _ in allnums if i < body]
    title_items = items[:body]
    title_unnum_start = bool(title_items) and (not tnums or tnums[0][0] > 0 or tnums[0][1] > 0)
    starts = (1 if title_unnum_start else 0) + len(tnums) + (0 if body_numbered else 1)
    kb = bodynums[0][2] if bodynums else 0
    if not kb:
        r["why"] += "; no body numeral"; cls = "HOLD_SHAPE"
    elif not title_items:
        cls = "NO_TITLE" if starts == kb - 1 else "HOLD_SHAPE"
    elif tnums and [v for _, _, v in tnums] != list(range(tnums[0][2], tnums[0][2] + len(tnums))):
        cls = "HOLD_SHAPE"; r["why"] += "; title numerals not a run"
    elif starts == kb - 1:
        cls = "OWN_ROWS"
    elif starts == kb and not body_numbered and tnums:
        cls = "INSIDE_JOIN"   # Q1-6: the body opening continues the row a title numeral started
    elif starts == kb and not body_numbered and not tnums and kb == 2:
        cls = "HEAD_OF_V1"    # Q1-3 / Q1-4
    else:
        cls = "HOLD_SHAPE"
    title_starts = (1 if title_unnum_start else 0) + len(tnums)
    title_rows = {"OWN_ROWS": title_starts, "INSIDE_JOIN": title_starts - 1, "HEAD_OF_V1": 0, "NO_TITLE": 0}.get(cls, -1)
    k = allnums[0][2]
    r.update(cls=cls, k=k, U=starts, kb=kb, body_numbered="yes" if body_numbered else "no", title_rows=title_rows,
             tnums=" ".join(str(v) for _, _, v in tnums),
             title=" / ".join(it[3] for it in title_items)[:160],
             title_ref=",".join("p%d/line%02d%s" % (it[0], it[1], "R" if it[2].startswith("R") else "") for it in title_items),
             body="p%d/line%02d%s" % (items[body][0], items[body][1], "R" if items[body][2].startswith("R") else ""),
             open_span=any(it[4] for it in items[:max(first_num_idx, body) + 1]),
             edge_span=any(it[4] and it[2] == "W" for it in items[:body + 1]))  # unsplit whole crop only
    return r

def ref(page, line, col="L"):
    return f"p{page}/line{line:02d}" + ("R" if col == "R" else "")


def f1_parts(text, word):
    pattern = r"(?<!\S)2(?:\[\?\])?(?!\d)\.?\s+(?=" + re.escape(word) + r"(?=\s|$))"
    hits = list(re.finditer(pattern, text))
    if len(hits) != 1:
        raise ValueError("p546 line82: cannot void exact inline F1 numeral")
    marker = hits[0]
    return text[:marker.start()].rstrip(), text[marker.end():]


def main_settled_path(data, page):
    return data / f"_work/_scratch/deu_common/lean_p{page}/psalms_l2_main_settled.json"


def main_settled_source(page):
    return f"_work/_scratch/dz12/looks/p{page}_LOOK_RESULT.md"


def main_settled_record(data, page, forced):
    """Build the carrier from the source bytes and the unsplit page's forced rows."""
    if page not in MAIN_SETTLED_PAGES or not forced or any(
            site["look"] != "L2" for site in forced.values()):
        raise ValueError("page has no in-scope forced L2 rows")
    source = main_settled_source(page)
    raw = (data / source).read_bytes()
    rows = {}
    for line in raw.decode("utf-8").splitlines():
        if not line.lstrip().startswith("L2 |"):
            continue
        match = re.fullmatch(r"L2 \| line(\d{2,3}) \| left: ([^|]+) \| right: ([^|]+)"
                             r" \| last_left: [^|]+ \| first_right: [^|]+", line.strip())
        if not match:
            raise ValueError("malformed L2 record")
        n, left, right = int(match[1]), match[2], match[3]
        if n not in forced or str(n) in rows:
            raise ValueError(f"unexpected or duplicate L2 record for line{n:02d}")
        if any(not piece.strip() or "[PENDING" in piece.upper() for piece in (left, right)):
            raise ValueError(f"empty or pending piece for line{n:02d}")
        rows[str(n)] = {"left": left, "right": right}
    missing = sorted(set(forced) - {int(n) for n in rows})
    if missing:
        raise ValueError("missing L2 record for " + ", ".join(f"line{n:02d}" for n in missing))
    return {"page": page, "ruling": MAIN_SETTLED, "source": source,
            "sha256": hashlib.sha256(raw).hexdigest(), "rows": rows}


def load_main_settled(data, page, forced):
    """An absent or invalid carrier leaves the full baseline forced set intact."""
    try:
        record = json.loads(main_settled_path(data, page).read_text(encoding="utf-8"))
        if record == main_settled_record(data, page, forced):
            return record
    except (OSError, ValueError):
        pass
    return None


def corpus(data, *, replace=None, normalize=True, resolution=None,
           main_settled_page=None, main_settled_sha256=None):
    """Do not consult an opening fixture to decide a reading."""
    raw = {s: {} for s in "AB"}
    pages = {}
    readings = {s: {} for s in "AB"}
    for p in PAGES:
        geometry, reads = load_page(data, p)
        if replace:
            replace(p, geometry, reads)
        result = resolution if resolution and resolution["page"] == p else None
        source_reads = deepcopy(reads) if (p == main_settled_page and not result
                                           and main_settled_path(data, p).is_file()) else None
        streams, forced, splits, apparatus, receipts = page_stream(
            p, geometry, reads, normalize=normalize,
            settled={int(n): pieces for n, pieces in result["settled"].items()} if result else None,
            l3=result["l3"] == "PASS" if result and p in L3 else None)
        if (source_reads and (main := load_main_settled(data, p, forced))
                and main_settled_sha256 in (None, main["sha256"])):
            settled = {int(n): {s: (row["left"], row["right"]) for s in "AB"}
                       for n, row in main["rows"].items()}
            streams, forced, splits, apparatus, receipts = page_stream(
                p, geometry, source_reads, normalize=normalize, settled=settled)
            reads = source_reads
            for n in settled:
                splits[n] = (splits[n][0], MAIN_SETTLED)
        pages[p] = (geometry, streams, forced, splits, apparatus, receipts)
        for s in "AB":
            raw[s][p] = reads[s]
            readings[s][p] = streams[s]
    # F1 is a hole in B's evidence. Keep its exact address separate from witnessed numerals.
    p, s, n, v = F1
    read = raw[s][p]
    hits = [row for row in read["nums"] if row[:2] == (n, v)]
    if len(hits) != 1:
        raise ValueError(f"{ref(p, n)}: missing exact F1 numeral")
    read["nums"].remove(hits[0])
    for i, (key, line, col, text, state) in enumerate(readings[s][p]):
        if line == n:
            text = " ".join(f1_parts(text, hits[0][3]))
            readings[s][p][i] = key, line, col, text, state
    return raw, pages


def heading(text):
    if match := HEAD.search(text):
        return roman(match[1]), match
    if match := re.fullmatch(r"\[chapter heading: SEQUENCE (\d+)\]", text):
        return int(match[1]), match
    return None, None


def opening_records(raw, pages, kjv=None, *, f1_hole=True):
    result = {}
    contents = {}
    for s in "AB":
        recs = {}
        current = None
        initials = set()
        for p, (geo, streams, _, _, _, _) in pages.items():
            for _, n, col, text, state in streams[s]:
                if not text or state == "apparatus":
                    continue
                num, tag = heading(text)
                if tag:
                    if num == current:
                        continue
                    current = num
                    recs[num] = {"head": (p, n, col, state), "items": []}
                    text = text[tag.end():].strip()
                if not text or current is None:
                    continue
                piece = "W" if state == "forced" else col
                recs[current]["items"].append((p, n, piece, text, state == "forced", tag is not None))
                other = raw["B" if s == "A" else "A"][p]["lines"].get(n, "")
                if geo[n]["col"] != "full" and INIT.search(other) and not INIT.search(text):
                    def clean(t):
                        return re.sub(r"\[ornate initial[^\]]*\]|\[\?\]|\s+", "", t)
                    if difflib.SequenceMatcher(None, clean(text), clean(other)).ratio() >= .8:
                        initials.add((p, n))
        result[s] = {}
        contents[s] = recs
        for ps, rec in recs.items():
            outcome = account(raw[s], ps, rec, initials)
            if ps == 110 and s == "B" and f1_hole:
                outcome.update(cls="ONE-SIDED_F1", kb="VOID:p546/line82", title_rows="ONE-SIDED_F1")
            if ps == 137 and not r6(pages[559], {t: raw[t][559] for t in "AB"}):
                outcome.update(cls="PENDING_L2", kb="p559/line01", title_rows="PENDING_L2")
            if kjv is not None:
                outcome["diff"] = outcome["last"] - kjv[ps]
            result[s][ps] = outcome
    return result, contents


def placed(rows, read):
    for key, n, col, text, state in rows:
        if state not in {"placed", "split", "foot-prefix"} or not text:
            continue
        for v in inline_numbers(read, n, text) if state == "split" else numbers(read, n):
            yield key, n, v


def r6(page_data, reads):
    geo, streams, forced, _, _, _ = page_data
    if 1 not in forced or cut_coordinate(geo, 1) is None:
        return False
    first = {}
    for s in "AB":
        m = re.match(r"^(\d+)(?:\[\?\])?(?=\s|$)", forced[1]["text"][s])
        if not m:
            return False
        n = int(m[1])
        subsequent = next((v for k, line, v in placed(streams[s], reads[s]) if k[0] == 0 and line != 1), None)
        if subsequent != n + 1:
            return False
        first[s] = n
    return first["A"] if first["A"] == first["B"] else False


def seed(raw, pages, page, witness=None, *, provisional=False):
    geo, streams, forced, _, _, _ = pages[page]
    info = dict(H_row="-", page_class="ORDINARY", c=None, P=None, seed=None, f=None, outcome="", receipt=[])

    def hold(reason):
        return {**info, "outcome": reason}

    blocks = []
    reads = {s: raw[s][page] for s in "AB"}
    first = {s: next((x for x in placed(streams[s], reads[s]) if x[0][0] == 0), None) for s in "AB"}
    if not first["A"] or first["A"] != first["B"]:
        return hold("PENDING_SEED: A/B differ on first placed left numeral")
    f_key, f_line, f = first["A"]
    info["f"] = f"{f}@line{f_line:02d}"
    shapes, chapters = {}, {}
    for s in "AB":
        rows = streams[s]
        left = [r for r in rows if r[0][0] == 0 and r[4] != "apparatus"]
        h = next((r for r in left if HEAD.search(r[3])), None)
        above = h and h[0] < f_key
        body = above and any(k < h[0] and re.sub(r"\[\?\]|\s+", "", t) for k, _, _, t, _ in left)
        shapes[s] = ("CONTINUATION" if body else "NO-BODY" if above else "ORDINARY", h[1] if h else None)
        chapters[s] = next((heading(t)[0] - 1 for _, _, _, t, state in rows
                            if state != "apparatus" and heading(t)[0] is not None), None)
    if shapes["A"] != shapes["B"]:
        return hold("PENDING_SEED: A/B differ on H or on body above H")
    if chapters["A"] != chapters["B"]:
        return hold("PENDING_SEED: A/B differ on chapter")
    cl, h = shapes["A"]
    c = chapters["A"]
    if c is None:
        for prev in range(page - 1, 488, -1):
            chap = [next((heading(t)[0] for _, _, _, t, state in reversed(pages[prev][1][s])
                          if state != "apparatus" and heading(t)[0] is not None), None) for s in "AB"]
            if chap[0] == chap[1] and chap[0] is not None:
                c = chap[0]
                break
            if chap[0] != chap[1]:
                return hold("PENDING_SEED: preceding heading differs between A and B")
    info.update(H_row=f"line{h:02d}" if h is not None else "-", page_class=cl, c=c)
    if page in {513, 547}:
        return hold("PENDING_SEED: T65A HOLD retained for untagged contextual heading (R15)")
    expected = f
    if cl == "CONTINUATION":
        if page - 1 not in pages:
            return hold("PENDING_SEED: preceding page absent")
        pg, prev, prev_forced, _, _, _ = pages[page - 1]
        last = {s: list(placed(prev[s], raw[s][page - 1])) for s in "AB"}
        if any(not r for r in last.values()) or last["A"][-1] != last["B"][-1]:
            return hold("PENDING_SEED: A/B differ on P")
        pk, pl, pv = last["A"][-1]
        for s in "AB":
            headings = [(k, heading(t)[0]) for k, _, _, t, state in prev[s]
                        if state != "apparatus" and heading(t)[0] is not None]
            if any(k > pk for k, _ in headings) or headings and headings[-1][1] != c:
                return hold("PENDING_SEED: preceding page heading disagrees with c")
            if any(pg[n]["rect_pt"][1] > pg[pl]["rect_pt"][1] and numbers(raw[s][page - 1], n)
                   for n in prev_forced):
                return hold("PENDING_SEED: numeral-bearing forced row below P")
            if witness is not None and witness[page - 1][s] != (c, pv, pl):
                return hold("PENDING_SEED: P differs from T65A witness")
        info["P"] = f"{c}:{pv}@p{page-1}/line{pl:02d}"
        expected = pv + 1
        info["receipt"].append(f"seed-from-prev {c}:{expected} (continues {info['P']}; f {info['f']} after heading line{h:02d})")
    for n, row in forced.items():
        y = geo[n]["rect_pt"][1]
        if y >= f_key[1]:
            continue
        if page == 559 and n == 1 and (value := r6(pages[page], reads)):
            expected = value
            info["receipt"].append(f"seed-from-R6 {value}@line01 (unsplit forced site; R6 opening numeral; row stays L2+L3, merge-blocked)")
            continue
        nums = sorted({v for s in "AB" for v in numbers(reads[s], n)})
        above = cl == "CONTINUATION" and y < geo[h]["rect_pt"][1]
        forbidden = expected if above else f - 1
        if forbidden in nums or any(HEAD.search(t) for t in row["text"].values()):
            offender = str(forbidden) if forbidden in nums else "heading"
            block = f"PENDING_L2: {offender}@line{n:02d}"
            if not provisional:
                return hold(block)
            blocks.append(block)
            info["receipt"].append(f"seed-provisional {block} (forced row excluded, merge-blocked)")
        for v in nums:
            if provisional and v == forbidden:
                continue  # already recorded as a seed-provisional block
            why = "; != P+1" if above else ""
            info["receipt"].append(f"seed-excluded {v}@line{n:02d} (unsplit forced site, pending L2{why})")
    if c is None:
        return hold("PENDING_SEED: no preceding chapter evidence")
    return {**info, "seed": (c, expected), "outcome": "PROVISIONAL_L2" if blocks else "ACCEPTED"}


def title_records(account_by_read, contents, pages, side=None):
    primary = side or "A"

    def pending_address(refs):
        return next((address for address in refs
                     if (m := re.fullmatch(r"p(\d+)/line(\d+)R?", address))
                     and int(m[2]) in pages[int(m[1])][2]), None)

    for ps, result in sorted(account_by_read[primary].items()):
        if not result["title_ref"]:
            continue
        items = contents[primary][ps]["items"]
        refs = result["title_ref"].split(",")
        texts = [t for p, n, col, t, *_ in items if ref(p, n, col) in refs]
        pending = pending_address(refs)
        if side is None and pending is None and ps in {11, 26, 50, 69, 85}:
            # The shared title list must carry a forced title address from either read.
            pending = pending_address(account_by_read["B"][ps]["title_ref"].split(","))
            if pending:
                refs.append(pending)
        if ps == 107:
            kind = "apparatus (Q1-10), in no verse"
        elif result["tnums"].split()[:1] == ["1"]:
            kind = "numbered 1"
        elif result["cls"] in {"OWN_ROWS", "INSIDE_JOIN"}:
            kind = "unnumbered own verse"
        elif re.match(r"Haleluia", result["title"], re.I):
            kind = "alleluia"
        else:
            kind = "head of v1"
        carries = "yes" if "2" in result["tnums"].split() else "no"
        text = f"PENDING_L2 {pending}" if pending else " ".join(texts)
        yield ps, ",".join(refs), kind, carries, text


def prepared_stitch(raw, pages, records, page, side, *, apparatus_override=True):
    geo, streams, forced, splits, apparatus, receipts = pages[page]
    findings = [f"line{n:02d} {text}" for n, text in sorted(apparatus.items())]
    starts = {}
    for ps, opening in records[side].items():
        address = opening["body"]
        m = re.fullmatch(r"p(\d+)/line(\d+)(R?)", address)
        if (m and int(m[1]) == page and opening["cls"] == "OWN_ROWS"
                and opening["body_numbered"] == "no" and opening["kb"] > 1):
            starts[int(m[2]), "R" if m[3] else "L"] = opening["kb"] - 1
    segs = []
    for key, n, col, text, state in streams[side]:
        if apparatus_override and page == 544 and 32 <= n <= 36:
            continue
        if state == "forced":
            findings.append(f"FORCED {ref(page, n)} {forced[n]['look']} {forced[n]['reason']}")
            if (page, n) == (559, 1):
                detected = r6(pages[page], {s: raw[s][page] for s in "AB"})
                text = f"{detected} [PENDING_L2]" if detected else "[PENDING_L2]"
            else:
                text = "[PENDING_L2]"
        if (page, side, n) == F1[:3]:
            source = raw[side][page]["lines"][n]
            before, after = f1_parts(source, "DROTTiñ")
            if before:
                segs.append((n, before, None))
            segs.append((n, after, 2))
            continue
        boundary = starts.get((n, col))
        segs.append((n, text, boundary))
    if page == 544 and apparatus_override:
        evidence = {s: " ".join(raw[s][page]["lines"][n] for n in range(32, 37)) for s in "AB"}
        findings.append(f"p544/line32-line36 apparatus (Q1-10), in no verse: A={evidence['A']} | B={evidence['B']}")
    for ps, (p, n, reason) in OPENING_SITES.items():
        if p == page and n not in forced:
            findings.append(f"FORCED {ref(page, n)} {reason} Psalm {ps} opening finding")
    if page == 546:
        findings.append("FORCED p546/line82 F1 ONE-SIDED_F1 (read A alone)")
    return segs, findings


def read_tsv(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source, delimiter="\t"))


def forced_sites(*texts):
    """Deduplicate physical sites across both reads and all ruling labels."""
    sites = {}
    for text in texts:
        findings = text.partition("## FINDINGS\n")[2].split("\n## ", 1)[0]
        for line in findings.splitlines():
            match = re.match(r"- (FORCED (p\d+/line\d+)\b.*)", line)
            if match:
                sites.setdefault(match[2], match[1])
    return tuple(sites[k] for k in sorted(sites))


def seed_witness(data):
    path = data / "_work/_scratch/s18z14/q1/T65A_out/SEEDS.tsv"
    witness = {}
    for row in read_tsv(path):
        p = int(row["page"].lstrip("p"))
        witness[p] = {}
        for side in "AB":
            match = re.fullmatch(r"(\d+):(\d+)@line(\d+)", row[f"{side}_last_placed_printed"])
            witness[p][side] = tuple(map(int, match.groups())) if match else None
    return witness
