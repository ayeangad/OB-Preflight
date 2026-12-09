"""Grade the public split with the vendored judge and with versionfix/judge along upstream's selftest path
(judge.checks.record -> harness/answer.py _sent_call -> grade) and print what changed.
Run: keyaudit/.venv/bin/python versionfix/verify.py  (from OB-Preflight)"""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from keyaudit.core import VENDOR, load_judge, verdict  # noqa: E402

OLD = load_judge(VENDOR / "judge", VENDOR / "harness/answer.py")
NEW = load_judge(ROOT / "versionfix/judge", VENDOR / "harness/answer.py")
rows = {r["task_id"]: r for r in (json.loads(l) for l in (VENDOR / "data/questions.jsonl").read_text().splitlines() if l.strip())}
audit = json.loads((ROOT / "reports/keyaudit.json").read_text())["rows"]
VER = re.compile(r"^v\d+(\.\d+)?$")


def both(row, src):
    return verdict(OLD, row, src)["verdict"], verdict(NEW, row, src)["verdict"]


def grade_both(row, answer):
    acc = row["retrieval_key"]["accepted"]
    return OLD["checks"].grade(acc, answer), NEW["checks"].grade(acc, answer)


def swap(v):
    return "v1" if v != "v1" else "v2"


out = {}
with ThreadPoolExecutor(6) as ex:
    # (a) gold and starter (selftest: gold passes, starter refused unless known_issue)
    sel = {}
    for tid, row in rows.items():
        for which in ("gold", "starter"):
            sel[(tid, which)] = ex.submit(lambda row=row, which=which: (
                OLD["grade"](row, json.dumps(OLD["sent_call"](OLD["checks"].recorded(row, which)["requests"][0]))),
                NEW["grade"](row, json.dumps(NEW["sent_call"](NEW["checks"].recorded(row, which)["requests"][0])))))
    # (c)(d)(e) every audited mutant re-graded; version-segment mutants also swapped to another version
    mut, swaps = [], []
    for ar in audit:
        row = rows[ar["task_id"]]
        for m in ar["mutants"]:
            mut.append((ar["task_id"], m, ex.submit(both, row, m["source"])))
            hit = re.match(r"path segment \d+: '(v\d+(?:\.\d+)?)' -> 'keyauditx'", m["change"])
            if m["class"] == "route_slot" and hit:
                v = hit.group(1)
                s2 = m["source"].replace("/keyauditx", "/" + swap(v), 1)
                swaps.append((ar["task_id"], f"{v} -> {swap(v)}", ex.submit(both, row, s2)))

    gold = {k: f.result() for k, f in sel.items()}
    g_old = sum(o for (t, w), (o, n) in gold.items() if w == "gold")
    g_new = sum(n for (t, w), (o, n) in gold.items() if w == "gold")
    st_bad = [(t, o, n) for (t, w), (o, n) in gold.items() if w == "starter" and (o != n or n != (rows[t].get("known_issue") is not None))]
    print(f"(a) gold accepted: vendored {g_old}/30, versionfix {g_new}/30; starters graded differently or unexpected: {st_bad}")

    # (b) cases.jsonl (vendored lines, then appended versionfix lines)
    cases = [json.loads(l) for l in (ROOT / "versionfix/judge/cases.jsonl").read_text().splitlines() if l.strip()]
    diff, wrong_new, vf = [], [], [0, 0]
    for c in cases:
        if c["question"] not in rows:
            continue
        o, n = grade_both(rows[c["question"]], c["answer"])
        if c.get("set") == "versionfix":
            vf[0] += 1
            vf[1] += (n == c["expected"])
            print(f"   versionfix case {c['question']} expected={c['expected']} vendored={o} versionfix={n}")
        else:
            diff += [c] if o != n else []
            wrong_new += [c] if n != c["expected"] else []
    nup = sum(1 for c in cases if c.get("set") != "versionfix" and c["question"] in rows)
    print(f"(b) upstream cases {nup}: verdict changed {len(diff)}, wrong under versionfix {len(wrong_new)}; "
          f"versionfix cases {vf[1]}/{vf[0]} as expected")

    table = {}
    changed = []
    for tid, m, f in mut:
        o, n = f.result()
        ver = m["class"] == "route_slot" and re.search(r": 'v\d+(\.\d+)?' ->", m["change"])
        key = "route_slot (version)" if ver else ("route_slot (placeholder)" if m["class"] == "route_slot" else m["class"])
        t = table.setdefault(key, [0, 0, 0])
        t[0] += 1
        t[1] += o == "accepted"
        t[2] += n == "accepted"
        if o != n:
            changed.append((tid, m["change"], o, n))
    print("(c/e) mutants: class | graded | accepted vendored | accepted versionfix")
    for k, (a, b, c) in sorted(table.items()):
        print(f"   {k} | {a} | {b} | {c}")
    print(f"   mutants whose verdict changed: {len(changed)}; all version slots now rejected: "
          f"{all(c[3] == 'rejected' and 'v' in c[1] for c in changed)}")
    for c in changed:
        print("   ", c)
    sw = [(t, ch, f.result()) for t, ch, f in swaps]
    print(f"(d) version-swap answers: {len(sw)}, accepted vendored {sum(r[0] == 'accepted' for *_, r in sw)}, "
          f"versionfix {sum(r[1] == 'accepted' for *_, r in sw)}")
    for t, ch, r in sw:
        if r != ("accepted", "accepted"):
            print("    not accepted:", t, ch, r)
