"""Bulgarian Bible, Tsarigrad (Constantinople) 1871: the Old Testament of the app asset.

Public domain by age. Our own transcription, read from the scan of the 1871
print; no digital text was copied. Source: page records in
Hexapla-releases/_work/_scratch/bg1871/ot. The New Testament comes from
tools/build_bg_tsarigrad.py and is taken over byte for byte (run that one first).
The Psalm titles, unnumbered in the print, stand in front of verse 1 as in the
KJV asset. {..} = words the print sets in italics.

Usage: python -B tools/build_bg_tsarigrad_ot.py [--dry-run | --verify-only | --apply]
"""
import argparse
import collections
import csv
import json
from pathlib import Path
import re

SOURCE = Path("C:/Projects/Hexapla-releases/_work/_scratch/bg1871/ot")
ASSETS = Path(__file__).resolve().parent.parent / "app/src/main/assets/bibles"
NT = ASSETS / "bg_tsarigrad.json"
KJV = ASSETS / "en_kjv.json"
BUILT_BOOKS, NT_START, CANON_END = 39, 39, 66
RECORD = re.compile(r"(C[1-4]|T1)\|(\d+)\|([VHTP])\|(.*)")
MARKER = re.compile(r"#([0-9]+)#")
TAG = re.compile(r"</?i>")
# Short names in the spelling of the print's titles and text.
NAMES = """Бытіе|Исходъ|Левитъ|Числа|Второзаконіе|Іисусъ Навинъ|Сѫдіи|Руѳь|1 Самуила|2 Самуила|1 Царіе|2 Царіе
1 Лѣтовницы|2 Лѣтовницы|Ездра|Неемія|Есѳирь|Іовъ|Псалми|Притчи|Екклисіастъ|Пѣснь на пѣсни-тѣ|Исаія|Іеремія
Плачъ Іереміевъ|Іезекыиль|Даніилъ|Осія|Іоиль|Амосъ|Авдій|Іона|Михей|Наумъ|Аввакумъ|Софонія|Аггей|Захарія
Малахія""".replace("\n", "|").split("|")
KEPT = []
DASH = re.compile(r"[-\u00ad\u2010\u2011](</i>)?$")
WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
ARTICLE = {"тъ", "та", "то", "тѣ", "тѫ", "ти", "ть", "тѧ"}
SLAV = re.compile(r"\(\s*по\s+Слав.*\)", re.I)
JSON_SPACE = re.compile(r"[ \t\r\n]*")


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def suffix(raw):
    """Keep the literal JSON from the first NT book through the closing array."""
    data = raw.decode("utf-8-sig")
    decoder = json.JSONDecoder()
    start = JSON_SPACE.match(data).end()
    if data[start] != "[":
        raise ValueError("Expected a JSON array of book slots")
    index = start + 1
    for _ in range(NT_START):
        _, end = decoder.raw_decode(data, JSON_SPACE.match(data, index).end())
        index = JSON_SPACE.match(data, end).end()
        if data[index] != ",":
            raise ValueError("Missing canonical book slot before the NT")
        index += 1
    return data[index:].encode("utf-8")


def page_records(page):
    path = SOURCE / "text" / f"{page}.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if lines[0] != f"PAGE {page}" or lines[-1] != f"END {page}":
        raise ValueError(f"{path.name}: missing page header or end marker")
    for line_no, line in enumerate(lines[1:-1], 2):
        match = RECORD.fullmatch(line)
        if match is None:
            raise ValueError(f"{path.name}:{line_no}: malformed record")
        region, _, kind, value = match.groups()
        yield region, kind, value.strip(), f"{path.name}:{line_no}"


def book_streams():
    with (SOURCE / "QUEUE.tsv").open(encoding="utf-8-sig", newline="") as source:
        queue = list(csv.DictReader(source, delimiter="\t"))
    names = list(dict.fromkeys(row["book"] for row in queue))
    streams = {}
    for name in names[:BUILT_BOOKS]:
        indexes = [index for index, row in enumerate(queue) if row["book"] == name]
        stream = []
        for index in range(indexes[0], min(indexes[-1] + 2, len(queue))):
            records = list(page_records(queue[index]["page"]))
            regions = ("T1", "C1", "C2")
            four = any(record[0] == "C3" for record in records)
            if four:
                regions = ("C1", "C2", "T1", "C3", "C4")
                if index == indexes[0]:
                    regions = ("T1", "C3", "C4")
            if index > indexes[-1]:
                if not any(record[2] and record[1] == "T" for record in records):
                    raise ValueError(f"{queue[index]['page']}: next book title missing")
                regions = ("C1", "C2") if four else ()
            stream.extend(record[1:] for region in regions for record in records if record[0] == region)
        streams["Song of Solomon" if name == "Song" else name] = stream
    return streams


def whole_words(streams, reference):
    """Count word forms that stand whole on a line, plus the assembled NT."""
    counts = collections.Counter()
    for stream in streams.values():
        for kind, line, _ in stream:
            if kind == "V":
                plain = MARKER.sub(" ", TAG.sub("", line))
                words = WORD.findall(plain)
                if DASH.search(plain):
                    words = words[:-1]
                counts.update(word.lower() for word in words[1:])
    for book in reference[NT_START:CANON_END]:
        for chapter in book["chapters"]:
            for verse in chapter:
                words = WORD.findall(re.sub(r"[{}]", "", verse))
                counts.update(word.lower() for word in words)
    return counts


