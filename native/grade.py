"""Grade runs/results.jsonl with their unmodified judge.checks.grade and print the PREREG tables.

  python grade.py table [--repeats 1]   # markdown report on stdout
  python grade.py checks                # sanity checks (a) gold -> 30/30, (b) garbage -> 0/30
"""
import json, math, os, random, re, sys, tempfile
from pathlib import Path

REPO = Path(os.environ.get("OB_CODE_WEBSEARCH", "OB-Code-WebSearch")).resolve()  # their repo at c44ebea
if not (REPO / "judge").is_dir():
    sys.exit(f"set OB_CODE_WEBSEARCH to a checkout of OB-Code-WebSearch at c44ebea (tried {REPO})")
sys.path.insert(0, str(REPO))
from judge.checks import grade, _segments  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
sys.path.insert(0, str(HERE))
from run_session import parse  # noqa: E402  (same answer extraction the run used)

TASKS = {t["task_id"]: t for t in json.loads((RUNS / "tasks.json").read_text())}
ARMS = ("native", "nosearch")


def passes(line):
    return line["answer"] is not None and grade(TASKS[line["task_id"]]["accepted"], json.dumps(line["answer"]))


def wilson(k, n, z=1.959964):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def sign_test(pos, neg):
    n = pos + neg
    if n == 0:
        return 1.0
    k = min(pos, neg)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def route_source(line):
    """Where the matched accepted route's distinctive token first shows in logged tool output (extra, not scored)."""
    if not line["pass"]:
        return ""
    if line["arm"] == "nosearch":
        return "memory (no tools)"
    acc = [a for a in TASKS[line["task_id"]]["accepted"] if grade([a], json.dumps(line["answer"]))]
    # each matched answer -> its literal path segments (not placeholders); all of them must show
    toks = []
    for a in acc:
        runs = []
        for s in _segments(a["address"]) + ["{}"]:
            s = re.sub(r"\(.*", "", s)
            if s == "{}" or "{" in s or s in ("odata", "v2"):
                continue
            runs.append(s)
        toks.append([r for r in runs if len(r) > 2] + ([a["soap"].lower()] if a.get("soap") else []))
    ev = [json.loads(l) for l in (RUNS / "raw" / f"{line['session_id']}.jsonl").read_text().splitlines() if l.strip()]
    uses, fetch_t, search_t = {}, "", ""
    for e in ev:
        for c in (e.get("message") or {}).get("content") or [] if isinstance((e.get("message") or {}).get("content"), list) else []:
            if c.get("type") == "tool_use":
                uses[c["id"]] = c["name"]
            elif c.get("type") == "tool_result":
                t = (c["content"] if isinstance(c.get("content"), str) else json.dumps(c.get("content"))) + json.dumps(e.get("tool_use_result"))
                if uses.get(c["tool_use_id"]) == "WebFetch" and not c.get("is_error"):
                    fetch_t += t.lower()
                elif uses.get(c["tool_use_id"]) == "WebSearch":
                    search_t += t.lower()
    hit = lambda t: any(runs and all(r in t for r in runs) for runs in toks)
    return "fetched page" if hit(fetch_t) else "search result" if hit(search_t) else "not in logged content"


def load(max_rep=3):
    lines = [json.loads(l) for l in (RUNS / "results.jsonl").read_text().splitlines() if l.strip()]
    lines = [l for l in lines if l["repeat"] <= max_rep]
    assert all(l.get("system_role") == "system" for l in lines), "a pooled line was not run with --system-prompt"
    assert all(l.get("schema_mode") == "json-schema-flag" for l in lines), "a pooled line was not run with --json-schema"
    assert len({l["session_id"] for l in lines}) == len(lines), "duplicate session ids"
    start = float((RUNS / "start_epoch").read_text())
    from run_session import SYSTEMS
    for l in lines:
        # fail closed: provenance must be provable from the line and its transcript
        raw = RUNS / "raw" / f"{l['session_id']}.jsonl"
        assert raw.stat().st_mtime >= start, f"{l['session_id']}: transcript older than runs/start_epoch"
        a = l.get("argv") or []
        assert "--system-prompt" in a and a[a.index("--system-prompt") + 1] == SYSTEMS[l["arm"]], f"{l['session_id']}: bad --system-prompt"
        assert a[a.index("-p") + 1] == TASKS[l["task_id"]]["question"], f"{l['session_id']}: -p is not the question"
        assert "--json-schema" in a, f"{l['session_id']}: no --json-schema"
        assert a[a.index("--tools") + 1] == ("WebSearch,WebFetch" if l["arm"] == "native" else ""), f"{l['session_id']}: tools"
        assert l["init_tools"] == (["StructuredOutput", "WebFetch", "WebSearch"] if l["arm"] == "native" else ["StructuredOutput"]), \
            f"{l['session_id']}: init tools {l['init_tools']}"
    for l in lines:
        l["pass"] = passes(l)
        l["void"] = l["leak_fetched"] > 0
        l["route"] = route_source(l)
    return lines


