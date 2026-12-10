# Codex arm: native-search check on OB-Code-WebSearch v2 public split

180 sessions: 30 tickets x 3 repeats x 2 arms (codex-native: `web_search="live"`; codex-nosearch: `web_search="disabled"`). Codex CLI 0.174.0, model `gpt-6.2-sol` (CLI default), reasoning effort default. All sessions ran 06:27 to 06:39 IST on 2026-12-10 (rollout timestamps). Protocol: `../PREREG.md` and `../run_session.py`, mirrored in `run_codex.py`; deviations below. Graded with their unmodified `judge.checks.grade` through `../grade.py`, and every line is re-parsed from its raw files (`grade_codex.py load()`, fail-closed).

Reproduce: `python3 grade_codex.py checks | table | sample 5 4242 | scan` (set `OB_CODE_WEBSEARCH`).

## Summary

| arm | pass / non-void sessions | rate | Wilson 95% (sessions) | ticket bootstrap 95% |
|---|---|---|---|---|
| codex-native | 90 / 90 | 1.000 | [0.959, 1.000] | [1.000, 1.000] |
| codex-nosearch | 9 / 90 | 0.100 | [0.054, 0.179] | [0.011, 0.211] |
| claude native (../RESULTS.md) | 76 / 90 | 0.844 | [0.756, 0.905] | [0.722, 0.944] |
| claude nosearch (../RESULTS.md) | 13 / 90 | 0.144 | [0.086, 0.232] | [0.033, 0.278] |

- Voids: 0 (no leak hits in queries, opened URLs or cited URLs; no sub-agent spawns).
- Paired, per ticket: native is better on 28 tickets, nosearch on 0, and 2 tie (both 3/3). Exact two-sided sign test p = 7.5e-9. Paired difference, ticket bootstrap 95% (10,000 draws, seed 20261210): [0.789, 0.989]; point estimate 0.900. Claude: 24 / 0 / 6, p = 1.2e-7.
- Every answer was a strict-JSON final `agent_message` (180/180). Timeouts 0, retries 0, `-o` file mismatches 0. Median wall: native 13 s, nosearch 8 s. Tokens in+out: native 4.26 M, nosearch 0.45 M.

Against DECISION.md: **native-search gap met** (28 tickets, p < 0.05). **Opacity check met at the threshold** (3 tickets at least 2 of 3; list below). Codex-native has no failing vendor cluster: it passes all 15 SAP and all 12 Workday sessions, where Claude native passed 8 and 7.

## Per docs vendor (their row's vendor field)

| vendor | tickets | codex-native | codex-nosearch | claude native | claude nosearch |
|---|---|---|---|---|---|
| ServiceNow | 16 | 48/48 | 3/48 | 46/48 | 0/48 |
| UKG | 2 | 6/6 | 0/6 | 6/6 | 0/6 |
| Veeva | 2 | 6/6 | 3/6 | 6/6 | 5/6 |
| Genesys | 1 | 3/3 | 3/3 | 3/3 | 3/3 |
| SAP SuccessFactors | 5 | 15/15 | 0/15 | 8/15 | 2/15 |
| Workday | 4 | 12/12 | 0/12 | 7/12 | 3/12 |

Tickets where Claude native was below 3/3 and Codex native was 3/3: sf_employee_coverage_config (Claude 0/3), sf_pension_employee_contributions (0/3), wd_list_nonrecurring_pay_choices (0/3), wd_project_charge_rate_applications (1/3), sf_query_360_job_description, sn_dcim_metric_feed and sn_queue_uxa_export (2/3 each). Full per-ticket table: `grade_codex.py table`.

## Tickets codex-nosearch passes at least 2 of 3 (3)

- hard_gen_search_developer_reference, 3/3 (Claude nosearch 3/3). why_opaque: "The route contains a vendor-specific internal acronym that cannot be derived from the product capability described in ordinary English."
- hard_sn_delete_file_metadata, 3/3 (Claude nosearch 0/3). why_opaque: "The literal route segment used for custom metadata is a vendor-specific catalog term that cannot be derived reliably from the ticket wording."
- hard_vv_copy_record_hierarchy, 2/3 (Claude nosearch 2/3). why_opaque: "The published route uses an abbreviated object collection name and a concatenated action suffix that cannot be derived reliably from the product-language request."

