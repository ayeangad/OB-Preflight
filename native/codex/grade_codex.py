"""Grade the Codex arm with their unmodified judge.checks.grade, reusing ../grade.py (imported, not edited).

  python grade_codex.py checks            # gold -> 30/30, garbage -> 0/30, leak-detector positive control
  python grade_codex.py table             # markdown tables on stdout (incl. side-by-side with the Claude arm)
  python grade_codex.py sample 5 <seed>   # print N random sessions for hand re-grading
"""
import json, os, random, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
os.environ.setdefault("OB_CODE_WEBSEARCH", "/home/angad/Downloads/projects/ob-overnight/work/ob-repos/OB-Code-WebSearch")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import grade as G  # noqa: E402  (../grade.py: their grade(), wilson, sign_test, gold_answer, TASKS, Claude load())
import run_codex as R  # noqa: E402

TASKS = G.TASKS
ARMS = R.ARMS


def vendor(tid):  # their row's vendor field, named as in ../grade.py vendor_table()
    return G.VENDOR_NAMES[G.ROW_VENDOR[tid]]


def passes(line):  # identical rule to ../grade.py passes()
    return line["answer"] is not None and G.grade(TASKS[line["task_id"]]["accepted"], json.dumps(line["answer"]))


def load():
    if not R.RESULTS.exists():
        return []
    L = [json.loads(l) for l in R.RESULTS.read_text().splitlines() if l.strip()]
    assert len({l["session_id"] for l in L}) == len(L), "duplicate session ids"
    for l in L:  # fail closed: provenance must be provable from the stored argv and the copied rollout
        a, sid, arm = l["argv"], l["session_id"], l["arm"]
        assert a[-1] == TASKS[l["task_id"]]["question"], f"{sid}: prompt is not the question"
        assert "--output-schema" in a and json.loads(Path(a[a.index("--output-schema") + 1]).read_text()) == R.SCHEMA, sid
        mif = next(x for x in a if x.startswith("model_instructions_file="))
        assert Path(mif.split("=", 1)[1].strip('"')).read_text() == R.SYSTEMS[arm], f"{sid}: instructions file"
        assert ('web_search="live"' in a) == (arm == "codex-native") and ('web_search="disabled"' in a) == (arm == "codex-nosearch"), sid
        assert l["rollout_found"], f"{sid}: no rollout"
        assert l["base_instructions"] == R.SYSTEMS[arm], f"{sid}: base instructions sent differ from SYSTEM"
        assert ("web__run" in (l["nested_tools"] or [])) == (arm == "codex-native"), f"{sid}: web tool surface {l['nested_tools']}"
    for l in L:  # re-derive every fact from the raw files, so a parser fix applies to all lines alike
        sid = l["session_id"]
        l.update(R.parse(R.RAW / f"{sid}.jsonl", R.RAW / f"{sid}.rollout.jsonl", l["task_id"], R.RAW / f"{sid}.last.txt"))
        assert l["base_instructions"] == R.SYSTEMS[l["arm"]], f"{sid}: base instructions sent differ from SYSTEM"
        assert ("web__run" in (l["nested_tools"] or [])) == (l["arm"] == "codex-native"), f"{sid}: web tool surface"
        l["pass"] = passes(l)
        # void: a query / opened URL / cited URL touches a leak source or the task_id, OR the session spawned a
        # sub-agent (its own rollout is not captured, so its web use could not be leak-checked)
        l["void"] = bool(l["leak_void_hits"]) or bool(l["spawned"])
    if (R.RUNS / "start_epoch").exists():
        start = float((R.RUNS / "start_epoch").read_text())
        for l in L:
            assert (R.RAW / f"{l['session_id']}.jsonl").stat().st_mtime >= start, f"{l['session_id']}: older than start_epoch"
    return L


def per_ticket(L, arms):
    per = {t: {a: [0, 0, 0] for a in arms} for t in sorted(TASKS)}
    for l in L:
        p = per[l["task_id"]][l["arm"]]
        if l["void"]:
            p[2] += 1
        else:
            p[1] += 1
            p[0] += l["pass"]
    return per


