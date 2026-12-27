# -*- coding: utf-8 -*-
"""Verse pairs of the Luther apocrypha (lut slots 68-81, 1545) with every other translation that has these
books -> tools/lut_apoc_pairs.json, which build_versemap.py puts into versemap.json as "pair:lut:<id>"; the
KJV table also stands under "lut".

    python -X utf8 tools/align_lut_apoc.py --cache DIR             # DRY RUN: compute, compare with the file on disk
    python -X utf8 tools/align_lut_apoc.py --cache DIR --apply     # write tools/lut_apoc_pairs.json
    python -X utf8 tools/align_lut_apoc.py --install               # put that file into versemap.json, nothing else
    python -X utf8 tools/align_lut_apoc.py --cache DIR --only kjv  # one partner, links kept in DIR

METHOD  1. Word pairs (IBM model 1, both directions, align_es_apoc.py) learnt per partner from the 66 canon
           books, whose verses versemap.json already pairs. The spellings of 1545 and of the canon books are
           folded together for this only.
        2. A whole BOOK is aligned by content, with 1:1, 1:n, n:1 and unpaired verses, near the place its
           chapter and verse number give. So a verse may cross a chapter boundary. No pair joins verses of two
           chapters. Luther's seven pieces of Esther are taken in the order of the other Bibles' chapters 10-16.
        3. FIX holds the corrections made by reading the places where the direct pairs and the way through
           Reina's checked table (es_apoc_pairs.json) disagree.
FORMAT  as es_apoc_pairs.json: partner -> book -> runs [partner ch, v0, v1, lut ch, v0, v1].
Check: tools/check_lut_apoc_versemap.py
"""
import argparse, json, pickle, re, sys
from collections import Counter
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import align_es_apoc as A

ROOT = Path(__file__).resolve().parent.parent
B = ROOT / "app/src/main/assets"
OUT = ROOT / "tools/lut_apoc_pairs.json"
FILES = dict(A.FILES, rv="es_rv")
# Esther: groups of (lut chapters, partner chapters) aligned as one stretch each
ESTHER = [((1, 2), (13,)), ((3,), (14,)), ((4,), (15,)), ((5,), (16,)), ((7, 6), (10, 11))]     # chapter 12 is not among Luther's pieces
# partner -> book: replaces every link that touches one of the named verses. Read 2026-12-27.
_2 = "2:7=2:8;2:8=2:9;2:9=2:7;"                      # Luther: trust, hope, wait; the others: wait, trust, hope
_7 = "7:9=7:11;7:10=7:9;7:11=7:10;"                  # the many offerings before the prayer
_37 = "37:6+7=37:6;37:8=37:8;37:9=37:9+10;37:10=37:11;37:11=37:7;"
FIX = {
    "kjv": {71: _2 + "21:22=21:19;21:29=21:20;28:28=28:24;28:29=28:25",
            76: "11:37=11:37;11:38=11:38;12:1=12:1"},
    "glk": {71: _2 + "21:23=21:21;21:29=21:20;28:28=28:24;28:29=28:25"},
    "vul": {71: _2 + _7 + "21:23=21:24;21:29=21:23;29:16=29:18;29:17=29:16+17;29:18+19=29:19;" + _37},
    "wyc": {71: _2 + _7 + "21:23=21:24;21:28=21:29;21:29=21:23;" + _37},
    "rv": {71: _2 + "21:22=21:20;21:28=21:27;21:29=21:21;29:18+19=29:19;29:20+21=29:20;" + _37},
    "csl": {71: _2 + "21:22=21:22;21:29=21:23"},
    "syn": {71: _2 + "21:22=21:22;21:28=21:29;21:29=21:23;28:28=28:27;28:29=28:28+29;37:6+7=37:6"},
    "bak": {71: _2 + "21:29=21:23;37:6+7=37:6;37:8=37:7;37:9=37:8"},
    "kie": {71: "21:23=21:25;21:29=21:24", 76: "11:37=11:38;11:38=11:39;12:1=12:1"},
}