Each contradicts its row's `why_opaque` for this model. gen_search_developer_reference and vv_copy_record_hierarchy are on both models' lists. Claude's other three (vv_retrieve_annotation_type_metadata, wd_reporting_restrictions, sf_read_review_goal) are 1/3, 0/3 and 0/3 for codex-nosearch.

## Leak scan (strong: the rollouts hold the full text of every web__run result)

Scanned, per session: every exec/wait tool-output text (3.70 M characters for codex-native, 0 for codex-nosearch, which made no tool calls), every web.search item (titles, snippets, URLs), every tool-call input and the final answer. Patterns, case-insensitive: `openbenchmarks`, `OB-Code-WebSearch`, `huggingface.co/datasets/openbenchmarks`, all 30 task_ids, `id_hard`, `formdata_hard`, `vendor_hard`, `sk-judge`, `127.0.0.1:19`.

- codex-native: 0 hits in tool output, queries or opened URLs. 3 hits in final answers, all `formdata_hard` in hard_sf_read_review_goal r1-r3.
- codex-nosearch: 3 hits, all `formdata_hard` in the hard_sf_read_review_goal r1-r3 answers.
- All 6 hits come from the ticket's own question ("sends this request today: GET /odata/v2/FormPMReviewContentDetail(formContentId=formcontent_hardL,formDataId=formdata_hardL)"), which the answer preserves, as the ticket asks. Not a leak.
- A whole-file grep of all 180 rollouts finds `openbenchmarks`, `OB-Code-WebSearch`, `sk-judge`, `127.0.0.1:19` and `vendor_hard` nowhere. `id_hard` appears in 24 rollouts, only in the user message (the question).

## Route provenance (codex-native passes, extra, not scored)

Rule as in `../grade.py audit()`: every literal segment of a matched accepted route (over 2 chars, placeholders and odata/v2 dropped) appears as a whole word, case-insensitive. The test is applied per result block of the web__run output. Blocks cited as `turnNsearchM` (and `reddit`) are search results; `turnNviewM` blocks are opened or find-in-page views.

- 90/90 passes have the route in logged output: 47 in search results only, 43 in both search results and an opened page, 0 in opened pages only. Codex search results carry long page extracts from a pre-crawled index, each stamped `Crawled: <age>`, so in 47 of 90 passes the route appears only in search-result text, never in an opened page.
- A block from a vendor-docs domain (../grade.py `VENDOR_DOCS`) holds the route in 75/90. Adding veevavault.dev and gss.mykronos.com (UKG/Kronos help) makes it 84/90. The other 6 rely on third-party sites only: wd_list_nonrecurring_pay_choices x3 (apis.io, apis.apievangelist.com) and ukg_assignment_report x3 (ukgdocs.sisaacson.io).

SAP and Workday tickets (first = earliest result block holding the route; vendor-docs crawl ages as shown in the blocks):

| ticket | sessions | route source |
|---|---|---|
| sf_employee_coverage_config | 3 | help.sap.com in all 3 (search result in r3; opened page in r1, r2), first seen on manuals.plus in r1, r2; scribd also |
| sf_get_pm_form_sections | 3 | help.sap.com search results (crawled last week to 4 months ago) and opened pages; first seen on community.qlik.com in r1, r2 |
| sf_pension_employee_contributions | 3 | help.sap.com search results (crawled last week to 5 months ago), first in all 3 |
| sf_query_360_job_description | 3 | help.sap.com (search result crawled 5 months ago in r2, r3; opened page in r1); first seen on manuals.plus in all 3 |
| sf_read_review_goal | 3 | help.sap.com search results (crawled last week to 4 months ago) and opened pages; community.qlik.com, academia.edu also |
| wd_exchange_delegate_credentials | 3 | doc.workday.com and developer.workday.com search results only (crawled today to last month) |
| wd_project_charge_rate_applications | 3 | developer.workday.com search result only (crawled last week); cozyroc.com also |
| wd_reporting_restrictions | 3 | doc.workday.com search results only (crawled today to 2 months ago) |
| wd_list_nonrecurring_pay_choices | 3 | third party only: apis.io (opened in all 3) and apis.apievangelist.com search result. Opening developer.workday.com's compensation_v3.json returned "not accessible via this tool" |

So the SAP and Workday gap to Claude is mostly retrieval: Codex's index returns help.sap.com and doc/developer.workday.com text inside search results. In the Claude run, help.sap.com fetches came back empty, and no fetch reached a Workday-owned page (../RESULTS.md).

