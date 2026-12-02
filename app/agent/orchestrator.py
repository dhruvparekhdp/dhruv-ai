"""The turn pipeline -- Jarvis's core loop.

    classify intent -> select engine -> complete -> log trajectory -> broadcast

This is a linear state machine rather than a LangGraph graph. Phase 1 has no
branching, no tool calls, and no loops, so a graph library would be ceremony
around a straight line. The seams that later phases need -- an intent node, an
engine node, a telemetry interceptor around both -- are already separated, so
swapping in LangGraph when the coding and trading subsystems add real cycles is
a contained change.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from app.agent import prompts
from app.agent import router as intent_router
from app.agent.engines import EngineResult, EngineRouter
from app.brain import candidates as memory_candidates
from app.brain import context as brain_context
from app.brain import init_db as init_brain
from app.brain import procedures as brain_procedures
from app.brain.direct import direct_answer
from app.brain.routing import escalation_count, max_external_calls, route_name
from app.core import usage as usage_ledger
from app.core.telemetry import telemetry
from app.services.websocket_manager import ws_manager

log = logging.getLogger("jarvis.orchestrator")

MODES = ("fast", "research", "local")

# Appended when the router recognises an intent this build cannot execute, so
# the model is told about its own missing subsystems rather than improvising.
_UNSUPPORTED_NOTE = """

IMPORTANT: the user's request was classified as {intent}, a subsystem that is \
not built yet in this phase. Tell them plainly that this capability is not \
wired up, name what phase it belongs to, and do not claim to have performed \
any action."""


@dataclass
class TurnResult:
    trajectory_id: str
    intent: str
    response: str
    provider: str
    model: str
    latency_ms: int
    degraded: bool
    prompt_tokens: int = 0
    completion_tokens: int = 0
    persona_version: str = ""
    route: str = ""
    escalations: int = 0
    truncated: bool = False
    memory_candidate_id: str = ""
    mode: str = "fast"
    stop_reason: str = ""


