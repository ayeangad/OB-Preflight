# OB-Code-WebSearch v2: a grader bug, and Claude Code's own search on your 30 public tickets

Checks I ran before your v2 private run, using your public data, your `question()` text, your system prompts and your unmodified grader at `c44ebea`. By Angad ([github.com/ayeangad](https://github.com/ayeangad)).

## 1. A version segment in an answer key matches any text

`/odata/keyauditx/FormPMReviewContentDetail(...)` passes where the key says `/odata/v2/...`. This affects 14 of the 30 public rows. The cause is `judge/checks.py:277`, which turns `v2` into a free slot. `versionfix/fix.patch` (+7/−4, 4 lines of code) keeps the intent, so `v1` still matches `v2` and `/api/{version}/` (how Veeva's docs write it) still matches. Junk no longer does:

| | before | after |
| --- | --- | --- |
| junk in a version slot, accepted | 14 / 14 | 0 / 14 |
| another version, or `{version}`, accepted | 14 / 14 | 14 / 14 |
| gold answers / your `cases.jsonl` | 30 / 30, 30 | 30 / 30, 0 changed |
| 180 real agent answers below, verdicts changed | | 0 |

`python versionfix/verify.py` reproduces the table (in the venv below). It found this by mutating every gold answer one edit at a time (`keyaudit/`).

## 2. Claude Code with only its built-in search

There are two arms (built-in search and fetch, or no tools) with 3 repeats each, for 180 sessions. The plan was committed before running (`native/PREREG.md`, `10c5990`). The run took 17 minutes, at about $6.50 list price. No session saw your site, repo or Hugging Face data.

| docs vendor | tickets | built-in search | no tools |
| --- | --- | --- | --- |
| ServiceNow | 16 | 46 / 48 | 0 / 48 |
| UKG | 2 | 6 / 6 | 0 / 6 |
| Veeva | 2 | 6 / 6 | 5 / 6 |
| Genesys | 1 | 3 / 3 | 3 / 3 |
| SAP SuccessFactors | 5 | 8 / 15 | 2 / 15 |
| Workday | 4 | 7 / 12 | 3 / 12 |
| **All** | **30** | **76 / 90** | **13 / 90** |

- **21 of the 30 tickets are ServiceNow, UKG, Veeva and Genesys, and search clears 61 of 63 sessions there.** If your API arms do too, the 9 SAP and Workday tickets decide the ranking.
- **The 5 SAP answer pages are on help.sap.com, whose robots.txt is `User-agent: *` / `Disallow: /`.** Under your `crawler_open` rule, would they run apart, leaving 4? The public rows don't carry `crawler_open`. Because the check in `native/pages/` obeys robots.txt, it doesn't say whether a rendering tool would find the route on those pages.
- **8 of the 14 failed sessions never saw the route.** help.sap.com fetches returned only the page title or failed, and community.workday.com returned 404 or title-only, so the agent fell back to third-party mirrors. In the other 6, it saw the route and still answered wrong.
- **5 tickets pass with no tools in at least 2 of 3 repeats**, despite their `why_opaque` notes. In one of them (`hard_wd_reporting_restrictions`), the question's "sends this request today" line already gives `GET /dataSources/id_hard`.

This is a different model and loop from your arms (Claude Sonnet in Claude Code, whose tools return model-written summaries). It uses the public split only, and makes no comparison with your rows. Per-ticket results, the failure audit and deviations are in `native/RESULTS.md`.

## Reproduce

From this repo's root:

```sh
git clone https://github.com/openbenchmarks-labs/OB-Code-WebSearch && git -C OB-Code-WebSearch checkout c44ebea
python -m venv .venv && .venv/bin/pip install -q -r OB-Code-WebSearch/requirements.txt && . .venv/bin/activate
export OB_CODE_WEBSEARCH=$PWD/OB-Code-WebSearch
python native/grade.py table        # every number in section 2, from the committed native/runs/
python native/grade.py checks       # gold answers 30/30, garbage 0/30
python versionfix/verify.py         # the table in section 1
```

`native/run_session.py` runs new sessions (it needs the `claude` CLI). It skips session ids already in `native/runs/results.jsonl` and appends new ones there, which changes the table.

