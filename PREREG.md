# Pre-registration

Written and committed before any mutation run, triage or test-set diff. Later commits may add results but must not edit this file.

## Target
- OB-Code-WebSearch at `c44ebea373db0fa054203b69084228154f035f39` (vendored, unmodified, in `vendor/ob-code-websearch-c44ebea373db0fa054203b69084228154f035f39/`), public split: 30 rows of `data/questions.jsonl`.
- Sanity snapshot: `223185d7423bf465ea44d3456dfccfc2fc790a45` (parent of `e9f482c`, the 25 Nov line review).

## keyaudit: mutation testing of answer keys
For every public row, take `gold_code` and generate single-edit mutants. One operator per mutant:
1. drop one JSON body field (top level and nested)
2. drop one query parameter
3. change one scalar value (string, number or bool) in the body or query
4. change the HTTP method
5. change one path segment
6. drop the auth header

Every mutant is graded with the vendored, unmodified `judge/checks.py` / `judge/grade.py` path that grades a real answer, offline (local stand only, no network, no keys).

- A mutant that the grader **accepts** is a *witness*.
- A witness becomes a **finding** only if the dropped or changed input is (a) named by the row's ticket or prompt, or (b) required by the row's cited docs page. The evidence is a verbatim quote plus URL.
- Mutants touching headers, `required_query` or `with` are reported once as *known, documented in judge/README.md:16* and are **not counted** as findings.
- The LLM is used only to triage witness → finding. It sees the row and the docs text in the prompt and has no file, shell or web tools. Every finding is confirmed by a human before it appears in any message.

### Reported numbers
- mutants generated; witnesses; findings, split by operator; rows with ≥1 finding
- The 6 rows changed in `e9f482c` were seen during design, so the snapshot check is a **sanity check, not a held-out result**. At `223185d7423bf465ea44d3456dfccfc2fc790a45`, how many of those 6 rows show a witness that the human fix later closed?

## gradefix
A patch to a *copy* of the grader that records request headers and query, and checks `required_query`, `with` and auth placement.

Acceptance criteria:
- every existing case in `judge/cases.jsonl` keeps its expected verdict;
- new planted positive and negative cases are added in the same format;
- re-running keyaudit against the patched grader reports how many witnesses close.

## referee
Static scope and parity checks on vendor-submitted adapter PRs:
- files touched outside the vendor's own adapter and tools yaml
- timeout, retry, result-count and latency definitions vs peer adapters in the same repo
- env-derived base URLs
- null or vendor-reported cost

Output is a review list of candidates with exact lines. It is not a precision or recall score. Reference labels come from our own manual audit and are marked as such.

## Not claimed
- No held-out recall on the "fix 7" commit (`b21d367`): its fixes are in private sets.
- No live-vendor correctness: everything is graded against the documented contract via their stand.
