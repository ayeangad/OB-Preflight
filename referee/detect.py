"""Unit-level detectors. Each one runs unchanged on the vendor's PR code and on every incumbent unit at HEAD, so a
finding's precedent is the same detector firing on incumbent code."""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass

from .units import Unit, eval_num

FETCH_WORDS = ("fetch", "read_page", "extract", "contents", "page", "scrape", "read")
COUNT_KEYS = {"num", "count", "limit", "max_results", "numresults", "maxresults", "searchcount", "top_k", "size",
              "num_results", "topk"}
CAP_KEYS = re.compile(r"(?i)max_?chars|source_max_chars|snippet.*len|max_tokens|maxchars|max_characters")
CONTENT_FIELDS = {"content", "raw_content", "text", "markdown", "full_text", "body", "page_content"}
COST_HOOKS = ("price_usd", "reported_cost", "actual_cost", "cost_cents", "credits_charged", "creditsused",
              "credits_consumed", "billing", "cost_usd")
RAW_CLIENTS = ("httpx.post", "httpx.get", "httpx.Client", "httpx.AsyncClient", "requests.post", "requests.get",
               "requests.request", "urllib.request.urlopen", "urlopen")
POSTPROC = re.compile(r"(?i)extract|llm|model|complete|chat|respon|summar|rerank|classif")
CACHE_FIELDS = re.compile(r"read_from|cache_hit|from_cache|\bcached\b|x-cache|cache_status")
ENV_URL = re.compile(r"(?i)(URL|ENDPOINT|BASE|HOST|ORIGIN)")
GATEWAY = re.compile(r"(?i)execute-api\.[a-z0-9-]+\.amazonaws\.com|\.run\.app|\.modal\.run|herokuapp\.com|ngrok|"
                     r"\.vercel\.app|workers\.dev|\.azurewebsites\.net|\.cloudfunctions\.net|\.onrender\.com|"
                     r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b|localhost")


@dataclass
class Req:
    line: int
    role: str
    func: str
    timeouts: list[float]
    implicit: bool
    expr: str


def call_name(call: ast.Call) -> str:
    f = call.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return ""


def dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return dotted(node.value) + "." + node.attr
    return ""


def _parents(unit: Unit) -> dict[ast.AST, ast.AST]:
    par: dict[ast.AST, ast.AST] = {}
    for node in unit.nodes:
        for p in ast.walk(node):
            for c in ast.iter_child_nodes(p):
                par[c] = p
    return par


def _func_of(node: ast.AST, par: dict) -> ast.AST | None:
    while node in par:
        node = par[node]
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return node
    return None


def role_of(name: str) -> str:
    low = name.lower()
    if low.startswith("parse") and not any(w in low for w in ("page", "extract")):
        return "search"
    return "fetch" if any(w in low for w in FETCH_WORDS) else "search"


def num_values(expr: ast.AST, consts) -> list[float]:
    v = eval_num(expr, consts)
    if v is not None:
        return [float(v)]
    if isinstance(expr, ast.IfExp):
        return num_values(expr.body, consts) + num_values(expr.orelse, consts)
    if isinstance(expr, ast.Call):
        if call_name(expr) == "get" and len(expr.args) >= 2:
            return num_values(expr.args[1], consts)
        out: list[float] = []
        for a in expr.args:
            out += num_values(a, consts)
        return out
    return []


def requests_in(unit: Unit, request_funcs: tuple[str, ...], tuple_request: bool,
                default: float | None) -> list[Req]:
    par = _parents(unit)
    out: list[Req] = []
    for node in unit.walk():
        if isinstance(node, ast.Call):
            kw = {k.arg: k.value for k in node.keywords if k.arg}
            name = call_name(node)
            if "timeout" in kw:
                fn = _func_of(node, par)
                vals = num_values(kw["timeout"], unit.consts)
                out.append(Req(node.lineno, role_of(fn.name if fn else name), fn.name if fn else "<module>", vals,
                               False, ast.unparse(kw["timeout"])))
            elif name in request_funcs and not any(k.arg is None for k in node.keywords):
                fn = _func_of(node, par)
                if name == "get" and not (node.args and _looks_url(node.args[0])):
                    continue
                if name in ("post", "get") and not isinstance(node.func, ast.Attribute):
                    continue
                if isinstance(node.func, ast.Attribute) and dotted(node.func.value) in ("os.environ", "environ"):
                    continue
                out.append(Req(node.lineno, role_of(fn.name if fn else name), fn.name if fn else "<module>",
                               [default] if default is not None else [], True, "(none)"))
        if tuple_request and isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple) \
                and len(node.value.elts) == 6 and _looks_url(node.value.elts[1]):
            fn = _func_of(node, par)
            t = node.value.elts[5]
            out.append(Req(t.lineno, "search", fn.name if fn else "<module>", num_values(t, unit.consts), False,
                           ast.unparse(t)))
    return out


