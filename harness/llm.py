"""Model chat with timing metrics: Ollama (native /api/chat) or the LiteLLM proxy
(OpenAI-compatible), using provider names or explicit `litellm/<model-id>` aliases.
Both stream. Ollama reports durations in nanoseconds; everything here is milliseconds.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from . import config


class LLMError(Exception):
    pass


def _ms(ns) -> float:
    return round((ns or 0) / 1e6, 1)


def chat(prompt: str, *, model: str, think: bool = False, temperature: float = 0.2,
         num_ctx: int = 4096, max_tokens: int = 1024, keep_alive: str = "10m",
         base: str | None = None) -> dict:
    """One user message -> {text, thinking_chars, cut_off, metrics...}.

    Retries only connection errors / 5xx (e.g. Ollama still starting).
    """
    if model.startswith("litellm/"):
        alias = model.removeprefix("litellm/")
        if not alias:
            raise LLMError("LiteLLM model ID missing after 'litellm/'")
        return _chat_litellm(prompt, model=alias, think=think, temperature=temperature,
                             max_tokens=max_tokens)
    if is_remote(model):
        return _chat_litellm(prompt, model=model, think=think, temperature=temperature, max_tokens=max_tokens)
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "stream": True, "think": think, "keep_alive": keep_alive,
            "options": {"temperature": temperature, "num_ctx": num_ctx,
                        "num_predict": max_tokens}}
    base = base or config.OLLAMA_BASE
    t0 = time.perf_counter()
    resp = _open(base + "/api/chat", body, {}, "Ollama")

    parts, thinking, ttft, final = [], 0, None, {}
    with resp:
        for line in resp:
            if not line.strip():
                continue
            chunk = json.loads(line)
            msg = chunk.get("message") or {}
            if msg.get("content"):
                ttft = ttft or (time.perf_counter() - t0) * 1000
                parts.append(msg["content"])
            thinking += len(msg.get("thinking") or "")
            if chunk.get("done"):
                final = chunk

    gen_tokens = final.get("eval_count") or 0
    gen_ms = _ms(final.get("eval_duration"))
    return {
        "text": "".join(parts),
        "thinking_chars": thinking,
        "cut_off": final.get("done_reason") == "length",
        "total_ms": round((time.perf_counter() - t0) * 1000, 1),
        "load_ms": _ms(final.get("load_duration")),
        "prompt_tokens": final.get("prompt_eval_count") or 0,
        "prefill_ms": _ms(final.get("prompt_eval_duration")),
        "gen_tokens": gen_tokens,
        "gen_ms": gen_ms,
        "tokens_per_s": round(gen_tokens / (gen_ms / 1000), 2) if gen_ms else 0.0,
        "ttft_ms": None if ttft is None else round(ttft, 1),
    }


def is_remote(model: str) -> bool:
    return model.startswith("litellm/") or model.split("/", 1)[0] in REMOTE_PREFIXES


REMOTE_PREFIXES = ("together_ai",)  # Provider prefixes routed to config.LITELLM_BASE


def _open(url: str, body: dict, headers: dict, name: str):
    """POST JSON, retrying only connection errors / 5xx."""
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "tutor-cambridge", **headers})  # Cloudflare blocks urllib UA (1010)
    for attempt in range(3):
        try:
            return urllib.request.urlopen(req, timeout=config.HTTP_TIMEOUT)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code < 500 or attempt == 2:
                raise LLMError(f"{name} HTTP {e.code}: {detail}") from None
        except (urllib.error.URLError, OSError) as e:
            if attempt == 2:
                raise LLMError(f"{name} not responding at {url} ({e})") from None
        time.sleep(1 + attempt * 2)


def _chat_litellm(prompt: str, *, model: str, think: bool, temperature: float, max_tokens: int) -> dict:
    """OpenAI-compatible streamed chat via the LiteLLM proxy.

    No load/prefill split remotely: load_ms=0, prefill_ms ~ TTFT, gen_ms = total - TTFT.
    think=False sends chat_template_kwargs.enable_thinking=false: Qwen3.5 obeys it; GLM on
    Together ignores it and always reasons, so give GLM a larger max_tokens. num_ctx is not sent.
    """
    if not config.LITELLM_KEY:
        raise LLMError("LITELLM_KEY not set (.env)")
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}}
    if not think:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    t0 = time.perf_counter()
    resp = _open(config.LITELLM_BASE + "/v1/chat/completions", body,
                 {"Authorization": f"Bearer {config.LITELLM_KEY}"}, "LiteLLM")
    parts, thinking, first, finish, usage = [], 0, None, None, {}
    with resp:
        for line in resp:
            line = line.strip()
            if not line.startswith(b"data:") or line == b"data: [DONE]":
                continue
            chunk = json.loads(line[5:])
            usage = chunk.get("usage") or usage
            for ch in chunk.get("choices") or []:
                delta = ch.get("delta") or {}
                if delta.get("content") or delta.get("reasoning_content"):
                    first = first or time.perf_counter()
                parts.append(delta.get("content") or "")
                thinking += len(delta.get("reasoning_content") or "")
                finish = ch.get("finish_reason") or finish
    end = time.perf_counter()
    ttft = (first - t0) * 1000 if first else None
    gen_ms = (end - first) * 1000 if first else 0.0
    gen_tokens = usage.get("completion_tokens") or 0
    return {
        "text": "".join(parts),
        "thinking_chars": thinking,
        "cut_off": finish == "length",
        "total_ms": round((end - t0) * 1000, 1),
        "load_ms": 0.0,
        "prompt_tokens": usage.get("prompt_tokens") or 0,
        "prefill_ms": round(ttft or 0, 1),
        "gen_tokens": gen_tokens,
        "gen_ms": round(gen_ms, 1),
        "tokens_per_s": round(gen_tokens / (gen_ms / 1000), 2) if gen_ms else 0.0,
        "ttft_ms": None if ttft is None else round(ttft, 1),
    }
