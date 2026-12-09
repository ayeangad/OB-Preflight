"""Offline self-check of a judge copy, the judge half of upstream's `harness.answer.selftest`, plus the cases that bring
their own right calls (`accepted`).

    python -B gradefix/selfcheck.py JUDGE_PARENT_DIR QUESTIONS.jsonl

JUDGE_PARENT_DIR holds the `judge` package to test (the vendored copy or gradefix/). Every question's reference fix
must send a request the grader accepts and its starter one it refuses; every case must get its expected verdict.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def sent_call(request: dict) -> dict:
    """upstream harness/answer.py `_sent_call`, plus the recorded headers when the recorder gives them."""
    query = "&".join(f"{name}={value}" for name, value in (request.get("query") or {}).items())
    call = {"method": request["method"].upper(), "path": request["path"] + (f"?{query}" if query else ""),
            "operation": request.get("soap") or "",
            "fields": (request.get("body_keys") or []) + (request.get("body_values") or [])}
    if "headers" in request:
        call["headers"] = request["headers"]
    return call


def main(parent: Path, questions: Path) -> int:
    sys.path.insert(0, str(parent.resolve()))
    from judge import checks as facts
    rows = [json.loads(line) for line in questions.read_text().split("\n") if line.strip()]
    by_id = {row["task_id"]: row for row in rows}
    failed = 0
    for row in rows:
        accepted = row["retrieval_key"]["accepted"]
        for which, passes in (("gold", True), ("starter", row.get("known_issue") is not None)):
            sent = facts.recorded(row, which)["requests"]
            if not sent or facts.grade(accepted, sent_call(sent[0])) != passes:
                failed += 1
                print(f"FAIL {row['task_id']} {which}")
    cases = [json.loads(line) for line in (parent / "judge" / "cases.jsonl").read_text().split("\n") if line.strip()]
    own = [c for c in cases if c["question"] not in by_id and c.get("accepted")]
    upstream = [c for c in cases if c["question"] in by_id]
    wrong = 0
    for label, group in (("on public questions", upstream), ("with their own accepted", own)):
        bad = [c for c in group
               if facts.grade(c.get("accepted") or by_id[c["question"]]["retrieval_key"]["accepted"], c["answer"])
               != c["expected"]]
        for c in bad:
            print(f"FAIL case {c['question']}: expected {c['expected']}: {c['answer']}")
        wrong += len(bad)
        print(f"judge cases {label} {len(group)}: {len(bad)} graded against their expected verdict")
    print(f"questions {len(rows)}: reference fixes and starters graded as expected, {failed} failed")
    return 1 if failed or wrong else 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
