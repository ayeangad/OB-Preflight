"""Where each benchmark repo keeps its adapters and the shared defaults a missing setting falls back to.

A profile names files and patterns only. Every value a finding quotes (a default timeout, a contract sentence, a
peer's setting) is read from the clone at HEAD at run time, with its file and line.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Profile:
    adapters: tuple[str, ...] = ("harness/adapters/",)   # one file per vendor
    monolith: str | None = None                          # one module, one class (or more) per vendor
    request_funcs: tuple[str, ...] = ()                  # calls that send a request even with no timeout argument
    default_timeout: tuple[str, str] | None = None       # (file, regex with one group) for the shared default
    tuple_request: bool = False                          # build() returns (method, url, headers, body, params, timeout)
    answer_func: str | None = None                       # the call that records one result row
    latency_contract: str | None = None                  # file whose text defines latency_ms
    cache_flag: str | None = None                        # yaml key declaring a vendor cache bypass
    tests: tuple[str, ...] = ("harness/tests/", "tests/", "judge/tests/")
    shared_ignore: tuple[str, ...] = field(default=("__init__.py", "common.py", "_common.py", "README.md"))


GENERIC = Profile(request_funcs=("request", "request_json", "post", "get"))

PROFILES: dict[str, Profile] = {
    "OB-Code-WebSearch": Profile(adapters=(), monolith="harness/search.py", request_funcs=("vendor_call", "vendor_request")),
    "OB-Company-News": Profile(request_funcs=("request_json",), tuple_request=True,
                               default_timeout=("harness/http_client.py", r"^\s*timeout:\s*int\s*=\s*(\d+)")),
    "OB-Company-Search-Multi-Turn": Profile(request_funcs=("request",),
                                            default_timeout=("harness/tool_api.py", r"^\s*timeout:\s*int\s*=\s*(\d+)")),
    "OpenFinSearch": Profile(request_funcs=("HttpRequest",),
                             default_timeout=("harness/search_api.py", r"^\s*timeout:\s*int\s*=\s*(\d+)")),
    "OB-Company-Enrichment-Firmographics": Profile(
        request_funcs=("request_json", "request"),
        default_timeout=("harness/http_client.py", r"^\s*timeout:\s*float\s*=\s*(\d+)"),
        answer_func="answer", latency_contract="harness/README.md"),
    "OB-Company-Enrichment-Funding": Profile(request_funcs=("get", "post", "request"), answer_func="answer",
                                             latency_contract="harness/README.md"),
    "OB-LegalQA-Document-Parsing": Profile(request_funcs=("post",), cache_flag="bypasses_vendor_cache"),
    "voice-code-bench": Profile(adapters=("scripts/voice_code_bench/providers/", "modal/"),
                                request_funcs=("post_multipart_json", "post_json", "request_json"),
                                tests=("tests/",)),
}


def profile_for(repo_name: str) -> Profile:
    return PROFILES.get(repo_name, GENERIC)