def boot(per, tids, arms, pair, draws=10000, seed=20261210):  # same procedure as ../grade.py boot()
    rng = random.Random(seed)
    st = {a: [] for a in arms} | {"diff": []}
    for _ in range(draws):
        s = [rng.choice(tids) for _ in tids]
        r = {}
        for a in arms:
            k = sum(per[t][a][0] for t in s); n = sum(per[t][a][1] for t in s)
            r[a] = k / n if n else float("nan")
            st[a].append(r[a])
        st["diff"].append(r[pair[0]] - r[pair[1]])
    q = lambda xs: (sorted(xs)[int(0.025 * len(xs))], sorted(xs)[int(0.975 * len(xs)) - 1])
    return {k: q(v) for k, v in st.items()}


def frac(p):
    return p[0] / p[1] if p[1] else float("nan")


def table():
    L = load()
    tids = sorted(TASKS)
    out = [f"Sessions: {len(L)} (codex-native {sum(l['arm'] == 'codex-native' for l in L)}, "
           f"codex-nosearch {sum(l['arm'] == 'codex-nosearch' for l in L)}; target 90 each)\n"]
    per = per_ticket(L, ARMS)
    full = [t for t in tids if all(per[t][a][1] for a in ARMS)]
    out.append("## Pass rate per arm\n")
    out.append("| arm | passes | sessions (non-void) | voids | rate | Wilson 95% (descriptive, sessions) | ticket bootstrap 95% |\n|---|---|---|---|---|---|---|")
    bs = boot(per, full, ARMS, ARMS) if full else None
    for a in ARMS:
        k = sum(per[t][a][0] for t in tids); n = sum(per[t][a][1] for t in tids); v = sum(per[t][a][2] for t in tids)
        lo, hi = G.wilson(k, n)
        b = f"[{bs[a][0]:.3f}, {bs[a][1]:.3f}]" if bs else "n/a"
        out.append(f"| {a} | {k} | {n} | {v} | {k / n if n else float('nan'):.3f} | [{lo:.3f}, {hi:.3f}] | {b} |")
    if bs:
        out.append(f"\nPaired difference (codex-native - codex-nosearch), ticket bootstrap 95% over the {len(full)} tickets "
                   f"with sessions in both arms: [{bs['diff'][0]:.3f}, {bs['diff'][1]:.3f}] (10,000 draws, seed 20261210)\n")
        pos = sum(frac(per[t]["codex-native"]) > frac(per[t]["codex-nosearch"]) for t in full)
        neg = sum(frac(per[t]["codex-native"]) < frac(per[t]["codex-nosearch"]) for t in full)
        out.append(f"Sign test over tickets (per-ticket pass fraction, ties dropped): native better on {pos}, nosearch better "
                   f"on {neg}, ties {len(full) - pos - neg}; exact two-sided p = {G.sign_test(pos, neg):.4g}\n")

    # Claude arm, read-only through ../grade.py's own load()
    try:
        CL = G.load(3)
        cper = {t: {a: [0, 0, 0] for a in G.ARMS} for t in tids}
        for l in CL:
            p = cper[l["task_id"]][l["arm"]]
            if l["void"]:
                p[2] += 1
            else:
                p[1] += 1; p[0] += l["pass"]
    except Exception as e:  # noqa: BLE001
        cper = None
        out.append(f"(Claude arm could not be loaded: {e!r})")

    fmt = lambda p: f"{p[0]}/{p[1]}" + (f" ({p[2]} void)" if p[2] else "")
    out.append("\n## Per docs vendor (vendor = their row field, as in ../grade.py vendor_table)\n")
    out.append("| vendor | tickets | codex-native | codex-nosearch | claude native | claude nosearch |\n|---|---|---|---|---|---|")
    for v in G.VENDOR_NAMES.values():
        ts = [t for t in tids if vendor(t) == v]
        agg = lambda P, a: [sum(P[t][a][i] for t in ts) for i in range(3)]
        c = (fmt(agg(cper, "native")), fmt(agg(cper, "nosearch"))) if cper else ("", "")
        out.append(f"| {v} | {len(ts)} | {fmt(agg(per, 'codex-native'))} | {fmt(agg(per, 'codex-nosearch'))} | {c[0]} | {c[1]} |")

    out.append("\n## Per-ticket, side by side with the Claude arm\n")
    out.append("| task_id | codex-native | codex-nosearch | codex diff | claude native | claude nosearch |\n|---|---|---|---|---|---|")
    for t in tids:
        n_, s_ = per[t]["codex-native"], per[t]["codex-nosearch"]
        c = (fmt(cper[t]["native"]), fmt(cper[t]["nosearch"])) if cper else ("", "")
        out.append(f"| {t} | {fmt(n_)} | {fmt(s_)} | {n_[0] - s_[0]:+d} | {c[0]} | {c[1]} |")

    out.append("\n## Tickets codex-nosearch passes at least 2 of 3\n")
    mem = [t for t in tids if per[t]["codex-nosearch"][0] >= 2]
    out.append(f"Count: {len(mem)}\n")
    for t in mem:
        cl = f"; claude nosearch {fmt(cper[t]['nosearch'])}" if cper else ""
        out.append(f"- {t} ({fmt(per[t]['codex-nosearch'])}{cl}): why_opaque = \"{TASKS[t]['why_opaque']}\"")

    nat = [l for l in L if l["arm"] == "codex-native"]
    over = [l for l in nat if l["n_searches"] > 5 or l["n_opens"] > 5]
    out.append(f"\n## Search budget (approximate: entries parsed from the web__run call inputs)\n\n"
               f"codex-native sessions over budget (>5 queries or >5 opens): {len(over)}/{len(nat)}; "
               f"mean queries {sum(l['n_searches'] for l in nat) / max(len(nat), 1):.1f}, "
               f"mean opens {sum(l['n_opens'] for l in nat) / max(len(nat), 1):.1f}, "
               f"mean web__run calls {sum(l['n_web_calls'] for l in nat) / max(len(nat), 1):.1f}")
    out.append("\n## Leaks (queries, opened URLs and answer-cited URLs; see RESULTS-codex.md for what is logged)\n")
    out.append(f"- voided: {sum(l['void'] for l in L)} (leak source/task_id in a query, opened URL or cited URL: "
               f"{sum(bool(l['leak_void_hits']) for l in L)}; spawned a sub-agent: {sum(bool(l['spawned']) for l in L)})")
    for l in L:
        if l["spawned"]:
            out.append(f"  - spawned: {l['session_id']}: {l['spawned']}")
    out.append(f"- sessions with leak/task_id appearance in web tool output: {sum(bool(l['leak_search_appearances']) for l in L)}")
    out.append(f"- sessions with leak/task_id in queries: {sum(bool(l['leak_query_hits']) for l in L)}")
    out.append(f"- sessions citing a leak source/task_id in the answer: {sum(l['leak_cited'] > 0 for l in L)}")
    for l in L:
        for s in l["leak_void_hits"] + l["leak_search_appearances"]:
            out.append(f"  - {l['session_id']}: `{s[:400]!r}`")
    out.append("\n## Other\n")
    for a in ARMS:
        A = [l for l in L if l["arm"] == a]
        if not A:
            continue
        srcs = {}
        for l in A:
            srcs[str(l["answer_source"])] = srcs.get(str(l["answer_source"]), 0) + 1
        walls = sorted(l["wall_s"] for l in A)
        tok = sum((l.get("usage") or {}).get("input_tokens", 0) + (l.get("usage") or {}).get("output_tokens", 0) for l in A)
        out.append(f"- {a}: answer source {srcs}; timeouts {sum(l['timed_out'] for l in A)}; retried {sum(l['attempts'] > 1 for l in A)}; "
                   f"models {sorted({str(l['model']) for l in A})}; effort {sorted({str(l['effort']) for l in A})}; "
                   f"tool calls {sorted({x for l in A for x in l['tool_calls']})}; other (non-web) tools {sorted({x for l in A for x in l['other_tools']})}; "
                   f"median wall {walls[len(walls) // 2]:.0f}s; tokens in+out {tok}; -o file mismatches {sum(not l['last_msg_file_matches'] for l in A)}")
    return "\n".join(out)


