# -*- coding: utf-8 -*-
"""Add the old Bulgarian letters to the reading face (res/font/literata.ttf).

Literata 3.103 (SIL OFL 1.1, no reserved font name) lacks four letters of the
1871 Bulgarian Bible, and a letter borrowed from a system font inside a word
looks wrong. They are made from Literata's own outlines, on both axes:
  U+0473 / U+0472 fita       = the face's barred o (U+04E9 / U+04E8)
  U+0450 / U+0400 ie + grave = its Latin e / E with grave
  U+046D / U+046C iotified big yus = dotless i (I) + bar of en (H) + big yus

Usage: python tools/build_literata_bg.py [--apply]   (default: dry run)
"""
import copy
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates, flagOverlapSimple
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.iup import iup_delta

FONT = Path(__file__).resolve().parent.parent / "app/src/main/res/font/literata.ttf"
ALIAS = {0x473: 0x4E9, 0x472: 0x4E8, 0x450: 0xE8, 0x400: 0xC8}
# new code point: left stem glyph, bar glyph, right glyph (code points), how much closer they stand (minus = further apart)
JOIN = {0x46D: (0x131, 0x43D, 0x46B, -12), 0x46C: (0x49, 0x48, 0x46A, 25)}


def outline(f, name):
    """points, contour ends, flags, and full deltas (outline + advance) per region"""
    g = f["glyf"]
    base = name
    if g[name].isComposite():
        assert len(g[name].components) == 1
        base = g[name].components[0].glyphName
    pts, ends, flags = g[base].getCoordinates(g)
    pts, n = list(pts), len(pts)
    adv = f["hmtx"][base][0]
    assert adv == f["hmtx"][name][0]
    regions = []
    for tv in f["gvar"].variations[base]:
        ph = [(0, 0), (adv, 0), (0, 0), (0, 0)]
        d = iup_delta(tv.coordinates, pts + ph, list(ends))
        d = [(0, 0) if x is None else x for x in d]
        assert d[n][0] == 0
        regions.append((tv.axes, d[:n], d[n + 1][0]))
    return pts, list(ends), list(flags), adv, regions


def crossbar(pts):
    """indices of the bar's upper and lower left corner: the inner horizontal pair"""
    best = [i for i in range(len(pts) - 1)
            if pts[i][1] == pts[i + 1][1] and abs(pts[i][0] - pts[i + 1][0]) > 150
            and 150 < pts[i][1] < 420]
    assert len(best) == 2, best
    return sorted(best, key=lambda i: -pts[i][1])


def join(f, left, bar, right, closer):
    L, B, R = (outline(f, n) for n in (left, bar, right))
    top, bot = crossbar(B[0])
    off = L[3] - closer
    ys = [p[1] for p in L[0]]
    xs = [p[0] for p in L[0]]
    mid = (max(ys) + min(ys)) / 2
    # stem: the points of the left glyph's long vertical sides
    side = [i for i in range(len(xs)) if xs[i] == xs[(i + 1) % len(xs)]
            and abs(ys[i] - ys[(i + 1) % len(xs)]) > mid * .8]
    assert len(side) == 2, side
    # the yus's own middle: mean of its box
    rx = [p[0] for p in R[0]]
    lo, hi = rx.index(min(rx)), rx.index(max(rx))

    def bars(lp, by, rp, o):
        x1 = (lp[side[0]][0] + lp[side[1]][0]) / 2
        x2 = o + (rp[lo][0] + rp[hi][0]) / 2
        return [(x1, by[bot][1]), (x1, by[top][1]), (x2, by[top][1]), (x2, by[bot][1])]

    pts = L[0] + bars(L[0], B[0], R[0], off) + [(x + off, y) for x, y in R[0]]
    nl = len(L[0])
    ends = L[1] + [nl + 3] + [e + nl + 4 for e in R[1]]
    flags = L[2] + [1] * 4 + R[2]
    adv = off + R[3]
    tvs, advd = [], []
    for (ax, ld, la), (ax2, bd, _), (ax3, rd, ra) in zip(L[4], B[4], R[4]):
        assert ax == ax2 == ax3
        d = ld + bars(ld, bd, rd, la) + [(x + la, y) for x, y in rd]
        d += [(0, 0), (la + ra, 0), (0, 0), (0, 0)]
        d = [(round(x), round(y)) for x, y in d]
        tvs.append(TupleVariation(copy.deepcopy(ax), d))
        advd.append(round(la + ra))
    g = Glyph()
    g.numberOfContours = len(ends)
    g.coordinates = GlyphCoordinates([(round(x), round(y)) for x, y in pts])
    g.endPtsOfContours = ends
    flags = bytearray(flags)
    flags[0] |= flagOverlapSimple
    g.flags = flags
    from fontTools.ttLib.tables.ttProgram import Program
    g.program = Program()
    g.program.fromBytecode(b"")
    return g, adv, tvs, advd


def main():
    f = TTFont(FONT)
    cmap = f.getBestCmap()
    if 0x46D in cmap:
        print("already done: the face has U+046D")
        return
    subs = [t.cmap for t in f["cmap"].tables if t.isUnicode()]
    for new, old in ALIAS.items():
        for m in subs:
            m[new] = cmap[old]
    order = f.getGlyphOrder()
    hvar, vvar = f["HVAR"].table, f["VVAR"].table
    for new, (a, b, c, closer) in JOIN.items():
        name = f"uni{new:04X}"
        assert name not in order
        g, adv, tvs, advd = join(f, cmap[a], cmap[b], cmap[c], closer)
        f["glyf"][name] = g                       # appends to the glyph order
        g.recalcBounds(f["glyf"])
        f["hmtx"][name] = (adv, g.xMin)
        f["vmtx"][name] = f["vmtx"][cmap[c]]
        f["gvar"].variations[name] = tvs
        # advance widths also stand in HVAR: one row in a set that lists the same regions in order
        axes = [t.axisTag for t in f["fvar"].axes]
        store = hvar.VarStore
        want = [tuple(tv.axes.get(t, (0, 0, 0)) for t in axes) for tv in tvs]
        have = [tuple((r.StartCoord, r.PeakCoord, r.EndCoord) for r in reg.VarRegionAxis)
                for reg in store.VarRegionList.Region]
        near = lambda p, q: all(abs(x - y) < 1e-3 for s, t in zip(p, q) for x, y in zip(s, t))
        idx = [next(i for i, h in enumerate(have) if near(w, h)) for w in want]
        outer, data = next((i, d) for i, d in enumerate(store.VarData)
                           if sorted(d.VarRegionIndex) == sorted(idx))
        data.Item.append([advd[idx.index(r)] for r in data.VarRegionIndex])
        data.ItemCount = len(data.Item)
        data.calculateNumShorts(optimize=False)
        hvar.AdvWidthMap.mapping[name] = (outer << 16) + data.ItemCount - 1
        vvar.AdvHeightMap.mapping[name] = vvar.AdvHeightMap.mapping[cmap[c]]
        for m in subs:
            m[new] = name
        print(f"U+{new:04X} {name}: advance {adv}, box {g.xMin} {g.yMin} {g.xMax} {g.yMax}")
    out = FONT if "--apply" in sys.argv else Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if out:
        f.save(out)
        print("written", out, out.stat().st_size)
    else:
        print("dry run, nothing written")


if __name__ == "__main__":
    main()
