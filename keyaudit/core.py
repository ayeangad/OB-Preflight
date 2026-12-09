"""keyaudit: single-edit mutants of each answer key's gold_code, graded offline by the vendored upstream grader along
upstream's selftest path (harness/answer.py:345-358): judge.checks.record(src) -> _sent_call(requests[0]) ->
judge.grade.grade(row, answer). A mutant the grader accepts is a witness."""
from __future__ import annotations

import argparse, ast, copy, importlib.util, itertools, json, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

VENDOR = Path(__file__).resolve().parent.parent / "vendor" / "ob-code-websearch-c44ebea373db0fa054203b69084228154f035f39"
SNAPSHOT, FIX = "223185d7423bf465ea44d3456dfccfc2fc790a45", "e9f482c"
METHODS, REPL = ("GET", "POST", "PUT", "PATCH", "DELETE"), "keyauditx"
CLASSES = ("header", "route", "route_slot", "key_field", "payload_preserve", "query", "body_other")
_n = itertools.count()


def norm(s): return re.sub(r"[^a-z0-9]", "", str(s).lower())


# ---------------- grader: upstream files, loaded unmodified under unique names so two commits can coexist
def load_judge(judge_dir: Path, sent_call_file: Path):
    name, mods = f"keyaudit_judge_{next(_n)}", {}
    for sub in ("__init__", "checks", "grade"):
        f = judge_dir / f"{sub}.py"
        if not f.exists():
            continue
        full = name if sub == "__init__" else f"{name}.{sub}"
        kw = {"submodule_search_locations": [str(judge_dir)]} if sub == "__init__" else {}
        spec = importlib.util.spec_from_file_location(full, f, **kw)
        mods[sub] = sys.modules[full] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mods[sub])
    text = sent_call_file.read_text()  # _sent_call's own source text; its module needs packages not vendored
    node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == "_sent_call")
    ns: dict = {}
    exec(ast.get_source_segment(text, node), ns)
    g = mods.get("grade")
    grade = (lambda row, ans: g.grade(row, ans)) if g else (lambda row, ans: mods["checks"].grade(row["retrieval_key"]["accepted"], ans))
    return {"checks": mods["checks"], "sent_call": ns["_sent_call"], "grade": grade}


def verdict(J, row, src):
    rec = J["checks"].record(src)
    if not rec["requests"]:  # upstream retries recordings that sent nothing (timeouts under load)
        rec = J["checks"].record(src)
    if not rec["requests"]:
        return {"verdict": "no_request", "error": rec.get("error")}
    call = J["sent_call"](rec["requests"][0])
    return {"verdict": "accepted" if J["grade"](row, json.dumps(call)) else "rejected", "sent": call}


# ---------------- mutator: AST edits of the one httpx.<verb>(url, headers=, json=, params=) call
def find_call(tree):
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name) and n.func.value.id == "httpx" and n.func.attr.upper() in METHODS]
    if len(calls) != 1:
        raise ValueError(f"expected one httpx.<verb>() call, found {len(calls)}")
    if not calls[0].args or not isinstance(calls[0].args[0], (ast.JoinedStr, ast.Constant)):
        raise ValueError("URL is not a literal or f-string first argument")
    return calls[0]


def kw(call, name): return next((k.value for k in call.keywords if k.arg == name), None)


def url_parts(call):
    """(prefix f-string nodes, literal tail) of the URL; the tail holds path and query."""
    u = call.args[0]
    if isinstance(u, ast.Constant):
        return [], u.value
    *pre, last = u.values
    if not isinstance(last, ast.Constant) or not all(isinstance(v, ast.FormattedValue) for v in pre):
        raise ValueError("URL f-string is not {BASE}/literal")
    return pre, last.value


def set_url(call, pre, lit): call.args[0] = ast.JoinedStr([*pre, ast.Constant(lit)]) if pre else ast.Constant(lit)