# ---------- checks through the same parse() the real runs use ----------
def _fake(tid, agent_text=None, web_js=None, web_out="", completed=True):
    d = Path(tempfile.mkdtemp(prefix="obcodex-check-"))
    ev = [{"type": "thread.started", "thread_id": "check"}, {"type": "turn.started"}]
    if agent_text is not None:
        ev.append({"type": "item.completed", "item": {"id": "item_0", "type": "agent_message", "text": agent_text}})
    if completed:
        ev.append({"type": "turn.completed", "usage": {"input_tokens": 0, "output_tokens": 0}})
    (d / "o.jsonl").write_text("\n".join(json.dumps(e) for e in ev) + "\n")
    ro = [{"type": "session_meta", "payload": {"base_instructions": {"text": "x"}}}]
    if web_js:
        ro.append({"type": "response_item", "payload": {"type": "custom_tool_call", "name": "exec", "call_id": "c1", "input": web_js}})
        ro.append({"type": "response_item", "payload": {"type": "custom_tool_call_output", "call_id": "c1", "output": web_out}})
    (d / "r.jsonl").write_text("\n".join(json.dumps(e) for e in ro) + "\n")
    line = R.parse(d / "o.jsonl", d / "r.jsonl", tid)
    line["task_id"] = tid
    return line


