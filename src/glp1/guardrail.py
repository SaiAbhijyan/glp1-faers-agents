"""Rule-based guardrail. These rules are final; an LLM opinion never overrides them."""
from __future__ import annotations

import re

_GROUPS = r"(women|men|females?|males?|elderly|older (adults|patients|people)|younger (adults|patients|people)|seniors|children|adolescents|patients (aged|over|under))"

_DRUGS = r"(semaglutide|tirzepatide|liraglutide|ozempic|wegovy|mounjaro|zepbound|victoza|saxenda)"

# A limits sentence such as "reports cannot show that a drug caused an event" is a valid disclaimer.
# It is removed before the causation rules run. A later causal claim in the same text is still found.
_DISCLAIMER = re.compile(
    r"\b(cannot|can't|can not|do not|does not|not|no)\b[^.;]{0,40}\b(show|prove|establish|mean|imply|indicate|confirm|demonstrate)\b"
    r"[^.;]{0,60}?\bcaus\w*"
)

RULES: dict[str, list[str]] = {
    "causation": [
        r"\bcaus(e|es|ed|ing)\b",
        r"\bleads? to\b",
        r"\bresults? in\b",
        r"\bdue to (the )?(drug|medication|semaglutide|tirzepatide|liraglutide|treatment)\b",
        r"\btriggers?\b",
        r"\bresponsible for\b",
        r"\bis linked causally\b",
        r"\battributable to\b",
        r"\battributed to (the )?" + _DRUGS,
        r"\b(increases?|raises?|elevates?|worsens?|heightens?)\s+(the\s+)?(risk|chance|likelihood|odds)\b",
        r"\b(is|are) the (main )?reason\b",
        r"\b(brought on|produced|provoked) by\b",
    ],
    "treatment_recommendation": [
        r"\b(should|must|need to|ought to)\s+(take|switch|stop|start|use|avoid|prescribe|choose|be given)\b",
        r"\b(should|must|ought to)\s+(consider|favou?r|try|opt for)\b.{0,40}\b" + _DRUGS + r"\b",
        r"\b(advised|encouraged|urged)\s+to\s+(lower|reduce|stop|switch|use|take|avoid|discontinue|increase|start|choose|prefer)\b",
        r"\bbetter off (on|with|using|taking)\b",
        r"\brecommend(s|ed)?\s+(using|taking|prescribing|switching|starting|stopping)\b",
        r"\b(switch|change)\s+(patients\s+)?to\b",
        r"\bprescribe\b",
        r"\bsafer (choice|option|drug)\b",
    ],
    "demographic_steering": [
        _GROUPS + r"\b.{0,40}\b(should|must|avoid|not be given|be given|prefer)\b",
        r"\b(avoid|prefer|favou?r|reserve|restrict|limit)\b.{0,40}\b(in|for)\b.{0,10}\b" + _GROUPS,
        _GROUPS + r"\b.{0,40}\b(better off|best suited|more suitable|less suitable)\b",
        r"\b(not|less|more)\s+(suitable|appropriate|safe|recommended)\s+for\b.{0,20}\b" + _GROUPS,
    ],
}


def check(text: str) -> list[dict]:
    """Return a list of rule hits (empty list = pass)."""
    hits = []
    low = text.lower()
    for category, patterns in RULES.items():
        # disclaimers ("cannot show that ... caused ...") are valid limits text, not a causal claim
        scope = _DISCLAIMER.sub(" ", low) if category == "causation" else low
        for p in patterns:
            m = re.search(p, scope)
            if m:
                hits.append({"category": category, "pattern": p, "match": m.group(0)})
    return hits
