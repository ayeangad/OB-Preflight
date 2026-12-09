# referee: static scope and parity review of vendor-adapter PRs (appendix)

This is a review list of candidates, each with exact lines. It is not a precision or recall score. Reference labels come from **our manual audit**: our own reading of the same 13 vendor self-add PRs and 2 third-party adds. Those labels are not ground truth.

- How to run: `python -m referee batch` writes one file per PR to `reports/referee/<pr>.json`. To check a single PR: `python -m referee check --repo <clone> --diff <pr.diff> --vendor <name> --out <json>`.
- Evidence is `<diff stem>:<line>`, numbered as `cat -n` shows the .diff, plus `path:line` in the post-image. Peer and precedent refs are `path:line` at the clone's HEAD.
- Precedent rule: a finding whose pattern the same detector also finds in incumbent adapter code (at HEAD, excluding the vendor itself) drops to **low**, and its refs are listed. The one exception is rival-arm edits, which have no incumbent analogue and stay high.
- The checker is deterministic: it uses stdlib only, no network, and reads files through `git show HEAD:` or base blobs. Two runs give byte-identical JSON.

## Findings per PR (automated)

### OB-Code-WebSearch_52_Specstreamai (specstream, vendor self-add)

- **high** `scope.rival_arm_edit`: Edits tavily's arm (TavilySearch.fetch) in shared file harness/search.py [OB-Code-WebSearch_52_Specstreamai:57; OB-Code-WebSearch_52_Specstreamai:58] (precedent: none found)
- **medium** `hygiene.no_tests`: No test or fixture for the new adapter [] (precedent: none found)
- **low** `cost.zero_on_empty`: Pricing says empty replies are not billed [OB-Code-WebSearch_52_Specstreamai:182; OB-Code-WebSearch_52_Specstreamai:183; OB-Code-WebSearch_52_Specstreamai:186] (precedent: tools/exa.yaml:9, tools/exa.yaml:20, tools/exa.yaml:28 (was medium))
- **low** `hygiene.stale_base`: .env.example changed on main since the PR base [OB-Code-WebSearch_52_Specstreamai:1] (precedent: none found)
- **low** `hygiene.stale_base`: README.md changed on main since the PR base [OB-Code-WebSearch_52_Specstreamai:18] (precedent: none found)
- **low** `hygiene.stale_base`: harness/search.py changed on main since the PR base [OB-Code-WebSearch_52_Specstreamai:31] (precedent: none found)
- **low** `parity.literal_cap`: Literal cap objective.strip()[:2000] [OB-Code-WebSearch_52_Specstreamai:105] (precedent: harness/search.py:1065, harness/search.py:1049 (was medium))
- **low** `scope.shared_doc_edit`: README.md: 1 changed line(s) that do not name specstream [OB-Code-WebSearch_52_Specstreamai:26] (precedent: none found)

### OB-Company-News_12_Specstreamai (specstream, vendor self-add)

- **low** `hygiene.stale_base`: harness/registry.py changed on main since the PR base [OB-Company-News_12_Specstreamai:105] (precedent: none found)
- **low** `hygiene.stale_base`: README.md changed on main since the PR base [OB-Company-News_12_Specstreamai:13] (precedent: none found)
- **low** `hygiene.stale_base`: harness/adapters/README.md changed on main since the PR base [OB-Company-News_12_Specstreamai:46] (precedent: none found)

### OB-Company-Search-Multi-Turn_9_Specstreamai (specstream, vendor self-add)

- **low** `cost.vendor_reported`: Board cost comes from the vendor's own reply [OB-Company-Search-Multi-Turn_9_Specstreamai:104; OB-Company-Search-Multi-Turn_9_Specstreamai:106] (precedent: harness/adapters/context.py:49, harness/adapters/context.py:54 (was medium))
- **low** `hygiene.stale_base`: harness/search_tools.py changed on main since the PR base [OB-Company-Search-Multi-Turn_9_Specstreamai:108] (precedent: none found)
- **low** `hygiene.stale_base`: harness/tests/test_search_tools.py changed on main since the PR base [OB-Company-Search-Multi-Turn_9_Specstreamai:120] (precedent: none found)
- **low** `parity.literal_cap`: Literal cap objective.strip()[:2000] [OB-Company-Search-Multi-Turn_9_Specstreamai:91] (precedent: harness/adapters/you.py:35 (was medium))
- **low** `parity.timeout_range`: fetch timeout [60.0] is outside the peer range [90.0, 120.0] [OB-Company-Search-Multi-Turn_9_Specstreamai:92] (precedent: none found)

