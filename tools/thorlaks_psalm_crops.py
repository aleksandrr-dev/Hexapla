
"""Plan native-resolution composites from a text receipt, or cut verified halves."""
import argparse
import hashlib
from pathlib import Path

from thorlaks_psalms import pixel_cut, read_tsv

LABEL_WIDTH = 90
MAX_MP = 1.15


def area(dimensions, first, last):
    rows = [dimensions[n] for n in range(first, last + 1)]
    width = max(w for w, _ in rows)
    half = width // 2
    wide = LABEL_WIDTH + max(min(half + 30, width), width - (half - 30))
    return wide * sum(h + 3 for _, h in rows)


def native_ranges(dimensions, first, last, limit=MAX_MP):
    """Consecutive disjoint spans, independent of total page length."""
    while first <= last:
        end = first
        if area(dimensions, first, end) > limit * 1_000_000:
            raise ValueError(f"line{first:02d} alone exceeds {limit} MP")
        while end < last and area(dimensions, first, end + 1) <= limit * 1_000_000:
            end += 1
        yield first, end
        first = end + 1


def half_crop(source, outdir, row, cut):
    """MAIN only. Check bytes and partition before writing exclusively."""
    from PIL import Image, ImageChops

    if hashlib.sha256(source.read_bytes()).hexdigest() != row["png_sha256"]:
        raise ValueError(f"crop hash differs from text fixture: {source}")
    width, height = int(row["png_w_px"]), int(row["png_h_px"])
    rect = tuple(float(row[f"{k}_pt"]) for k in ("x0", "y0", "x1", "y1"))
    px = pixel_cut(rect, cut, width)
    paths = [outdir / f"{source.stem}_{side}.png" for side in "LR"]
    if any(p.exists() for p in paths):
        raise FileExistsError("half-crop output already exists")
    with Image.open(source) as image:
        if image.size != (width, height):
            raise ValueError("decoded dimensions disagree with fixture")
        rgb = image.convert("RGB")
        halves = rgb.crop((0, 0, px, height)), rgb.crop((px, 0, width, height))
        round_trip = Image.new("RGB", rgb.size)
        round_trip.paste(halves[0], (0, 0))
        round_trip.paste(halves[1], (px, 0))
        if ImageChops.difference(rgb, round_trip).getbbox():
            raise ValueError("half-crops do not reproduce the source pixels")
        for path, half in zip(paths, halves):
            with path.open("xb") as handle:
                half.save(handle, "PNG")
    print(f"partition rc=0 left={px} right={width-px} height={height}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dims", type=Path)
    parser.add_argument("page")
    parser.add_argument("first", type=int)
    parser.add_argument("last", type=int)
    parser.add_argument("--half-source", type=Path)
    parser.add_argument("--cut-x", type=float)
    parser.add_argument("--half-output", type=Path)
    args = parser.parse_args()
    rows = {int(r["line"][4:]): r for r in read_tsv(args.dims) if r["page"] == args.page}
    dimensions = {n: (int(r["png_w_px"]), int(r["png_h_px"])) for n, r in rows.items()}
    if args.half_source:
        if args.cut_x is None or args.half_output is None or args.first != args.last:
            parser.error("half-crop requires one line, --cut-x and --half-output")
        half_crop(args.half_source, args.half_output, rows[args.first], args.cut_x)
    else:
        print(" ".join(f"{a:02d}-{b:02d}" for a, b in native_ranges(dimensions, args.first, args.last)))


if __name__ == "__main__":
    main()
