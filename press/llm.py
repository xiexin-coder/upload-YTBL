"""LLM 客户端（DeepSeek / OpenAI 兼容，仅用标准库 urllib，无需额外依赖）。"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

from .config import load_llm


class LLMError(RuntimeError):
    pass


def _post(url: str, headers: dict, body: bytes, timeout: int) -> dict:
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def chat_json(system: str, user: str, *, temperature: float = 0.7, max_tokens: int = 4096) -> dict:
    """调用 chat/completions，要求返回 JSON 对象。"""
    cfg = load_llm()
    payload = {
        "model": cfg["model"],
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {cfg['api_key']}"}
    last_err = ""
    for attempt in range(3):
        try:
            resp = _post(cfg["base_url"] + "/chat/completions", headers, data, cfg["timeout"])
            content = resp["choices"][0]["message"]["content"]
            return _parse_json(content)
        except urllib.error.HTTPError as exc:
            last_err = f"HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:200]}"
        except Exception as exc:  # noqa: BLE001
            last_err = f"{type(exc).__name__}: {exc}"
        time.sleep(2 * (attempt + 1))
    raise LLMError(f"LLM 调用失败：{last_err}")


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            return json.loads(m.group(0))
        raise LLMError(f"模型返回的不是合法 JSON：{text[:200]}")
