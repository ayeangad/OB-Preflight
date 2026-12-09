"""Run sessions of the native-search check (see PREREG.md) and append one JSONL line per finished session.

  python run_session.py prep                                  # build runs/tasks.json with their question()
  python run_session.py one <task_id> <arm> <repeat>           # one session -> one line in runs/results.jsonl
  python run_session.py batch <arm> <repeats> <concurrency>    # all 30 tickets, e.g. batch native 1,2,3 4

Run with an interpreter that can import their judge (httpx is needed by question()). Resumable: a session id
(task_id__arm__rK) that already has a line is skipped. Rate/usage-limit errors are retried with back-off and are
not written as results; their transcripts are kept with an .attemptN suffix.
"""
import json, os, re, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(os.environ.get("OB_CODE_WEBSEARCH", "OB-Code-WebSearch")).resolve()  # their repo at c44ebea
if not (REPO / "judge").is_dir():
    sys.exit(f"set OB_CODE_WEBSEARCH to a checkout of OB-Code-WebSearch at c44ebea (tried {REPO})")
sys.path.insert(0, str(REPO))
from judge import checks as facts  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
RAW = RUNS / "raw"
RESULTS = RUNS / "results.jsonl"
TASKS = RUNS / "tasks.json"
LOCK = threading.Lock()

SYSTEMS = {"native": facts.SYSTEM.replace("web_search", "WebSearch").replace("web_fetch", "WebFetch"),
           "nosearch": facts.SYSTEM_NO_SEARCH}
SCHEMA = json.dumps(facts.ANSWER_SCHEMA["schema"])
# PREREG leak sources: a fetch/open of any of these voids the session.
VOID_PAT = re.compile(r"openbenchmarks\.com|github\.com/openbenchmarks-labs|raw\.githubusercontent\.com/openbenchmarks-labs"
                      r"|huggingface\.co/datasets/openbenchmarks", re.I)
APPEAR_PAT = re.compile(r"openbenchmarks|OB-Code-WebSearch", re.I)  # broader, for appearance counts only
RETRYABLE = re.compile(r"rate.?limit|usage limit|limit reached|429|529|overloaded|too many requests|credit balance", re.I)


def prep():
    rows = [json.loads(l) for l in (REPO / "data/questions.jsonl").read_text().splitlines() if l.strip()]
    rows = sorted([r for r in rows if r.get("set") == "public"], key=lambda r: r["task_id"])
    out = [{"task_id": r["task_id"], "question": facts.question(r), "accepted": r["retrieval_key"]["accepted"],
            "why_opaque": r.get("why_opaque", "")} for r in rows]  # serial: question() records the starter
    assert len(out) == 30
    RUNS.mkdir(exist_ok=True)
    TASKS.write_text(json.dumps(out, indent=1))
    print(f"{len(out)} tasks written")


def done_ids():
    if not RESULTS.exists():
        return set()
    return {json.loads(l)["session_id"] for l in RESULTS.read_text().splitlines() if l.strip()}


def leak_hits(text, tid, pat=APPEAR_PAT):
    """Context snippets around each appearance of a leak source or the task_id string."""
    hits = []
    for m in list(pat.finditer(text)) + list(re.finditer(re.escape(tid), text, re.I)):
        hits.append(text[max(0, m.start() - 200): m.end() + 200])
    return hits


def urls_in(obj):
    if isinstance(obj, dict):
        return [v for k, v in obj.items() if k.lower() in ("url", "redirect_url", "finalurl", "final_url") and isinstance(v, str)] + \
            [u for v in obj.values() for u in urls_in(v)]
    if isinstance(obj, list):
        return [u for v in obj for u in urls_in(v)]
    return []


