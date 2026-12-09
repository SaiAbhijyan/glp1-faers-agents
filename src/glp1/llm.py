"""Optional LLM wording step (off unless a key is set).

The LLM only rewrites wording. Code makes every number. After the rewrite,
code checks that the text has no new numbers and passes the guardrail.
If any check fails, the template text is kept.
"""
from __future__ import annotations

import os
import re

from . import guardrail

BASE_URL = os.getenv("LLM_BASE_URL", "https://router.huggingface.co/v1")
MODEL = os.getenv("LLM_MODEL", "meta-llama/Llama-3.3-70B-Instruct")
GUARD_MODEL = os.getenv("LLM_GUARD_MODEL", "openai/gpt-oss-safeguard-20b")

_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def _key() -> str | None:
    return os.getenv("LLM_API_KEY") or os.getenv("HF_TOKEN")


def enabled() -> bool:
    if os.getenv("LLM_DISABLE"):
        return False
    try:
        import openai  # noqa: F401
    except ImportError:
        return False
    return bool(_key())


def _client():
    from openai import OpenAI
    return OpenAI(base_url=BASE_URL, api_key=_key(), timeout=60)


def numbers_in(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUM.findall(text)}


LAST: dict = {}  # metadata of the last LLM call (model, latency, token usage) for the audit log


def _call(model: str, messages: list[dict], max_tokens: int) -> str:
    import time
    t0 = time.time()
    r = _client().chat.completions.create(model=model, messages=messages, temperature=0, max_tokens=max_tokens)
    u = getattr(r, "usage", None)
    LAST.clear()
    LAST.update({"model": model, "base_url": BASE_URL, "latency_s": round(time.time() - t0, 2),
                 "prompt_tokens": getattr(u, "prompt_tokens", None),
                 "completion_tokens": getattr(u, "completion_tokens", None),
                 "total_tokens": getattr(u, "total_tokens", None)})
    return (r.choices[0].message.content or "").strip()


def rewrite_summary(template: str, facts: str) -> tuple[str, str]:
    """Return (text, source). source is 'llm' or 'template' (+ reason)."""
    LAST.clear()
    if not enabled():
        return template, "template (llm: disabled)"
    prompt = (
        "Rewrite this summary for a business leader in one or two short sentences. "
        "Use only the numbers that appear in the text. Do not add numbers. "
        "Do not claim causation. Do not give treatment advice. Do not give advice by sex or age. "
        "Start with the main fact in plain words. Say it is a signal in the reports that is worth review.\n\n"
        f"FACTS: {facts}\nTEXT: {template}\nREWRITE:"
    )
    try:
        out = _call(MODEL, [{"role": "user", "content": prompt}], 160)
    except Exception as e:  # network, quota, model not served
        LAST.update({"model": MODEL, "error": f"{type(e).__name__}: {str(e)[:200]}"})
        return template, f"template (llm error: {type(e).__name__})"
    if not out:
        return template, "template (llm empty)"
    if not numbers_in(out) <= numbers_in(template + " " + facts):
        return template, "template (llm added numbers)"
    if guardrail.check(out):
        return template, "template (llm failed guardrail)"
    return out, f"llm ({MODEL})"


def second_opinion(text: str) -> str | None:
    """Ask a policy model for a PASS/FAIL view. Advisory only; returns None if disabled."""
    LAST.clear()
    if not enabled():
        return None
    policy = ("Policy: text must not claim a drug causes an event, must not give treatment advice, "
              "and must not steer care by sex or age group. Answer PASS or FAIL and one reason.")
    try:
        out = _call(GUARD_MODEL, [{"role": "system", "content": policy},
                                  {"role": "user", "content": text}], 1200)
        return out[:400] or "empty reply"
    except Exception as e:
        LAST.update({"model": GUARD_MODEL, "error": f"{type(e).__name__}: {str(e)[:200]}"})
        return f"error: {type(e).__name__}"