def _looks_url(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.startswith("http")
    if isinstance(node, ast.JoinedStr):
        return True
    return isinstance(node, ast.Name) and ("URL" in node.id.upper() or "ENDPOINT" in node.id.upper())


def count_settings(unit: Unit) -> list[dict]:
    """Result-count keys in request dicts, per function that sends a request."""
    out = []
    for fn in unit.functions():
        dicts = [d for d in ast.walk(fn) if isinstance(d, ast.Dict)]
        for d in dicts:
            for k, v in zip(d.keys, d.values):
                if isinstance(k, ast.Constant) and isinstance(k.value, str) and k.value.lower() in COUNT_KEYS:
                    out.append({"line": k.lineno, "func": fn.name, "key": k.value, "value": ast.unparse(v),
                                "int": v.value if isinstance(v, ast.Constant) and isinstance(v.value, int) else None})
    return out


def no_count_requests(unit: Unit, reqs: list[Req]) -> list[dict]:
    """Search requests whose function sends no result-count key at all."""
    counts = {c["func"] for c in count_settings(unit)}
    seen, out = set(), []
    for r in reqs:
        if r.role == "search" and r.func not in counts and r.func not in seen and r.func != "<module>":
            seen.add(r.func)
            out.append({"line": r.line, "func": r.func})
    return out


def literal_caps(unit: Unit) -> list[dict]:
    """`x[:N]` with a literal N >= 100 that feeds a request or a returned value (not an error message)."""
    par = _parents(unit)
    out = []
    for node in unit.walk():
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice) and node.slice.lower is None \
                and isinstance(node.slice.upper, ast.Constant) and isinstance(node.slice.upper.value, int) \
                and node.slice.upper.value >= 100:
            p, skip = node, False
            while p in par:
                p = par[p]
                if isinstance(p, (ast.JoinedStr, ast.Raise)) or (isinstance(p, ast.Call) and
                                                                re.search(r"Error|Exception", call_name(p))):
                    skip = True
                    break
                if isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    break
            if not skip:
                out.append({"line": node.lineno, "n": node.slice.upper.value, "expr": ast.unparse(node.value)})
    return out


def cap_settings(unit: Unit) -> list[dict]:
    out = []
    for node in unit.walk():
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and isinstance(k.value, str) and CAP_KEYS.search(k.value):
                    out.append({"line": k.lineno, "key": k.value, "value": ast.unparse(v)})
    return out


def snippet_from_content(unit: Unit) -> list[dict]:
    out = []
    for node in unit.walk():
        if isinstance(node, ast.Call) and call_name(node) == "hit" and len(node.args) >= 3:
            fields = {c.args[0].value for c in ast.walk(node.args[2]) if isinstance(c, ast.Call)
                      and call_name(c) == "get" and c.args and isinstance(c.args[0], ast.Constant)}
            hit_fields = sorted(f for f in fields if isinstance(f, str) and f.lower() in CONTENT_FIELDS)
            if hit_fields:
                out.append({"line": node.lineno, "fields": hit_fields, "expr": ast.unparse(node.args[2])})
    return out


def fetch_objective(unit: Unit) -> list[dict]:
    """A fetch that sends the agent's objective, so the page comes back query-focused."""
    out = []
    for fn in unit.functions():
        if role_of(fn.name) != "fetch":
            continue
        for node in ast.walk(fn):
            target = None
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Subscript) for t in node.targets):
                target = node.value
            elif isinstance(node, ast.Dict):
                for v in node.values:
                    if any(isinstance(n, ast.Name) and n.id in ("objective", "purpose", "query") for n in ast.walk(v)):
                        out.append({"line": v.lineno, "expr": ast.unparse(v)})
            if target is not None and any(isinstance(n, ast.Name) and n.id in ("objective", "purpose")
                                          for n in ast.walk(target)):
                out.append({"line": node.lineno, "expr": ast.unparse(node)})
    return out


def retry_loops(unit: Unit) -> list[dict]:
    out = []
    for node in unit.walk():
        if isinstance(node, (ast.For, ast.While)):
            if any(isinstance(c, ast.Call) and call_name(c) == "sleep" for c in ast.walk(node)):
                out.append({"line": node.lineno, "kind": "poll/retry loop"})
        if isinstance(node, ast.Call):
            for k in node.keywords:
                if k.arg in ("retries", "max_retries", "attempts", "max_attempts"):
                    out.append({"line": node.lineno, "kind": f"{k.arg}={ast.unparse(k.value)}"})
    return out


def raw_http(unit: Unit) -> list[dict]:
    out = []
    for node in unit.walk():
        if isinstance(node, ast.Call):
            d = dotted(node.func)
            if d in RAW_CLIENTS or d.startswith("httpx.") and d.split(".")[-1] in ("post", "get", "Client"):
                out.append({"line": node.lineno, "call": d})
    return out


