"""Dual-engine LLM router: Groq for speed, Gemini for depth, echo as fallback.

Routing matrix from the design doc:
  * Rapid chat / OS / terminal      -> Groq   (fastest streaming inference)
  * Large-context reasoning, code,
    trading analysis, vision        -> Gemini (1M-token context, multimodal)
  * Everything, if the network or
    both keys are unavailable       -> echo   (local, deterministic)

The echo engine is not a stub for tests -- it is a real degraded mode. It means
the service deploys, boots, and demonstrably works before any API key exists,
so a cloud deploy is never blocked on a signup queue. `/health` always reports
which engine is actually live.
"""

from __future__ import annotations

import json
import logging
import random
import time
from dataclasses import dataclass, field, replace
from typing import Any

from app.agent import llm_budget
from app.agent import router as intent_router
from app.core import usage as usage_ledger
from app.core.config import Settings, get_settings

log = logging.getLogger("jarvis.engines")


@dataclass
class ToolCall:
    """One tool invocation requested by the model."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class EngineResult:
    """One completion, plus the telemetry the flywheel needs."""

    text: str
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    # None for non-streaming calls, where time-to-first-token is not
    # separately observable. Populated once streaming lands.
    ttft_ms: int | None = None
    reasoning: str = ""
    fallbacks: list[str] = field(default_factory=list)
    #: Tools the model wants run before it can answer.
    tool_calls: list[ToolCall] = field(default_factory=list)

    @property
    def wants_tools(self) -> bool:
        return bool(self.tool_calls)


class EngineError(RuntimeError):
    """Raised when a provider call fails; triggers fallback to the next engine."""


# --------------------------------------------------------------------------
# Providers
# --------------------------------------------------------------------------


class GroqEngine:
    provider = "GROQ"

    def __init__(self, settings: Settings) -> None:
        self.model = settings.groq_model
        self._api_key = settings.groq_api_key
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self._client is None:
            from groq import Groq

            self._client = Groq(api_key=self._api_key)
        return self._client

    def complete(self, system_prompt: str, user_prompt: str) -> EngineResult:
        return self.chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1200,
    ) -> EngineResult:
        """Groq speaks the OpenAI wire format, so messages pass through as-is."""
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        try:
            completion = self._get_client().chat.completions.create(**kwargs)
        except Exception as exc:
            if "429" in str(exc):
                llm_budget.mark_cooled(self.provider, 60.0)
            raise EngineError(f"Groq call failed: {exc}") from exc

        choice = completion.choices[0].message
        calls: list[ToolCall] = []
        for raw in getattr(choice, "tool_calls", None) or []:
            try:
                arguments = json.loads(raw.function.arguments or "{}")
            except json.JSONDecodeError:
                # A model emitting malformed JSON is normal enough that it must
                # not kill the task -- the runner reports it back as a tool error.
                arguments = {"__malformed__": raw.function.arguments}
            calls.append(ToolCall(id=raw.id, name=raw.function.name, arguments=arguments))

        usage = completion.usage
        return EngineResult(
            text=(choice.content or "").strip(),
            provider=self.provider,
            model=self.model,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            tool_calls=calls,
        )


class GeminiEngine:
    provider = "GEMINI"

    def __init__(self, settings: Settings) -> None:
        self.model = settings.gemini_model
        self._api_key = settings.gemini_api_key
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def complete(self, system_prompt: str, user_prompt: str) -> EngineResult:
        return self.chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1200,
    ) -> EngineResult:
        """Gemini uses its own shape, so OpenAI-style messages are converted.

        System messages become `system_instruction`; assistant turns become
        role "model"; tool results become function-response parts.
        """
        try:
            from google.genai import types
        except ImportError as exc:  # pragma: no cover - dependency ships with the app
            raise EngineError(f"google-genai unavailable: {exc}") from exc

        system_parts = [m["content"] for m in messages if m.get("role") == "system"]
        contents: list[Any] = []

        for message in messages:
            role = message.get("role")
            if role == "system":
                continue
            if role == "user":
                contents.append(types.Content(role="user", parts=[types.Part(text=message["content"])]))
            elif role == "assistant":
                parts: list[Any] = []
                if message.get("content"):
                    parts.append(types.Part(text=message["content"]))
                for call in message.get("tool_calls") or []:
                    parts.append(
                        types.Part(
                            function_call=types.FunctionCall(
                                name=call["function"]["name"],
                                args=json.loads(call["function"]["arguments"] or "{}"),
                            )
                        )
                    )
                if parts:
                    contents.append(types.Content(role="model", parts=parts))
            elif role == "tool":
                contents.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part(
                                function_response=types.FunctionResponse(
                                    name=message.get("name", "tool"),
                                    response={"result": message.get("content", "")},
                                )
                            )
                        ],
                    )
                )

        config_kwargs: dict[str, Any] = {
            "temperature": 0.7,
            "max_output_tokens": max_tokens,
        }
        if system_parts:
            config_kwargs["system_instruction"] = "\n\n".join(system_parts)
        if tools:
            config_kwargs["tools"] = [
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=t["function"]["name"],
                            description=t["function"].get("description", ""),
                            parameters=t["function"].get("parameters", {}),
                        )
                        for t in tools
                    ]
                )
            ]

        try:
            response = self._get_client().models.generate_content(
                model=self.model,
                contents=contents,
                config=types.GenerateContentConfig(**config_kwargs),
            )
        except Exception as exc:
            raise EngineError(f"Gemini call failed: {exc}") from exc

        calls: list[ToolCall] = []
        text_chunks: list[str] = []
        for candidate in getattr(response, "candidates", None) or []:
            for part in getattr(getattr(candidate, "content", None), "parts", None) or []:
                function_call = getattr(part, "function_call", None)
                if function_call is not None:
                    calls.append(
                        ToolCall(
                            id=f"gemini_{len(calls)}",
                            name=function_call.name,
                            arguments=dict(function_call.args or {}),
                        )
                    )
                elif getattr(part, "text", None):
                    text_chunks.append(part.text)

        usage = getattr(response, "usage_metadata", None)
        return EngineResult(
            text="".join(text_chunks).strip(),
            provider=self.provider,
            model=self.model,
            prompt_tokens=getattr(usage, "prompt_token_count", 0) or 0,
            completion_tokens=getattr(usage, "candidates_token_count", 0) or 0,
            tool_calls=calls,
        )


class OpenAICompatibleEngine:
    """Adapter for user configured OpenAI-compatible provider endpoints."""

    def __init__(self, provider: str, name: str, endpoint: str, model: str, api_key: str) -> None:
        self.provider = provider.upper()
        self.name = name
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.api_key = api_key

    def complete(self, system_prompt: str, user_prompt: str) -> EngineResult:
        return self.chat([{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}])

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
             max_tokens: int = 1200) -> EngineResult:
        import httpx
        payload: dict[str, Any] = {"model": self.model, "messages": messages, "max_tokens": max_tokens}
        if tools:
            payload.update({"tools": tools, "tool_choice": "auto"})
        try:
            response = httpx.post(
                f"{self.endpoint}/chat/completions", json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"}, timeout=60,
            )
            response.raise_for_status()
            data = response.json()
            choice = data["choices"][0]["message"]
            calls: list[ToolCall] = []
            for raw in choice.get("tool_calls") or []:
                fn = raw.get("function", {})
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {"__malformed__": fn.get("arguments", "")}
                calls.append(ToolCall(id=raw.get("id", f"{self.provider}_{len(calls)}"),
                                      name=fn.get("name", ""), arguments=args))
            usage = data.get("usage") or {}
            return EngineResult(text=(choice.get("content") or "").strip(), provider=self.provider,
                                model=self.model, prompt_tokens=usage.get("prompt_tokens", 0),
                                completion_tokens=usage.get("completion_tokens", 0), tool_calls=calls)
        except Exception as exc:
            raise EngineError(f"{self.name} request failed: {exc}") from exc


class OllamaEngine:
    provider = "OLLAMA"

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1200,
    ) -> EngineResult:
        import httpx

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"num_predict": max_tokens},
        }
        try:
            with httpx.Client(timeout=120.0) as client:
                response = client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                body = response.json()
        except Exception as exc:
            raise EngineError(f"Ollama call failed: {exc}") from exc

        message = body.get("message") or {}
        text = (message.get("content") or "").strip()
        return EngineResult(text=text, provider=self.provider, model=self.model)

    def complete(self, system_prompt: str, user_prompt: str) -> EngineResult:
        return self.chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )


class TrackBEngine:
    """Dhruv's fine-tuned Qwen3.5-9B brain hosted on Hugging Face Spaces."""

    provider = "TRACK_B"

    def __init__(self, settings: Settings) -> None:
        self.space_id = settings.track_b_space_id
        self.model = settings.track_b_model or "dhruvdp/dhruv-ai-qwen35-9b"
        self._hf_token = settings.hf_token
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self._client is None:
            from gradio_client import Client

            self._client = Client(self.space_id, token=self._hf_token or None)
        return self._client

    @staticmethod
    def _split_think(raw_text: str) -> tuple[str, str]:
        if "</think>" in raw_text:
            think_part, answer_part = raw_text.split("</think>", 1)
            think_part = think_part.replace("<think>", "").strip()
            return answer_part.strip(), think_part
        return raw_text.strip(), ""

    @staticmethod
    def _memory_context_for(query: str, limit: int = 10) -> str:
        """Fetch core identity/project memories + top keyword matches for Track B."""
        try:
            from app.memory import store

            rows = store.list_all()
        except Exception:
            return ""
        if not rows:
            return ""
        core_keys = {
            "identity.profile",
            "career.experience",
            "business.ventures",
            "projects.overview",
            "preferences.learning_and_style",
            "dhruv_ai.status",
        }
        tokens = {w for w in query.lower().replace("?", " ").split() if len(w) >= 3}
        core_rows: list[dict[str, Any]] = []
        scored: list[tuple[int, dict[str, Any]]] = []
        for row in rows:
            mkey = str(row.get("mem_key") or row.get("key") or "")
            if mkey in core_keys:
                core_rows.append(row)
                continue
            text = f"{mkey} {row.get('value', '')}".lower()
            score = sum(1 for t in tokens if t in text)
            if score > 0:
                scored.append((score, row))
        scored.sort(key=lambda x: x[0], reverse=True)
        chosen = core_rows + [r for _, r in scored[: max(1, limit - len(core_rows))]]
        if not chosen:
            chosen = rows[:limit]
        lines = [f"- [{r.get('mem_key') or r.get('key')}] {r.get('value')}" for r in chosen]
        return "Verified User Memory (use these facts directly, never invent others):\n" + "\n".join(lines)

    @staticmethod
    def _live_web_context(query: str) -> str:
        """Fetch live webpage content or web search snippets on EC2 when URLs or search intent appear."""
        import re
        import httpx

        blocks: list[str] = []
        urls = re.findall(r"https?://[^\s,)>]+", query)
        domains = re.findall(r"\b(?:[a-z0-9-]+\.)+(?:in|com|org|io|ai|dev|co|net)\b", query.lower())
        for dom in domains:
            cand = f"https://{dom}"
            if not any(dom in u.lower() for u in urls):
                urls.append(cand)

        for url in urls[:2]:
            try:
                t0 = time.perf_counter()
                resp = httpx.get(
                    url,
                    follow_redirects=True,
                    timeout=10.0,
                    headers={"User-Agent": "DhruvAI-Jarvis/1.0"},
                )
                ms = round((time.perf_counter() - t0) * 1000)
                html = resp.text[:40000]
                title_m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
                desc_m = re.search(
                    r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']',
                    html,
                    re.I,
                )
                h1s = re.findall(r"<h[12][^>]*>(.*?)</h[12]>", html, re.I | re.S)
                h1_clean = [re.sub(r"<[^>]+>", "", h).strip() for h in h1s[:6]]
                text = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<[^>]+>", " ", html)
                text = re.sub(r"\s+", " ", text).strip()[:1800]
                blocks.append(
                    f"[Live Fetch: {url} | HTTP {resp.status_code} | {ms}ms]\n"
                    f"Title: {title_m.group(1).strip() if title_m else 'N/A'}\n"
                    f"Meta Description: {desc_m.group(1).strip() if desc_m else 'MISSING'}\n"
                    f"Headings (H1/H2): {', '.join(h for h in h1_clean if h) or 'None'}\n"
                    f"Page Extract: {text}"
                )
            except Exception as exc:
                blocks.append(f"[Live Fetch Failed: {url} -> {exc}]")

        low = query.lower()
        if not blocks and any(w in low for w in ("search ", "look up", "lookup", "online", "news", "latest", "rank ")):
            try:
                r = httpx.get(
                    "https://html.duckduckgo.com/html/",
                    params={"q": query},
                    timeout=10.0,
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', r.text, re.I | re.S)
                cleaned = [re.sub(r"<[^>]+>", "", s).strip() for s in snippets[:5]]
                if cleaned:
                    blocks.append("[Live Web Search Results]\n" + "\n".join(f"- {s}" for s in cleaned))
            except Exception:
                pass

        if not blocks:
            return ""
        return "Live Internet Data (fetched just now from EC2 — analyze this directly):\n" + "\n\n".join(blocks)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 6048,
    ) -> EngineResult:
        had_tools = bool(tools)

        system_parts: list[str] = []
        convo_lines: list[str] = []
        last_user = ""
        for msg in messages:
            role = (msg.get("role") or "user").lower()
            content = str(msg.get("content") or "").strip()
            if not content:
                continue
            if role == "system":
                system_parts.append(content)
            elif role == "assistant":
                convo_lines.append(f"Assistant: {content}")
            else:
                last_user = content
                convo_lines.append(f"User: {content}")

        mem_block = self._memory_context_for(last_user)
        web_block = self._live_web_context(last_user)
        if had_tools:
            clean_system = (
                "You are Dhruv AI (Jarvis), Dhruv Parekh's personal AI assistant. "
                "Answer directly, thoroughly, and accurately using the Verified User Memory, "
                "any Live Internet Data provided, and your own knowledge. Never claim you lack internet "
                "if Live Internet Data is provided below."
            )
            system_prompt = clean_system
        else:
            system_prompt = "\n\n".join(system_parts) or (
                "You are Dhruv AI, Dhruv Parekh's personal AI assistant."
            )
        if len(convo_lines) == 1 and convo_lines[0].startswith("User: "):
            user_prompt = convo_lines[0][6:]
        else:
            user_prompt = "\n".join(convo_lines[-10:])
        context_parts = [b for b in (mem_block, web_block) if b]
        if context_parts:
            user_prompt = "\n\n".join(context_parts) + f"\n\nQuestion: {user_prompt}"

        bounded_tokens = max(64, min(max(int(max_tokens), 6048), 6048))
        try:
            res = self._get_client().predict(
                prompt=user_prompt,
                system_prompt=system_prompt,
                enable_thinking=True,
                max_new_tokens=bounded_tokens,
                temperature=0.3,
                api_name="/generate",
            )
        except Exception as exc:
            self._client = None
            raise EngineError(f"Track B HF Space call failed: {exc}") from exc

        raw_out = res[0] if isinstance(res, (list, tuple)) and res else str(res)
        answer, thinking = self._split_think(str(raw_out or ""))
        if not answer and thinking:
            answer = thinking
        return EngineResult(
            text=answer,
            provider=self.provider,
            model=self.model,
            reasoning=thinking,
        )

    def complete(self, system_prompt: str, user_prompt: str) -> EngineResult:
        return self.chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )


