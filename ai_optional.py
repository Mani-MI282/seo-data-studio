"""Optional AI helpers — only runs when user provides API key. Core works offline."""
from __future__ import annotations

import json
import urllib.request
from typing import Optional


def explain_issues(issues: list[dict], api_key: str, model: str = "gpt-4o-mini") -> str:
    """
    Call OpenAI-compatible chat API. User must supply key; nothing is sent without it.
    """
    if not api_key or not api_key.strip():
        return "کلید API تنظیم نشده. در تنظیمات وارد کنید."
    sample = issues[:25]
    prompt = (
        "You are an SEO assistant. Explain these crawl issues in Persian, briefly, "
        "with practical fix suggestions. Do not invent URLs.\n\n"
        + json.dumps(sample, ensure_ascii=False)[:6000]
    )
    body = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": "SEO analyst. Reply in Persian."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.3,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key.strip()}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"خطا در فراخوانی API: {e}"
