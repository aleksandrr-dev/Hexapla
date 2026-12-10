# -*- coding: utf-8 -*-
"""Native SORT LOOK for a hedged Thorlaks read (FABLE_RULING_s13k, owner s13j ADDENDUM (1)). One inline call per read.

A hedged read wrote `[?]` at f-position glyphs it never saw at native scale. This tool keeps that read (X) and settles
those glyphs with ONE inline Sonnet look that reports FEATURES only (rule 13: ascender / descender / bar); the letter is a
0-token function of the features (MAP below, rule 13's exact signature). Five hidden controls (ß2 f2 þ1, settled sites of
merged pages of the same kit) void the look if any is wrong or «not visible». The partner read is never shown to the look
and is never a correction source: it is only used for the REPORTED arm-5 agreement.

  plan   --page 288 --series B [--apply]   sites (from X alone, § 4), sheets (both halves, <= 1.15 MP / 1568 px, refuse
                                           rc 2 rather than downscale), prompt, sheet key -> lean_pNNN/sortlook_X/
  look   --page 288 --series B [--apply]   ONE inline worker (note SORT_NOTE), receipt lean_pNNN/sortlook_X/worker/
  score  --page 288 --series B             arms 1-4 (PASS/FAIL) + arm 5 + yes/yes/neither, SCORE.json; rc 0 PASS
  patch  --page 288 --series B [--apply]   only after PASS: one-token exact-once replacements in X's own chunks, a NOTES
                                           line per site, chunk_check rc unchanged, published copies moved aside
  selftest                                 § 7 (a)-(f); every --apply refuses unless it is rc 0

Pre-registered PASS (FABLE_RULING_s13k § 7): (1) exact coverage; (2) 5/5 controls right; (3) <= 1/2 of the non-control
sites remain [?]; (4) the patched pair passes gate G unchanged (rc 0). Gate G on a patched read is the LOOK's yield, not
the read's profile. Arm 5 (batch gate only, never a page gate): agreement with the good read at aligned words.
STOP (to the owner): any arm 1-4 FAIL; yes/yes/neither the majority of the triple-answered real sites on the pilot.
Never cured by re-looking, re-tuning MAP or re-drawing controls.
"""
import argparse, glob, json, os, random, re, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = Path("C:/Projects/Hexapla-releases"); W = R / "_work"; T = Path("C:/Projects/Hexapla/tools")
LEAN = W / "_scratch/deu_common"
GATE = W / "batch_tools/read_sort_profile_gate.py"
KEY_DEFAULT = W / "_scratch/s13l/CONTROL_KEY_genesis_kit1.json"
MAX_MP = float(os.environ.get("HEXAPLA_COMPOSITE_MP", "1.15"))
MAX_SIDE, LAB, RULE = 1568, 90, 3
ROW = re.compile(r"^(\s*)(line\d{2,3})(\s*\|\s*)(.*)$")
OTHER_BRACKET = re.compile(r"\[(?!\?\]|HN\])[^\]]*\]")
LETTER = re.compile(r"[^\W\d_]")
PUNCT = ".,:;+!?()«»\"'"

PROMPT = """SORT LOOK p%d read %s. The attached sheets show single print rows at NATIVE scale, each row as its LEFT half and its RIGHT half (a small overlap at the cut), labelled rNN L and rNN R in red. There is nothing further to open and nothing to transcribe. For EACH site below, find the word as written and look at the ONE glyph standing where `[?]` is written in it. Report only what you SEE of that one glyph on these pixels - never what the word should be, never a feature seen on another row:
 (1) asc - does the stem rise clearly above the x-height of its neighbours: yes / no / not visible
 (2) desc - does the glyph reach clearly below the baseline: yes / no / not visible
 (3) bar - crossbar (a bar crossing the stem near x-height) / closed bowl (a loop closed against the stem) / neither / not visible
If `[?]` does not stand for one single glyph (the word, a blot, a numeral, several letters, a cut at the strip edge), answer kind whole-word. If the glyph is not a stem-shaped letter at all, answer kind other. «not visible» is a correct answer whenever you are not sure; a guess is worse than «not visible». Name no letter anywhere in your answer.
Return ONE JSON object, no Markdown fences: {"sites":[{"id":"S01","asc":"yes|no|not visible","desc":"yes|no|not visible","bar":"crossbar|closed bowl|neither|not visible"}, {"id":"S02","kind":"whole-word|other"}, ...]} - every site exactly once, in order, no other keys.
SITES (id | sheet | row label | the word as read):
%s"""

