#!/usr/bin/env python
"""Serial, receipt-gated Thorlaks page driver (piece 1 of the local app): prep -> readA/B -> gates ->
publish -> stitch -> seam -> brief -> wstage -> W1 -> W2 -> combine -> W3 -> candidate -> packet.
Default is a read-only PLAN; --apply executes one stage per child process and stops (HELD) at the
first stage whose gate fails. No ruling and no book merge happen here: the terminal stage prints the
RULING_PACKET.md path for main.

Receipts (<lean-root>/lean_pN/*.json) are immutable evidence. A stage whose receipts exist is SKIP
(«receipt exists», not «gate passed»: the receipt's own rc is re-gated), a stage that must run writes
new receipts exclusively, --redo HELDs rather than overwrite. Candidate SCREENS are report-only by the
ruled method (their rc and stdout ride in the packet for main; p220's ruled packet carries
candidate_read rc 2); the candidate MERGE, every gate and every worker are strict. Paid stages
(readA readB lookW1 lookW2 lookW3) are one worker call each through thorlaks_lean_page.py; the plan's
last line names them so a caller (thorlaks_campaign.py) can budget before --apply.

Ported 2026-11-06 (s13o) from _work/_scratch/s13m/q/J5_out/thorlaks_page_driver.py: the AST source
adapters became thorlaks_wstage.py / thorlaks_cand_stage.py, derive/chain seeds moved beside it
(thorlaks_derive_seeds.py / thorlaks_chain_seeds.py), and cand_stage went from strict to report-only
after the first live run (1samuel p258) HELDed on a routine thorlaks_read_check rc 2. Seeds that main
already stitched (stitch_A/B.json rc 0) are the record and are never re-litigated.

  python -X utf8 tools/thorlaks_page_driver.py --book 1samuel --page 258            # plan (dry run)
  python -X utf8 tools/thorlaks_page_driver.py --book 1samuel --page 258 --apply    # run to packet
  python -X utf8 tools/thorlaks_page_driver.py --batch pages.txt --apply            # «page book [ch fv [fvB]]»
  python -X utf8 tools/thorlaks_page_driver.py --status                             # one row per lean_pN
Controls: tools/test_page_driver.py --suite NAME --run (fixtures only; production is dry-run only).
"""
import argparse
import copy
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import time


