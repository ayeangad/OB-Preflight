"""Codex arm of the native-search check (mirrors ../run_session.py; see ../PREREG.md and RESULTS-codex.md).

  python run_codex.py one <task_id> <arm> <repeat>          # arm: codex-native | codex-nosearch
  python run_codex.py batch <arm> <repeats> <concurrency>   # e.g. batch codex-nosearch 1,2,3 3

One JSONL line per finished session in runs/results.jsonl. Resumable: a session id that already has a line is skipped.
Usage-limit errors are NOT written as results: the attempt is kept as raw/<sid>.attemptN.*, the "try again at" time is
logged, and the whole batch stops cleanly (re-run the same command after the reset). Other transient API errors are
retried with back-off.

Sources of facts per session:
  - stdout of `codex exec --json` (raw/<sid>.jsonl): final agent_message = the answer.
  - the session rollout Codex writes to ~/.codex/sessions/**/rollout-*-<thread_id>.jsonl, copied to raw/<sid>.rollout.jsonl
    with the account-id fields of session_meta redacted. It records the base instructions actually sent, the tool
    surface, the model, and every tool call with its input and output (web search queries, opened URLs, results).
"""
import glob, json, os, re, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path("/home/angad/Downloads/projects/ob-overnight/work/ob-repos/OB-Code-WebSearch")
sys.path.insert(0, str(REPO))
from judge import checks as facts  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
RAW = RUNS / "raw"
RESULTS = RUNS / "results.jsonl"
TASKS_PATH = HERE.parent / "runs" / "tasks.json"  # the Claude run's cached question() texts, read-only
INSTR = RUNS / "instructions"
SCHEMA_FILE = RUNS / "answer_schema.json"
SESSIONS = Path.home() / ".codex" / "sessions"
LOCK = threading.Lock()
STOP = threading.Event()

ARMS = ("codex-native", "codex-nosearch")
# Their SYSTEM prompts, unmodified (Codex has one web tool, web__run, that both searches and opens pages; the
# text's "web_search and web_fetch" is left as written -- stated deviation).
SYSTEMS = {"codex-native": facts.SYSTEM, "codex-nosearch": facts.SYSTEM_NO_SEARCH}
SCHEMA = facts.ANSWER_SCHEMA["schema"]

# Features switched off in both arms to strip Codex's agent tools down as far as the CLI allows (verified on rollouts;
# what remains is listed in RESULTS-codex.md).
DISABLE = ["multi_agent", "multi_agent_v2", "apps", "plugins", "sleep_tool", "shell_tool", "unified_exec",
           "image_generation", "view_image", "browser_use", "browser_use_external", "computer_use", "goals",
           "tool_suggest", "recommended_plugins", "hooks", "in_app_browser", "send_message_to_user_async",
           "default_mode_request_user_input"]
COMMON_CFG = ['approval_policy="never"', "skills.include_instructions=false", "include_environment_context=false",
              "include_permissions_instructions=false"]
# Only the authoritative enum: the legacy tools.web_search=true is accepted but its resolved mode (cached vs live)
# is not recorded anywhere in the rollout, so it is not passed.
WEB_CFG = {"codex-native": ['web_search="live"'], "codex-nosearch": ['web_search="disabled"']}

VOID_PAT = re.compile(r"openbenchmarks\.com|github\.com/openbenchmarks-labs|raw\.githubusercontent\.com/openbenchmarks-labs"
                      r"|huggingface\.co/datasets/openbenchmarks", re.I)
APPEAR_PAT = re.compile(r"openbenchmarks|OB-Code-WebSearch", re.I)
USAGE_LIMIT = re.compile(r"usage limit|hit your usage|purchase more credits", re.I)
RETRYABLE = re.compile(r"rate.?limit|429|5\d\d |overloaded|too many requests|stream disconnected|connection (reset|error)"
                       r"|timed out waiting|server_error|internal error", re.I)
URL_RE = re.compile(r"https?://[^\s\"'<>)\]\\]+")


def setup_files():
    INSTR.mkdir(parents=True, exist_ok=True)
    for arm, text in SYSTEMS.items():
        p = INSTR / f"{arm}.txt"
        if not p.exists() or p.read_text() != text:
            p.write_text(text)
    if not SCHEMA_FILE.exists() or json.loads(SCHEMA_FILE.read_text()) != SCHEMA:
        SCHEMA_FILE.write_text(json.dumps(SCHEMA, indent=1))