ASC = DESC = {"yes", "no", "not visible"}
BAR = {"crossbar", "closed bowl", "neither", "not visible"}
KIND = {"whole-word", "other"}


def map_answer(e):
    """FABLE_RULING_s13k § 2, the whole table: exactly three triples are lettered, everything else stays [?]."""
    if "kind" in e:
        return "[?]"
    t = (e.get("asc"), e.get("desc"), e.get("bar"))
    if os.environ.get("HEXAPLA_SORTMAP_LOOSE") == "1":  # KNOWN-BAD control: main's pre-ruling M3 («stated, no bar, no bowl -> ß»)
        if "not visible" in t or None in t:
            return "[?]"
        return "f" if t[2] == "crossbar" else "þ" if t[2] == "closed bowl" else "ß"
    return {("yes", "yes", "crossbar"): "f", ("yes", "yes", "closed bowl"): "þ", ("no", "yes", "neither"): "ß"}.get(t, "[?]")


def is_yyn(e):
    return "kind" not in e and (e.get("asc"), e.get("desc"), e.get("bar")) == ("yes", "yes", "neither")


# ---------------------------------------------------------------- sites (from X alone)
def body_text(txt):
    s = txt.strip()
    return not (s.startswith("[running head") or s.startswith("[chapter heading"))


def tokens(txt):
    """Whitespace/slash tokens with their spans; other bracket groups (not [?] / [HN]) are masked first."""
    masked = OTHER_BRACKET.sub(lambda m: " " * len(m.group(0)), txt)
    return [(m.start(), m.end(), txt[m.start():m.end()]) for m in re.finditer(r"[^\s/]+", masked)]


def glued_q(tok):
    """Indexes (k-th [?] in tok) of every [?] glued to a letter on either side ([HN] counts as a letter)."""
    flat = tok.replace("[HN]", "N")
    out, k = [], 0
    for m in re.finditer(r"\[\?\]", flat):
        before = flat[m.start() - 1] if m.start() else ""
        after = flat[m.end()] if m.end() < len(flat) else ""
        if (before and LETTER.match(before)) or (after and LETTER.match(after)):
            out.append(k)
        k += 1
    return out


def show(tok, k):
    """The word as read, the k-th [?] kept, any other [?] in it written `_` (so the look knows WHICH glyph)."""
    parts = tok.strip(PUNCT).split("[?]")
    return "".join(p + ("" if i == len(parts) - 1 else ("[?]" if i == k else "_")) for i, p in enumerate(parts))


def chunk_rows(path):
    sect, rows = None, []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").split("\n")):
        if line.startswith("## "):
            sect = line[3:].strip().upper(); continue
        m = ROW.match(line)
        if m and sect == "LINES":
            rows.append((n, m.group(2), m.group(4)))
    return rows


def find_sites(chunks):
    sites = []
    for f in chunks:
        for n, ln, txt in chunk_rows(f):
            if ln in ("line00", "line01", "line02") and not body_text(txt):
                continue
            if not body_text(txt):
                continue
            toks = tokens(txt)
            for a, b, tok in toks:
                for k in glued_q(tok):
                    sites.append({"chunk": Path(f).name, "lineno": n, "line": ln, "token": tok, "k": k,
                                  "word": show(tok, k), "dups": sum(1 for _, _, t in toks if t == tok)})
    return sites


# ---------------------------------------------------------------- sheets
def font():
    from PIL import ImageFont
    try:
        return ImageFont.truetype("arial.ttf", 22)
    except OSError:
        return ImageFont.load_default()