def join(left, right, counts):
    if not left:
        return right
    if not DASH.search(left):
        return left + " " + right
    plain_left = DASH.sub("", TAG.sub("", left))
    plain_right = TAG.sub("", right)
    left_words = list(WORD.finditer(plain_left))
    left_word = left_words[-1] if left_words else None
    right_word = WORD.match(plain_right)
    keep = False
    if left_word and left_word.end() == len(plain_left) and right_word:
        x, y = left_word[0].lower(), right_word[0].lower()
        solid, hyphenated = counts[x + y], counts[x + "-" + y]
        keep = hyphenated > solid if solid or hyphenated else y in ARTICLE
        if not solid and not hyphenated and not keep:      # Веѳъ-/іесимоѳъ, Шошанимъ-/Едуѳъ: a name of two words
            name = left_word[0][0].isupper() or right_word[0][0].isupper() or x in ("елемъ", "шалалъ")
            keep = right_word[0][0].isupper() or (name and x.endswith("ъ"))
        if keep and not hyphenated: KEPT.append(left_word[0] + "-" + right_word[0])
    if not keep:
        left = DASH.sub(lambda match: match[1] or "", left)
    return left + right


def verses(name, stream, counts):
    chapters = []
    titles = {}
    row = None
    for kind, line, location in stream:
        if kind == "H" and name == "Psalms" and SLAV.fullmatch(line):
            continue
        if kind == "P" and name == "Psalms" and row == []:
            titles[len(chapters)] = join(titles.get(len(chapters), ""), line, counts)
            continue
        if kind == "H":
            heading = re.search(r"[0-9]+", line)
            if heading is None or int(heading[0]) != len(chapters) + 1:
                raise ValueError(f"{location}: {name}: chapter out of sequence")
            row = []
            chapters.append(row)
        if kind != "V":
            continue
        if row is None:
            row = []
            chapters.append(row)
        start = 0
        for number in (*MARKER.finditer(line), None):
            end = len(line) if number is None else number.start()
            part = line[start:end].strip()
            if part:
                if not row:
                    raise ValueError(f"{location}: {name}: text before first verse marker")
                row[-1] = join(row[-1], part, counts)
            if number is not None:
                if int(number[1]) != len(row) + 1:
                    raise ValueError(f"{location}: {name} {len(chapters)}: verse #{number[1]}# out of sequence")
                row.append("")
                start = number.end()
    for chapter, title in titles.items():      # unnumbered in the print: in front of verse 1, as the KJV asset does
        chapters[chapter - 1][0] = title + " " + chapters[chapter - 1][0]
    return [
        [tidy(re.sub(r"</i>( ?)<i>", r"\1", text))
         .replace(":</i>", "</i>:").replace("<i>", "{").replace("</i>", "}")
         for text in row]
        for row in chapters
    ]


def tidy(text):
    text = text.replace("\u200b", "").replace("§", "")
    text = re.sub(r"^(\(.*?\) )?\(\d+\)+ ", lambda m: m[1] or "", text)      # (21): the count of the Slavonic psalms
    text = re.sub(r"(?<=\S)— ", " — ", text)
    text = re.sub(r"(?<=[^\W\d_][,;:])(?=[^\W\d_])", " ", text)
    return re.sub(r" (?=[,.;:?!])", "", text)


def build():
    original = NT.read_bytes()
    reference = json.loads(original)
    kjv = json.loads(KJV.read_bytes())
    streams = book_streams()
    if list(streams) != [book["name"] for book in kjv[:BUILT_BOOKS]]:
        raise ValueError("Finished book names and order differ from the KJV slots")
    if len(reference) != 83 or len(NAMES) != BUILT_BOOKS or not reference[NT_START]["chapters"]:
        raise ValueError("Expected the asset with its New Testament")
    counts = whole_words(streams, reference)
    ot = [
        {"name": NAMES[index], "chapters": verses(book["name"], streams[book["name"]], counts)}
        for index, book in enumerate(kjv[:BUILT_BOOKS])
    ]
    if any(re.search(r"\{[^}]*[:{]", verse) for book in ot for chapter in book["chapters"] for verse in chapter):
        raise ValueError("A colon inside supplied words would be hidden as a note")
    return ot, compact(ot)[:-1] + b"," + suffix(original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="assemble in memory (default)")
    mode.add_argument("--verify-only", action="store_true", help="fail when the asset differs from the source")
    mode.add_argument("--apply", action="store_true", help="write the asset")
    args = parser.parse_args()
    ot, data = build()
    chapters = [chapter for book in ot for chapter in book["chapters"]]
    count = len(ot), len(chapters), sum(map(len, chapters))
    print(f"OT: {count[0]} books, {count[1]} chapters, {count[2]} verses; asset {len(data)} bytes")
    if count != (39, 929, 23148):
        raise ValueError("Expected 39 books, 929 chapters, 23148 verses")
    same = NT.read_bytes() == data
    if args.verify_only and not same:
        raise ValueError("The asset differs from the source")
    if args.apply and not same:
        NT.write_bytes(data)
    print("asset up to date" if same or args.apply else "Dry run: the asset would change")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, IndexError) as error:
        raise SystemExit(str(error)[:200])
