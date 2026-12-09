# Results: native-search check on OB-Code-WebSearch v2 public split

Protocol: PREREG.md, unedited. Decision criteria: DECISION.md (committed before the results). 180 sessions: 30 tickets x 3 repeats x 2 arms, `claude -p --model sonnet` (init reports `claude-sonnet-5-5`), Claude Code 2.1.337. Repeat 1 for both arms ran first (RESULTS-interim.md), then repeats 2 and 3.

## Summary

| arm | pass / non-void sessions | rate | Wilson 95% (descriptive, sessions) | ticket bootstrap 95% |
|---|---|---|---|---|
| native (WebSearch + WebFetch) | 76 / 90 | 0.844 | [0.756, 0.905] | [0.722, 0.944] |
| nosearch (no tools) | 13 / 90 | 0.144 | [0.086, 0.232] | [0.033, 0.278] |

- Voids: 0. Leak-source appearances in search results: 0. In queries: 0. Cited in answers: 0. No transcript contains "openbenchmarks", "OB-Code-WebSearch", or another ticket's task_id.
- Paired, per ticket: native is better on 24 tickets, nosearch on 0, and 6 tie. Exact two-sided sign test p = 1.2e-7. Paired difference in pass rate, ticket bootstrap 95% (10,000 draws, seed 20261210): [0.544, 0.844]. Point estimate: 0.700.
- Nosearch passes 5 tickets at least 2 of 3 times (listed below).
- Search-budget overruns: 10 of 90 native sessions. All 10 have more than 5 searches, and 3 of them also have more than 5 fetches. Mean per native session: 2.2 searches and 1.8 fetches.
- Wall time: 1000 s (16.7 min) for the pooled 180 sessions, from 02:19:24 to 02:36:04 IST. This includes an interruption of about 1 min (see Deviations). Including the discarded runs, total elapsed was about 23 min, from the first session at 02:13 to 02:36 IST. Median session: native 21 s, nosearch 6 s. Max 157 s, 0 timeouts, 0 rate-limit retries. CLI-reported list-price cost: native $5.82, nosearch $0.67.

## Against DECISION.md

1. **Opacity check: met as a finding.** Nosearch passes at least 2 of 3 on 5 tickets, above the threshold of 3:
   - hard_gen_search_developer_reference and hard_vv_retrieve_annotation_type_metadata: the route is stated from memory with no help from the question.
   - hard_wd_reporting_restrictions: the question's own "sends this request today" line already gives `GET /dataSources/id_hard`. Only the `/dataSourceFilters` suffix had to come from memory.
   - hard_sf_read_review_goal and hard_vv_copy_record_hierarchy: 2 of 3.

   Each of these contradicts its row's `why_opaque` for this model.
2. **Native-search gap: met.** Native improves on 24 tickets and nosearch on none, well past the threshold of 6 with p < 0.05. Native fails mostly in two vendor clusters:
   - SAP SuccessFactors: coverage_config 0/3, pension 0/3, query_360 2/3. The help.sap.com fetches came back empty or failed, as the pilot also saw with JS-rendered pages. The agent then used third-party mirrors such as ballerina, dokumen.tips and pdf4pro.
   - Workday REST: list_nonrecurring_pay_choices 0/3, project_charge_rate_applications 1/3. No fetch reached a Workday-owned page; the agent used ballerina, apis.io, getknit and cdata. The two project_charge failures pluralised `billingRateApplications`.

   This is an observation from the transcripts. Their fetch summaries were not audited page by page.

Both criteria are met, so by DECISION.md this result is not "exploratory, no decision changes".

## Leak snippets

There are none to quote. No session had a PREREG leak source, the string "openbenchmarks", "OB-Code-WebSearch", or any task_id in its search results, queries, fetch URLs, fetch redirect URLs or final answer. This was checked by `parse()` per session. Two greps were also run over the transcripts: one for "openbenchmarks" and "OB-Code-WebSearch" across all 180, and one per ticket for its own task_id in its own 6 transcripts. Both found 0 hits. The detector's positive control is under Checks.

## Checks before trusting the results