def new_value(v):
    """A value that stays different under the grader's normalization (case, punctuation, date-with-time prefix)."""
    if isinstance(v, bool): return not v
    if isinstance(v, (int, float)): return v + 1
    if m := re.match(r"^(\d{4})(-\d\d-\d\d.*)$", v): return f"{int(m[1]) + 1}{m[2]}"
    if re.fullmatch(r"-?\d+", v): return str(int(v) + 1)
    if m := re.fullmatch(r"(-?\d+)\.(\d+)", v): return f"{int(m[1]) + 1}.{m[2]}"
    return REPL


def body_nodes(node, path=()):
    """(path, node, is_key) for every dict key (any depth, dicts in lists too) and every scalar."""
    if isinstance(node, ast.Dict):
        for k, v in zip(node.keys, node.values):
            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                yield path + (k.value,), v, True
                yield from body_nodes(v, path + (k.value,))
    elif isinstance(node, (ast.List, ast.Tuple)):
        for i, e in enumerate(node.elts):
            yield from body_nodes(e, path + (i,))
    elif isinstance(node, ast.Constant) and isinstance(node.value, (str, int, float, bool)):
        yield path, node, False


def at(node, path):
    for p in path:
        node = node.elts[p] if isinstance(p, int) else node.values[[k.value for k in node.keys].index(p)]
    return node


def pstr(path): return ".".join(f"[{p}]" if isinstance(p, int) else p for p in path).replace(".[", "[") or "<root>"


def mutants(src):
    tree = ast.parse(src)
    call, out = find_call(tree), []

    def emit(op, name, change, edit):
        t = copy.deepcopy(tree)
        edit(find_call(t))
        out.append({"operator": op, "name": name, "change": change, "source": ast.unparse(ast.fix_missing_locations(t)) + "\n"})

    def drop_key(d, key):
        keep = [(k, v) for k, v in zip(d.keys, d.values) if not (isinstance(k, ast.Constant) and str(k.value).lower() == key.lower())]
        d.keys, d.values = [k for k, _ in keep], [v for _, v in keep]

    if (body := kw(call, "json")) is not None:
        for path, node, is_key in list(body_nodes(body)):
            name = next((p for p in reversed(path) if isinstance(p, str)), "")
            if is_key:
                emit("drop_body_field", name, f"drop body {pstr(path)} (was {ast.unparse(node)})",
                     lambda c, p=path: drop_key(at(kw(c, "json"), p[:-1]), p[-1]))
            else:
                nv = new_value(node.value)
                emit("change_value", name, f"body {pstr(path)}: {node.value!r} -> {nv!r}",
                     lambda c, p=path, nv=nv: setattr(at(kw(c, "json"), p), "value", nv))
    if isinstance(params := kw(call, "params"), ast.Dict):
        for k, v in zip(params.keys, params.values):
            emit("drop_query_param", k.value, f"drop params {k.value} (was {ast.unparse(v)})", lambda c, k=k.value: drop_key(kw(c, "params"), k))
            if isinstance(v, ast.Constant):
                nv = new_value(v.value)
                emit("change_value", k.value, f"params {k.value}: {v.value!r} -> {nv!r}",
                     lambda c, k=k.value, nv=nv: setattr(at(kw(c, "params"), (k,)), "value", nv))
    pre, lit = url_parts(call)
    path, _, query = lit.partition("?")
    pairs = query.split("&") if query else []

    def with_url(segs, prs): return lambda c: set_url(c, pre, "/".join(segs) + ("?" + "&".join(prs) if prs else ""))
    for i, pair in enumerate(pairs):
        name, eq, val = pair.partition("=")
        emit("drop_query_param", name, f"drop query {pair}", with_url(path.split("/"), pairs[:i] + pairs[i + 1:]))
        if eq:
            emit("change_value", name, f"query {name}: {val!r} -> {new_value(val)!r}",
                 with_url(path.split("/"), pairs[:i] + [f"{name}={new_value(val)}"] + pairs[i + 1:]))
    segs = path.split("/")
    for i, s in enumerate(segs):
        if name := s.split("(")[0]:
            new = segs[:i] + [REPL + s[len(name):]] + segs[i + 1:]
            emit("change_path_segment", name, f"path segment {sum(1 for x in segs[:i] if x)}: {s!r} -> {new[i]!r}", with_url(new, pairs))
    method = call.func.attr.upper()
    for m in METHODS:
        if m != method:
            def to(c, m=m):
                c.func.attr, c.args = "request", [ast.Constant(m), *c.args]
            emit("change_method", method, f"method {method} -> {m}", to)
    if isinstance(h := kw(call, "headers"), ast.Dict) and any(isinstance(k, ast.Constant) and str(k.value).lower() == "authorization" for k in h.keys):
        emit("drop_auth_header", "Authorization", "drop header Authorization", lambda c: drop_key(kw(c, "headers"), "authorization"))
    return out


