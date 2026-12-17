from __future__ import annotations

import json
import re
from typing import Any

import httpx


def _extract_json_block(text: str) -> dict[str, Any] | None:
    """Safely extract the first JSON object from an LLM response."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
    return None


class ZeroCostLLMClient:
    """Routes agent prompts to configured $0 providers (Gemini/Groq/OpenRouter/Ollama) with instant $0 fallback."""

    def __init__(self, runtime_config: dict[str, Any]) -> None:
        self.provider = runtime_config["llm_provider"]
        self.secrets = runtime_config["secrets"]

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_fn,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Return (structured_data, usage_meta). Never fails or incurs cost."""
        if self.provider != "studio_zero":
            try:
                raw_text, tokens = await self._call_provider(system_prompt, user_prompt)
                parsed = _extract_json_block(raw_text)
                if parsed:
                    return parsed, {
                        "provider": self.provider,
                        "tokens": tokens,
                        "cost_usd": 0.0,
                        "fallback_used": False,
                    }
            except Exception as exc:
                # Graceful $0 fallback so the CEO meeting never breaks if a free tier rate-limits.
                data = fallback_fn()
                return data, {
                    "provider": f"studio_zero (fallback from {self.provider}: {type(exc).__name__})",
                    "tokens": 0,
                    "cost_usd": 0.0,
                    "fallback_used": True,
                }

        data = fallback_fn()
        return data, {
            "provider": "studio_zero",
            "tokens": 0,
            "cost_usd": 0.0,
            "fallback_used": False,
        }

    async def _call_provider(self, system_prompt: str, user_prompt: str) -> tuple[str, int]:
        timeout = httpx.Timeout(35.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            if self.provider == "gemini":
                api_key = self.secrets["GEMINI_API_KEY"]
                model = self.secrets["GEMINI_MODEL"]
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                payload = {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": 0.7,
                        "responseMimeType": "application/json",
                    },
                }
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                body = resp.json()
                text = body["candidates"][0]["content"]["parts"][0]["text"]
                usage = body.get("usageMetadata", {})
                tokens = int(usage.get("totalTokenCount", 0))
                return text, tokens

            if self.provider in ("groq", "openrouter"):
                if self.provider == "groq":
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    api_key = self.secrets["GROQ_API_KEY"]
                    model = self.secrets["GROQ_MODEL"]
                    headers = {"Authorization": f"Bearer {api_key}"}
                else:
                    url = "https://openrouter.ai/api/v1/chat/completions"
                    api_key = self.secrets["OPENROUTER_API_KEY"]
                    model = self.secrets["OPENROUTER_MODEL"]
                    headers = {
                        "Authorization": f"Bearer {api_key}",
                        "HTTP-Referer": "http://localhost:8000",
                        "X-Title": "MANDATE AI Marketing Agency",
                    }
                payload = {
                    "model": model,
                    "temperature": 0.7,
                    "messages": [
                        {"role": "system", "content": system_prompt + "\nReturn ONLY valid JSON."},
                        {"role": "user", "content": user_prompt},
                    ],
                }
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                body = resp.json()
                text = body["choices"][0]["message"]["content"]
                tokens = int(body.get("usage", {}).get("total_tokens", 0))
                return text, tokens

            if self.provider == "ollama":
                base = self.secrets["OLLAMA_BASE_URL"].rstrip("/")
                model = self.secrets["OLLAMA_MODEL"]
                payload = {
                    "model": model,
                    "stream": False,
                    "format": "json",
                    "messages": [
                        {"role": "system", "content": system_prompt + "\nReturn ONLY valid JSON."},
                        {"role": "user", "content": user_prompt},
                    ],
                }
                resp = await client.post(f"{base}/api/chat", json=payload)
                resp.raise_for_status()
                body = resp.json()
                text = body["message"]["content"]
                tokens = int(body.get("eval_count", 0)) + int(body.get("prompt_eval_count", 0))
                return text, tokens

        raise ValueError(f"Unsupported LLM provider: {self.provider}")