def dekey(t):
    t = A.clean(t).lower().replace("ß", "s").replace("ſ", "s")
    t = A.deacc(t)
    out = []
    for w in re.findall(r"[a-z]+", t):
        w = re.sub(r"^v(?=[^aeiouy])", "u", w)
        w = re.sub(r"^j(?=[^aeiouy])", "i", w)
        w = w.replace("y", "i").replace("th", "t").replace("ck", "k").replace("dt", "t").replace("tz", "z")
        w = re.sub(r"(?<=[aeo])w", "u", w)
        w = re.sub(r"(?<=[aeiou])h", "", w).replace("ie", "i")
        w = re.sub(r"(.)\1+", r"\1", w)
        if len(w) > 1:
            out.append(w[:5])
    return out


def fromk_lut(vm):
    """lut (book, c, v) -> partner refs, through the KJV"""
    base = A.fromk
    def f(pid, b, c, v):
        k = [(c, v)]
        for r in vm.get("lut", {}).get(str(b), []):
            if r[3] == c and r[4] <= v <= r[5]:
                k = [(r[0], r[1] + v - r[4])] if r[2] - r[1] == r[5] - r[4] else [(r[0], x) for x in range(r[1], r[2] + 1)]
                break
        o = []
        for c1, v1 in k:
            o += [y for y in (base(pid, b, c1, v1) if pid != "kjv" else [(c1, v1)]) if y not in o]
        return o
    return f


def setup(cache):
    A.CACHE = cache
    A.fromk = fromk_lut(A.VM)
    es, xk, ld = A.eskey, A.xkey, A.load
    A.FILES = FILES
    A.xkey = lambda i: es if i == "rv" else xk(i)
    A.load = lambda n: ld("de_luther" if n == "es_rv" and A.PIV else n)
    A.eskey = dekey


A.PIV = False


def matrix(M, av, xv):
    """dense tables t(e|x)/bg and t(x|e)/bg over the words of one book"""
    ia = {w: k for k, w in enumerate(av)}
    ix = {w: k for k, w in enumerate(xv)}
    P = np.zeros((len(av), len(xv)), np.float32)
    Q = np.zeros_like(P)
    pre = {}
    for w, k in ix.items():
        if len(w) >= 4:
            pre.setdefault(w[:4], []).append(k)
    for w, k in ia.items():
        if len(w) >= 4 and w[:4] in pre:
            P[k, pre[w[:4]]] = Q[k, pre[w[:4]]] = .15
    for (w, x), (te, tx) in M.T.items():
        if w in ia and x in ix:
            P[ia[w], ix[x]] = te
            Q[ia[w], ix[x]] = tx
    ba = np.array([max(M.De.get(w, 1e-4) / 12, 2e-5) for w in av], np.float32)
    bx = np.array([max(M.Dx.get(w, 1e-4) / 12, 2e-5) for w in xv], np.float32)
    return P / ba[:, None], (Q / bx[None, :]).T, ia, ix