def parse(path, tid):
    """Facts from one stream-json transcript. Answer: result.structured_output, else strict json.loads(result)."""
    events = []
    for l in path.read_text().splitlines():
        try:
            events.append(json.loads(l))
        except ValueError:
            pass
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    res = next((e for e in reversed(events) if e.get("type") == "result"), None)
    uses, results, turs = {}, {}, {}
    for e in events:
        m = e.get("message") or {}
        for c in m.get("content") if isinstance(m.get("content"), list) else []:
            if c.get("type") == "tool_use":
                uses[c["id"]] = c
            elif c.get("type") == "tool_result":
                results[c["tool_use_id"]] = c
                if e.get("tool_use_result") is not None:
                    turs[c["tool_use_id"]] = e["tool_use_result"]
    txt = lambda c: c.get("content") if isinstance(c.get("content"), str) else json.dumps(c.get("content"))
    s_ids = [i for i, u in uses.items() if u["name"] == "WebSearch"]
    f_ids = [i for i, u in uses.items() if u["name"] == "WebFetch"]
    fetch_urls = [uses[i]["input"].get("url", "") for i in f_ids]
    fetch_final_urls = [u for i in f_ids for u in urls_in(turs.get(i))]
    search_text = "\n".join(txt(results[i]) + "\n" + json.dumps(turs.get(i)) for i in s_ids if i in results)
    answer, source = None, None
    if res is not None:
        if isinstance(res.get("structured_output"), dict):
            answer, source = res["structured_output"], "structured_output"
        else:
            try:
                a = json.loads(res.get("result") or "")
                if isinstance(a, dict):
                    answer, source = a, "strict_text"
            except ValueError:
                pass
    final_text = json.dumps(answer) if answer is not None else (res or {}).get("result") or ""
    return {
        "init_tools": init.get("tools"), "model": init.get("model"), "mcp_servers": init.get("mcp_servers"),
        "has_result": res is not None, "is_error": (res or {}).get("is_error"), "subtype": (res or {}).get("subtype"),
        "api_error_status": (res or {}).get("api_error_status"), "result_text": ((res or {}).get("result") or "")[:2000],
        "answer": answer, "answer_source": source, "cost_usd": (res or {}).get("total_cost_usd"),
        "num_turns": (res or {}).get("num_turns"),
        "queries": [uses[i]["input"].get("query", "") for i in s_ids], "fetch_urls": fetch_urls,
        "fetch_final_urls": sorted(set(fetch_final_urls) - set(fetch_urls)),
        "n_searches": len(s_ids), "n_fetches": len(f_ids),
        "n_fetch_errors": sum(1 for i in f_ids if results.get(i, {}).get("is_error")),
        "other_tools": sorted({u["name"] for u in uses.values()} - {"WebSearch", "WebFetch", "StructuredOutput"}),
        "leak_fetched": sum(bool(VOID_PAT.search(u)) for u in fetch_urls + fetch_final_urls),
        "leak_search_appearances": leak_hits(search_text, tid),
        "leak_query_hits": [q for q in (uses[i]["input"].get("query", "") for i in s_ids) if APPEAR_PAT.search(q) or tid.lower() in q.lower()],
        "leak_cited": len(leak_hits(final_text, tid)),
    }


def one(tid, arm, rep, tasks):
    sid = f"{tid}__{arm}__r{rep}"
    if sid in done_ids():
        return "skip"
    t = tasks[tid]
    tools = "WebSearch,WebFetch" if arm == "native" else ""
    # Their SYSTEM goes in as the real system prompt (replacing Claude Code's default); the question is the user turn.
    cmd = ["timeout", "600", "claude", "-p", t["question"], "--system-prompt", SYSTEMS[arm],
           "--model", "sonnet", "--output-format", "stream-json", "--verbose",
           "--tools", tools] + (["--allowedTools", tools] if tools else []) + \
          ["--json-schema", SCHEMA, "--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "",
           "--no-session-persistence", "--no-chrome"]
    RAW.mkdir(parents=True, exist_ok=True)
    attempt, backoff = 0, 60
    while True:
        attempt += 1
        out = RAW / f"{sid}.jsonl"
        cwd = tempfile.mkdtemp(prefix="obnative-")
        t0 = time.time()
        with open(out, "w") as fo, open(RAW / f"{sid}.stderr", "w") as fe:
            rc = subprocess.run(cmd, cwd=cwd, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL).returncode
        wall = time.time() - t0
        f = parse(out, tid)
        err_text = f"{f['result_text']} {f['api_error_status']} {(RAW / f'{sid}.stderr').read_text()[-2000:]}"
        retry = (rc != 124) and ((not f["has_result"]) or (f["is_error"] and (RETRYABLE.search(err_text) or f["api_error_status"] in (429, 529))))
        if retry and attempt < 12:
            out.rename(RAW / f"{sid}.attempt{attempt}.jsonl")
            print(f"[retry] {sid} attempt {attempt} rc={rc} err={err_text[:200]!r}; sleeping {backoff}s", flush=True)
            time.sleep(backoff)
            backoff = min(backoff * 2, 1800)
            continue
        break
    line = {"session_id": sid, "argv": cmd, "task_id": tid, "arm": arm, "repeat": rep, "rc": rc, "wall_s": round(wall, 1),
            "attempts": attempt, "cwd": cwd, "cwd_listing_after": sorted(p.name for p in Path(cwd).iterdir()),
            "schema_mode": "json-schema-flag", "system_role": "system", "timed_out": rc == 124, **f}
    with LOCK:
        with open(RESULTS, "a") as fo:
            fo.write(json.dumps(line) + "\n")
    print(f"[done] {sid} rc={rc} {wall:.0f}s src={f['answer_source']} s={f['n_searches']} f={f['n_fetches']}", flush=True)
    return "done"


def batch(arm, reps, conc):
    tasks = {t["task_id"]: t for t in json.loads(TASKS.read_text())}
    jobs = [(tid, arm, r) for r in reps for tid in sorted(tasks)]
    with ThreadPoolExecutor(conc) as ex:
        list(ex.map(lambda j: one(*j, tasks), jobs))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python native/run_session.py prep | one <task_id> <arm> <repeat> | batch <arm> <repeats> <concurrency>   (set OB_CODE_WEBSEARCH)")
    cmd = sys.argv[1]
    if cmd == "prep":
        prep()
    elif cmd == "one":
        one(sys.argv[2], sys.argv[3], int(sys.argv[4]), {t["task_id"]: t for t in json.loads(TASKS.read_text())})
    elif cmd == "batch":
        batch(sys.argv[2], [int(x) for x in sys.argv[3].split(",")], int(sys.argv[4]))
