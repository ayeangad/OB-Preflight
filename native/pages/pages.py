"""For each ticket's vendor doc URL(s): is any accepted route on the page via plain GET, via headless Chrome
render, and in the native sessions' logged WebFetch results for that URL?

  python pages.py            # network pass (robots-checked, 1 request + 1 retry per URL per method) -> pages.jsonl
  python pages.py --offline  # no network: recompute logged-WebFetch columns from transcripts, write PAGES.md"""
import json, re, subprocess, sys, tempfile, time, urllib.error, urllib.request, urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urlsplit

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parent
REPO = NATIVE.parent.parent / "work" / "ob-repos" / "OB-Code-WebSearch"
sys.path.insert(0, str(REPO))
from judge.checks import _segments  # noqa: E402  same segmenting the audit in RESULTS.md uses

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
TASKS = json.loads((NATIVE / "runs" / "tasks.json").read_text())
QS = {q["task_id"]: q for q in map(json.loads, (REPO / "data" / "questions.jsonl").read_text().splitlines())}


def route_segs(address):
    segs = [re.sub(r"\(.*", "", s) for s in _segments(address)]
    return [s for s in segs if s != "{}" and "{" not in s and s not in ("odata", "v2") and len(s) > 2]


def routes_found(accepted, text):
    """Whole-word, case-insensitive: every literal segment of one accepted route in text (audit rule)."""
    text, hits = (text or "").lower(), []
    for a in accepted:
        segs = route_segs(a["address"])
        if segs and all(re.search(r"(?<![a-z0-9_])" + re.escape(s) + r"(?![a-z0-9_])", text) for s in segs):
            hits.append("/".join(segs))
    return hits


class Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.depth = [], 0

    def handle_starttag(self, tag, a):
        if tag in self.SKIP:
            self.depth += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.depth:
            self.depth -= 1

    def handle_data(self, d):
        if not self.depth and d.strip():
            self.out.append(d.strip())


def visible(body, ctype="text/html"):
    if "html" not in ctype and not body.lstrip().startswith("<"):
        return body  # json / markdown / plain text: the bytes are the text
    p = Text()
    p.feed(body)
    return "\n".join(p.out)


ROBOTS = {}


