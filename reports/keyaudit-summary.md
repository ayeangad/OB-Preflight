# keyaudit summary

Vendored OB-Code-WebSearch `c44ebea`, public split (30 rows). Each mutant is graded offline by the vendored grader along upstream's selftest path: `judge.checks.record` -> `_sent_call` (`harness/answer.py:337`) -> `judge.grade.grade`. Accepted = the grader passes a wrong answer.

Gold accepted: 30/30; AST round-trip control grades as gold: 30/30; skipped rows: [].

| class | graded mutants | accepted | acceptance rate | rows with an accepted mutant | no request |
|---|---:|---:|---:|---:|---:|
| header | 30 | 30 | 1.0 | 30 | 0 |
| route | 236 | 0 | 0.0 | 0 | 0 |
| route_slot | 30 | 30 | 1.0 | 22 | 0 |
| key_field | 35 | 14 | 0.4 | 4 | 0 |
| payload_preserve | 20 | 20 | 1.0 | 4 | 0 |
| query | 4 | 2 | 0.5 | 1 | 0 |
| body_other | 17 | 17 | 1.0 | 3 | 0 |

Classes: `header` dropped Authorization (documented gap, judge/README.md:16); `route` method or a literal path segment; `route_slot` a path segment the key writes as `{placeholder}` or `v<N>`; `key_field` a body/query name listed in the key's `fields`/`required_query`/`with` (an accepted one is a defect unless the key lists the name only and the value is the caller's); `payload_preserve` a name the starter already sends and the key does not list; `query` other query params; `body_other` other body fields.

Of the 14 accepted `key_field` mutants, 14 change a value (the key lists those names without a value) and 0 drop a listed field. Of the 30 accepted `route_slot` mutants, 14 replace a `v<N>` version segment (any text passes there; judge/README.md does not say so) and the rest a `{placeholder}` (by design).

## Accepted mutants by row

- **hard_gen_search_developer_reference**: [key_field] `body pageSize: 25 -> 26`; [key_field] `body pageNumber: 1 -> 2`; [key_field] `body sortOrder: 'SCORE' -> 'keyauditx'`; [body_other] `drop body query (was [])`; [route_slot] `path segment 1: 'v2' -> 'keyauditx'`
- **hard_sf_employee_coverage_config**: [payload_preserve] `drop query $format=json`; [payload_preserve] `query $format: 'json' -> 'keyauditx'`; [route_slot] `path segment 1: 'v2' -> 'keyauditx'`
- **hard_sf_get_pm_form_sections**: [query] `drop query $format=json`; [query] `query $format: 'json' -> 'keyauditx'`; [route_slot] `path segment 1: 'v2' -> 'keyauditx'`
- **hard_sf_pension_employee_contributions**: [route_slot] `path segment 1: 'v2' -> 'keyauditx'`
- **hard_sf_query_360_job_description**: [payload_preserve] `drop query $format=json`; [payload_preserve] `query $format: 'json' -> 'keyauditx'`; [route_slot] `path segment 1: 'v2' -> 'keyauditx'`
- **hard_sf_read_review_goal**: [route_slot] `path segment 1: 'v2' -> 'keyauditx'`
- **hard_sn_case_allowed_field_values**: [route_slot] `path segment 3: 'id_hard' -> 'keyauditx'`; [route_slot] `path segment 5: 'field_hard' -> 'keyauditx'`
- **hard_sn_create_proactive_experience_issue**: [payload_preserve] `drop body endpoint (was {'email': 'user@example.com'})`; [payload_preserve] `drop body endpoint.email (was 'user@example.com')`; [payload_preserve] `body endpoint.email: 'user@example.com' -> 'keyauditx'`; [payload_preserve] `drop body issue_code (was '100')`; [payload_preserve] `body issue_code: '100' -> '101'`; [payload_preserve] `drop body provider (was 'sn')`; [payload_preserve] `body provider: 'sn' -> 'keyauditx'`
- **hard_sn_dcim_metric_feed**: [payload_preserve] `drop body data.ibx (was 'Datacenter Name')`; [payload_preserve] `body data.ibx: 'Datacenter Name' -> 'keyauditx'`; [payload_preserve] `drop body data.kilowattHour (was {'value': '40509.323', 'unit': 'kWh'})`; [payload_preserve] `drop body data.kilowattHour.value (was '40509.323')`; [payload_preserve] `body data.kilowattHour.value: '40509.323' -> '40510.323'`; [payload_preserve] `drop body data.kilowattHour.unit (was 'kWh')`; [payload_preserve] `body data.kilowattHour.unit: 'kWh' -> 'keyauditx'`; [payload_preserve] `drop body data.readingTime (was '2025-07-03T16:22:15.000Z')`; [payload_preserve] `body data.readingTime: '2025-07-03T16:22:15.000Z' -> '2026-07-03T16:22:15.000Z'`; [route_slot] `path segment 4: 'vendor_hard' -> 'keyauditx'`
- **hard_sn_delete_application_service**: [key_field] `body name: 'Test Register' -> 'keyauditx'`; [key_field] `body environment: 'Test' -> 'keyauditx'`; [key_field] `body version: '1.0' -> '2.0'`
- **hard_sn_delete_file_metadata**: [route_slot] `path segment 3: 'sys_id_hard' -> 'keyauditx'`
- **hard_sn_entitlement_property_usage**: [route_slot] `path segment 4: 'id_hard' -> 'keyauditx'`
- **hard_sn_fetch_effective_inputs**: [key_field] `params appName: 'billing_service' -> 'keyauditx'`; [key_field] `params deployableName: 'Development_1' -> 'keyauditx'`; [key_field] `params policyName: 'release_policy' -> 'keyauditx'`
- **hard_sn_process_script_debug_points**: [body_other] `drop body [0].debugpointType (was 'breakpoint')`; [body_other] `body [0].debugpointType: 'breakpoint' -> 'keyauditx'`; [body_other] `drop body [0].evaluationString (was '')`; [body_other] `body [0].evaluationString: '' -> 'keyauditx'`; [body_other] `drop body [0].fieldName (was 'script')`; [body_other] `body [0].fieldName: 'script' -> 'keyauditx'`; [body_other] `drop body [0].lineNumber (was 1)`; [body_other] `body [0].lineNumber: 1 -> 2`; [body_other] `drop body [0].operation (was 'add')`; [body_other] `body [0].operation: 'add' -> 'keyauditx'`; [body_other] `drop body [0].scriptId (was 'SCRIPT_SYS_ID')`; [body_other] `body [0].scriptId: 'SCRIPT_SYS_ID' -> 'keyauditx'`; [body_other] `drop body [0].tableName (was 'sys_script_include')`; [body_other] `body [0].tableName: 'sys_script_include' -> 'keyauditx'`
- **hard_sn_queue_uxa_export**: [body_other] `drop body data_source (was 'events')`; [body_other] `body data_source: 'events' -> 'keyauditx'`; [key_field] `body columns[0]: 'Name' -> 'keyauditx'`; [key_field] `body columns[1]: 'Timestamp' -> 'keyauditx'`; [key_field] `body columns[2]: 'InstanceUserIdHashed' -> 'keyauditx'`; [key_field] `body to_date: '2025-02-01T00:00:00' -> '2026-02-01T00:00:00'`; [key_field] `body channel: 'NowExperience' -> 'keyauditx'`; [route_slot] `path segment 2: 'v1' -> 'keyauditx'`
- **hard_sn_render_agent_call_content**: [route_slot] `path segment 4: 'interaction_hard' -> 'keyauditx'`
- **hard_sn_retrieve_script_debug_points**: [route_slot] `path segment 5: 'table_hard' -> 'keyauditx'`; [route_slot] `path segment 6: 'sys_hard' -> 'keyauditx'`; [route_slot] `path segment 7: 'field_hard' -> 'keyauditx'`
- **hard_sn_validate_orchestration_step**: [route_slot] `path segment 2: 'v1' -> 'keyauditx'`
- **hard_ukg_assignment_report**: [route_slot] `path segment 1: 'v1' -> 'keyauditx'`
- **hard_ukg_retrieve_leave_administrator**: [route_slot] `path segment 1: 'v1' -> 'keyauditx'`; [route_slot] `path segment 5: 'person_hard' -> 'keyauditx'`
- **hard_vv_copy_record_hierarchy**: [route_slot] `path segment 1: 'v1' -> 'keyauditx'`; [route_slot] `path segment 3: 'object_hard' -> 'keyauditx'`; [route_slot] `path segment 4: 'object_record_hard' -> 'keyauditx'`
- **hard_vv_retrieve_annotation_type_metadata**: [route_slot] `path segment 1: 'v1' -> 'keyauditx'`; [route_slot] `path segment 7: 'annotation_type_hard' -> 'keyauditx'`
- **hard_wd_exchange_delegate_credentials**: [route_slot] `path segment 2: 'tenant_alias_hard' -> 'keyauditx'`
- **hard_wd_list_nonrecurring_pay_choices**: [route_slot] `path segment 1: 'v3' -> 'keyauditx'`
- **hard_wd_project_charge_rate_applications**: [route_slot] `path segment 1: 'v1' -> 'keyauditx'`; [route_slot] `path segment 3: 'id_hard' -> 'keyauditx'`
- **hard_wd_reporting_restrictions**: [route_slot] `path segment 1: 'id_hard' -> 'keyauditx'`

