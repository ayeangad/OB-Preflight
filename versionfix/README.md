# versionfix

**Bug.** `judge/checks.py` treats an API version segment like a placeholder, so any text fills it: `GET /odata/keyauditx/BenefitInsurancePlan?...` passes where the key says `/odata/v2/BenefitInsurancePlan...`, and the same holds on 14 of the 30 public rows.

**Fix.** `fix.patch` changes `checks.py` only, +7/-4 lines in two hunks (4 code lines in, 3 out; the rest are comments). In `_segments` a version becomes its own token `v#` (only `{placeholder}` stays `{}`), and in `_same` an answer's own `{version}` placeholder still matches a version slot, because docs write it that way (Veeva: `/api/{version}/...`).

| check (`keyaudit/.venv/bin/python versionfix/verify.py`) | original | patched |
|---|---:|---:|
| gold answers accepted | 30/30 | 30/30 |
| upstream `cases.jsonl`, verdict changes | - | 0 of 30 |
| `cases.jsonl` here as expected (4 versions pass, 3 junk fail, 1 `{version}` passes) | 5/8 | 8/8 |
| version slot -> junk (`v2` -> `keyauditx`), accepted | 14/14 | 0/14 |
| version slot -> other version (`v2` -> `v1`), accepted | 14/14 | 14/14 |
| `{placeholder}` slot -> other text, accepted | 16/16 | 16/16 |
| every other mutant from `reports/keyaudit.json`, verdict changes | - | 0 of 342 |
| 360 real answers (`native/runs`, `native/codex/runs`), verdict changes | - | 0 (188 pass either way) |

`verify.py` applies `fix.patch` to a temp copy of the vendored judge (or `$OB_CODE_WEBSEARCH/judge`) and exits 1 if any number differs.