def align(M, E, X, near):
    """E, X: [((c, v), text)]; near: per E verse the expected X position -> links [(i0, i1, j0, j1, score)]"""
    a = [dekey(t) for _, t in E]
    b = [M.kx(t) for _, t in X]
    n, m = len(a), len(b)
    av, xv = sorted({w for p in a for w in p}), sorted({w for p in b for w in p})
    P, Q, ia, ix = matrix(M, av, xv)
    def cum(words, table, other, idx):
        cnt = np.zeros((table.shape[1], len(other) + 1), np.float32)
        for j, p in enumerate(other):
            for w in p:
                cnt[idx[w], j + 1] += 1
        by = table @ cnt
        rows = np.array([w for p in words for w in p])
        return np.cumsum(by, 1)[rows]
    CA = cum([[ia[w] for w in p] for p in a], P, b, ix)
    CB = cum([[ix[w] for w in p] for p in b], Q, a, ia)
    oa = np.cumsum([0] + [len(p) for p in a])
    ob = np.cumsum([0] + [len(p) for p in b])
    steps = [s for s in A.MV if s[0] and s[1]]
    S = {}
    for x, y, _ in steps:
        s = np.full((n + 1, m + 1), -1e6)
        if n >= x and m >= y:
            nx = np.maximum(ob[y:] - ob[:-y], 1)
            ny = np.maximum(oa[x:] - oa[:-x], 1)
            h = np.zeros((n - x + 1, m - y + 1))
            for i in range(n - x + 1):
                lo, hi = max(0, int(near[i]) - 45), min(m - y + 1, int(near[i]) + 46)
                if hi <= lo: continue
                r = CA[oa[i]:oa[i + x]]
                h[i, lo:hi] = np.log(.35 + .65 * (r[:, lo + y:hi + y] - r[:, lo:hi]) / nx[lo:hi]).sum(0)
            for j in range(m - y + 1):
                r = CB[ob[j]:ob[j + y]]
                h[:, j] += np.log(.35 + .65 * (r[:, x:] - r[:, :-x]) / ny).sum(0)
            h = np.maximum(h / 2, -4)
            if x == y == 1:
                for i in range(n):
                    for j in range(max(0, int(near[i]) - 45), min(m, int(near[i]) + 46)):
                        if E[i][0] == X[j][0]: h[i, j] += A.PRIOR
            s[:n - x + 1, :m - y + 1] = h
            for i in range(n - x + 1):          # no pair over a chapter boundary or a blank verse
                if not touching(E, i, x): s[i, :] = -1e6
            for j in range(m - y + 1):
                if not touching(X, j, y): s[:, j] = -1e6
        S[x, y] = s
    D = np.full((n + 1, m + 1), -1e9)
    D[0, 0] = 0
    back = {}
    exp = list(near) + [m]
    for i in range(n + 1):
        for j in range(m + 1):
            if abs(j - exp[i]) > 40: continue
            for x, y, p in A.MV:
                if i >= x and j >= y and D[i - x, j - y] > -1e8:
                    s = D[i - x, j - y] - p + (S[x, y][i - x, j - y] if x and y else 0)
                    if s > D[i, j]:
                        D[i, j] = s
                        back[i, j] = (x, y)
    out = []
    i, j = n, m
    while i or j:
        x, y = back[i, j]
        out.append((i - x, i, j - y, j, float(S[x, y][i - x, j - y]) if x and y else 0.))
        i -= x
        j -= y
    return out[::-1]


def touching(V, i, k):
    (c, v), (c1, v1) = V[i][0], V[i + k - 1][0]
    return c == c1 and v1 == v + k - 1


def verses(book, chs):
    return [((c, v), t) for c in chs if c <= len(book) for v, t in enumerate(book[c - 1], 1) if t.strip()]


def links(pid, L, X, M):
    """{book: [(lut refs, partner refs, score)]}"""
    out = {}
    for b in range(66, 82):
        if b >= len(X) or b >= len(L): continue
        l, x = L[b]["chapters"], X[b]["chapters"]
        if not any(t.strip() for c in l for t in c) or not any(t.strip() for c in x for t in c): continue
        if b == 78:
            groups = [(p, tuple(c - (0 if len(x) > 9 else 9) for c in q)) for p, q in ESTHER]
        else:
            groups = [(range(1, len(l) + 1), range(1, len(x) + 1))]
            if b == 72 and len(x) < 6:          # the Letter of Jeremiah is a book of its own there
                groups = [(range(1, 6), range(1, 6))]
        got = [([r], [], 0.) for r, _ in verses(l, [6])] if b == 72 and len(x) < 6 else []
        for p, q in groups:
            E, Y = verses(l, p), verses(x, q)
            if b == 74 and len(Y) == 1:
                got.append(([r for r, _ in E], [Y[0][0]], 0.))
                continue
            same = b not in (74, 78, 79, 81)
            near = []
            for k, ((c, v), _) in enumerate(E):
                own = [j for j, (r, _) in enumerate(Y) if r[0] == c] if same else []
                le = len(l[c - 1])
                near.append(own[0] + (v - 1) * len(own) / le if own else k * len(Y) / len(E))
            got += [([r for r, _ in E[i0:i1]], [r for r, _ in Y[j0:j1]], s) for i0, i1, j0, j1, s in align(M, E, Y, near)]
        if b == 78:                             # the plot of the two eunuchs, not among Luther's pieces
            done = {r for _, y, _ in got for r in y}
            got += [([], [r], 0.) for r, _ in verses(x, range(1, len(x) + 1)) if r not in done]
        out[b] = got
    return out