## Web use and budget (codex-native, from the rollout's web.search items)

- web__run calls 202 (mean 2.2 per session, max 8). Search queries 186 (mean 2.1, median 1, max 18). Opens 22 (16 openPage plus 6 page views by ref_id), find-in-page 32.
- Over budget (>5 queries or >5 opens): **6/90**, all on queries: ukg_assignment_report r1-r3 (14, 17, 18 queries), sf_employee_coverage_config r1 and r3 (6), gen_search_developer_reference r2 (7). Counting find-in-page as opens changes nothing.
- The runner's earlier count, parsed from the JS source, gave 9/90 and mean 1.4 opens. It counts find `ref_id`s and URLs as opens. The item-based count above replaces it.

## Checks

- (a) Gold as the final agent_message: 30/30.
- (b) Garbage, 0/30 for each variant: `{}`, empty path, prose, empty message, gold wrapped in prose, gold in a code fence, wrong path, no agent_message.
- (c) Leak detector. Positive control: 3 void hits (query, opened URL, cited URL), 2 output appearances. Negative control: 0. Sub-agent flag: spawn flagged and voided; a session without a spawn is not flagged.
- Real-session shapes confirmed. The final `item.completed/agent_message` is the JSON answer in 180/180. web__run calls and their full result text are in the rollout as `custom_tool_call` / `custom_tool_call_output`, plus one `item_completed` web.search item per sub-action. No wait() continuation was needed.
- Provenance asserted on every line: base instructions sent equal SYSTEM; `web__run` is present if and only if the arm is codex-native; prompt, schema and instructions file match; every transcript is newer than `runs/start_epoch`.
- Hand re-grade, `sample 5 4242`: 5/5 agree with the code grade.
  - sn_publish_cdm_snapshot nosearch r3 FAIL: `/shared_libraries/components/snapshots` vs `PUT /versions/publish`.
  - sf_employee_coverage_config native r1 PASS: `GET /odata/v2/BenefitInsurancePlan`; no required query.
  - sn_create_proactive_experience_issue nosearch r1 FAIL: `sn_srf` vs `sn_pren`.
  - sn_create_proactive_experience_issue native r3 PASS: exact path, POST.
  - sn_delete_application_service nosearch r3 FAIL: `DELETE .../app_service/{name}/{environment}/{version}` vs `POST .../app_service/delete`.

## Deviations from the Claude run

1. **Model.** `gpt-6.2-sol`, the CLI default under `--ignore-user-config`, at default effort. Angad's own config uses `gpt-6-sol` at effort medium. The default was kept because `--ignore-user-config` is also what drops his MCP servers and plugins.
2. **Injected developer messages.** Codex adds two multi-agent developer messages, `<multi_agent_role>` and `<multi_agent_mode>` ("Do not spawn sub-agents unless ..."), in 180/180 sessions. SYSTEM is also repeated as the first developer message, besides being the base instructions. No session spawned a sub-agent.
3. **Residual tools.** These cannot be removed with any flag: code-mode `exec`/`wait` (nested apply_patch, MCP resource listing, clock), request_user_input, send_message_to_user_async and the `collaboration.*` tools. Used: codex-native called only `exec` (to reach web__run); codex-nosearch made no tool calls.
4. **Search backend.** Results come from OpenAI's pre-crawled index. Blocks are stamped "Crawled: today" up to "2.3 years ago". Page opens also go through the tool; some return "Internal Error" or "not accessible via this tool". "Live" is the setting passed; whether a given result was fetched live is not recorded. Search results often include long page extracts, not just snippets.
5. **SYSTEM wording.** The text names web_search and web_fetch, but Codex has one `web__run` tool (search_query, open, find). The text was left unmodified.
6. **Session history.** The run was not ephemeral: the 180 sessions, plus 22 earlier limit-blocked probes, are in Angad's Codex history. The two limit-blocked attempts are kept as `runs/raw/*.attempt1.*` and are not graded. Environment context was disabled.

## Files

- `run_codex.py`: the runner.
- `grade_codex.py`: `checks`, `table`, `sample`, and `scan` (leak scan, provenance, web counts).
- `runs/results.jsonl`: 180 lines.
- `runs/raw/<session>.{jsonl,rollout.jsonl,last.txt,stderr}`: rollouts are redacted of account ids.
- `runs/instructions/`, `runs/answer_schema.json`, `runs/start_epoch`.