def halves(png):
    from PIL import Image
    im = Image.open(png).convert("RGB")
    half = im.width // 2
    return [("L", im.crop((0, 0, min(half + 30, im.width), im.height))), ("R", im.crop((half - 30, 0, im.width, im.height)))]


def pack(rows):
    """rows: [(label, [(side, img), ...])] in label order -> list of sheets, each a list of rows; refuse (rc 2) rather than
    downscale: a sheet over MAX_MP or MAX_SIDE px a side would be read below native scale."""
    width = LAB + max(im.width for _, hs in rows for _, im in hs)
    if width > MAX_SIDE:
        print(f"REFUSED: sheet width {width} > {MAX_SIDE}", file=sys.stderr); sys.exit(2)
    max_h = min(MAX_SIDE, int(MAX_MP * 1e6 / width))
    sheets, cur, h = [], [], 0
    for lab, hs in rows:
        rh = sum(im.height + RULE for _, im in hs)
        if rh > max_h:
            print(f"REFUSED: row {lab} needs {rh} px > {max_h} px at {MAX_MP} MP (would be downscaled below native)", file=sys.stderr)
            sys.exit(2)
        if h + rh > max_h:
            sheets.append(cur); cur, h = [], 0
        cur.append((lab, hs)); h += rh
    if cur:
        sheets.append(cur)
    return sheets, width


