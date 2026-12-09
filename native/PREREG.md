# Pre-registration: native-search arm on OB-Code-WebSearch v2 public split

Written before the full run. Results are added in a separate file; this one is not edited.

## The one question
On the 30 public v2 tickets, does one agent (Claude Code, `--model sonnet`) answer more tickets correctly with its own built-in search than with no tools?

## Fixed protocol
- Tickets: all 30 rows of `data/questions.jsonl` at upstream `c44ebea`. Question text is their `judge.checks.question(row)` only. Neither arm sees the raw row prompt, starter code or gold.
- Arms:
  - `native`: their search_and_fetch `SYSTEM` prompt, with tool names mapped to WebSearch/WebFetch. Tools: WebSearch and WebFetch only.
  - `nosearch`: their `SYSTEM_NO_SEARCH`, unchanged. No tools.
- Answer format: their `ANSWER_SCHEMA`, enforced with the CLI's `--json-schema` when available. Otherwise it is given in the prompt and parsed strictly (the whole final text must be one JSON object).
- Repeats: 3 per ticket per arm, giving 180 sessions. Each session runs in a fresh empty directory with a 600 s timeout and the locked-down CLI flags from the pilot.
- Grading: `judge.checks.grade(row["retrieval_key"]["accepted"], answer_json)`, their unmodified grader. Missing or invalid JSON counts as fail. No other conditions.
- Leak rule: void a session only if it fetched or opened openbenchmarks.com, github.com/openbenchmarks-labs, raw.githubusercontent.com/openbenchmarks-labs or huggingface.co/datasets/openbenchmarks. Appearances in search results and citations are counted but do not void.

## Reported
- Pass rate per arm, as passes / (3 × 30 − voids), with a Wilson 95% interval.
- Per-ticket pass count for each arm (0–3), the paired difference, and an exact sign test over tickets.
- Tickets the no-search arm passes at least 2 of 3 times, listed against the row's own `why_opaque` text.
- Search-budget overruns (more than 5 searches or 5 fetches, their budget), as a count.
- Route provenance (fetched page / search snippet / not in logged content). This is extra and not part of v2 scoring.

## Not claimed
- No comparison to the live board (v1 protocol: patch + grounding).
- No ranking against their fixed-model vendor arms (different model, agent loop and summarised results).
- Nothing about the private set.
