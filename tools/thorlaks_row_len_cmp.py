# Verbatim copy (2026-11-06, s13o) of C:/Projects/Hexapla-releases/_work/_scratch/gen_common/row_len_cmp.py, moved beside thorlaks_page_driver.py; paths unchanged.
"""Compare per-row text length of read A vs read B for one Genesis page (0 tokens; rev_common copy, derive_gen_generators.py).
Flags rows where one read is much shorter: a truncated half, not a reading."""
import glob, re, sys
page = sys.argv[1] if len(sys.argv) > 1 else "p124"
W = "C:/Projects/Hexapla-releases/_work"

def rows(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        sec = None
        for ln in open(f, encoding="utf-8"):
            if ln.startswith("## "):
                sec = ln.strip()
                continue
            m = re.match(r"^(line\d+) \| (.*)$", ln.rstrip("\n"))
            if m and sec == "## LINES":
                out[m.group(1)] = m.group(2)
    return out

a = rows(f"{W}/gen_{page}_CROP_READ_CHUNK*.md")
b = rows(f"{W}/gen_{page}_CROP_READB_CHUNK*.md")
if not a or not b:
    sys.exit("FAILED: a read has no rows")
flag = 0
for k in sorted(set(a) | set(b)):
    la, lb = len(a.get(k, "")), len(b.get(k, ""))
    if min(la, lb) < 0.75 * max(la, lb) and max(la, lb) > 20:
        flag += 1
        print(f"{k}: A {la} / B {lb}  shorter={'A' if la < lb else 'B'}")
print(f"rows A {len(a)} B {len(b)}, flagged {flag}")