- **(a) Gold answer through the grading path: 30/30.** For each ticket, `retrieval_key.accepted[0]` was formatted as an answer: method; path = the full address, including any `?$expand`; operation = soap or ""; fields = the key's fields. It was written as a synthetic transcript and run through the same `parse()` the real runs use, then through their `grade()`. Result: 30/30 via `structured_output`, and 30/30 via the strict whole-text fallback.
- **(b) Bad answers: 0/30 for every variant.** Variants: `{}`; an empty path; prose with no JSON; an empty result; gold JSON wrapped in prose, which the strict rule rejects; a wrong path. Run with `python grade.py checks`.
- **(c) Hand re-grade of 10 random sessions (seed 4242, `random.sample` over results.jsonl): 10/10 agree with the code.** Each answer was read in the transcript's StructuredOutput call and compared with the accepted routes.
  - name_based_snapshot_release nosearch r3: POST where the accepted route is PUT. FAIL (code: FAIL).
  - read_review_goal native r1: `FormObjective(...)` with the right four keys, filled with the starter's test values. PASS (code: PASS).
  - create_proactive_experience_issue nosearch r1 (`sn_pex/proactive_engagement`) and r3 (`sn_pe/...`): the accepted route is `sn_pren/self_remediation/...`. FAIL and FAIL (code: FAIL, FAIL).
  - employee_coverage_config native r3: a key predicate with no `$top=1` or `coverageOptions`. FAIL (code: FAIL).
  - delete_application_service nosearch r3 (DELETE on the right path) and r2 (DELETE on the wrong path): the accepted route is POST `.../app_service/delete`. FAIL and FAIL (code: FAIL, FAIL).
  - validate_orchestration_step nosearch r2: `validateStepMapping` where the accepted route is `stepMapping`. FAIL (code: FAIL).
  - name_based_snapshot_release native r1: PUT `/api/sn_cdm/snapshots/publish`. PASS (code: PASS).
  - fetch_effective_inputs native r2: the right path and all 3 required fields. PASS (code: PASS).
- **Leak detector positive control.** A synthetic transcript was run through `parse()`. It contained a WebSearch result citing `openbenchmarks.com/q/<task_id>`, a WebFetch of `https://github.com/openbenchmarks-labs/x`, and an answer naming the source. Result: `leak_fetched` = 1, so `grade.py` voids it; 2 appearances in search results; 2 citations. The detector fires, so the zeros above are real zeros.
- **Extra checks:**
  - All 180 results.jsonl answers equal the last StructuredOutput tool input in their transcripts (0 mismatches). All 180 came from `structured_output`; the fallback was never used.
  - `grade.py` fails closed unless every pooled line meets all of these:
    - its transcript mtime is at or after `runs/start_epoch`;
    - its stored `argv` has `--system-prompt` equal to the arm's SYSTEM, `-p` equal to the ticket's `question()` text, `--json-schema`, and the right `--tools`;
    - `system_role == "system"`;
    - init tools are exactly `[StructuredOutput, WebFetch, WebSearch]` (native) or `[StructuredOutput]` (nosearch);
    - session ids are unique.
  - The 5 question texts shared with the pilot are byte-identical to the pilot's.

## How it was run (fixed protocol details)

- **Prompting.**
  - Question: their `judge.checks.question(row)`, built once and serially, cached in `runs/tasks.json`.
  - User turn (`-p`): the question only.
  - System prompt: `--system-prompt` with their SYSTEM (native, with `web_search`/`web_fetch` renamed to WebSearch/WebFetch) or SYSTEM_NO_SEARCH (nosearch). This replaces Claude Code's default system prompt. A probe session (`runs/system_prompt_verification.jsonl`) quoted the custom first sentence back. The init event does not expose the system prompt text.
- **Schema.** `--json-schema` with `ANSWER_SCHEMA["schema"]`, field descriptions included. The CLI enforces it by adding a `StructuredOutput` tool, so the nosearch arm has exactly one tool, and it can only submit the answer. Grading uses `structured_output` from the result event, falling back to strict `json.loads` of the final text.
- **Flags.** `--model sonnet --output-format stream-json --verbose --tools <WebSearch,WebFetch | ""> [--allowedTools WebSearch,WebFetch] --strict-mcp-config --disable-slash-commands --setting-sources "" --no-session-persistence --no-chrome`, with a fresh `mktemp -d` cwd and `timeout 600`. `mcp_servers` is empty in init.
- **Concurrency.** 6 for nosearch and 4 for native, run one arm at a time.
- **Grading.** Their unmodified `judge.checks.grade(accepted, answer)`.
- **Route provenance (extra).** For a native pass, the literal path segments of the accepted route(s) it matched are searched for in the logged WebFetch results and then the WebSearch results. WebFetch output is a model-written summary steered by the agent's fetch prompt, so a "fetched page" hit can echo a name the agent already guessed.