def boot(per_ticket, tids, draws=10000, seed=20261210):
    """Ticket-level bootstrap: resample tickets, pass rate = sum passes / sum non-void sessions."""
    rng = random.Random(seed)
    stats = {a: [] for a in ARMS} | {"diff": []}
    for _ in range(draws):
        s = [rng.choice(tids) for _ in tids]
        r = {}
        for a in ARMS:
            k = sum(per_ticket[t][a][0] for t in s); n = sum(per_ticket[t][a][1] for t in s)
            r[a] = k / n if n else float("nan")
            stats[a].append(r[a])
        stats["diff"].append(r["native"] - r["nosearch"])
    q = lambda xs: (sorted(xs)[int(0.025 * len(xs))], sorted(xs)[int(0.975 * len(xs)) - 1])
    return {k: q(v) for k, v in stats.items()}


def table(max_rep=3):
    L = load(max_rep)
    tids = sorted(TASKS)
    out = []
    dev = [l for l in L if l.get("schema_mode") != "json-schema-flag"]
    out.append(f"Sessions: {len(L)} (deviation: sessions not using --json-schema: {len(dev)})\n")
    per = {t: {a: [0, 0, 0] for a in ARMS} for t in tids}  # passes, non-void n, voids
    for l in L:
        p = per[l["task_id"]][l["arm"]]
        if l["void"]:
            p[2] += 1
        else:
            p[1] += 1; p[0] += l["pass"]
    out.append("## Pass rate per arm\n")
    out.append("| arm | passes | sessions (non-void) | voids | rate | Wilson 95% (descriptive, sessions) | ticket bootstrap 95% |\n|---|---|---|---|---|---|---|")
    bs = boot(per, tids)
    for a in ARMS:
        k = sum(per[t][a][0] for t in tids); n = sum(per[t][a][1] for t in tids); v = sum(per[t][a][2] for t in tids)
        lo, hi = wilson(k, n)
        out.append(f"| {a} | {k} | {n} | {v} | {k/n if n else float('nan'):.3f} | [{lo:.3f}, {hi:.3f}] | [{bs[a][0]:.3f}, {bs[a][1]:.3f}] |")
    out.append(f"\nPaired difference in pass rate (native - nosearch), ticket bootstrap 95%: [{bs['diff'][0]:.3f}, {bs['diff'][1]:.3f}] (10,000 draws, seed 20261210)\n")
    pos = sum(per[t]["native"][0] / max(per[t]["native"][1], 1) > per[t]["nosearch"][0] / max(per[t]["nosearch"][1], 1) for t in tids)
    neg = sum(per[t]["native"][0] / max(per[t]["native"][1], 1) < per[t]["nosearch"][0] / max(per[t]["nosearch"][1], 1) for t in tids)
    out.append(f"Sign test over tickets (per-ticket pass fraction, ties dropped): native better on {pos}, nosearch better on {neg}, "
               f"ties {len(tids) - pos - neg}; exact two-sided p = {sign_test(pos, neg):.4g}\n")
    out.append("## Per-ticket pass counts\n")
    out.append("| task_id | native | nosearch | diff | native routes (extra) |\n|---|---|---|---|---|")
    for t in tids:
        n_, s_ = per[t]["native"], per[t]["nosearch"]
        fmt = lambda p: f"{p[0]}/{p[1]}" + (f" ({p[2]} void)" if p[2] else "")
        routes = ", ".join(sorted({l["route"] for l in L if l["task_id"] == t and l["arm"] == "native" and l["route"]}))
        out.append(f"| {t} | {fmt(n_)} | {fmt(s_)} | {n_[0] - s_[0]:+d} | {routes} |")
    out.append("\n## Tickets nosearch passes at least 2 of 3\n")
    mem = [t for t in tids if per[t]["nosearch"][0] >= 2]
    out.append(f"Count: {len(mem)}\n")
    for t in mem:
        out.append(f"- {t} ({per[t]['nosearch'][0]}/{per[t]['nosearch'][1]}): why_opaque = \"{TASKS[t]['why_opaque']}\"")
    nat = [l for l in L if l["arm"] == "native"]
    over = [l for l in nat if l["n_searches"] > 5 or l["n_fetches"] > 5]
    out.append(f"\n## Search budget\n\nNative sessions over budget (>5 searches or >5 fetches): {len(over)}/{len(nat)} "
               f"(>5 searches: {sum(l['n_searches'] > 5 for l in nat)}, >5 fetches: {sum(l['n_fetches'] > 5 for l in nat)})")
    out.append("\n## Route provenance of native passes (extra, not v2 scoring)\n")
    for r in ("fetched page", "search result", "not in logged content"):
        out.append(f"- {r}: {sum(l['route'] == r for l in nat)}")
    out.append("\n## Leaks\n")
    out.append(f"- voided (fetched a PREREG leak source): {sum(l['void'] for l in L)}")
    out.append(f"- sessions with leak/task_id appearance in search results: {sum(bool(l['leak_search_appearances']) for l in L)}")
    out.append(f"- sessions with leak/task_id in queries: {sum(bool(l['leak_query_hits']) for l in L)}")
    out.append(f"- sessions citing a leak source/task_id in the answer: {sum(l['leak_cited'] > 0 for l in L)}")
    for l in L:
        for s in l["leak_search_appearances"]:
            out.append(f"  - {l['session_id']}: `{s[:400]!r}`")
    out.append("\n## Other\n")
    for a in ARMS:
        A = [l for l in L if l["arm"] == a]
        srcs = {}
        for l in A:
            srcs[l["answer_source"]] = srcs.get(l["answer_source"], 0) + 1
        walls = sorted(l["wall_s"] for l in A)
        out.append(f"- {a}: answer source {srcs}; timeouts {sum(l['timed_out'] for l in A)}; retried {sum(l['attempts'] > 1 for l in A)}; "
                   f"init tools {sorted({str(l['init_tools']) for l in A})}; models {sorted({str(l['model']) for l in A})}; "
                   f"other tools used {sorted({x for l in A for x in l['other_tools']})}; median wall {walls[len(walls)//2] if walls else 0:.0f}s; "
                   f"cost ${sum(l['cost_usd'] or 0 for l in A):.2f}; fetch errors {sum(l['n_fetch_errors'] for l in A)}/{sum(l['n_fetches'] for l in A)}")
    out += vendor_table(L) + audit(L)
    return "\n".join(out), L, per