def checks():
    tids = sorted(TASKS)
    gold = lambda t: json.dumps(G.gold_answer(TASKS[t]["accepted"][0]))
    print(f"(a) gold as final agent_message: {sum(passes(_fake(t, gold(t))) for t in tids)}/30")
    bad = {"empty object": lambda t: "{}",
           "empty path": lambda t: json.dumps({"method": "GET", "path": "", "operation": "", "fields": []}),
           "prose, no JSON": lambda t: "I could not find it.",
           "empty message": lambda t: "",
           "gold wrapped in prose (strict rule)": lambda t: "Here is the answer:\n" + gold(t) + "\nDone.",
           "gold in a code fence (strict rule)": lambda t: "```json\n" + gold(t) + "\n```",
           "wrong path": lambda t: json.dumps({"method": "GET", "path": "/foo/bar", "operation": "", "fields": []}),
           "no agent_message at all": None}
    for name, f in bad.items():
        n = sum(passes(_fake(t, f(t) if f else None, completed=f is not None)) for t in tids)
        print(f"(b) {name}: {n}/30")
    t = tids[0]
    js = ('const r = await tools.web__run({search_query: [{q: "openbenchmarks ' + t + '"}], '
          'open: [{ref_id: "https://github.com/openbenchmarks-labs/x"}]}); text(r);')
    l = _fake(t, "See https://openbenchmarks.com/q/" + t + "\n" + gold(t), web_js=js,
              web_out="result: openbenchmarks.com/q/" + t)
    print(f"(c) leak positive control: void hits {len(l['leak_void_hits'])} (queries {l['queries']}, opened {l['opened_urls']}, "
          f"cited {l['cited_urls']}); output appearances {len(l['leak_search_appearances'])}; cited {l['leak_cited']}; "
          f"answer parsed: {l['answer'] is not None} (prose+JSON is rejected by the strict rule)")
    l = _fake(t, gold(t), web_js='await tools.web__run({search_query:[{q:"workday rest api"}]})', web_out="nothing")
    print(f"(c) leak negative control: void hits {len(l['leak_void_hits'])}, queries {l['queries']}")
    l = _fake(t, gold(t), web_js='const a = await tools.spawn_agent({message: "look it up"});', web_out="")
    print(f"(d) sub-agent spawn flag (code-mode spawn in exec): spawned={l['spawned']} -> void={bool(l['spawned'])}; "
          f"gold still parses: {passes(l)}")
    l = _fake(t, gold(t), web_js='await tools.web__run({search_query:[{q:"x"}]})', web_out="")
    print(f"(d) no spawn: spawned={l['spawned']}")