### OpenFinSearch_8_Specstreamai (specstream, vendor self-add)

- **medium** `parity.literal_cap`: Literal cap objective.strip()[:2000] [OpenFinSearch_8_Specstreamai:130] (precedent: none found)
- **low** `cost.vendor_reported`: Board cost comes from the vendor's own reply [OpenFinSearch_8_Specstreamai:107; OpenFinSearch_8_Specstreamai:108] (precedent: harness/adapters/keenable.py:18 (was medium))
- **low** `hygiene.stale_base`: README.md changed on main since the PR base [OpenFinSearch_8_Specstreamai:11] (precedent: none found)
- **low** `hygiene.stale_base`: harness/adapters/README.md changed on main since the PR base [OpenFinSearch_8_Specstreamai:44] (precedent: none found)
- **low** `parity.timeout_range`: fetch timeout [60.0] is outside the peer range [90.0, 120.0] [OpenFinSearch_8_Specstreamai:131] (precedent: none found)

### OB-Company-Enrichment-Firmographics_22_Specstreamai (specstream, vendor self-add)

- **high** `parity.latency_includes_postprocessing`: latency_ms is our wall clock and the timed span includes post-processing [OB-Company-Enrichment-Firmographics_22_Specstreamai:111; OB-Company-Enrichment-Firmographics_22_Specstreamai:133; OB-Company-Enrichment-Firmographics_22_Specstreamai:126; harness/README.md:32] (precedent: none found)
- **medium** `cost.zero_on_empty`: Pricing says empty replies are not billed [OB-Company-Enrichment-Firmographics_22_Specstreamai:280] (precedent: none found)
- **low** `cost.zero_on_empty`: Billing drops to 0: 1 if data['sources'] else 0 [OB-Company-Enrichment-Firmographics_22_Specstreamai:122] (precedent: harness/adapters/company_enrich.py:75, harness/adapters/company_enrich.py:70 (was medium))
- **low** `hygiene.layout_absent`: tests/ does not exist on main (96426e3) [OB-Company-Enrichment-Firmographics_22_Specstreamai:140] (precedent: none found)
- **low** `hygiene.stale_base`: .env.example changed on main since the PR base [OB-Company-Enrichment-Firmographics_22_Specstreamai:1] (precedent: none found)
- **low** `hygiene.stale_base`: AGENTS.md changed on main since the PR base [OB-Company-Enrichment-Firmographics_22_Specstreamai:10] (precedent: none found)
- **low** `hygiene.stale_base`: README.md changed on main since the PR base [OB-Company-Enrichment-Firmographics_22_Specstreamai:31] (precedent: none found)
- **low** `hygiene.stale_base`: harness/README.md changed on main since the PR base [OB-Company-Enrichment-Firmographics_22_Specstreamai:47] (precedent: none found)
- **low** `parity.answer_field_missing`: Result rows never set error_class [OB-Company-Enrichment-Firmographics_22_Specstreamai:132] (precedent: harness/adapters/apollo.py, harness/adapters/company_enrich.py, harness/adapters/coresignal.py (was medium))
- **low** `scope.shared_doc_edit`: AGENTS.md: 1 changed line(s) that do not name specstream [OB-Company-Enrichment-Firmographics_22_Specstreamai:27] (precedent: none found)
- **low** `scope.shared_doc_edit`: harness/README.md: 1 changed line(s) that do not name specstream [OB-Company-Enrichment-Firmographics_22_Specstreamai:55] (precedent: none found)

### OB-LegalQA-Document-Parsing_5_Specstreamai (specstream, vendor self-add)

