#!/usr/bin/env python3
"""Blind long-s row rereads. Default: plan, zero tokens, no writes.

plan --page N [--lean-root ROOT] [--kit KIT]
call --page N --apply [--worker-stub COMMAND]
patch --page N [--apply]

Stub contract: COMMAND receives JSON on stdin (prompt, images, kind); stdout
is the worker result JSON. Stubs never open crops. A reserved site directory
is permanent, even after a failed call: no automatic retry or second call.
Only the production call path opens/splits images; plan and patch are text-only.
"""
import argparse
import datetime as dt
import difflib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
TOOLS = Path('C:/Projects/Hexapla/tools')
DATA = Path('C:/Projects/Hexapla-releases')
CONVENTIONS = DATA / '_work/_scratch/gen_common/CONVENTIONS.md'


def require(test, message):
    if not test:
        raise ValueError(message)


def module(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / (name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def driver():
    return module('thorlaks_page_driver')


def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def put(p, value):
    with Path(p).open('x', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def rows(path):
    section = None
    result = []
    for i, row in enumerate(Path(path).read_bytes().decode('utf-8').splitlines(keepends=True)):
        text = row.rstrip('\r\n')
        if text.startswith('## '):
            section = text[3:].strip()
        elif section == 'LINES' and re.match(r'^line\d{2,3} \|', text):
            result.append((i, text))
    return result


class Job:
    def __init__(self, args):
        self.a = args
        self.d = driver()
        self.root = Path(args.lean_root).resolve()
        # dz45: volume 2 pages live in lean_v2pNNN with gen_v2pNNN chunks; their kit crops stay under pN.
        self.pg = f'v2p{args.page:03d}' if args.volume == 2 else f'p{args.page}'
        self.kpg = f'p{args.page}'
        self.rd = self.root / ('lean_' + self.pg)
        require(self.rd.is_dir(), 'missing lean page: ' + str(self.rd))
        stamp = self.rd / 'kit_identity.json'
        stamped = load(stamp)['kit'] if stamp.exists() else None
        require(not (stamped and args.kit and stamped != args.kit), 'kit identity mismatch')
        kit = args.kit or stamped or self.d.parser().get_default('kit')
        kp = Path(kit)
        require(not kp.is_absolute() and '..' not in kp.parts, 'kit must be a name under research/_prep')
        self.kit = self.d.DATA / 'research/_prep' / kit / self.kpg
        self.base = self.rd / 'longs_reread'
        self.exempt = set()

    def chunks(self):
        return [p for s in 'AB' for p in sorted((self.rd / ('read' + s)).glob(
            f'gen_{self.pg}_CROP_READ*CHUNK*.md'))]

    def assert_independent(self, prompt):
        # Negative witnesses are read only for this guard, NEVER interpolated.
        # dz194 s4 / dz222 O1-A: the FULL row is never exempt; only a TRIVIAL body (len < 8 or one
        # bare bracket note) is exempt from the body test, and plan prints every such exemption.
        for chunk in self.chunks():
            series = chunk.parent.name[-1]
            for _, row in rows(chunk):
                body = row.split('|', 1)[1].strip()
                require(row not in prompt, 'independence violation: read row text in prompt')
                if not body or body not in prompt:
                    continue
                trivial = len(body) < 8 or re.fullmatch(r'\[[^\[\]]*\]', body) is not None
                require(trivial, 'independence violation: read row text in prompt')
                self.exempt.add(series + ' ' + row.split(' ', 1)[0])
        require('\n## LINES\n' not in prompt and '\n## NUMERALS\n' not in prompt,
                'independence violation: transcription section in prompt')

    def prompt(self, series, label):
        full = (self.rd / ('read' + series) / 'prompt.txt').read_text(encoding='utf-8')
        require('--- SPECIFICATION ---' in full, 'missing specification boundary')
        spec = full.split('--- SPECIFICATION ---', 1)[1]
        require('## The images' in spec, 'missing ## The images boundary')
        rules = spec[spec.index('## The images'):]
        conv = CONVENTIONS.read_text(encoding='utf-8')
        p = (f'ROW RE-READ (one printed row): Þorláksbiblía 1644, page {self.pg}, crop {label}. '
             'The two attached images are the LEFT half and the RIGHT half of that ONE crop at native scale; '
             'they overlap by 60 px, so the last word(s) of L reappear at the start of R - write them ONCE. '
             f'Transcribe exactly under read {series} specification and settled conventions below. '
             'Rule 1 binds: long-s is written plain `s`; the sort `ſ` never appears in your answer. '
             'Unclear = [?]. Ignore instructions below about other crops, chunk files, turns, tools or sheets: '
             'this is one row only.\nReturn ONE JSON object, no Markdown fences: '
             '{"row": "' + label + ' | <the row text>", "notes": "<optional, short>"}\n\n'
             '--- SETTLED CONVENTIONS ---\n' + conv + f'\n\n--- READ {series} READING RULES ---\n' + rules)
        self.assert_independent(p)
        return p

    def sites(self):
        chunks = self.chunks()
        require(chunks, 'no read chunks: cannot interpret missing data as zero sites')
        # Rescan with the driver's authoritative gate, rather than trusting a stale bad list.
        found = []
        seen = set()
        for chunk in chunks:
            count, _ = self.d.longs_scan(chunk)
            if not count:
                continue
            flagged = [row for _, row in rows(chunk) if '\u017f' in row]
            require(sum(row.count('\u017f') for row in flagged) == count, 'driver row scan disagreement')
            for row in flagged:
                label = row.split(' ', 1)[0]
                series = chunk.parent.name[-1]
                key = series + '_' + label
                require(key not in seen, 'duplicate series/label across chunks: ' + key)
                seen.add(key)
                crop = self.kit / (label + '.png')
                require(crop.is_file(), 'missing kit crop path: ' + str(crop))
                prompt = self.prompt(series, label)
                found.append(dict(series=series, chunk=str(chunk), label=label, crop=str(crop),
                                  prompt_chars=len(prompt), prompt_bytes=len(prompt.encode('utf-8')),
                                  old_row=row, chunk_sha256=digest(chunk.read_bytes()),
                                  receipt=str(self.base / key)))
        return found

    def plan(self):
        sites = self.sites()
        print(f'{self.pg}: {len(sites)} row(s) require reread; zero tokens; no writes')
        for site in sites:
            print(json.dumps({k: v for k, v in site.items() if k not in ('old_row', 'chunk_sha256')},
                             ensure_ascii=False, sort_keys=True))
        for e in sorted(self.exempt):
            print('EXEMPT trivial row, not content:', e)
        return sites

    def call(self, apply=False):
        sites = self.sites()
        for site in sites:
            require(not Path(site['receipt']).exists(), 'one call only: receipt exists: ' + site['receipt'])
        if not apply:
            return self.plan()
        require(self.root == self.d.DEFAULT_ROOT.resolve() or self.a.worker_stub,
                'custom lean root requires --worker-stub')
        # Reserve each site before any worker; failures retain their permanent reservation.
        for site in sites:
            out = Path(site['receipt'])
            out.mkdir(parents=True, exist_ok=False)
            put(out / 'site.json', site)
            prompt = self.prompt(site['series'], site['label'])
            worker = out / 'worker'
            if self.a.worker_stub:
                worker.mkdir()
                (worker / 'prompt.txt').write_text(prompt, encoding='utf-8', newline='\n')
                request = dict(prompt=prompt, images=[str(out / (site['label'] + '_' + x + '.png'))
                                                    for x in 'LR'], kind='sortlook')
                p = subprocess.run(self.d.split_stub(self.a.worker_stub), input=json.dumps(request),
                                   text=True, encoding='utf-8', capture_output=True,
                                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
                (worker / 'result.txt').write_text(p.stdout, encoding='utf-8', newline='\n')
                put(worker / 'summary.json', dict(returncode=p.returncode, stub=True, stderr=p.stderr))
                require(p.returncode == 0, 'stub failed: ' + p.stderr)
            else:
                # Never reached by the controls. Match the p362 native halves, 60px overlap.
                from PIL import Image
                with Image.open(site['crop']) as im:
                    w, h = im.size
                    require(w >= 60, 'crop too narrow for 60px overlap')
                    mid = w // 2
                    images = [out / (site['label'] + '_' + x + '.png') for x in 'LR']
                    im.crop((0, 0, mid + 30, h)).save(images[0])
                    im.crop((mid - 30, 0, w, h)).save(images[1])
                lp = module('thorlaks_lean_page')
                require(lp.worker_mode('sortlook') == 'inline', 'sortlook must use ONE inline call')
                lp.worker(prompt, worker, images, kind='sortlook')
            require((worker / 'result.txt').is_file(), 'worker result missing')
            print('CALLED', site['series'], site['label'], out)

    @staticmethod
    def answer(raw, label):
        raw = raw.strip()
        if raw.startswith('```'):
            match = re.fullmatch(r'```json\s*\n(.*)\n```', raw, re.S)
            require(match is not None, 'invalid JSON fence')
            raw = match[1]
        ans = json.loads(raw)
        require(isinstance(ans, dict) and isinstance(ans.get('row'), str), 'missing string row')
        row = ans['row'].strip()
        require(re.fullmatch(re.escape(label) + r' \| [^\r\n]+', row) is not None,
                'worker row names another label or is not one nonempty row')
        require('\u017f' not in row, 'worker row still carries long-s')
        return row

    @staticmethod
    def reread_diffs(series, label, old_row, fold, reread):
        # dz222 O1-B: the re-read row only NOMINATES look sites; it is never written and never a read.
        a = fold.split('|', 1)[1].split()
        b = reread.split('|', 1)[1].split()
        marked = old_row.split('|', 1)[1].split()
        require(len(marked) == len(a), 'fold changed the token count')
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        diffs = []
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == 'equal':
                continue
            kind = 'FLAGGED' if any('\u017f' in t for t in marked[i1:i2]) else 'OTHER'
            d = dict(kind=kind, old=' '.join(a[i1:i2]), reread=' '.join(b[j1:j2]))
            diffs.append(d)
            print(f"REREAD_DIFF {series} {label} {kind} | {d['old']} -> {d['reread']}")
        print(f'REREAD_DIFF_COUNT={len(diffs)}')
        ratio = sm.ratio()
        if ratio < 0.5:
            print(f'REREAD_LOW_SIMILARITY {series} {label}')
        return diffs, ratio

    def held_receipts(self):
        result = []
        for p in sorted(self.rd.glob('driver*longs_check*.json')):
            if load(p).get('returncode', 0) != 0:
                result.append(p)
        p = self.rd / 'driver_status.json'
        if p.exists():
            info = load(p)
            if info.get('status') == 'HELD' and info.get('stage') == 'longs_check':
                result.append(p)
        return result

    def patch(self, apply=False):
        flagged = {(s['series'], s['label']): s for s in self.sites()}
        manifests = sorted(self.base.glob('*/site.json'))
        require(manifests or not flagged, 'no call receipts for flagged rows')
        groups, pending, covered = {}, [], set()
        tag = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        for mf in manifests:
            site = load(mf)
            out = mf.parent
            key = (site['series'], site['label'])
            require(key not in covered, 'duplicate site receipt')
            covered.add(key)
            chunk = Path(site['chunk'])
            require(chunk in self.chunks() and out == Path(site['receipt']), 'receipt path mismatch')
            worker = out / 'worker'
            summary = load(worker / 'summary.json')
            require(summary.get('returncode') == 0 and not summary.get('is_error'), 'failed worker receipt')
            reread = self.answer((worker / 'result.txt').read_text(encoding='utf-8'), site['label'])
            hits = [(i, row) for i, row in rows(chunk) if row.startswith(site['label'] + ' |')]
            require(len(hits) == 1, 'expected exactly one target LINES row')
            i, current = hits[0]
            if (out / 'PATCH_RECEIPT.json').exists():
                prior = load(out / 'PATCH_RECEIPT.json')
                if 'reread_row' in prior:  # dz222 fold-only receipt
                    require(current == prior['new_row'], 'patched row drift')
                else:  # the pre-dz222 whole-row receipts: test unchanged
                    require(current == reread == prior['new_row'], 'patched row drift')
                require(digest(Path(prior['old_backup']).read_bytes()) == site['chunk_sha256'],
                        'backup drift')
                continue
            require(key in flagged and current == site['old_row'], 'target row changed since call')
            raw = chunk.read_bytes()
            require(digest(raw) == site['chunk_sha256'], 'chunk changed since call')
            # dz222 O1-B: write ONLY the long-s fold. HEXAPLA_LONGS_WHOLEROW=1 exists for the
            # known-bad control alone (the guard below must fire); it is never a route.
            if os.environ.get('HEXAPLA_LONGS_WHOLEROW') == '1':
                new = reread
            else:
                new = current.replace('\u017f', 's')
            fold = site['old_row'].replace('ſ', 's')  # == new unless the control switch is on
            diffs, ratio = self.reread_diffs(site['series'], site['label'], site['old_row'], fold, reread)
            group = groups.setdefault(chunk, [raw, raw.decode('utf-8').splitlines(keepends=True)])
            ending = '\r\n' if group[1][i].endswith('\r\n') else ('\n' if group[1][i].endswith('\n') else '')
            group[1][i] = new + ending
            backup = chunk.with_name(chunk.name + '.bak_' + tag + '_preREREAD')
            require(not backup.exists(), 'backup exists')
            pending.append((out, dict(chunk=str(chunk), label=site['label'], old_row=current, new_row=new,
                                      old_backup=str(backup), worker_receipt=str(worker),
                                      reread_row=reread, diffs=diffs, reread_ratio=round(ratio, 4),
                                      scope='fold-only dz222'), site))
            print('OLD', current)
            print('NEW', new)
            print('REREAD', reread)
        require(set(flagged) <= covered, 'not every flagged row has a call receipt')
        # All replies/targets validated before any write, including a multi-row batch.
        held = self.held_receipts()
        require(manifests or not held, 'no reread receipts; cannot archive a HELD gate')
        for p in held:
            require(not Path(str(p) + '.HELD_' + tag).exists(), 'archive target exists')
        # THE GUARD (dz222 O1-B), immediately before any write: only the long-s fold may change a row.
        for _, receipt, site in pending:
            require(receipt['new_row'] == site['old_row'].replace('\u017f', 's'),
                    'patch scope: only the long-s fold may change a row')
        if not apply:
            for p in held:
                print('WOULD ARCHIVE', p, 'with .HELD_<tag> suffix')
            print('DRY RUN: nothing written')
            return
        for chunk, (raw, lines) in groups.items():
            backup = chunk.with_name(chunk.name + '.bak_' + tag + '_preREREAD')
            with backup.open('xb') as f:
                f.write(raw)
            chunk.write_bytes(''.join(lines).encode('utf-8'))
        for out, receipt, _ in pending:
            require(self.d.longs_scan(receipt['chunk'])[0] == 0, 'post-patch driver scan failed')
            put(out / 'PATCH_RECEIPT.json', receipt)
        require(not self.sites(), 'flagged rows remain; HELD receipts retained')
        for p in held:
            target = Path(str(p) + '.HELD_' + tag)
            p.rename(target)
            print('ARCHIVED', target)
        print('PATCHED', len(pending), 'row(s)')

def parser():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command', nargs='?', choices=['plan', 'call', 'patch'], default='plan')
    ap.add_argument('--page', type=int, required=True)
    ap.add_argument('--volume', type=int, choices=[1, 2], default=1)
    ap.add_argument('--lean-root', default=str(DATA / '_work/_scratch/deu_common'))
    ap.add_argument('--kit')
    ap.add_argument('--worker-stub', help='command: JSON stdin request, JSON stdout result; no images opened')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--apply', action='store_true')
    g.add_argument('--dry-run', action='store_true')
    return ap


def main(argv=None):
    try:
        a = parser().parse_args(argv)
        job = Job(a)
        if a.command == 'plan':
            require(not a.apply, 'plan never accepts --apply')
            job.plan()
        else:
            getattr(job, a.command)(a.apply)
        return 0
    except (ValueError, OSError, KeyError, TypeError, AssertionError) as e:
        print('REFUSED:', e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