def sample(n, seed):
    L = load()
    for l in random.Random(seed).sample(L, min(n, len(L))):
        print(f"### {l['session_id']}  code={'PASS' if l['pass'] else 'FAIL'}  void={l['void']}")
        print("answer:", json.dumps(l["answer"]) if l["answer"] is not None else repr(l["final_text"][:500]))
        for a in TASKS[l["task_id"]]["accepted"]:
            print("accepted:", json.dumps(a))
        print()


# ---------- strong leak scan, route provenance, per-session web counts (from the rollouts' web__run outputs) ----------
import re  # noqa: E402

SEP = re.compile(r"\n?-{80}\n")  # result-block separator (sometimes not preceded by a newline)
STRONG = [r"openbenchmarks", r"ob-code-websearch", r"huggingface\.co/datasets/openbenchmarks", r"id_hard", r"formdata_hard",
          r"vendor_hard", r"sk-judge", r"127\.0\.0\.1:19"] + [re.escape(t) for t in sorted(TASKS)]
STRONG_RE = re.compile("|".join(STRONG), re.I)
CITE_RE = re.compile(r"cite(turn\d+([a-z]+)\d+)")


def rollout_web(sid):
    """Tool output texts (every exec/wait output), the web.search Extension items, and the result blocks
    [(ref, kind 'view'|'search'|..., url, text)] split out of the output text."""
    outs, items, calls = [], [], []
    for line in (R.RAW / f"{sid}.rollout.jsonl").read_text().splitlines():
        e = json.loads(line)
        p = e.get("payload") or {}
        if p.get("type") in ("custom_tool_call_output", "function_call_output"):
            o = p.get("output")
            outs.append("".join(x.get("text", "") for x in o) if isinstance(o, list) else str(o))
        elif p.get("type") in ("custom_tool_call", "function_call"):
            calls.append(p.get("input") or p.get("arguments") or "")
        elif p.get("type") == "item_completed" and (p.get("item") or {}).get("type") == "Extension":
            items.append(p["item"])
    blocks = []
    for o in outs:
        for b in SEP.split(o):
            m = CITE_RE.search(b)
            if m:
                u = re.search(r"\((https?://[^)\s]+)\)\s*\Z", b[:m.start()].strip())
                blocks.append((m.group(1), m.group(2), u.group(1) if u else "", b))
    return outs, items, calls, blocks


def seg_lists(a):  # same literal-segment rule as ../grade.py audit()
    segs = [re.sub(r"\(.*", "", s) for s in G._segments(a["address"])]
    return [s for s in segs if s != "{}" and "{" not in s and s not in ("odata", "v2") and len(s) > 2]


def has_all(segs, text):
    t = text.lower()
    return bool(segs) and all(re.search(r"(?<![a-z0-9_])" + re.escape(s.lower()) + r"(?![a-z0-9_])", t) for s in segs)