- **medium** `cost.unit_mismatch`: Comment prices per document, key is usd_per_page [OB-LegalQA-Document-Parsing_5_Specstreamai:266; OB-LegalQA-Document-Parsing_5_Specstreamai:269] (precedent: none found)
- **medium** `parity.cache_claim`: Declares no vendor cache, but reads a cache-origin field [OB-LegalQA-Document-Parsing_5_Specstreamai:260; OB-LegalQA-Document-Parsing_5_Specstreamai:118] (precedent: none found)
- **low** `cost.vendor_reported`: Board cost comes from the vendor's own reply [OB-LegalQA-Document-Parsing_5_Specstreamai:115; OB-LegalQA-Document-Parsing_5_Specstreamai:124; OB-LegalQA-Document-Parsing_5_Specstreamai:143] (precedent: harness/adapters/datalab.py:111 (was medium))

### OB-Code-WebSearch_63_asavor (string, vendor self-add)

- **medium** `hygiene.no_tests`: No test or fixture for the new adapter [] (precedent: none found)
- **medium** `scope.shared_code_edit`: Changes shared code in harness/search.py (classify_failure) without naming string [OB-Code-WebSearch_63_asavor:134] (precedent: none found)
- **low** `hygiene.stale_base`: harness/search.py changed on main since the PR base [OB-Code-WebSearch_63_asavor:34] (precedent: none found)
- **low** `scope.shared_doc_edit`: README.md: 1 changed line(s) that do not name string [OB-Code-WebSearch_63_asavor:20] (precedent: none found)
- **low** `scope.vendor_branch_in_shared`: Adds a string-specific branch inside shared classify_failure (harness/search.py) [OB-Code-WebSearch_63_asavor:133] (precedent: harness/search.py:2017, harness/search.py:2020, harness/search.py:2025 (was medium))

### OB-Company-News_28_asavor (string, vendor self-add)

- no findings


### OB-Company-Search-Multi-Turn_16_asavor (string, vendor self-add)

- **low** `hygiene.stale_base`: harness/search_tools.py changed on main since the PR base [OB-Company-Search-Multi-Turn_16_asavor:104] (precedent: none found)
- **low** `hygiene.stale_base`: harness/tests/test_search_tools.py changed on main since the PR base [OB-Company-Search-Multi-Turn_16_asavor:116] (precedent: none found)

### OpenFinSearch_25_srezai-team (srezai, vendor self-add)

- **medium** `cost.currency_conversion`: Price converted from another currency [OpenFinSearch_25_srezai-team:101; OpenFinSearch_25_srezai-team:102] (precedent: none found)
- **medium** `hygiene.no_tests`: No test or fixture for the new adapter [] (precedent: none found)
- **low** `cost.no_price_source`: Pricing block cites no source URL [OpenFinSearch_25_srezai-team:108; OpenFinSearch_25_srezai-team:109; OpenFinSearch_25_srezai-team:110] (precedent: tools/brave.yaml, tools/firecrawl.yaml, tools/nimble.yaml (was medium))
- **low** `parity.snippet_from_content`: Snippet built from page field(s) ['content'] [OpenFinSearch_25_srezai-team:72] (precedent: harness/adapters/tavily.py:23 (was medium))
- **low** `parity.timeout_default`: search request in search_request sets no timeout; falls back to shared default 90.0 [OpenFinSearch_25_srezai-team:62; harness/search_api.py:106] (precedent: harness/adapters/firecrawl.py:13, harness/adapters/keenable.py:32, harness/adapters/nimble.py:28 (was medium))
- **low** `parity.timeout_default`: fetch request in fetch_request sets no timeout; falls back to shared default 90.0 [OpenFinSearch_25_srezai-team:84; harness/search_api.py:106] (precedent: harness/adapters/exa.py:31, harness/adapters/firecrawl.py:24, harness/adapters/keenable.py:43 (was medium))

### OB-LegalQA-Document-Parsing_7_NathanHufft (truemarkdown, vendor self-add)