def _run_hidden(*a, **k):
    """subprocess.run without a console window on Windows (owner 2026-12-10: flashing cmd windows)."""
    k.setdefault('creationflags', getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return subprocess.run(*a, **k)

DATA = Path('C:/Projects/Hexapla-releases')
TOOLS = Path('C:/Projects/Hexapla/tools')
COORD_BOOKS = ('1chronicles', '2chronicles', 'habakkuk')  # dz212: habakkuk printed III/IV -> KJV;  # s16v: stitch gets --coordinate-book (lean_page parity)
WORK = DATA / '_work'
DEFAULT_ROOT = WORK / '_scratch/deu_common'
BT = WORK / 'batch_tools'
LP = TOOLS / 'thorlaks_lean_page.py'
SELF = Path(__file__).resolve()
sys.path.insert(0, str(TOOLS))
from thorlaks_page_ids import (BOUNDARY_V2, LOCAL_HOLDS_V2, OPEN_V2, SCRIPTURE_LAST_ROW_V2, VERIFIED_V2,
                               V2_SEEDS, kit_page, page_id)
STAGES = 'prep readA readB longs_check chunk_gates sort_gate publish stitch seam_screen brief wstage lookW1 lookW2 combine lookW3 cand_stage packet'.split()
PAID = {'readA', 'readB', 'lookW1', 'lookW2', 'lookW3'}
L2_QUARANTINED_STAGES = {'combine', 'lookW3', 'cand_stage'}
# chain_seeds.py BOUNDARY/OPEN: pages whose book or opening the derivation never guesses.
BOUNDARY = {229, 253, 257, 288, 313, 314, 343, 344, 372}
VERIFIED = [('joshua', 206, 228), ('judges', 229, 252), ('ruth', 253, 256), ('1samuel', 257, 287),
            ('2samuel', 288, 312), ('1kings', 314, 342), ('2kings', 345, 371), ('1chronicles', 373, 396), ('2chronicles', 397, 428), ('ezra', 429, 437), ('nehemiah', 438, 450), ('esther', 451, 458), ('job', 460, 485), ('psalms', 489, 564), ('proverbs', 567, 590), ('ecclesiastes', 591, 598), ('songofsolomon', 599, 602)]  # dz130 2026-12-08: Song END = p602 (both reads: colophon `Ender a Loskuaede Salomonis` line33 after 8:14; p603 blank both reads) # s18z11 2026-12-02: p485 = LAST PAGE OF JOB, FRESH reads (owner yes ~18:2x); 23 crops; heights 4 MID-PAGE bands: line01 1.9x full width (question for the reads), line17 2.2x / line20 3.6x / line21 1.8x CENTRED x~750-1800 = colophon + ornament (p458 end-of-Esther shape); widths 134.8 % touch 6/23 no flag; expected line01 opens the 42:9 tail `ar af` (p484 catchword), seeds --chapter 42 --first-verse 10. # s18z9 2026-12-02: p484 = Duet run-4 read (not re-read); heights 0 bands; widths SUSPECT no right margin 34/54 (T64B LOOK line10 left edge); chunk_check 8x rc 0; 41:1 under the ornate initial K, first printed 2 @line01, ch 41 to printed 34, XLII printed 2-9, foot line53 = catchword Og + 'ar af' (T64B LOOK). # s18z8 2026-12-02: p483 = Duet run-4 read (not re-read); read A chunk3/4 boundary moved per T64B (s18z8/boundary_p483_A.py, line41 -> chunk4, text unchanged); heights 0 bands; chunk_check 8x rc 0; first printed 11 @line01 (ch 39), printed XXXIX ends at 38 (= KJV 40:5), XL opens KJV 40:6, printed 8 twice in XL (line41/42), last 19 (= KJV 40:24), foot = XLI heading + catchword Kantu. # s18z7 2026-12-02: p482 = Duet run-4 read (not re-read); heights 1 MID-PAGE band = line40 38:38 tail + XXXIX heading (T64B); widths 15/54; chunk_check 8x rc 0; 38:1 under the woodcut, first printed 2 @line01, printed ch 38 ends at 38 (KJV 41: a finding, never corrected), XXXIX line40, last 10. # s18z7 2026-12-02: p481 = Duet run-4 read (not re-read); heights 1 MID-PAGE band = line40 38:38 tail + XXXIX heading (T64B); widths 15/54; chunk_check 8x rc 0; 38:1 under the woodcut, first printed 2 @line01, printed ch 38 ends at 38 (KJV 41: a finding, never corrected), XXXIX line40, last 10. # s18z7 2026-12-02: p481 = Duet run-4 read (not re-read); heights 2 MID-PAGE bands = line21 XXXVII + line49 XXXVIII/catchword Og (both reads, T64B); widths 22/51 SUSPECT; chunk_check 8x rc 0; first 16 @line01 (36:16), break 36:33->37 (line22), last 24 (37:24). # s18z7 2026-12-02: p480 = Duet run-4 read (not re-read); heights 0 bands; widths 14/54 SUSPECT (T64B LOOK line07); chunk_check 8x rc 0; first 27 @line01 (34:27), breaks 34:37->35 (B line16) and 35:16->36 (line36), last 15 (36:15); catchword A mur / B mun. # s18z6 2026-12-02: p479 = Duet run-4 read (not re-read); heights 0 bands; widths 0/54; chunk_check 8x rc 0; first 15 @line01 (33:15), XXXIIII line23, last 26 (34:26); catchword A sied. / B fied. (T64B). # s18z5 2026-12-02: p478 = Duet run-4 read (not re-read); sort gate per-page override HEXAPLA_NO_HEDGETEST=1 (owner 2026-11-27 rule: A ß 0 [?] 34, B ß 0 [?] 27); heights 0 bands; widths 0/54, edge 0 rows; chunk_check 8x rc 0; seeds first 35 @line01, XXXII line8, XXXIII line37, last 14 @line51, n 40 A = B. # s18z5 2026-12-02: p477 = Duet run-4 read (not re-read); heights 0 bands; chunk_check 8x rc 0 after s18z5/numeral_note_p477.py (30:24 printed 34, both reads); seeds first 22 @line01 (30:21 tail before), XXXI line12, last 34 @line50, n 43 A = B. # s18z5 2026-12-02: p476 = Duet run-4 read (not re-read); T64B preview gates pass; widths SUSPECT 42/55, 14 edge hits = gloss (T56A/t58 peek); heights 0 bands; chunk_check 8x no HARD; seeds first 2 @line01 (29:1 woodcut), XXX line29, last 21 @line53, n 44 A = B. # t64 2026-11-27: p475 = Duet run-4 read (not re-read); edge probe 0 rows; T56A widths SUSPECT 31/53; heights 1 MID-PAGE band line21 (= 27:23 tail `ed hñ var.` + centred XXVIII, both reads; address void, text witnessed); chunk_check 7x rc 0 + readA CHUNK4 rc 1 -> t64/numeral_note_p475.py (28 prints no 27, both reads) -> rc 0; seeds 27:7 @line01, XXVIII line21, XXIX line52, last 28 @line50, n 43 A = B. # t64 2026-11-27: p474 = Duet run-4 read (not re-read); edge probe 3 R rows 43-48, t58 peek = rows 43-44 lose one letter each (look rows in the brief, no re-cut); heights 0 bands; chunk_check 7x rc 0 + readB CHUNK4 rc 1 = NUMERAL RUN 27: 3 -> 6 (both reads see no 4/5; A NOTES name it); seeds 24:14 @line01, XXV line18, XXVI line26, XXVII line42, last 6 @line49, n A 33 / B 32. # t62 2026-11-27: p472-p473 = Duet run-4 reads (not re-read). p472: edge probe 12 R rows >= 2.5pt (t57), T56A USABLE-AFTER-FIX = right marks gloss, line44 Myn[?] qualified; heights 0 bands; chunk_check 8x rc 0; seeds 21:6 @line01, XXII line34, last 17 @line52, n 45 A = B. p473: edge 0 rows, T56A USABLE, heights 0, chunk_check 8x rc 0, seeds 22:18 @line01, XXIII line16, XXIIII line34, last 13 @line51, n 41 A = B. # t62 2026-11-27: p471 = Duet run-4 reads deu_common/lean_p471 (not re-read; heights 0 bands, widths touch 1/53, chunk_check 8x rc 0, Codex T56A USABLE; head `Zophar Jobs Boo`, seeds 19:21 @line01, XX line11, XXI line47, last 5 @line51, n 41 A = B). # t61 2026-11-27: p470 = Duet run-4 reads deu_common/lean_p470 (not re-read; edge probe 9 R rows = margin GLOSS per t58/peek/PEEK_RESULT.md, heights 0 bands, widths touch 21/52, chunk_check 8x rc 0; head `Bildad Booken J` both reads, seeds 17:15 @line01, XVIII line04, XIX line28, last 20 @line50, n 41 A = B). # t60 2026-11-27: p469 = Duet run-4 reads (not re-read; heights 1 band line35 = [chapter heading: XVII] by both reads' seeds, widths touch 3/52, chunk_check 8x rc 0; seeds 15:30 @line01, XVI line09, XVII line35, last 14 @line50, n 40 A = B). p468 = Duet run-4 reads deu_common/lean_p468 (not re-read; edge probe 0 rows cut, heights 0 bands, widths touch 16/57 no flag, chunk_check 9x rc 0; head `Eliphas Jobs Bo` both reads, seeds 14:7 @line01, XV line21, last 29 @line55, n 44 A = B). # t59 2026-11-27: p467 = Duet run-4 reads deu_common/lean_p467 (not re-read; edge probe CLEAN, heights 0 bands, widths touch 0/53, chunk_check 8x rc 0; seeds 12:16 @line02, XIII line14, XIIII line44, last 6 @line50, n 42 A = B). p466 = Duet run-4 reads deu_common/lean_p466 (not re-read; edge rows = margin glosses per the t58 peek t58/peek/PEEK_RESULT.md, heights 0 bands, widths touch 10/54 no flag, chunk_check 8x rc 0; seeds 10:18 @line03 (lines 01-02 = the 10:17 tail), XI line09, XII line35, last 15 @line52, n 38 A = B). p465 = Duet run-4 reads deu_common/lean_p465 (not re-read; edge probe CLEAN, heights 0 bands, widths touch 0/55, chunk_check 8x rc 0; seeds 9:7 @line01, X line34, last 17 @line53, n 45 A = B). p464 = Duet run-4 reads deu_common/lean_p464 (not re-read; edge probe CLEAN t57/edge_probe_p464_479.txt); screens + seeds in t58/. # t57 2026-11-27: p463 (kit ot_v1_t40: crop edge LEFT 0 / RIGHT 0 (t57/edge_p463.txt, control p462 t40 RIGHT 18 / w3 0), heights 0 bands, widths 114.6 % touch 0/53) = Duet run-4 reads deu_common/lean_p463 (not re-read), head `Job Jobs Book` both reads, line01 = the 5:20 tail (p462 catchword [HN]ende), first numeral 21 @line01, [chapter heading: VI] line09, [chapter heading: VII] line42, last 6 @line50, n 41 A = B (t42/seeds_scan.py p463), seeds --chapter 5 --first-verse 21. # t57 2026-11-26: p462 NEW KIT ot_v1_t56_p462w3 (prep_chunk --widen-right 3 --widen-left 1; ot_v1_t40 p462 had RIGHT-edge ink on 18 rows, t56/edge_p462.txt), 54/54 rows, crop heights identical to the t40 cut, edge RIGHT 0 / LEFT 0 (t56/edge_p462w3.txt), line29 band = [chapter heading: V]; first numeral 26 @line01, last 20 @line52, n 40 A = B (t42/seeds_scan.py p462 on the strays), seeds --chapter 3 --first-verse 26; strays set aside to lean_p462_stray_t40_1125, fresh reads. # t55 2026-11-26: p461 (kit ot_v1_t40: heights 0 bands, edge RIGHT rows 05 16, widths 114.6 % Rmargin 13 touch 3/54, no re-cut) head `Job Jobs Book` both stray 11-25 reads, 2:1 woodcut line01 (p460 [chapter heading: II] line50), first numeral 2 @line02, [chapter heading: III] line26, last 25 @line52, n 36 A = B (t42/seeds_scan.py p461), seeds --chapter 2 --first-verse 2; strays set aside to lean_p461_stray_t40_1125, fresh reads. # t54 2026-11-26: p459 = Luther's PREFACE `Formalen Yfer Bookena Job.` (NOT scripture: both 11-25 reads deu_common/lean_p459 A+B 0 verse numerals, prose `Esse Jobs Book talar vm ...` to line37 `missa hās [HN]md.`, knotwork tailpiece line38-42; t54 layout look agrees; p102/p230 preface precedent) - never run the driver on p459. p460 = expected JOB 1 OPENING, kit ot_v1_t40, seeds --chapter 0 --first-verse 2 (p429/p438/p451 book-start form); verify the running head from BOTH reads at stitch. # t53 2026-11-26: p458 = END OF ESTHER, NEW KIT ot_v1_t53_p458 (prep_chunk --robust-block; ot_v1_t40 p458 = 15 crops broken line finder), layout look t53: running head line01-02 `Asuerus .. Booken Esther .. CCXXII`, line03 opens the 9:25 tail `hans Syner ... a Trie.`, first numeral 26 @line03, last of ch 9 = 32 @line19, [chapter heading: X] line20 (with `Book.`), 10:1 woodcut line21, 2 @line21, 3 @line24, colophon `Ender a Bookene Esther` line27, ornament line28-33; seeds --chapter 9 --first-verse 26 (p453 form). # t52 2026-11-25: p457 (kit ot_v1_t40) head `Assuerus Book Esther` (A) / `Asuerus Book Es` (B), lines01-02 = the 8:17 tail (p456 catchword `þa vard`), [chapter heading: IX] line03 (9:1 woodcut line04, no numeral), first numeral 2 @line07, last 25 @line50, n 24 A = B (t42/seeds_scan.py p457), seeds --chapter 8 --first-verse 2 (p455 form: the head tail is filed 8:1, relabel to 17 in the ruling). # t51 2026-11-25: p456 head `Booken Esther` (A) / `Bvoken Esther` (B), first numeral 7 @line01 (p455 catchword `Og` = 7:7), [chapter heading: VIII] line12, last 17 @line53, n 20 A = B (t42/seeds_scan.py p456), seeds --chapter 7 --first-verse 7. # t51 2026-11-25: p455 head `Asuerus Bookeñ` both reads, lines01-02 = the 5:14 tail (p454 catchword `og seig`), [chapter heading: VI] line03, first numeral 2 @line05, [chapter heading: VII] line37, last 6 @line49, n 18 A = B (t42/seeds_scan.py p455), seeds --chapter 5 --first-verse 2 (p452 form: the head tail is filed 5:1, relabel to 14 in the ruling). # t51 2026-11-25: p454 head `Asuerus Bock Es` both reads, first numeral 5 @line01 (p453 catchword `Þa kallade` = 4:5), [chapter heading: V] line25, last 14 @line51, n 26 A = B (t42/seeds_scan.py p454), seeds --chapter 4 --first-verse 5. # t50 2026-11-25: p453 head `Booken Esther` both reads, line01 opens the 2:21 tail `ad leggia [HN]endur` (p452 catchword `ad leg`), first numeral 22 @line01, [chapter heading: III] line05 (3:1 woodcut line06, no numeral), [chapter heading: IIII] line43, last 4 @line49, n 19 A = B (t42/seeds_scan.py p453), seeds --chapter 2 --first-verse 22. # t49 2026-11-25: p452 head `Assuerus Booken Esther CCXIX` both reads, lines 01-03 = the 1:22 tail (p451 catchword `aull` = `oll`), [chapter heading: II] line04 both reads, 2:1 woodcut line05 (no numeral), first numeral 2 @line06, last 21 @line51, n 20 A = B (t42/seeds_scan.py p452), seeds --chapter 1 --first-verse 2. # t49 2026-11-25: p451 = ESTHER START, both reads: running head `Asuerus Booken`, [chapter heading: I] line02 (1:1 woodcut, no numeral), first numeral 2 @line05, last 22 @line53 (= KJV Est 1 length), n 21 A = B (t42/seeds_scan.py p451), kit ot_nehemiah_t40_p451, seeds --chapter 0 --first-verse 2 (p429/p438 book-start form). # t48 2026-11-25: p450 = END OF NEHEMIAH: line00 blank paper, running head line01 `Nehemiae Book CCXVIII` both reads, line02-03 = the 13:15 tail (p449 catchword `Byrder`), first numeral 16 @line03, no heading, last 31 @line33, colophon `Ender a Book Nehemiae.` line36 (B + catchword `Nn iij`), ornament band line37-44, n 16 A = B (t42/seeds_scan.py p450), seeds --chapter 13 --first-verse 16. # t48 2026-11-25: p449 head `Nehemiae Book` (B `Nehemiae Bock`), line01 opens the 12:36 tail `[HN]liod[?]aerum/Og Esdra` (p448 ends 12:36 `Guds Man`), first numeral 37 @line01, [chapter heading: XIII] line25 both reads, last 15 @line52 (13:15 runs on, line53), n 25 A = B (t42/seeds_scan.py p449), seeds --chapter 12 --first-verse 37. # t47 2026-11-25: p448 head `Nehemiae Book CC` both reads, first numeral 24 @line01 (p447 last 23 @line52), [chapter heading: XII] line13 both reads, last 36 @line51, n 48 A = B (t42/seeds_scan.py p448), seeds --chapter 11 --first-verse 24. # t47 2026-11-25: p447 head `Nehemiae Bock` (B `Nehemiae Bok`), lines 01-02 = the 10:34 tail (p446 ends 10:34), first numeral 35 @line03, [chapter heading: XI] line16 both reads, last 23 @line52, n 27 A = B (t42/seeds_scan.py p447), seeds --chapter 10 --first-verse 35. NB p446 candidate prints 9:38 + Cap. X 10:1 = KJV division (t47 D446 checks). # t46 2026-11-25: p446 head `Nehemiae Bock CC..` (B `[HN]ehemiae Book`), lines 01-02 = the 9:28 tail (p445 catchword `yfergafstu`), first numeral 29 @line03, [chapter heading: X] line23 both reads, last 34 @line52, n 43 A = B, seeds --chapter 9 --first-verse 29 (Luther 10:1 = KJV 9:38 on this page). # t46 2026-11-25: p445 head `Nehemiae Book` both reads, no heading, lines 01-02 = the 9:3 tail (p444 ends 9:3 `og`), first numeral 4 @line03, last 28 @line55, n 25 A = B (t42/seeds_scan.py p445), seeds --chapter 9 --first-verse 4.  # t45 2026-11-25: p444 recto (apparatus column excluded, 41 crops, merged rows written ' / ' by both reads) head `Nehemiae Book CCXV` + [chapter heading: VIII] INSIDE line00 both reads (published line00 cut to the heading by t45/fix_p444_line00.py), 8:1 ornate initial line01 (p443 catchword Nu), seeds --chapter 7 --first-verse 2.  # t43 2026-11-25: p443 head `Nehemiæ Book` both reads, no heading, first numeral 7 @line01 (p442 catchword `7 Og`), last 73 @line54 (= KJV Neh 7 length), n 67 A = B (t42/seeds_scan.py p443). t42 2026-11-25: p442 (cloud run 4 reads) head `Nehemiæ Book CCXIIII` both reads, [chapter heading: VI] line01, 6:1 ornate initial, first numeral 2 @line05, [chapter heading: VII] line38, last 7:6, seeds --chapter 5 --first-verse 2. t39 2026-11-24: p441 head `Nehemiæ Book` both reads, open [0,16] line01 = the 4:16 tail `baka ...` (p440 B catchword `baka[?]`), first numeral 17 @line01 (chunk1 numerals 17-23 = KJV ch 4 length), [chapter heading: V] line14, last 5:19, A = B (t39/seeds_441.json). t39 2026-11-24: p440 head `Nehemiæ Book CCXIII` both reads, open [0,18] = line01 carries the 3:18 tail (p439 foot `Banai`, catchword `Son`), first numeral 19 @line01, [chapter heading: IIII] line21, last 4:16, n 31 A = B (t39/seeds_440.json). t38 2026-11-23: p439 head `Nehemiæ Book` both reads, first numeral 11 @line01 (2:11; p438 ends 2:10 complete), [chapter heading: III] line22, last 3:18, A = B (t38/seeds_439.json). t37 2026-11-23: p438 = Nehemiah START, both reads: running head `[HN]ehemiæ Boot[?] CCXII`, [chapter heading: I] line01 (1:1 ornate initial, no numeral), first numeral 2 @line04, [chapter heading: II] line27 (= 1:11 tail + heading, the 2.1x band), last 2:10, n 21 A and B (t37/seeds_438.json); p437 ends Ezra with its colophon. t36 2026-11-23: p436 head `Book Esdrae CCXI` both reads, line01 opens the 9:3 tail-free start (first numeral 3 @line01), [chapter heading: X] line34, last 10:8, n 22 A and B; p437 head `Book Esdrae` both reads, first numeral 9 @line01, no break, last 10:44 = END OF EZRA, n 36 A and B (t35/seeds_436_437.json). t35 2026-11-23: p435 head `Book Esdræ` both reads, line01 opens `ria son Bebai` = the 8:11 tail (p434 foot line53 `ria son` continues Sacha-ria), first numeral 12 @line01, [chapter heading: IX] line47 (9:1 ornate initial, no numeral), last 9:2, n 28 A and B (t35/seeds_435.json). t34 2026-11-23: p434 head `Bock Esdræ CCX[?]` both reads, line01 opens `Manade kom hñ til Jerusalem` = the 7:9 tail (p433 catchword `Manu`), first numeral 10 @line01, [chapter heading: VIII] line41 (crop = heading + top of the 8:1 initial, t34/band_profile.py), last 8:11, 31 numerals A and B (t34/seeds_434.json). p433 head `Darius Book Esdræ` both reads, open [0,3] = line00-01 carry the 6:3 tail (p432 foot breaks off in 6:3), first numeral 4 @line02, [chapter heading: VII] line42, last 7:9, 28 numerals A and B (t34/seeds_433.json; kit read lost `7` at 7:7 line51, widened looks t33/rowsL_p433_A|B). t32 2026-11-23: p432 head `Artaxerxes Book Esdræ CCIX` both reads, line01 opens `mier.` = the 4:18 tail (p431 catchword `mier`), first numeral 19 @line01, [chapter heading: V] line12, [chapter heading: VI] line47, last 6:3, 27 numerals A and B (t32/seeds_432.json). p431 head `Artaxerxes Book Esdræ` both reads, line01-03 open with the 3:8 tail (open [0,8]), first numeral 9 @line03, [chapter heading: IIII] line16, last printed 17 (= 4:18 by position; 17 printed twice line50/line52, both reads), 23 numerals A and B (t32/seeds_431.json). t31 2026-11-23: p430 head `Cyrus Book Esdræ CCVIII` both reads, line01 opens with the 2:34 tail (p429 foot `Born Jericho/ Þriuhundrud`), first numeral 35 @line01, [chapter heading: III] line36, last 3:8, 45 numerals A and B (t31/seeds_430.json). t30 2026-11-23: p429 = Ezra START both reads: display heading `Cyrus` line02, [chapter heading: I] line03 (1:1 woodcut, no numeral), first numeral 2 @line08, [chapter heading: II] line27, last 2:34, 45 numerals (t30/seeds_429.json). t29 2026-11-23: p428 head Joachin II Chroni(k)ku both reads, line01 `re hans Nafne` = 36:4 tail (p427 foot `sne|re`), 36:5 @line02, last 36:23, colophon `Ender a þeirre annare Chroniku Bookeñ.` line45-46 = END of 2 Chronicles (t29/seeds_428.json); p427 p427 head Josias II Paralipomenon both reads, 35:5 continued @line00-01 then 35:6 @line01, XXXVI @line48, last 36:4 (t29/seeds_427.json). t28 2026-11-23: p426 head Josias II Chroniku both reads, chain 34:13->34:14 @line01, XXXV @line43, last 35:5 (t28/seeds_426.json); p425 head Manasses II Paralipomenon both reads, chain 33:13->33:14 @line01, XXXIIII @line23, last 34:13 (t28/seeds_425.json). t26 2026-11-23: p424 head II Chroniku both reads, chain 32:21->32:22 (t26/seeds_424.json). t22 2026-11-23: p417-p420 heads II Paralipomenon/II Chroniku, verses chain 25:14->29:6 (t22/seeds_417_420.txt); t24 2026-11-23: p421 + p423 read A heads II Paralipomenon, p423 chains 31:17->32:21 (p422 bracketed)
SOURCES = {
 'prep': 'thorlaks_lean_page.py prep',
 'readA': 'thorlaks_lean_page.py read --series A',
 'readB': 'thorlaks_lean_page.py read --series B',
 'longs_check': 'docs/TRANSCRIPTION.md (long-s is a row re-read, never a patch)',
 'chunk_gates': 'thorlaks_chunk_check.py --file --kit-dir (each chunk)',
 'sort_gate': '_work/batch_tools/read_sort_profile_gate.py',
 'publish': 'thorlaks_lean_page.py publish (byte-identical copy)',
 'stitch': 'thorlaks_lean_page.py stitch (whole-read check, seam gate, stitch, read check)',
 'seam_screen': 'thorlaks_numeral_seam_screen.py',
 'brief': 'thorlaks_lean_page.py brief',
 'wstage': 'thorlaks_wstage.py',
 'lookW1': 'thorlaks_lean_page.py look --look W1',
 'lookW2': 'thorlaks_lean_page.py look --look W2',
 'combine': '_work/batch_tools/witness_look_combine.py',
 'lookW3': 'thorlaks_lean_page.py look --look W3 + witness_look_combine.py --hedge-unsettled',
 'cand_stage': 'thorlaks_cand_stage.py',
 'packet': 'thorlaks_lean_page.py packet',
}
# Receipt rc bands. Everything not listed is strict (0 only). The candidate screens are REPORT
# screens: their findings are the packet's content, never a stop. row_lengths / repeat_* /
# duplicates are the sources' own allowed=(0,1) report screens (lean_page brief, wstage).
REPORT_RC = {'row_lengths': (0, 1), 'repeat_A': (0, 1), 'repeat_B': (0, 1), 'duplicates': (0, 1)}
for _n in 'read nonsort gloss seam catchword duplicate wrap fthorn clean part'.split():
    REPORT_RC['candidate_' + _n] = (0, 1, 2)


def hedge_site_flags(page):
    """Read A1's census at invocation time; absent/unreadable census raises."""
    census = (DATA / "_work/_scratch/s13k/census_hedge.txt").read_text(encoding="utf-8")
    pages = set(re.findall(r"^== ((?:v2)?p\d+) hedged\b", census, re.M))
    return ["--hedge-to-sites"] if str(page) in pages else []


def agreed_thorn_flags(page):
    """G2 (dz27 Fable ruling 3.1, dz29): `== v2pNNN agreed-thorn` in dz28/ratio_agreed_ruled.txt, read at invocation;
    absent file = no flag. List-gated by a ruling, never default (the gate's docstring states the known limit)."""
    f = DATA / "_work/_scratch/dz28/ratio_agreed_ruled.txt"
    if not f.exists():
        return []
    pages = set(re.findall(r"^== ((?:v2)?p\d+) agreed-thorn\b", f.read_text(encoding="utf-8"), re.M))
    return ["--agreed-thorn"] if str(page) in pages else []


def scripture_last_row_flags(page):
    """K481 (dz188, RULING_v2p218 R5): SCRIPTURE_LAST_ROW_V2 in thorlaks_page_ids, set only by a ruling. CLI flag,
    never an env var; a page without an entry gets no flag (command line unchanged)."""
    m = re.fullmatch(r"v2p(\d+)", str(page))
    row = SCRIPTURE_LAST_ROW_V2.get(int(m.group(1))) if m else None
    return ["--scripture-last-row", str(row)] if row is not None else []


def sortclf_release_flags(page, rd):
    """G3 (dz92 Fable ruling section 2, dz93): `== v2pNNN sortclf-release <sha256>` in dz92/sortclf_release_ruled.txt, read
    at invocation; absent file = no flag. Table = <lean dir>/SORTCLF_TABLE.md. List-gated by a ruling, never default."""
    f = DATA / "_work/_scratch/dz92/sortclf_release_ruled.txt"
    if not f.exists():
        return []
    for p, sha in re.findall(r"^== ((?:v2)?p\d+) sortclf-release ([0-9a-fA-F]{64})\s*$", f.read_text(encoding="utf-8"), re.M):
        if p == str(page):
            return ["--sortclf-release", str(Path(rd) / "SORTCLF_TABLE.md"), "--sortclf-sha", sha]
    return []


def allowed_for(path):
    return REPORT_RC.get(Path(path).stem, (0,))


class Held(Exception):
    def __init__(self, reason, rc=3, receipt=None):
        super().__init__(reason)
        self.rc, self.receipt = rc, receipt


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def put(path, value):
    """Exclusive evidence creation. Status itself is replaced atomically separately."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as f:
        if isinstance(value, str):
            f.write(value)
        else:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')


def py(script, *args):
    return [sys.executable, '-X', 'utf8', str(script), *map(str, args)]


def show(cmd):
    return subprocess.list2cmdline(list(map(str, cmd)))


def tree_hash(root):
    """Hash TEXT files and their relative names only. Never open/stat image files."""
    h = hashlib.sha256()
    if root.exists():
        for base, dirs, names in os.walk(root):
            dirs.sort()
            h.update(('DIR:' + Path(base).relative_to(root).as_posix()).encode())
            for n in sorted(names):
                if Path(n).suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.tif', '.tiff'}:
                    continue
                p = Path(base) / n
                h.update(p.relative_to(root).as_posix().encode())
                h.update(p.read_bytes())
    return h.hexdigest()


def longs_scan(path):
    """Count long-s by section; only LINES lineNN | rows contribute to the gate."""
    lines_hits, by_section = 0, {}
    section = 'PREAMBLE'
    for row in Path(path).read_text(encoding='utf-8').splitlines():
        if row.startswith('## '):
            section = row[3:].strip()
            by_section.setdefault(section, 0)
            continue
        count = row.count('\u017f')
        by_section[section] = by_section.get(section, 0) + count
        if section == 'LINES' and re.match(r'^line\d{2,3} \|', row):
            lines_hits += count
    return lines_hits, by_section


def import_lean():
    spec = importlib.util.spec_from_file_location('driver_lean', LP)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def identity(s):
    s = re.sub(r'[ _-]', '', s).lower()
    if not re.fullmatch(r'[1-3]?[a-z]+', s):
        raise Held('ambiguous book identity / possible two-book page')
    return s


def default_kit(book, page):
    """s18z24 candidate: the kit each Solomonic page was READ on (its lean_pN/kit_identity.json must agree).
    Proverbs p572-p590 are two-column (research/_prep/ot_proverbs_c4/MANIFEST.md); the rest is ot_v1_t40."""
    if book == 'psalms':
        return 'ot_psalms_c4'
    if book == 'proverbs' and 572 <= page <= 590:
        return 'ot_proverbs_c4'
    if book in ('proverbs', 'ecclesiastes', 'songofsolomon'):
        return 'ot_v1_t40'
    return 'genesis_kit1'


def book_of_receipt(rd):
    """Book identity from the page's own stitch receipt (--out name), never guessed."""
    st = rd / 'stitch_A.json'
    if not st.exists():
        return None
    c = load(st)['command']
    out = c[c.index('--out') + 1].replace('\\', '/')
    return re.split(r'_(?:v2)?p\d+_readA_', Path(out).name)[0]


class Page:
    def __init__(self, a):
        if a.kit is None:
            a.kit = default_kit(identity(a.book), a.page)
        if not re.fullmatch(r'[A-Za-z0-9_-]+', a.kit):
            raise Held('--kit must be a kit directory name')
        self.a = a
        self.book = identity(a.book)
        self.volume = getattr(a, 'volume', 1)
        if self.volume == 2 and not 1 <= a.page <= 999:
            raise Held('volume 2 page must be between 1 and 999')
        self.pg = page_id(a.page, self.volume)
        self.volume_args = ['--volume', '2'] if self.volume == 2 else []
        self.stage_page = self.pg if self.volume == 2 else a.page
        self.root = Path(a.lean_root).resolve()
        self.rd = self.root / f'lean_{self.pg}'
        self.fixture = self.root != DEFAULT_ROOT.resolve()
        self.w = self.root / '_fixture_work' if self.fixture else WORK
        self.prefix = f'{self.book}_{self.pg}'
        if a.psalms_l2 and (self.book != "psalms" or self.volume != 1 or a.kit != "ot_psalms_c4"):
            raise Held("--psalms-l2 requires Psalms volume 1 / ot_psalms_c4")
        self.kit = DATA / 'research/_prep' / a.kit / kit_page(self.pg)
        stamp = self.rd / 'kit_identity.json'
        if stamp.exists():
            stamped = load(stamp)
            if self.volume == 2 and (stamped.get('volume'), stamped.get('kit_page')) != (2, kit_page(self.pg)):
                raise Held('volume 2 receipt has the wrong volume or kit page')
            if stamped.get('kit') != a.kit:
                raise Held('kit receipt mismatch; archive the old page evidence before changing kits')
        elif a.kit != 'genesis_kit1' and self.rd.exists() and any(self.rd.iterdir()):
            raise Held('unstamped legacy receipts; cannot resume onto another kit')
        if a.kit != 'genesis_kit1' and not stamp.exists():
            shared = [p for pattern in (f'gen_{self.pg}_CROP_READ*.md', f'{self.prefix}_*.md', f'{self.prefix}_*_prompt.txt')
                      for p in self.w.glob(pattern)]
            if shared:
                raise Held('unstamped shared page artifacts; archive them before changing kits')
        if a.apply and self.volume == 1 and a.kit != 'genesis_kit1' and not stamp.exists():
            put(stamp, dict(kit=a.kit))
        self.date = '2026-11-02'  # lean_page argparse default; an existing receipt overrides
        self.ch, self.fv, self.fvb = a.chapter, a.first_verse, a.first_verse_b
        old = self.rd / 'stitch_A.json'
        if old.exists():
            c = load(old)['command']
            self.ch = self.ch if self.ch is not None else int(c[c.index('--chapter') + 1])
            self.fv = self.fv if self.fv is not None else int(c[c.index('--first-verse') + 1])
            out = c[c.index('--out') + 1]
            m = re.search(r'_(\d{4}-\d\d-\d\d)\.md$', out)
            if m:
                self.date = m[1]
        old = self.rd / 'stitch_B.json'
        if self.fvb is None and old.exists():
            c = load(old)['command']
            self.fvb = int(c[c.index('--first-verse') + 1])

    def stitched(self):
        """Both stitch receipts exist with rc 0: the seeds are main's record."""
        return all((self.rd / f'stitch_{s}.json').exists() and load(self.rd / f'stitch_{s}.json').get('returncode') == 0 for s in 'AB')

    def chunks(self, series=None):
        return [p for s in (series or 'AB') for p in sorted((self.rd / f'read{s}').glob(f'gen_{self.pg}_CROP_READ*CHUNK*.md'))]

    def adj(self, kind=''):
        return sorted(self.w.glob(f'{self.prefix}_ADJ_{kind}CHUNK[0-9]*.md'), key=lambda p: int(re.search(r"CHUNK(\d+)\.md$", str(p))[1]))

    def reads(self):
        return [self.w / f'{self.prefix}_read{s}_{self.date}.md' for s in 'AB']

    def psalm_args(self):
        return ['--psalms'] if self.book == 'psalms' else []

    def ruled_args(self, *, include_page=False):
        from thorlaks_ruled_stream import ruling
        if not ruling(self.book, self.pg):
            return []
        return ['--ruled-book', self.book] + (['--page', self.pg] if include_page else [])

    def l2_args(self):
        return ['--psalms-l2'] if self.a.psalms_l2 else []

    def l2_chunk_args(self, side):
        return [*self.l2_args(), '--data', DATA, '--page', self.pg, '--series', side] if self.a.psalms_l2 else []

    def stitch_cmd(self, side, out, chapter, verse, *extra):
        coord = ['--coordinate-book', self.book] if self.book in COORD_BOOKS else []
        return py(TOOLS / 'thorlaks_crop_read_stitch.py', '--book', 'gen', '--page', self.pg,
                  '--kit', self.a.kit, '--chapter', chapter, '--first-verse', verse, '--series', side,
                  *coord, *self.psalm_args(), *self.ruled_args(), *extra, '--out', out)

    def kit_args(self):
        # Omit the default flag to preserve historical command bytes.
        return ['--kit', self.a.kit] if self.a.kit != 'genesis_kit1' else []

    def lp(self, stage, *args):
        return py(LP, stage, *self.kit_args(), *self.volume_args, '--page', self.a.page, '--book', self.book, '--date', self.date, *args, '--apply')

    def command(self, stage):
        # One command per stage; adapters show all child commands in their receipts.
        c = py(SELF, '--book', self.book, '--page', self.a.page, *self.volume_args, '--lean-root', self.root,
               '--_stage', stage, *self.kit_args(), *self.l2_args(), '--apply')
        for flag, val in [('--chapter', self.ch), ('--first-verse', self.fv), ('--first-verse-b', self.fvb), ('--worker-stub', self.a.worker_stub)]:
            if val is not None:
                c += [flag, str(val)]
        return c

    def recipe(self, stage):
        """Source commands, in execution order; unresolved inputs stay explicit."""
        r = self.rd
        if stage == 'prep': return [self.lp('prep')]
        if stage in ('readA', 'readB'): return [self.lp('read', '--series', stage[-1])]
        if stage == 'longs_check': return [['TEXT_SCAN', 'U+017F', str(r / 'readA' / '*.md'), str(r / 'readB' / '*.md')]]
        if stage == 'chunk_gates': return [py(TOOLS / 'thorlaks_chunk_check.py', '--file', x, '--kit-dir', self.kit, *self.l2_chunk_args(x.parent.name[-1]), *self.ruled_args(include_page=True)) for x in self.chunks()] or [py(TOOLS / 'thorlaks_chunk_check.py', '--file', '<each readA/B chunk>', '--kit-dir', self.kit, *self.ruled_args(include_page=True))]
        if stage == 'sort_gate': return [py(BT / 'read_sort_profile_gate.py', str(r / 'readA' / f'gen_{self.pg}_CROP_READ_CHUNK*.md'), str(r / 'readB' / f'gen_{self.pg}_CROP_READB_CHUNK*.md'), *hedge_site_flags(self.pg), *agreed_thorn_flags(self.pg), *sortclf_release_flags(self.pg, self.rd), *scripture_last_row_flags(self.pg))]
        if stage == 'publish': return [self.lp('publish')]
        if stage == 'stitch' and self.a.psalms_l2:
            return [self.stitch_cmd(side, out, self.ch, self.fv, *self.l2_args())
                    for side, out in zip('AB', self.reads())]
        if stage == 'stitch': return [self.lp('stitch', '--chapter', self.ch if self.ch is not None else '<UNKNOWN>', '--first-verse', self.fv if self.fv is not None else '<UNKNOWN>', *(['--first-verse-b', self.fvb] if self.fvb is not None else []))]
        if stage == 'seam_screen': return [py(TOOLS / 'thorlaks_numeral_seam_screen.py', '--book', 'gen', '--page', self.pg, *self.psalm_args(), *self.ruled_args(), *self.l2_args())]
        if stage == 'brief': return [self.lp('brief', '--chapter', self.ch if self.ch is not None else '<UNKNOWN>')]
        if stage == 'wstage': return [py(TOOLS / 'thorlaks_wstage.py', self.book, self.stage_page, *self.kit_args(), '--apply')]
        if stage == 'packet' and self.a.psalms_l2:
            return []  # local resolution, optional separate re-stitch, and quarantined packet
        if stage.startswith('lookW'): return [self.lp('look', '--look', stage[4:], *self.l2_args())] + ([py(BT / 'witness_look_combine.py', self.book, self.stage_page, '--apply', '--hedge-unsettled')] if stage == 'lookW3' else [])
        if stage == 'combine': return [py(BT / 'witness_look_combine.py', self.book, self.stage_page, '--apply')]
        if stage == 'cand_stage': return [py(TOOLS / 'thorlaks_cand_stage.py', self.book, self.stage_page, '--apply')]
        return [self.lp('packet')]

    def expected(self, stage):
        r, w, p = self.rd, self.w, self.prefix
        if stage == 'prep': return [r / 'notes.json', r / 'readers.json']
        if stage in ('readA', 'readB'): return [r / stage / 'summary.json', r / stage / f'gen_{self.pg}_CROP_READ*CHUNK*.md']
        if stage == 'longs_check': return [r / 'driver_longs_check.json']
        if stage == 'chunk_gates': return [r / ('chunk_' + x.stem + '.json') for x in self.chunks()] or [r / 'chunk_gen_*CHUNK*.json']
        if stage == 'sort_gate': return [r / 'sort.json']
        if stage == 'publish': return [w / x.name for x in self.chunks()] or [w / f'gen_{self.pg}_CROP_READ*CHUNK*.md']
        if stage == 'stitch': return [r / f'{n}_{s}.json' for s in 'AB' for n in ('whole', 'stitch', 'stitched_check')] + self.reads()
        if stage == 'seam_screen': return [r / 'numeral_seam.json']
        if stage == 'brief': return [r / 'brief.json', r / 'witness_briefs.json']
        if stage == 'wstage': return [r / f'{n}.json' for n in ('row_lengths', 'review_composites', 'prompt_W1', 'prompt_W2', 'fthorn_prompt')]
        if stage in ('lookW1', 'lookW2', 'lookW3'): return [r / stage[4:] / 'summary.json'] + self.adj(f'RESULT_{stage[4:]}_')
        if stage == 'combine': return [r / 'driver_combine.json'] + self.adj('RESULT_')
        if stage == 'cand_stage': return [r / f'candidate_{n}.json' for n in 'merge read nonsort gloss seam catchword duplicate wrap fthorn clean part'.split()] + [w / f'{p}_CANDIDATE.md']
        if stage == 'packet' and self.a.psalms_l2:
            resolution = r / "psalms_l2_resolution.json"
            paths = [r / "RULING_PACKET.md", resolution]
            if resolution.exists():
                record = load(resolution)
                if record["settled"] or record["l3"] == "PASS":
                    paths.extend(r / f"psalms_l2_{name}{side}.{suffix}"
                                 for side in "AB" for name, suffix in (("read", "md"), ("stitch_", "json")))
            return paths
        return [r / 'RULING_PACKET.md']

    def evidence(self, stage):
        """(complete, actual receipt paths). No empty all(), no guessed chunk count."""
        r = self.rd
        if stage in ('prep', 'readA', 'readB', 'longs_check'):
            cs = self.chunks(None if stage in ('prep', 'longs_check') else stage[-1])
            # Legacy reads have chunk files but no worker summaries. Require contiguous
            # 1..N per read; later chunk gates remain independent.
            ss = 'AB' if stage in ('prep', 'longs_check') else stage[-1]
            good = all(self.chunks(s) and [int(re.search(r'CHUNK(\d+)', x.name)[1]) for x in self.chunks(s)] == list(range(1, len(self.chunks(s)) + 1)) for s in ss)
            if good and not self.fixture:
                for s in ss:
                    suffix = '' if self.a.kit == 'genesis_kit1' else '_' + self.a.kit
                    spec = BT / f'reader_deu_{s}_{self.pg}{suffix}.md'
                    if spec.exists():
                        want = set(map(int, re.findall(r'\bchunk(\d+)=line\d{2,3}\b', spec.read_text(encoding='utf-8'))))
                        have = {int(re.search(r'CHUNK(\d+)', x.name)[1]) for x in self.chunks(s)}
                        if not want or want != have: good = False
            if stage == 'longs_check' and good:
                good = not any(longs_scan(x)[0] for x in cs)
            if good:
                summaries = [r / f'read{s}' / 'summary.json' for s in ss if (r / f'read{s}' / 'summary.json').exists()]
                return True, cs + summaries
        if stage == 'combine':
            briefs = self.adj()
            outs = [x.with_name(x.name.replace('_ADJ_CHUNK', '_ADJ_RESULT_CHUNK')) for x in briefs]
            w3 = self.adj('W3_')
            if briefs and all(x.exists() for x in outs): return True, outs
            if (r / 'driver_combine.json').exists() and w3: return True, [r / 'driver_combine.json', *w3]
            return False, []
        if stage == 'lookW3' and not self.adj('W3_'):
            if self.adj() and self.evidence('combine')[0]: return True, self.evidence('combine')[1]
            return False, []  # applicability UNKNOWN until combine
        if stage.startswith('lookW'):
            look = stage[4:]
            briefs = self.adj(look + '_')
            paths = [r / look / 'summary.json'] + [x.with_name(x.name.replace('_ADJ_' + look + '_', '_ADJ_RESULT_' + look + '_')) for x in briefs]
            good = bool(briefs) and all(x.exists() for x in paths)
            if stage == 'lookW3' and good:
                good = bool(self.adj()) and len(self.adj('RESULT_')) == len(self.adj())
            return good, paths
        paths = self.expected(stage)
        good = bool(paths) and all(x.exists() for x in paths)
        if stage == 'publish' and good:
            good = all((self.w / x.name).read_bytes() == x.read_bytes() for x in self.chunks())
        if stage == 'brief' and good:
            good = bool(self.adj()) and all(self.adj(look + '_') for look in ('W1', 'W2'))
        if stage == 'wstage' and good:
            good = all((self.w / f'{self.prefix}_{look}_prompt.txt').exists() for look in ('W1', 'W2'))
        return good, paths

    def gate_existing(self, stage, paths):
        """Re-gate existing receipts by their own rc band: strict unless REPORT_RC says otherwise."""
        for p in paths:
            if p.suffix == '.json' and p.exists():
                d = load(p)
                rc = d.get('returncode', d.get('rc', 0))
                if rc not in allowed_for(p) or d.get('is_error', False):
                    raise Held('existing receipt reports failure', int(rc) or 3, str(p))

    def call(self, cmd, receipt=None, paid=False, allowed=(0,)):
        if receipt is not None:
            allowed = tuple(sorted(set(allowed) | set(allowed_for(receipt))))
        if receipt is not None and Path(receipt).exists():
            d = load(receipt)
            if d.get('returncode') not in allowed:
                raise Held('existing child receipt failed', d.get('returncode', 3) or 3, str(receipt))
            print('CHILD SKIP', receipt, flush=True)
            return d.get('stdout', '')
        actual = cmd
        if paid and self.a.worker_stub:
            actual = split_stub(self.a.worker_stub)
        elif self.fixture:
            raise Held('custom lean root: external tool has hard-coded campaign paths; refused', receipt=str(receipt))
        print('CHILD', show(actual), flush=True)
        p = _run_hidden(actual, cwd=DATA, capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1'))
        if receipt is not None:
            put(receipt, dict(command=actual, source_command=cmd, returncode=p.returncode, stdout=p.stdout, stderr=p.stderr))
        print(p.stdout, end=''); print(p.stderr, end='', file=sys.stderr)
        if p.returncode not in allowed or (p.returncode and 'Traceback' in p.stderr):
            raise Held('child command failed', p.returncode or 3, str(receipt))
        return p.stdout

    def hook(self, rd, name, script, *args, allowed=(0,), apply=True):
        """The run() hook handed to lean_page / wstage / cand_stage: exclusive receipts, rc-banded."""
        return self.call(py(script, *args), Path(rd) / (name + '.json'), allowed=allowed)

    def v2_seed(self):
        row = V2_SEEDS.get(self.pg)
        if self.a.page in LOCAL_HOLDS_V2:
            raise Held('volume 2 local hold: ' + LOCAL_HOLDS_V2[self.a.page])
        if row is None:
            raise Held('volume 2 seed absent or held in intake')
        book, kit, ch, fv, fvb = row
        if (self.book, self.a.kit) != (book, kit):
            raise Held(f'volume 2 intake expects {book} / {kit}')
        if self.a.page in OPEN_V2 and (ch != 0 or OPEN_V2[self.a.page] != book):
            raise Held('unresolved volume 2 book opening')
        if self.a.page in BOUNDARY_V2 and fv != fvb:
            raise Held('volume 2 boundary seeds disagree')
        for attr, value in (('ch', ch), ('fv', fv), ('fvb', fvb)):
            supplied = getattr(self, attr)
            if supplied is not None and supplied != value:
                raise Held(f'{self.pg} intake {attr}={value} disagrees with supplied {supplied}')
            setattr(self, attr, value)

    def seed_guard(self, dry_run=False, *, main_settled=False):
        # chain_seeds.py BOUNDARY/OPEN and its verified book table. An explicit caller seed never
        # overrides a HOLD; a page main already stitched (both receipts rc 0) is the record.
        verified = VERIFIED_V2 if self.volume == 2 else VERIFIED
        if not any(b == self.book and lo <= self.a.page <= hi for b, lo, hi in verified):
            raise Held('UNKNOWN book/page boundary: outside chain_seeds verified book table')
        if self.book == "psalms":
            from thorlaks_psalms import L3, corpus, load_main_settled, seed, seed_witness
            if None in (self.ch, self.fv):
                raise Held("Psalms requires explicit chapter and first-verse seeds")
            data = Path(self.w).parent
            raw, pages = corpus(data)
            l2 = self.a.psalms_l2 and not main_settled
            checked = seed(raw, pages, self.a.page, seed_witness(data), provisional=l2)
            if main_settled:
                record = load_main_settled(data, self.a.page, pages[self.a.page][2])
                if not record:
                    raise Held("main L2 ruling incomplete or does not match its source")
                checked["main_l2_sha256"] = record["sha256"]
            if l2:
                forced = pages[self.a.page][2]
                if checked["outcome"] == "ACCEPTED" and self.a.page not in L3:
                    raise Held("L2 route requires a seed held for L2 or a ruled L3 site")
                if not forced or any(site["cut_x"] is None for site in forced.values()):
                    raise Held("L2 route has a forced row without a usable gutter cut")
                for side in "AB":
                    path = self.rd / f"stitch_{side}.json"
                    if path.exists() and "--psalms-l2" not in load(path)["command"]:
                        raise Held("normal stitch receipt conflicts with L2 route", receipt=str(path))
            if checked["outcome"] not in ({"ACCEPTED", "PROVISIONAL_L2"} if l2 else {"ACCEPTED"}):
                raise Held(checked["outcome"])
            if (self.ch, self.fv) != checked["seed"] or self.fvb not in (None, self.fv):
                raise Held(f'Psalms seed {self.ch}:{self.fv} disagrees with {checked["seed"]}')
            for reason in checked["receipt"]:
                print(reason)
            return checked
        if self.stitched():
            if None in (self.ch, self.fv): raise Held('stitch receipts carry no seeds')
            return
        if self.volume == 2:
            self.v2_seed()
        elif self.a.page in BOUNDARY:
            raise Held('book boundary / page may span two books; main must decide')
        if None in (self.ch, self.fv):
            if self.fixture: raise Held('UNKNOWN chapter/first numeral; fixture cannot derive campaign seeds')
            # Run the supplied derivations without inventing seed rules. Outputs stay local.
            raw = self.rd / 'driver_seed_facts.json'; plan = self.rd / 'driver_seed_plan.json'
            if not raw.exists():
                # revive 2026-11-24: was a fixed 206..396, which stranded every page past 1 Chronicles
                # (all of p397-439 got hand seeds). The range is now the VERIFIED table's own span.
                vlo, vhi = min(lo for _, lo, _ in verified), max(hi for _, _, hi in verified)
                self.call(py(TOOLS / 'thorlaks_derive_seeds.py', vlo, vhi + 1, raw, *self.volume_args), self.rd / 'driver_seed_derive.json')
            if not plan.exists():
                self.call(py(TOOLS / 'thorlaks_chain_seeds.py', raw, plan, *self.volume_args, '--apply'), self.rd / 'driver_seed_chain.json')
            row = load(plan).get(self.pg if self.volume == 2 else str(self.a.page))
            if not row or row.get('st') != 'OK': raise Held('UNKNOWN seed / derivation HOLD: ' + str(row), receipt=str(plan))
            if identity(row['book']) != self.book: raise Held('derived book disagrees with requested book', receipt=str(plan))
            self.ch = self.ch if self.ch is not None else row['ch']
            self.fv = self.fv if self.fv is not None else row['fv']
            self.fvb = self.fvb if self.fvb is not None else row.get('fvb')
        if self.ch < 0 or self.fv < 1 or (self.fvb is not None and self.fvb < 1):
            raise Held('invalid seed')
        if self.fvb is not None and self.fv != self.fvb:
            raise Held('read A/B first-numeral seeds disagree; main must decide')
        # Independent derivation from published chunks, exactly as thorlaks_derive_seeds.
        if self.fixture or dry_run:
            return
        import thorlaks_crop_read_stitch as s
        import contextlib, io
        facts = []
        chapters = []
        for series in 'AB':
            with contextlib.redirect_stdout(io.StringIO()):
                _, lines, ap = s.load_chunks('gen', self.pg, series)
                table, bad = s.numeral_table(ap['NUMERALS'])
            if bad or not table: raise Held('unparsed/missing seed numeral')
            table, options, _ = s.ruled_stitch_inputs(self.book, self.pg, lines, table)
            if not table: raise Held('unparsed/missing seed numeral after ruled routing')
            first = min(table); fv = table[first][0][0]
            facts.append(fv)
            with contextlib.redirect_stdout(io.StringIO()):
                _, _, headings = s.stitch(lines, 0, fv, table, **options)
            # the seed is the chapter BEFORE the first printed chapter heading.
            if headings:
                label = headings[0][2]
                roman = re.findall(r'\b([IVXLC]{1,7})\b', label)
                if roman and self.book == '1chronicles':  # only 1 Chronicles is coordinated (2 Chronicles = old rule)
                    # s16v: printed 1 Chronicles V..XXX != KJV chapter; the stitcher's own
                    # coordinate_heading decides (printed V opens KJV 4:24 = same chapter as the seed).
                    try: c, v = s.coordinate_heading(label, 0, self.book)
                    except ValueError as e: raise Held(f'chapter heading not coordinable: {e}')
                    chapters.append(c - 1 if v == 1 else c)
                elif roman:
                    text = roman[-1]; val = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}
                    chapters.append(sum(-val[c] if i + 1 < len(text) and val[c] < val[text[i + 1]] else val[c] for i, c in enumerate(text)) - 1)
        if facts != [self.fv, self.fvb if self.fvb is not None else self.fv]:
            raise Held(f'printed seed derivations {facts} disagree with supplied seeds')
        if chapters and (len(chapters) != 2 or chapters != [self.ch, self.ch]):
            raise Held(f'chapter seed {self.ch} disagrees with independent printed headings {chapters}')

    def lean(self, stage, *args):
        if stage in ('read', 'look') and self.a.worker_stub:
            self.call(self.lp(stage, *args), self.rd / f'driver_stub_{stage}_{args[-1]}.json', paid=True)
            return
        if self.fixture: raise Held('custom lean root refuses non-relocatable lean_page')
        m = import_lean()
        m.run = self.hook  # replaces the overwrite-prone source receipt writer; keeps its rc bands
        old = sys.argv
        sys.argv = self.lp(stage, *args)[3:]
        try:
            m.main()
        finally:
            sys.argv = old

    def combine(self, final=False):
        # Source combine overwrites; run it against a text-only staging copy and
        # commit only new files. Any differing existing result HELDs.
        if self.fixture: raise Held('custom lean root refuses external combine')
        briefs = self.adj()
        if not briefs: raise Held('no adjudication briefs; cannot combine empty input')
        for look in ('W1', 'W2'):
            if not self.evidence('look' + look)[0]: raise Held(f'{look} incomplete')
        with tempfile.TemporaryDirectory(prefix='driver_combine_', dir=self.rd) as tmp:
            tmp = Path(tmp)
            for x in self.w.glob(self.prefix + '_ADJ_*.md'):
                put(tmp / x.name, x.read_text(encoding='utf-8'))
            cmd = py(BT / 'witness_look_combine.py', self.book, self.stage_page, '--apply', *(['--hedge-unsettled'] if final else []))
            env = dict(os.environ, HEXAPLA_W=str(tmp), PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
            p = _run_hidden(cmd, cwd=DATA, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)
            put(self.rd / ('driver_combine_final.json' if final else 'driver_combine.json'), dict(command=cmd, returncode=p.returncode, stdout=p.stdout, stderr=p.stderr))
            print(p.stdout)
            if p.returncode: raise Held('combine failed', p.returncode)
            # Normalize empty W3 span headings BEFORE publishing a new brief.
            for x in tmp.glob(self.prefix + '_ADJ_W3_CHUNK*.md'):
                txt = x.read_text(encoding='utf-8')
                parts = re.split(r'(?=^### )', txt, flags=re.M)
                txt = ''.join(t for t in parts if not t.startswith('### ') or re.search(r'^\s*line\d{2,3}\b.*\|\s*v\d+.*VERDICT:', t, re.M))
                x.write_text(txt, encoding='utf-8', newline='\n')
            outs = list(tmp.glob(self.prefix + '_ADJ_RESULT_CHUNK*.md')) + list(tmp.glob(self.prefix + '_ADJ_W3_CHUNK*.md')) + list(tmp.glob(self.prefix + '_ADJ_UNSETTLED.txt'))
            for x in outs:
                dst = self.w / x.name
                if dst.exists() and dst.read_bytes() != x.read_bytes(): raise Held('combine would overwrite existing evidence', receipt=str(dst))
            for x in outs:
                dst = self.w / x.name
                if not dst.exists(): put(dst, x.read_text(encoding='utf-8'))
        if final and len(self.adj('RESULT_')) != len(briefs): raise Held('combined chunks incomplete after W3')
        if not self.adj('W3_') and not (self.w / f'{self.prefix}_ADJ_UNSETTLED.txt').exists():
            put(self.w / f'{self.prefix}_ADJ_UNSETTLED.txt', '')

    def w3(self):
        if not self.adj('W3_'): return
        prompt = self.w / f'{self.prefix}_W3_prompt.txt'
        if not prompt.exists():
            import thorlaks_wstage as ws
            n = sum(len(re.findall(r'^\s*line\d{2,3}\b.*\|\s*v\d+.*VERDICT:', x.read_text(encoding='utf-8'), re.M)) for x in self.adj('W3_'))
            ws.w3_prompt(self.book, self.stage_page, n)
        have = [x.with_name(x.name.replace('_ADJ_W3_', '_ADJ_RESULT_W3_')) for x in self.adj('W3_')]
        if not (have and all(x.exists() for x in have) and (self.rd / 'W3/summary.json').exists()): self.lean('look', '--look', 'W3')
        self.combine(final=True)
        if not (self.w / f'{self.prefix}_ADJ_UNSETTLED.txt').exists(): put(self.w / f'{self.prefix}_ADJ_UNSETTLED.txt', '')

    def l2_packet(self):
        """Keep the look inputs immutable and re-stitch under separate receipts."""
        from thorlaks_psalms import L2_QUARANTINE, corpus, forced_sites, seed, seed_witness
        from thorlaks_psalms_l2 import receipts, resolve

        initial = self.seed_guard()
        results = []
        for look in ("W1", "W2"):
            complete, paths = self.evidence("look" + look)
            if not complete:
                raise Held(f"{look} incomplete")
            self.gate_existing("look" + look, paths)
            results.append(paths[1:])
        data = self.w.parent
        _, pages = corpus(data)
        resolution = resolve(self.a.page, pages[self.a.page][2], *(receipts(paths) for paths in results))
        path = self.rd / "psalms_l2_resolution.json"
        raw, revised = corpus(data, resolution=resolution)
        if not all(int(n) in revised[self.a.page][3] for n in resolution["settled"]):
            raise Held("L2 split conflicts with the ruled page structure")
        checked = seed(raw, revised, self.a.page, seed_witness(data), provisional=True)
        resolution.update(initial=initial, revised=checked)
        if path.exists():
            if json.dumps(load(path), sort_keys=True) != json.dumps(resolution, sort_keys=True):
                raise Held("L2 resolution differs from prior evidence", receipt=str(path))
        else:
            put(path, resolution)
        if checked["outcome"] not in {"ACCEPTED", "PROVISIONAL_L2"}:
            raise Held(checked["outcome"], receipt=str(path))
        revised_reads = self.reads()
        if resolution["settled"] or resolution["l3"] == "PASS":
            revised_reads = [self.rd / f"psalms_l2_read{side}.md" for side in "AB"]
            for side, out in zip("AB", revised_reads):
                receipt = self.rd / f"psalms_l2_stitch_{side}.json"
                if out.exists() and not receipt.exists():
                    raise Held("orphan L2 re-stitch; preserve before retry", receipt=str(out))
                self.call(self.stitch_cmd(side, out, *checked["seed"], *self.l2_args(),
                                          "--psalms-l2-resolution", path), receipt)
                if not out.exists():
                    raise Held("missing L2 re-stitch", receipt=str(receipt))
        bodies = [out.read_text(encoding="utf-8") for out in revised_reads]
        if not all(f"- {L2_QUARANTINE}" in body.splitlines() for body in bodies):
            raise Held("missing L2 quarantine marker")
        packet = [f"# {self.pg} Psalms gutter ruling packet", "", L2_QUARANTINE,
                  "Quarantined candidate for ruling. Wording verdicts retain their pre-split addresses.",
                  f'Initial seed {initial["seed"]} ({initial["outcome"]})',
                  f'Revised seed {checked["seed"]} ({checked["outcome"]})', "",
                  "## Structural sites", *[f"- {site}" for site in forced_sites(*bodies)], ""]
        for n, row in resolution["rows"].items():
            packet.append(f'- line{int(n):02d} L2 {row["outcome"]} | {row["reason"]}')
            if "spanning" in row:
                packet.extend(f'  - {side} spanning | {row["spanning"][side]}' for side in "AB")
        if resolution["l3"] is not None:
            packet.append(f'- L3 {resolution["l3"]} | {resolution["l3_finding"]}')
        files = list(dict.fromkeys(self.reads() + revised_reads + self.adj() + results[0] + results[1]))
        for receipt in sorted(self.rd.glob("chunk_*.json")) + [self.rd / name for name in ("whole_A.json", "whole_B.json", "numeral_seam.json")]:
            if receipt.exists():
                report = [line for line in load(receipt).get("stdout", "").splitlines() if "L2 DEFERRED " in line]
                if report:
                    packet.extend(("", f"===== {receipt.name} =====", *report))
        for file in files:
            packet.extend(("", f"===== {file.name} =====", file.read_text(encoding="utf-8")))
        put(self.rd / "RULING_PACKET.md", "\n".join(packet) + "\n")

    def main_settled_stitch(self):
        """Rebuild reads locally, then return them to main for fresh adjudication."""
        checked = self.seed_guard(main_settled=True)
        source_sha256 = checked["main_l2_sha256"]
        dest = self.rd / ("main_settled_" + source_sha256)
        queue = []
        for side in "AB":
            out = dest / f"psalms_read{side}.md"
            receipt = dest / f"stitch_{side}.json"
            cmd = self.stitch_cmd(side, out, *checked["seed"],
                                  "--require-psalms-main-settled", source_sha256)
            if out.exists() != receipt.exists():
                raise Held("incomplete main-settled stitch evidence", receipt=str(out))
            if receipt.exists():
                saved = load(receipt)
                if saved.get("command") != cmd or saved.get("returncode") != 0:
                    raise Held("main-settled stitch receipt does not match", receipt=str(receipt))
            else:
                queue.append((cmd, out, receipt))
                print("  derived recipe:", show(cmd))
        print(f"PLAN {self.pg} run={'stitch_main_settled' if queue else '-'} paid=-")
        if self.a.apply:
            if self.fixture:
                raise Held("custom lean root refuses non-relocatable main-settled stitch")
            for cmd, out, receipt in queue:
                out.parent.mkdir(parents=True, exist_ok=True)
                self.call(cmd, receipt)
                if not out.is_file():
                    raise Held("missing main-settled stitch", receipt=str(receipt))
        print("Main handoff at adjudication: inspect the new A/B pair before reusing any wording verdicts.")

    def execute(self, stage):
        if self.a.psalms_l2 and stage in {"combine", "lookW3", "cand_stage"}:
            raise Held("L2 route quarantines pre-split wording verdicts")
        r = self.rd
        if stage == 'prep': self.lean('prep')
        elif stage in ('readA', 'readB'): self.lean('read', '--series', stage[-1])
        elif stage == 'longs_check':
            cs = self.chunks()
            if not cs or not all(self.chunks(s) for s in 'AB'): raise Held('both reads required for long-s check')
            scans = {str(x): longs_scan(x) for x in cs}
            bad = [name for name, (hits, _) in scans.items() if hits]
            by_section = {name: sections for name, (_, sections) in scans.items()}
            put(r / 'driver_longs_check.json', dict(returncode=1 if bad else 0, scope='LINES', files=list(map(str, cs)), bad=bad, by_section=by_section))
            if bad: raise Held('long-s in a text row requires thorlaks_longs_reread.py plan/call/patch --page N; no automatic patch', 1, str(r / 'driver_longs_check.json'))
        elif stage == 'chunk_gates':
            if not all(self.chunks(s) for s in 'AB'): raise Held('both reads required')
            for x in self.chunks():
                self.call(py(TOOLS / 'thorlaks_chunk_check.py', '--file', x, '--kit-dir', self.kit,
                             *self.l2_chunk_args(x.parent.name[-1]), *self.ruled_args(include_page=True)), r / ('chunk_' + x.stem + '.json'))
        elif stage == 'sort_gate':
            self.call(py(BT / 'read_sort_profile_gate.py', str(r / 'readA' / f'gen_{self.pg}_CROP_READ_CHUNK*.md'), str(r / 'readB' / f'gen_{self.pg}_CROP_READB_CHUNK*.md'), *hedge_site_flags(self.pg), *agreed_thorn_flags(self.pg), *sortclf_release_flags(self.pg, self.rd), *scripture_last_row_flags(self.pg)), r / 'sort.json')
        elif stage == 'publish':
            for x in self.chunks():
                dst = self.w / x.name
                if dst.exists() and dst.read_bytes() != x.read_bytes(): raise Held('published chunk differs', receipt=str(dst))
            if not all(self.chunks(s) for s in 'AB'): raise Held('both reads required')
            for x in self.chunks():
                dst = self.w / x.name
                if not dst.exists():
                    if self.volume == 2:
                        with dst.open('xb') as stream:
                            stream.write(x.read_bytes())
                    else:
                        put(dst, x.read_text(encoding='utf-8'))
        elif stage == 'stitch':
            self.seed_guard()
            for s in 'AB':
                self.call(py(TOOLS / 'thorlaks_chunk_check.py', '--read', '--book', 'gen',
                             *(self.l2_chunk_args(s) or ['--page', self.pg, '--series', s]), *self.ruled_args()),
                          r / f'whole_{s}.json')
            # Preserve the source's pre-stitch numeral gate as well as the requested post-stitch stage.
            self.call(py(TOOLS / 'thorlaks_numeral_seam_screen.py', '--book', 'gen', '--page', self.pg, *self.psalm_args(), *self.ruled_args(), *self.l2_args()), r / 'numeral_seam.json')
            for s, out in zip('AB', self.reads()):
                if out.exists() and not (r / f'stitch_{s}.json').exists(): raise Held('orphan stitched output; never overwrite', receipt=str(out))
                fv = self.fvb if (s == 'B' and self.fvb is not None) else self.fv
                self.call(self.stitch_cmd(s, out, self.ch, fv, *self.l2_args()), r / f'stitch_{s}.json')
                self.call(py(TOOLS / 'thorlaks_read_check.py', '--file', out, '--page', self.pg), r / f'stitched_check_{s}.json')
        elif stage == 'seam_screen': self.call(py(TOOLS / 'thorlaks_numeral_seam_screen.py', '--book', 'gen', '--page', self.pg, *self.psalm_args(), *self.ruled_args(), *self.l2_args()), r / 'numeral_seam.json')
        elif stage == 'brief':
            if self.ch is None: raise Held('UNKNOWN chapter')
            self.lean('brief', '--chapter', self.ch)
        elif stage == 'wstage':
            if self.fixture: raise Held('custom lean root refuses non-relocatable wstage')
            import thorlaks_wstage as ws
            ws.stage(self.book, self.stage_page, self.hook, kit=self.a.kit)
        elif stage in ('lookW1', 'lookW2'): self.lean('look', '--look', stage[4:], *self.l2_args())
        elif stage == 'combine': self.combine()
        elif stage == 'lookW3': self.w3()
        elif stage == 'cand_stage':
            if self.fixture: raise Held('custom lean root refuses non-relocatable cand_stage')
            import thorlaks_cand_stage as cs
            cs.stage(self.book, self.stage_page, self.hook)
        elif stage == 'packet':
            if self.a.psalms_l2:
                self.l2_packet()
            else:
                self.lean('packet')


def split_stub(s):
    # Windows command-line quoting is not POSIX shlex. CommandLineToArgvW via ctypes
    # preserves python -c "..."; no shell is ever involved.
    if os.name == 'nt':
        import ctypes
        n = ctypes.c_int()
        fn = ctypes.windll.shell32.CommandLineToArgvW
        fn.restype = ctypes.POINTER(ctypes.c_wchar_p)
        p = fn(s, ctypes.byref(n))
        if not p: raise Held('cannot parse worker stub')
        try: return [p[i] for i in range(n.value)]
        finally: ctypes.windll.kernel32.LocalFree(p)
    return shlex.split(s)


def save_status(page, state):
    page.rd.mkdir(parents=True, exist_ok=True)
    path = page.rd / 'driver_status.json'
    tmp = page.rd / 'driver_status.tmp'
    with tmp.open('w', encoding='utf-8', newline='\n') as f: json.dump(state, f, indent=2); f.write('\n')
    os.replace(tmp, path)


def run_page(a):
    p = Page(a)
    if p.volume == 2:
        p.seed_guard(dry_run=True)
        stamp = p.rd / 'kit_identity.json'
        if a.apply and not stamp.exists():
            put(stamp, dict(kit=a.kit, volume=2, kit_page=kit_page(p.pg)))
    before = tree_hash(p.rd) if not a.apply else None
    status_path = p.rd / 'driver_status.json'
    state = load(status_path) if status_path.exists() else dict(book=p.book, page=p.stage_page, stages={})
    start = STAGES.index(a.start or 'prep'); end = STAGES.index(a.to or 'packet')
    if start > end: raise Held('--from follows --to')
    rc = 0; furthest = '-'; plan_run = []
    if p.book == "psalms" and p.volume == 1 and (p.rd / "psalms_l2_main_settled.json").exists():
        try:
            p.main_settled_stitch()
        finally:
            if not a.apply:
                after = tree_hash(p.rd)
                print(f'DRY_RUN_TEXT_TREE_SHA256 before={before} after={after} unchanged={before == after}')
                if before != after:
                    raise Held('dry run changed lean tree')
        return 0, "stitch_main_settled" if a.apply else "-", "MAIN_REVIEW" if a.apply else "PLAN"
    try:
        if a.psalms_l2:
            p.seed_guard(dry_run=not a.apply)
            if any(p.evidence("look" + look)[0] for look in ("W1", "W2")) and not p.stitched():
                raise Held("existing look receipts lack a matching L2 stitch")
            if (p.rd / "RULING_PACKET.md").exists() and not (p.rd / "psalms_l2_resolution.json").exists():
                raise Held("existing packet is outside the L2 route")
        for stage in STAGES[start:end + 1]:
            if a.psalms_l2 and stage in L2_QUARANTINED_STAGES:
                print(f"{p.pg} {stage} QUARANTINED")
                continue
            complete, receipts = p.evidence(stage)
            force = a.redo == stage or a.inject_fail == stage
            decision = 'SKIP' if complete and not force else 'RUN'
            if decision == 'RUN': plan_run.append(stage)
            gate = 'child rc == 0 AND complete receipts; failure => HELD'
            if stage == 'cand_stage': gate = 'merge rc 0; screens are REPORT (rc 0-2 recorded, never a stop); every receipt required'
            if stage == 'lookW3': gate += '; applicable iff combine emits W3 briefs; recombine --hedge-unsettled after look'
            source = "local L2/L3 resolution and quarantined packet" if a.psalms_l2 and stage == "packet" else SOURCES[stage]
            print(f'{p.pg} {stage} {decision}\n  command: {show(p.command(stage))}\n  gate: {gate}\n  receipts: ' + ', '.join(map(str, receipts if complete else p.expected(stage))) + f'\n  source: {source}', flush=True)
            for cmd in p.recipe(stage): print('  derived recipe:', show(cmd), flush=True)
            if not a.apply: continue
            began = dt.datetime.now(dt.timezone.utc).isoformat(); t = time.monotonic()
            info = dict(rc=None, seconds=0, started=began, receipts=list(map(str, receipts)), command=p.command(stage), status='RUNNING')
            state['stages'][stage] = info
            state.update(status='RUNNING', stage=stage)
            save_status(p, state)
            try:
                if a.inject_fail == stage: raise Held('injected failure', 3, str(status_path))
                if a.redo == stage and any(x.exists() for x in p.expected(stage)):
                    raise Held('--redo would overwrite evidence; use a fresh isolated root', receipt=str(status_path))
                if stage == 'stitch': p.seed_guard()
                if complete:
                    p.gate_existing(stage, receipts)
                else:
                    # The stage itself is one local command, with its own rc gate.
                    cmd = p.command(stage)
                    child = _run_hidden(cmd, cwd=DATA, capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8'))
                    log = p.rd / f'driver_run_{stage}.json'
                    attempt = 1
                    while log.exists():
                        log = p.rd / f'driver_run_{stage}_{attempt}.json'; attempt += 1
                    put(log, dict(command=cmd, returncode=child.returncode, stdout=child.stdout, stderr=child.stderr))
                    print(child.stdout, end=''); print(child.stderr, end='', file=sys.stderr)
                    if child.returncode:
                        held = [l for l in child.stdout.splitlines() if l.startswith('HELD ')]
                        raise Held(held[-1][5:] if held else 'stage command failed: ' + child.stdout[-600:], child.returncode, str(log))
                    complete, receipts = p.evidence(stage)
                    if not complete: raise Held('command returned zero but expected receipts are missing', receipt=str(p.expected(stage)[0]))
                    p.gate_existing(stage, receipts)
                info.update(rc=0, status=decision, receipts=list(map(str, receipts)))
                furthest = stage
            except (Held, SystemExit, Exception) as e:
                rc = e.rc if isinstance(e, Held) else (e.code if isinstance(e, SystemExit) and isinstance(e.code, int) and e.code else 3)
                info.update(rc=rc, status='HELD', reason=str(e), receipt=getattr(e, 'receipt', None) or str(status_path))
                state.update(status='HELD', stage=stage, reason=str(e))
                print(f'HELD {p.pg} at {stage} rc={rc}: {e}; receipt={info["receipt"]}', flush=True)
            finally:
                info['seconds'] = round(time.monotonic() - t, 3)
                save_status(p, state)
            if rc: break
        if a.apply and not rc:
            state.update(status='PACKET' if end == len(STAGES) - 1 else 'STOPPED', stage=furthest)
            state.pop('reason', None)  # a stale HELD reason never outlives the stage that cleared it
            save_status(p, state)
            if end == len(STAGES) - 1: print('PACKET', p.rd / 'RULING_PACKET.md')
    finally:
        if not a.apply:
            after = tree_hash(p.rd)
            print(f'DRY_RUN_TEXT_TREE_SHA256 before={before} after={after} unchanged={before == after}')
            print(f'PLAN {p.pg} run={",".join(plan_run) or "-"} paid={",".join(s for s in plan_run if s in PAID) or "-"}')
            if before != after: raise Held('dry run changed lean tree')
    return rc, furthest, state.get('stage', '-') if a.apply else 'PLAN'


def status(a):
    """One row per lean_pN: book, driver state, next incomplete stage, packet, ruled, hedge markers."""
    print('page | book | driver | next | packet | ruled | hedged')
    prefix = 'lean_v2p' if a.volume == 2 else 'lean_p'
    for rd in sorted(Path(a.lean_root).glob(prefix + '*')):
        suffix = rd.name[len(prefix):]
        if not rd.is_dir() or not re.fullmatch(r'[0-9]{3}' if a.volume == 2 else r'[0-9]+', suffix):
            continue
        n = int(suffix); sf = rd / 'driver_status.json'
        book = None; drv = '-'
        if sf.exists():
            d = load(sf); book = d.get('book'); drv = f"{d.get('status')} {d.get('stage')}"
        if not book: book = book_of_receipt(rd) or a.book
        hedged = ','.join(x.name for x in sorted(rd.glob('read?_failed_sortgate_*'))) or '-'
        packet = 'PACKET' if (rd / 'RULING_PACKET.md').exists() else '-'
        ruled = 'RULED' if (rd / 'RULING.md').exists() else '-'
        if not book:
            print(f'{rd.name} | ? | {drv} | UNKNOWN (no driver/stitch receipt; pass --book) | {packet} | {ruled} | {hedged}'); continue
        try:
            aa = copy.copy(a); aa.page = n; aa.book = book
            p = Page(aa)
            l2 = (rd / "psalms_l2_resolution.json").exists()
            nxt = next((s for s in STAGES if not (l2 and s in L2_QUARANTINED_STAGES)
                        and not p.evidence(s)[0]), 'done')
        except Exception as e:
            nxt = 'ERR ' + str(e)[:60]
        print(f'{rd.name} | {book} | {drv} | {nxt} | {packet} | {ruled} | {hedged}')
    return 0


def parse_batch(path, a, ap):
    """«page book [chapter first-verse [first-verse-b]]» per line; # comments. Seeds omitted =
    the page's stitch receipt or the derivation (seed_guard), never a guess."""
    pages = []
    for n, line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        line = line.split('#', 1)[0].strip()
        if not line: continue
        bits = shlex.split(line)
        if len(bits) not in (2, 4, 5): ap.error(f'batch line {n}: page book [chapter first-verse [first-verse-b]]; quote spaced book names')
        aa = copy.copy(a); aa.page = int(bits[0]); aa.book = bits[1]
        aa.chapter = int(bits[2]) if len(bits) > 2 else None
        aa.first_verse = int(bits[3]) if len(bits) > 3 else None
        aa.first_verse_b = int(bits[4]) if len(bits) == 5 else None
        pages.append(aa)
    return pages


def parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--kit', help='default: default_kit(book, page); genesis_kit1 for other books')
    ap.add_argument('--book'); ap.add_argument('--page', type=int)
    ap.add_argument('--psalms-l2', action='store_true', help='opt in to the merge-blocked Psalms gutter packet')
    ap.add_argument('--volume', type=int, choices=(1, 2), default=1)
    ap.add_argument('--chapter', type=int); ap.add_argument('--first-verse', type=int); ap.add_argument('--first-verse-b', type=int)
    ap.add_argument('--from', dest='start', choices=STAGES); ap.add_argument('--to', choices=STAGES)
    g = ap.add_mutually_exclusive_group(); g.add_argument('--dry-run', action='store_true'); g.add_argument('--apply', action='store_true')
    ap.add_argument('--redo', choices=STAGES); ap.add_argument('--worker-stub'); ap.add_argument('--inject-fail', choices=STAGES)
    ap.add_argument('--lean-root', default=str(DEFAULT_ROOT)); ap.add_argument('--batch'); ap.add_argument('--status', action='store_true')
    ap.add_argument('--_stage', choices=STAGES, help=argparse.SUPPRESS)
    return ap


def main():
    ap = parser(); a = ap.parse_args()
    if a.status:
        return status(a)
    if a.batch:
        pages = parse_batch(a.batch, a, ap)
    else:
        if not a.book or a.page is None: ap.error('--book and --page required without --batch/--status')
        pages = [a]
    rows = []
    for aa in pages:
        try:
            if aa._stage:
                if not aa.apply: raise Held('internal stage requires --apply')
                page = Page(aa)
                if page.volume == 2:
                    page.seed_guard(dry_run=True)
                page.execute(aa._stage); return 0
            rc, furthest, stop = run_page(aa)
        except Held as e:
            if aa._stage: raise
            rc, furthest, stop = e.rc, '-', 'HELD'; print('HELD', e)
        rows.append((page_id(aa.page, 2) if aa.volume == 2 else aa.page, aa.book, rc, furthest, stop))
    print('page | book | rc | furthest | stop')
    for row in rows: print(' | '.join(map(str, row)))
    return 1 if any(x[2] for x in rows) else 0


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    try: sys.exit(main())
    except Held as e: print('HELD', e); sys.exit(e.rc)