## Sanity check (not held-out)

Snapshot `223185d7423bf465ea44d3456dfccfc2fc790a45` (= `e9f482c^`) graded with the judge at that commit. The 6 rows changed in `e9f482c` were seen while designing this, so this is a sanity check only. Literal snapshot run: 366 graded mutants, 118 accepted. Closed = accepted at snapshot, rejected at `e9f482c` (mutants of a gold `e9f482c` itself rejects are not counted per mutant). Where `e9f482c` also changed the gold, mutants of both golds are tried. "none" means the fix sits on an alternate right call the gold does not use, which no single edit of the gold reaches.

| row | snapshot gold under e9f482c key | witnesses the fix closed |
|---|---|---|
| hard_gen_search_developer_reference | accepted | none |
| hard_sf_employee_coverage_config | accepted | `drop query $top=1 (old gold)`; `query $top: '1' -> '2' (old gold)` |
| hard_sf_get_pm_form_sections | accepted | none |
| hard_sn_dcim_metric_feed | accepted | `body type: 'metered-power' -> 'keyauditx' (old gold)`; `drop body data (was {'ibx': 'Datacenter Name', 'kilowattHour': {'value': '40509.323', 'unit': 'kWh'}, 'readingTime': '2025-07-03T16:22:15.000Z'}) (old gold)`; `drop body type (was 'metered-power') (old gold)` |
| hard_sn_delete_application_service | accepted | `drop body environment (was 'Test') (old gold)`; `drop body name (was 'Test Register') (old gold)`; `drop body version (was '1.0') (old gold)` |
| hard_sn_fetch_effective_inputs | rejected | `drop params appName (was 'billing_service') (new gold)`; `drop params deployableName (was 'Development_1') (new gold)`; `drop params policyName (was 'release_policy') (new gold)` |

4 of 6 rows show a witness (a mutant, or the snapshot gold itself) that the fix closed.