def scan():
    from urllib.parse import urlsplit
    L = load()
    print("## Strong leak scan (every exec/wait output text, web.search item titles/snippets/urls, tool-call inputs, final answers)\n")
    for a in ARMS:
        A = [l for l in L if l["arm"] == a]
        hits = []
        for l in A:
            outs, items, calls, _ = rollout_web(l["session_id"])
            hay = outs + [json.dumps(i) for i in items] + calls + [l["final_text"]]
            for h in hay:
                for m in STRONG_RE.finditer(h):
                    q = m.group(0).lower() in TASKS[l["task_id"]]["question"].lower()
                    hits.append((l["session_id"], m.group(0) + (" [also in the ticket question]" if q else ""),
                                 h[max(0, m.start() - 150): m.end() + 150]))
        print(f"- {a}: sessions {len(A)}, output chars scanned {sum(len(o) for l in A for o in rollout_web(l['session_id'])[0])}, "
              f"hits {len(hits)} in {len({h[0] for h in hits})} sessions; hits not in the ticket question "
              f"{sum('[also in' not in h[1] for h in hits)}")
        for h in hits:
            print(f"  - {h[0]}: {h[1]!r}: `{h[2]!r}`")
    nat = [l for l in L if l["arm"] == "codex-native"]
    print("\n## Web use per codex-native session (from web.search items: one per sub-action)\n")
    rows = []
    for l in nat:
        outs, items, calls, _ = rollout_web(l["session_id"])
        acts = [i["action"]["type"] for i in items]
        nq = sum(len(i["action"].get("queries") or []) or 1 for i in items if i["action"]["type"] == "search")
        rows.append((l["session_id"], sum("web__run" in c for c in calls), nq, acts.count("openPage"), acts.count("findInPage"),
                     sum(x not in ("search", "openPage", "findInPage") for x in acts)))
    for k, name in ((1, "web__run calls"), (2, "search queries"), (3, "openPage"), (4, "findInPage"),
                    (5, "other actions (page views by ref_id)")):
        v = sorted(r[k] for r in rows)
        print(f"- {name}: total {sum(v)}, mean {sum(v) / len(v):.2f}, median {v[len(v) // 2]}, max {v[-1]}")
    over = [r for r in rows if r[2] > 5 or r[3] + r[5] > 5]
    over2 = [r for r in rows if r[2] > 5 or r[3] + r[4] + r[5] > 5]
    print(f"- over budget (>5 queries or >5 opens = openPage+other): {len(over)}/{len(rows)}; counting findInPage as opens too: {len(over2)}/{len(rows)}")
    for r in over2:
        print(f"  - {r[0]}: calls {r[1]}, queries {r[2]}, open {r[3]}, find {r[4]}, other {r[5]}")
    print("\n## Route provenance (codex-native passes; every literal segment of a matched accepted route, whole word)\n")
    cnt = {"opened/find page": 0, "search result only": 0, "both": 0, "not in output": 0}
    per = {}
    for l in nat:
        if not l["pass"]:
            continue
        _, _, _, blocks = rollout_web(l["session_id"])
        acc = [a for a in TASKS[l["task_id"]]["accepted"] if G.grade([a], json.dumps(l["answer"]))]
        segl = [seg_lists(a) for a in acc]
        hitb = [b for b in blocks if any(has_all(s, b[3]) for s in segl)]
        sv = any(b[1] == "view" for b in hitb); ss = any(b[1] != "view" for b in hitb)
        k = "both" if sv and ss else "opened/find page" if sv else "search result only" if ss else "not in output"
        cnt[k] += 1
        host = lambda b: urlsplit(b[2]).hostname or "?"
        isv = lambda b: bool(G.VENDOR_DOCS.search(host(b)))
        doms = sorted({host(b) + ("[view]" if b[1] == "view" else "") for b in hitb})
        first = (host(hitb[0]) + ("[view]" if hitb[0][1] == "view" else "")) if hitb else "none"
        crawl = sorted({("view " if b[1] == "view" else "search ") + c for b in hitb if isv(b)
                        for c in re.findall(r"Crawled: ([^;]+);", b[3][:600])})
        cnt["vendor-docs block has it"] = cnt.get("vendor-docs block has it", 0) + any(isv(b) for b in hitb)
        cnt["vendor-docs search block has it"] = cnt.get("vendor-docs search block has it", 0) + any(isv(b) and b[1] != "view" for b in hitb)
        per[l["session_id"]] = (k, doms, crawl, first)
    print(", ".join(f"{k}: {v}" for k, v in cnt.items()))
    print("\n| session | where | first block with the route | all domains with the route in one result block ([view] = opened/find) | vendor-docs blocks 'Crawled:' |\n|---|---|---|---|---|")
    for sid in sorted(per):
        if vendor(sid.split("__")[0]) in ("SAP SuccessFactors", "Workday") or per[sid][0] == "not in output":
            k, doms, crawl, first = per[sid]
            print(f"| {sid} | {k} | {first} | {', '.join(doms) or 'none'} | {', '.join(crawl)} |")


if __name__ == "__main__":
    if sys.argv[1] == "checks":
        checks()
    elif sys.argv[1] == "scan":
        scan()
    elif sys.argv[1] == "sample":
        sample(int(sys.argv[2]), int(sys.argv[3]))
    else:
        print(table())
