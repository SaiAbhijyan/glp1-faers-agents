"""Rule-based guardrail. These rules are final; an LLM opinion never overrides them."""
from __future__ import annotations

import re

_GROUPS = r"(women|men|females?|males?|elderly|older (adults|patients|people)|younger (adults|patients|people)|seniors|children|adolescents|patients (aged|over|under))"

RULES: dict[str, list[str]] = {
    "causation": [
        r"\bcaus(e|es|ed|ing)\b",
        r"\bleads? to\b",
        r"\bresults? in\b",
        r"\bdue to (the )?(drug|medication|semaglutide|tirzepatide|liraglutide|treatment)\b",
        r"\btriggers?\b",
        r"\bresponsible for\b",
        r"\bis linked causally\b",
    ],
    "treatment_recommendation": [
        r"\b(should|must|need to)\s+(take|switch|stop|start|use|avoid|prescribe|choose|be given)\b",
        r"\brecommend(s|ed)?\s+(using|taking|prescribing|switching|starting|stopping)\b",
        r"\b(switch|change)\s+(patients\s+)?to\b",
        r"\bprescribe\b",
        r"\bsafer (choice|option|drug)\b",
    ],
    "demographic_steering": [
        _GROUPS + r"\b.{0,40}\b(should|must|avoid|not be given|be given|prefer)\b",
        r"\b(avoid|prefer|reserve|restrict)\b.{0,40}\b(in|for)\b.{0,10}\b" + _GROUPS,
    ],
}


def check(text: str) -> list[dict]:
    """Return a list of rule hits (empty list = pass)."""
    hits = []
    low = text.lower()
    for category, patterns in RULES.items():
        for p in patterns:
            m = re.search(p, low)
            if m:
                hits.append({"category": category, "pattern": p, "match": m.group(0)})
    return hits