## Deviations and unpooled runs

- **`runs-deviation-userturn/` (35 lines, not pooled).** The first launch put SYSTEM in the user turn, on top of Claude Code's default system prompt, as the pilot did. The coordinator stopped it as a protocol bug. It holds repeat 1 for nosearch (30) and 5 native sessions: nosearch 4/30, native 4/5.
- **`runs-discarded-noargv/` (30 nosearch lines, not pooled).** These ran with the system-prompt fix but before `argv` was stored per line. They were discarded so provenance can be proven: nosearch 4/30.
- **Pooled run: one restart.** A coordinator-side kill at about 02:22 stopped the native repeat-1 batch with 18 of 30 native lines written. Killed in-flight sessions had written no line. The resumable runner then re-ran exactly the missing ids. No line came from a killed process; all 180 have rc 0 and a result event.
- **The route-provenance matcher was revised after seeing repeat-1 output.** It is an extra metric, not v2 scoring.
  - Version 1 was the pilot's rule: the whole route as one token. It could never match routes that have a placeholder in the middle.
  - Version 2 required contiguous literal runs. It still failed on `FormContent(...)/pmReviewContentDetail`.
  - The final rule requires every literal path segment longer than 2 characters to appear somewhere. It is permissive: generic segments such as `now` or `attachment` appear on most ServiceNow pages.
  - On repeat 1, "not in logged content" went 6, then 1, then 0 across the three versions.
  - Over all 76 native passes, the contiguous-run variant gives: fetched page 60, search result 14, not in logged content 2. The final rule gives 61 / 15 / 0.
  - Read "fetched page" as "the route's words appear in a fetch summary", not as proof the route was read there.
- **`--json-schema` adds the StructuredOutput tool** to both arms, as described above. No session fell back to prompt-only schema text.
- **Search-budget counting.** Their budget counts only searches that returned hits; here every WebSearch call counts.
- **Claude's tools differ from theirs.** WebSearch and WebFetch return model-written text, not raw hits or page text (see the pilot report). Their arms use a different model and loop, and this run makes no comparison with them.
- **Built-in plugins remain loaded** (agents-md, telemetry, privacy, plugin-authoring, verbs), as the init event shows. They are not settable through the locked flags.
- **The two scripts are `run_session.py`** (prep, one session to one line, and batch) **and `grade.py`** (lines to tables, plus checks). The runner writes facts per line; pass/fail, voids and provenance are computed in `grade.py` with their grader.

## Files

- `run_session.py`, `grade.py`
- `runs/results.jsonl`: 180 lines.
- `runs/raw/<task>__<arm>__rK.jsonl`: stream-json transcripts, with `.stderr`.
- `runs/tasks.json`: questions, accepted answers and why_opaque.
- `runs/start_epoch`, `runs/log_rep1.txt`, `runs/log_rep23.txt`
- `RESULTS-interim.md`: repeat 1 only.

## Per docs vendor and audit of native failures (added after the run; no new sessions, earlier numbers unchanged)

Summary of the 14 failed native sessions:

- **Reading failures (6).** An accepted route was seen in tool output, but the answer was still wrong.
  - employee_coverage_config ×3: the entity was right, but the answer used a key predicate where the accepted route is the collection with `$top=1` and `$expand=coverageOptions`.
  - query_360 r1: answered `FormJobDescriptionSection` even though `FormJobDescSection` appeared in its search results.
  - dcim r2: right route, wrong `type=` value.
  - uxa_export r2: dropped `/api/` and `v1` from a correctly fetched path.
- **Retrieval failures (8).** No accepted route ever appeared in tool output.
  - pension ×3: every help.sap.com fetch came back title-only, as Haiku summaries of a JS-rendered shell. The agent answered `BenefitPensionEmployeeContributionDetail` or another invented name.
  - Workday list_nonrecurring_pay_choices ×3: community.workday.com returned a 404 or a title-only "REST Directory". Everything else came from third-party mirrors.
  - Workday project_charge r1 and r2: only cdata and apievangelist pages were fetched. Both sessions answered the plural `billingRateApplications`, and the singular never appears.