def argv_for(arm, question, cwd, last_msg_file):
    cmd = ["timeout", "600", "codex", "exec", "--json", "--skip-git-repo-check", "--sandbox", "read-only",
           "--ignore-user-config", "--strict-config", "-C", cwd, "-o", str(last_msg_file),
           "--output-schema", str(SCHEMA_FILE),
           "-c", f'model_instructions_file="{INSTR / (arm + ".txt")}"']
    for c in COMMON_CFG + WEB_CFG[arm]:
        cmd += ["-c", c]
    for f in DISABLE:
        cmd += ["--disable", f]
    return cmd + [question]


def done_ids():
    if not RESULTS.exists():
        return set()
    return {json.loads(l)["session_id"] for l in RESULTS.read_text().splitlines() if l.strip()}


def jl(path):
    out = []
    if path and Path(path).exists():
        for l in Path(path).read_text().splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    return out


def tool_names(tools, pre=""):
    out = []
    for t in tools:
        if t.get("type") == "namespace":
            out += tool_names(t.get("tools", []), t["name"] + ".")
        else:
            out.append(pre + (t.get("name") or t.get("type")))
    return out


def copy_rollout(thread_id, dest):
    """Copy this session's rollout into runs/raw, redacting account identifiers in session_meta."""
    if not thread_id:
        return False
    hits = glob.glob(str(SESSIONS / "**" / f"rollout-*{thread_id}.jsonl"), recursive=True)
    if not hits:
        return False
    with open(dest, "w") as fo:
        for l in Path(hits[0]).read_text().splitlines():
            try:
                e = json.loads(l)
            except ValueError:
                continue
            if e.get("type") == "session_meta":
                for k in ("creator_user_id", "creator_account_id"):
                    if k in e.get("payload", {}):
                        e["payload"][k] = "REDACTED"
            fo.write(json.dumps(e) + "\n")
    return True


def parse_rollout(path):
    """Facts from a rollout: base instructions, model, tool surface, injected messages, tool calls."""
    ev = jl(path)
    r = {"base_instructions": None, "model": None, "effort": None, "top_tools": None, "nested_tools": None,
         "dev_msgs": [], "user_msgs": [], "calls": [], "outputs": {}, "token_usage": None}
    for e in ev:
        p = e.get("payload") or {}
        t, pt = e.get("type"), p.get("type") if isinstance(p, dict) else None
        if t == "session_meta":
            bi = p.get("base_instructions")
            r["base_instructions"] = bi.get("text") if isinstance(bi, dict) else bi
        elif t == "turn_context":
            r["model"] = p.get("model")
            r["effort"] = p.get("effort") or p.get("reasoning_effort")
        elif pt == "additional_tools":
            r["top_tools"] = tool_names(p.get("tools", []))
            for ns in p.get("tools", []):
                for x in ns.get("tools", [ns]):
                    if x.get("name") == "exec":
                        r["nested_tools"] = re.findall(r"^### `([^`]+)`", x.get("description", ""), re.M)
        elif pt == "message" and p.get("role") in ("developer", "user"):
            txt = "".join(c.get("text", "") for c in p.get("content", []) if isinstance(c, dict))
            r["dev_msgs" if p["role"] == "developer" else "user_msgs"].append(txt)
        elif pt in ("function_call", "custom_tool_call", "web_search_call", "local_shell_call", "tool_search_call"):
            r["calls"].append(p)
        elif pt in ("function_call_output", "custom_tool_call_output"):
            out = p.get("output")
            r["outputs"][p.get("call_id")] = out if isinstance(out, str) else json.dumps(out)
        elif pt == "token_count":
            r["token_usage"] = p.get("info")
    return r


def call_text(c):
    """The model-written input of a tool call (JS source for code-mode exec, JSON args, or web_search_call action)."""
    if c.get("type") == "custom_tool_call":
        return c.get("input") or ""
    if c.get("type") == "function_call":
        return c.get("arguments") or ""
    return json.dumps(c.get("action") or c)