# ---------------- classification (per mutant, accepted or not)
def starter_names(src):
    """Body and query names the starter already sends (read statically from its httpx call)."""
    try:
        call = find_call(ast.parse(src))
        names = {p[-1] for p, _, k in body_nodes(kw(call, "json")) if k} if kw(call, "json") is not None else set()
        names |= {k.value for k in (kw(call, "params").keys if isinstance(kw(call, "params"), ast.Dict) else [])}
        q = url_parts(call)[1].partition("?")[2]
        return {norm(n) for n in names} | {norm(p.split("=")[0]) for p in q.split("&") if p}
    except (ValueError, SyntaxError):
        return set()


def classify(m, row, gold_path, starter):
    keys = row["retrieval_key"]["accepted"]
    if m["operator"] == "drop_auth_header":
        return "header"
    if m["operator"] == "change_method":
        return "route"
    if m["operator"] == "change_path_segment":
        segs = [s for s in gold_path.split("/") if s]
        j = int(m["change"].split()[2].rstrip(":")) - (1 if segs[:1] == ["api"] else 0)
        for r in keys:
            raw = [s for s in r["address"].split("?")[0].split("/") if s]
            raw = raw[1:] if raw[:1] == ["api"] else raw
            if len(raw) == len(segs) - (1 if segs[:1] == ["api"] else 0) and 0 <= j < len(raw):
                s = raw[j].split("(")[0]
                if "{" in s or re.fullmatch(r"v\d+(\.\d+)?", s):
                    return "route_slot"
        return "route"
    n, listed = norm(m["name"]), set()
    for r in keys:
        listed |= {norm(f.split("=")[0]) for f in r.get("fields") or []} | {norm(w) for w in r.get("with") or []}
        rq = r.get("required_query") or {}
        listed |= {norm(k) for k in (rq if isinstance(rq, dict) else [str(rq).split("=")[0]])}
    if n in listed:
        return "key_field"
    if n in starter:
        return "payload_preserve"
    return "query" if m["operator"] == "drop_query_param" or m["change"].startswith(("query", "params")) else "body_other"


def audit(rows, J, workers=6):
    with ThreadPoolExecutor(workers) as pool:
        out = []
        for row in rows:
            gold = verdict(J, row, row["gold_code"])
            r = {"task_id": row["task_id"], "gold": gold["verdict"], "mutants": []}
            try:
                ms = mutants(row["gold_code"])
                r["identity"] = pool.submit(verdict, J, row, ast.unparse(ast.parse(row["gold_code"])) + "\n")
            except (ValueError, SyntaxError) as e:
                r["skipped"] = str(e)
                out.append(r)
                continue
            futs, starter = [pool.submit(verdict, J, row, m["source"]) for m in ms], starter_names(row.get("starter_code") or "")
            for m, f in zip(ms, futs):
                m.update(f.result())
                m["class"] = classify(m, row, gold.get("sent", {}).get("path", "").split("?")[0], starter)
            r["identity"], r["mutants"] = r["identity"].result()["verdict"], ms
            out.append(r)
    return {"rows": out, "table": table(out)}