class Orchestrator:
    def __init__(self, engine_router: EngineRouter | None = None) -> None:
        self.engines = engine_router or EngineRouter()

    async def run_turn(
        self,
        *,
        session_id: str,
        user_prompt: str,
        system_prompt: str | None = None,
        intent_override: str | None = None,
        mode: str = "fast",
    ) -> TurnResult:
        """Execute one complete turn, logging it whether it succeeds or fails."""
        started = time.perf_counter()
        init_brain()
        if mode not in MODES:
            mode = "fast"

        intent = intent_override or intent_router.classify_intent(user_prompt)
        await ws_manager.broadcast(
            "orchestrator",
            f"Received command -> intent: {intent}",
            intent=intent,
            session_id=session_id,
        )

        effective_prompt = system_prompt or prompts.BASE_SYSTEM_PROMPT
        if not intent_router.is_supported(intent):
            effective_prompt += _UNSUPPORTED_NOTE.format(intent=intent)
        if mode == "local":
            effective_prompt += (
                "\n\nThis turn is local only. Do not claim you searched the web "
                "or called Groq or Gemini."
            )

        # Mood check-ins pass their own capability prompt and must not pull memory.
        assembled = brain_context.assemble(
            session_id=session_id,
            user_prompt=user_prompt,
            capability_prompt=effective_prompt,
            include_memory=system_prompt is None,
        )
        deterministic = (
            brain_procedures.deterministic_reply(user_prompt) if system_prompt is None else None
        )
        direct = (
            direct_answer(user_prompt)
            if system_prompt is None and deterministic is None
            else None
        )
        deep = mode == "research" or intent in (
            intent_router.CODING_AGENT, intent_router.QUANT_TRADING,
        )

        try:
            # Chat is not a mission. It still counts toward the daily budget
            # and toward the "chat" agent budget. The engine call is synchronous,
            # so it runs off the event loop.
            with usage_ledger.scope("", "chat"):
                if deterministic is not None:
                    procedure = deterministic["procedure"]
                    result = EngineResult(
                        text=procedure["reply"],
                        provider="PROCEDURE",
                        model=procedure["name"],
                        reasoning="Answered from a reviewed procedure. No model call.",
                    )
                elif direct is not None:
                    result = EngineResult(
                        text=direct.text,
                        provider="DIRECT",
                        model="python",
                        reasoning=f"stop: {direct.reason}. No model call.",
                    )
                else:
                    result = await asyncio.to_thread(
                        self.engines.chat,
                        messages=assembled.messages,
                        prefer="deep" if deep else "fast",
                        local_only=(mode == "local"),
                        research=(mode == "research"),
                        max_external=max_external_calls(mode),
                    )
        except Exception as exc:
            latency_ms = int((time.perf_counter() - started) * 1000)
            log.exception("turn failed for session %s", session_id)
            telemetry.log_trajectory(
                session_id=session_id,
                intent_category=intent,
                user_prompt=user_prompt,
                system_prompt=assembled.system,
                model_provider="NONE",
                model_name="none",
                agent_reasoning=f"Execution failed: {exc}",
                raw_llm_response="",
                latency_ms=latency_ms,
                execution_success=False,
                error_message=str(exc),
                persona_version=assembled.persona_version,
                context_truncated=assembled.truncated,
                route="echo",
                escalations=0,
            )
            await ws_manager.broadcast("error", f"Turn failed: {exc}", session_id=session_id)
            raise

        latency_ms = int((time.perf_counter() - started) * 1000)
        answered = deterministic is not None or direct is not None
        route = route_name(
            provider=result.provider, mode=mode, deterministic=answered,
        )
        escalations = 0 if answered else escalation_count(result.provider)
        if deterministic is not None:
            stop_reason = "procedure"
        elif direct is not None:
            stop_reason = direct.reason
        else:
            stop_reason = "model"
        answer = result.text
        candidate_id = ""
        trajectory_id = telemetry.log_trajectory(
            session_id=session_id,
            intent_category=intent,
            user_prompt=user_prompt,
            system_prompt=assembled.system,
            model_provider=result.provider,
            model_name=result.model,
            agent_reasoning=result.reasoning,
            raw_llm_response=answer,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            latency_ms=latency_ms,
            ttft_ms=result.ttft_ms,
            execution_success=True,
            persona_version=assembled.persona_version,
            context_truncated=assembled.truncated,
            route=route,
            escalations=escalations,
        )
        if system_prompt is None:
            candidate_id = memory_candidates.propose_from_user(user_prompt, trajectory_id)
            if candidate_id:
                answer += (
                    "\n\nI saved that as a memory proposal. It is not a fact until you accept it."
                )

        await ws_manager.broadcast(
            "telemetry",
            f"Trajectory logged via {result.provider} in {latency_ms}ms",
            trajectory_id=trajectory_id,
            provider=result.provider,
            model=result.model,
            latency_ms=latency_ms,
            tokens=result.prompt_tokens + result.completion_tokens,
        )

        return TurnResult(
            trajectory_id=trajectory_id,
            intent=intent,
            response=answer,
            provider=result.provider,
            model=result.model,
            latency_ms=latency_ms,
            degraded=result.provider == "ECHO",
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            persona_version=assembled.persona_version,
            route=route,
            escalations=escalations,
            truncated=assembled.truncated,
            memory_candidate_id=candidate_id,
            mode=mode,
            stop_reason=stop_reason,
        )

    async def run_mood_checkin(
        self, *, session_id: str, score: int, note: str = ""
    ) -> tuple[TurnResult, str]:
        """Log a mood check-in and generate Jarvis's response to it."""
        label = prompts.mood_label(score)
        user_prompt = prompts.build_mood_prompt(score, note)

        await ws_manager.broadcast(
            "mood", f"Mood check-in: {score}/5 ({label})", score=score, session_id=session_id
        )

        turn = await self.run_turn(
            session_id=session_id,
            user_prompt=user_prompt,
            system_prompt=prompts.MOOD_SYSTEM_PROMPT,
            intent_override=intent_router.PERSONAL_CHAT,
        )

        checkin_id = telemetry.log_mood(
            session_id=session_id,
            mood_score=score,
            mood_label=label,
            note=note,
            trajectory_id=turn.trajectory_id,
        )
        return turn, checkin_id


orchestrator = Orchestrator()
