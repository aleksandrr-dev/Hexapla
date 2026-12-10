# -*- coding: utf-8 -*-
"""Structurally check Þorláksbiblía chunk part-files against the KJV grid. 0 model tokens.

    python tools/thorlaks_part_check.py --book Matthew
    python tools/thorlaks_part_check.py --file research/_parts/matthew_p13-21.md

## Why this exists

Every defect found in Matthew on 2026-09-06 was found by this check and by
NOTHING ELSE — not by the chunk agent's own review, not by the coverage report,
not by `thorlaks_corpus_audit.py` (which only sees merged books):

  · idx 13-21 — FOUR verses split across page boundaries into two numbered
    lines each (12:4, 14:19, 16:27, 19:10). The agent reported «no merged
    verses». Each made its numeral appear twice.
  · idx 22-31 — Matthew 25:46 DROPPED ENTIRELY. Chapter 25 ran 1-45 contiguous
    with no gap, so only a count against the KJV grid could reveal it.
  · idx 22-31 — 24:2 merged into 24:1 (its numeral was transcribed as the
    Tironian `z`), and 24:15's numeral absent.

⚠⚠ **RUN IT ON EVERY PART FILE BEFORE THE BOOK IS MERGED.** After the merge the
per-chapter evidence is harder to attribute to a page, and the corpus audit
cannot see a verse whose text was silently joined to its neighbour.

## What it checks

  1. verse count per chapter against the KJV grid
  2. duplicate numerals   — the page-boundary-split signature
  3. gaps in the numeral sequence
  4. heading form: `## <Book> <N>` and nothing else. ⛔ `## Chapter N` is the
     old kit skeleton's form and breaks the merge tools; the skeleton was fixed
     2026-09-06 but part-files written before that still carry it.
  5. one verse per line at column 0 (a chunk written line-per-printed-line
     makes every count above meaningless — it is reported first and loudly)
  6. long-s left un-normalised
  7. the ø COUNT in the file, as a bare fact. ⛔ The ø RATE and its 19-31 %
     band are RETIRED (owner, 2026-09-20: ø option B corpus-wide — no ø pass
     and no ø rate, for any book). Under that ruling every new part file reads
     0 %, and 0 % is precisely NOT what option B means, so the old flag could
     only cry wolf. Do not restore it.
  8. unnumbered long lines INSIDE a chapter body, split into two named classes:
     page-boundary verse TAILS (join them to the verse above) and editorial
     NOTES (move them to a notes section). Both are defects and the fixes
     differ, so they are never reported under one label.

## ⚠⚠ THE GATE WAS COVERING HALF THE CORPUS — FIXED 2026-09-06

Run over all 44 part files, this script exited non-zero on **44 of 44**, and 22
of those were «<book> not found in the KJV asset; cannot check». A gate that
fails everything gates nothing: the numbered books had NEVER been verse-counted
by it. Two causes, both fixed:

  · the KJV asset spells them «1 Corinthians»; files and headings say
    `1corinthians`, `2cor`, `1 Timothy — Chapter 5`. See `canonical()`.
  · THREE heading forms carry scripture and only one was recognised. See
    `_CONNECTOR`.

Blind files afterwards: **1 of 44** — `romans_p136-137.md`, which really does
carry Romans 1:1-7 under no chapter heading at all. ⚠ Checked before reporting:
those seven verses ARE present in the merged `research/thorlaks_romans.md`, so
the defect is local to the part file and nothing was lost.

⛔ **VALIDATE ANY CHANGE TO THIS FILE AGAINST BOTH A KNOWN-GOOD AND A
KNOWN-BAD CASE.** A refactor on 2026-09-06 made `## Chapter 1` unresolvable and
Matthew 1 silently VANISHED from the report — the tool would have reported
FEWER problems and looked like an improvement. A check that hides a known
defect is worse than no check.

  known-good: `matthew_p13-21.md` = 0 problems (still true, verified 2026-09-09)
  known-bad:  `1corinthians_p158-163.md` = 1 problem, «18 `PROGRESS:` line(s)
              written INTO the transcription»

⚠⚠ **THE OLD KNOWN-BAD WENT STALE AND NOBODY NOTICED.** It was
`matthew_p4-12.md` = Matthew 1 at 24/25. That defect has since been REPAIRED,
so the file now reports 0 problems and the negative control had been silently
passing-by-vacancy — any change to this script could have broken its defect
detection completely and both «controls» would still have looked green. Found
2026-09-09 by running the documented control and noticing it did not fire.
▶ **When a known-bad case is fixed, replace it in this docstring in the same
commit.** A negative control that cannot fail is not a control.

⛔ HISTORICAL, AND NO LONGER ACTED ON HERE — the ø rate warning was retired
from this script on 2026-09-20 (owner: ø option B corpus-wide). Kept because it
still governs the books transcribed BEFORE the ruling, where a partly-placed
retrofit is a live defect, and because it records WHY a rate must not come back.

⛔⛔ A LOW ø RATE HAS THREE CAUSES AND THIS SCRIPT CANNOT TELL THEM APART.
Until 2026-09-09 the warning here said a low rate «means the read was done at
sheet resolution», which is one cause of three and the least likely now:

  1. **the retrofit is only partly PLACED.** This script counts ø IN THE FILE.
     Mark's adjudicators confirmed 302 ø across 18 pages — 13.2 % of
     o-positions — but 84 could not be located in the transcription, so the
     file holds 219 and reads ~9.6 %. Nothing was misread.
  2. **VOCABULARY.** p47 read 26.1 % on the same instrument, in the same
     session, that read 8.0 % on p46 one page away. The 19-31 % band is a
     per-BOOK claim, never a per-page one.
  3. sheet-resolution reading, the original hypothesis.

▶ Separate them before acting: `thorlaks_o_rate.py --book <B>` gives what was
read on the PAGE, `thorlaks_o_patch.py --book <B>` gives what could not be
placed. Only when those two agree is resolution a candidate at all — and the
fix for THAT is `tools/thorlaks_o_sheets.py`, not a re-read at the same
magnification.

⛔ EXIT CODE: non-zero if any chapter has a problem, so this can gate a merge.
A check that cannot run must never look like a check that passed: an unreadable
or heading-less file EXITS NON-ZERO rather than reporting zero problems.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from thorlaks_merge_page import is_v2_part, validate_part

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
REPO = Path(__file__).resolve().parent.parent
DATA = Path("C:/Projects/Hexapla-releases")
KJV = REPO / "app/src/main/assets/bibles/en_kjv.json"

# ⚠⚠ SELFTEST-ONLY KNOWN-BAD CONTROL. True only while selftest() is running, so
# it can never blind a real run. See no_grid().
_IN_SELFTEST = False


def no_grid():
    """Known-bad control: blind the per-chapter verse-count comparison.

    Reinstates exactly the blind-file defect fixed 2026-09-06, in which a part
    file was checked against NO grid while every other check still ran — so a
    dropped verse (Matthew 25:46) could not be seen and the file looked checked.

    ⛔ Gated on _IN_SELFTEST so a real run's grid is never disabled.
    """
    return _IN_SELFTEST and os.environ.get("HEXAPLA_NO_GRID") == "1"


def _grid_for(bk):
    """The per-chapter grid used for the verse-count comparison.

    ⚠ SEPARATE FROM kjv_all() ON PURPOSE. canonical()/heading resolution MUST
    keep the real grid even under HEXAPLA_NO_GRID, else `1cor` would stop
    resolving and assertion 8 would fail for the wrong reason — the control has
    to blind the COUNT, not the whole asset.
    """
    if no_grid():
        return {}
    return kjv_all().get(bk) or {}

# ── RECORDED EDITION DIFFERENCES ───────────────────────────────────────────
# (canonical book, chapter) -> (printed verse count, note with its evidence)
#
# ⛔⛔ A PRINTED COUNT THAT DISAGREES WITH THE KJV IS A FINDING ABOUT THIS
# EDITION, NOT AN ERROR TO CORRECT. Never supply a verse from a parallel to
# make a count line up. But a finding has to have somewhere to LIVE: until
# 2026-09-07 this tool reported all three Mark divergences as
# «COUNT n/m <-- interior chapter, so this is a REAL gap» forever, so a verse
# that had been read off the page and settled looked identical to an unfixed
# defect and the next session re-litigated it. Ported from
# `karlxii_apoc_corpus_audit.py`, which solved exactly this.
#
# ⚠⚠ AN ENTRY IS REPORTED, NEVER SILENCED — see the "RECORDED EDITION
# DIFFERENCES" block in the output. It must never become a way to make a real
# gap invisible, which is why the count is PINNED: if the file stops matching
# the pinned number the tool SHOUTS a contradiction rather than passing. An
# entry is written only after the page has been read; the note says where.
KNOWN_DIVERGENCE = {
    ("Job", 38): (38, "printed XXXVIII stops at 38 (KJV 38:1-36, 37a, 37b+38); KJV 38:39-41 are printed as XXXIX:1-3 and printed XXXIX:4-10 = KJV 39:1-7 (idx 482 line39-41, heading line40, reads A+B, W1 W2 W3; _work/_scratch/s18z8/q/D482_out/lean_p482/DIVERGENCE.md)"),
    ("Job", 39): (38, "printed XXXIX runs to 38: KJV 38:39-41 = XXXIX:1-3, KJV 39:1-30 = XXXIX:4-33, KJV 40:1-5 = XXXIX:34-38; the XL heading follows (idx 483 line32, reads A+B, W1 W2 W3; _work/_scratch/s18z8/q/D483_out/lean_p483/DIVERGENCE.md)"),
    ("Job", 40): (19, "printed XL = KJV 40:6-24 one for one (offset 5), 19 verses; the second printed 8 is filed by position as 9 (KJV 40:14); the XLI heading follows (idx 483 line54, reads A+B; _work/_scratch/s18z8/q/D483_out/lean_p483/DIVERGENCE.md)"),
    ("Psalms", 3): (9, 'printed III has 9 numbered rows: the title (Psalmur Dauids/ ... Absalom.) is its own unnumbered verse, row 1 (conventions psalm-title row (a)); printed 2 = KJV 3:1 ... printed 9 = KJV 3:8 (idx 489 line69-95, reads A+B; Printed titles list: unnumbered own verse, carries 2: no; _work/_scratch/dz9/ret9/D489_out/lean_p489/DIVERGENCE.md)'),
    ("Psalms", 4): (9, 'printed IV has 9 numbered rows: row 1 = the title head and row 2 = title tail + KJV 4:1 (conventions psalm-title row (d); idx 489 foot), printed 3-9 = KJV 4:2-8 one for one (idx 490 line03-23); idx 490 line01-02 `Thad er/ Thier Maktar Men/ ...` is the keyed gloss on Herrar, ruled to the apparatus (dz13); _work/_scratch/dz13/D490_out/lean_p490/DIVERGENCE.md)'),
    ("Psalms", 5): (13, 'printed V carries its title as row 1 (conventions row 73): printed 1 = the KJV superscription (in KJV 5:1), printed 2-13 = KJV 5:1-12 one for one; 13 rows against KJV 12 (idx 490 line24-67, heading V line24, woodcut 5:2 line27 with the numeral 2 printed; reads A+B, numeral tables 2-13, W1 W2 W3; _work/_scratch/dz13/D490_out/lean_p490/DIVERGENCE.md)'),
    ("Psalms", 6): (11, 'printed VI carries its title as row 1 (conventions row 73): printed 1 = the KJV superscription (in KJV 6:1), printed 2-11 = KJV 6:1-10 one for one; 11 rows against KJV 10 (idx 490 line68-99, heading VI line68, woodcut 6:2 line71 with NO numeral 2 printed, numerals 3-11 printed; reads A+B, W1 W2; _work/_scratch/dz13/D490_out/lean_p490/DIVERGENCE.md)'),
    ("Psalms", 7): (18, 'printed VII has 18 rows: row 1 = the title (idx 490 line101R-103R, conventions row 73), row 2 = the woodcut opening (idx 491 line01, no numeral 2 seen by either read), printed 2-18 = KJV 7:1-17 one for one (idx 491); _work/_scratch/dz12/q/D491_out/lean_p491/DIVERGENCE.md)'),
    ("Psalms", 8): (10, 'printed VIII = title row 1 + body 2-10 = KJV 8:1-9 (printed n = KJV n-1); 10 rows against KJV 9 (idx 491 line56R-line86R, heading VIII on the spanning crop line01 right piece (row 74), woodcut 8:2 line59; both reads; _work/_scratch/dz12/q/D491_out/lean_p491/DIVERGENCE.md)'),
    ("Isaiah", 3): (27, "printed III runs to 27: printed 3:27 (So th/ sio Konur munu ...) = KJV 4:1; the IIII heading follows (idx v2p010 line39-42, reads A+B; _work/_scratch/dz23/q/Dv2p010_out/lean_v2p010/DIVERGENCE.md)"),
    ("Isaiah", 4): (5, "printed IIII = KJV 4:2-6 one for one (offset 1), 5 verses; printed 4:1-4 on v2p010 line43-51, printed 4:5 on v2p011; the V heading follows (reads A+B; _work/_scratch/dz23/q/Dv2p010_out/lean_v2p010/DIVERGENCE.md)"),
    ("Isaiah", 7): (33, "printed VII runs to 33: printed 1-25 = KJV 7:1-25 one for one, printed 26-33 = KJV 8:1-8; the VIII heading follows (v2p013 line43, reads A+B; 1584 witness divides the same way; _work/_scratch/dz23/q/Dv2p013_out/lean_v2p013/DIVERGENCE.md)"),
    ("Isaiah", 8): (16, "printed VIII ends with printed 16 = KJV 9:1 (the IX heading follows at idx v2p014 line19); printed VIII 1 = KJV 8:9 (v2p013, woodcut, no numeral 1), offset +8 through printed 10, printed 11-15 re-cut KJV 8:19-22 (_work/_scratch/dz23/q/Dv2p014_out/lean_v2p014/DIVERGENCE.md)"),
    ("Isaiah", 9): (20, "printed IX opens at KJV 9:2 (KJV 9:1 is printed as VIII:16), so printed n = KJV 9:n+1 and printed 20 = KJV 9:21; 20 printed numerals, nothing merged (idx v2p014 line19-52, reads A+B numeral tables 2-20, no numeral 1 under the woodcut; successor v2p015 opens X at KJV 10:1; _work/_scratch/dz23/q/Dv2p014_out/lean_v2p014/DIVERGENCE.md)"),
    ("Isaiah", 13): (25, "printed XIII runs to 25: printed 13:4 = KJV 13:4a (ends Heidingiana.), printed 13:5 = KJV 13:4b+13:5 (opens DROTTIN Zebaoth byr eirn Her), printed 13:22 = KJV 13:22a, printed 13:23 = KJV 13:22b, printed 13:24-25 = KJV 14:1-2; the XIIII heading follows (idx v2p017 line01-45, reads A+B; 1584 witness divides the same way; _work/_scratch/dz23/q/Dv2p017_out/lean_v2p017/DIVERGENCE.md)"),
    ("Isaiah", 14): (25, "printed XIIII opens at KJV 14:3 (KJV 14:1-2 close printed XIII): printed 14:n = KJV 14:(n+2), printed 25 = KJV 14:27; 25 printed numerals (v2p017 line45-53 XIIII heading, woodcut, 2-6; v2p018 line01-31 7-25, the XV heading at line32; reads A+B; _work/_scratch/dz23/q/Dv2p018_out/lean_v2p018/DIVERGENCE.md)"),
    ("Isaiah", 15): (5, "printed XV = KJV 14:28-32 (the burden of Philistia), 5 printed numerals, whole on idx v2p018 (XV heading line32, woodcut line33, numerals 2-5, XVI heading line43; reads A+B; 1584 witness the same; _work/_scratch/dz23/q/Dv2p018_out/lean_v2p018/DIVERGENCE.md)"),
    ("Isaiah", 43): (27, "printed XLIII runs to 27: printed 43:27 = KJV 43:27+43:28 (Thijner Forfedur hafa Syndgast ... thar fyrer tha hefe eg saurgad tha [HN]ofdingia [HN]elgedomsins ... z Israel ad [HN]aedungu = KJV 43:28 with no numeral 28); the XLIIII heading follows (idx v2p040 line16-18, numeral 27 line16, heading line18; reads A+B, W1 W2 W3 numerals agree, 0 disagreements; _work/_scratch/dz154/v2p040_digest.txt, dz154 2026-12-09)"),
    ("Isaiah", 45): (27, "printed XLV runs to 27: printed 45:1-25 = KJV 45:1-25 one for one, printed 45:26 (ornate B, El er nidr beygdr / [HN]ebo er nidur fallen) = KJV 46:1, printed 45:27 (Ja thr [?]rasa z beygia sig) = KJV 46:2; the XLVI heading follows (idx v2p042 line27-31, numerals 26/27 reads A+B, heading reads A+B + page-render look P36; _work/_scratch/dz156/v2p042_digest.txt + look042/LOOK_receipt.md, dz156 2026-12-09)"),
    ("Isaiah", 46): (9, "printed XLVI = KJV 46:3-11 one for one (offset 2), 9 verses: printed 46:1 (ornate initial, no numeral, [HN]eyred mier thier af [HN]wse Jacobs) = KJV 46:3, printed 46:9 (Eg kalla eirn a Fugl wr Austrino) = KJV 46:11; the XLVII heading follows and printed XLVII:1-2 = KJV 46:12-13, printed XLVII:3 (Stigdu nidur, v2p043) = KJV 47:1 (idx v2p042 line31-49, numerals 2-9 reads A+B, headings XLVI/XLVII reads A+B + look P36/N1; dz156 2026-12-09)"),
    ("Isaiah", 47): (17, "printed XLVII = KJV 46:12-13 + 47:1-15 (offset 2), 17 verses: XLVII:1-2 on v2p042 (heading line49), XLVII:3 (v2p043 line01, 3 Stigdu nidur Jungfrw) = KJV 47:1, XLVII:17 (So eru thr thijner hondlunar men) = KJV 47:15; heading XLVIII follows at v2p043 line33 and XLVIII = KJV 48 one for one. Evidence _work/_scratch/dz157/v2p043_DIVERGENCE.md (dz157, 2026-12-09)"),
    ("Isaiah", 50): (10, "printed L runs to 10: printed 50:10 (ornate H, Vor er thar a medal ydar) = KJV 50:10+50:11 (Siaid/ Thier aller sem Ellden vppkueiked ... munud thier liggia, no numeral 11); v2p046 opens KJV 51:1 [HN]eyred (idx v2p045 line47-51, numerals 8-10 reads A+B, look P31/P34/F01/N1; _work/_scratch/dz159/v2p045_DIVERGENCE.md)"),
    ("Isaiah", 52): (12, "printed LII runs to 12: printed 52:1-12 = KJV 52:1-12 one for one; KJV 52:13-15 open printed LIII (heading LIII at v2p047 line25, reads A+B). Evidence _work/_scratch/dz161/v2p047_DIVERGENCE.md (dz161, 2026-12-09)"),
    ("Isaiah", 53): (15, "printed LIII = KJV 52:13-15 + 53:1-12 (offset 3), 15 verses expected: LIII:1 (ornate initial, JA thu minn thion mun forsialega breyta) = KJV 52:13, LIII:4 (En huor trwer vorre Predikan) = KJV 53:1, LIII:13 = KJV 53:10 (v2p047 foot); LIII:14-15 on v2p048, verified when it is ruled. Evidence _work/_scratch/dz161/v2p047_DIVERGENCE.md (dz161, 2026-12-09)"),
    ("Isaiah", 56): (13, "printed LVI runs to 13: printed 56:1-12 = KJV 56:1-12 one for one, printed 56:13 (ornate initial, [HN]n sa hin Riett[?]erduge han fortynest ... huilast j synu Suefnhwsuin) = KJV 57:1+57:2 (no numeral 14); the LVII heading follows and printed LVII:1 (ornate initial, G thier komid hingad) = KJV 57:3 (offset 2) (idx v2p049 line45-49, numerals 2-13 reads A+B, W numerals 0 disagreements, heading LVII reads A+B; dz163 look049; _work/_scratch/dz163/v2p049_digest.txt, dz163 2026-12-09)"),
    ("Isaiah", 57): (19, "printed LVII runs to 19: printed 57:1-19 = KJV 57:3-21 (offset 2, since printed 56:13 = KJV 57:1+2); printed 57:19 ([HN]iner Ogudlegu hafa onguan frid/ seiger min Gud.) = KJV 57:21; the LVIII heading follows and printed LVIII:1-10 = KJV 58:1-10 one for one (idx v2p050 line01-31, numerals 4-19 reads A+B, W numerals 0 disagreements, heading LVIII reads A+B; dz164 look050; _work/_scratch/dz164/v2p050_digest.txt, dz164 2026-12-09)"),
    ("Isaiah", 65): (24, "printed LXV runs to 24: printed 65:1-23 = KJV 65:1-23 one for one, printed 65:24 (Og thad skal skie/ ad fyrr en thr kalla ... vil eg heyra.) = KJV 65:24+65:25 (Vlfuren z Lambid ... seiger DROTTIN., no numeral 25); the LXVI heading follows and printed LXVI:1-12 = KJV 66:1-12 one for one (idx v2p056 line21-line25, numerals 16-24 reads A+B, W numerals 0 disagreements, heading LXVI reads A+B; dz173 look056; _work/_scratch/dz173/v2p056_digest.txt, dz173 2026-12-09)"),
    ("Jeremiah", 1): (22, "printed I runs to 22: printed I:1-19 = KJV 1:1-19, printed I:20-22 = KJV 2:1-3; the II heading follows (idx v2p059 line48, reads A+B; printed II:1-3 = KJV 2:4-6, offset 3, successor v2p060 printed 4 = KJV 2:7; _work/_scratch/dz24/q/Dv2p059_out/lean_v2p059/DIVERGENCE.md)"),
    ("Jeremiah", 2): (39, "printed II:1-34 = KJV 2:4-37; printed II:35-39 = KJV 3:1-5 (clause recuts at 34/35 and 37/38 are findings); III follows (v2p059-v2p061 reads A+B; K459 audit _work/_scratch/dz26/q/K459_out/VERDICT.tsv)"),
    ("Jeremiah", 3): (20, "printed III:1-20 = KJV 3:6-25 (III:1 'j tijd Kongsins Josia' = KJV 3:6); IIII opens at KJV 4:1 (v2p061-v2p062 reads A+B; K459 audit _work/_scratch/dz26/q/K459_out/VERDICT.tsv)"),
    ("Jeremiah", 7): (36, "printed VII:1-32 = KJV 7:1-32, printed VII:33 = KJV 7:33+7:34, printed VII:34-36 = KJV 8:1-3; printed VIII:1-19 = KJV 8:4-22 (VIII:10 = 8:13 + the opening question of 8:14); IX resumes KJV (v2p066-v2p067 reads A+B; K460 _work/_scratch/dz26/k460/tree/drafts/v2p067/out/DIVERGENCE.md)"),
    ("Jeremiah", 8): (19, "printed VII:1-32 = KJV 7:1-32, printed VII:33 = KJV 7:33+7:34, printed VII:34-36 = KJV 8:1-3; printed VIII:1-19 = KJV 8:4-22 (VIII:10 = 8:13 + the opening question of 8:14); IX resumes KJV (v2p066-v2p067 reads A+B; K460 _work/_scratch/dz26/k460/tree/drafts/v2p067/out/DIVERGENCE.md)"),
    ("Jeremiah", 20): (17, 'printed XX runs to 17: printed XX:1-14 = KJV 20:1-14, printed XX:15 = KJV 20:15+20:16 (Sa hinn same Madur = KJV 16, no numeral printed), printed XX:16-17 = KJV 20:17-18; the XXI heading follows (v2p077-v2p078 reads A+B, both «numerals run 12-17 with no hole»; _work/_scratch/dz39/PLAN.md)'),
    ("Ezekiel", 2): (19, "printed II runs to 19: printed II:1-10 = KJV 2:1-10, printed II:11-19 = KJV 3:1-9 (II:11 'Et þu þad sem fyrer þier er/ sem er þetta Brieß' = KJV 3:1, II:19 'so hardt sem eirn Adamas' = KJV 3:9); the III heading follows (idx v2p121 line43, reads A+B numeral runs 11-19 with no hole); printed III:1 = KJV 3:10 (III:1-5 = KJV 3:10-14 on v2p121; dz56 Opus main, _work/_scratch/dz56/PLAN.md)"),
    ("Ezekiel", 3): (18, "printed III runs to 18: printed III:1-18 = KJV 3:10-27 (printed II already holds KJV 3:1-9); III:1-5 on v2p121, III:5 tail + III:6-18 on v2p122 (III:6 'hia Vatnenu Chebar' = KJV 3:15, III:18 'huor hñ heyrer/ sa heyre þad' = KJV 3:27); the IV heading follows on v2p122 and IV:1 'Tak þu eirn Tigulstein' = KJV 4:1 (dz57 Opus main, _work/_scratch/dz57/PLAN.md)"),
    ("Ezekiel", 13): (22, "printed XIII runs to 22: the page-render look finds NO numeral between 13:20 'hughreysted.' and 'Og eg vil j sundur ryßa ydar Kodda' (high), so printed XIII:20 = KJV 13:20-21 (pillows + kerchiefs), XIII:21 'hrelldud [HN]iortun Riettferdugra' = KJV 13:22, XIII:22 'ecke meir Predika ... onytsamlega Lærdoma' = KJV 13:23; XIII:1-19 = KJV 13:1-19 verse by verse; the XIIII heading follows on v2p130 and XIIII:1 = KJV 14:1 (dz68 ruling, dz69 pin, Opus main, _work/_scratch/dz68/PLAN.md + dz69/PLAN.md)"),
    ("Ezekiel", 20): (44, "printed XX runs to 44: the XXI heading follows XX:44 'seiger DROTTEN DROTTEN.' on v2p138, and printed XXI:1 'Ord DROTTINs skiede til mijn' = KJV 20:45, XXI:2 'Set thu thitt Andlit a mote Sudrenu' = KJV 20:46a, XXI:3 = KJV 20:46b-47, XXI:4 'Og allt Holld skal thad sia' = KJV 20:48 (Luther division, KJV 20:45-49 = XXI:1-5); XX:1-44 = KJV 20:1-44 verse by verse (dz80 ruling + pin, Opus main, _work/_scratch/dz79/PLAN.md + dz80/PLAN.md)"),
    ("Ezekiel", 21): (38, "printed XXI runs to 38: printed XXI:1-5 = KJV 20:45-49 (Luther division, see Ezekiel 20), XXI:6-24 = KJV 21:1-19a (XXI:6 'Og Ord DROTTins skiede til myn' = KJV 21:1, XXI:17 'Kalla haatt z Aep' = KJV 21:12), XXI:25 'Og set eitt Merke fram fyrer a Veigen' = KJV 21:19b (the print splits KJV 21:19), XXI:26-38 = KJV 21:20-32 (XXI:36 'Og tho ad Suerded slijdrest' = KJV 21:30, XXI:38 'Thu skallt vera Ellds matr' = KJV 21:32); the XXII heading follows on v2p140, both reads (dz82 pin, Opus main, _work/_scratch/dz82/PLAN.md)"),
    ("Amos", 1): (18, "printed I runs to 18: printed I:1-15 = KJV 1:1-15, printed I:16-18 (Moab) = KJV 2:1-3 (read A NUMERALS line42 17, line44 18; reads A+B); the II heading follows on v2p211 and printed II:1 'So seiger DROTTIn ... Juda Synda' = KJV 2:4 (dz185 rule-apply gate COUNT 18/15, _work/_scratch/dz185/PLAN.md + D211/rule_apply.txt; pinned dz186 2026-12-09)"),
    ("Amos", 2): (13, "printed II = KJV 2:4-16 one for one (offset 3), 13 verses: II:1-2 on v2p211 foot, II:3-13 on v2p212 (II:3 'So seiger DROTTIn/ Sokum priggia z fiogra Synda Israels' = KJV 2:6, II:13 'Og sa s~ er Kallmensku mestr ... seiger DROTTIn.' = KJV 2:16); the III heading follows on v2p212 (K478 draft _work/_scratch/dz182/q/K478_out/frozen/D/_work/amos_v2p212_CANDIDATE.md; verified again when v2p212 is ruled; pinned dz186 2026-12-09)"),
    ("Mark", 3): (36, "chapter genuinely carries 36 printed numerals; "
                      "unaffected by the v34 restoration "
                      "— mark_verse_count_divergences_2026-09-07.md"),
    ("Mark", 5): (42, "v42 runs to the end of its sentence, then the centred "
                      "«VI» heading and Mark 6:1 — no numeral 43, nothing cut "
                      "off at the page or column boundary. The print stops at "
                      "42 (mark_kit/p37 lines 00-06) "
                      "— mark_verse_count_divergences_2026-09-07.md"),
    ("Mark", 8): (39, "KJV 9:1 is set INSIDE chapter VIII: v38 ends «j Dyrd "
                      "sijns Fodurs.», then a clearly printed 39 opens the "
                      "KJV 9:1 material and only then comes the centred «IX» "
                      "heading. Same run-on shape as Mark 2:23-28 "
                      "(mark_kit/p40 lines 22-26) "
                      "— mark_verse_count_divergences_2026-09-07.md"),
    # ("Genesis", 10) removed 2026-10-20 (Fable ruling s44 F4-b / Q2-c): the second printed «17» is filed
    # BY POSITION as 10:18 with a [printed «17»] marker, so the chapter has 32 verses and no hole.
    ("Genesis", 49): (32, "print 29 = KJV 29+30, 30 = 31a, 31 = 31b+32, 32 = 33 (genesis_kit1 p62, both reads) - recorded as printed"),
    ("Hebrews", 9): (27, "no printed 28 or 29 - KJV 28 joined onto v27 (idx 219, three looks; s45 MAIN_RULING_O4_HEB9.md)"),
    # Fable s80 ruling § 2 F3 (num_common/s80_p131_p134): a MID-CHAPTER unnumbered verse; the 3rd element is the hole.
    # Numbers 4 (Fable s84 ruling § 2 F1, num_common/s83_p135_p138): two holes, 4:5 and 4:26.
    ("Numbers", 1): (53, "KJV 1:41 printed unnumbered, running on inside v40 (idx 132 line08-09, reads A+B; "
                         "W1/W2 tables 40 then 42)", [41]),
    # s104 (s104_p181/RULING.md): reads A+B table 3 then 5; W1, W2, W3 each opened line42, NOT PRINTED. Count 31 assumes no other hole in 12-32.
    ("Deuteronomy", 11): (31, "KJV 11:4 printed unnumbered, running on inside v3 (idx 181 line42, reads A+B; W1/W2/W3 no numeral 4 seen)", [4]),
    # s16s (2026-11-14, deu_common/lean_p230/RULING.md H12): Judges 2 complete with p230 - one printed hole.
    ("Judges", 2): (22, "KJV 2:2 printed unnumbered, running on inside v1 (idx 230 line19-24, reads A+B each checked every L/R crop, first numeral after the II heading is 3; s16s p230 ruling, precedent Numbers 18:32 s92 / Deuteronomy 11:4 s104)", [2]),
    ("Numbers", 4): (47, "KJV 4:5 and 4:26 printed unnumbered, running on inside v4 / v25 (idx 134 line50-53; idx 135 line35-37, reads A+B; W1/W2 no numeral 26 seen)", [5, 26]),
    # dz203 (2026-12-09, dz203/v2p223_header.txt): Micah 4 read whole on one page.
    ("Micah", 4): (14, "printed IIII runs to 14: printed 4:1-13 = KJV 4:1-13 one for one, printed 4:14 (En~ thu Stryds kuina/ ... Kin~beinen~ med Kieppum.) = KJV 5:1; the V heading follows (idx v2p223 heading IIII line08, V line39; reads A+B numeral tables 2-14, no numeral 1 under the woodcut; look223 P14; Luther numbering, printed V then opens at KJV 5:2)"),
    ("Micah", 5): (14, "printed V runs to 14: printed 5:1-14 = KJV 5:2-15 (Luther numbering; printed 4:14 = KJV 5:1); the VI heading follows on idx v2p224 line15 (reads A+B numeral tables 6-14, look224 SEAM04 line14 `ia hlyda.` alone, heading VI both reads)"),
    # dz237 (2026-12-10, dz234 PLAN Next 4): three audit flags read off the page, both reads see the extra numeral.
    ("1 Samuel", 3): (22, "printed III runs to 22: printed III:1-21 = KJV 3:1-21, printed III:22 'Og Samuel hoof vpp ad predika fyrer ollum Israel.' = KJV 4:1a; the IIII heading follows and printed IIII:1 (ornate initial, Israels Lydur foor wt j moot theim Philisteis) = KJV 4:1b (idx 260 line10 numeral 22, NUMERALS tables reads A+B; _parts/1samuel_p260.md; dz237 2026-12-10)"),
    ("1 Samuel", 20): (43, "printed XX runs to 43: printed XX:1-42 = KJV 20:1-42a, printed XX:43 'Og Jonathan tok sig vpp/ og kom j Borgena.' = KJV 20:42b (Luther division); the XXI heading follows and printed XXI:1 (Dauid kom til Nobe) = KJV 21:1 (idx 277 line43 numeral 43, NUMERALS tables reads A+B; _parts/1samuel_p277.md; dz237 2026-12-10)"),
    ("1 Kings", 22): (54, "printed XXII runs to 54: printed 22:44 'Tho took han ecke burt thaer Haeder' = KJV 22:43b (numeral 44 at idx 342 line53, reads A+B), so printed 22:n = KJV 22:n-1 from 45 on; printed 52-54 = KJV 22:51-53 on idx 344 (numeral 53 line06, 54 line09, reads A+B; the part marks 52 unnumbered while both NUMERALS tables list 52 at line04 - the count is 54 either way); 2 Kings follows on idx 344 (_parts/1kings_p342.md, 1kings_p344.md; dz237 2026-12-10)"),
}


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


_GRIDS = None


def kjv_all():
    """-> {canonical KJV book name: {chapter: verse count}}, read once."""
    global _GRIDS
    if _GRIDS is None:
        data = json.loads(KJV.read_text(encoding="utf-8"))
        books = data["books"] if isinstance(data, dict) and "books" in data else data
        _GRIDS = {}
        for b in books:
            name = b.get("name") if isinstance(b, dict) else None
            if not name:
                continue
            chs = b["chapters"] if isinstance(b, dict) else b
            _GRIDS[name] = {i + 1: len(c) for i, c in enumerate(chs)}
    return _GRIDS


def canonical(name):
    """Resolve a loose book name to its KJV asset name, or None.

    ⚠⚠ WHY THIS IS NOT `name.lower() == book.lower()` — MEASURED 2026-09-06.
    The KJV asset spells the numbered books «1 Corinthians», with a space, while
    a part file is called `1corinthians_p152-157.md` and an agent may head its
    chapters «2 Corinthians» or «Chapter 5». An exact compare therefore failed
    on EVERY numbered book: **22 of 44 part files could not be checked at all**
    and had never once been verse-counted by this gate. They exited non-zero
    saying so, which is the honest failure mode — but «cannot check» printed 22
    times reads like noise, and the gate was silently covering only half the
    corpus.
    ⛔ A unique-PREFIX match is allowed («2cor» -> «2 Corinthians») but an
    ambiguous one is refused rather than guessed: picking one of two books would
    check a file against the wrong grid, which is worse than not checking it.
    """
    if not name:
        return None
    grids = kjv_all()
    n = _norm(name)
    for k in grids:
        if _norm(k) == n:
            return k
    hits = [k for k in grids if _norm(k).startswith(n)] if len(n) >= 3 else []
    return hits[0] if len(hits) == 1 else None


# ⚠ THREE heading forms exist in the corpus and all three carry scripture:
#   `## Matthew 11`                      the settled kit form
#   `## Chapter 5 — KJV 28 verses`       the old skeleton form (book from filename)
#   `## 1 Timothy — Chapter 5 (tail…)`   book AND the word Chapter
# The third was missed until 2026-09-06 and left 1 Timothy p196 (30 verses) and
# 2 Thessalonians p192-193 (48 verses) unchecked. Strip the connector before
# resolving, or the book name reads as «1 Timothy — Chapter» and resolves to
# nothing.
_CONNECTOR = re.compile(r"\s*[—–-]?\s*chapter\s*$", re.I)


def heading_books(lines):
    """-> canonical book names actually used by this file's chapter headings.
    The headings are what the merge tools key on, so they are a better authority
    for «which book is this» than the filename."""
    out = []
    for l in lines:
        m = re.match(r"^## (.+?) (\d+)\b", l)
        if not m:
            continue
        name = _CONNECTOR.sub("", m.group(1).strip()).strip()
        if not name or name.lower() == "chapter":
            continue  # `## Chapter N` names no book — the filename must supply it
        c = canonical(name)
        if c and c not in out:
            out.append(c)
    return out


def kjv_grid(book):
    return _grid_for(canonical(book) or "")


def check(path, book):
    txt = path.read_text(encoding="utf-8")
    lines = txt.split("\n")
    if is_v2_part(path.name):
        try:
            validate_part(path)
        except ValueError as exc:
            print(f"⛔ {exc}")
            return ["invalid Volume 2 ownership"]
    elif re.search(r"(?m)^(?:# .* - |\*\*SCOPE: .*?idx )v2p[0-9]", txt):
        print(f"⛔ {path.name}: Volume 2 ownership under a non-Volume-2 filename")
        return ["mixed page namespaces"]
    problems = []
    pinned = []

    books = heading_books(lines) or ([book] if book else [])
    if not books:
        print(f"⛔ {path.name}: cannot tell which book this is — no resolvable "
              f"`## <Book> <N>` heading and the filename did not resolve either.")
        return ["unresolvable book"]

    bad_heads = [l for l in lines if re.match(r'^## Chapter \d+', l)]
    names = "|".join(re.escape(b) for b in books)
    extra = [l for l in lines
             if re.match(rf'^## (?:{names}) \d+\s*\S', l)
             and not re.match(rf'^## (?:{names}) \d+\s*$', l)]

    # ⛔ ORPHANS ARE COLLECTED IN THIS SAME PASS, ON PURPOSE, so that «is this
    # line inside a chapter body» is answered by the same state machine that
    # counts the verses. Scanning for them separately is what made this check
    # report 19 «page-boundary tails» in Matthew of which 12 were editorial
    # notes sitting in the file's trailing notes sections (measured 2026-09-06).
    # A gate whose loudest finding is 63 % false hides the 7 real ones.
    cur, verses, orphans = None, {}, []
    for l in lines:
        m = re.match(r'^## (.+?) (\d+)\b', l)
        if m:
            # ⛔ `## Chapter 1` strips to the EMPTY string, not to "chapter".
            # Treating empty as unresolvable dropped Matthew 1 from the report
            # entirely (2026-09-06) — and Matthew 1 is the chapter missing 1:25.
            # A refactor that HIDES a known defect is the one failure this whole
            # tool exists to prevent, so both spellings map to «book from the
            # filename» explicitly.
            name = _CONNECTOR.sub("", m.group(1).strip()).strip()
            chapter_only = (not name) or name.lower() == "chapter"
            bk = None if chapter_only else canonical(name)
            if bk or chapter_only:
                cur = (bk or books[0], int(m.group(2)))
                verses.setdefault(cur, []); continue
        if l.startswith("## "):
            cur = None; continue
        v = re.match(r'^(\d+) ', l)
        if v and cur is not None:
            verses[cur].append(int(v.group(1))); continue
        if (cur is not None and l and len(l) > 80
                and not l.startswith(("#", "|", "-", "PROGRESS", "<!--", "`", "*", ">", "["))
                and not re.match(r'^\s', l)):
            orphans.append(l)

    if not verses:
        print(f"⛔ {path.name}: NO CHAPTER HEADINGS RECOGNISED — cannot check this file.")
        return ["no headings"]

    # line-per-printed-line detection: verse lines far fewer than numerals present
    body = [l for l in lines if re.match(r'^\d+ ', l)]
    inline = sum(len(re.findall(r'(?<=[.!?]) \d{1,2} ', l)) for l in body)
    if inline > len(body) * 0.5:
        problems.append("LINE-PER-PRINTED-LINE")
        print(f"⛔⛔ {path.name}: looks written LINE-PER-PRINTED-LINE, not one verse "
              f"per line ({inline} inline numerals in {len(body)} lines).")
        print("    Every count below is meaningless until it is reflowed.")

    print(f"\n=== {path.name} ===")
    if len(books) > 1:
        print(f"  (multi-book file: {', '.join(books)} — each checked against "
              f"its OWN grid)")
    for key in sorted(verses):
        bk, c = key
        vs = verses[key]
        if not vs:
            print(f"  {bk} {c:>2}: EMPTY"); problems.append(f"{bk} {c} empty"); continue
        grid = _grid_for(bk)
        exp = grid.get(c)
        dup = sorted({x for x in vs if vs.count(x) > 1})
        lo, hi = min(vs), max(vs)
        gaps = [x for x in range(lo, hi + 1) if x not in vs]
        note = []
        if dup:
            note.append(f"DUPES {dup} (page-boundary split?)")
        # ⛔ A chapter may only be called "partial" if it sits at the EDGE of
        # this file. Treating any short chapter as partial is what nearly hid
        # Matthew 1:25 (merged into v24) on 2026-09-06: the chapter reported
        # 24/25 and was waved through as a chunk boundary, though chapter 1
        # lies wholly inside its file. A masked defect is worse than a noisy
        # check — an interior chapter that is short is ALWAYS reported.
        # Partial AT THE START only if the text begins mid-chapter, and only in
        # the file's first chapter. Partial AT THE END only in its last chapter.
        # ⛔ Matthew 1 is the FIRST chapter and was still missing its LAST verse
        # (1:25, merged into v24). An "is it an edge chapter" test passes that;
        # only this split test catches it.
        # ⚠ first/last are per BOOK, not per file: in a multi-book part file the
        # file's last chapter belongs to only one of them, and using the file's
        # extremes would grant an interior chapter of the other book a
        # "chunk boundary" pass — exactly the masking this rule exists to stop.
        same = [ch for (b2, ch) in verses if b2 == bk]
        first, last = min(same), max(same)
        # dz161: a pinned chapter's printed count is the target for the END test (printed Isaiah LIII = 15 vs
        # KJV 12 breaks off at LIII:13 on v2p047: hi 13 < 15 is a page-foot tail, not a count contradiction).
        _tgt = KNOWN_DIVERGENCE[(bk, c)][0] if (bk, c) in KNOWN_DIVERGENCE else exp
        partial = (c == first and lo > 1) or (c == last and _tgt and hi < _tgt)
        edge = partial
        _pin0 = KNOWN_DIVERGENCE.get((bk, c))
        # a pinned entry may name its printed hole as a 3rd element; ONLY that
        # exact gap list is excused (any other gap still reports). On a PARTIAL
        # chapter the count cannot be checked, so the exact hole list alone
        # decides (Fable s80 F3: Numbers 1:41 sits in a part holding 1:36-54).
        # HEXAPLA_NO_PINHOLES=1 = the old count-only rule (known-bad control).
        # Fable s84 F1: on a PARTIAL chapter only the pin's holes INSIDE the part's range [lo, hi] decide (a part
        # holding a slice of Numbers 4 sees one of its two holes); on a complete chapter the exact list, as before.
        _h = list(_pin0[2]) if (_pin0 and len(_pin0) > 2) else []
        _holes_ok = bool(_h) and ((gaps == _h and len(vs) == _pin0[0])
                                  or (partial and os.environ.get("HEXAPLA_NO_PINHOLES") != "1"
                                      and gaps == [h for h in _h if lo <= h <= hi]))
        if gaps and not _holes_ok:
            note.append(f"GAPS {gaps}")
        # A divergence read off the page and recorded is not a gap. ⚠ The
        # pinned count must still MATCH: if it does not, the record and the
        # file disagree and that contradiction is louder than the original
        # mismatch — one of the two is wrong and neither may be assumed.
        pin = KNOWN_DIVERGENCE.get((bk, c))
        if exp and len(vs) != exp and not partial and pin:
            if len(vs) == pin[0]:
                pinned.append(f"{bk} {c}: {len(vs)} printed vs {exp} in the "
                              f"KJV grid — {pin[1]}")
            else:
                note.append(
                    f"COUNT {len(vs)}/{exp}  ⛔ CONTRADICTS THE RECORDED "
                    f"EDITION DIFFERENCE, which pins {pin[0]} printed verse(s). "
                    f"Either the file changed or the record is wrong — read "
                    f"the page, do not edit either to match the other")
        elif exp and len(vs) != exp and not partial:
            note.append(f"COUNT {len(vs)}/{exp}"
                        + ("  <-- interior chapter, so this is a REAL gap"
                           if not edge else ""))
        if note:
            problems.append(f"{bk} {c}: {'; '.join(note)}")
        tag = "  (partial chapter — chunk boundary)" if partial and not note else ""
        print(f"  {bk} {c:>2}: {len(vs):>3}/{exp if exp else '?':<3} "
              f"range {lo}-{hi}  {'; '.join(note) or 'ok'}{tag}")

    if bad_heads:
        problems.append("old `## Chapter N` headings")
        print(f"  ⛔ {len(bad_heads)} heading(s) use the old `## Chapter N` form "
              f"— breaks the merge tools.")
    if extra:
        problems.append("headings carry trailing text")
        print(f"  ⛔ {len(extra)} heading(s) carry trailing text after the number.")

    prog = [l for l in lines if l.startswith("PROGRESS:")]
    if prog:
        problems.append(f"{len(prog)} PROGRESS lines in the file")
        print(f"  ⛔ {len(prog)} `PROGRESS:` line(s) written INTO the transcription "
              f"— those belong on stdout, not in the corpus.")
    # Both classes are DEFECTS — a chapter body must hold verse lines and
    # nothing else — but they are different defects and the fix differs, so
    # they are never reported under one label. Calling a running-head note «a
    # page-boundary tail» sent a reader hunting for missing scripture that was
    # not missing (2026-09-06).
    def _is_note(l):
        return (re.match(r'^\(?(?:Heading|Note|Coverage|Running head)\b', l)
                or re.search(r'\bidx\s?\d+\b', l[:60]))
    notes = [l for l in orphans if _is_note(l)]
    tails = [l for l in orphans if not _is_note(l)]
    if tails:
        problems.append(f"{len(tails)} unnumbered text lines")
        print(f"  ⛔ {len(tails)} long text line(s) inside a chapter body carry NO "
              f"verse numeral — a page-boundary tail left on its own line. "
              f"JOIN each onto the verse it continues; do NOT give it a numeral.")
        for l in tails:
            print(f"      · {l[:88]}")
    if notes:
        problems.append(f"{len(notes)} editorial notes inside chapter bodies")
        print(f"  ⛔ {len(notes)} editorial note(s) sit INSIDE a chapter body — "
              f"move them to a notes section at the end of the file.")
        for l in notes:
            print(f"      · {l[:88]}")

    longs = txt.count("ſ")
    if longs:
        problems.append(f"{longs} long-s")
        print(f"  ⛔ {longs} long-s (ſ) not normalised to plain s.")

    # ⛔⛔ CYRILLIC HOMOGLYPHS — INVISIBLE CORRUPTION, FOUND 2026-09-07.
    # `mark_p41-49.md` came back from a transcriber carrying 22 Cyrillic
    # letters inside otherwise-Latin Icelandic words: «Kuollд», «hrækтu»,
    # «byggеr», «Blessadа», «trydе». They RENDER IDENTICALLY to the Latin
    # letters, so every existing check passed the file and a reader cannot
    # see them. Almost certainly a tokenisation artefact of the model doing
    # the reading, not anything on the page.
    # ▶ Nothing was looking for this class. It costs 0 tokens to look.
    # ⚠ The fix is mechanical ONLY because context disambiguates every case;
    #   this check REPORTS, it does not repair. Never bulk-replace without
    #   printing the surrounding word first.
    # ⚠ Greek β is NOT this defect and must not be swept up with it. It is the
    # `ꝑ` sort (`aβ`=af, `tolβ`=tolf, `β̃`=fyrer), which the corpus writes
    # correctly as U+A751 elsewhere — EXCEPT that romans_p140-141.md also uses
    # β deliberately as a printed FOOTNOTE MARKER. Converting it either way
    # asserts a sort the convention says must be SEEN on the image, so it is an
    # image/owner question. Reported separately, and NOT counted as a problem.
    homo, beta = {}, 0
    for ch in txt:
        if ch == "β":
            beta += 1
        elif 0x0400 <= ord(ch) <= 0x04FF or 0x0370 <= ord(ch) <= 0x03FF:
            homo[ch] = homo.get(ch, 0) + 1
    if homo:
        n = sum(homo.values())
        problems.append(f"{n} Cyrillic homoglyph(s)")
        detail = ", ".join(f"U+{ord(c):04X} «{c}» x{k}"
                           for c, k in sorted(homo.items(), key=lambda x: -x[1]))
        print(f"  ⛔⛔ {n} CYRILLIC HOMOGLYPH(S) — invisible corruption: {detail}")
        print("       They render as Latin letters. Print the containing WORD "
              "for each before changing anything, and map by the Cyrillic "
              "letter's PHONETIC value (р=r, с=s), never its shape.")
    if beta:
        print(f"  ⚠ {beta} Greek β — the `ꝑ`/footnote-marker question, OPEN by "
              f"design; not counted as a problem (see the comment in this tool).")

    vtext = "\n".join(body)
    oe = vtext.count("ø") + vtext.count("Ø")
    # ⛔⛔ THE ø RATE IS RETIRED FROM THIS TOOL (owner, 2026-09-20).
    # ø option B was ruled CORPUS-WIDE: no ø pass, no ø rate, for any book.
    # A rate this tool cannot act on is a flag that can only cry wolf, and it
    # did — every part file under option B necessarily reads 0 %, and «0 %» is
    # precisely NOT what option B means. ⛔ Do not restore the 19-31 % band or
    # any percentage here: under the ruling there is no denominator to compare
    # against, so a printed rate would be a failed measurement wearing a
    # plausible number — the shape the standing rule bans.
    #
    # ⚠ The COUNT is kept, and only as a fact about the file. It still matters
    # for the books transcribed BEFORE the ruling (Mark, Matthew), where a
    # partly-placed retrofit is a real defect: Mark, 2026-09-09 — adjudicators
    # confirmed 302 ø across 18 pages but 84 could not be located, so the file
    # holds 219. ▶ For those books only: `thorlaks_o_rate.py --book <B>` for
    # what was read on the PAGE and `thorlaks_o_patch.py --book <B>` for what
    # could not be placed. Nothing downstream reads the number below.
    if oe:
        print(f"  ø present: {oe} in the VERSES section (count only — the ø "
              f"rate and its 19-31 % band are RETIRED, owner 2026-09-20, "
              f"option B corpus-wide). ⛔ A count is not a rate and not a gate.")
    # ⚠ REPORTED, never silenced — a reader must be able to tell "verified
    # against the page and recorded" from "nobody looked".
    if pinned:
        print("  RECORDED EDITION DIFFERENCES (pinned with page evidence, "
              "not gaps):")
        for n in pinned:
            print(f"    · {n}")
    return problems


def selftest():
    """Structural control on check() using synthetic part files.

    ⚠ MAY READ THE REAL KJV ASSET (`app/src/main/assets/bibles/en_kjv.json`) via
    kjv_all() — that file is in the repo and IS the grid under test. If it is
    absent this FAILS loudly rather than substituting a fake grid and calling
    the run a pass. ⛔ It never reads research/_parts.
    """
    global _IN_SELFTEST
    _IN_SELFTEST = True
    fails = []

    def check_ok(ok, what):
        print(("ok   - " if ok else "FAIL - ") + what, flush=True)
        if not ok:
            fails.append(what)

    if not KJV.exists():
        print("FAIL - KJV asset missing — cannot run the structural selftest; "
              "⛔ a fake grid is not a pass.", flush=True)
        return 1
    if not kjv_all():
        print("FAIL - KJV asset present but yielded no books.", flush=True)
        return 1

    import contextlib
    import io
    import tempfile

    grid = kjv_all()
    mt = grid.get("Matthew") or {}
    # A chapter wholly inside the file, so a short count is INTERIOR (a real
    # gap), never waved through as a chunk boundary. Matthew 12 (=our fixture).
    CH = 12
    n = mt.get(CH)
    if not n:
        print(f"FAIL - KJV grid has no Matthew {CH}; cannot build the count "
              "fixture.", flush=True)
        return 1

    def run(path, fallback=None, capture=False):
        """Call check() capturing stdout; -> (problems, stdout)."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            got = check(path, fallback)
        return got, buf.getvalue()

    td = tempfile.mkdtemp(prefix="part_check_selftest_")
    root = Path(td)

    def part(name, text):
        p = root / name
        p.write_text(text, encoding="utf-8")
        return p

    def body(ch, count, book="Matthew", dup=None, gap_after=None, start=1,
             extra_chapter=False):
        """One verse per line; dup = numeral to emit twice; gap_after = skip.

        ⚠ `extra_chapter` appends a SECOND chapter after the first. A chapter is
        only reported for a short count when it is INTERIOR — the tool grants a
        "chunk boundary" pass to a file's LAST chapter whose top verse is under
        the grid (see the `partial` rule). So the short-count fixture (2) and the
        Matthew 25:46 signature must NOT be the file's final chapter.
        """
        out = [f"## {book} {ch}", ""]
        vs = list(range(start, start + count))
        for i, v in enumerate(vs):
            out.append(f"{v} Verse text for {book} {ch} verse {v}, one line.")
            if dup is not None and v == dup:
                out.append(f"{v} A page-boundary split repeats this numeral.")
        if extra_chapter:
            out.append("")
            out.append(f"## {book} {ch + 1}")
            out.append("")
            for v in range(1, (grid.get(book) or {}).get(ch + 1, 1) + 1):
                out.append(f"{v} Verse text for {book} {ch + 1} verse {v}, "
                           f"one line.")
        return "\n".join(out) + "\n"

    # ── 1. the false-positive control ─────────────────────────────────────
    p = part("matthew_p99-99.md", body(CH, n))
    got, _ = run(p, "Matthew")
    check_ok(got == [], f"1. well-formed file ({n} verses for Matthew {CH}, no "
                        f"long-s, no Cyrillic) returns NO problems (got {got})")

    # ── 2. one verse SHORT, contiguous, INTERIOR (the 25:46 signature) ────
    # ⚠ Needs a chapter AFTER it, or the tool's chunk-boundary rule passes it.
    p = part("matthew_p99-99.md", body(CH, n - 1, extra_chapter=True))
    got, _ = run(p, "Matthew")
    check_ok(any(f"Matthew {CH}" in x and "COUNT" in x for x in got),
             f"2. one verse short / contiguous / interior reports a COUNT "
             f"problem naming Matthew {CH} (got {got})")

    # ── 3. duplicate numeral ──────────────────────────────────────────────
    p = part("matthew_p99-99.md", body(CH, n, dup=5, extra_chapter=True))
    got, _ = run(p, "Matthew")
    check_ok(any("DUPES" in x for x in got),
             f"3. a numeral appearing twice reports DUPES (got {got})")

    # ── 4. a GAP in the numeral sequence ──────────────────────────────────
    txt = body(CH, n, extra_chapter=True)
    txt = txt.replace(f"{n - 1} Verse text", f"{n} Verse text")
    p = part("matthew_p99-99.md", txt)
    got, _ = run(p, "Matthew")
    check_ok(any("GAPS" in x for x in got),
             f"4. a gap in the numeral sequence reports GAPS (got {got})")

    # ── 5. `## Chapter 8` (old skeleton form) ─────────────────────────────
    p = part("matthew_p99-99.md", body(CH, n, book="Chapter"))
    got, sout = run(p, "Matthew")
    check_ok(any("old `## Chapter N`" in x for x in got),
             f"5. `## Chapter {CH}` heading is reported as the old skeleton form "
             f"(got {got})")

    # ── 6. heading with trailing text ─────────────────────────────────────
    txt = body(CH, n).replace(f"## Matthew {CH}",
                             f"## Matthew {CH} - verses 14-39")
    p = part("matthew_p99-99.md", txt)
    got, _ = run(p, "Matthew")
    check_ok(any("trailing text" in x for x in got),
             f"6. a heading with trailing text is reported (got {got})")

    # ── 7. line-per-printed-line, reported FIRST ──────────────────────────
    lppl = f"## Matthew {CH}\n\n" + " ".join(
        f"{v} verse text {v}." for v in range(1, n + 1)) + "\n"
    p = part("matthew_p99-99.md", lppl)
    got, sout = run(p, "Matthew")
    first = sout.strip().splitlines()[0] if sout.strip() else ""
    check_ok("LINE-PER-PRINTED-LINE" in got and "LINE-PER-PRINTED-LINE" in first,
             "7. a line-per-printed-line file reports LINE-PER-PRINTED-LINE and "
             f"reports it FIRST (first stdout line: {first[:60]!r})")

    # ── 8. `1cor` filename + `## 1 Corinthians 3` headings must RESOLVE ────
    c3 = (grid.get("1 Corinthians") or {}).get(3)
    if c3:
        txt = "\n".join([f"## 1 Corinthians 3", ""]
                        + [f"{v} Text for 1 Corinthians 3 verse {v}."
                           for v in range(1, c3 + 1)]) + "\n"
        p = part("1cor_p99-99.md", txt)
        got, _ = run(p, canonical("1cor"))
        blind = any(("unresolvable" in x or "no headings" in x
                     or "not found" in x) for x in got)
        check_ok(not blind and got == [],
                 f"8. `1cor` filename + `## 1 Corinthians 3` headings RESOLVE and "
                 f"are verse-counted (c3={c3} verses; got {got})")
    else:
        check_ok(False, "8. KJV grid has no 1 Corinthians 3 to test resolution")

    # ── 9. no resolvable heading at all → non-empty, never clean ──────────
    p = part("mystery_p99-99.md", "just some body text with no heading\n")
    got, _ = run(p, None)
    check_ok(got == ["unresolvable book"],
             "9. a file with no resolvable heading returns `unresolvable book` "
             f"(never empty; got {got})")

    # ── 10. long-s left un-normalised ─────────────────────────────────────
    p = part("matthew_p99-99.md", body(CH, n) + "ſome long-s text\n")
    got, _ = run(p, "Matthew")
    check_ok(any("long-s" in x for x in got),
             f"10. a long-s (ſ) left un-normalised is reported (got {got})")

    # ── 11. Cyrillic homoglyph ────────────────────────────────────────────
    p = part("matthew_p99-99.md", body(CH, n) + "Kuoллa byggеr\n")
    got, _ = run(p, "Matthew")
    check_ok(any("Cyrillic homoglyph" in x for x in got),
             f"11. a Cyrillic homoglyph is reported (got {got})")

    # ── 12. the could-not-run contract for a missing --file ───────────────
    # ⛔ A missing --file must read as COULD NOT RUN (rc 2, one honest line),
    # never as a FileNotFoundError traceback, and NEVER as rc 0.
    import subprocess
    missing = tempfile.mkdtemp(prefix="part_check_missing_")
    try:
        rm = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--file",
             os.path.join(missing, "_nope_.md")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=str(DATA), timeout=120)
        sout = (rm.stdout or "") + (rm.stderr or "")
        check_ok(rm.returncode == 2 and "COULD NOT RUN" in sout
                 and "Traceback" not in sout,
                 f"12. a missing --file is COULD NOT RUN: rc={rm.returncode} "
                 f"(want 2), honest phrase={'COULD NOT RUN' in sout}, "
                 f"no-traceback={'Traceback' not in sout}")
    finally:
        import shutil as _sh
        _sh.rmtree(missing, ignore_errors=True)

    try:
        import shutil
        shutil.rmtree(td, ignore_errors=True)
    except Exception:
        pass

    print("", flush=True)
    if no_grid():
        print("⚠ KNOWN-BAD CONTROL ACTIVE: HEXAPLA_NO_GRID=1 — the per-chapter "
              "verse-count comparison is BLINDED", flush=True)
    print(f"{len(fails)} failure(s)", flush=True)
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--book")
    ap.add_argument("--file")
    ap.add_argument("--selftest", action="store_true",
                    help="structural control on check() with synthetic part "
                         "files; no research/ read")
    # ⚠ Added 2026-09-10. Until then this tool had NO all-files mode, so it had
    # only ever run on the file being merged — nobody had measured the corpus.
    # The first hand-written sweep reported a headline (11 clean / 36) that a
    # re-run the same day could not reproduce (6 / 41), and the disagreement
    # could not be localised because only the TOTAL had been written down.
    # ★ So this mode prints a PER-FILE table, not just a total: a sweep that
    # persists only a headline is not auditable.
    ap.add_argument("--all", action="store_true",
                    help="check every non-backup file in research/_parts and "
                         "print a per-file table")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if a.all:
        if a.book or a.file:
            print("⛔ --all takes neither --book nor --file."); sys.exit(2)
        files = sorted(p for p in (DATA / "research/_parts").glob("*.md")
                       if ".bak" not in p.name)
    elif a.file:
        # ⛔ VALIDATE THE INPUT UP FRONT: a missing --file must read as the
        # documented could-not-run (rc 2, one honest line), not as a
        # FileNotFoundError traceback. The hook guard_research_writes.py passes
        # a path it has already tested, but a hand-typed or stale path must not
        # die in `open()`. Resolution is tried under the data root AND as given,
        # so both `research/_parts/x.md` and an absolute path work.
        cand = Path(a.file)
        if not cand.is_file():
            cand = DATA / a.file
        if not cand.is_file():
            print("⛔ COULD NOT RUN — --file %s does not exist (tried as "
                  "given and under %s). NOTHING WAS CHECKED; an unreadable file "
                  "is not a clean file." % (a.file, DATA))
            sys.exit(2)
        files = [cand]
    else:
        if not a.book:
            print("give --book or --file"); sys.exit(2)
        stem = _norm(a.book)
        parts = DATA / "research/_parts"
        files = sorted(p for pattern in ("*_p*.md", "*_v2p*.md") for p in parts.glob(pattern)
                       if _norm(re.split(r"_(?:v2)?p", p.stem, maxsplit=1)[0]) == stem)
        files = [f for f in files if ".bak" not in f.name]
    if not files:
        print(f"⛔ no part files found for {a.book or a.file} — that is a "
              f"FAILURE, not a pass.")
        sys.exit(1)
    # ⚠ The book is resolved PER FILE, from that file's own headings first and
    # its filename second. A single --book applied to every file is what made a
    # multi-book part file (the Johannine epistles) uncheckable.
    allp = []
    per_file = []
    for f in files:
        fallback = canonical(a.book) if a.book else canonical(re.split(r"_(?:v2)?p", f.stem, maxsplit=1)[0])
        got = check(f, fallback)
        per_file.append((len(got), f.name))
        allp += got
    if a.all:
        print("\n=== PER FILE (the record a headline cannot give you) ===")
        for n, name in sorted(per_file):
            print(f"  {n:>3}  {name}")
        clean = [name for n, name in per_file if n == 0]
        print(f"\n  clean: {len(clean)} of {len(per_file)}")
        for name in sorted(clean):
            print(f"    ✅ {name}")
        # ⛔ Not a completeness claim. A file returning 0 has passed THESE
        # checks; it says nothing about whether its pages were read correctly.
        print("  ⛔ 0 problems is «passed these checks», NOT «verified against "
              "the print».")
    print(f"\n{len(files)} file(s) checked, {len(allp)} problem(s).")
    sys.exit(1 if allp else 0)


if __name__ == "__main__":
    main()