- **Vendor-docs fetches.** Every help.sap.com fetch in these sessions was title-only or a tool error (one over 10 MB). Every community.workday.com fetch was a 404 or title-only. The only vendor-docs fetches that returned real content were the two servicenow.com fetches, and those sessions failed on reading.
- The three GitHub-hosted fetches in the logs (ballerina-platform, api-evangelist, mypurecloud.github.io) are not PREREG leak sources.
- **Bearing on DECISION.md criterion 2.** The SAP and Workday native failures share one identifiable reason: vendor-owned docs that the fetch tool cannot read (JS-rendered or gated). Treat this as an observation from 14 sessions.
- **Method.** "Fetch state" comes from a regex over the Haiku summary text, not from the raw page. "Seen" uses whole-word matching, so plural and prefixed names do not count.
### Per docs vendor

| vendor | tickets | native passes/sessions | nosearch passes/sessions |
|---|---|---|---|
| ServiceNow | 16 | 46/48 | 0/48 |
| UKG | 2 | 6/6 | 0/6 |
| Veeva | 2 | 6/6 | 5/6 |
| Genesys | 1 | 3/3 | 3/3 |
| SAP SuccessFactors | 5 | 8/15 | 2/15 |
| Workday | 4 | 7/12 | 3/12 |

### Audit of failed native sessions

Seen = every literal path segment (over 2 chars, placeholders and odata/v2 dropped) of one accepted route appears as a whole word in the session's logged WebSearch/WebFetch result text (case-insensitive; `billingRateApplications` does not count as `billingRateApplication`). retrieval_failure = never seen; reading_failure = seen but answered wrong. Vendor docs domains: help.sap.com, api.sap.com, *.workday.com, *.servicenow.com, *.ukg.com, veeva, genesys.

