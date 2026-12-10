#!/usr/bin/env python
"""W-look staging for one briefed Thorlaks page (0 tokens): row lengths, review composites (two per
brief chunk), W1/W2 prompts (mk_wprompt_b6.py), the f-family rule (add_fthorn_rule_gen.py), and the
W3 prompt derived from W1's. Ported 2026-11-06 (s13o) from _work/_scratch/s12m/wstage_all.py (the
per-page body, the p334 four-composite split kept) and w3_driver.py (w3_prompt), so that
thorlaks_page_driver.py imports a module instead of rewriting a script's AST.

  python -X utf8 tools/thorlaks_wstage.py BOOK PAGE            # dry run: the plan
  python -X utf8 tools/thorlaks_wstage.py BOOK PAGE --apply    # write receipts + prompts (exclusive; refuses an existing prompt)

stage(book, page, run) takes a run(rd, name, script, *args, allowed=(0,)) hook that writes
lean_pN/<name>.json and gates on rc; the driver supplies its own (receipt-skipping) hook.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from thorlaks_page_ids import is_v2, kit_page, stage_page


def _run_hidden(*a, **k):
    """subprocess.run without a console window on Windows (owner 2026-12-10: flashing cmd windows)."""
    k.setdefault('creationflags', getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return subprocess.run(*a, **k)

R = Path('C:/Projects/Hexapla-releases'); W = R / '_work'; T = Path('C:/Projects/Hexapla/tools'); BT = W / 'batch_tools'
LEAN = W / '_scratch/deu_common'
os.environ['PYTHONIOENCODING'] = 'utf-8'
# s13d: the book wording add_fthorn_rule_gen writes into the prompt (its _U table).
LABEL = {'1samuel': '1 SAMUEL', '2samuel': '2 SAMUEL', '1kings': '1 KINGS', '2kings': '2 KINGS',
         '1chronicles': '1 CHRONICLES', '2chronicles': '2 CHRONICLES'}  # s16t: Chronicles (K93 V2)


def split_p334_prompt(text):
    # mk_wprompt_b6 assumes two composites per brief; p334 chunk 3 has four.
    for before, after in (
        ('Read all 12 composites', 'Read all 16 composites'),
        ('adj_c{1..6}', 'adj_c{1..8}'),
        ('chunk 3 (line20-line52) = c5+c6',
         'chunk 3 (line20-line52) = c5+c6+c7+c8'),
    ):
        assert text.count(before) == 1, ('p334 prompt anchor', before)
        text = text.replace(before, after)
    return text


def ranges_of(bk, pg):
    pid = stage_page(pg)
    briefs = sorted(W.glob(f'{bk}_{pid}_ADJ_CHUNK[0-9]*.md'), key=lambda p: int(re.search(r"CHUNK(\d+)\.md$", str(p))[1]))
    assert briefs, 'no ADJ chunks'
    ranges = []
    for f in briefs:
        lo, hi = map(int, re.search(r'line(\d+)-line(\d+)', f.read_text(encoding='utf8')).groups()); mid = (lo + hi) // 2
        ranges += [f'{lo:02d}-{mid:02d}', f'{mid + 1:02d}-{hi:02d}' if hi > mid else f'{hi:02d}-{hi:02d}']
    if bk == '1kings' and pg == 334:  # explicit range split, as for s101 p170
        split = {'20-36': ['20-28', '29-36'], '37-52': ['37-44', '45-52']}
        ranges = [part for rng in ranges for part in split.get(rng, [rng])]
    if (bk, pg) in SPLITS:  # s14h: page-specific splits of a range thorlaks_composites.py REFUSED (> MAX_MP)
        split = SPLITS[(bk, pg)][0]
        ranges = [part for rng in ranges for part in split.get(rng, [rng])]
    return briefs, ranges


# s14h: (book, page) -> (range split, prompt anchor rewrites). p360: 27-37 refused at 1.28 MP > 1.15 MP
# (wstage HELD 2026-11-08); split in two, so chunk 2 has THREE composites and chunk 3 shifts to c6+c7.
SPLITS = {
    # s16u (K93 V2): 1 Chronicles p375 15-25 + 26-35 refused (1.27 MP > 1.15); control s16u/p375_splitctl:
    # unsplit rc 2 both, split set rc 0 (16 images). Ranges checked against the coordinate re-stitched brief.
    # s16v: 1 Chronicles p372 (book opening, TALL_SPLIT line00) 02-17 refused 1.74 MP and 18-33 1.64 MP > 1.15
    # (wstage HELD s16v/driver_p372_packet.txt); split each in two, so chunk 1 = c1..c4 and chunk 2 = c5+c6 (12 images).
    # Control (s16v/p372_splittest): the split ranges build rc 0, 02-17 / 18-33 unsplit still refuse rc 2.
    ('1chronicles', 372): ({'02-17': ['02-09', '10-17'], '18-33': ['18-25', '26-33']}, (
        ('Read all 8 composites', 'Read all 12 composites'),
        ('adj_c{1..4}', 'adj_c{1..6}'),
        ('chunk 1 (line02-line33) = c1+c2', 'chunk 1 (line02-line33) = c1+c2+c3+c4'),
        ('chunk 2 (line38-line48) = c3+c4', 'chunk 2 (line38-line48) = c5+c6'),
    )),
    # s16v: ('1chronicles', 375) REMOVED - s16u's entry fit a 3-chunk brief; the driver's coordinate re-stitch
    # (s16v/driver_p375_packet.txt) gives 4 chunks / ranges 01-08 09-15 16-24 25-32 32-39 40-47 48-48 49-49,
    # all built under MAX_MP, and the anchors asserted ('Read all 12 composites'). Backup s16v/*.bak_s16v_preUNSPLIT375.
    ('2kings', 360): ({'27-37': ['27-32', '33-37']}, (
        ('Read all 12 composites', 'Read all 14 composites'),
        ('adj_c{1..6}', 'adj_c{1..7}'),
        ('chunk 2 (line15-line37) = c3+c4', 'chunk 2 (line15-line37) = c3+c4+c5'),
        ('chunk 3 (line39-line52) = c5+c6', 'chunk 3 (line39-line52) = c6+c7'),
    )),
    # s14w: p310 03-15 (1.29 MP), 28-40 and 41-53 (1.20 MP) refused (wstage HELD s14u); each split in two,
    # so chunk 1 = c1+c2+c3, chunk 2 = c4..c7, chunk 3 = c8+c9 (18 images). Control: the split ranges build rc 0,
    # 03-15 unsplit still refuses rc 2 (s14w scratch, 2026-11-10).
    ('2samuel', 310): ({'03-15': ['03-09', '10-15'], '28-40': ['28-34', '35-40'], '41-53': ['41-47', '48-53']}, (
        ('Read all 12 composites', 'Read all 18 composites'),
        ('adj_c{1..6}', 'adj_c{1..9}'),
        ('chunk 1 (line03-line27) = c1+c2', 'chunk 1 (line03-line27) = c1+c2+c3'),
        ('chunk 2 (line28-line53) = c3+c4', 'chunk 2 (line28-line53) = c4+c5+c6+c7'),
        ('chunk 3 (line54-line55) = c5+c6', 'chunk 3 (line54-line55) = c8+c9'),
    )),
    # s15h: 1kings p326 on the full-width kit _aside_s15f_p326_fwm: 33-39 refused at 1.21 MP > 1.15 MP (wstage HELD
    # 2026-11-11 s15f/driver_p326.txt); split in two, so chunk 3 = c5+c6+c7 and chunk 4 = c8+c9 (18 images).
    ('1kings', 326): ({'33-39': ['33-36', '37-39']}, (
        ('Read all 16 composites', 'Read all 18 composites'),
        ('adj_c{1..8}', 'adj_c{1..9}'),
        ('chunk 3 (line33-line46) = c5+c6', 'chunk 3 (line33-line46) = c5+c6+c7'),
        ('chunk 4 (line46-line50) = c7+c8', 'chunk 4 (line46-line50) = c8+c9'),
    )),
    # s15u: 1kings p343 on the full-width kit _aside_s15r_p343_fw: 17-23 refused at 1.30 MP > 1.15 MP (wstage HELD
    # 2026-11-12 s15t/driver_p343.txt); split 17-20 (1452x704) + 21-23 (1452x190), so chunk 2 = c3+c4+c5 (10 images).
    # Control (s15u scratch): the split ranges build rc 0, 17-23 unsplit still refuses rc 2.
    ('1kings', 343): ({'17-23': ['17-20', '21-23']}, (
        ('Read all 8 composites', 'Read all 10 composites'),
        ('adj_c{1..4}', 'adj_c{1..5}'),
        ('chunk 2 (line09-line23) = c3+c4', 'chunk 2 (line09-line23) = c3+c4+c5'),
    )),
    # s16p: judges p251 (full-width kit): 15-25 refused at 1.22 MP > 1.15 MP (wstage HELD 2026-11-14
    # s16o/driver_p251_packet.txt); split 15-20 + 21-25, so chunk 2 = c3+c4+c5 and chunk 3 = c6+c7 (14 images).
    # Control (s16p/p251_splittest): the split ranges build rc 0, 15-25 unsplit still refuses rc 2.
    ('judges', 251): ({'15-25': ['15-20', '21-25']}, (
        ('Read all 12 composites', 'Read all 14 composites'),
        ('adj_c{1..6}', 'adj_c{1..7}'),
        ('chunk 2 (line15-line35) = c3+c4', 'chunk 2 (line15-line35) = c3+c4+c5'),
        ('chunk 3 (line35-line52) = c5+c6', 'chunk 3 (line35-line52) = c6+c7'),
    )),
    # s16q: p230 (full_width re-cut, s16n) 10-18 refused at 1.23 MP > 1.15 (wstage HELD s16p/driver_p230_packet.txt);
    # split 10-14 + 15-18, so chunk 1 = c1+c2+c3 and chunks 2-4 shift by one (18 images).
    # Control (s16q/p230_splittest): the split ranges build rc 0, 10-18 unsplit still refuses rc 2.
    ('judges', 230): ({'10-18': ['10-14', '15-18']}, (
        ('Read all 16 composites', 'Read all 18 composites'),
        ('adj_c{1..8}', 'adj_c{1..9}'),
        ('chunk 1 (line01-line18) = c1+c2', 'chunk 1 (line01-line18) = c1+c2+c3'),
        ('chunk 2 (line19-line32) = c3+c4', 'chunk 2 (line19-line32) = c4+c5'),
        ('chunk 3 (line33-line46) = c5+c6', 'chunk 3 (line33-line46) = c6+c7'),
        ('chunk 4 (line47-line50) = c7+c8', 'chunk 4 (line47-line50) = c8+c9'),
    )),
    # t28: 2 Chronicles p425 (kit06, woodcut E at line01) 01-12 refused at 1.15 MP > 1.15 MP (wstage HELD
    # t28/driver_p425_packet.txt); split 01-06 + 07-12, so chunk 1 = c1+c2+c3, chunks 2-3 shift by one (14 images).
    # Control (t28/p425_splittest): the split ranges build rc 0, 01-12 unsplit still refuses rc 2.
    ('2chronicles', 425): ({'01-12': ['01-06', '07-12']}, (
        ('Read all 12 composites', 'Read all 14 composites'),
        ('adj_c{1..6}', 'adj_c{1..7}'),
        ('chunk 1 (line01-line23) = c1+c2', 'chunk 1 (line01-line23) = c1+c2+c3'),
        ('chunk 2 (line24-line39) = c3+c4', 'chunk 2 (line24-line39) = c4+c5'),
        ('chunk 3 (line39-line52) = c5+c6', 'chunk 3 (line39-line52) = c6+c7'),
    )),
}


def split_prompt(text, pairs):
    for before, after in pairs:
        assert text.count(before) == 1, ('split prompt anchor', before)
        text = text.replace(before, after)
    return text


def review_plan(bk, pg, ranges, kit_dir):
    if bk == 'psalms' or (bk, pg) in SPLITS:
        return ranges, []
    from thorlaks_composites import plan_range

    dimensions = {}
    planned, mapping = [], []
    for span in ranges:
        first = len(planned) + 1
        planned.extend(plan_range(kit_dir, span, dimensions))
        mapping.append(list(range(first, len(planned) + 1)))
    return (planned, mapping) if len(planned) != len(ranges) else (ranges, [])


def automatic_split_prompt(text, mapping):
    before = len(mapping)
    after = sum(map(len, mapping))
    text = split_prompt(text, (
        (f'Read all {2 * before} composites', f'Read all {2 * after} composites'),
        (f'adj_c{{1..{before}}}', f'adj_c{{1..{after}}}'),
    ))
    seen = []

    def remap(match):
        ids = [int(token[1:]) for token in match[2].split('+')]
        seen.extend(ids)
        assert all(1 <= i <= before for i in ids), ('split prompt ids', ids)
        return match[1] + '+'.join(f'c{j}' for i in ids for j in mapping[i - 1])

    text = re.sub(r'(chunk \d+ \(line\d+-line\d+\) = )(c\d+(?:\+c\d+)*)', remap, text)
    assert seen == list(range(1, before + 1)), ('split prompt chunk map', seen)
    return text


def stage(bk, pg, run, kit='genesis_kit1'):
    pid = stage_page(pg)
    rd = LEAN / f'lean_{pid}'
    for look in ('W1', 'W2'):
        if (W / f'{bk}_{pid}_{look}_prompt.txt').exists():
            raise RuntimeError(f'{look} prompt exists, refuse')
    briefs, ranges = ranges_of(bk, pg)
    kit_dir = R / 'research/_prep' / kit / kit_page(pid)
    ranges, split_map = review_plan(bk, pg, ranges, kit_dir)
    map_args = []
    composite_args = []
    if bk == "psalms":
        from thorlaks_psalm_crops import native_ranges
        from thorlaks_psalms import read_tsv
        dims_path = Path(os.environ.get("HEXAPLA_PSALMS_DIMS",
                                       str(R / "_work/_scratch/s18z19/psalms_crop_dims.tsv")))
        page = kit_page(pid)
        composite_args = ["--dims", dims_path]
        dim_rows = {int(row["line"][4:]): row for row in read_tsv(dims_path) if row["page"] == page}
        dims = {n: (int(r["png_w_px"]), int(r["png_h_px"])) for n, r in dim_rows.items()}
        planned, chunk_map = [], []
        for i in range(len(briefs)):
            first = len(planned) + 1
            lo = int(ranges[2*i].split("-")[0])
            hi = int(ranges[2*i+1].split("-")[1])
            planned.extend(f"{a:02d}-{b:02d}" for a, b in native_ranges(dims, lo, hi))
            chunk_map.append(list(range(first, len(planned) + 1)))
        ranges = planned
        half_dir = W / f"_scratch/{bk}_{pid}/adj"
        half_dir.mkdir(parents=True, exist_ok=True)
        import thorlaks_psalms as ps
        geometry, reads = ps.load_page(R, pg, kit=kit)
        _, forced, _, _, _ = ps.page_stream(pg, geometry, reads)
        halves = []
        for n, r in sorted(forced.items()):
            if r["cut_x"] is None:
                continue
            source = R / "research/_prep" / kit / page / f"line{n:02d}.png"
            run(rd, f"half_line{n:02d}", T / "thorlaks_psalm_crops.py",
                dims_path, page, n, n, "--half-source", source,
                "--cut-x", r["cut_x"], "--half-output", half_dir)
            halves.extend(str(half_dir / f"line{n:02d}_{side}.png") for side in "LR")
        map_args = ["--psalms-composite-map", json.dumps(chunk_map), "--psalms-halves", json.dumps(halves)]
    run(rd, 'row_lengths', T / 'thorlaks_row_len_cmp.py', pid, allowed=(0, 1))
    run(rd, 'review_composites', T / 'thorlaks_composites.py', kit_dir, W / f'_scratch/{bk}_{pid}/adj', *composite_args, *ranges)
    for look in ('W1', 'W2'):
        run(rd, 'prompt_' + look, BT / 'mk_wprompt_b6.py', str(pg), look, '-', '--book', bk, '--kit', kit, *map_args, '--apply')
        if bk == '1kings' and pg == 334 and 'Read all 12 composites' in (W / f'{bk}_{pid}_{look}_prompt.txt').read_text(encoding='utf8'):
            # s15q: only the OLD three-chunk p334 brief needs the rewrite; the re-stitched 4-chunk brief (2026-11-12)
            # already gets 16 composites from mk_wprompt_b6 (receipt _work/_scratch/s15q/p334_wstage_fix/).
            prompt = W / f'{bk}_{pid}_{look}_prompt.txt'
            text = split_p334_prompt(prompt.read_text(encoding='utf8'))
            with prompt.open('w', encoding='utf8', newline='\n') as f:
                f.write(text)
        if (bk, pg) in SPLITS:
            prompt = W / f'{bk}_{pid}_{look}_prompt.txt'
            text = split_prompt(prompt.read_text(encoding='utf8'), SPLITS[(bk, pg)][1])
            with prompt.open('w', encoding='utf8', newline='\n') as f:
                f.write(text)
        if split_map:
            prompt = W / f'{bk}_{pid}_{look}_prompt.txt'
            text = automatic_split_prompt(prompt.read_text(encoding='utf8'), split_map)
            with prompt.open('w', encoding='utf8', newline='\n') as f:
                f.write(text)
    run(rd, 'fthorn_prompt', BT / 'add_fthorn_rule_gen.py', f'{pid}', 'W1,W2', '--book', bk, '--apply')
    # read back: both rules present exactly once, every site inside a composite, composites on disk
    for look in ('W1', 'W2'):
        t = (W / f'{bk}_{pid}_{look}_prompt.txt').read_text(encoding='utf8')
        assert t.count('f-family sort (owner ruling') == 1 and t.count('CROSS mark') == 1, (look, 'rules')
        wording = 'volume 2' if is_v2(pg) else 'same volume'
        assert f'{LABEL.get(bk, bk.upper())} ({wording}' in t, (look, 'book wording')
    cov = set()
    for r in ranges:
        lo, hi = map(int, r.split('-')); cov |= set(range(lo, hi + 1))
    site_lines = set()
    for look in ('W1', 'W2'):
        for b in W.glob(f'{bk}_{pid}_ADJ_{look}_CHUNK[0-9]*.md'):
            for m in re.finditer(r'^\s*line(\d{2,3})(?:-line(\d{2,3}))?\s*\|\s*v\d+', b.read_text(encoding='utf8'), re.M):
                site_lines |= set(range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1))
    assert site_lines and site_lines <= cov, ('sites outside the composites', sorted(site_lines - cov))
    n = len(list((W / f'_scratch/{bk}_{pid}/adj').glob('adj_c*_[LR].png')))
    assert n == 2 * len(ranges), ('composites', n, len(ranges))
    print('   OK composites', n, 'chunks', len(briefs))


def w3_prompt(bk, pg, nsites):
    """The W3 prompt is W1's with the look renamed and the scope narrowed to the W3 briefs."""
    pid = stage_page(pg)
    t = (W / f'{bk}_{pid}_W1_prompt.txt').read_text(encoding='utf8')
    m = re.search(r'Settle (\d+) disputed', t)
    for a, b in [(m.group(0), f'Settle {nsites} disputed'),
                 ('This is look W1, independent of any other look: NEVER open any *_ADJ_RESULT_* file or any *_BAND_*_W2* file.',
                  'This is look W3, independent of any other look: NEVER open any *_ADJ_RESULT_* file, any *_BAND_* file, any *.bak* file, or any *_ADJ_W1_* / *_ADJ_W2_* brief.'),
                 ('_ADJ_W1_CHUNK1', '_ADJ_W3_CHUNK1'), ('_ADJ_RESULT_W1_CHUNKn', '_ADJ_RESULT_W3_CHUNKn'),
                 ('ADJUDICATION RESULT W1', 'ADJUDICATION RESULT W3'), (f'{pid} W1 witness look', f'{pid} W3 witness look')]:
        assert t.count(a) == 1, (bk, pg, a, t.count(a))
        t = t.replace(a, b)
    briefs = [int(re.search(r'CHUNK(\d+)', f.name).group(1)) for f in sorted(W.glob(f'{bk}_{pid}_ADJ_W3_CHUNK[0-9]*.md'), key=lambda p: int(re.search(r"CHUNK(\d+)\.md$", str(p))[1]))]
    t = t.replace('\n- Turn 1:', f'\n- This third look covers ONLY the sites in the W3 briefs below (chunks {", ".join(map(str, briefs))}); '
                  'write ONE result file per W3 brief, with the brief\'s own chunk number.\n- Turn 1:', 1)
    o = W / f'{bk}_{pid}_W3_prompt.txt'
    with o.open('x', encoding='utf8', newline='\n') as f:
        f.write(t)
    return o


