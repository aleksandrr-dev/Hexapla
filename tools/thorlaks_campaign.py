#!/usr/bin/env python
"""Detached, pausable batch runner over tools/thorlaks_page_driver.py (piece 2 of the local app).
Main's per-page work becomes: read the batch packet, rule, thorlaks_chain.py --apply.

  plan   --batch pages.txt [--max-paid N]       dry: each page's driver plan, the paid stages it needs, the budget verdict
  run    --batch pages.txt --apply [...]        foreground serial loop (what launch starts); PAUSE/STOP honoured between pages
  launch --batch pages.txt --apply [...]        the same loop detached via WMI Win32_Process.Create (survives this shell)
  status [--run RUN_ID]                         live: runner processes COUNTED (never assumed), status.json, per-page rows
  pause / resume / stop                         PAUSE = wait between pages; STOP = finish the current page, collect, exit
  collect --run RUN_ID                          every PACKET page's RULING_PACKET.md -> ONE RULING_BATCH_<id>.md (automatic at the end)

Budget: --max-paid N (default 0) is the number of paid worker calls (readA readB lookW1 lookW2 lookW3)
the whole run may spend. A page whose plan needs more than the remainder is SKIPPED_BUDGET and the loop
continues: no ask, no spend. The paid count is read back from the page's driver_status.json (stages
that actually RAN), never from the plan. Rulings never happen here. Nothing is deleted or overwritten;
every run has its own dir under _work/_scratch/campaign/<run id>/ with status.json, pages.jsonl,
pN.log per page and the batch packet.

  python -X utf8 tools/thorlaks_campaign.py plan --batch backlog.txt
  python -X utf8 tools/thorlaks_campaign.py launch --batch backlog.txt --apply
  python -X utf8 tools/thorlaks_campaign.py status
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

DATA = Path('C:/Projects/Hexapla-releases')
TOOLS = Path('C:/Projects/Hexapla/tools')
DRIVER = TOOLS / 'thorlaks_page_driver.py'
CAMP = DATA / '_work/_scratch/campaign'
PAUSE = CAMP / 'PAUSE'
STOP = CAMP / 'STOP'
PAID = ['readA', 'readB', 'lookW1', 'lookW2', 'lookW3']
sys.path.insert(0, str(TOOLS))


def py(script, *args):
    return [sys.executable, '-X', 'utf8', str(script), *map(str, args)]


def now():
    return dt.datetime.now().isoformat(timespec='seconds')


def save(path, obj):
    tmp = path.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2); f.write('\n')
    os.replace(tmp, path)


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def parse_batch(path):
    import thorlaks_page_driver as drv
    ap = drv.parser(); a = ap.parse_args(['--batch', str(path)])
    return [(x.page, x.book, x.chapter, x.first_verse, x.first_verse_b) for x in drv.parse_batch(path, a, ap)]


def page_args(row, lean_root, kit='genesis_kit1'):
    page, book, ch, fv, fvb = row
    args = ['--book', book, '--page', page, '--lean-root', lean_root]
    for flag, val in (('--chapter', ch), ('--first-verse', fv), ('--first-verse-b', fvb)):
        if val is not None: args += [flag, val]
    if kit != 'genesis_kit1': args += ['--kit', kit]
    return args


def plan_page(row, lean_root, to=None, kit='genesis_kit1'):
    """The driver's own dry run; returns (run stages, paid stages, held reason or None, stdout)."""
    cmd = py(DRIVER, *page_args(row, lean_root, kit), *(['--to', to] if to else []))
    p = subprocess.run(cmd, cwd=DATA, capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8'))
    m = re.search(r'^PLAN p\d+ run=(\S+) paid=(\S+)$', p.stdout, re.M)
    if p.returncode or not m:
        held = [l for l in p.stdout.splitlines() if l.startswith('HELD')]
        return [], [], (held[-1] if held else f'dry run rc {p.returncode}: {(p.stderr or p.stdout)[-300:]}'), p.stdout
    runs = [] if m[1] == '-' else m[1].split(',')
    paid = [] if m[2] == '-' else m[2].split(',')
    return runs, paid, None, p.stdout


def run_dir(run_id, create=False):
    d = CAMP / run_id
    if create:
        d.mkdir(parents=True, exist_ok=False)
    return d


def new_run_id():
    base = dt.datetime.now().strftime('%Y%m%d_%H%M')
    rid = base; n = 1
    while (CAMP / rid).exists():
        rid = f'{base}_{n}'; n += 1
    return rid


def cmd_plan(a):
    rows = parse_batch(a.batch)
    budget = a.max_paid; need_total = 0
    print(f'batch {a.batch}: {len(rows)} page(s); paid budget {a.max_paid}')
    print('page | book | would run | paid | verdict')
    for row in rows:
        runs, paid, held, _ = plan_page(row, a.lean_root, a.to, a.kit)
        if held: verdict = 'HELD at plan: ' + held[:120]
        elif len(paid) > budget: verdict = f'SKIPPED_BUDGET (needs {len(paid)}, {budget} left)'
        else:
            verdict = 'RUN'; budget -= len(paid)
        need_total += len(paid)
        print(f"{row[0]} | {row[1]} | {','.join(runs) or '-'} | {','.join(paid) or '-'} | {verdict}")
    print(f'paid calls needed in all: {need_total}; budget {a.max_paid}; would spend {a.max_paid - budget}')
    return 0


def runner_count():
    """Live count of python processes running this script's run loop. Raises on an unreadable count."""
    ps = ("(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*thorlaks_campaign.py*run*' } | Measure-Object).Count")
    p = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True)
    n = p.stdout.strip()
    if not n.isdigit():
        raise RuntimeError('cannot count campaign runners: ' + p.stdout + p.stderr)  # never a plausible 0
    return int(n)