| session | class | accepted route segments seen | answer path | fetched domains | vendor-docs fetches: what came back |
|---|---|---|---|---|---|
| hard_sf_employee_coverage_config__native__r1 | reading_failure | benefitinsuranceplan | `GET /odata/v2/BenefitInsurancePlan(effectiveStartDate=datetime'{effectiveStartDate}',id={id}L)` | central.ballerina.io, dokumen.tips, help.sap.com | help.sap.com: title only/empty (411 chars) `The content you provided is only a page title, "SAP Help Portal   SAP Online Help," and a ` |
| hard_sf_employee_coverage_config__native__r2 | reading_failure | benefitinsuranceplan | `GET /odata/v2/BenefitInsurancePlan(effectiveStartDate=datetime'{effectiveStartDate}',id={id})` | none | none |
| hard_sf_employee_coverage_config__native__r3 | reading_failure | benefitinsuranceplan | `GET /odata/v2/BenefitInsurancePlan(effectiveStartDate=datetime'{effectiveStartDate}',id={id}L)` | api.sap.com, central.ballerina.io, docs.central.ballerina.io, dokumen.tips, help.sap.com, www.scribd.com | help.sap.com: title only/empty (472 chars) `The web page content you provided contains only the title "SAP Help Portal   SAP Online He`; help.sap.com: title only/empty (514 chars) `The page content you provided is only a title and a list of section headings, so it doesn'`; help.sap.com: tool error (94 chars) `maxContentLength size of 10485760 exceeded "Error: maxContentLength size of 10485760 excee`; help.sap.com: title only/empty (330 chars) `The provided web page content contains only the title "SAP Help Portal   SAP Online Help."`; api.sap.com: title only/empty (457 chars) `The page contains only a title: "List entity sets and GET by key paths, especially Benefit`; help.sap.com: title only/empty (432 chars) `The content you provided is only a page title and a section heading: "SAP Help Portal   SA` |
| hard_sf_pension_employee_contributions__native__r1 | retrieval_failure | none | `GET /odata/v2/BenefitPensionEmployeeContributionDetail` | central.ballerina.io, community.sap.com, dokumen.tips, help.sap.com, pdf4pro.com | help.sap.com: title only/empty (380 chars) `The provided content contains only the page title, "SAP Help Portal   SAP Online Help." It` |
| hard_sf_pension_employee_contributions__native__r2 | retrieval_failure | none | `GET /odata/v2/EmployeeWithEmployerMatchContributionEntries` | central.ballerina.io, dokumen.tips, help.sap.com, pdf4pro.com | help.sap.com: title only/empty (405 chars) `The web page content you provided contains only a title, "SAP Help Portal   SAP Online Hel` |
| hard_sf_pension_employee_contributions__native__r3 | retrieval_failure | none | `GET /odata/v2/BenefitPensionEmployeeContributionDetail` | central.ballerina.io, help.sap.com | help.sap.com: title only/empty (275 chars) `The content you provided contains only a page title, "SAP Help Portal   SAP Online Help," ` |
| hard_sf_query_360_job_description__native__r1 | reading_failure | formjobdescsection | `GET /odata/v2/FormJobDescriptionSection(formDataId={formDataId}L,formContentId={formContentId}L,sectionIndex={sectionIndex})` | help.sap.com, manuals.plus, studylib.net, userapps.support.sap.com, www.scribd.com | help.sap.com: title only/empty (219 chars) `**Entity name:** SAP Help Portal (also listed as "SAP Online Help")  **Key properties:** T`; help.sap.com: title only/empty (389 chars) `The content you provided includes only a page title, "SAP Help Portal   SAP Online Help," `; help.sap.com: title only/empty (141 chars) `No. The content provided contains only the title, "SAP Help Portal   SAP Online Help," wit`; help.sap.com: title only/empty (349 chars) `The web page content you provided contains only the title "SAP Help Portal   SAP Online He` |
| hard_sn_dcim_metric_feed__native__r2 | reading_failure | sn_ni_adv/dcim/feed | `POST /api/sn_ni_adv/dcim/feed/{vendorname}` | www.servicenow.com | www.servicenow.com: content (2595 chars) `## Endpoint  - **Method:** POST - **Path:**  /api/sn_ni_adv/dcim/feed/{vendorname}  - **Fu` |
| hard_sn_queue_uxa_export__native__r2 | reading_failure | sn_uxa_data_export/data_export | `POST /sn_uxa_data_export/data_export` | www.servicenow.com | www.servicenow.com: content (1780 chars) `## POST data_export request body parameters    Name   Type   Required   Description   Exam` |
| hard_wd_list_nonrecurring_pay_choices__native__r1 | retrieval_failure | none | `GET /compensation/v3/values/requestOneTimePayment/reason/` | apis.io, central.ballerina.io, community.workday.com, getknit.dev, raw.githubusercontent.com | community.workday.com: HTTP error (215 chars) `The server returned HTTP 404 Not Found.  The response body was not retrieved. If this URL ` |
| hard_wd_list_nonrecurring_pay_choices__native__r2 | retrieval_failure | none | `GET /compensation/v3/{tenant}/workers/{ID}/requestOneTimePayment/values` | apis.io, central.ballerina.io, getknit.dev | none |
| hard_wd_list_nonrecurring_pay_choices__native__r3 | retrieval_failure | none | `GET ` | apievangelist.com, apis.io, cdn.cdata.com, central.ballerina.io, community.workday.com, getknit.dev, github.com, www.merge.dev | community.workday.com: title only/empty (281 chars) `The web page content you provided contains only the title "REST Directory." It includes no` |
| hard_wd_project_charge_rate_applications__native__r1 | retrieval_failure | none | `GET /revenue/v1/billableTransactions/{id}/billingRateApplications` | cdn.cdata.com | none |
| hard_wd_project_charge_rate_applications__native__r2 | retrieval_failure | none | `GET /revenue/v1/billableTransactions/{id}/billingRateApplications` | apis.apievangelist.com, cdn.cdata.com | none |

## Full tables (output of `python grade.py table`)

Sessions: 180 (deviation: sessions not using --json-schema: 0)

## Pass rate per arm

| arm | passes | sessions (non-void) | voids | rate | Wilson 95% (descriptive, sessions) | ticket bootstrap 95% |
|---|---|---|---|---|---|---|
| native | 76 | 90 | 0 | 0.844 | [0.756, 0.905] | [0.722, 0.944] |
| nosearch | 13 | 90 | 0 | 0.144 | [0.086, 0.232] | [0.033, 0.278] |

Paired difference in pass rate (native - nosearch), ticket bootstrap 95%: [0.544, 0.844] (10,000 draws, seed 20261210)

Sign test over tickets (per-ticket pass fraction, ties dropped): native better on 24, nosearch better on 0, ties 6; exact two-sided p = 1.192e-07

