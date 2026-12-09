# gradefix: summary

A patch to a copy of the OB-Code-WebSearch judge at `c44ebea` (`gradefix/judge/`). The vendored judge is not modified. Full diff: `gradefix/PATCH.diff` (`diff -ru vendor/.../judge gradefix/judge`): `checks.py` +46 / -4, `README.md` +2 / -1, `cases.jsonl` +30 appended lines.

## Headline: on the public 30 it changes no verdict today

- 35 accepted right calls across the 30 public keys. Of these, **0** declare a non-empty `required_query`, **0** declare a non-empty `with`, and **0** declare `auth`. `auth` is a new, optional field, so no key has it yet.
- The patch therefore newly enforces **nothing** on the current public keys. The `required_query`, `with` and `auth` checks only take effect when a key declares them. The auth check is a no-op on every current key.
- One `with` exists at the `answers` level, not on an accepted call: `hard_sf_get_pm_form_sections` `answers[2].with = ["pmReviewContentDetail"]`. Its accepted call, `accepted[2]`, already enforces it through `?$expand=pmReviewContentDetail`, which the grader has checked since `e9f482c` ("`with` requirements the grader never read move into fields or `$expand`").

## Why

`judge/README.md:16` at `c44ebea`:

> The grader does not read the key's `required_query` or `with` fields, or any header. About 14 keys do not yet list an input that their ticket names, so on those questions an answer without that input passes.

The Stand recorder also kept no headers (`SEEN.append` in `checks.py`), and its `query` dict (from `parse_qs`) dropped blank and repeated parameters.

## What changed (`gradefix/judge/checks.py`)

1. **Recording.** Each request the Stand records now also carries:
   - `query_string`: the raw query, which keeps blank and repeated parameters.
   - `headers`: every header, by lower-case name. `Authorization` is cut to its scheme (`Bearer`, `Basic`). Any other header whose name looks like a credential (`*key*`, `*token*`, `*auth*`, `Cookie`, ...) is cut to its name with an empty value.

   Existing keys are unchanged, so `harness/answer.py::_sent_call` and `question()` read recordings exactly as before.
2. **`required_query`.** `{name: value}` on a right call is checked the same way as `fields` (`name=value`, a bool as `true`/`false`; an empty value means the name only). It is folded into `_gives_all`, so it applies to REST and SOAP alike. The semantics come from the deleted `judge/retrieval.py` (`ccaca7d^`, `_query_ok`). That function compared values exactly; here they are compared without case or punctuation, like `fields`.
3. **`with`.** Each OData navigation listed must be reached, either as a trailing step in the call's path (`/Entity(...)/nav`, which `_rest_route` now accepts for a listed word) or as a top-level `$expand` name. Unmet words are appended to the existing `need` list, so the existing `$expand` regex does the check.
4. **`auth` (new optional key field).** `{"in": "header"|"query", "name": ...}`. A call fails if it sends the name in the other place:
   - for a header credential, in the address query or as a `name=value` field;
   - for a query credential, in `headers`.

   A query credential must also be present in the address query or fields. A header credential must be present in `headers` only when the call carries `headers`. An agent answer (`ANSWER_SCHEMA` is strict and has no headers) is never failed for leaving it out. A key without `auth` checks nothing.
5. **`README.md`.** Line 16 now documents the three fields. The `cases.jsonl` bullet notes that a case may carry its own `accepted`.

**Removed (out of scope):** a header-presence obligation field and the interception of `requests`/`urllib`. Recording still intercepts httpx only. That is enough for the public 30: every gold and starter uses httpx, and no gold or starter imports `requests` or `urllib`. A fix using another client is not recorded, as before.

**To make header checks bite on recordings:** this needs one line outside the judge, in `harness/answer.py::_sent_call`: pass `request.get("headers")` through as `"headers"`. `gradefix/selfcheck.py::sent_call` does exactly this. Upstream's harness is not edited.