def default_run(apply):
    def run(rd, name, script, *args, allowed=(0,)):
        cmd = [sys.executable, '-X', 'utf8', str(script), *map(str, args)]
        if not apply:
            print('  RUN', name, *map(str, args)); return ''
        p = _run_hidden(cmd, cwd=R, capture_output=True, text=True, encoding='utf8', errors='replace')
        with (Path(rd) / (name + '.json')).open('x', encoding='utf8', newline='\n') as f:
            json.dump(dict(command=cmd, returncode=p.returncode, stdout=p.stdout, stderr=p.stderr), f, ensure_ascii=False, indent=1)
        print('  ', name, 'rc', p.returncode, p.stdout.strip().splitlines()[-1:] if p.stdout.strip() else '', p.stderr[-200:], flush=True)
        if p.returncode not in allowed:
            raise RuntimeError(f'{name} rc {p.returncode}')
        return p.stdout
    return run


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    bk = sys.argv[1].lower()
    pg = sys.argv[2] if is_v2(sys.argv[2]) else int(sys.argv[2]); apply = '--apply' in sys.argv
    kit = sys.argv[sys.argv.index('--kit') + 1] if '--kit' in sys.argv else 'genesis_kit1'
    print(f'== {bk} {stage_page(pg)}', 'APPLY' if apply else 'DRY RUN')
    try:
        if apply:
            stage(bk, pg, default_run(True), kit=kit)
        else:
            briefs, ranges = ranges_of(bk, pg)
            kit_dir = R / 'research/_prep' / kit / kit_page(stage_page(pg))
            ranges, _ = review_plan(bk, pg, ranges, kit_dir)
            print('  briefs', len(briefs), 'ranges', ranges)
            stage.__wrapped__ = None
            print('  (apply would run: row_lengths, review_composites, prompt_W1, prompt_W2, fthorn_prompt, then the read-back checks)')
    except Exception as e:
        print('   FAILED', e); return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