VENDOR_NAMES = {"servicenow": "ServiceNow", "ukg": "UKG", "veeva-vault": "Veeva", "genesys": "Genesys",
                "successfactors": "SAP SuccessFactors", "workday": "Workday"}
ROW_VENDOR = {json.loads(l)["task_id"]: json.loads(l)["vendor"]
              for l in (REPO / "data/questions.jsonl").read_text().splitlines() if l.strip()}
VENDOR_DOCS = re.compile(r"(^|\.)(help\.sap\.com|api\.sap\.com|workday\.com|servicenow\.com|ukg\.com|veevavault\.com|"
                         r"veeva\.com|genesys\.cloud|mypurecloud\.com)$", re.I)


def vendor_table(L):
    out = ["\n## Per docs vendor\n", "| vendor | tickets | native passes/sessions | nosearch passes/sessions |", "|---|---|---|---|"]
    for v, name in VENDOR_NAMES.items():
        ts = {t for t in TASKS if ROW_VENDOR[t] == v}
        cell = lambda a: f"{sum(l['pass'] for l in L if l['task_id'] in ts and l['arm'] == a and not l['void'])}/" \
                         f"{sum(1 for l in L if l['task_id'] in ts and l['arm'] == a and not l['void'])}"
        out.append(f"| {name} | {len(ts)} | {cell('native')} | {cell('nosearch')} |")
    return out


def tool_outputs(sid):
    """[(tool, input, is_error, text)] for every WebSearch/WebFetch call in a transcript."""
    ev = [json.loads(l) for l in (RUNS / "raw" / f"{sid}.jsonl").read_text().splitlines() if l.strip()]
    uses, out = {}, []
    for e in ev:
        m = (e.get("message") or {}).get("content")
        for c in m if isinstance(m, list) else []:
            if c.get("type") == "tool_use":
                uses[c["id"]] = c
            elif c.get("type") == "tool_result" and c["tool_use_id"] in uses and uses[c["tool_use_id"]]["name"] in ("WebSearch", "WebFetch"):
                u = uses[c["tool_use_id"]]
                body = c["content"] if isinstance(c.get("content"), str) else json.dumps(c.get("content"))
                out.append((u["name"], u["input"], bool(c.get("is_error")), body + "\n" + json.dumps(e.get("tool_use_result"))))
    return out


