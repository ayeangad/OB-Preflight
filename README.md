# OB-Code-WebSearch v2: a grader bug, and two agents' own search on the 30 public tickets

Checks on [Openbenchmarks](https://openbenchmarks.com)' public OB-Code-WebSearch v2 benchmark, made before its paid private run. They use its public data, its `question()` text, its system prompts (tool names adapted to each agent) and its unmodified grader at `c44ebea`. By Angad ([github.com/ayeangad](https://github.com/ayeangad)).

## 1. A version segment in an answer key matches any text

`/odata/keyauditx/FormPMReviewContentDetail(...)` passes where the key says `/odata/v2/...`. This affects 14 of the 30 public rows. The cause is `judge/checks.py:277`, which turns `v2` into a free slot. `versionfix/fix.patch` (+7/−4, 4 lines of code) keeps the intent, so `v1` still matches `v2` and `/api/{version}/` (how Veeva's docs write it) still matches. Junk no longer does:

| | before | after |
| --- | --- | --- |
| junk in a version slot, accepted | 14 / 14 | 0 / 14 |
| another version, or `{version}`, accepted | 14 / 14 | 14 / 14 |
| gold answers / upstream `cases.jsonl` | 30 / 30, 30 | 30 / 30, 0 changed |
| 360 real agent answers below, verdicts changed | | 0 |

`python versionfix/verify.py` reproduces the table (in the venv below). It found this by mutating every gold answer one edit at a time (`keyaudit/`).

## 2. Two agents with only their built-in search

Two coding agents, each run with its built-in web search and with no search tools, 3 repeats per ticket. That gives 360 sessions. The plan was committed before the Claude Code run (`native/PREREG.md`, `10c5990`), and the Codex run used the same protocol. No session saw the benchmark's site, repo or Hugging Face data. A scan of every search result's text found no copy of its site, repo or dataset, and no task ids.

| docs vendor | tickets | Codex CLI search | Codex no search | Claude Code search | Claude no search |
| --- | --- | --- | --- | --- | --- |
| ServiceNow | 16 | 48 / 48 | 3 / 48 | 46 / 48 | 0 / 48 |
| UKG | 2 | 6 / 6 | 0 / 6 | 6 / 6 | 0 / 6 |
| Veeva | 2 | 6 / 6 | 3 / 6 | 6 / 6 | 5 / 6 |
| Genesys | 1 | 3 / 3 | 3 / 3 | 3 / 3 | 3 / 3 |
| SAP SuccessFactors | 5 | 15 / 15 | 0 / 15 | 8 / 15 | 2 / 15 |
| Workday | 4 | 12 / 12 | 0 / 12 | 7 / 12 | 3 / 12 |
| **All** | **30** | **90 / 90** | **9 / 90** | **76 / 90** | **13 / 90** |

- **The Codex CLI's own search answered every public ticket, usually with 1 or 2 searches.** Its results carry page text from a pre-crawled index (for example "SAP Help Portal … Crawled: 5 months ago"). On the SAP tickets, the route came from help.sap.com text, mostly inside the search results themselves. Claude Code's live fetches of the same site returned only the page title, an empty summary, or an error. That accounts for most of the gap on SAP and Workday (8 of Claude's 12 misses there never saw the route).
- **21 of the 30 tickets are ServiceNow, UKG, Veeva and Genesys.** Both agents pass nearly all of them (63/63 and 61/63). If the benchmark's API arms do too, the 9 SAP and Workday tickets decide the ranking.
- **The 5 SAP answer pages are on help.sap.com, whose robots.txt disallows everything except the Googlebot family.** Under the benchmark's `crawler_open` rule, would they run apart, leaving 4? The public rows don't carry `crawler_open`. Because the check in `native/pages/` obeys robots.txt, it doesn't say whether a rendering tool would find the route there.
- **Some tickets pass with no search, despite their `why_opaque` notes:** 5 for Claude and 3 for Codex, at 2 of 3 repeats or more. In one (`hard_wd_reporting_restrictions`), the question's "sends this request today" line already gives `GET /dataSources/id_hard`.

These are different models and loops from the benchmark's arms: Claude Sonnet in Claude Code, and `gpt-6.2-sol` in the Codex CLI against its `gpt-6-sol`. It's the public split only, and there's no comparison with its rows. Details, audits and deviations are in `native/RESULTS.md` and `native/codex/RESULTS-codex.md`.

## Reproduce

From this repo's root:

```sh
git clone https://github.com/openbenchmarks-labs/OB-Code-WebSearch && git -C OB-Code-WebSearch checkout c44ebea
python -m venv .venv && .venv/bin/pip install -q -r OB-Code-WebSearch/requirements.txt && . .venv/bin/activate
export OB_CODE_WEBSEARCH=$PWD/OB-Code-WebSearch
python native/grade.py table        # the Claude Code columns, from native/runs/
(cd native/codex && python grade_codex.py table)   # the Codex columns
python native/grade.py checks       # gold answers 30/30, garbage 0/30
python versionfix/verify.py         # the table in section 1
```

`native/run_session.py` runs new sessions (it needs the `claude` CLI). It skips session ids already in `native/runs/results.jsonl` and appends new ones there, which changes the table.

