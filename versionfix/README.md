# versionfix

**Bug.** `_segments` turns an API version segment (`v2`) into the same `{}` as a caller placeholder, and `_same` lets `{}` match any segment, so on `hard_sf_employee_coverage_config` the answer `GET /odata/keyauditx/BenefitInsurancePlan?...$expand=coverageOptions` passes for the key `/odata/v2/BenefitInsurancePlan...`.

**Fix** (`judge/checks.py`, `_segments`; full diff in `PATCH.diff`): a version becomes its own token, so it matches only another version, while `{placeholder}` keeps matching anything.

```python
out.append('{}' if free else re.sub(r'^v\d+(\.\d+)?$', 'v#', s.lower()))   # free: \{[^}]*\} only
```

**Before/after** (public split, 30 rows, upstream selftest path `record -> _sent_call -> grade`; `python versionfix/verify.py` with the pinned-httpx venv):

| check | vendored | versionfix |
|---|---:|---:|
| gold fixes accepted | 30/30 | 30/30 |
| starters graded as expected | 30/30 | 30/30 |
| upstream `cases.jsonl` verdicts as expected | 30/30 | 30/30 (0 changed) |
| version segment -> other text (`v2` -> `keyauditx`), accepted | 14/14 | 0/14 |
| version swapped (`v2` -> `v1`, `v1` -> `v2`, `v3` -> `v1`), accepted | 14/14 | 14/14 |
| `{placeholder}` segment -> other text, accepted | 16/16 | 16/16 |
| all other mutants (358), verdict changed | - | 0 |
| new `set: versionfix` cases as expected (3 pass, 3 fail, 1 placeholder pass) | 4/7 | 7/7 |

Side effect: an answer that writes its own placeholder where the key has a version (`/odata/{version}/...`) no longer passes, consistent with `_same`'s rule that the agent's own placeholder matches only a placeholder.