def draw(sheet, width, path):
    from PIL import Image, ImageDraw
    hgt = sum(im.height + RULE for _, hs in sheet for _, im in hs)
    c = Image.new("RGB", (width, hgt), "white"); d = ImageDraw.Draw(c); fn = font(); y = 0
    for lab, hs in sheet:
        for side, im in hs:
            c.paste(im, (LAB, y))
            d.text((4, y + im.height // 2 - 11), f"{lab} {side}", fill="red", font=fn)
            y += im.height
            d.line((0, y + 1, width, y + 1), fill="red", width=RULE)
            y += RULE
    assert c.width * c.height <= MAX_MP * 1e6 and max(c.size) <= MAX_SIDE, c.size
    c.save(path)
    return c.size


# ---------------------------------------------------------------- page context
def ctx(a):
    pg = f"p{a.page}"
    rd = LEAN / f"lean_{pg}"
    x = a.series; y = "A" if x == "B" else "B"
    pat = lambda s: f"gen_{pg}_CROP_READ{'B' if s == 'B' else ''}_CHUNK*.md"
    cx = sorted((rd / f"read{x}").glob(pat(x))); cy = sorted((rd / f"read{y}").glob(pat(y)))
    assert cx, f"no read{x} chunks in {rd}"
    return {"pg": pg, "rd": rd, "x": x, "y": y, "cx": cx, "cy": cy, "pat_x": pat(x), "pat_y": pat(y),
            "kit": R / "research/_prep" / a.kit / pg, "out": rd / f"sortlook_{x}"}


def plan(a):
    c = ctx(a)
    sites = find_sites(c["cx"])
    dup = [s for s in sites if s["dups"] > 1]  # § 7 (f): a token twice in its row cannot be patched exactly once
    sites = [s for s in sites if s["dups"] == 1]
    for s in dup:
        print(f"  NOT LISTED (token twice in its row, stays [?]): {s['line']} {s['word']}")
    key = json.loads(Path(a.key).read_text(encoding="utf-8"))
    assert sorted(k["letter"] for k in key) == sorted("ßßffþ"), "control key must be ß x2, f x2, þ x1"
    assert all(int(k["page"]) != a.page for k in key), "a control from the page under look"
    real_rows = sorted({s["line"] for s in sites})
    entries = [("real", ln, c["kit"] / f"{ln}.png") for ln in real_rows] + \
              [("ctl", i, R / k["crop"]) for i, k in enumerate(key)]
    random.Random(a.page).shuffle(entries)
    labels = {}
    rows = []
    for i, (kind, ref, png) in enumerate(entries, 1):
        lab = f"r{i:02d}"; labels[(kind, ref)] = lab
        assert png.is_file(), png
        rows.append((lab, halves(png)))
    sheets, width = pack(rows)
    sheet_of = {lab: n for n, sh in enumerate(sheets, 1) for lab, _ in sh}
    items = [dict(s, label=labels[("real", s["line"])], ctl=None) for s in sites] + \
            [{"label": labels[("ctl", i)], "word": k["word_q"], "ctl": i, "line": k["line"], "token": None, "k": 0}
             for i, k in enumerate(key)]
    order = {lab: n for n, lab in enumerate(sorted(sheet_of))}
    items.sort(key=lambda s: (order[s["label"]], s["ctl"] is not None, s.get("lineno", 0)))
    for n, s in enumerate(items, 1):
        s["id"] = f"S{n:02d}"; s["sheet"] = f"sheet{sheet_of[s['label']]}"
    names = [f"sortlook_p{a.page}_{c['x']}_sheet{n}.png" for n in range(1, len(sheets) + 1)]
    listing = "\n".join(f"{s['id']} | {s['sheet']} | {s['label']} | {s['word']}" for s in items)
    prompt = PROMPT % (a.page, c["x"], listing) + "\nSHEETS: " + ", ".join(names)
    n_real = sum(1 for s in items if s["ctl"] is None)
    print(f"p{a.page} read {c['x']}: {n_real} sites on {len(real_rows)} rows + {len(key)} controls; {len(sheets)} sheet(s) "
          f"width {width}; not listed (doubled token) {len(dup)}; multi-[?] words "
          f"{sum(1 for s in sites if '_' in s['word'])}")
    for s in items:
        print("  ", s["id"], s["sheet"], s["label"], s["word"], "" if s["ctl"] is None else "(ctl)", s.get("line", ""))
    if not a.apply:
        print("DRY RUN: nothing written. CREATE", c["out"])
        return
    selftest_gate()
    assert not c["out"].exists(), f"refuse overwrite {c['out']}"
    c["out"].mkdir(parents=True)
    for n, sh in enumerate(sheets, 1):
        print("sheet", names[n - 1], draw(sh, width, c["out"] / names[n - 1]))
    (c["out"] / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
    (c["out"] / "SITES.json").write_text(json.dumps({"items": items, "key": key, "sheets": names, "labels":
        {lab: f"{k}:{r}" for (k, r), lab in labels.items()}}, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print("WROTE", c["out"])


def look(a):
    sys.path.insert(0, str(T))
    import thorlaks_lean_page as lp
    c = ctx(a)
    prompt = (c["out"] / "prompt.txt").read_text(encoding="utf-8")
    imgs = [c["out"] / n for n in json.loads((c["out"] / "SITES.json").read_text(encoding="utf-8"))["sheets"]]
    mode = lp.worker_mode("sortlook")
    print("WORKER", c["out"] / "worker", "mode", mode, "sheets", len(imgs), "note", repr(lp.note_for("sortlook")[:120]))
    assert mode == "inline", "the sort look is inline only (every sheet is attached)"
    if not a.apply:
        return
    selftest_gate()
    lp.worker(prompt, c["out"] / "worker", imgs, kind="sortlook")


# ---------------------------------------------------------------- scoring
def parse_answer(txt):
    t = txt.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    return json.loads(t[t.index("{"):t.rindex("}") + 1])


def coverage(items, ans):
    ids = [s["id"] for s in items]
    got = [e.get("id") for e in ans.get("sites", [])]
    bad = []
    if sorted(got) != sorted(ids) or len(set(got)) != len(got):
        bad.append(f"ids: missing {sorted(set(ids) - set(got))} extra {sorted(set(got) - set(ids))} dup {len(got) - len(set(got))}")
    for e in ans.get("sites", []):
        keys = set(e) - {"id"}
        ok = (keys == {"kind"} and e["kind"] in KIND) or (keys == {"asc", "desc", "bar"} and e["asc"] in ASC and e["desc"] in DESC and e["bar"] in BAR)
        if not ok:
            bad.append(f"malformed {e}")
    return bad, got == ids


def align_letter(word, good_rows, line):
    """The good read's letter at the site: the unique token on the SAME lineNN matching the word with [?] as one glyph."""
    txt = good_rows.get(line)
    if txt is None:
        return None
    pat = re.escape(word).replace(re.escape("[?]"), "(.)").replace("_", ".+?")
    hits = [m.group(1) for _, _, t in tokens(txt) for m in [re.fullmatch(pat, t.strip(PUNCT))] if m]
    return hits[0] if len(hits) == 1 else None


def evaluate(items, key, ans, good_rows):
    """Arms 1-3 + arm 5 + the yes/yes/neither class, from data only (no files): the selftest calls this."""
    res = {"arm1_coverage": None, "arm2_controls": None, "arm3_remaining": None, "void": [], "classes": {}}
    bad, in_order = coverage(items, ans)
    res["arm1_coverage"] = not bad; res["coverage_problems"] = bad; res["in_order"] = in_order
    if bad:
        res["void"].append("coverage"); return res
    by = {e["id"]: e for e in ans["sites"]}
    ctl_ok = []
    for s in items:
        e = by[s["id"]]; s["answer"] = e; s["mapped"] = map_answer(e)
        if s["ctl"] is not None:
            want = key[s["ctl"]]["letter"]
            ctl_ok.append((s["id"], want, s["mapped"], e))
    wrong = [x for x in ctl_ok if x[1] != x[2]]
    if os.environ.get("HEXAPLA_NO_CTLVOID") == "1":  # KNOWN-BAD control: controls are scored but never void
        wrong = []
    res["arm2_controls"] = not wrong
    res["controls"] = [f"{i} key {w} mapped {m} answer {json.dumps(e, ensure_ascii=False)}" for i, w, m, e in ctl_ok]
    if wrong:
        res["void"].append("control " + "; ".join(f"{i} key {w} mapped {m}" for i, w, m, _ in wrong))
    real = [s for s in items if s["ctl"] is None]
    for s in real:
        res["classes"][s["mapped"]] = res["classes"].get(s["mapped"], 0) + 1
    remaining = sum(1 for s in real if s["mapped"] == "[?]")
    res["arm3_remaining"] = f"{remaining}/{len(real)}"; res["arm3"] = remaining * 2 <= len(real)
    triples = [s for s in real if "kind" not in s["answer"]]
    res["yyn"] = f"{sum(1 for s in triples if is_yyn(s['answer']))}/{len(triples)} triple-answered real sites"
    res["yyn_majority"] = sum(1 for s in triples if is_yyn(s["answer"])) * 2 > len(triples)
    agree = comp = 0
    for s in real:
        if s["mapped"] == "[?]":
            continue
        g = align_letter(s["word"], good_rows, s["line"])
        s["good"] = g
        if g in ("f", "þ", "ß"):
            comp += 1; agree += g == s["mapped"]
    res["arm5_agreement"] = f"{agree}/{comp}"; res["arm5_ok"] = comp == 0 or agree * 3 >= 2 * comp
    return res


def replacements(items, chunk_texts):
    """{chunk: new_text}, notes per chunk; exact-once token replace; refuse (raise) on 0 or >1 token matches."""
    new = dict(chunk_texts); notes = {}
    plan_ = {}
    for s in items:
        if s["ctl"] is not None or s.get("mapped", "[?]") == "[?]":
            continue
        plan_.setdefault((s["chunk"], s["lineno"], s["token"]), []).append(s)
    for (ch, lineno, tok), ss in plan_.items():
        lines = new[ch].split("\n")
        m = ROW.match(lines[lineno]); assert m, (ch, lineno)
        txt = m.group(4)
        hits = [t for t in tokens(txt) if t[2] == tok]
        if len(hits) != 1:
            raise ValueError(f"REFUSE {ch} {m.group(2)} token {tok!r} matches {len(hits)} times (exact-once)")
        a, b, _ = hits[0]
        parts = tok.split("[?]")
        rep = {s["k"]: s["mapped"] for s in ss}
        newtok = "".join(p + ("" if i == len(parts) - 1 else rep.get(i, "[?]")) for i, p in enumerate(parts))
        lines[lineno] = m.group(1) + m.group(2) + m.group(3) + txt[:a] + newtok + txt[b:]
        new[ch] = "\n".join(lines)
        for s in ss:
            e = s["answer"]
            notes.setdefault(ch, []).append(f"- sort look s13k: {s['line']} {s['word']} -> {s['mapped']} (asc {e['asc']}, desc {e['desc']}, "
                                            f"bar {e['bar']}) [{s['sheet']} {s['label']}]")
    for ch, ns in notes.items():
        t = new[ch].rstrip("\n").split("\n")
        idx = next((i for i, l in enumerate(t) if l.strip().upper() == "## NOTES"), None)
        if idx is None:
            t += ["", "## NOTES"] + ns
        else:
            end = next((i for i in range(idx + 1, len(t)) if t[i].startswith("## ")), len(t))
            t[end:end] = ns
        new[ch] = "\n".join(t) + "\n"
    return new, notes


def rows_of(chunks):
    return {ln: txt for f in chunks for _, ln, txt in chunk_rows(f)}


def chunk_rc(f, kit):
    return subprocess.run([sys.executable, "-X", "utf8", str(T / "thorlaks_chunk_check.py"), "--file", str(f), "--kit-dir", str(kit)],
                          capture_output=True, text=True, encoding="utf-8").returncode


def gate_rc(glob_a, glob_b):
    p = subprocess.run([sys.executable, "-X", "utf8", str(GATE), glob_a, glob_b], capture_output=True, text=True, encoding="utf-8", cwd=R)
    return p.returncode, p.stdout


def score(a, write=True):
    c = ctx(a)
    d = json.loads((c["out"] / "SITES.json").read_text(encoding="utf-8"))
    items, key = d["items"], d["key"]
    ans = parse_answer((c["out"] / "worker/result.txt").read_text(encoding="utf-8"))
    res = evaluate(items, key, ans, rows_of(c["cy"]))
    if not res["void"]:
        texts = {f.name: f.read_text(encoding="utf-8") for f in c["cx"]}
        new, notes = replacements(items, texts)
        sb = Path(tempfile.mkdtemp(prefix="sortlook_gate_"))
        for n, t in new.items():
            (sb / n).write_text(t, encoding="utf-8", newline="\n")
        ga, gb = (str(sb / c["pat_x"]), str(c["rd"] / f"read{c['y']}" / c["pat_y"]))
        rc, out = gate_rc(*((gb, ga) if c["x"] == "B" else (ga, gb)))
        res["arm4_gate_rc"] = rc; res["arm4_gate_out"] = out.strip().split("\n")[-6:]
        res["arm4_note"] = "gate G on a patched read = the look's yield, not the read's profile"
        res["n_replacements"] = sum(len(v) for v in notes.values())
        shutil.rmtree(sb)
    res["PASS"] = bool(not res["void"] and res["arm1_coverage"] and res["arm2_controls"] and res["arm3"] and res.get("arm4_gate_rc") == 0)
    res["STOP"] = (not res["PASS"]) or res["yyn_majority"]
    res["sites"] = [f"{s['id']} {s['label']} {s.get('line')} {s['word']} -> {s.get('mapped')} good={s.get('good')} "
                    f"{'CTL' if s['ctl'] is not None else ''} {json.dumps(s.get('answer'), ensure_ascii=False)}" for s in items]
    if write:
        (c["out"] / "SCORE.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return res, items, key, c


def patch(a):
    res, items, key, c = score(a, write=False)
    if not res["PASS"]:
        sys.exit(f"REFUSE: score is not PASS ({res['void']}, arm3 {res.get('arm3')}, gate {res.get('arm4_gate_rc')}); nothing patched")
    texts = {f.name: f.read_text(encoding="utf-8") for f in c["cx"]}
    new, notes = replacements(items, texts)
    for ch, ns in notes.items():
        for n in ns:
            print("PATCH", ch, n)
    pub = [W / f.name for f in c["cx"] if (W / f.name).exists()]
    for p in pub:
        print("MOVE ASIDE", p, "->", p.name + ".failed_hedge_s13k")
    if not a.apply:
        print(f"DRY RUN: {sum(len(v) for v in notes.values())} one-token replacements in {len(notes)} chunk(s); nothing written")
        return
    selftest_gate()
    before = {f.name: chunk_rc(f, c["kit"]) for f in c["cx"]}
    bak = c["out"] / "bak"; bak.mkdir(exist_ok=False)
    for f in c["cx"]:
        shutil.copy2(f, bak / f.name)
    for f in c["cx"]:
        if new[f.name] != texts[f.name]:
            f.write_text(new[f.name], encoding="utf-8", newline="\n")
    after = {f.name: chunk_rc(f, c["kit"]) for f in c["cx"]}
    if before != after:
        for f in c["cx"]:
            shutil.copy2(bak / f.name, f)
        sys.exit(f"REFUSE: chunk_check rc changed {before} -> {after}; chunks RESTORED from {bak}")
    for p in pub:
        p.rename(p.with_name(p.name + ".failed_hedge_s13k"))
    (c["out"] / "RECEIPT.md").write_text(
        f"# sort look p{a.page} read {c['x']} - PATCHED\n\nscore: {json.dumps({k: res[k] for k in res if k != 'sites'}, ensure_ascii=False)}\n"
        f"chunk_check rc before/after: {before}\nbak: {bak}\nmoved aside: {[str(p) for p in pub]}\n\n## NOTES lines\n"
        + "\n".join(n for ns in notes.values() for n in ns) + "\n", encoding="utf-8", newline="\n")
    print("PATCHED", sum(len(v) for v in notes.values()), "sites; chunk_check rc unchanged", after, "; receipt", c["out"] / "RECEIPT.md")


# ---------------------------------------------------------------- selftest (FABLE_RULING_s13k § 7 (a)-(f))
def selftest():
    fails = []
    def check(name, cond):
        print(("PASS " if cond else "FAIL ") + name); cond or fails.append(name)
    # (a) the whole answer space: 4 x 4 x 5 (asc x desc x bar incl. a missing/garbage value) + both kinds
    vals_a = ["yes", "no", "not visible", "?"]; vals_b = ["crossbar", "closed bowl", "neither", "not visible", "?"]
    lettered = {(x, y, z): map_answer({"asc": x, "desc": y, "bar": z}) for x in vals_a for y in vals_a for z in vals_b}
    lettered = {k: v for k, v in lettered.items() if v != "[?]"}
    check("(a) exactly the 3 rule-13 triples are lettered", lettered == {("yes", "yes", "crossbar"): "f",
          ("yes", "yes", "closed bowl"): "þ", ("no", "yes", "neither"): "ß"} and map_answer({"kind": "other"}) == "[?]"
          and map_answer({"kind": "whole-word"}) == "[?]")
    chunk = ("# fake\n\n## LINES\nline05 | komeñ [?]ra slage þeirra\nline08 | er sijnu [?]iell hñ til li[?]a\n"
             "line09 | [running head, not body text] [?]ra\nline10 | þu [?] Dauid a[?] og a[?]\n\n## NOTES\n- x\n")
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "gen_p999_CROP_READB_CHUNK1.md"; f.write_text(chunk, encoding="utf-8", newline="\n")
        sites = find_sites([f])
        check("site selection (glued only; head + whole-word excluded)", [s["word"] for s in sites] == ["[?]ra", "[?]iell", "li[?]a", "a[?]", "a[?]"])
        key = [{"letter": l, "word_q": w, "line": "line1%d" % i} for i, (l, w) in enumerate([("ß", "a[?]er"), ("ß", "y[?]er"), ("f", "o[?]t"), ("f", "[?]ra"), ("þ", "[?]ad")])]
        def items_with(real):
            it = [dict(s, ctl=None, label="r01", sheet="sheet1") for s in real] + \
                 [{"ctl": i, "word": k["word_q"], "line": k["line"], "label": "r02", "sheet": "sheet1", "token": None, "k": 0} for i, k in enumerate(key)]
            for n, s in enumerate(it, 1):
                s["id"] = f"S{n:02d}"
            return it
        good = {"line05": "komeñ ßra slage", "line08": "er sijnu ßiell hñ til lißa"}
        T_ = {"ß": {"asc": "no", "desc": "yes", "bar": "neither"}, "f": {"asc": "yes", "desc": "yes", "bar": "crossbar"},
              "þ": {"asc": "yes", "desc": "yes", "bar": "closed bowl"}}
        def answer(it, real_ans, ctl_override=None):
            out = []
            for s in it:
                e = dict(T_[key[s["ctl"]]["letter"]]) if s["ctl"] is not None else dict(real_ans.get(s["word"], T_["ß"]))
                if ctl_override and s["ctl"] == ctl_override[0]:
                    e = ctl_override[1]
                out.append(dict(id=s["id"], **e))
            return {"sites": out}
        real3 = sites[:3]
        texts = {f.name: chunk}
        # (b) all controls right, 3 real sites -> 3 one-token replacements
        it = items_with(real3); r = evaluate(it, key, answer(it, {}), good)
        new, notes = replacements(it, texts)
        check("(b) 5/5 controls -> 3 one-token replacements", not r["void"] and sum(len(v) for v in notes.values()) == 3
              and "komeñ ßra slage" in new[f.name] and "ßiell hñ til lißa" in new[f.name] and new[f.name].count("sort look s13k") == 3
              and r["arm5_agreement"] == "3/3")
        # (c) one control wrong -> VOID, 0 replacements
        it = items_with(real3); r = evaluate(it, key, answer(it, {}, (0, T_["f"])), good)
        check("(c) one control wrong -> VOID", bool(r["void"]) and not r["arm2_controls"])
        # (d) one control «not visible» -> VOID
        it = items_with(real3); r = evaluate(it, key, answer(it, {}, (4, {"asc": "not visible", "desc": "yes", "bar": "closed bowl"})), good)
        check("(d) one control not visible -> VOID", bool(r["void"]))
        # (e) a real site yes/yes/neither -> [?], counted separately
        it = items_with(real3); r = evaluate(it, key, answer(it, {"[?]ra": {"asc": "yes", "desc": "yes", "bar": "neither"}}), good)
        check("(e) yes/yes/neither -> [?] + separate count", it[0]["mapped"] == "[?]" and r["yyn"].startswith("1/3"))
        # (f) a token that occurs twice in its row -> refuse
        it = items_with([sites[3]]); r = evaluate(it, key, answer(it, {}), good)
        try:
            replacements(it, texts); refused = False
        except ValueError:
            refused = True
        check("(f) exact-once: a doubled token is refused", refused and sites[3]["dups"] == 2)
        # coverage: a missing id voids
        it = items_with(real3); ans = answer(it, {}); ans["sites"].pop(1)
        check("coverage miss -> VOID", "coverage" in evaluate(it, key, ans, good)["void"])
    print("SELFTEST", "FAIL " + ", ".join(fails) if fails else "rc 0")
    return 1 if fails else 0


def selftest_gate():
    if selftest() != 0:
        sys.exit("REFUSE --apply: selftest is not rc 0")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices="plan look score patch selftest".split())
    ap.add_argument("--page", type=int); ap.add_argument("--series", choices="AB")
    ap.add_argument("--kit", default="genesis_kit1"); ap.add_argument("--key", default=str(KEY_DEFAULT))
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if a.stage == "selftest":
        sys.exit(selftest())
    assert a.page and a.series, "--page and --series are required"
    if a.stage == "plan":
        plan(a)
    elif a.stage == "look":
        look(a)
    elif a.stage == "score":
        res = score(a)[0]
        print(json.dumps({k: v for k, v in res.items() if k != "sites"}, ensure_ascii=False, indent=1))
        sys.exit(0 if res["PASS"] else 1)
    elif a.stage == "patch":
        patch(a)


if __name__ == "__main__":
    main()
