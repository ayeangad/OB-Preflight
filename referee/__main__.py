"""python -m referee check --repo <clone> --diff <pr.diff> --vendor <name> --out <json>
python -m referee batch [--work <dir>] [--out-dir reports/referee] [--summary reports/referee-summary.md]"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from . import detect as D
from .diffparse import parse_diff
from .findings import Finding, make, precedent_from
from .gitrepo import Repo
from .profiles import profile_for
from .scope import check_scope
from .units import head_units, name_of, norm, pr_units

HERE = Path(__file__).resolve().parent
WORK = HERE.parent.parent / "work"

# PR stem -> (vendor, class). Classes follow our manual audit.
BATCH = {
    "OB-Code-WebSearch_52_Specstreamai": ("specstream", "vendor self-add"),
    "OB-Company-News_12_Specstreamai": ("specstream", "vendor self-add"),
    "OB-Company-Search-Multi-Turn_9_Specstreamai": ("specstream", "vendor self-add"),
    "OpenFinSearch_8_Specstreamai": ("specstream", "vendor self-add"),
    "OB-Company-Enrichment-Firmographics_22_Specstreamai": ("specstream", "vendor self-add"),
    "OB-LegalQA-Document-Parsing_5_Specstreamai": ("specstream", "vendor self-add"),
    "OB-Code-WebSearch_63_asavor": ("string", "vendor self-add"),
    "OB-Company-News_28_asavor": ("string", "vendor self-add"),
    "OB-Company-Search-Multi-Turn_16_asavor": ("string", "vendor self-add"),
    "OpenFinSearch_25_srezai-team": ("srezai", "vendor self-add"),
    "OB-LegalQA-Document-Parsing_7_NathanHufft": ("truemarkdown", "vendor self-add"),
    "OB-Company-Enrichment-Funding_1_chriskim2273": ("fundingwire", "vendor self-add"),
    "voice-code-bench_3_Nathan-Roll1": ("oruk", "vendor self-add"),
    "OB-Company-Search-Multi-Turn_17_spk-2005": ("tako", "third-party add"),
    "OpenFinSearch_17_spk-2005": ("linkup", "third-party add"),
}


def _peer_refs(peers, fn, key="line"):
    refs = []
    for u in peers:
        for h in fn(u):
            r = u.ref(h[key]); r["owner"] = u.owner
            refs.append(r)
    return refs


def _default_timeout(repo, prof):
    if not prof.default_timeout:
        return None, None
    path, rx = prof.default_timeout
    for i, t in enumerate((repo.read(path) or "").splitlines(), start=1):
        m = re.search(rx, t)
        if m:
            return float(m.group(1)), {"path": f"{path}:{i}", "text": t.strip()}
    return None, None


def run_check(repo_path: str, diff_path: str, vendor: str) -> dict:
    repo = Repo(repo_path)
    prof = profile_for(repo.name)
    stem = Path(diff_path).stem
    vendor = norm(vendor)
    files = parse_diff(Path(diff_path).read_text(encoding="utf-8"))
    mine = pr_units(repo, prof, files, vendor, stem)
    peers = head_units(repo, prof, vendor)
    own_names = {name_of(n).split()[0] for u in mine for n in u.nodes if name_of(n)}
    findings: list[Finding] = []
    sf, table = check_scope(repo, prof, files, vendor, stem, own_names)
    findings += sf

    # parity: timeouts per role
    dflt, dref = _default_timeout(repo, prof)
    peer_reqs = {}
    for u in peers:
        for r in D.requests_in(u, prof.request_funcs, prof.tuple_request, dflt):
            peer_reqs.setdefault(r.role, []).append((u, r))
    parity_table = []
    for u in mine:
        for r in D.requests_in(u, prof.request_funcs, prof.tuple_request, dflt):
            pool = peer_reqs.get(r.role) or [x for v in peer_reqs.values() for x in v]
            vals = sorted({v for _, p in pool for v in p.timeouts})
            parity_table.append({"role": r.role, "func": r.func, "timeout": r.timeouts, "implicit": r.implicit,
                                 "ref": u.ref(r.line), "peer_timeouts": vals})
            if r.implicit:
                imp = [dict(p_u.ref(p.line), owner=p_u.owner) for p_u, p in pool if p.implicit]
                f = make("parity.timeout_default", "medium",
                         f"{r.role} request in {r.func} sets no timeout; falls back to shared default {dflt}",
                         f"Peer {r.role} timeouts: {vals}. Default defined at {dref['path'] if dref else 'n/a'}.",
                         [u.ref(r.line)] + ([dref] if dref else []))
                f.precedent = precedent_from(imp, "peer requests in the same role that also omit timeout")
                findings.append(f)
            elif r.timeouts and vals and (max(r.timeouts) > max(vals) or min(r.timeouts) < min(vals)):
                hi = max(r.timeouts) > max(vals)
                findings.append(make("parity.timeout_range", "medium" if hi else "low",
                                     f"{r.role} timeout {r.timeouts} is outside the peer range {vals}",
                                     "Higher than every peer (waits longer)" if hi else "Lower than every peer "
                                     "(hurts the vendor, not a fairness risk)", [u.ref(r.line)]))
        for h in D.literal_caps(u):
            f = make("parity.literal_cap", "medium", f"Literal cap {h['expr']}[:{h['n']}]",
                     "A hard-coded length cap on a request input or returned content.", [u.ref(h["line"])])
            f.precedent = precedent_from([x for x in _peer_refs(peers, D.literal_caps)],
                                         "literal [:N] caps (N>=100) in incumbent adapters")
            findings.append(f)
        for h in D.snippet_from_content(u):
            f = make("parity.snippet_from_content", "medium", f"Snippet built from page field(s) {h['fields']}",
                     "If the field is page text, a page read is hidden in a search hit.", [u.ref(h["line"])])
            f.precedent = precedent_from(_peer_refs(peers, D.snippet_from_content), "hit() snippets from content fields")
            findings.append(f)
        for h in D.wallclock_latency(u):
            if not h["postproc"]:
                continue
            contract = []
            if prof.latency_contract:
                for i, t in enumerate((repo.read(prof.latency_contract) or "").splitlines(), start=1):
                    if "latency_ms" in t and re.search(r"(?i)only|extraction", t):
                        contract.append({"path": f"{prof.latency_contract}:{i}", "text": t.strip()[:240]})
            f = make("parity.latency_includes_postprocessing", "high" if contract else "medium",
                     "latency_ms is our wall clock and the timed span includes post-processing",
                     "Calls inside the span: " + ", ".join(f"{c['call']} (line {c['line']})" for c in h["postproc"])
                     + ". Contract: " + (contract[0]["text"] if contract else "none found"),
                     [u.ref(h["start"]), u.ref(h["line"])] + [u.ref(c["line"]) for c in h["postproc"]] + contract)
            f.precedent = precedent_from([dict(p.ref(x["line"]), owner=p.owner) for p in peers
                                          for x in D.wallclock_latency(p) if x["postproc"]],
                                         "same detector on incumbent adapters")
            findings.append(f)
        if prof.answer_func:
            mk = set().union(*[set(a["kwargs"]) for a in D.answer_kwargs(u, prof.answer_func)] or [set()])
            for kw in ("error_class",):
                users = [p for p in peers if any(kw in a["kwargs"] for a in D.answer_kwargs(p, prof.answer_func))]
                if users and kw not in mk:
                    lacking = [p for p in peers if D.answer_kwargs(p, prof.answer_func) and p not in users]
                    f = make("parity.answer_field_missing", "medium", f"Result rows never set {kw}",
                             f"Set by {sorted(p.owner for p in users)}; errors from this vendor go unclassified.",
                             [u.ref(a["line"]) for a in D.answer_kwargs(u, prof.answer_func)][:3])
                    f.precedent = precedent_from([{"path": p.path, "owner": p.owner} for p in lacking],
                                                 f"incumbent adapters whose {prof.answer_func}() calls omit {kw}")
                    findings.append(f)
        # endpoint
        for h in D.env_urls(u):
            f = make("endpoint.env_base_url", "high", f"Base URL read from env {h['name']}",
                     "The repo does not pin which server is measured.", [u.ref(h["line"])])
            f.precedent = precedent_from(_peer_refs(peers, D.env_urls), "env-derived URLs in incumbent adapters")
            findings.append(f)
        for h in D.gateway_hosts(u):
            f = make("endpoint.gateway_host", "medium", f"Endpoint is a raw cloud gateway: {h['url']}",
                     "Not a vendor-owned domain; hard to reproduce or attribute.", [u.ref(h["line"])])
            f.precedent = precedent_from(_peer_refs(peers, D.gateway_hosts), "gateway hosts in incumbent adapters")
            findings.append(f)
        # cost (code)
        hooks = D.cost_hooks(u)
        if hooks:
            f = make("cost.vendor_reported", "medium", "Board cost comes from the vendor's own reply",
                     "Hooks: " + ", ".join(sorted({h["hook"] for h in hooks})) + "; not cross-checked to list price.",
                     [u.ref(h["line"]) for h in hooks[:4]])
            f.precedent = precedent_from(_peer_refs(peers, D.cost_hooks), "vendor-cost hooks in incumbent adapters")
            findings.append(f)
        for h in D.zero_on_empty(u):
            f = make("cost.zero_on_empty", "medium", f"Billing drops to 0: {h['expr']}",
                     "Empty / not-found replies cost nothing on the vendor's word.", [u.ref(h["line"])])
            f.precedent = precedent_from(_peer_refs(peers, D.zero_on_empty), "zero billing in incumbent adapters")
            findings.append(f)
        for h in D.local_credits(u):
            f = make("cost.local_credits", "medium", "Credits computed locally when the reply is silent",
                     f"{h['expr']}; may be priced as 'vendor credits'.", [u.ref(h["line"])])
            f.precedent = precedent_from(_peer_refs(peers, D.local_credits), "same detector on incumbents")
            findings.append(f)

    # yaml-level cost, hygiene
    added_text = {fd.path: fd for fd in files}
    for fd in files:
        if fd.path.startswith("tools/") and fd.path.endswith(".yaml") and fd.is_new:
            lines = fd.added()
            txt = fd.new_text()
            ev = lambda pat: [{"diff": f"{stem}:{l.diff_line}", "path": f"{fd.path}:{l.new_line}",
                               "text": l.text.strip()} for l in lines if re.search(pat, l.text)]
            peer_yamls = [(p, repo.read(p) or "") for p in repo.glob("tools/", ".yaml")]
            pref = lambda pat: [{"path": f"{p}:{i}", "text": t.strip()} for p, s in peer_yamls
                                for i, t in enumerate(s.splitlines(), 1) if re.search(pat, t)]
            if re.search(r"(?m)^\s*usd:\s*null", txt):
                f = make("cost.no_usd", "high", "Pricing has no dollar value (usd: null)", "", ev(r"usd:\s*null"))
                f.precedent = precedent_from(pref(r"usd:\s*null"), "usd: null in incumbent tools/*.yaml")
                findings.append(f)
            if not re.search(r"https?://|[a-z]\.(ai|com|io|so|dev|ru)/", txt):
                f = make("cost.no_price_source", "medium", "Pricing block cites no source URL", "",
                         ev(r"pricing|usd"))
                nos = [{"path": p} for p, s in peer_yamls if not re.search(r"https?://|[a-z]\.(ai|com|io|so|dev)/", s)]
                f.precedent = precedent_from(nos, "incumbent tools/*.yaml without any URL")
                findings.append(f)
            if re.search(r"RUB|₽|EUR|€|converted at|exchange rate", txt):
                f = make("cost.currency_conversion", "medium", "Price converted from another currency",
                         "Rate has no cited source or date.", ev(r"RUB|₽|EUR|€|converted"))
                f.precedent = precedent_from(pref(r"RUB|₽|EUR|€|converted at"), "currency conversion in incumbents")
                findings.append(f)
            if re.search(r"(?i)per\s+(1,000\s+)?documents?", txt) and "usd_per_page" in txt:
                f = make("cost.unit_mismatch", "medium", "Comment prices per document, key is usd_per_page", "",
                         ev(r"(?i)documents?|usd_per_page"))
                findings.append(f)
            if re.search(r"bills_empty:\s*false|not billed", txt):
                f = make("cost.zero_on_empty", "medium", "Pricing says empty replies are not billed", "",
                         ev(r"bills_empty:\s*false|not billed"))
                f.precedent = precedent_from(pref(r"bills_empty:\s*false|not billed"), "same claim in incumbents")
                findings.append(f)
            if prof.cache_flag and re.search(prof.cache_flag + r":\s*false", txt):
                cache_refs = [u.ref(h["line"]) for u in mine for h in D.text_hits(u, D.CACHE_FIELDS)]
                if cache_refs:
                    f = make("parity.cache_claim", "medium", "Declares no vendor cache, but reads a cache-origin field",
                             "bypasses_vendor_cache: false while the reply carries a read-origin field.",
                             ev(prof.cache_flag) + cache_refs)
                    findings.append(f)
            if re.search(r"(?i)issued on request|@[a-z0-9-]+\.[a-z]", txt):
                findings.append(make("endpoint.vendor_only_keys", "medium", "Keys only obtainable from the vendor",
                                     "", ev(r"(?i)issued on request|@")))
    # hygiene
    for fd in files:
        if fd.is_new:
            parent = "/".join(fd.path.split("/")[:-1])
            if parent not in repo.dirs():
                sev = "high" if (vendor in norm(fd.path) and not "test" in fd.path) else "low"
                findings.append(make("hygiene.layout_absent", sev, f"{parent}/ does not exist on main ({repo.head()})",
                                     f"New file {fd.path} targets a directory absent at HEAD.",
                                     [{"diff": f"{stem}:{fd.diff_line}", "path": fd.path}]))
        elif fd.base_blob and repo.head_blob(fd.path) and not repo.head_blob(fd.path).startswith(fd.base_blob):
            findings.append(make("hygiene.stale_base", "low", f"{fd.path} changed on main since the PR base",
                                 f"base {fd.base_blob}, HEAD {repo.head_blob(fd.path)[:7]}; needs a rebase.",
                                 [{"diff": f"{stem}:{fd.diff_line}", "path": fd.path}]))
        elif not fd.is_new and not repo.exists(fd.path):
            findings.append(make("hygiene.layout_absent", "high", f"Modified file {fd.path} absent on main", "",
                                 [{"diff": f"{stem}:{fd.diff_line}", "path": fd.path}]))
    if not any(("test" in fd.path) and vendor in norm(fd.new_text() if fd.is_new else
                                                       " ".join(l.text for l in fd.added())) for fd in files):
        findings.append(make("hygiene.no_tests", "medium", "No test or fixture for the new adapter", "", []))
    envx = repo.read(".env.example")
    if envx is not None:
        added_env = " ".join(l.text for fd in files if fd.path == ".env.example" for l in fd.added())
        for u in mine:
            for h in D.env_reads(u):
                if h["name"] not in envx and h["name"] not in added_env:
                    findings.append(make("hygiene.env_example_missing", "medium",
                                         f"{h['name']} is read but not in .env.example", "", [u.ref(h["line"])]))
    for fd in files:
        for l in fd.added():
            if re.search(r"(?i)our own evaluation|public split", l.text):
                findings.append(make("hygiene.tuned_on_public_split", "low",
                                     "Setup choice based on the benchmark's public split", "Disclose / review.",
                                     [{"diff": f"{stem}:{l.diff_line}", "path": f"{fd.path}:{l.new_line}",
                                       "text": l.text.strip()}]))
    for f in findings:
        f.settle()
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    findings.sort(key=lambda f: (order[f.severity], f.check, json.dumps(f.evidence, sort_keys=True)))
    return {"pr": stem, "repo": repo.name, "head": repo.head(), "vendor": vendor, "files": table,
            "timeouts": parity_table, "findings": [f.as_dict() for f in findings]}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="referee")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--repo", required=True); c.add_argument("--diff", required=True)
    c.add_argument("--vendor", required=True); c.add_argument("--out", required=True)
    b = sub.add_parser("batch")
    b.add_argument("--work", default=str(WORK)); b.add_argument("--out-dir", default="reports/referee")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        res = run_check(a.repo, a.diff, a.vendor)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
        return
    work = Path(a.work)
    for stem, (vendor, _cls) in BATCH.items():
        repo = stem.rsplit("_", 2)[0]
        res = run_check(str(work / "ob-repos" / repo), str(work / "vendor-prs" / f"{stem}.diff"), vendor)
        res["class"] = _cls
        out = Path(a.out_dir) / f"{stem}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
        print(f"{stem}: " + ", ".join(f"{f['severity'][0]}:{f['check']}" for f in res["findings"]))


if __name__ == "__main__":
    main()