def web_activity(calls, outputs):
    """Web-tool use: queries, opened URLs and result text. Covers code-mode `tools.web__run({...})` and plain
    web_search_call items. Counts are approximate for code mode (entries in the JS literal)."""
    queries, opened, result_text, n_web_calls, other = [], [], [], 0, []
    for c in calls:
        txt = call_text(c)
        if n_web_calls and (c.get("name") or "") in ("wait", "functions.wait"):
            # code mode yields after ~30 s; the rest of a web__run result then arrives as a later wait() output
            result_text.append(outputs.get(c.get("call_id"), ""))
            other.append("wait")
            continue
        if c.get("type") == "web_search_call":
            n_web_calls += 1
            a = c.get("action") or {}
            if a.get("query"):
                queries.append(a["query"])
            queries += [q for q in a.get("queries") or [] if isinstance(q, str)]
            if a.get("url"):
                opened.append(a["url"])
        elif "web__run" in txt or (c.get("name") or "") in ("web__run", "web.run", "web_search"):
            n_web_calls += 1
            queries += [m[1] for m in re.findall(r"""\bq["']?\s*:\s*(["'`])((?:\\.|(?!\1).)*)\1""", txt)]
            opened += re.findall(r"""\bref_id\s*["']?\s*:\s*["'`]([^"'`]+)["'`]""", txt)
            opened += [u for u in URL_RE.findall(txt) if u not in opened]
            result_text.append(outputs.get(c.get("call_id"), ""))
        else:
            other.append(c.get("name") or c.get("type"))
    return queries, opened, "\n".join(result_text), n_web_calls, other


def leak_hits(text, tid, pat=APPEAR_PAT):
    hits = []
    for m in list(pat.finditer(text)) + list(re.finditer(re.escape(tid), text, re.I)):
        hits.append(text[max(0, m.start() - 200): m.end() + 200])
    return hits


def parse(stdout_path, rollout_path, tid, last_msg_path=None):
    ev = jl(stdout_path)
    thread_id = next((e.get("thread_id") for e in ev if e.get("type") == "thread.started"), None)
    msgs = [e["item"].get("text", "") for e in ev if e.get("type") == "item.completed"
            and (e.get("item") or {}).get("type") == "agent_message"]
    errors = [e.get("message") or (e.get("error") or {}).get("message") or json.dumps(e) for e in ev
              if e.get("type") in ("error", "turn.failed")]
    item_types = sorted({(e.get("item") or {}).get("type") for e in ev if e.get("type") == "item.completed"} - {None})
    completed = any(e.get("type") == "turn.completed" for e in ev)
    usage = next((e.get("usage") for e in reversed(ev) if e.get("type") == "turn.completed"), None)
    final = msgs[-1] if msgs else None
    last_file = Path(last_msg_path).read_text() if last_msg_path and Path(last_msg_path).exists() else None
    answer, source = None, None
    if final is not None:
        try:  # strict: the whole final message must be one JSON object
            a = json.loads(final)
            if isinstance(a, dict):
                answer, source = a, "agent_message_strict_json"
        except ValueError:
            pass
    ro = parse_rollout(rollout_path)
    queries, opened, results_txt, n_web, other = web_activity(ro["calls"], ro["outputs"])
    cited = URL_RE.findall("\n".join(msgs))
    final_text = json.dumps(answer) if answer is not None else (final or "")
    probe = "\n".join(queries + opened + cited)
    return {
        "thread_id": thread_id, "has_result": completed, "errors": errors, "item_types": item_types,
        "final_text": (final or "")[:4000], "last_msg_file_matches": (last_file is None or final is None
                                                                       or last_file.strip() == final.strip()),
        "answer": answer, "answer_source": source, "usage": usage,
        "rollout_found": Path(rollout_path).exists() if rollout_path else False,
        "model": ro["model"], "effort": ro["effort"], "base_instructions": ro["base_instructions"],
        "top_tools": ro["top_tools"], "nested_tools": ro["nested_tools"],
        "dev_msg_heads": [m[:80] for m in ro["dev_msgs"]], "user_msg_heads": [m[:80] for m in ro["user_msgs"]],
        "tool_calls": [c.get("name") or c.get("type") for c in ro["calls"]],
        "n_web_calls": n_web, "queries": queries, "opened_urls": opened, "cited_urls": cited,
        "n_searches": len(queries), "n_opens": len(opened), "other_tools": sorted(set(other)),
        # a spawned sub-agent has its own rollout, which is not copied: its web use would be unlogged
        "spawned": [n for n in (c.get("name") or "" for c in ro["calls"]) if "spawn" in n or "followup_task" in n]
        + [m for c in ro["calls"] for m in re.findall(r"tools\.(\w*spawn\w*|\w*followup_task\w*)", call_text(c))],
        # PREREG-style void, adapted to what Codex logs: any query / opened URL / cited URL that touches a leak
        # source or contains this ticket's task_id.
        "leak_void_hits": [s for s in (queries + opened + cited) if VOID_PAT.search(s) or tid.lower() in s.lower()],
        "leak_search_appearances": leak_hits(results_txt, tid),
        "leak_query_hits": [q for q in queries if APPEAR_PAT.search(q) or tid.lower() in q.lower()],
        "leak_cited": len(leak_hits(final_text + "\n" + "\n".join(cited), tid)),
        "leak_any_probe": bool(APPEAR_PAT.search(probe)),
    }


