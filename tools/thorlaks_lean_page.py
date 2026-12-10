# -*- coding: utf-8 -*-
"""Thorlaks page: isolated Read-only Sonnet workers; the parent does every write and gate.

Generalised from Codex's p202/p203 one-off scripts (_work/transcription_p203_20261031/).
Preview by default, --apply to act; refuses to overwrite. Reader rules, A/B independence,
W1/W2/W3 counting and the witness rule are UNCHANGED: only the packaging is leaner.

  prep    --page 204                       notes + reader prompts
  control --page 204 --rows 34,46          blind native row sheet with known-bad p176 line42
  read    --page 204 --series A|B          one worker; chunks kept in the page's receipt dir
  publish --page 204                       chunk gates, then copy chunks to _work
  stitch  --page 204 --chapter 32 --first-verse 33 [--date 2026-11-02]
  brief   --page 204 --chapter 32 [--date ...]
  look    --page 204 --look W1|W2|W3       one worker, exact site coverage enforced
  packet  --page 204                       one text file for the ruling: no worker re-reads
  selftest [--apply]                       the inline worker's controls; --apply adds ONE live ~5k-token call

Receipts: _work/_scratch/deu_common/lean_pNNN/ (prompt, events, summary with mode, images, summed usage, turns).

Worker packaging (s13i, 2026-11-05, owner «Yes, wire it»): the Claude worker is ONE API call by default - every
existing .png the prompt names is attached as a base64 image block in prompt order (`images_in`), the worker has
NO tools (`--tools ""`, stream-json input) and answers with the JSON only. Proven on 8 looks / 6 Judges pages
(receipts _work/_scratch/s13h_eff/): exact coverage 478/478, agreement with the independent look 355/478 vs
353/478 for the Read-tool worker, ~33k billed input a look. HEXAPLA_WORKER_INLINE=0 = the old Read-tool worker
for everything. The Codex backend (HEXAPLA_WORKER=codex:...) is unchanged.
s13k (owner yes, s13j ADDENDUM step 2): the `read` stage is the Read-tool worker by default - a read's spec offers native
lineNN crops the inline worker cannot open, and 17 lane-2 inline reads hedged by construction. HEXAPLA_WORKER_INLINE=1
makes reads inline too; looks and controls stay inline. Selftest arm (e) checks the three env states.
⚠ Receipt arithmetic (census of 291 receipts, s13i): a stream-json worker emits one `assistant` event PER CONTENT
BLOCK, each repeating the whole message's usage. The Read-tool worker made a median of 3 API calls a look (median
77k billed), not 25, and the result event's `usage` IS the cumulative total (equal to the per-message sum in
291/291 receipts). `usage_of` sums per DISTINCT message id; summing events over-counts ~8x (the 518k/624k
figures in docs/TRANSCRIPTION_EFFICIENCY_2026-11-05.md § 2 are that over-count).
"""
import argparse, base64, collections, json, os, re, subprocess, sys, time
from pathlib import Path
from thorlaks_page_ids import V2_BOOKS, kit_page, page_id


