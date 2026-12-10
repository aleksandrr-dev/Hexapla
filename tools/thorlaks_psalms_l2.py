"""Text-only adjudication for the two Psalms gutter looks."""
from collections import Counter
import json
import re
import unicodedata

from thorlaks_psalms import L3, TOKEN


def prompt_contract(page, forced, images):
    """Refuse a routed look unless both halves of each site reach its image list."""
    counts = Counter(path.name for path in images)
    missing = [f"line{n:02d}_{side}.png" for n in sorted(forced) for side in "LR"
               if counts[f"line{n:02d}_{side}.png"] != 1]
    if missing or not forced:
        raise ValueError(f"missing or ambiguous L2 half-crops: {', '.join(missing)}")
    lines = ", ".join(f"line{n:02d}" for n in sorted(forced))
    result = ("\n## Psalms gutter evidence (K439)\nRead the listed L/R gutter crops in the same "
              f"batch as the other composites. For each of {lines}, append one line to the "
              'first result chunk: L2 {"line":"lineNN","left":"whole left half",'
              '"right":"whole right half","last_left":"last left token","first_right":"first right token"}\n'
              "Transcribe each half independently from its named gutter crop. Preserve word order, "
              "punctuation and numerals. Use an empty field if illegible. Do not copy any other read.\n")
    if page in L3:
        n, _ = L3[page]
        result += (f"For line{n:02d}, put the right-half heading numeral in an additional JSON field "
                   '"heading" (empty if illegible). Treat that field independently of the L2 split. '
                   "Keep it separate from the right-half body transcription.\n")
    return result


def receipts(files):
    """Duplicate or malformed records do not attest a split."""
    result, seen = {}, set()
    for file in files:
        for line in file.read_text(encoding="utf-8").splitlines():
            if not line.startswith("L2 "):
                continue
            try:
                record = json.loads(line[3:])
                address = re.fullmatch(r"line(\d{2,3})", record["line"])
                if not address:
                    continue
                n = int(address[1])
                if n in seen:
                    result.pop(n, None)
                    continue
                seen.add(n)
                result[n] = record
            except (ValueError, TypeError, KeyError):
                continue
    return result


def structure(token):
    """Ignore letters and their combining marks while retaining each letter run."""
    if token.startswith("["):
        return token
    result = []
    letters = False
    for char in unicodedata.normalize("NFC", token):
        if char.isalpha() or (letters and unicodedata.category(char).startswith("M")):
            if not letters:
                result.append(None)
            letters = True
        else:
            letters = False
            result.append(char)
    return tuple(result)


def equivalent(tokens, read):
    if [structure(t) for t in tokens] != [structure(t) for t in read]:
        return False
    # Preserve the order of unchanged tokens even when other tokens differ.
    common = Counter(tokens) & Counter(read)
    def anchors(sequence):
        left = common.copy()
        answer = []
        for token in sequence:
            if left[token]:
                answer.append(token)
                left[token] -= 1
        return answer
    return anchors(tokens) == anchors(read)


def check_row(source, first, second):
    if first is None or second is None:
        return None, "missing or duplicate independent record"
    reads = {side: TOKEN.findall(source[side]) for side in "AB"}
    if not equivalent(reads["A"], reads["B"]):
        return None, "reads lack an agreed row sequence"
    edges, cuts = [], []
    for record in (first, second):
        fields = [record.get(k) for k in ("left", "right", "last_left", "first_right")]
        if not all(isinstance(t, str) and t.strip() and "[?]" not in t for t in fields):
            return None, "missing or illegible half/edge"
        left, right = map(TOKEN.findall, fields[:2])
        edge = left[-1], right[0]
        if edge != tuple(fields[2:]):
            return None, "claimed boundary disagrees with half transcript"
        if not all(equivalent(left + right, read) for read in reads.values()):
            return None, "halves change the agreed token sequence"
        edges.append(edge)
        cuts.append(len(left))
    if edges[0] != edges[1]:
        return None, "looks disagree on boundary"
    cut = cuts[0]
    pieces = {side: (" ".join(tokens[:cut]), " ".join(tokens[cut:]))
              for side, tokens in reads.items()}
    return pieces, "both looks attest the boundary"


def resolve(page, forced, first, second):
    result = {"page": page, "rows": {}, "settled": {}, "l3": None}
    for n, site in sorted(forced.items()):
        one, two = first.get(n), second.get(n)
        pieces, why = check_row(site["text"], one, two)
        address = str(n)
        result["rows"][address] = {"outcome": "PASS" if pieces else "FAIL", "reason": why}
        if pieces:
            result["settled"][address] = pieces
        else:
            result["rows"][address]["spanning"] = site["text"]
        if page in L3 and n == L3[page][0]:
            expected = L3[page][1]
            result["l3"] = ("PASS" if all(receipt and receipt.get("heading") == expected
                                          for receipt in (one, two))
                            else "FAIL")
            result["l3_finding"] = (f"line{n:02d} right: {expected}" if result["l3"] == "PASS"
                                    else f"line{n:02d} right: heading numeral not legible in the crop")
    return result

def continuity_deferral(data, page, side):
    """Defer physical-order run findings attributable to the gutter evidence."""
    from thorlaks_psalms import load_page, numbers, page_stream, placed

    geometry, reads = load_page(data, page)
    streams, forced, _, _, _ = page_stream(page, geometry, reads)
    rows = streams[side]
    read = reads[side]
    usable = {n for n, site in forced.items() if site["cut_x"] is not None}
    positions = {(n, v): key for key, n, v in placed(rows, read)}
    first_right = next((key for key, _, _ in placed(rows, read) if key[0] == 1), None)
    sequence_headings = [key for key, _, _, _, state in rows if state == "sequence"]

    def defer(before, previous, after, value):
        if {before, after} & usable:
            return "numeral endpoint is on an unresolved gutter row"
        start, end = positions.get((before, previous)), positions.get((after, value))
        if not start or not end:
            return None
        if value <= 3 and any(start < key < end for key in sequence_headings):
            return "ruling files the unresolved L3 heading by sequence"
        if value <= previous + 1:
            return None
        # At a left-to-right transition only the first placed right numeral
        # can have predecessors on gutter rows above it.
        if start[0] == end[0]:
            low = start[1]
        elif start[0] == 0 and end == first_right:
            low = float("-inf")
        else:
            return None
        possible = {v for n in usable if low <= geometry[n]["rect_pt"][1] <= end[1]
                    for v in numbers(read, n)}
        if set(range(previous + 1, value)) <= possible:
            return "all intervening numerals are tabled on unresolved gutter rows"
        return None

    return defer