class EchoEngine:
    """Local no-key fallback.

    Produces real, varied replies for greetings and mood check-ins so the app is
    genuinely usable before any provider is configured. It is honest about being
    offline rather than pretending to be the model.
    """

    provider = "ECHO"
    model = "jarvis-local-echo"

    _GREETINGS = (
        "Hey. Jarvis here, running on local fallback -- no model key configured yet, "
        "so this is me, not an LLM. Everything else works: check in with your mood "
        "and it gets logged properly.",
        "Hi. I'm up and answering, though I'm on the built-in fallback right now "
        "rather than a real model. Add a Groq or Gemini key and I get a lot more "
        "interesting.",
    )

    _MOOD_REPLIES = {
        1: "That sounds like a hard one. Logged it. I'm running on local fallback so I "
           "can't say anything clever yet -- but the check-in is saved.",
        2: "Noted, and sorry it's a flat one. Recorded it so the trend is there when "
           "you want to look back.",
        3: "Okay is a perfectly fine place to be. Logged.",
        4: "Good to hear. Saved it.",
        5: "Great day -- logged, and worth remembering what made it one.",
    }

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1200,
    ) -> EngineResult:
        """Answer from the last user turn.

        Never emits tool calls: this engine cannot reason about when a tool is
        warranted, and inventing calls would produce confidently wrong actions.
        Agents therefore degrade to plain text without a provider key.
        """
        system = next((m["content"] for m in messages if m.get("role") == "system"), "")
        user = next(
            (m["content"] for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        return self.complete(system, user)

    def complete(self, system_prompt: str, user_prompt: str) -> EngineResult:
        lowered = user_prompt.lower()
        text = ""

        if lowered.startswith("mood check-in:"):
            for score, reply in self._MOOD_REPLIES.items():
                if f"{score}/5" in user_prompt:
                    text = reply
                    break

        if not text:
            if any(word in lowered for word in ("hi", "hello", "hey", "yo", "morning", "evening")):
                text = random.choice(self._GREETINGS)
            else:
                text = (
                    "I hear you, but I'm on the local fallback engine -- no model key is "
                    "configured, so I can't reason about that properly yet. Set GROQ_API_KEY "
                    "or GEMINI_API_KEY and restart, and I'll answer for real."
                )

        return EngineResult(
            text=text,
            provider=self.provider,
            model=self.model,
            reasoning="No provider key configured; served by local echo engine.",
        )


# --------------------------------------------------------------------------
# Router
# --------------------------------------------------------------------------


def _key_or_stored(explicit: str, provider: str) -> str:
    """Use the settings key, or the key saved in the UI when settings has none.

    The first router is built before the database exists. A missing table is
    an empty key, not a crash.
    """
    if explicit:
        return explicit
    try:
        from app.core.provider_secrets import current_key

        return current_key(provider)
    except Exception:  # noqa: BLE001 -- the provider table is not there yet at boot
        return ""


class EngineRouter:
    """Chooses an engine per intent and falls back on failure."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        groq_key = _key_or_stored(self.settings.groq_api_key, "groq")
        gemini_key = _key_or_stored(self.settings.gemini_api_key, "gemini")
        if groq_key != self.settings.groq_api_key or gemini_key != self.settings.gemini_api_key:
            self.settings = replace(
                self.settings, groq_api_key=groq_key, gemini_api_key=gemini_key
            )
        self.track_b = TrackBEngine(self.settings) if self.settings.track_b_enabled else None
        self.groq = GroqEngine(self.settings) if self.settings.groq_enabled else None
        self.gemini = GeminiEngine(self.settings) if self.settings.gemini_enabled else None
        self.ollama = OllamaEngine(self.settings) if self.settings.ollama_enabled else None
        try:
            from app.core.provider_secrets import runtime_configs
            self.extra: list[OpenAICompatibleEngine] = [
                OpenAICompatibleEngine(
                    row["provider"],
                    row.get("display_name") or row["provider"],
                    row["endpoint"],
                    row["model"],
                    row["api_key"],
                )
                for row in runtime_configs()
                if row.get("api_key")
            ]
        except Exception:  # noqa: BLE001 -- provider settings load before the database starts
            # The first router is built before the database lifecycle starts.
            self.extra = []
        self.echo = EchoEngine()

    # -- introspection ---------------------------------------------------

    def available(self) -> list[str]:
        names = []
        if self.track_b:
            names.append("track_b")
        if self.groq:
            names.append("groq")
        if self.gemini:
            names.append("gemini")
        if self.ollama:
            names.append("ollama")
        names.extend(engine.provider.lower() for engine in self.extra)
        names.append("echo")
        return names

    @property
    def is_degraded(self) -> bool:
        """True when no cloud or local model engine is configured."""
        return (
            self.track_b is None
            and self.groq is None
            and self.gemini is None
            and self.ollama is None
            and not self.extra
        )

    def describe(self) -> dict[str, Any]:
        return {
            "available": self.available(),
            "degraded": self.is_degraded,
            "track_b_model": self.settings.track_b_model if self.track_b else None,
            "groq_model": self.settings.groq_model if self.groq else None,
            "gemini_model": self.settings.gemini_model if self.gemini else None,
            "ollama_model": self.settings.ollama_model if self.ollama else None,
        }

    # -- selection -------------------------------------------------------

    def _chain_for(self, intent: str) -> list[Any]:
        """Ordered engines to try for an intent, per the doc's routing matrix."""
        deep = intent in (intent_router.CODING_AGENT, intent_router.QUANT_TRADING)
        return self._chain(deep=deep)

    def _usable(self, engine: Any | None) -> bool:
        if engine is None:
            return False
        return llm_budget.is_available(getattr(engine, "provider", ""))

    def _chain(self, *, deep: bool, local_only: bool = False, research: bool = False) -> list[Any]:
        # Local only stops at Ollama and echo. Falling through to Groq or
        # Gemini would send the prompt to a provider the user just ruled out.
        if local_only:
            local: list[Any] = [self.ollama] if self._usable(self.ollama) else []
            local.append(self.echo)
            return local
        # Research tries the local model first. External providers come after,
        # and the caller caps how many of them may run.
        if research:
            ordered: list[Any] = []
            if self._usable(self.ollama):
                ordered.append(self.ollama)
            ordered.extend(
                engine for engine in (self.gemini, self.groq) if self._usable(engine)
            )
            ordered.append(self.echo)
            return ordered
        preferred = [self.gemini, self.groq] if deep else [self.groq, self.gemini]
        if self._usable(self.track_b):
            preferred = [self.track_b, *preferred]
        chain: list[Any] = [engine for engine in preferred if self._usable(engine)]
        chain.extend(engine for engine in self.extra if self._usable(engine))
        if self._usable(self.ollama):
            chain.append(self.ollama)
        chain.append(self.echo)
        return chain

    def chat(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        prefer: str = "fast",
        local_only: bool = False,
        research: bool = False,
        max_external: int | None = None,
        max_tokens: int = 1200,
    ) -> EngineResult:
        """Multi-turn completion with optional tool calling.

        Walks the same fallback chain as `complete()`. An engine that raises or
        returns nothing usable is skipped; the echo engine terminates the chain
        and never fails. `max_external` limits deliberate escalation: one
        success, plus one failover if that call fails. None keeps the existing
        fast-path chain.
        """
        chain = self._chain(deep=(prefer == "deep"), local_only=local_only, research=research)
        fallbacks: list[str] = []
        external_used = 0

        for engine in chain:
            external = getattr(engine, "provider", "") in {"GROQ", "GEMINI"}
            # One successful escalation. A single failure may fail over once.
            if external and max_external is not None and external_used >= max_external + 1:
                continue
            try:
                result = engine.chat(messages, tools, max_tokens)
            except EngineError as exc:
                log.warning("engine %s failed, falling back: %s", engine.provider, exc)
                fallbacks.append(f"{engine.provider}: {exc}")
                if external:
                    external_used += 1
                continue

            # A tool call with no prose is a perfectly good response.
            if not result.text and not result.wants_tools:
                fallbacks.append(f"{engine.provider}: empty response")
                if external:
                    external_used += 1
                continue

            result.fallbacks = fallbacks
            log.info("adapter call provider=%s model=%s", engine.provider, result.model)
            usage_ledger.record(
                provider=result.provider,
                model=result.model,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
            )
            return result

        raise EngineError("all engines failed, including local fallback")

    def complete(self, *, intent: str, system_prompt: str, user_prompt: str) -> EngineResult:
        """Run the completion, walking the fallback chain on failure."""
        chain = self._chain_for(intent)
        fallbacks: list[str] = []

        for position, engine in enumerate(chain):
            started = time.perf_counter()
            try:
                result = engine.complete(system_prompt, user_prompt)
            except EngineError as exc:
                log.warning("engine %s failed, falling back: %s", engine.provider, exc)
                fallbacks.append(f"{engine.provider}: {exc}")
                continue

            if not result.text:
                log.warning("engine %s returned empty text, falling back", engine.provider)
                fallbacks.append(f"{engine.provider}: empty response")
                continue

            result.fallbacks = fallbacks
            if not result.reasoning:
                why = "preferred for deep reasoning" if position == 0 and intent in (
                    intent_router.CODING_AGENT, intent_router.QUANT_TRADING
                ) else "preferred for low-latency chat"
                result.reasoning = (
                    f"Intent {intent} routed to {engine.provider} ({engine.model}); {why}."
                )
                if fallbacks:
                    result.reasoning += f" Recovered after {len(fallbacks)} failed engine(s)."
            log.info("adapter call provider=%s model=%s", engine.provider, result.model)
            log.info(
                "turn served by %s in %.0fms", engine.provider,
                (time.perf_counter() - started) * 1000,
            )
            usage_ledger.record(
                provider=result.provider,
                model=result.model,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
            )
            return result

        # Unreachable: EchoEngine never raises and never returns empty text.
        raise EngineError("all engines failed, including local fallback")
