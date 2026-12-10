# -*- coding: utf-8 -*-
"""Trimmed ruling view of a Thorlaks RULING_PACKET.md (0 tokens). Owner 2026-11-06: «do both» (trim + DeepSeek draft).

Measured 2026-11-06: ~94 % of Claude spend is main-session context, and a page's packet (~60-80k chars) rides in it
for every later turn. The decisions are the ADJ_UNSETTLED sites; the packet also carries both full stitched reads and
every look's verdict on sites the candidate ALREADY settled. This prints only what a ruling needs, built from the
packet itself (works on ruled and unruled pages alike; s12v/rule_view.py needs the staged _work files instead):

  - every unsettled site, each followed by every look's VERDICT + «seen» line for it (rule 11 counts the seen text)
  - the candidate verses (the text the rule rows edit)
  - the non-empty candidate_*.json screens, the looks' NOTES bullets, both reads' FINDINGS

  thorlaks_packet_trim.py --page 288              print the view + a stats line to stderr
  thorlaks_packet_trim.py --page 288 --apply      also write lean_p288/RULING_TRIM.md (refuses to overwrite; --replace)
  thorlaks_packet_trim.py --run 20261106_1256     every page of a campaign run -> ONE RULING_BATCH_<id>_TRIM.md
  thorlaks_packet_trim.py --selftest              p210 must match every site; the same packet with the W1 sections
                                                  cut must report them MISSING and exit 2 (known-bad control)

Exit 2 = a look gave a pick for a site but no matching look line was found: the view is INCOMPLETE, rule from the full
packet. Anything not here (row-end checks, images, attestation counts) comes from the usual tools, never a guess.
"""
import argparse, json, re, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = Path("C:/Projects/Hexapla-releases"); LEAN = R / "_work/_scratch/deu_common"; CAMP = R / "_work/_scratch/campaign"
SEC = re.compile(r"^===== (.+?) =====\s*$")
UNS = re.compile(r"^p\d+ c\d+ (line\d+(?:-line\d+)?) v(\d+) A=(.*?) B=(.*?) picks (\{.*\})\s*$")


def sections(text):
    out, name, buf = {}, None, []
    for line in text.splitlines():
        m = SEC.match(line)
        if m:
            if name:
                out[name] = "\n".join(buf)
            name, buf = m.group(1).strip(), []
        elif name:
            buf.append(line)
    if name:
        out[name] = "\n".join(buf)
    return out


def pick(secs, suffix):
    return {k: v for k, v in secs.items() if re.search(suffix, k)}