def table(rows):
    t = {c: {"graded": 0, "accepted": 0, "no_request": 0, "rows": set()} for c in CLASSES}
    for r in rows:
        for m in r["mutants"]:
            e = t[m["class"]]
            if m["verdict"] == "no_request":
                e["no_request"] += 1
                continue
            e["graded"] += 1
            if m["verdict"] == "accepted":
                e["accepted"] += 1
                e["rows"].add(r["task_id"])
    return {c: {**e, "rows": len(e["rows"]), "rate": round(e["accepted"] / e["graded"], 3) if e["graded"] else None} for c, e in t.items()}


# ---------------- sanity check (not held-out): e9f482c^ graded with its own judge; which witnesses did e9f482c close?
def git_tree(repo, sha, dest: Path):
    show = lambda p: subprocess.run(["git", "-C", repo, "show", f"{sha}:{p}"], capture_output=True, text=True)
    for p in ("judge/__init__.py", "judge/checks.py", "harness/obkit.py", "harness/answer.py", "data/questions.jsonl"):
        if (s := show(p)).returncode == 0:
            (dest / p).parent.mkdir(parents=True, exist_ok=True)
            (dest / p).write_text(s.stdout)
    sc = next(f for f in (dest / "harness/answer.py", dest / "harness/obkit.py") if f.exists() and "def _sent_call" in f.read_text())
    return load_judge(dest / "judge", sc), load_rows(dest / "data/questions.jsonl")


def sanity(repo, workers=6):
    with tempfile.TemporaryDirectory() as tmp:
        (Jo, old), (Jn, new) = git_tree(repo, SNAPSHOT, Path(tmp, "o")), git_tree(repo, FIX, Path(tmp, "n"))
        new = {r["task_id"]: r for r in new}
        res = {"label": "sanity check, not held-out", "snapshot": SNAPSHOT, "fix": FIX, "literal": audit(old, Jo, workers), "rows": []}
        for ro in (r for r in old if r != new.get(r["task_id"])):
            rn = new[ro["task_id"]]
            e = {"task_id": ro["task_id"], "gold_old_under_new": verdict(Jn, rn, ro["gold_code"])["verdict"], "closed": []}
            golds = {"old gold": ro["gold_code"]} | ({"new gold": rn["gold_code"]} if rn["gold_code"] != ro["gold_code"] else {})
            for which, src in golds.items():
                if verdict(Jn, rn, src)["verdict"] != "accepted":
                    continue  # its mutants would be "closed" only because the gold itself is
                for m in mutants(src):
                    if m["operator"] != "drop_auth_header" and verdict(Jo, ro, m["source"])["verdict"] == "accepted" \
                            and verdict(Jn, rn, m["source"])["verdict"] == "rejected":
                        e["closed"].append(f"{m['change']} ({which})")
            e["closed"] = sorted(set(e["closed"]))
            res["rows"].append(e)
    return res


# ---------------- report and CLI
def load_rows(p): return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]


