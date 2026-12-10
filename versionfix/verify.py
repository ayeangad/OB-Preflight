"""Apply fix.patch to a temp copy of the judge and grade everything with the original and the patched judge.

Run from OB-Preflight in the venv from the README (records go through upstream's record -> _sent_call -> grade):
  python versionfix/verify.py
The judge comes from the vendored checkout, or from $OB_CODE_WEBSEARCH (a checkout at c44ebea) if set.
Exits 1 if any number differs from the expected one."""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from keyaudit.core import VENDOR, load_judge, verdict  # noqa: E402

REPO = Path(os.environ.get("OB_CODE_WEBSEARCH") or VENDOR).resolve()
tmp = Path(tempfile.mkdtemp(prefix="versionfix-"))
shutil.copytree(REPO / "judge", tmp / "judge", ignore=shutil.ignore_patterns("__pycache__"))
subprocess.run(["patch", "-p1", "--batch", "--forward", "-d", str(tmp), "-i", str(HERE / "fix.patch")], check=True)

OLD = load_judge(REPO / "judge", REPO / "harness/answer.py")
NEW = load_judge(tmp / "judge", REPO / "harness/answer.py")
rows = {r["task_id"]: r for r in map(json.loads, filter(str.strip, (REPO / "data/questions.jsonl").read_text().splitlines()))}
jl = lambda p: [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
fails = []


def check(label, got, want):
    ok = got == want
    fails.extend([] if ok else [label])
    print(f"{'ok  ' if ok else 'FAIL'} {label}: {got}" + ("" if ok else f" (expected {want})"))


def both(row, src):
    return verdict(OLD, row, src)["verdict"], verdict(NEW, row, src)["verdict"]


def gold(row):
    return tuple(J["grade"](row, json.dumps(J["sent_call"](J["checks"].recorded(row, "gold")["requests"][0]))) for J in (OLD, NEW))


VJUNK = re.compile(r"path segment \d+: '(v\d+(?:\.\d+)?)' -> 'keyauditx'")
with ThreadPoolExecutor(6) as ex:
    g = list(ex.map(gold, rows.values()))
    mut = []
    for ar in json.loads((ROOT / "reports/keyaudit.json").read_text())["rows"]:
        row = rows[ar["task_id"]]
        for m in ar["mutants"]:
            hit = m["class"] == "route_slot" and VJUNK.match(m["change"])
            kind = "version-junk" if hit else "placeholder" if m["class"] == "route_slot" else "other"
            mut.append((kind, ex.submit(both, row, m["source"])))
            if hit:  # the same answer with a different real version in the slot
                v = hit.group(1)
                mut.append(("version-swap", ex.submit(both, row, m["source"].replace("/keyauditx", "/" + ("v2" if v == "v1" else "v1"), 1))))
    mut = [(k, f.result()) for k, f in mut]

check("gold accepted, original", sum(o for o, n in g), 30)
check("gold accepted, patched", sum(n for o, n in g), 30)

grade2 = lambda c: (OLD["grade"](rows[c["question"]], c["answer"]), NEW["grade"](rows[c["question"]], c["answer"]))
up = [(c, grade2(c)) for c in jl(REPO / "judge/cases.jsonl") if c["question"] in rows]
check(f"upstream cases ({len(up)}) verdict changes", sum(o != n for c, (o, n) in up), 0)
vf = [(c, grade2(c)) for c in jl(HERE / "cases.jsonl")]
for c, (o, n) in vf:
    print(f"     {c['question']} {json.loads(c['answer'])['path']}: expected {c['expected']}, original {o}, patched {n}")
check(f"versionfix cases ({len(vf)}) as expected under patched", sum(n == c["expected"] for c, (o, n) in vf), len(vf))

for kind, want in (("version-junk", (14, 14, 0)), ("version-swap", (14, 14, 14)), ("placeholder", (16, 16, 16))):
    r = [v for k, v in mut if k == kind]
    check(f"{kind} mutants (n, accepted original, accepted patched)",
          (len(r), sum(o == "accepted" for o, n in r), sum(n == "accepted" for o, n in r)), want)
other = [v for k, v in mut if k == "other"]
check(f"other mutants ({len(other)}) verdict changes", sum(o != n for o, n in other), 0)

tasks = {t["task_id"]: t for t in json.loads((ROOT / "native/runs/tasks.json").read_text())}
real = jl(ROOT / "native/runs/results.jsonl") + jl(ROOT / "native/codex/runs/results.jsonl")  # Claude Code, then Codex
ans = lambda a: a if isinstance(a, str) else json.dumps(a)
rg = lambda J, l: l["answer"] is not None and J["checks"].grade(tasks[l["task_id"]]["accepted"], ans(l["answer"]))
pairs = [(rg(OLD, l), rg(NEW, l)) for l in real]
print(f"     real answers passing: original {sum(o for o, n in pairs)}, patched {sum(n for o, n in pairs)}")
check(f"real answers ({len(real)}) verdict changes", sum(o != n for o, n in pairs), 0)

shutil.rmtree(tmp)
print("all numbers reproduced" if not fails else f"{len(fails)} check(s) failed")
sys.exit(1 if fails else 0)