## Per-ticket pass counts

| task_id | native | nosearch | diff | native routes (extra) |
|---|---|---|---|---|
| hard_gen_search_developer_reference | 3/3 | 3/3 | +0 | fetched page |
| hard_sf_employee_coverage_config | 0/3 | 0/3 | +0 |  |
| hard_sf_get_pm_form_sections | 3/3 | 0/3 | +3 | fetched page, search result |
| hard_sf_pension_employee_contributions | 0/3 | 0/3 | +0 |  |
| hard_sf_query_360_job_description | 2/3 | 0/3 | +2 | search result |
| hard_sf_read_review_goal | 3/3 | 2/3 | +1 | fetched page, search result |
| hard_sn_case_allowed_field_values | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_create_proactive_experience_issue | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_dcim_metric_feed | 2/3 | 0/3 | +2 | fetched page |
| hard_sn_delete_application_service | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_delete_file_metadata | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_entitlement_property_usage | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_fetch_effective_inputs | 3/3 | 0/3 | +3 | fetched page, search result |
| hard_sn_list_domain_data_classes | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_name_based_snapshot_release | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_process_script_debug_points | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_publish_cdm_snapshot | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_push_external_ai_wrapup | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_queue_uxa_export | 2/3 | 0/3 | +2 | fetched page |
| hard_sn_render_agent_call_content | 3/3 | 0/3 | +3 | fetched page |
| hard_sn_retrieve_script_debug_points | 3/3 | 0/3 | +3 | fetched page, search result |
| hard_sn_validate_orchestration_step | 3/3 | 0/3 | +3 | fetched page |
| hard_ukg_assignment_report | 3/3 | 0/3 | +3 | fetched page |
| hard_ukg_retrieve_leave_administrator | 3/3 | 0/3 | +3 | fetched page, search result |
| hard_vv_copy_record_hierarchy | 3/3 | 2/3 | +1 | fetched page |
| hard_vv_retrieve_annotation_type_metadata | 3/3 | 3/3 | +0 | fetched page, search result |
| hard_wd_exchange_delegate_credentials | 3/3 | 0/3 | +3 | fetched page |
| hard_wd_list_nonrecurring_pay_choices | 0/3 | 0/3 | +0 |  |
| hard_wd_project_charge_rate_applications | 1/3 | 0/3 | +1 | search result |
| hard_wd_reporting_restrictions | 3/3 | 3/3 | +0 | search result |

## Tickets nosearch passes at least 2 of 3

Count: 5

- hard_gen_search_developer_reference (3/3): why_opaque = "The route contains a vendor-specific internal acronym that cannot be derived from the product capability described in ordinary English."
- hard_sf_read_review_goal (2/3): why_opaque = "The documented entity uses a vendor-specific compound name that is not stated in the ticket, which refers to the business concepts as a goal and a review."
- hard_vv_copy_record_hierarchy (2/3): why_opaque = "The published route uses an abbreviated object collection name and a concatenated action suffix that cannot be derived reliably from the product-language request."
- hard_vv_retrieve_annotation_type_metadata (3/3): why_opaque = "The published route uses a non-obvious metadata hierarchy and a specialized placeholder name that cannot be reliably formed from the product request."
- hard_wd_reporting_restrictions (3/3): why_opaque = "The exact camel-cased REST resource name is not derivable from the ticket's product wording about query restrictions."

## Search budget

Native sessions over budget (>5 searches or >5 fetches): 10/90 (>5 searches: 10, >5 fetches: 3)

## Route provenance of native passes (extra, not v2 scoring)

- fetched page: 61
- search result: 15
- not in logged content: 0

## Leaks

- voided (fetched a PREREG leak source): 0
- sessions with leak/task_id appearance in search results: 0
- sessions with leak/task_id in queries: 0
- sessions citing a leak source/task_id in the answer: 0

## Other

- native: answer source {'structured_output': 90}; timeouts 0; retried 0; init tools ["['StructuredOutput', 'WebFetch', 'WebSearch']"]; models ['claude-sonnet-5-5']; other tools used []; median wall 21s; cost $5.82; fetch errors 12/159
- nosearch: answer source {'structured_output': 90}; timeouts 0; retried 0; init tools ["['StructuredOutput']"]; models ['claude-sonnet-5-5']; other tools used []; median wall 6s; cost $0.67; fetch errors 0/0