def subsection(text, head):
    """Body of a '## <head...>' section up to the next '## '."""
    m = re.search(rf"^## {head}[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""


def look_lines(secs):
    looks = {}
    for name, body in pick(secs, r"_ADJ_RESULT_W\d_CHUNK\d+\.md$").items():
        w = re.search(r"_(W\d)_CHUNK", name).group(1)
        lines = body.splitlines()
        for i, ln in enumerate(lines):
            if " | A=" in ln and "VERDICT" in ln:
                seen = lines[i + 1].strip() if i + 1 < len(lines) and lines[i + 1].strip().startswith("seen") else ""
                looks.setdefault(w, []).append((ln.strip(), seen))
    return looks


def trim(packet_text, page_label=""):
    secs = sections(packet_text)
    uns_k = list(pick(secs, r"_ADJ_UNSETTLED\.txt$"))
    cand_k = list(pick(secs, r"_CANDIDATE\.md$"))
    assert len(uns_k) == 1 and len(cand_k) == 1, f"packet must hold ONE unsettled + ONE candidate: {uns_k} {cand_k}"
    uns = [l for l in secs[uns_k[0]].splitlines() if l.strip()]
    looks = look_lines(secs)
    out, missing, parsed = [], [], 0
    out.append(f"=== UNSETTLED {len(uns)} (each look's VERDICT + seen; rule 11 counts the seen text)")
    for u in uns:
        out.append(u)
        m = UNS.match(u.strip())
        if not m:
            out.append("    !! unparsed site line - check the full packet")
            missing.append(u); continue
        parsed += 1
        rows, v, a, b, picks = m.groups()
        try:
            picks = eval(picks, {"__builtins__": {}})          # a printed python dict of short strings
        except Exception:
            picks = {}
        found = set()
        for w in sorted(looks):
            for ln, seen in looks[w]:
                if ln.startswith(f"{rows} | v{v} | A={a} |") and f"| B={b} |" in ln:
                    out.append(f"    {w}: {ln.split('VERDICT:', 1)[1].strip()}  {seen}")
                    found.add(w)
        lost = [w for w in picks if w not in found]
        if lost:
            out.append(f"    !! NO look line found for {lost} (they gave a pick) - rule this site from the full packet")
            missing.append(u)
    cand = secs[cand_k[0]]
    i = cand.find("\n## ")
    out.append("\n=== CANDIDATE (verses; the rule rows edit this text)")
    out.append("\n".join(l for l in cand[i + 1:].splitlines() if l.strip()) if i >= 0 else cand)
    scr = []
    for name, body in pick(secs, r"^candidate_\w+\.json$").items():
        b = body.strip()
        if len(b) > 2 and b not in ("{}", "[]", "null"):
            try:
                b = json.dumps(json.loads(b), ensure_ascii=False, separators=(",", ":"))
            except json.JSONDecodeError:
                pass
            scr.append(f"{name}: {b}")
    out.append("\n=== SCREENS (non-empty candidate_*.json)\n" + ("\n".join(scr) if scr else "(none)"))
    notes = []
    for name, body in sorted(pick(secs, r"_ADJ_RESULT_W\d_CHUNK\d+\.md$").items()):
        n = subsection(body, "NOTES")
        if n and n.strip("- ").strip():
            tag = re.search(r"(W\d_CHUNK\d+)", name).group(1)
            notes.append(f"[{tag}]\n{n}")
    out.append("\n=== LOOK NOTES\n" + ("\n".join(notes) if notes else "(none)"))
    for name, body in sorted(pick(secs, r"_read[AB]_[\d-]+\.md$").items()):
        f = subsection(body, "FINDINGS")
        tag = re.search(r"_(read[AB])_", name).group(1)
        out.append(f"\n=== FINDINGS {tag}\n" + (f or "(none)"))
    text = "\n".join(out) + "\n"
    stats = {"page": page_label, "sites": len(uns), "parsed": parsed, "missing": len(missing),
             "chars_full": len(packet_text), "chars_trim": len(text),
             "cut_pct": round(100 * (1 - len(text) / max(1, len(packet_text))), 1)}
    return text, stats


def page_packet(pg):
    return LEAN / f"lean_p{pg}" / "RULING_PACKET.md"


def selftest():
    full = page_packet(210).read_text(encoding="utf-8")
    t, s = trim(full, "p210")
    assert s["sites"] > 0 and s["missing"] == 0, f"control: p210 must match every site {s}"
    cut = "\n".join(l for l in re.split(r"(?=^===== )", full, flags=re.M) if "_ADJ_RESULT_W1_" not in l.split("\n", 1)[0])
    t2, s2 = trim(cut, "p210-noW1")
    assert s2["missing"] > 0 and "NO look line found for ['W1'" in t2, f"known-bad: cutting W1 must report MISSING {s2}"
    print("SELFTEST OK", json.dumps(s), "| known-bad", json.dumps({k: s2[k] for k in ("sites", "missing")}))


def write(path, text, replace):
    if path.exists() and not replace:
        sys.exit(f"REFUSE: {path} exists (--replace to regenerate)")
    path.write_text(text, encoding="utf-8", newline="\n")
    print("wrote", path, file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", type=int); ap.add_argument("--run"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--apply", action="store_true"); ap.add_argument("--replace", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="stats only")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    rc = 0
    if a.page:
        p = page_packet(a.page)
        assert p.is_file(), f"no packet {p}"
        text, s = trim(p.read_text(encoding="utf-8"), f"p{a.page}")
        hdr = f"# p{a.page} TRIMMED RULING VIEW (thorlaks_packet_trim.py) - full packet: {p}\n\n"
        if not a.quiet:
            print(hdr + text)
        print("STATS", json.dumps(s), file=sys.stderr)
        if a.apply:
            write(p.parent / "RULING_TRIM.md", hdr + text, a.replace)
        rc = 2 if s["missing"] else 0
    elif a.run:
        d = CAMP / a.run
        batch = sorted(d.glob("RULING_BATCH_*.md"))
        assert len(batch) == 1, f"expected ONE RULING_BATCH in {d}: {batch}"
        pages = re.findall(r"^(\d+) \| \S+ \| PACKET \|", batch[0].read_text(encoding="utf-8"), re.M)
        parts = [f"# RULING BATCH {a.run} - TRIMMED ({len(pages)} page(s)); full batch: {batch[0]}\n"]
        for pg in pages:
            text, s = trim(page_packet(pg).read_text(encoding="utf-8"), f"p{pg}")
            print("STATS", json.dumps(s), file=sys.stderr)
            parts.append(f"\n# ===== p{pg} (full packet {page_packet(pg)}) =====\n" + text)
            rc = 2 if s["missing"] else rc
        out = "".join(parts)
        if not a.quiet and not a.apply:
            print(out)
        if a.apply:
            write(batch[0].with_name(batch[0].stem + "_TRIM.md"), out, a.replace)
    else:
        ap.error("--page, --run or --selftest")
    sys.exit(rc)


if __name__ == "__main__":
    main()