def summary(run, san):
    acc = [m for r in run["rows"] for m in r["mutants"] if m["verdict"] == "accepted"]
    kf = [m for m in acc if m["class"] == "key_field" and m["operator"] == "change_value"]
    ver = sum(m["class"] == "route_slot" and bool(re.search(r"'v\d+'", m["change"])) for m in acc)
    L = ["# keyaudit summary", "", f"Vendored OB-Code-WebSearch `c44ebea`, public split ({len(run['rows'])} rows). Each mutant is "
         "graded offline by the vendored grader along upstream's selftest path: `judge.checks.record` -> `_sent_call` "
         "(`harness/answer.py:337`) -> `judge.grade.grade`. Accepted = the grader passes a wrong answer.", "",
         f"Gold accepted: {sum(r['gold'] == 'accepted' for r in run['rows'])}/{len(run['rows'])}; AST round-trip control "
         f"grades as gold: {sum(r.get('identity') == r['gold'] for r in run['rows'])}/{len(run['rows'])}; skipped rows: "
         f"{[r['task_id'] for r in run['rows'] if 'skipped' in r]}.", "",
         "| class | graded mutants | accepted | acceptance rate | rows with an accepted mutant | no request |", "|---|---:|---:|---:|---:|---:|"]
    L += [f"| {c} | {e['graded']} | {e['accepted']} | {e['rate']} | {e['rows']} | {e['no_request']} |" for c, e in run["table"].items()]
    L += ["", "Classes: `header` dropped Authorization (documented gap, judge/README.md:16); `route` method or a literal path "
          "segment; `route_slot` a path segment the key writes as `{placeholder}` or `v<N>`; `key_field` a body/query name "
          "listed in the key's `fields`/`required_query`/`with` (an accepted one is a defect unless the key lists the name "
          "only and the value is the caller's); `payload_preserve` a name the starter already sends and the key does not list; "
          "`query` other query params; `body_other` other body fields.", "",
          f"Of the {run['table']['key_field']['accepted']} accepted `key_field` mutants, {len(kf)} change a value (the key lists "
          f"those names without a value) and {run['table']['key_field']['accepted'] - len(kf)} drop a listed field. Of the "
          f"{run['table']['route_slot']['accepted']} accepted `route_slot` mutants, {ver} replace a `v<N>` version segment (any "
          "text passes there; judge/README.md does not say so) and the rest a `{placeholder}` (by design).", "",
          "## Accepted mutants by row", ""]
    for r in run["rows"]:
        acc = [m for m in r["mutants"] if m["verdict"] == "accepted" and m["class"] != "header"]
        if acc:
            L.append(f"- **{r['task_id']}**: " + "; ".join(f"[{m['class']}] `{m['change']}`" for m in acc))
    lt = san["literal"]["table"]
    L += ["", "## Sanity check (not held-out)", "", f"Snapshot `{SNAPSHOT}` (= `{FIX}^`) graded with the judge at that "
          "commit. The 6 rows changed in `e9f482c` were seen while designing this, so this is a sanity check only. "
          f"Literal snapshot run: {sum(e['graded'] for e in lt.values())} graded mutants, "
          f"{sum(e['accepted'] for e in lt.values())} accepted. Closed = accepted at snapshot, rejected at `e9f482c` "
          "(mutants of a gold `e9f482c` itself rejects are not counted per mutant). Where `e9f482c` also changed the gold, "
          "mutants of both golds are tried. \"none\" means the fix sits on an alternate right call the gold does not "
          "use, which no single edit of the gold reaches.", "",
          "| row | snapshot gold under e9f482c key | witnesses the fix closed |", "|---|---|---|"]
    L += [f"| {e['task_id']} | {e['gold_old_under_new']} | {'; '.join(f'`{c}`' for c in e['closed']) or 'none'} |" for e in san["rows"]]
    n = sum(bool(e["closed"]) or e["gold_old_under_new"] == "rejected" for e in san["rows"])
    return "\n".join(L + ["", f"{n} of {len(san['rows'])} rows show a witness (a mutant, or the snapshot gold itself) that the fix closed.", ""])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="keyaudit")
    ap.add_argument("cmd", choices=("run", "sanity", "summary"))
    ap.add_argument("--questions", default=str(VENDOR / "data/questions.jsonl"))
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[2] / "work/ob-repos/OB-Code-WebSearch"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--run", default="reports/keyaudit.json")
    ap.add_argument("--sanity", default="reports/keyaudit-sanity.json")
    a = ap.parse_args(argv)
    if a.cmd == "summary":
        out = summary(json.loads(Path(a.run).read_text()), json.loads(Path(a.sanity).read_text()))
    else:
        res = audit(load_rows(a.questions), load_judge(VENDOR / "judge", VENDOR / "harness/answer.py")) if a.cmd == "run" else sanity(a.repo)
        out = json.dumps(res, indent=1, default=str) + "\n"
    Path(a.out).write_text(out)
    print(f"wrote {a.out}")