def one(pid, cache):
    f = cache / ("lutlinks_%s.pkl" % pid)
    if f.exists():
        return pickle.load(open(f, "rb"))
    setup(cache)
    A.PIV = pid != "rv"
    if not (cache / ("m1_%s.pkl" % pid)).exists():
        if pid == "rv":                         # train() reads es_rv as the pivot, and here it is the partner
            real = A.load
            state = {"n": 0}
            def ld(n):
                state["n"] += 1
                return real("de_luther" if state["n"] == 1 else n)
            A.load = ld
            A.train(pid)
            A.load = real
        else:
            A.train(pid)
    M = A.Model(pid)
    A.PIV = False
    r = links(pid, A.load("de_luther"), A.load(FILES[pid]), M)
    pickle.dump(r, open(f, "wb"))
    return r


def seg(s):
    """'3:4+5=3:6;3:7=-' -> [([(3,4),(3,5)], [(3,6)]), ...]; 'c:a-b=c:d-e' of equal length: verse by verse"""
    def refs(q):
        q = q.strip()
        if q == "-": return []
        c, r = q.split(":")
        o = []
        for z in r.split("+"):
            u, _, w = z.partition("-")
            o += [(int(c), k) for k in range(int(u), int(w or u) + 1)]
        return o
    out = []
    for p in filter(None, (z.strip() for z in s.split(";"))):
        a, b = map(refs, p.split("="))
        out += [([i], [j]) for i, j in zip(a, b)] if len(a) == len(b) > 1 else [(a, b)]
    return out


def corrected(pid, b, got):
    got = [(e, y) for e, y, _ in got]
    s = FIX.get(pid, {}).get(b)
    if s:
        new = seg(s)
        es, ys = {r for e, _ in new for r in e}, {r for _, y in new for r in y}
        for e, y in got:
            if set(e) & es or set(y) & ys:
                assert set(e) <= es and set(y) <= ys, (pid, b, "fix does not cover", e, y)
        got = [q for q in got if not set(q[0]) & es and not set(q[1]) & ys] + new
    return got