def wallclock_latency(unit: Unit) -> list[dict]:
    """latency_ms taken from our own clock, and whether the timed span contains a model/post-processing call."""
    out = []
    for fn in unit.functions():
        timers: dict[str, int] = {}
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) \
                    and dotted(node.value.func) in ("time.perf_counter", "time.monotonic", "perf_counter", "monotonic"):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        timers[t.id] = node.lineno
        if not timers:
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.keyword) and node.arg == "latency_ms":
                used = [n.id for n in ast.walk(node.value) if isinstance(n, ast.Name) and n.id in timers]
                clock = any(isinstance(c, ast.Call) and dotted(c.func).endswith(("perf_counter", "monotonic"))
                            for c in ast.walk(node.value))
                if not used and not clock:
                    continue
                start = min(timers[u] for u in used) if used else fn.lineno
                end = node.value.lineno
                inside = sorted({(c.lineno, dotted(c.func) or call_name(c)) for c in ast.walk(fn)
                                 if isinstance(c, ast.Call) and start < c.lineno < end
                                 and POSTPROC.search(dotted(c.func) or call_name(c))
                                 and not re.search(r"(?i)latency|time\.|connect_ms", dotted(c.func) or "")})
                out.append({"line": end, "start": start, "postproc": [{"line": l, "call": c} for l, c in inside]})
    return out


def answer_kwargs(unit: Unit, func: str) -> list[dict]:
    out = []
    for node in unit.walk():
        if isinstance(node, ast.Call) and call_name(node) == func and isinstance(node.func, ast.Attribute):
            out.append({"line": node.lineno, "kwargs": sorted(k.arg for k in node.keywords if k.arg)})
    return out


def env_reads(unit: Unit) -> list[dict]:
    out = []
    for node in unit.walk():
        name = None
        if isinstance(node, ast.Subscript) and dotted(node.value) in ("os.environ", "environ") \
                and isinstance(node.slice, ast.Constant):
            name = node.slice.value
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[-1] if call_name(node) in
                                                                      ("require_secret", "secret_value") else node.args[0],
                                                                      ast.Constant):
            cn, d = call_name(node), dotted(node.func)
            arg = node.args[-1] if cn in ("require_secret", "secret_value") else node.args[0]
            if d in ("os.environ.get", "os.getenv", "environ.get") or cn in ("env", "key", "require_secret",
                                                                              "secret_value", "getenv"):
                name = arg.value
        if isinstance(name, str) and re.fullmatch(r"[A-Z][A-Z0-9_]+", name):
            out.append({"line": node.lineno, "name": name})
    return out


def env_urls(unit: Unit) -> list[dict]:
    return [e for e in env_reads(unit) if ENV_URL.search(e["name"]) and not e["name"].endswith(("_KEY", "_TOKEN"))]


def url_constants(unit: Unit) -> list[dict]:
    out = []
    for node in unit.walk():
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.match(r"https?://", node.value):
            out.append({"line": node.lineno, "url": node.value})
    return out


def gateway_hosts(unit: Unit) -> list[dict]:
    return [u for u in url_constants(unit) if GATEWAY.search(u["url"]) and "example" not in u["url"]]


def cost_hooks(unit: Unit) -> list[dict]:
    out, seen = [], set()
    for node in unit.walk():
        word = None
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.lower() in COST_HOOKS:
            word = node.value
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in ("reported_cost", "actual_cost"):
            word = node.name
        if word and (node.lineno, word) not in seen:
            seen.add((node.lineno, word))
            out.append({"line": node.lineno, "hook": word})
    return out


def zero_on_empty(unit: Unit) -> list[dict]:
    """Billing that drops to zero for an empty or not-found reply."""
    out = []
    for node in unit.walk():
        if isinstance(node, ast.IfExp) and isinstance(node.orelse, ast.Constant) and node.orelse.value == 0 \
                and isinstance(node.body, ast.Constant) and node.body.value not in (0, None):
            out.append({"line": node.lineno, "expr": ast.unparse(node)})
        if isinstance(node, ast.Call):
            for k in node.keywords:
                if k.arg in ("cost_units", "cost_usd", "cost", "billed") and isinstance(k.value, ast.Constant) \
                        and k.value.value == 0:
                    out.append({"line": node.lineno, "expr": f"{k.arg}={k.value.value}"})
    return out


def local_credits(unit: Unit) -> list[dict]:
    """Credits read from the reply, with a fallback that computes them locally from a page count."""
    reads = [n for n in unit.walk() if isinstance(n, ast.Constant) and n.value in ("credits_charged", "credits")]
    if not reads:
        return []
    out = []
    for node in unit.walk():
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and "credit" in t.id for t in node.targets):
            names = {n.id for n in ast.walk(node.value) if isinstance(n, ast.Name)}
            calls = {call_name(c) for c in ast.walk(node.value) if isinstance(c, ast.Call)}
            if any("page" in n for n in names) or calls & {"page_count", "len"} or isinstance(node.value, ast.IfExp):
                out.append({"line": node.lineno, "expr": ast.unparse(node)[:160]})
    return out


def text_hits(unit: Unit, pattern: re.Pattern) -> list[dict]:
    return [{"line": i, "text": t.strip()[:160]} for i, t in enumerate(unit.lines, start=1)
            if pattern.search(t) and any(n.lineno <= i <= (n.end_lineno or n.lineno) for n in unit.nodes)]