def _run_hidden(*a, **k):
    """subprocess.run without a console window on Windows (owner 2026-12-10: flashing cmd windows)."""
    k.setdefault('creationflags', getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return subprocess.run(*a, **k)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = Path("C:/Projects/Hexapla-releases"); W = R / "_work"; BT = W / "batch_tools"
T = Path("C:/Projects/Hexapla/tools")
EXE = "C:/Users/infer/AppData/Roaming/npm/node_modules/@anthropic-ai/claude-code/bin/claude.exe"
SYSTEM = ("You are a faithful historical-print image reader. Read only explicitly authorized image "
          "paths. Never infer unseen text from familiarity, a parallel Bible, or another "
          "transcription. A Read call without an actual image is a failed read. Preserve "
          "uncertainty. Use no other tools. Return only the requested result.")
JSON_OUT = ('Return ONE JSON object, no Markdown fences: {"chunks":[{"filename":"EXACT_BASENAME",'
            '"content":"complete Markdown"},...]}. Expected filenames: %s. ')
SITE = re.compile(r"^\s*(line\d{2,3}(?:-line\d{2,3})?)\s*\|\s*v(\d+)\s*\|\s*A=(.*?)\s*\|\s*B=(.*?)\s*\|\s*VERDICT:", re.M)


def restore_nfc(brief, content):
    """s14w: a look worker echoed a brief address in another Unicode normal form (p305 W1+W2 2026-11-10: brief
    «grǣtur» as U+00E6 U+0304, worker U+01E3) and the per-brief Counter assert HELD the driver with the paid call
    spent (replayed by hand, s14e/look_replay.py). Restore the brief's own bytes for a site row whose text differs from
    a brief row ONLY by NFC; any other difference still fails the assert. HEXAPLA_NO_NFCRESTORE=1 = old behaviour."""
    import unicodedata
    if os.environ.get("HEXAPLA_NO_NFCRESTORE") == "1":
        return content, 0
    rows = {m.group(0).strip() for m in SITE.finditer(brief)}
    by_nfc = {unicodedata.normalize("NFC", r): r for r in rows}
    out, n, last = [], 0, 0
    for m in SITE.finditer(content):
        s = m.group(0).strip()
        good = by_nfc.get(unicodedata.normalize("NFC", s))
        if s not in rows and good is not None:
            i = m.start() + m.group(0).index(s)
            out += [content[last:i], good]; last = i + len(s); n += 1
    return "".join(out) + content[last:], n
LEAN = W / "_scratch/deu_common"
SYSTEM_INLINE = ("You are a faithful historical-print image reader. The page images are ATTACHED to the message; you "
                 "have no tools. Never infer unseen text from familiarity, a parallel Bible, or another transcription. "
                 "Preserve uncertainty. Return only the requested result.")
INLINE_NOTE = ("INLINE RUN: the %d page image(s) the prompt names are ATTACHED to this message in prompt order, each "
               "preceded by a line «--- IMAGE <name> (<path>) ---». You have NO tools: do not try to Read briefs, "
               "composites or crops - the specification and the briefs are in this message and the images are attached. "
               "Native line crops are NOT available in this run: where an attached image does not settle a glyph, answer "
               "ILLEGIBLE (in a read: [?]). Ignore the prompt's turn plan and its Read/Write instructions; answer in ONE "
               "reply with the JSON object only.\n\n")
# s13l (FABLE_RULING_s13k § 7, verbatim): the native SORT LOOK's sheets ARE native scale, so INLINE_NOTE's «native crops
# are NOT available ... answer [?]» would make it hedge by construction (the s13j confound). Used ONLY by kind="sortlook".
SORT_NOTE = ("INLINE RUN (native sheets): the %d sheet(s) the prompt names are ATTACHED to this message in prompt order, each "
             "preceded by a line «--- IMAGE <name> (<path>) ---». These sheets ARE native scale (uncut print rows at reading "
             "zoom); there is nothing further to open and you have NO tools. Answer in ONE reply with the JSON object only.\n\n")


def address_distance(a, b):
    """Levenshtein distance in Unicode code points; no case/Unicode folding."""
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def hedge_only_drift(want, have):
    """dz21 (v2p347 W3, twice on the same site): the worker echoed brief field «[?] setiñ» as «setiñ» - it treats the
    reader's [?] hedge as uncertainty, not as part of the address. That is 4 edits, over the distance-2 cap, so the
    Counter assert HELD the driver with the paid call spent. True iff the two fields differ ONLY by [?] tokens (and
    whitespace) and something is left after removing them. The verdict guard still applies. HEXAPLA_NO_HEDGE_RESTORE=1
    = old behaviour (known-bad control)."""
    if os.environ.get("HEXAPLA_NO_HEDGE_RESTORE") == "1":
        return False
    strip = lambda x: " ".join(x.replace("[?]", " ").split())
    return want != have and bool(strip(want)) and strip(want) == strip(have)


def restore_look_addresses(brief, content, filename):
    """One chunk only: pair equal-size (line, verse) groups in occurrence order.

    Only A/B capture spans change. An ineligible group is left untouched for
    the original Counter assertion. Verdicts and seen evidence are never edited.
    """
    if os.environ.get("HEXAPLA_NO_ADDR_RESTORE") == "1":
        return content, []
    expected, actual = collections.defaultdict(list), collections.defaultdict(list)
    for row in SITE.finditer(brief):
        expected[row.group(1, 2)].append(row)
    for row in SITE.finditer(content):
        actual[row.group(1, 2)].append(row)
    edits, receipts = [], []
    for key, rows in actual.items():
        targets = expected.get(key, [])
        if len(targets) != len(rows):
            continue
        pairs = list(zip(targets, rows))
        if any(address_distance(w.group(field), h.group(field)) > 2
               and not hedge_only_drift(w.group(field), h.group(field))
               for w, h in pairs for field in (3, 4)):
            continue
        if os.environ.get("HEXAPLA_NO_VERDICT_GUARD") != "1":
            ineligible = False
            for want, have in pairs:
                # SITE ends at VERDICT:. Read only this row's following token.
                tail = content[have.end():].split("\n", 1)[0]
                token = re.match(r"[^\S\n]*([^\s|]+)", tail)
                verdict = token.group(1) if token else None
                if verdict not in ("A", "B", "NEITHER", "ILLEGIBLE") or any(
                        want.group(field) != have.group(field) and verdict == side
                        for field, side in ((3, "A"), (4, "B"))):
                    ineligible = True
                    break
            if ineligible:
                continue
        for occurrence, (want, have) in enumerate(pairs, 1):
            row_edits = [(have.start(field), have.end(field), want.group(field))
                         for field in (3, 4) if want.group(field) != have.group(field)]
            if not row_edits:
                continue
            before = have.group(0)
            after = before
            for start, end, replacement in sorted(row_edits, reverse=True):
                after = after[:start - have.start()] + replacement + after[end - have.start():]
            edits.extend(row_edits)
            receipts.append(dict(filename=filename, line=key[0], verse=key[1],
                                 occurrence=occurrence, before=before, after=after))
    for start, end, replacement in sorted(edits, reverse=True):
        content = content[:start] + replacement + content[end:]
    return content, receipts


def hedge_site_flags(page):
    """Read A1's census at invocation time; absent/unreadable census raises."""
    census = (R / "_work/_scratch/s13k/census_hedge.txt").read_text(encoding="utf-8")
    pages = set(re.findall(r"^== ((?:v2)?p\d+) hedged\b", census, re.M))
    return ["--hedge-to-sites"] if str(page) in pages else []


def note_for(kind):
    return SORT_NOTE if kind == "sortlook" else INLINE_NOTE
# a .png path token: optional drive, path chars or one {...} brace group each, not glued to a preceding word/path char
PNG_REF = re.compile(r"(?<![\w./\\-])(?:[A-Za-z]:(?=[/\\]))?(?:[\w.\-<>/\\]|\{[^{}\s]*\})+\.png(?!\w)")
BRACE = re.compile(r"\{([^{}]*)\}")


def expand_braces(s):
    """`a{1..3}_{L,R}.png` -> a1_L, a1_R, a2_L, ... ({a..b} ranges keep a leading zero's width; lists split on commas)."""
    m = BRACE.search(s)
    if not m:
        return [s]
    body = m.group(1)
    r = re.fullmatch(r"(\d+)\.\.(\d+)", body)
    if r:
        width = len(r[1]) if len(r[1]) > 1 and r[1].startswith("0") else 0
        parts = [str(i).zfill(width) for i in range(int(r[1]), int(r[2]) + 1)]
    else:
        parts = body.split(",")
    out = []
    for part in parts:
        out.extend(expand_braces(s[:m.start()] + part + s[m.end():]))
    return out


def image_refs(text):
    """Every .png path the text names -> (files, patterns, missing): EXISTING files in prompt order, braces expanded,
    duplicates dropped; a relative path starts at Hexapla-releases; a path holding `NN` or `<` is a PATTERN, not an image."""
    files, patterns, missing, seen = [], [], [], set()
    for m in PNG_REF.finditer(text):
        tok = m.group(0)
        if "NN" in tok or "<" in tok:
            patterns.append(tok)
            continue
        for s in expand_braces(tok):
            p = Path(s) if re.match(r"[A-Za-z]:[/\\]|[/\\]", s) else R / s
            key = p.as_posix().lower()
            if key in seen:
                continue
            seen.add(key)
            (files if p.is_file() else missing).append(p)
    return files, patterns, missing


def images_in(text):
    return image_refs(text)[0]


def rel(p):
    p = Path(p)
    try:
        return p.resolve().relative_to(R.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def usage_of(events):
    """(result event or None, usage summed over DISTINCT assistant message ids).

    A stream-json worker emits one `assistant` event per CONTENT BLOCK, every event carrying the whole message's
    usage (p250 W1: 26 events, 3 messages); the per-event output_tokens is the message_start snapshot, so output
    comes from the result event, whose `usage` is the cumulative total (== this sum in 291/291 receipts, 2026-11-05).
    A missing result leaves output / num_turns / result_billed_input at -1, never 0."""
    res, per, n_ev = None, {}, 0
    with Path(events).open("rb") as f:
        for raw in f:
            if raw.startswith(b'{"type":"user"') or raw.startswith(b'{"type":"system"'):
                continue  # the image-bearing lines; never usage
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            if e.get("type") == "assistant":
                m = e.get("message") or {}
                n_ev += 1
                per[m.get("id") or f"event{n_ev}"] = m.get("usage") or {}
            elif e.get("type") == "result":
                res = e
    u = dict(messages=len(per), events=n_ev, input=0, cache_read=0, cache_create=0)
    for x in per.values():
        u["input"] += x.get("input_tokens", 0); u["cache_read"] += x.get("cache_read_input_tokens", 0)
        u["cache_create"] += x.get("cache_creation_input_tokens", 0)
    u["billed_input"] = u["input"] + u["cache_read"] + u["cache_create"]
    ru = (res or {}).get("usage") or {}
    u["output"] = ru.get("output_tokens", -1) if res else -1
    u["result_billed_input"] = (ru.get("input_tokens", 0) + ru.get("cache_read_input_tokens", 0)
                                + ru.get("cache_creation_input_tokens", 0)) if res else -1
    u["num_turns"] = (res or {}).get("num_turns", -1)
    return res, u


CODEX = "C:/Users/infer/AppData/Local/OpenAI/Codex/bin/a159911ff70742e9/codex.exe"
CODEX_NOTE = ("\n[BACKEND NOTE] 'Read' an image = open it with your image viewing tool (view_image). Run NO shell "
              "commands, spawn no sub-agents, use no other tool. Your final message is the JSON object only.\n")


def codex_worker(prompt, out, spec):
    """s12y: same contract as the Claude worker, run by Codex (owner 2026-11-05: Codex lower models, not Astra).

    HEXAPLA_WORKER=codex:<model>[:<effort>]. Receipts are the Codex rollout itself (copied into `out`):
    a worker that viewed 0 images, or ran ANY shell/sub-agent call, FAILS - the claim is not trusted.
    """
    _, model, *eff = spec.split(":")
    eff = eff[0] if eff else "medium"
    assert model != "gpt-6-astra", "owner 2026-11-05: not Astra"
    cmd = [CODEX, "exec", "-m", model, "-c", f'model_reasoning_effort="{eff}"', "--ignore-user-config",
           "--sandbox", "read-only", "--skip-git-repo-check", "--json", "-C", str(R), "-o", str(out / "result.txt"), "-"]
    t0 = time.monotonic()
    with (out / "events.jsonl").open("wb") as so, (out / "stderr.log").open("wb") as se:
        p = _run_hidden(cmd, input=(SYSTEM + CODEX_NOTE + "\n" + prompt).encode("utf-8"), stdout=so, stderr=se, cwd=R)
    tid, usage = None, None
    for line in (out / "events.jsonl").open(encoding="utf-8"):
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        tid = e.get("thread_id", tid)
        usage = e.get("usage", usage)
    # Codex code mode loads images through an `exec` JS tool whose OUTPUT carries input_image items:
    # count the images actually delivered, and refuse any call that touches a shell or a non-image file.
    calls, views, bad = collections.Counter(), 0, []
    roll = list((Path.home() / ".codex/sessions").rglob(f"rollout-*{tid}.jsonl")) if tid else []
    if len(roll) == 1:
        (out / "rollout.jsonl").write_bytes(roll[0].read_bytes())
        for line in roll[0].open(encoding="utf-8"):
            try:
                pl = json.loads(line).get("payload", {})
            except json.JSONDecodeError:
                continue
            t = pl.get("type")
            if t in ("function_call", "custom_tool_call", "local_shell_call"):
                calls[pl.get("name") or t] += 1
                body = str(pl.get("input") or pl.get("arguments") or "") + (str(pl.get("action")) if t == "local_shell_call" else "")
                if t == "local_shell_call" or re.search(r"shell|exec_command|child_process|spawn|readFile|\.(md|txt|json|py)\b", body):
                    bad.append(body[:120])
            elif t in ("function_call_output", "custom_tool_call_output") and isinstance(pl.get("output"), list):
                views += sum(1 for x in pl["output"] if isinstance(x, dict) and x.get("type") == "input_image")
    s = {"backend": spec, "returncode": p.returncode, "seconds": round(time.monotonic() - t0, 1), "usage": usage,
         "thread": tid, "rollouts_found": len(roll), "tool_calls": dict(calls), "image_views": views, "refused_calls": bad}
    (out / "summary.json").write_text(json.dumps(s, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(s))
    res = (out / "result.txt").read_text(encoding="utf-8") if (out / "result.txt").exists() else ""
    if p.returncode or not res.strip() or len(roll) != 1 or views == 0 or bad:
        sys.exit(f"CODEX WORKER FAILED (rc {p.returncode}, rollouts {len(roll)}, views {views}, other tools {bad}), see {out}")
    return res


def worker_mode(kind="look"):
    """s13k (owner yes, s13j ADDENDUM step 2): a READ needs the native lineNN crops its spec offers, which the inline
    worker cannot open (INLINE_NOTE; 17 lane-2 inline reads hedged by construction), so kind="read" is readtool unless
    HEXAPLA_WORKER_INLINE=1 is explicit. Looks / controls (every image they need is attached) stay inline unless =0."""
    spec = os.environ.get("HEXAPLA_WORKER", "claude")
    if spec.startswith("codex:"):
        return spec
    env = os.environ.get("HEXAPLA_WORKER_INLINE")
    if kind == "read":
        return "inline" if env == "1" else "readtool"
    return "readtool" if env == "0" else "inline"


def worker(prompt, out, images=(), kind="look"):
    """Run one worker. A non-zero exit, an error result or a missing result is a failure.

    inline (default for looks/controls): the prompt and every image in `images` (base64 png blocks, prompt order) go as
    ONE stream-json user message to a worker with NO tools: one API call. A prompt naming no existing image is refused
    BEFORE the receipt dir exists. readtool (default for kind="read"; HEXAPLA_WORKER_INLINE=0 for everything): the
    Read-tool worker, which can open the native crops a read's spec offers.
    """
    mode = worker_mode(kind)
    images = [Path(p) for p in images]
    if mode == "inline":
        assert images, "INLINE worker: the prompt names no existing image - refused, no receipt written"
        assert all(p.is_file() for p in images), [str(p) for p in images if not p.is_file()]
    assert not out.exists(), f"refuse overwrite {out}"
    out.mkdir(parents=True)
    (out / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
    if mode.startswith("codex:"):
        return codex_worker(prompt, out, mode)
    if mode == "inline":
        content = [{"type": "text", "text": note_for(kind) % len(images) + prompt}]
        for p in images:
            content.append({"type": "text", "text": f"--- IMAGE {p.name} ({rel(p)}) ---"})
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                        "data": base64.b64encode(p.read_bytes()).decode("ascii")}})
        stdin = (json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n").encode("utf-8")
        cmd = [EXE, "--safe-mode", "--disable-slash-commands", "--strict-mcp-config",
               "--no-session-persistence", "--tools", "",
               "--permission-mode", "dontAsk", "--model", "claude-sonnet-5-5", "--effort", "medium",
               "--system-prompt", SYSTEM_INLINE, "--input-format", "stream-json",
               "--output-format", "stream-json", "--verbose", "-p"]
    else:
        stdin = prompt.encode("utf-8")
        cmd = [EXE, "--safe-mode", "--disable-slash-commands", "--strict-mcp-config",
               "--no-session-persistence", "--tools", "Read", "--allowedTools", "Read",
               "--permission-mode", "dontAsk", "--model", "claude-sonnet-5-5", "--effort", "medium",
               "--system-prompt", SYSTEM, "--output-format", "stream-json", "--verbose", "-p"]
    t0 = time.monotonic()
    with (out / "events.jsonl").open("wb") as so, (out / "stderr.log").open("wb") as se:
        p = _run_hidden(cmd, input=stdin, stdout=so, stderr=se, cwd=R)
    res, usage = usage_of(out / "events.jsonl")
    s = {"mode": mode, "images": [rel(x) for x in images] if mode == "inline" else [], "usage": usage,
         "seconds": round(time.monotonic() - t0, 1), "returncode": p.returncode}
    if res:
        s.update({k: res.get(k) for k in ["is_error", "num_turns", "total_cost_usd"]})
        (out / "result.txt").write_text(res.get("result", ""), encoding="utf-8", newline="\n")
    (out / "summary.json").write_text(json.dumps(s, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(s))
    if p.returncode or not res or res.get("is_error"):
        sys.exit(f"WORKER FAILED, see {out}")
    return res["result"]


def selftest(live):
    """Controls for the inline worker, each printed PASS/FAIL. (a) usage_of on the newest Read-tool W receipt: distinct
    messages < events and the per-message sum == the result event's cumulative usage (the handoff's «summed > 5x the
    result» arm rested on the per-event over-count and is replaced by this equality, see the module docstring);
    (b) images_in on an adj brace pattern + two lineNN patterns = k*2 files in order, patterns excluded; (c) an
    image-less inline worker is refused before any receipt dir exists; (d) --apply only: ONE live call on a drawn
    360x80 «line07 Drottenn sagde» sheet, expecting 1 message and «Drottenn» in the reply (~5k tokens)."""
    ok = True

    def arm(name, passed, detail):
        nonlocal ok
        ok = ok and bool(passed)
        print("PASS" if passed else "FAIL", name, "-", detail, flush=True)

    found = None
    for ev in sorted(LEAN.glob("lean_p*/W?/events.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
        res, u = usage_of(ev)
        if res and u["events"] >= 10:
            found = (ev, u)
            break
    if found:
        ev, u = found
        arm("a usage_of", 1 <= u["messages"] < u["events"] and u["billed_input"] == u["result_billed_input"] > 0,
            f"{ev.parent.parent.name}/{ev.parent.name}: {u['events']} events = {u['messages']} messages; billed "
            f"{u['billed_input']:,} per message == result {u['result_billed_input']:,}; output {u['output']:,}")
    else:
        arm("a usage_of", False, "no W receipt with >= 10 assistant events under " + str(LEAN))
    adj = k = None
    for d in sorted(W.glob("_scratch/*_p*/adj")):
        ks = [int(re.search(r"c(\d+)", p.name)[1]) for p in d.glob("adj_c*_[LR].png")]
        if ks and len(ks) == 2 * max(ks):
            adj, k = d, max(ks)
            break
    if adj:
        text = (f"Read all composites: {adj.as_posix()}/adj_c{{1..{k}}}_{{L,R}}.png then at most 6 of "
                f"({(R / 'research/_prep/genesis_kit1').as_posix()}/pNN/lineNN.png) or research/_prep/<kit>/pNN/lineNN.png.")
        files, patterns, missing = image_refs(text)
        want = [f"adj_c{i}_{s}.png" for i in range(1, k + 1) for s in "LR"]
        arm("b images_in", [f.name for f in files] == want and len(patterns) == 2 and not missing,
            f"{rel(adj)}: {len(files)} files = {k}*2 in order, {len(patterns)} pattern(s) excluded, {len(missing)} missing")
    else:
        arm("b images_in", False, "no complete adj dir under _work/_scratch/*_p*/adj")
    saved = {key: os.environ.get(key) for key in ("HEXAPLA_WORKER", "HEXAPLA_WORKER_INLINE")}
    os.environ.pop("HEXAPLA_WORKER", None); os.environ["HEXAPLA_WORKER_INLINE"] = "1"
    tmp = LEAN / "lean_selftest" / time.strftime("c_%Y%m%d_%H%M%S")
    try:
        raised = False
        try:
            worker("x", tmp, [])
        except AssertionError as ex:
            raised = "no existing image" in str(ex)
        arm("c refuse imageless", raised and not tmp.exists(), f"refused {raised}, receipt dir left {tmp.exists()}")
        # (e) s13k: reads default to readtool, looks to inline; =1 / =0 force both (known-bad: the pre-s13k code gives read=inline unset)
        got = {}
        for env in (None, "1", "0"):
            if env is None:
                os.environ.pop("HEXAPLA_WORKER_INLINE", None)
            else:
                os.environ["HEXAPLA_WORKER_INLINE"] = env
            got[env] = (worker_mode("read"), worker_mode("look"), worker_mode())
        os.environ["HEXAPLA_WORKER_INLINE"] = "1"
        want = {None: ("readtool", "inline", "inline"), "1": ("inline", "inline", "inline"), "0": ("readtool", "readtool", "readtool")}
        arm("e mode per kind", got == want, f"(read, look, default) unset {got[None]} / =1 {got['1']} / =0 {got['0']}")
        # (f) dz21: a dropped [?] hedge in an echoed address is restored; HEXAPLA_NO_HEDGE_RESTORE=1 leaves it (known-bad).
        brief = "    line46-line49 | v20 | A=ß setiū | B=[?] setiñ | VERDICT: | conf:\n"
        cont = "    line46-line49 | v20 | A=ß setiū | B=setiñ | VERDICT: ILLEGIBLE | conf: low\n  seen: x\n"
        fixed, rec = restore_look_addresses(brief, cont, "t.md")
        os.environ["HEXAPLA_NO_HEDGE_RESTORE"] = "1"
        try:
            _, rec_off = restore_look_addresses(brief, cont, "t.md")
        finally:
            os.environ.pop("HEXAPLA_NO_HEDGE_RESTORE", None)
        same = collections.Counter(SITE.findall(fixed)) == collections.Counter(SITE.findall(brief))
        bad = "    line46-line49 | v20 | A=ß setiū | B=setiu | VERDICT: ILLEGIBLE | conf: low\n  seen: x\n"
        _, rec_bad = restore_look_addresses(brief, bad, "t.md")
        arm("f hedge restore", same and len(rec) == 1 and not rec_off and not rec_bad,
            f"restored {len(rec)} (want 1), control arm {len(rec_off)} (want 0), real text change {len(rec_bad)} (want 0)")
        if live:
            from PIL import Image, ImageDraw, ImageFont
            sheets = LEAN / "lean_selftest"
            sheets.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d_%H%M%S")
            png = sheets / f"sheet_{stamp}.png"
            im = Image.new("RGB", (360, 80), "white")
            try:
                font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 28)
            except OSError:
                font = ImageFont.load_default()
            ImageDraw.Draw(im).text((10, 22), "line07 Drottenn sagde", fill="black", font=font)
            im.save(png)
            out = sheets / f"live_{stamp}"
            prompt = ('Transcribe the attached image exactly, letter for letter. Reply with ONE JSON object '
                      '{"text": "<the words on the image>"} and nothing else.')
            try:
                reply = worker(prompt, out, [png])
                u = json.loads((out / "summary.json").read_text(encoding="utf-8"))["usage"]
                arm("d live one call", u["messages"] == 1 and "Drottenn" in reply,
                    f"messages {u['messages']} (events {u['events']}), billed {u['billed_input']:,} in + {u['output']} out, "
                    f"reply {reply.strip()[:80]!r}, receipt {rel(out)}")
            except SystemExit as ex:
                arm("d live one call", False, str(ex))
    finally:
        for key, val in saved.items():
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val
    print("SELFTEST", "OK" if ok else "FAIL")
    return 0 if ok else 1


GUILLEMET_SPAN = re.compile(r"«([^»\\\n]{0,80})»")


def repair_guillemet_quotes(text):
    """t27 (2026-11-23, p424 W1 failed twice at the same site): a worker quoting a printed glyph wrote
    seen: «v" komeñ» with a bare double quote inside a JSON string. Inside a «...» seen-span (no backslash,
    so it never crosses an escaped newline; <= 80 chars) a quote is never JSON structure, so escape it there
    and ONLY there. Spans that look structural (`","` or `":"`) are left alone. Returns (text, n_fixed).
    HEXAPLA_NO_JSONFIX=1 disables it (control arm)."""
    n = 0

    def fix(m):
        nonlocal n
        body = m.group(1)
        if '"' not in body or '","' in body or '":"' in body:
            return m.group(0)
        n += body.count('"')
        return "«" + body.replace('"', '\\"') + "»"
    return GUILLEMET_SPAN.sub(fix, text), n


def chunks_of(text, expected):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    try:
        got = json.loads(text)["chunks"]
    except json.JSONDecodeError:
        if os.environ.get("HEXAPLA_NO_JSONFIX"):
            raise
        fixed, n = repair_guillemet_quotes(text)
        if not n:
            raise
        got = json.loads(fixed)["chunks"]  # still malformed -> raises, never a guess
        print(f"JSON-REPAIR escaped {n} bare quote(s) inside «» seen-spans (t27 rule; HEXAPLA_NO_JSONFIX=1 disables)", flush=True)
    names = {c["filename"] for c in got}
    assert names == set(expected), (sorted(names), sorted(expected))
    assert all(c["content"].strip() for c in got), "empty chunk"
    return sorted(got, key=lambda c: c["filename"])


def run(rd, name, script, *args, allowed=(0,), apply=True):
    cmd = [sys.executable, "-X", "utf8", str(script), *map(str, args)]
    if not apply:
        print("RUN", *cmd)
        return ""
    p = _run_hidden(cmd, cwd=R, capture_output=True, text=True, encoding="utf-8", errors="replace")
    rd.mkdir(parents=True, exist_ok=True)
    (rd / f"{name}.json").write_text(json.dumps(dict(command=cmd, returncode=p.returncode, stdout=p.stdout, stderr=p.stderr),
                                                ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(name, "rc", p.returncode, flush=True)
    if p.returncode not in allowed:
        sys.exit(f"GATE {name} rc {p.returncode}\n{p.stdout[-1500:]}\n{p.stderr[-500:]}")
    return p.stdout


def book_identity(value):
    """Stable compact numbered prefix; canonical spaced witness name.

    Single-word books retain their historical filenames. Accept the common
    numbered aliases at the CLI boundary, never by renaming existing files.
    """
    raw = value.strip()
    m = re.fullmatch(r"([1-3])[ _-]*(samuel|kings|chronicles|corinthians|thessalonians|timothy|peter|john|maccabees)", raw, re.I)
    if m:
        return m[1] + m[2].lower(), m[1] + " " + m[2].capitalize()
    if not re.fullmatch(r"[A-Za-z]+", raw):
        raise ValueError("unsupported/ambiguous book name: " + value)
    if raw.lower() == "songofsolomon":  # dz128: witness SLUG key has spaces (thorlaks_witness_diff.py:36; cand_stage witness_book)
        return "songofsolomon", "Song of Solomon"
    return raw.lower(), raw.capitalize()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices="prep control read publish stitch brief look packet selftest".split())
    ap.add_argument("--volume", type=int, choices=(1, 2), default=1)
    ap.add_argument("--page", type=int); ap.add_argument("--series", choices="AB")
    ap.add_argument("--look", choices=["W1", "W2", "W3"]); ap.add_argument("--rows", default="")
    ap.add_argument("--chapter", type=int); ap.add_argument("--first-verse", type=int)
    # s12l: read B's own first numeral when the reads disagree only on whether line01 carries it
    # (p210: B «6 [AÞ]» at line01, A an ornate initial there and 7 at line03 - both open v6).
    ap.add_argument("--first-verse-b", type=int, default=None)
    ap.add_argument("--date", default="2026-11-02"); ap.add_argument("--kit", default="genesis_kit1")
    ap.add_argument("--book", default="deuteronomy"); ap.add_argument("--apply", action="store_true")
    ap.add_argument("--psalms-l2", action="store_true", help="collect gutter evidence on this W1 or W2 look")
    a = ap.parse_args()
    if a.stage == "selftest":
        sys.exit(selftest(a.apply))
    assert a.page, "--page is required for every stage but selftest"
    pg, go = page_id(a.page, a.volume), a.apply
    if a.volume == 2:
        if not 1 <= a.page <= 999:
            ap.error("volume 2 page must be between 1 and 999")
        bk = re.sub(r"[ _-]", "", a.book).lower()
        if bk not in V2_BOOKS:
            ap.error("unknown volume 2 book")
        witness_book = "Wisdom" if bk == "wisdomofsolomon" else V2_BOOKS[bk]
    else:
        bk, witness_book = book_identity(a.book)
    if a.psalms_l2 and (bk != "psalms" or a.stage != "look" or a.look not in ("W1", "W2")):
        ap.error("--psalms-l2 requires a Psalms W1 or W2 look")
    rd = W / "_scratch/deu_common" / f"lean_{pg}"
    kit = R / "research/_prep" / a.kit / kit_page(pg)
    conv = (W / "_scratch/gen_common/CONVENTIONS.md").read_text(encoding="utf-8")
    prefix = f"{bk}_{pg}"
    ra, rb = W / f"{prefix}_readA_{a.date}.md", W / f"{prefix}_readB_{a.date}.md"

    kit_flags = ["--kit", a.kit] if a.kit != "genesis_kit1" else []
    suffix = "" if a.kit == "genesis_kit1" else "_" + a.kit
    if a.stage == "prep":
        flag = ["--apply"] if go else []
        run(rd, "notes", BT / "gen_notes_gen.py", f"{a.page}-{a.page}", *(["--volume", "2"] if a.volume == 2 else []), *kit_flags, *flag, apply=go)
        # s16t: Chronicles readers name their own book (K93 V2); every other book keeps the historical
        # «book Deuteronomy» prompt text byte-for-byte (the generator's default).
        book_flag = ["--book", bk] if bk in ("1chronicles", "2chronicles", "ezra", "nehemiah", "esther", "job", "psalms", "proverbs", "ecclesiastes", "songofsolomon") else []  # t30: + Ezra; t36: + Nehemiah; t42: + Esther..Song
        if a.volume == 2:
            book_flag = ["--book", bk, "--book-label", V2_BOOKS[bk]]
        run(rd, "readers", BT / "deu_reader_gen.py", pg, *book_flag, *kit_flags, *flag, apply=go)
    elif a.stage == "control":
        sys.path[:0] = [str(T), str(BT)]
        import random, fitz, prep_chunk as pc
        from PIL import Image, ImageDraw
        from dropped_row_humps import rects_of, PREP
        if a.volume == 2:
            ap.error("the blind page control is calibrated for volume 1")
        cases = [(176, 42)] + [(a.page, int(x)) for x in a.rows.split(",")]
        random.Random(a.page).shuffle(cases)
        labels = "ABCDEF"[:len(cases)]
        out = rd / "control_sheets"
        print("CREATE", out, cases)
        if not go:
            return
        assert not out.exists(); out.mkdir(parents=True)
        key = []
        for lab, (idx, i) in zip(labels, cases):
            page, _, lines = rects_of(a.kit, 1, idx)
            n = sum(bool(re.fullmatch(r"line\d{2,3}\.png", path.name)) for path in (PREP / a.kit / f"p{idx}").glob("line*.png"))
            assert n == len(lines), (idx, n, len(lines))  # a crop/rect mismatch voids the sheet
            clip = fitz.Rect(lines[i].x0, lines[i].y0 - 2, min(lines[i].x1, lines[i].x0 + 800 / pc.READ_ZOOM), lines[i + 1].y1 + 2)
            pm = page.get_pixmap(matrix=fitz.Matrix(pc.READ_ZOOM, pc.READ_ZOOM), clip=clip, colorspace=fitz.csGRAY)
            ims = [("UNCUT SOURCE", Image.frombytes("L", (pm.width, pm.height), pm.samples).convert("RGB"))]
            for sfx, j in [("CROP X", i), ("CROP Y", i + 1)]:
                im = Image.open(PREP / a.kit / f"p{idx}" / f"line{j:02d}.png").convert("RGB")
                ims.append((sfx, im.crop((0, 0, min(800, im.width), im.height))))
            sh = Image.new("RGB", (max(m.width for _, m in ims), sum(m.height + 25 for _, m in ims) + 25), "white")
            d = ImageDraw.Draw(sh); d.text((4, 4), "CASE " + lab, fill="red"); y = 25
            for nm, m in ims:
                d.text((4, y + 4), nm, fill="red"); sh.paste(m, (0, y + 25)); y += m.height + 25
            sh.save(out / f"case_{lab}.png"); key.append(f"{lab}: p{idx} line{i:02d}/line{i + 1:02d}")
        (rd / "CONTROL_KEY.txt").write_text("\n".join(key) + "\n", encoding="utf-8", newline="\n")
        prompt = ("Read ONLY these native-scale sheets in ONE batch: " + ", ".join((out / f"case_{x}.png").as_posix() for x in labels) +
                  "\nEach CASE shows an UNCUT SOURCE strip, then two saved crops X and Y. One case is a known-bad control, unidentified. For EACH CASE list "
                  "the rows in UNCUT SOURCE in order with opening/ending words, then say whether every source row appears whole in X or Y. "
                  "Say LOST and name the row if any row or part of a row is missing from both. End with one line per case: CASE <x>: LOST or COMPLETE.")
        print(worker(prompt, rd / "control_look", images_in(prompt)))
    elif a.stage == "read":
        spec = (BT / f"reader_deu_{a.series}_{pg}{suffix}.md").read_text(encoding="utf-8")
        n = sorted(int(x) for x in set(re.findall(r"\bchunk(\d+)=line\d{2,3}\b", spec)))
        assert n and n == list(range(1, len(n) + 1)), f"spec chunk list is not 1..N: {n}"
        names = [f"gen_{pg}_CROP_READ{'B' if a.series == 'B' else ''}_CHUNK{i}.md" for i in n]
        prompt = ("Isolated read-only transcription worker. Paths are relative to C:/Projects/Hexapla-releases/ unless absolute. "
                  "Do not write files or run gates. Do not Read the prompt or conventions: they are in full below. Read ALL listed page images in one batch, "
                  "then optionally <=6 unclear native crops in one batch; never re-open an image. Open no other read, merged text, witness, ruling or adjacent page.\n"
                  + JSON_OUT % json.dumps(names) + "Preserve all schema sections including LINES, NUMERALS, HN, INITIALS, NOTES.\n--- SPECIFICATION ---\n"
                  + spec + "\n--- SETTLED CONVENTIONS ---\n" + conv)
        imgs = images_in(spec)  # the spec lists the page's composites literally; lineNN crops are a pattern, not attached
        out = rd / f"read{a.series}"
        print("WORKER", out, "prompt chars", len(prompt), "chunks", len(names), "images", len(imgs), "mode", worker_mode("read"))
        if not go:
            return
        for c in chunks_of(worker(prompt, out, imgs, kind="read"), names):
            with (out / c["filename"]).open("x", encoding="utf-8", newline="\n") as f:
                f.write(c["content"])
    elif a.stage == "publish":
        legacy = os.environ.get("HEXAPLA_NO_PUBSAME") == "1"
        series = "AB" if legacy or not a.series else a.series
        plan = [f for s in series for f in sorted((rd / f"read{s}").glob("gen_*CHUNK*.md"))]
        if a.volume == 2:
            prefix = f"gen_{pg}_"
            for f in plan:
                if not f.name.startswith(prefix):
                    print("SKIP: wrong page qualifier", f)
            plan = [f for f in plan if f.name.startswith(prefix)]
        assert plan or not go, "no chunks"
        for f in plan:
            run(rd, "chunk_" + f.stem, T / "thorlaks_chunk_check.py", "--file", f, "--kit-dir", kit, apply=go)
        if legacy:
            for f in plan:
                print("CREATE", W / f.name)
                if go:
                    with (W / f.name).open("xb") as o:
                        o.write(f.read_bytes())
        else:
            targets = []
            for f in plan:
                target = W / f.name
                content = f.read_bytes()
                state = "CREATE" if not target.exists() else ("SAME" if target.read_bytes() == content else "DIFFERS")
                targets.append((target, content, state))
            for target, _, state in targets:
                print(state, target)
            if any(state == "DIFFERS" for _, _, state in targets):
                sys.exit("REFUSE: publish targets differ; nothing written")
            if go:
                for target, content, state in targets:
                    if state == "CREATE":
                        with target.open("xb") as o:
                            o.write(content)
    elif a.stage == "stitch":
        for s in "AB":
            run(rd, "whole_" + s, T / "thorlaks_chunk_check.py", "--read", "--book", "gen", "--page", pg, "--series", s, apply=go)
        run(rd, "numeral_seam", T / "thorlaks_numeral_seam_screen.py", "--book", "gen", "--page", pg, *(["--psalms"] if bk == "psalms" else []), apply=go)
        run(rd, "sort", BT / "read_sort_profile_gate.py", f"_work/gen_{pg}_CROP_READ_CHUNK*.md", f"_work/gen_{pg}_CROP_READB_CHUNK*.md", *hedge_site_flags(pg), apply=go)
        for s, tgt in [("A", ra), ("B", rb)]:
            fv = a.first_verse_b if s == "B" and a.first_verse_b is not None else a.first_verse
            run(rd, "stitch_" + s, T / "thorlaks_crop_read_stitch.py", "--book", "gen", "--page", pg, "--kit", a.kit, "--chapter", a.chapter,
                "--first-verse", fv, "--series", s,
                *(["--coordinate-book", bk] if bk in ("1chronicles", "2chronicles", "habakkuk") else []),  # s16t: KJV coordinates
                *(["--psalms"] if bk == "psalms" else []), "--out", tgt, apply=go)
            run(rd, "stitched_check_" + s, T / "thorlaks_read_check.py", "--file", tgt, "--page", pg, apply=go)
    elif a.stage == "brief":
        for s, x, y in [("A", ra, rb), ("B", rb, ra)]:
            run(rd, "repeat_" + s, BT / "cand_repeat_screen.py", x, y, allowed=(0, 1), apply=go)
        run(rd, "duplicates", BT / "dup_screen_f4.py", ra, rb, allowed=(0, 1), apply=go)
        run(rd, "brief", T / "thorlaks_adjudicate_brief.py", "--a", ra, "--b", rb, "--book", witness_book, "--page", pg, "--chapter", a.chapter, "--kit", a.kit,
            "--out-prefix", W / f"{prefix}_ADJ_CHUNK", apply=go)
        run(rd, "witness_briefs", BT / "witness_look_briefs.py", witness_book, pg if a.volume == 2 else a.page, "W1,W2", "--file-book", bk, *(["--apply"] if go else []), apply=go)
    elif a.stage == "look":
        briefs = sorted(W.glob(f"{prefix}_ADJ_{a.look}_CHUNK[0-9]*.md"), key=lambda p: int(re.search(r"CHUNK(\d+)\.md$", str(p))[1]))
        assert briefs or not go, "no briefs"
        # s12m: name each result by ITS brief's chunk number - a W3 round has briefs only for the chunks
        # with a split (e.g. CHUNK2 + CHUNK4); numbering 1..N would file chunk 4's verdicts as CHUNK2.
        names = [f"{prefix}_ADJ_RESULT_{a.look}_" + re.search(r"(CHUNK\d)\.md$", b.name).group(1) + ".md" for b in briefs]
        spec_file = W / f"{prefix}_{a.look}_prompt.txt"
        assert spec_file.exists() or not go, f"missing {spec_file}"
        spec = spec_file.read_text(encoding="utf-8") if spec_file.exists() else ""
        # s13f: 1samuel p271-p277 W1/W2/W3 prompts were hand-built without the verse-end cross line (MISMATCH_TRIAGE
        # finding 3); every book since Numbers carries it (mk_wprompt_b6.py). Refuse a prompt that lost it.
        if go and (a.volume == 2 or bk in ("numbers", "deuteronomy", "joshua", "judges", "ruth", "1samuel", "2samuel", "1kings", "2kings",
                         "1chronicles", "2chronicles", "ezra", "nehemiah", "esther", "job", "psalms", "proverbs", "ecclesiastes", "songofsolomon")) \
                and "small CROSS mark" not in spec and not os.environ.get("HEXAPLA_NO_CROSSLINE"):
            sys.exit(f"REFUSE: {prefix}_{a.look}_prompt.txt lacks the verse-end CROSS line (regenerate with mk_wprompt_b6.py)")
        prompt = ("You are ONE independent image reviewer. The prompt and briefs are complete below; do not Read them. Open only the named page images, never another result, read or witness. "
                  "Paths start at C:/Projects/Hexapla-releases/. Read all composites in ONE batch, then at most one batch of <=6 unclear native crops. Do not write files.\n"
                  + JSON_OUT % json.dumps(names) + "Use every result heading and a seen: line for EVERY site. Copy each address EXACTLY. If unclear keep ILLEGIBLE.\n--- SPECIFICATION ---\n" + spec
                  + "".join(f"\n--- BRIEF {b.name} ---\n" + b.read_text(encoding="utf-8") for b in briefs))
        imgs = images_in(spec)  # the W prompt names the adj composites (brace pattern); briefs name only lineNN patterns
        if a.psalms_l2:
            from thorlaks_psalms import load_page, page_stream
            from thorlaks_psalms_l2 import prompt_contract
            geometry, reads = load_page(R, a.page, kit=a.kit)
            _, forced, _, _, _ = page_stream(a.page, geometry, reads)
            prompt += prompt_contract(a.page, forced, imgs)
        out = rd / a.look
        print("WORKER", out, "briefs", len(briefs), "prompt chars", len(prompt), "images", len(imgs), "mode", worker_mode(),
              "note", repr(note_for("look")[:120]))
        if not go:
            return
        got = chunks_of(worker(prompt, out, imgs), names)
        restorations = []
        for b, c in zip(briefs, got):
            c["content"], restored = restore_look_addresses(
                b.read_text(encoding="utf-8"), c["content"], c["filename"])
            restorations.extend(restored)
        if restorations:
            # Keep the audit even if a later Counter/seen assertion holds the run.
            # out is rd / a.look (W1, W2 or W3). Refuse stale receipt overwrite.
            with (out / "address_restore.json").open("x", encoding="utf-8", newline="\n") as f:
                json.dump(restorations, f, ensure_ascii=False, indent=2)
                f.write("\n")
            for restoration in restorations:
                print("ADDRESS RESTORE", json.dumps(restoration, ensure_ascii=False))
        for b, c in zip(briefs, got):  # every brief site, once, each with a seen: line
            c["content"], nfix = restore_nfc(b.read_text(encoding="utf-8"), c["content"])
            if nfix:
                print("NFC-RESTORED", nfix, "brief address(es) in", c["filename"])
            want, have = (collections.Counter(SITE.findall(x)) for x in (b.read_text(encoding="utf-8"), c["content"]))
            assert want == have, (c["filename"], list((want - have).elements()), list((have - want).elements()))
            rows = list(SITE.finditer(c["content"]))
            for i, r in enumerate(rows):
                sec = c["content"][r.end():rows[i + 1].start() if i + 1 < len(rows) else None]
                assert re.search(r"^\s*seen:", sec, re.M), (c["filename"], r.group(0), "no seen")
        for c in got:
            with (W / c["filename"]).open("x", encoding="utf-8", newline="\n") as f:
                f.write(c["content"])
        print("EXACT COVERAGE; collected", len(got))
    elif a.stage == "packet":
        files = [W / f"{prefix}_CANDIDATE.md", W / f"{prefix}_ADJ_UNSETTLED.txt", ra, rb] + sorted(W.glob(f"{prefix}_ADJ_RESULT_W[123]_CHUNK[0-9]*.md"), key=lambda p: int(re.search(r"CHUNK(\d+)\.md$", str(p))[1]))
        missing = [str(f) for f in files if not f.exists()]
        if missing:
            sys.exit(f"HOLD, evidence missing: {missing}")  # missing evidence is never a smaller packet
        out = rd / "RULING_PACKET.md"
        assert not out.exists() or not go
        body = "".join(f"\n===== {f.name} =====\n" + f.read_text(encoding="utf-8") for f in files)
        if a.book.lower() == "psalms":
            from thorlaks_psalms import R11_RECEIPT_PAGES, forced_sites
            if a.page in R11_RECEIPT_PAGES:
                body += "\n## Contained running-head findings\n\n"
                body += "See `R11_CONTAINED.tsv` beside the candidate PLAN.md. Use this page's receipt at merge.\n"
            structural = forced_sites(*(p.read_text(encoding="utf-8") for p in (ra, rb)))
            briefs = list(W.glob(f"{prefix}_ADJ_CHUNK[0-9]*.md"))
            wording = sum(len(SITE.findall(p.read_text(encoding="utf-8"))) for p in briefs)
            body = re.sub(r"(?m)^- FORCED p\d+/line\d+.*\n", "", body)
            body += f"\n## Psalms unsettled\n\n{wording + len(structural)} registered sites\n"
            body += "".join(f"- {site}\n" for site in structural)
        for g in sorted(rd.glob("candidate_*.json")):
            d = json.loads(g.read_text(encoding="utf-8"))
            body += f"\n===== {g.name} rc {d['returncode']} =====\n" + d["stdout"][-1500:]
        print("CREATE", out, "chars", len(body))
        if go:
            out.write_text(body, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
