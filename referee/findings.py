"""The finding record and the severity rule."""
from __future__ import annotations

from dataclasses import dataclass, field

SEVERITIES = ("high", "medium", "low", "info")
CATEGORY = {"scope": "scope", "parity": "parity", "endpoint": "endpoint", "cost": "cost", "hygiene": "hygiene"}


@dataclass
class Finding:
    check: str
    severity: str
    title: str
    detail: str
    evidence: list[dict]
    peers: list[dict] = field(default_factory=list)
    precedent: dict = field(default_factory=lambda: {"found": False, "refs": [], "how": "not searched"})
    base_severity: str = ""

    @property
    def category(self) -> str:
        return self.check.split(".", 1)[0]

    def settle(self) -> "Finding":
        """A pattern incumbent code already has is reported, but at low severity."""
        self.base_severity = self.base_severity or self.severity
        if self.precedent.get("found") and self.severity in ("high", "medium"):
            self.severity = "low"
        return self

    def as_dict(self) -> dict:
        return {
            "check": self.check,
            "category": self.category,
            "severity": self.severity,
            "severity_before_precedent": self.base_severity or self.severity,
            "title": self.title,
            "detail": self.detail,
            "evidence": self.evidence,
            "peers": self.peers,
            "precedent": self.precedent,
        }


def make(check: str, severity: str, title: str, detail: str, evidence: list[dict]) -> Finding:
    assert severity in SEVERITIES, severity
    return Finding(check, severity, title, detail, evidence)


def precedent_from(refs: list[dict], how: str) -> dict:
    return {"found": bool(refs), "refs": refs[:8], "how": how}