def wait_if_paused(state, sd):
    paused = False
    while PAUSE.exists():
        if STOP.exists(): return True
        if not paused:
            paused = True; state.update(state='PAUSED', paused_at=now()); save(sd / 'status.json', state)
            print('PAUSED (remove', PAUSE, 'to continue)', flush=True)
        time.sleep(30)
    if paused:
        state.update(state='RUNNING'); state.pop('paused_at', None); save(sd / 'status.json', state)
    return STOP.exists()


def cmd_run(a):
    if not a.apply:
        return cmd_plan(a)
    rows = parse_batch(a.batch)
    rid = a.run or new_run_id()
    sd = run_dir(rid, create=not a.run)
    if not (sd / 'pages.txt').exists():
        shutil.copyfile(a.batch, sd / 'pages.txt')
    state = load(sd / 'status.json') if (sd / 'status.json').exists() else {}
    if state and state.get('kit', 'genesis_kit1') != a.kit:
        raise RuntimeError('campaign kit mismatch; use a new run id')
    if a.kit != 'genesis_kit1': state['kit'] = a.kit
    state.update(run=rid, batch=str(a.batch), lean_root=str(a.lean_root), pages=len(rows), max_paid=a.max_paid,
                 paid_spent=state.get('paid_spent', 0), state='RUNNING', started=state.get('started', now()), pid=os.getpid(),
                 done=state.get('done', 0), packets=state.get('packets', 0), held=state.get('held', 0), skipped=state.get('skipped', 0), current=None)
    save(sd / 'status.json', state)
    rows_out = sd / 'pages.jsonl'
    done_pages = set()
    if rows_out.exists():
        for l in rows_out.read_text(encoding='utf-8').splitlines():
            if l.strip(): done_pages.add(json.loads(l)['page'])
    stopped = False
    for row in rows:
        page, book = row[0], row[1]
        if page in done_pages: continue
        if STOP.exists() or wait_if_paused(state, sd):
            stopped = True; print('STOP file present; finishing', flush=True); break
        state.update(current=page); save(sd / 'status.json', state)
        rec = dict(page=page, book=book, started=now())
        runs, paid, held, plan_out = plan_page(row, a.lean_root, a.to, a.kit)
        remaining = a.max_paid - state['paid_spent']
        if held:
            rec.update(result='HELD', stage='plan', reason=held, paid=0)
            state['held'] += 1
        elif len(paid) > remaining:
            rec.update(result='SKIPPED_BUDGET', needs=paid, remaining=remaining, paid=0)
            state['skipped'] += 1
        else:
            cmd = py(DRIVER, *page_args(row, a.lean_root, a.kit), *(['--to', a.to] if a.to else []), '--apply')
            log = sd / f'p{page}.log'; n = 1
            while log.exists(): log = sd / f'p{page}_{n}.log'; n += 1
            with log.open('w', encoding='utf-8', newline='\n') as f:
                f.write('COMMAND ' + subprocess.list2cmdline(cmd) + '\n'); f.flush()
                p = subprocess.run(cmd, cwd=DATA, stdout=f, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8'))
            sf = Path(a.lean_root) / f'lean_p{page}' / 'driver_status.json'
            st = load(sf) if sf.exists() else {}
            spent = sum(1 for s in PAID if st.get('stages', {}).get(s, {}).get('status') == 'RUN')
            state['paid_spent'] += spent
            rec.update(result=st.get('status', f'rc {p.returncode}'), stage=st.get('stage'), reason=st.get('reason'), rc=p.returncode, paid=spent, log=str(log))
            if rec['result'] == 'PACKET':
                rec['packet'] = str(Path(a.lean_root) / f'lean_p{page}' / 'RULING_PACKET.md'); state['packets'] += 1
            elif rec['result'] == 'HELD':
                state['held'] += 1
        rec['finished'] = now()
        with rows_out.open('a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        state['done'] += 1; state['current'] = None
        save(sd / 'status.json', state)
        print(f"p{page} {book}: {rec['result']} {rec.get('stage') or ''} paid={rec['paid']}", flush=True)
    state.update(state='STOPPED' if stopped else 'DONE', finished=now(), current=None)
    save(sd / 'status.json', state)
    out = collect(sd)
    print('BATCH', state['state'], 'pages', state['done'], 'packets', state['packets'], 'held', state['held'], 'skipped', state['skipped'], 'paid', state['paid_spent'])
    print('RULING BATCH', out)
    return 0


def collect(sd):
    """One ruling packet per batch: a result table, then every PACKET page's RULING_PACKET.md verbatim."""
    rows = [json.loads(l) for l in (sd / 'pages.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()] if (sd / 'pages.jsonl').exists() else []
    out = sd / f'RULING_BATCH_{sd.name}.md'; n = 1
    while out.exists(): out = sd / f'RULING_BATCH_{sd.name}_{n}.md'; n += 1
    body = [f'# RULING BATCH {sd.name} - {len(rows)} page(s), collected {now()}', '', 'page | book | result | stage | paid | reason', '--- | --- | --- | --- | --- | ---']
    for r in rows:
        body.append(f"{r['page']} | {r['book']} | {r['result']} | {r.get('stage') or '-'} | {r.get('paid', 0)} | {(r.get('reason') or '-')[:160]}")
    body += ['', 'Rulings stay with main: rule each packet below, then `thorlaks_chain.py --book <B> --file research/_parts/<part>.md --apply`.', '']
    for r in rows:
        if r.get('result') == 'PACKET' and r.get('packet') and Path(r['packet']).exists():
            body += [f"\n\n# ===== p{r['page']} {r['book']} {r['packet']} =====\n", Path(r['packet']).read_text(encoding='utf-8')]
    with out.open('x', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(body) + '\n')
    return out


def cmd_launch(a):
    if not a.apply:
        return cmd_plan(a)
    rid = new_run_id(); sd = run_dir(rid, create=True)
    shutil.copyfile(a.batch, sd / 'pages.txt')
    log = sd / 'runner.log'
    inner = [sys.executable, '-X', 'utf8', str(Path(__file__).resolve()), 'run', '--batch', str(sd / 'pages.txt'), '--apply', '--max-paid', str(a.max_paid), '--run', rid, '--lean-root', str(a.lean_root)]
    if a.kit != 'genesis_kit1': inner += ['--kit', a.kit]
    if a.to: inner += ['--to', a.to]
    line = 'cmd.exe /c "' + subprocess.list2cmdline(inner) + f' > "{log}" 2>&1"'
    ps = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = '" + line.replace("'", "''") +
          "'; CurrentDirectory = '" + str(DATA) + "' }; Write-Output ($r.ReturnValue.ToString() + ' ' + $r.ProcessId)")
    p = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True)
    m = re.fullmatch(r'(\d+) (\d+)', p.stdout.strip())
    if not m or m[1] != '0':
        print('LAUNCH FAILED', p.stdout, p.stderr); return 1
    save(sd / 'status.json', dict(**({'kit': a.kit} if a.kit != 'genesis_kit1' else {}), run=rid, batch=str(sd / 'pages.txt'), state='LAUNCHED', launched=now(), launcher_pid=int(m[2]), max_paid=a.max_paid, pages=len(parse_batch(a.batch))))
    time.sleep(3)
    n = runner_count()
    print(f'LAUNCHED run {rid} (cmd pid {m[2]}); runners counted now: {n}; log {log}')
    print(f'status: python -X utf8 {Path(__file__).name} status --run {rid}')
    return 0 if n else 1


def cmd_status(a):
    runs = sorted(x for x in CAMP.glob('*') if x.is_dir()) if CAMP.exists() else []
    sd = CAMP / a.run if a.run else (runs[-1] if runs else None)
    try: n = runner_count()
    except RuntimeError as e: print(e); n = -1
    print(f'runners alive: {n}  PAUSE={PAUSE.exists()} STOP={STOP.exists()}  runs on disk: {len(runs)}')
    if not sd or not (sd / 'status.json').exists():
        print('no run dir / status.json', sd); return 0
    st = load(sd / 'status.json')
    print(json.dumps({k: v for k, v in st.items() if k != 'batch'}, ensure_ascii=False))
    if (sd / 'pages.jsonl').exists():
        print('page | book | result | stage | paid | reason')
        for l in (sd / 'pages.jsonl').read_text(encoding='utf-8').splitlines():
            if not l.strip(): continue
            r = json.loads(l)
            print(f"{r['page']} | {r['book']} | {r['result']} | {r.get('stage') or '-'} | {r.get('paid', 0)} | {(r.get('reason') or '-')[:100]}")
    for b in sorted(sd.glob('RULING_BATCH_*.md')): print('batch packet', b, b.stat().st_size, 'bytes')
    if st.get('state') in ('RUNNING', 'LAUNCHED', 'PAUSED') and n == 0: print('WARNING: status says', st['state'], 'but no runner process is alive')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices='plan run launch status pause resume stop collect'.split())
    ap.add_argument('--kit', default='genesis_kit1')
    ap.add_argument('--batch'); ap.add_argument('--apply', action='store_true'); ap.add_argument('--max-paid', type=int, default=0)
    ap.add_argument('--run'); ap.add_argument('--lean-root', default=str(DATA / '_work/_scratch/deu_common')); ap.add_argument('--to')
    a = ap.parse_args()
    CAMP.mkdir(parents=True, exist_ok=True)
    if a.cmd in ('plan', 'run', 'launch') and not a.batch: ap.error('--batch pages.txt required')
    if a.cmd == 'pause': PAUSE.touch(); print('PAUSE created', PAUSE); return 0
    if a.cmd == 'resume':
        if PAUSE.exists(): PAUSE.unlink()
        print('PAUSE removed'); return 0
    if a.cmd == 'stop': STOP.touch(); print('STOP created', STOP, '(the runner finishes its current page, collects, exits; delete it before the next launch)'); return 0
    if a.cmd == 'collect':
        if not a.run: ap.error('--run RUN_ID required')
        print(collect(run_dir(a.run))); return 0
    return {'plan': cmd_plan, 'run': cmd_run, 'launch': cmd_launch, 'status': cmd_status}[a.cmd](a)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.exit(main())