def audit(L):
    """Each failed native session: was any accepted route's literal path ever in logged tool output?"""
    out = ["\n## Audit of failed native sessions\n",
           "Seen = every literal path segment (over 2 chars, placeholders and odata/v2 dropped) of one accepted route appears "
           "as a whole word in the session's logged WebSearch/WebFetch result text (case-insensitive; `billingRateApplications` "
           "does not count as `billingRateApplication`). retrieval_failure = never seen; "
           "reading_failure = seen but answered wrong. Vendor docs domains: help.sap.com, api.sap.com, *.workday.com, "
           "*.servicenow.com, *.ukg.com, veeva, genesys.\n",
           "| session | class | accepted route segments seen | answer path | fetched domains | vendor-docs fetches: what came back |",
           "|---|---|---|---|---|---|"]
    from urllib.parse import urlsplit
    for l in sorted((l for l in L if l["arm"] == "native" and not l["pass"] and not l["void"]), key=lambda l: l["session_id"]):
        tools = tool_outputs(l["session_id"])
        text = "\n".join(t[3] for t in tools).lower()
        seen = []
        for a in TASKS[l["task_id"]]["accepted"]:
            segs = [re.sub(r"\(.*", "", s) for s in _segments(a["address"])]
            segs = [s for s in segs if s != "{}" and "{" not in s and s not in ("odata", "v2") and len(s) > 2]
            if segs and all(re.search(r"(?<![a-z0-9_])" + re.escape(s) + r"(?![a-z0-9_])", text) for s in segs):
                seen.append("/".join(segs))
        fetches = [t for t in tools if t[0] == "WebFetch"]
        doms = [urlsplit(t[1].get("url", "")).hostname or "?" for t in fetches]
        vend = []
        for t, d in zip(fetches, doms):
            if VENDOR_DOCS.search(d):
                body = t[3].split("\n{", 1)[0] if not t[2] else t[3]
                state = ("tool error" if t[2] else "HTTP error" if re.search(r"HTTP [45]\d\d|Not Found|Forbidden", body[:300])
                         else "title only/empty" if len(body.strip()) < 150 or re.search(
                             r"only (a |the )?(page )?title|only a title|contains no|no (actual |substantive )?(page )?content", body[:400], re.I)
                         else "content")
                vend.append(f"{d}: {state} ({len(body)} chars) `{re.sub(r'[|`]', ' ', body[:90]).replace(chr(10), ' ')}`")
        out.append(f"| {l['session_id']} | {'reading_failure' if seen else 'retrieval_failure'} | {', '.join(seen) or 'none'} | "
                   f"`{(l['answer'] or {}).get('method', '')} {(l['answer'] or {}).get('path', '')}` | {', '.join(sorted(set(doms))) or 'none'} | "
                   f"{'; '.join(vend) or 'none'} |")
    return out


def fake_session(tid, result_event):
    """Write a synthetic transcript and run it through the same parse() the real runs use."""
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        f.write(json.dumps({"type": "system", "subtype": "init", "tools": []}) + "\n" + json.dumps(result_event) + "\n")
    line = parse(Path(f.name), tid)
    line["task_id"] = tid
    return passes(line)


def gold_answer(a):
    return {"method": a["method"], "path": a["address"], "operation": a.get("soap") or "",
            "fields": list(a.get("fields") or []) + ([a["require_query"]] if a.get("require_query") else [])}


def checks():
    tids = sorted(TASKS)
    base = {"type": "result", "subtype": "success", "is_error": False}
    g1 = sum(fake_session(t, base | {"structured_output": gold_answer(TASKS[t]["accepted"][0]), "result": ""}) for t in tids)
    g2 = sum(fake_session(t, base | {"result": json.dumps(gold_answer(TASKS[t]["accepted"][0]))}) for t in tids)
    print(f"(a) gold via structured_output: {g1}/30; gold via strict final text: {g2}/30")
    bad = {"empty object": {"structured_output": {}},
           "empty path": {"structured_output": {"method": "GET", "path": "", "operation": "", "fields": []}},
           "garbage text, no structured_output": {"result": "I could not find it."},
           "empty result": {"result": ""},
           "gold wrapped in prose (strict rule)": None,
           "wrong path": {"structured_output": {"method": "GET", "path": "/foo/bar", "operation": "", "fields": []}}}
    for name, ev in bad.items():
        n = 0
        for t in tids:
            e = ev or {"result": "Here is the answer:\n" + json.dumps(gold_answer(TASKS[t]["accepted"][0])) + "\nDone."}
            n += fake_session(t, base | e)
        print(f"(b) {name}: {n}/30")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python native/grade.py table|checks   (set OB_CODE_WEBSEARCH to their repo at c44ebea)")
    if sys.argv[1] == "checks":
        checks()
    else:
        rep = int(sys.argv[sys.argv.index("--repeats") + 1]) if "--repeats" in sys.argv else 3
        print(table(rep)[0])