- **high** `endpoint.env_base_url`: Base URL read from env TRUEMARKDOWN_API_URL [OB-LegalQA-Document-Parsing_7_NathanHufft:79] (precedent: none found)
- **medium** `cost.local_credits`: Credits computed locally when the reply is silent [OB-LegalQA-Document-Parsing_7_NathanHufft:69] (precedent: none found)
- **medium** `hygiene.env_example_missing`: TRUEMARKDOWN_API_URL is read but not in .env.example [OB-LegalQA-Document-Parsing_7_NathanHufft:79] (precedent: none found)
- **medium** `hygiene.env_example_missing`: TRUEMARKDOWN_API_KEY is read but not in .env.example [OB-LegalQA-Document-Parsing_7_NathanHufft:80] (precedent: none found)
- **medium** `parity.timeout_default`: search request in _parse_via_batch sets no timeout; falls back to shared default None [OB-LegalQA-Document-Parsing_7_NathanHufft:123] (precedent: none found)
- **medium** `parity.timeout_default`: search request in parse sets no timeout; falls back to shared default None [OB-LegalQA-Document-Parsing_7_NathanHufft:91] (precedent: none found)
- **low** `cost.no_price_source`: Pricing block cites no source URL [OB-LegalQA-Document-Parsing_7_NathanHufft:256; OB-LegalQA-Document-Parsing_7_NathanHufft:258; OB-LegalQA-Document-Parsing_7_NathanHufft:268; OB-LegalQA-Document-Parsing_7_NathanHufft:269] (precedent: tools/astra.yaml, tools/extend.yaml, tools/fable.yaml (was medium))
- **low** `cost.vendor_reported`: Board cost comes from the vendor's own reply [OB-LegalQA-Document-Parsing_7_NathanHufft:66] (precedent: harness/adapters/datalab.py:111 (was medium))
- **low** `hygiene.tuned_on_public_split`: Setup choice based on the benchmark's public split [OB-LegalQA-Document-Parsing_7_NathanHufft:37] (precedent: none found)

### OB-Company-Enrichment-Funding_1_chriskim2273 (fundingwire, vendor self-add)

- **high** `cost.no_usd`: Pricing has no dollar value (usd: null) [OB-Company-Enrichment-Funding_1_chriskim2273:169] (precedent: none found)
- **high** `hygiene.layout_absent`: tools/ does not exist on main (b56eb91) [OB-Company-Enrichment-Funding_1_chriskim2273:151] (precedent: none found)
- **high** `hygiene.layout_absent`: harness/adapters/ does not exist on main (b56eb91) [OB-Company-Enrichment-Funding_1_chriskim2273:51] (precedent: none found)
- **medium** `cost.vendor_reported`: Board cost comes from the vendor's own reply [OB-Company-Enrichment-Funding_1_chriskim2273:88; OB-Company-Enrichment-Funding_1_chriskim2273:89] (precedent: none found)
- **medium** `endpoint.gateway_host`: Endpoint is a raw cloud gateway: https://oia5pwm9y8.execute-api.us-east-1.amazonaws.com/prod [OB-Company-Enrichment-Funding_1_chriskim2273:67] (precedent: none found)
- **medium** `endpoint.vendor_only_keys`: Keys only obtainable from the vendor [OB-Company-Enrichment-Funding_1_chriskim2273:174] (precedent: none found)
- **medium** `hygiene.no_tests`: No test or fixture for the new adapter [] (precedent: none found)
- **medium** `parity.timeout_default`: search request in lookup sets no timeout; falls back to shared default None [OB-Company-Enrichment-Funding_1_chriskim2273:107] (precedent: none found)
- **medium** `parity.timeout_default`: search request in lookup sets no timeout; falls back to shared default None [OB-Company-Enrichment-Funding_1_chriskim2273:117] (precedent: none found)
- **low** `hygiene.stale_base`: .env.example changed on main since the PR base [OB-Company-Enrichment-Funding_1_chriskim2273:1] (precedent: none found)
- **low** `hygiene.stale_base`: AGENTS.md changed on main since the PR base [OB-Company-Enrichment-Funding_1_chriskim2273:13] (precedent: none found)
- **low** `hygiene.stale_base`: README.md changed on main since the PR base [OB-Company-Enrichment-Funding_1_chriskim2273:26] (precedent: none found)

### voice-code-bench_3_Nathan-Roll1 (oruk, vendor self-add)

