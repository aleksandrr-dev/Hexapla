"""Page identity and ownership for canonical Volume 2 merge inputs."""
import re

from thorlaks_page_ids import V2_BOOKS, VERIFIED_V2, page_id


# VERIFIED_V2 also covers the apocrypha. Stop canonical ownership at Malachi.
RANGES = {}
for slug, first, last in VERIFIED_V2:
    RANGES[slug] = (first, last)
    if slug == "malachi":
        break
OWNERS = {number: slug for slug, (first, last) in RANGES.items()
          for number in range(first, last + 1)}
PART_SUFFIX = re.compile(r"_v2p")
PART_NAME = re.compile(r"(?P<slug>[a-z0-9]+)_v2p(?P<first>[0-9]{3})"
                       r"(?:-(?:v2p)?(?P<last>[0-9]{3}))?[.]md")
PAGE_TOKEN = r"(?<![\w])(?:v2)?p[0-9]+(?![\w])"
SCOPE = re.compile(r"(?m)^\*\*SCOPE: this file owns PDF idx "
                   r"(v2p[0-9]{3})(?:-(?:v2p)?([0-9]{3}))? only[.]\*\*")
HEADER = re.compile(r"# (.+) - (v2p[0-9]{3})(?:-(?:v2p)?([0-9]{3}))?, adjudicated")
FROM = re.compile(r"^###### from (.+[.]md)$", re.M)
MERGED = re.compile(r"^Merged by tools/thorlaks_merge_parts[.]py from ([0-9]+) part files ", re.M)


def is_v2_part(name):
    return PART_SUFFIX.search(name) is not None


def part_range(name):
    """Return (slug, first, last), checked against the verified book map."""
    match = PART_NAME.fullmatch(name)
    if not match:
        raise ValueError(f"{name}: invalid Volume 2 part filename")
    slug = match["slug"]
    first = int(match["first"])
    last = int(match["last"] or match["first"])
    lo, hi = RANGES.get(slug, (-1, -1))
    if not lo <= first <= last <= hi:
        raise ValueError(f"{name}: outside verified canonical Volume 2 ownership")
    return slug, first, last


def validate_part(path):
    """Cross-check the part's identity declarations. Prose may cite other pages."""
    slug, first, last = part_range(path.name)
    text = path.read_text(encoding="utf-8")
    # The merge demotes all part headings to level six in the appendix.
    # Reserve its "from ...md" heading for the emitter's own receipts.
    lines = text.splitlines()
    if any(re.fullmatch(r"#{1,6} from .+[.]md", line) for line in lines):
        raise ValueError(f"{path.name}: part heading collides with merge receipt")
    header = text.partition("\n")[0]
    scope_lines = [line for line in lines if line.startswith("**SCOPE:")]
    if any(token.startswith("p") for line in [header, *scope_lines]
           for token in re.findall(PAGE_TOKEN, line)):
        raise ValueError(f"{path.name}: mixed p and v2p page IDs in ownership")
    head = HEADER.fullmatch(header)
    scopes = SCOPE.findall(text)
    expected = (page_id(first, 2), last)
    if (not head or head[1].casefold() != V2_BOOKS[slug].casefold()
            or (head[2], int(head[3] or head[2][3:])) != expected
            or len(scope_lines) != 1 or len(scopes) != 1
            or (scopes[0][0], int(scopes[0][1] or scopes[0][0][3:])) != expected):
        raise ValueError(f"{path.name}: header and SCOPE must match Volume 2 filename ownership")
    return slug, first, last


def require_predecessor(research, first):
    """A mapped physical predecessor needs a valid part and its live merge receipt."""
    previous = first - 1
    slug = OWNERS.get(previous)
    if slug is None:
        return  # first canonical page or immediately after an unmapped page
    book = research / f"thorlaks_{slug}.md"
    if book.is_file():
        text = book.read_text(encoding="utf-8")
        body, appendix, notes = text.partition("\n# Appendix")
        receipt = MERGED.search(body)
        names = FROM.findall(notes)
        if (appendix and receipt and len(set(names)) == len(names) == int(receipt[1])
                and re.search(rf"(?m)^## {re.escape(V2_BOOKS[slug])} [0-9]+$", body)):
            for name in names:
                if not PART_NAME.fullmatch(name):
                    continue
                owner, lo, hi = part_range(name)
                if owner != slug or not lo <= previous <= hi:
                    continue
                part = research / "_parts" / name
                if part.is_file() and validate_part(part) == (slug, lo, hi):
                    return
    raise ValueError(f"predecessor {page_id(previous, 2)} is not live in {book.name}")
