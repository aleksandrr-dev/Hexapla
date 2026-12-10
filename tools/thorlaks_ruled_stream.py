"""Explicit Proverbs crop routes and the p587 print substitution.

The crop an independent read names stays in its appendix. The reading stream
uses the destination crop as the address of moved text and records both
locations in FINDINGS. Nothing in this module classifies an unruled page.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    source: int
    before: int
    split: str
    evidence: str
    numeral: int | None = None
    word: str = ""
    alternate: str | None = None
    heading: str | None = None
    apparatus: bool = False
    left_verse: int | None = None

    def pieces(self, text):
        matches = list(re.finditer(self.split, text))
        if len(matches) != 1:
            raise ValueError(f"{self.evidence}: cannot locate the ruled split at line{self.source:02d}")
        match, = matches
        left = text[:match.start()].strip()
        right = match["right"].strip()
        if self.alternate and not right.startswith(f"{self.numeral} "):
            right = re.sub(self.alternate, str(self.numeral), right, count=1)
        return left, right

    @property
    def finding(self):
        return (f"{self.evidence}: line{self.source:02d} right half placed before "
                f"line{self.before:02d}" + (" (apparatus)" if self.apparatus else ""))


RULED_ROUTES = {
    ("proverbs", "p576"): (
        Route(1, 55, r"(?P<right>\b32 Sa .+)$", "K434 SUMMARY.md:3", 32, "Sa"),
    ),
    ("proverbs", "p579"): (
        Route(1, 53, r"(?P<right>\b19 Sa .+)$", "K415 Q04", 19, "Sa", left_verse=28),
    ),
    ("proverbs", "p582"): (
        Route(1, 54, r"(?P<right>(?:\b6|\[a\?\]) So .+)$", "K415 Q05", 6, "So",
              alternate=r"^\[a\?\]"),
    ),
    ("proverbs", "p583"): (
        Route(1, 57, r"(?P<right>\b15 Son .+)$", "K434 SUMMARY.md:5", 15, "Son"),
    ),
    ("proverbs", "p584"): (
        Route(1, 57, r"(?P<right>\bh \(Siosinum\) .+)$", "K415 Q08",
              heading="[chapter heading: XXIIII]", apparatus=True),
    ),
    ("proverbs", "p588"): (
        Route(1, 56, r"^(?P<right>ic/tekur .+?)\s*/ \[running head, not body text\] Salomonis XXIX CCLXXXVII$",
              "K415 Q09", heading="[chapter heading: XXIX]"),
        Route(2, 56, r"^(?P<right>20 Sier .+)$", "K415 Q09", 20, "Sier"),
    ),
}


@dataclass(frozen=True)
class Substitution:
    line: int
    chapter: int
    address: int
    printed: int
    neighbors: tuple
    evidence: str

    @property
    def finding(self):
        return (f"{self.evidence}: line{self.line:02d} prints {self.printed} "
                f"at {self.chapter}:{self.address}; reported as printed")


RULED_SUBSTITUTIONS = {
    ("proverbs", "p587"): Substitution(96, 28, 25, 15, ((93, 24), (99, 26)),
                                       "K434 SUMMARY.md:7"),
}


@dataclass(frozen=True)
class PageRule:
    routes: tuple
    substitution: Substitution | None

    def validate(self, numbers, lines):
        for route in self.routes:
            if route.source not in lines or route.before not in lines:
                raise ValueError(f"{route.finding}: source or destination crop missing")
        sub = self.substitution
        if sub:
            bracket = (sub.neighbors[0], (sub.line, sub.printed), sub.neighbors[1])
            lo, hi = bracket[0][0], bracket[-1][0]
            observed = sorted((n, v) for n, v, _ in numbers if lo <= n <= hi)
            if observed != list(bracket) or any(n not in lines for n, _ in bracket):
                raise ValueError(f"{sub.finding}: incomplete or changed whole-read bracket")
        self.run_rows(numbers, lines)

    def run_rows(self, numbers, lines):
        """Return (crop, SEQUENCE value, word) for this chunk and its findings.

        A destination can be checked independently of the source chunk. At
        whole-read scope validate() also requires both ends and the raw numeral.
        """
        run = list(numbers)
        findings = []
        for route in self.routes:
            if route.source in lines:
                source = lines[route.source]
                route.pieces(source)
                if route.numeral is not None:
                    matches = [r for r in run if r[:2] == (route.source, route.numeral)]
                    alternate = route.alternate and re.search(route.alternate[1:], source)
                    if len(matches) != (0 if alternate else 1):
                        raise ValueError(f"{route.finding}: unexpected source numeral table")
                    for row in matches:
                        run.remove(row)
            if route.before in lines and route.numeral is not None:
                index = next((i for i, row in enumerate(run) if row[0] >= route.before), len(run))
                run.insert(index, (route.before, route.numeral, route.word))
                findings.append(route.finding)
        sub = self.substitution
        if sub:
            for line, numeral in (*sub.neighbors, (sub.line, sub.printed)):
                if line in lines and sum(r[:2] == (line, numeral) for r in numbers) != 1:
                    raise ValueError(f"{sub.finding}: missing unique bracket numeral at line{line:02d}")
            if sub.line in lines:
                if not re.match(rf"{sub.printed}\.?\s", lines[sub.line]):
                    raise ValueError(f"{sub.finding}: printed token missing in LINES")
                run = [(n, sub.address if n == sub.line and v == sub.printed else v, w)
                       for n, v, w in run]
                findings.append(sub.finding)
        return run, findings

    def stitch_inputs(self, lines, table):
        physical = dict(lines)
        table = {n: list(rs) for n, rs in table.items()}
        extras = {}
        findings = []
        boundaries = {}
        for route in self.routes:
            left, right = route.pieces(lines[route.source])
            if route.heading:
                # Q08: B wrote the heading in the left half, A wrote no left
                # text. Q09: move the ruled chapter label out of the running head.
                if left not in ("", route.heading):
                    raise ValueError(f"{route.finding}: unexpected left-half heading text")
                left = route.heading
            physical[route.source] = left
            if route.left_verse:
                boundaries[route.source] = route.left_verse
            if route.apparatus:
                right = f"[ruled apparatus from line{route.source:02d}: {right}]"
            if route.numeral is not None:
                kept = [entry for entry in table.get(route.source, []) if entry[0] != route.numeral]
                if kept:
                    table[route.source] = kept
                else:
                    table.pop(route.source, None)
                table.setdefault(route.before, []).insert(0, (route.numeral, route.word, False))
            extras.setdefault(route.before, []).append((route.before, right, None))
            findings.append(route.finding)
        ordered = []
        for line, text in sorted(physical.items()):
            ordered.extend(extras.get(line, ()))
            ordered.append((line, text, boundaries.get(line)))
        return ordered, table, findings

    def seam_inputs(self, lines, table, raw_rows):
        flat = [(n, v, w) for n, values in table.items() for v, w, _ in values]
        self.validate(flat, lines)
        ordered, table, _ = self.stitch_inputs(lines, table)
        projected = {}
        for n, text, _ in ordered:
            projected[n] = (projected.get(n, "") + " " + text).strip()
        # The comparison still reads every nonnumeric row at its actual crop.
        return projected, table, list(raw_rows)


def ruling(book, page):
    key = (book or "").lower(), page
    routes = RULED_ROUTES.get(key, ())
    substitution = RULED_SUBSTITUTIONS.get(key)
    if routes or substitution:
        return PageRule(routes, substitution)