def one(tid, arm, rep, tasks):
    sid = f"{tid}__{arm}__r{rep}"
    if STOP.is_set() or sid in done_ids():
        return "skip"
    t = tasks[tid]
    RAW.mkdir(parents=True, exist_ok=True)
    attempt, backoff = 0, 60
    while True:
        attempt += 1
        out, err, last = RAW / f"{sid}.jsonl", RAW / f"{sid}.stderr", RAW / f"{sid}.last.txt"
        roll = RAW / f"{sid}.rollout.jsonl"
        for p in (last, roll):
            p.unlink(missing_ok=True)
        cwd = tempfile.mkdtemp(prefix="obcodex-")
        cmd = argv_for(arm, t["question"], cwd, last)
        t0 = time.time()
        with open(out, "w") as fo, open(err, "w") as fe:
            rc = subprocess.run(cmd, cwd=cwd, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL).returncode
        wall = time.time() - t0
        tid_thread = next((e.get("thread_id") for e in jl(out) if e.get("type") == "thread.started"), None)
        copy_rollout(tid_thread, roll)
        f = parse(out, roll, tid, last)
        err_text = " ".join(f["errors"]) + " " + err.read_text()[-2000:]
        if rc != 124 and not f["has_result"] and USAGE_LIMIT.search(err_text):
            for p in (out, err, last, roll):
                if p.exists():
                    p.rename(RAW / f"{sid}.attempt{attempt}{''.join(p.suffixes)}")
            m = re.search(r"try again at ([^.\"]+)", err_text)
            print(f"[usage-limit] {sid}: plan usage limit hit (try again at {m.group(1) if m else '?'}); "
                  f"stopping batch, no result line written", flush=True)
            STOP.set()
            return "usage-limit"
        retry = rc != 124 and not f["has_result"] and (RETRYABLE.search(err_text) or not f["errors"])
        if retry and attempt < 6:
            for p in (out, err, last, roll):
                if p.exists():
                    p.rename(RAW / f"{sid}.attempt{attempt}{''.join(p.suffixes)}")
            print(f"[retry] {sid} attempt {attempt} rc={rc} err={err_text[:200]!r}; sleeping {backoff}s", flush=True)
            time.sleep(backoff)
            backoff = min(backoff * 2, 900)
            continue
        break
    line = {"session_id": sid, "argv": cmd, "task_id": tid, "arm": arm, "repeat": rep, "rc": rc,
            "wall_s": round(wall, 1), "attempts": attempt, "cwd": cwd,
            "cwd_listing_after": sorted(p.name for p in Path(cwd).iterdir()),
            "schema_mode": "output-schema-flag", "system_role": "model_instructions_file",
            "timed_out": rc == 124, **f}
    with LOCK:
        with open(RESULTS, "a") as fo:
            fo.write(json.dumps(line) + "\n")
    print(f"[done] {sid} rc={rc} {wall:.0f}s src={f['answer_source']} web={f['n_web_calls']} "
          f"q={f['n_searches']} open={f['n_opens']} model={f['model']}", flush=True)
    return "done"


def batch(arm, reps, conc):
    assert arm in ARMS, arm
    setup_files()
    tasks = {t["task_id"]: t for t in json.loads(TASKS_PATH.read_text())}
    assert len(tasks) == 30
    jobs = [(tid, arm, r) for r in reps for tid in sorted(tasks)]
    with ThreadPoolExecutor(conc) as ex:
        res = list(ex.map(lambda j: one(*j, tasks), jobs))
    print({k: res.count(k) for k in set(res)}, flush=True)
    if STOP.is_set():
        sys.exit(3)


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "one":
        setup_files()
        one(sys.argv[2], sys.argv[3], int(sys.argv[4]), {t["task_id"]: t for t in json.loads(TASKS_PATH.read_text())})
    elif c == "batch":
        batch(sys.argv[2], [int(x) for x in sys.argv[3].split(",")], int(sys.argv[4]))