## Before and after

Commands run offline (loopback Stand only), with Python 3.11, httpx 0.28.1 and `-B`.

**Upstream self-check** (`python -B -m harness.answer data/questions.jsonl` in a scratch export of the clone at `c44ebea`, with `judge/` swapped):

| | vendored judge (before) | gradefix judge (after) |
|---|---|---|
| reference fixes accepted and starters refused (30 questions) | 0 failed | 0 failed |
| `judge/cases.jsonl` cases on public questions | 30, 0 wrong | 30, 0 wrong |
| search backends build | 38 of 50 setups | 38 of 50 setups |

Upstream's self-check filters cases by public question id. It therefore skips the 30 new cases, which use synthetic ids and their own `accepted`, and its count stays at 30.

**`gradefix/selfcheck.py`** runs the same judge half, plus the cases that carry their own `accepted`:

| | before (vendored judge plus the new cases file) | after |
|---|---|---|
| questions: gold accepted, starter refused | 30, 0 failed | 30, 0 failed |
| existing cases (public questions) | 30, 0 wrong | 30, 0 wrong |
| new planted cases | 30, **14 wrong** | 30, **0 wrong** |

The 14 cases the vendored judge gets wrong break down as:
- 13 wrong answers it accepts: required_query value 2, required_query name/bool 2, `with` 2, auth header 3, auth query 3, auth SOAP 1;
- 1 right answer it refuses: `with` reached by a path step.

## New planted cases (`gradefix/judge/cases.jsonl`, lines 31 to 60)

Each line has `"set": "gradefix"`, `"kind": "planted"`, a synthetic `question` id and an inline `accepted`. There are no comment lines, because upstream calls `json.loads` on every line.

| question id | key declares | + (expected true) | - (expected false) |
|---|---|---|---|
| `gradefix_required_query_value` | `required_query {"$top": 1}` | `?$top=1`; field `$top=1` | missing; `$top=5` |
| `gradefix_required_query_name` | `{"sysparm_query": "", "sysparm_display_value": true}` | both in query; both in fields | name missing; `=false` |
| `gradefix_with` | `with ["pmReviewContentDetail"]` | `/FormContent(...)/pmReviewContentDetail`; `?$expand=`; field `$expand=` | neither; another `$expand`; another step |
| `gradefix_auth_header` | `auth header Authorization` | answer without headers; recorded `authorization: Bearer`; field `Authorization: Bearer {token}` | headers recorded without it; in the query; as `authorization=` field |
| `gradefix_auth_query` | `auth query api_key` | `?api_key=`; field `api_key` | missing; header only; in both places |
| `gradefix_auth_soap` | SOAP plus `auth header` | header recorded | headers recorded without it |
| `gradefix_no_new_fields` | none (backward compatibility) | headers without auth; credential-looking query names | wrong path |

## What-if, not a result

This assumes keys declared `auth: {"in": "header", "name": "Authorization"}` and the harness passed recorded headers through. The test deleted one `"Authorization"`, `"Content-Type"` or `"Accept"` line from each gold's headers dict, which gives 70 mutants.

- **Today:** all 70 are accepted.
- **Patched judge, keys as they are:** all 70 are still accepted.
- **Patched judge, with `auth` declared:** all 30 golds are still accepted. All 30 Authorization-drop mutants are refused.
- **Content-Type (7) and Accept (33) drops:** these are not covered. httpx sends its own default `Accept` and `Content-Type` when the line is removed, so those mutants still send the header.

Closing keyaudit witnesses against this patch is keyaudit's run, not claimed here.

## Files

- `gradefix/judge/` (patched copy: `checks.py`, `README.md`, `cases.jsonl`; other files unchanged)
- `gradefix/PATCH.diff`
- `gradefix/selfcheck.py` (offline runner: `python -B gradefix/selfcheck.py <dir holding judge/> <questions.jsonl>`)