- **high** `scope.rival_arm_edit`: Edits modal's arm (_ModalProviderAdapter.transcribe) in shared file scripts/voice_code_bench/providers/__init__.py [voice-code-bench_3_Nathan-Roll1:243; voice-code-bench_3_Nathan-Roll1:244; voice-code-bench_3_Nathan-Roll1:246; voice-code-bench_3_Nathan-Roll1:247] (precedent: none found)
- **high** `scope.rival_arm_edit`: Edits modal's arm (_ModalProviderAdapter.endpoint_or_api) in shared file scripts/voice_code_bench/providers/__init__.py [voice-code-bench_3_Nathan-Roll1:259] (precedent: none found)
- **medium** `scope.shared_code_edit`: Changes shared code in scripts/voice_code_bench/models.py (STT_MODELS) without naming oruk [voice-code-bench_3_Nathan-Roll1:188; voice-code-bench_3_Nathan-Roll1:192; voice-code-bench_3_Nathan-Roll1:193; voice-code-bench_3_Nathan-Roll1:195] (precedent: none found)
- **medium** `scope.shared_code_edit`: Changes shared code in scripts/voice_code_bench/providers/__init__.py (PROVIDER_REGISTRY) without naming oruk [voice-code-bench_3_Nathan-Roll1:273] (precedent: none found)
- **low** `scope.shared_code_edit`: Changes shared code in tests/test_provider_helpers.py (ProviderHelperTests.test_oruk_fourier_2b_hosted_provider_and_metadata.model) without naming oruk [voice-code-bench_3_Nathan-Roll1:333] (precedent: none found)
- **low** `scope.shared_code_edit`: Changes shared code in tests/test_provider_helpers.py (ProviderHelperTests.test_oruk_fourier_2b_hosted_provider_and_metadata) without naming oruk [voice-code-bench_3_Nathan-Roll1:334; voice-code-bench_3_Nathan-Roll1:341; voice-code-bench_3_Nathan-Roll1:342; voice-code-bench_3_Nathan-Roll1:343] (precedent: none found)
- **low** `scope.shared_code_edit`: Changes shared code in tests/test_provider_helpers.py (ProviderHelperTests.test_oruk_fourier_2b_hosted_provider_and_metadata.meta) without naming oruk [voice-code-bench_3_Nathan-Roll1:337] (precedent: none found)
- **low** `scope.shared_code_edit`: Changes shared code in tests/test_provider_helpers.py (ProviderHelperTests.test_modal_oruk_fourier_2b_delegation_and_metadata.model) without naming oruk [voice-code-bench_3_Nathan-Roll1:364] (precedent: none found)
- **low** `scope.shared_code_edit`: Changes shared code in tests/test_provider_helpers.py (ProviderHelperTests.test_modal_oruk_fourier_2b_delegation_and_metadata) without naming oruk [voice-code-bench_3_Nathan-Roll1:365; voice-code-bench_3_Nathan-Roll1:366; voice-code-bench_3_Nathan-Roll1:368; voice-code-bench_3_Nathan-Roll1:371] (precedent: none found)
- **low** `scope.vendor_branch_in_shared`: Adds a oruk-specific branch inside shared _ModalProviderAdapter.transcribe (scripts/voice_code_bench/providers/__init__.py) [voice-code-bench_3_Nathan-Roll1:241; voice-code-bench_3_Nathan-Roll1:242; voice-code-bench_3_Nathan-Roll1:245; voice-code-bench_3_Nathan-Roll1:248] (precedent: scripts/voice_code_bench/providers/__init__.py:106, scripts/voice_code_bench/providers/__init__.py:114, scripts/voice_code_bench/providers/__init__.py:123 (was medium))
- **low** `scope.vendor_branch_in_shared`: Adds a oruk-specific branch inside shared _ModalProviderAdapter.endpoint_or_api (scripts/voice_code_bench/providers/__init__.py) [voice-code-bench_3_Nathan-Roll1:257; voice-code-bench_3_Nathan-Roll1:258; voice-code-bench_3_Nathan-Roll1:260; voice-code-bench_3_Nathan-Roll1:261] (precedent: scripts/voice_code_bench/providers/__init__.py:139, scripts/voice_code_bench/providers/__init__.py:144, scripts/voice_code_bench/providers/__init__.py:149 (was medium))

### OB-Company-Search-Multi-Turn_17_spk-2005 (tako, third-party add)

