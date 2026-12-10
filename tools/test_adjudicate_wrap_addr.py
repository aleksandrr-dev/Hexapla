#!/usr/bin/env python
u"""Control for column-wrap addresses in `thorlaks_adjudicate_merge._lines_of`.

THE DEFECT (Psalms p493 / p540, dz15 2026-12-05)
------------------------------------------------
The settled gutter carrier (dz14-K443) gives a verse that ends on line01's
right half a DESCENDING address: Psalm 12:8 on p493 is `line52-line01`.
`_lines_of` read it as min..max = lines 1-52, so chapter 12 claimed every
chapter-11 line, `line_chapters` dropped lines 1-26 as ambiguous, and 11
verdicts on p493 (9 on p540) refused as unkeyed.

WHAT THIS ASSERTS - BOTH DIRECTIONS
-----------------------------------
  * FIXED: with the page's real shape (11:1 line01-05 ... 12:8 line52-01) a
    v1 verdict addressed `line02-line05` resolves to chapter 11, and line01
    (claimed by both chapters) is dropped, not guessed.
  * KNOWN-BAD: `HEXAPLA_NO_WRAPADDR=1` restores min..max and the same verdict
    is unkeyed (None). A control that cannot fail is not a control.

Exit 0 = both directions held. Exit 1 = they did not.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

PROBE = r"""
import json, sys
sys.path.insert(0, %r)
import thorlaks_adjudicate_merge as m
addr = {(11, 1): 'line01-line05', (11, 7): 'line24-line26',
        (12, 1): 'line29-line30', (12, 8): 'line52-line01'}
ch_of = m.line_chapters(addr, addr)
res = m.chapter_resolver(sorted(addr), ch_of)
print(json.dumps(dict(v1=res(1, 'line02-line05'), v8=res(8, 'line52'),
                      line01=ch_of.get(1), line03=ch_of.get(3))))
""" % HERE


def probe(bad):
    env = dict(os.environ)
    env.pop("HEXAPLA_NO_WRAPADDR", None)
    if bad:
        env["HEXAPLA_NO_WRAPADDR"] = "1"
    out = subprocess.run([sys.executable, "-X", "utf8", "-c", PROBE], env=env,
                         capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        print(out.stderr)
        return None
    return json.loads(out.stdout.strip().splitlines()[-1])


def main():
    good, bad = probe(False), probe(True)
    print("fixed    :", good)
    print("known-bad:", bad)
    ok = (good is not None and bad is not None
          and good == dict(v1=11, v8=12, line01=None, line03=11)
          and bad["v1"] is None and bad["line03"] is None)
    print("PASS both directions" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
