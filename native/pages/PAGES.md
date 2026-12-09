# Is an accepted route on the ticket's own vendor doc page?
Route rule as in ../RESULTS.md audit (every literal segment of one accepted route, whole word, case-insensitive). Per-URL detail: pages.jsonl. Each ticket has 1 URL (source_url = docs). WebFetch = native sessions that fetched that URL (fragment ignored): sessions with route / fetches.

| vendor | ticket | urls | plain GET | browser render | WebFetch in logs |
|---|---|---|---|---|---|
| genesys | gen_search_developer_reference | 1 | n | y | not-fetched |
| successfactors | sf_employee_coverage_config | 1 | robots-blocked | robots-blocked | not-fetched |
| successfactors | sf_get_pm_form_sections | 1 | robots-blocked | robots-blocked | not-fetched |
| successfactors | sf_pension_employee_contributions | 1 | robots-blocked | robots-blocked | not-fetched |
| successfactors | sf_query_360_job_description | 1 | robots-blocked | robots-blocked | not-fetched |
| successfactors | sf_read_review_goal | 1 | robots-blocked | robots-blocked | not-fetched |
| ukg | ukg_assignment_report | 1 | y | y | y (2/2) |
| ukg | ukg_retrieve_leave_administrator | 1 | y | y | not-fetched |
| veeva-vault | vv_copy_record_hierarchy | 1 | y | y | not-fetched |
| veeva-vault | vv_retrieve_annotation_type_metadata | 1 | y | y | not-fetched |
| workday | wd_exchange_delegate_credentials | 1 | y | y | not-fetched |
| workday | wd_list_nonrecurring_pay_choices | 1 | robots-blocked | robots-blocked | not-fetched |
| workday | wd_project_charge_rate_applications | 1 | robots-blocked | robots-blocked | not-fetched |
| workday | wd_reporting_restrictions | 1 | y | y | not-fetched |
| servicenow | 16 tickets (aggregated) | 16 | 16/16 y | 16/16 y | 0 y, 0 n, 16 not-fetched |

SAP+Workday (9 tickets): route on vendor page via browser render 2/9, via plain GET 2/9 (7 not fetched: robots-blocked).
Other vendors (control) (21 tickets): route on vendor page via browser render 21/21, via plain GET 20/21 (0 not fetched: robots-blocked).

Notes
- help.sap.com robots.txt has `User-agent: *` `Disallow: /` (Googlebot-type agents only are allowed), so all 5 SAP source_urls were skipped and not fetched by either method. Sessions did fetch other help.sap.com URLs (RESULTS.md: title-only).
- community.workday.com robots.txt is `Disallow: /` then `Allow: /sites/default/files/file-hosting/restapi/`. urllib.robotparser applies the first match and reports both OAS JSON URLs as disallowed, so they were skipped. Under RFC 9309 longest-match the Allow wins and they would be allowed. Not fetched here.
- No native session fetched the exact source_url, except the UKG job report (2/2 had the route). Sessions on SAP, Genesys, UKG, Veeva and one Workday ticket fetched other pages on the same host. Detail per URL is in pages.jsonl.
- Genesys: plain GET returns a 30-char JS shell. The rendered page lists `/api/v2/documentation/gkn/search` as an operation path (checked in the DOM). One extra browser render of this URL was made for that check.
- wd_exchange_delegate_credentials matches on `auth/oauth2/token`, which is a generic token route. 16 of the 21 control URLs are raw.githubusercontent.com markdown (no rendering involved), not vendor-rendered pages. There were no 404s, login redirects or errors: all 23 fetched URLs returned 200.