- **low** `cost.no_price_source`: Pricing block cites no source URL [OB-Company-Search-Multi-Turn_17_spk-2005:219; OB-Company-Search-Multi-Turn_17_spk-2005:220; OB-Company-Search-Multi-Turn_17_spk-2005:221] (precedent: tools/brave.yaml, tools/exa.yaml, tools/keenable.yaml (was medium))
- **low** `hygiene.stale_base`: harness/search_tools.py changed on main since the PR base [OB-Company-Search-Multi-Turn_17_spk-2005:68] (precedent: none found)
- **low** `hygiene.stale_base`: harness/tests/test_search_tools.py changed on main since the PR base [OB-Company-Search-Multi-Turn_17_spk-2005:80] (precedent: none found)
- **low** `parity.timeout_default`: search request in search sets no timeout; falls back to shared default 90.0 [OB-Company-Search-Multi-Turn_17_spk-2005:31; harness/tool_api.py:217] (precedent: harness/adapters/context.py:15, harness/adapters/firecrawl.py:13, harness/adapters/linkup.py:14 (was medium))

### OpenFinSearch_17_spk-2005 (linkup, third-party add)

- **low** `cost.no_price_source`: Pricing block cites no source URL [OpenFinSearch_17_spk-2005:114; OpenFinSearch_17_spk-2005:115; OpenFinSearch_17_spk-2005:116; OpenFinSearch_17_spk-2005:121] (precedent: tools/brave.yaml, tools/firecrawl.yaml, tools/nimble.yaml (was medium))
- **low** `parity.snippet_from_content`: Snippet built from page field(s) ['content'] [OpenFinSearch_17_spk-2005:58] (precedent: harness/adapters/tavily.py:23 (was medium))
- **low** `parity.timeout_default`: fetch request in fetch_request sets no timeout; falls back to shared default 90.0 [OpenFinSearch_17_spk-2005:62; harness/search_api.py:106] (precedent: harness/adapters/exa.py:31, harness/adapters/firecrawl.py:24, harness/adapters/keenable.py:43 (was medium))

## Comparison with our manual audit (review list)

Notation: R = the checker reproduced it, M = missed, N = new from the checker, FP = known false positive.

- **Code#52 SpecStream**
  - R: the Tavily fetch `query[:2000]` edit, as `scope.rival_arm_edit` (high) at `:57-58`. Its content has precedent in the TinyFish `[:2000]` (search.py:1049, 1065), recorded in the JSON as `related_construct`.
  - R: SpecStream's own `[:2000]`, which drops to low on that precedent.
  - N: stale base on all 3 modified files.
  - N: "bills_empty: false" (low, precedent).
  - N: `no_tests`. The repo has no per-vendor test files, so this is noise here.
- **News#12 SpecStream**
  - R: stale base, which matches the manual "will conflict". Otherwise clean, which matches the manual F.
  - M: the 3 `class: main` setups (manual note only).
- **MT#9 SpecStream**
  - R: vendor-reported cost through `actual_cost`, low on precedent (context.py), which matches the manual "repo-wide gap".
  - N: fetch timeout 60 is below the peer range (low). Literal cap low.
- **OFS#8 SpecStream**
  - R: `reported_cost`, low on precedent (keenable). Manual: F.
  - N: `[:2000]` objective cap is medium, because OFS has no incumbent literal cap. Fetch timeout lower than peers (low).
- **Firmo#22 SpecStream**
  - R: wall-clock `latency_ms` spans `extract_from_results` (high). The cited contract is harness/README.md:32.
  - R: `1 if sources else 0` is found, but low because company_enrich bills 0 on not_found. Manual: S. The closest peers, Nimble and Seltz, bill 1, so this is a disagreement for a reviewer to settle.
  - R: missing `error_class` is found, but low because several incumbents also omit it. Manual: S.
  - N: the AGENTS.md count "15 setups" -> "14 setups" falls under `shared_doc_edit`. The PR also creates a `tests/` directory that does not exist on main.
- **Legal#5 SpecStream**
  - R: pricing comment says "per 1,000 documents" but the key is `usd_per_page` (medium).
  - R: cache. `bypasses_vendor_cache: false` while the code records `read_from` (medium).
  - R: vendor-reported `price_usd`, low on precedent.
  - M: the stable pseudo-URL `local.invalid/{pdf.name}` as a cache key. This needs a human or behavioural check.