def allowed(url):
    host = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    if host not in ROBOTS:
        rp = urllib.robotparser.RobotFileParser(host + "/robots.txt")
        try:
            req = urllib.request.Request(host + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                rp.parse(r.read().decode("utf-8", "replace").splitlines())
            state = "ok"
        except urllib.error.HTTPError as e:
            # robotparser convention: 401/403 -> disallow all, other 4xx -> allow all, 5xx -> disallow all
            if e.code in (401, 403) or e.code >= 500:
                rp.disallow_all = True
            else:
                rp.allow_all = True
            state = f"robots {e.code}"
        except Exception as e:
            rp.allow_all, state = True, f"robots unreachable ({type(e).__name__})"
        ROBOTS[host] = (rp, state)
    rp, state = ROBOTS[host]
    return rp.can_fetch("*", url) and rp.can_fetch(UA, url), state


def plain_get(url):
    last = None
    for attempt in range(2):  # 1 request + 1 retry
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json,*/*"})
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
                ctype = r.headers.get("Content-Type", "")
                return {"status": r.status, "final_url": r.geturl(), "bytes": len(raw), "ctype": ctype,
                        "text": visible(raw.decode("utf-8", "replace"), ctype)}
        except urllib.error.HTTPError as e:
            raw = e.read() or b""
            return {"status": e.code, "final_url": e.geturl(), "bytes": len(raw), "ctype": e.headers.get("Content-Type", ""),
                    "text": visible(raw.decode("utf-8", "replace"))}
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
            time.sleep(2)
    return {"status": None, "error": last, "bytes": 0, "text": ""}


def chrome(url):
    last = None
    for attempt in range(2):
        with tempfile.TemporaryDirectory() as prof:
            try:
                p = subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", "--no-first-run",
                                    f"--user-data-dir={prof}", f"--user-agent={UA}", "--virtual-time-budget=15000",
                                    "--dump-dom", url], capture_output=True, timeout=90)
                dom = p.stdout.decode("utf-8", "replace")
                if dom.strip():
                    return {"dom_bytes": len(dom), "text": visible(dom)}
                last = f"empty dom (exit {p.returncode})"
            except subprocess.TimeoutExpired:
                last = "timeout"
    return {"dom_bytes": 0, "text": "", "error": last}


def logged_fetches():
    """[(session, url, text)] for every WebFetch in every native transcript. Text = the tool_result content only
    (the summary the session saw), not the result metadata, which repeats the URL."""
    out = []
    for f in sorted((NATIVE / "runs" / "raw").glob("*__native__r*.jsonl")):
        uses = {}
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            m = (e.get("message") or {}).get("content")
            for c in m if isinstance(m, list) else []:
                if c.get("type") == "tool_use":
                    uses[c["id"]] = c
                elif c.get("type") == "tool_result" and uses.get(c["tool_use_id"], {}).get("name") == "WebFetch":
                    body = c["content"] if isinstance(c.get("content"), str) else json.dumps(c.get("content"))
                    out.append((f.stem, uses[c["tool_use_id"]]["input"].get("url", ""), body))
    return out


def norm(u):
    return urldefrag(u)[0].rstrip("/")


def logged(row, accepted, fetches):
    same = [(s, fu, tx) for s, fu, tx in fetches if norm(fu) == norm(row["url"])]
    row["logged_webfetch"] = [{"session": s, "url": fu, "chars": len(tx), "routes": routes_found(accepted, tx),
                               "head": tx[:160]} for s, fu, tx in same]


def main():
    rows, fetches = [], logged_fetches()
    for t in TASKS:
        tid, q = t["task_id"], QS[t["task_id"]]
        src = q.get("source_url")
        urls = list(dict.fromkeys(([src] if isinstance(src, str) else list(src or [])) + list(q.get("docs") or [])))
        for url in urls:
            ok, rstate = allowed(url)
            row = {"task_id": tid, "vendor": q["vendor"], "url": url, "robots": rstate, "robots_allowed": ok,
                   "route_segments": [route_segs(a["address"]) for a in t["accepted"]]}
            if ok:
                g = plain_get(url)
                b = chrome(url)
                row["get"] = {k: v for k, v in g.items() if k != "text"} | {"text_chars": len(g["text"]),
                                                                            "routes": routes_found(t["accepted"], g["text"])}
                row["browser"] = {k: v for k, v in b.items() if k != "text"} | {"text_chars": len(b["text"]),
                                                                                "routes": routes_found(t["accepted"], b["text"])}
            logged(row, t["accepted"], fetches)
            rows.append(row)
            print(tid, url, row.get("get", {}).get("status"), row.get("get", {}).get("routes"),
                  row.get("browser", {}).get("routes"), len(row["logged_webfetch"]), file=sys.stderr)
    with open(HERE / "pages.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


SAPWD = ("successfactors", "workday")


def state(row, key):
    if not row["robots_allowed"]:
        return "robots-blocked"
    r = row[key]
    if key == "get" and r.get("status") != 200:
        return f"err {r.get('status') or r.get('error')}"
    if key == "browser" and not r.get("text_chars"):
        return "err render"
    return "y" if r["routes"] else "n"


def offline():
    rows = [json.loads(l) for l in (HERE / "pages.jsonl").read_text().splitlines() if l.strip()]
    acc, fetches = {t["task_id"]: t["accepted"] for t in TASKS}, logged_fetches()
    for r in rows:
        logged(r, acc[r["task_id"]], fetches)
    (HERE / "pages.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    by = {}
    for r in rows:
        by.setdefault(r["task_id"], []).append(r)

    def tick(rs, key):  # ticket-level: y if any URL y; else the first non-n state, else n
        st = [state(r, key) for r in rs]
        return "y" if "y" in st else next((x for x in st if x != "n"), "n")

    def wf(rs):
        f = [x for r in rs for x in r["logged_webfetch"]]
        return "not-fetched" if not f else f"y ({sum(bool(x['routes']) for x in f)}/{len(f)})" if any(
            x["routes"] for x in f) else f"n (0/{len(f)})"

    L = ["# Is an accepted route on the ticket's own vendor doc page?", "",
         "Route rule as in ../RESULTS.md audit (every literal segment of one accepted route, whole word, case-insensitive). "
         "Per-URL detail: pages.jsonl. Each ticket has 1 URL (source_url = docs). WebFetch = native sessions that fetched "
         "that URL (fragment ignored): sessions with route / fetches.", "",
         "| vendor | ticket | urls | plain GET | browser render | WebFetch in logs |", "|---|---|---|---|---|---|"]
    sn = [tid for tid in by if by[tid][0]["vendor"] == "servicenow"]
    for tid, rs in by.items():
        if tid in sn:
            continue
        L.append(f"| {rs[0]['vendor']} | {tid.removeprefix('hard_')} | {len(rs)} | {tick(rs, 'get')} | "
                 f"{tick(rs, 'browser')} | {wf(rs)} |")
    cnt = lambda key, ids: sum(tick(by[i], key) == "y" for i in ids)
    wfy = sum(wf(by[i]).startswith("y") for i in sn)
    wfn = sum(wf(by[i]) == "not-fetched" for i in sn)
    L.append(f"| servicenow | {len(sn)} tickets (aggregated) | {len(sn)} | {cnt('get', sn)}/{len(sn)} y | "
             f"{cnt('browser', sn)}/{len(sn)} y | {wfy} y, {len(sn) - wfy - wfn} n, {wfn} not-fetched |")
    L.append("")
    for label, ids in (("SAP+Workday", [i for i in by if by[i][0]["vendor"] in SAPWD]),
                       ("Other vendors (control)", [i for i in by if by[i][0]["vendor"] not in SAPWD])):
        blk = sum(tick(by[i], "get") == "robots-blocked" for i in ids)
        L.append(f"{label} ({len(ids)} tickets): route on vendor page via browser render {cnt('browser', ids)}/{len(ids)}, "
                 f"via plain GET {cnt('get', ids)}/{len(ids)} ({blk} not fetched: robots-blocked).")
    return L


if __name__ == "__main__":
    if "--offline" in sys.argv:
        print("\n".join(offline()))
    else:
        main()
