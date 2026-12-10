"""Build 2 labelled composites (left half / right half, native scale) per adjudication chunk.
Usage: python adj_composites.py <kit_page_dir> <out_dir> <first>-<last> [<first>-<last> ...]

The image reader DOWNSCALES any image over ~1.15 MP (not only >1568 px on a side),
so a bigger composite is seen BELOW native scale (measured 2026-09-27: witness-gold
sheets of 1.4-3.3 MP were read at 0.6-0.9x). A range whose composite would exceed
MAX_MP is REFUSED (rc 2, nothing written for it) - split the range; the file names
are a contract with the prompts (chunk n -> adj_cn_{L,R}.png), so no silent split.
Control: HEXAPLA_COMPOSITE_MP=0.1 must refuse any normal range.
"""
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LAB = 90
GAP = 3
MAX_MP = float(os.environ.get("HEXAPLA_COMPOSITE_MP", "1.15"))


def side_bounds(width):
    half = width // 2
    return (0, half + 30), (half - 30, width)


def crop_side(image, x0, x1):
    # Keep Pillow's existing left padding when the entire range is narrower
    # than the overlap. Clamp both endpoints at the right edge of each row.
    left, right = min(x0, image.width), min(x1, image.width)
    if left == right:
        return Image.new("RGB", (1, image.height), "white")
    return image.crop((left, 0, right, image.height))


def native_area(dimensions):
    width = max(w for w, _ in dimensions)
    # Both side widths are maximal on the widest row. An empty strip on
    # a narrower row cannot increase either maximum.
    widest_side = max(min(x1, width) - x0 for x0, x1 in side_bounds(width))
    return (LAB + widest_side) * sum(h + GAP for _, h in dimensions)


def plan_range(kit, span, dimensions):
    first, last = map(int, span.split("-"))
    for line in range(first, last + 1):
        if line not in dimensions:
            with Image.open(kit / f"line{line:02d}.png") as image:
                dimensions[line] = image.size

    def fits(lo, hi):
        return native_area([dimensions[n] for n in range(lo, hi + 1)]) / 1e6 <= MAX_MP

    # Longest fitting prefixes minimize span count. Keep those cuts if
    # there is no singleton to remove, or if no alternative improves them.
    greedy = []
    start = first
    while start <= last:
        end = start
        if not fits(start, end):
            raise ValueError(f"line{start:02d} alone exceeds {MAX_MP} MP")
        while end < last and fits(start, end + 1):
            end += 1
        greedy.append((start, end))
        start = end + 1

    singleton_count = sum(lo == hi for lo, hi in greedy)
    chosen = greedy
    if singleton_count and len(greedy) > 1:
        # Rank suffixes by span count, then singleton count, then earliest
        # cuts. Extending a span cannot reduce its native area.
        best = {last + 1: (0, 0, ())}
        for lo in range(last, first - 1, -1):
            candidates = []
            for hi in range(lo, last + 1):
                if not fits(lo, hi):
                    break
                count, singles, ends = best[hi + 1]
                candidates.append((count + 1, singles + (lo == hi), (hi,) + ends))
            best[lo] = min(candidates)
        _, singles, ends = best[first]
        if singles < singleton_count:
            chosen = list(zip((first, *(end + 1 for end in ends[:-1])), ends))

    for lo, hi in chosen:
        yield f"{lo:02d}-{hi:02d}"


def main():
    kit, out = sys.argv[1:3]
    os.makedirs(out, exist_ok=True)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    refused = []
    ranges = sys.argv[3:]
    psalms = ranges[:1] == ["--dims"]
    if psalms:
        from thorlaks_psalm_crops import native_ranges
        from thorlaks_psalms import read_tsv
        rows = {int(row["line"][4:]): (int(row["png_w_px"]), int(row["png_h_px"]))
                for row in read_tsv(Path(ranges[1])) if row["page"] == Path(kit).name}
        spans = [tuple(map(int, rng.split("-"))) for rng in ranges[2:]]
        ranges = [f"{lo:02d}-{hi:02d}" for a, b in spans for lo, hi in native_ranges(rows, a, b, MAX_MP)]
    for n, rng in enumerate(ranges, 1):
        a, b = (int(x) for x in rng.split("-"))
        rows = [(i, Image.open(os.path.join(kit, f"line{i:02d}.png")).convert("RGB")) for i in range(a, b + 1)]
        sides = []
        for side, (x0, x1) in zip("LR", side_bounds(max(im.width for _, im in rows))):
            parts = [(i, crop_side(im, x0, x1)) for i, im in rows]
            w = LAB + max(p.width for _, p in parts)
            h = sum(p.height for _, p in parts) + GAP * len(parts)
            sides.append((side, parts, w, h))
        pixels = max(w * h for _, _, w, h in sides)
        if pixels / 1e6 > MAX_MP:
            refused.append(rng)
            print(f"REFUSED {rng}: composite {pixels / 1e6:.2f} MP > {MAX_MP} MP (would be downscaled below native) - split it",
                  file=sys.stderr)
            continue
        for side, parts, w, h in sides:
            c = Image.new("RGB", (w, h), "white")
            d = ImageDraw.Draw(c)
            y = 0
            for i, p in parts:
                c.paste(p, (LAB, y))
                d.text((4, y + p.height // 2 - 11), f"line{i:02d}", fill="red", font=font)
                y += p.height
                d.line((0, y + 1, w, y + 1), fill="red", width=1)
                y += GAP
            path = os.path.join(out, f"adj_c{n}_{side}.png")
            c.save(path)
            print(path, c.size)

    if refused:
        sys.exit(2)


if __name__ == "__main__":
    main()