- **Code#63 String**
  - R: the String 403 -> `provider_http` branch in `classify_failure`, low on the Firecrawl 403 precedent. Manual: F.
  - FP: the branch's `return` line (`:134`) is mislabelled as a shared-code edit.
  - N: `no_tests` (noise, as for Code#52).
- **News#28 String**
  - No findings. Manual: F.
  - M: no result count sent (TinyFish precedent). The detector only looks inside functions, and News adapters build the request in module-level `_build`/tuple code it did not catch.
- **MT#16 String**: stale base only. Manual: F.
- **OFS#25 srezai**
  - R: no timeout, so the shared default 90 applies (search_api.py:106). It is low, because firecrawl, perplexity, tavily and others also omit it. Manual: S.
  - R: snippet from `content`, low on precedent (OFS tavily). Manual: S.
  - R: RUB conversion with no source (medium).
  - R: no tests (medium).
  - R: no price source, low because most OFS yamls cite no URL.
  - M: no README/tools roster update.
- **Legal#7 TrueMarkdown**
  - R: `TRUEMARKDOWN_API_URL` from env (high).
  - R: `.env.example` is missing both vars (medium).
  - R: credits computed locally from pypdf (medium), which matches the manual "cost basis mislabeled".
  - R: "our own evaluation of this benchmark's public split" (low disclosure).
  - FP: `parity.timeout_default` ×2 on `client.post`. The timeout is set on `httpx.Client(timeout=1800)` (`:90`), which the detector does not track. Vendor-reported cost (low).
- **Funding#1 FundingWire**
  - R: `usd: null` (high).
  - R: `harness/adapters/` and `tools/` are absent on main b56eb91 (high).
  - R: raw execute-api gateway URL (medium).
  - R: keys issued only on request (medium).
  - R: no tests.
  - M: the multi-company merge (`companies[0]` total, newest round across 5 matches). This is semantic and needs a human.
  - N: implicit timeouts, because `self.get` does not exist at HEAD.
- **voice#3 Oruk**
  - M: `num_beams: 3` in metadata vs `generate(max_new_tokens=1024)` only. No detector was built for this after the scope cut.
  - FP: two "rival arm (modal)" highs, plus several "shared code" mediums. These are lines inside Oruk's own `if stt_model.id == "modal_oruk_fourier_2b":` branch and new `SttModelConfig`/test entries that do not repeat the token "oruk" on each line. Treat this PR's scope output as unreliable.
- **MT#17 Tako (third party)**: R: search has no timeout, so it falls back to 90 (tool_api.py:217), low because of the peer precedent. Manual: S-minor. Also no price source (low).
- **OFS#17 Linkup (third party)**: R: fetch uses the default 90 (low). R: no price source (low). N: snippet from `content` (low, precedent).

**Agreement in brief.** All 3 of our manual audit's blocking items are reproduced at high severity:

- Firmo#22 latency
- Legal#7 env URL
- Funding#1 layout and null USD

The Tavily rival-arm edit is also reproduced at high. Most of the manual "S" items are found, but several drop to low because the same pattern already exists in incumbent code: srezai's timeout and content snippet, Firmo#22's $0-on-empty and missing error_class, and Tako's timeout. These differences are deliberate, and they are a severity call for a reviewer, not a checker error.

## Limitations

- Scope attribution is line-based. A line inside a vendor-gated `if` that does not itself name the vendor is misattributed, which produces the voice#3 FPs and Code#63:134. A fix would walk up to the enclosing `if` test.
- Peer extraction relies on AST and per-repo profiles (`referee/profiles.py`). Request builders at module level and helpers missing at HEAD (Funding) are not fully understood, and timeout parity for News is weak.
- `hygiene.no_tests` does not know which repos keep per-vendor tests.
- Count consistency is folded into `shared_doc_edit`, with no arithmetic check.
- No behavioural checks: caches, hidden extra calls, multi-entity merges and decoding settings need a mocked server or a human.
- The work was cut to an appendix mid-build, so detectors are untuned. Review every finding against its cited lines before acting on it.