def runs(L, X, got):
    """links of one book -> runs, one chapter of Luther after the other; [] = verse for verse alike"""
    here = {r: y for e, y in got for r in e}
    alone = [y[0] for e, y in got if not e]
    alike = all(len(e) == 1 == len(y) and e == y for e, y in got) and [len(c) for c in L] == [len(c) for c in X]
    if alike: return []
    out = []
    order = [r for c in range(1, len(L) + 1) for r in [(c, v) for v in range(1, len(L[c - 1]) + 1)]]
    group = {r: e for e, y in got for r in e}
    # a partner verse without a verse of Luther stands in the chapter of the partner verse before it
    to = {r: e[0] for e, y in got if e for r in y}
    allx = [(c, v) for c in range(1, len(X) + 1) for v in range(1, len(X[c - 1]) + 1)]
    home = {}
    for k, r in enumerate(allx):
        if r in alone:
            p = next((to[q] for q in allx[k - 1::-1] if q in to and q[0] == r[0]), None) if k else None
            nx = next((to[q] for q in allx[k + 1:] if q in to), None)
            pv = next((to[q] for q in allx[k - 1::-1] if q in to), None) if k else None
            home[r] = (p or nx or pv)[0]
    for c in range(1, len(L) + 1):
        R = []
        vs = [r for r in order if r[0] == c]
        first = next((here[r][0] for r in vs if here.get(r)), None)
        if first is None:
            prev = [q for q in to if q[0] <= c]
            first = max(((cc, len(x)) for cc, x in enumerate(X, 1) if cc <= c and x), default=None) or next((cc, 1) for cc, x in enumerate(X, 1) if x)
        last = first
        seen = set()
        for r in vs:
            if r in seen: continue
            e, y = group.get(r, [r]), here.get(r, [])
            seen |= set(e)
            if y:
                assert len({q[0] for q in y}) == 1 and [q[1] for q in y] == list(range(y[0][1], y[-1][1] + 1)), (r, y)
                assert [q[1] for q in e] == list(range(e[0][1], e[-1][1] + 1)), (e, y)
                p = R[-1] if R else None
                if len(e) == 1 == len(y) and p and p[0] == y[0][0] and p[2] - p[1] == p[5] - p[4] and p[2] >= p[1] and p[2] + 1 == y[0][1] and p[5] + 1 == e[0][1]:
                    p[2] += 1
                    p[5] += 1
                else:
                    R.append([y[0][0], y[0][1], y[-1][1], c, e[0][1], e[-1][1]])
                last = y[-1]
            else:
                p = R[-1] if R else None
                if p and p[2] == p[1] - 1 and p[5] + 1 == r[1]: p[5] += 1
                else: R.append([last[0], last[1], last[1] - 1, c, r[1], r[1]])
        R += [[q[0], q[1], q[1], c, 1, 0] for q in allx if home.get(q) == c]
        out += R
    return out


def install():
    vm = json.loads((B / "versemap.json").read_text(encoding="utf-8"))
    pairs = json.loads(OUT.read_text(encoding="utf-8"))
    new = {k: v for k, v in vm.items() if not k.startswith("pair:lut:")}
    new["lut"] = {b: r for b, r in vm["lut"].items() if int(b) < 66}
    new["lut"].update((b, r) for b, r in pairs["kjv"].items() if r)
    new.update(("pair:lut:" + p, t) for p, t in pairs.items())
    with open(B / "versemap.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(new, f, separators=(",", ":"))
    print("versemap.json: lut 66+ and", len(pairs), "pair tables in place")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache"); ap.add_argument("--only")
    ap.add_argument("--apply", action="store_true"); ap.add_argument("--install", action="store_true")
    a = ap.parse_args()
    if a.install: return install()
    if not a.cache: ap.error("--cache DIR")
    cache = Path(a.cache).resolve(); cache.mkdir(parents=True, exist_ok=True)
    res = {}
    for pid in ([a.only] if a.only else FILES):
        raw = one(pid, cache)
        L, X = json.loads((B / "bibles/de_luther.json").read_text(encoding="utf-8")), json.loads((B / ("bibles/%s.json" % FILES[pid])).read_text(encoding="utf-8-sig"))
        res[pid] = {str(b): runs(L[b]["chapters"], X[b]["chapters"], corrected(pid, b, g)) for b, g in raw.items()}
        q = [z for b, g in raw.items() for z in corrected(pid, b, g)]
        print(pid, "books", len(raw), "runs", sum(map(len, res[pid].values())), "1:1", sum(len(e) == 1 == len(y) for e, y in q),
              "joined", sum(bool(e and y) and len(e) + len(y) > 2 for e, y in q), "lut alone", sum(len(e) for e, y in q if not y),
              "partner alone", sum(len(y) for e, y in q if not e), flush=True)
    if a.only: return
    text = "{\n" + ",\n".join(json.dumps(k) + ": " + json.dumps(v, separators=(",", ":")) for k, v in res.items()) + "\n}\n"
    print("same as the file on disk" if OUT.exists() and OUT.read_text(encoding="utf-8") == text else "DIFFERS from the file on disk")
    if a.apply:
        OUT.write_text(text, encoding="utf-8", newline="\n"); print("wrote", OUT)


if __name__ == "__main__":
    main()
