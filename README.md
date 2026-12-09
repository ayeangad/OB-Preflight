# Claude Code's own search on OB-Code-WebSearch v2 (public tickets)

Your 30 public v2 tickets, your `question()` text, your system prompts, your grader. One agent, two arms: built-in search and fetch, and no tools. 3 repeats, 180 sessions, pre-registered, and no session reached an answer file.

| docs vendor | tickets | built-in search | no tools |
| --- | --- | --- | --- |
| ServiceNow | 16 | 46 / 48 | 0 / 48 |
| UKG | 2 | 6 / 6 | 0 / 6 |
| Veeva | 2 | 6 / 6 | 5 / 6 |
| Genesys | 1 | 3 / 3 | 3 / 3 |
| SAP SuccessFactors | 5 | 8 / 15 | 2 / 15 |
| Workday | 4 | 7 / 12 | 3 / 12 |
| **All** | **30** | **76 / 90** | **13 / 90** |

Search beats no tools on 24 tickets and loses on none (exact sign test over tickets, p = 1.2e-7).

1. **ServiceNow is 16 of the 30 tickets, and built-in search clears it (46/48).** The misses are in SAP and Workday.
2. **The misses are mostly retrieval.** In 8 of the 14 failed sessions, the right route never appeared in anything the agent searched or fetched. Every help.sap.com fetch came back with only the page title or failed, and every community.workday.com fetch was a 404 or title-only, so the agent answered from third-party mirrors. In the other 6, the route appeared but the answer was still wrong.
3. **Five tickets pass with no tools in at least 2 of 3 repeats.** Their `why_opaque` notes say the route can't be guessed; for this model, it can. The five are listed in `native/RESULTS.md`.

## One grader bug, with a fix

A version segment in an accepted route matches *any* text, so `/odata/keyauditx/...` passes where the key says `/odata/v2/...`. This affects 14 of the 30 public rows. The cause is `judge/checks.py:277`, which turns `v2` into a free slot. The fix keeps the intent, so `v1` still matches `v2`, but junk no longer does: 14 wrong answers now fail, gold stays 30/30, and no other verdict changes. See `versionfix/`.

## Reproduce

```sh
git clone https://github.com/openbenchmarks-labs/OB-Code-WebSearch && git -C OB-Code-WebSearch checkout c44ebea
export OB_CODE_WEBSEARCH=$PWD/OB-Code-WebSearch     # a venv with its requirements.txt
python native/grade.py table                          # every number above, from native/runs/
python native/grade.py checks                         # gold 30/30, garbage 0/30
python native/run_session.py one hard_sf_get_pm_form_sections native 1   # one new session (needs the claude CLI)
```

## What this is not

- **Not a row on your board.** Your arms run gpt-6-sol in your loop with raw vendor results. This is Claude Sonnet in Claude Code, whose search and fetch return model-written summaries. No comparison with your rows is made.
- **Not the private set.** It covers 30 public tickets, so the interval is wide: built-in search scores 72–94% when you resample tickets.
- **Not a cost figure.** Sessions ran on a subscription.

Protocol: `native/PREREG.md`. Decision rule, written before results: `native/DECISION.md`. Full results, failure audit and deviations: `native/RESULTS.md`.
