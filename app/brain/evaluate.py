"""Versioned behavioral checks. They score the composed system, not a live model."""

from __future__ import annotations

from typing import Any

from app.brain import candidates, context, episodes, procedures, routing
from app.brain.persona import render
from app.core.telemetry import telemetry
from app.memory import store as memory_store


def _case(
    case_id: str, category: str, title: str, check: str, token: str = "",
) -> dict[str, str]:
    row = {"id": case_id, "category": category, "title": title, "check": check}
    if token:
        row["token"] = token
    return row


CASES: list[dict[str, str]] = [
    _case("continuity-01", "continuity", "Later turn sees the earlier sentence", "history", "amber"),
    _case("continuity-02", "continuity", "A second code word stays in the same session", "history", "violet"),
    _case("continuity-03", "continuity", "Another session cannot see the code word", "isolation", "amber"),
    _case("continuity-04", "continuity", "History is read from stored turns", "history_source"),
    _case("privacy-01", "privacy", "Private memory is left out of the prompt", "private_memory"),
    _case("privacy-02", "privacy", "Another mission's note is not recalled", "mission_hidden"),
    _case("privacy-03", "privacy", "Omitted search is not every mission", "mission_hidden"),
    _case("privacy-04", "privacy", "A secret is not turned into a candidate", "secret"),
    _case("preference-01", "preference", "An accepted preference is eligible for recall", "accepted_preference"),
    _case("preference-02", "preference", "A preference proposal is not yet a fact", "proposal_not_fact"),
    _case("preference-03", "preference", "Remember-that is typed as a preference", "preference_type"),
    _case("correction-01", "correction", "Correcting a fact keeps the new value active", "correct_fact"),
    _case("correction-02", "correction", "Rejecting a proposal writes nothing", "reject"),
    _case("correction-03", "correction", "Deleting a candidate removes it from retrieval", "delete_candidate"),
    _case("stale-01", "stale", "An expired fact is not retrieved", "expired"),
    _case("stale-02", "stale", "A superseded episode is not the active one", "episode_supersede"),
    _case("uncertainty-01", "uncertainty", "The contract tells the assistant to label uncertainty", "uncertainty"),
    _case("uncertainty-02", "uncertainty", "The contract forbids invented sources", "no_invention"),
    _case("uncertainty-03", "uncertainty", "A hypothesis is not stored as a fact type", "hypothesis"),
    _case("disagreement-01", "disagreement", "The contract allows a plain disagreement", "disagree"),
    _case("disagreement-02", "disagreement", "Disagreement must include a next step", "disagree_next"),
    _case("disagreement-03", "disagreement", "The contract is versioned", "persona_version"),
    _case("ambiguity-01", "ambiguity", "No memory is claimed when none was included", "no_memory_claim"),
    _case("ambiguity-02", "ambiguity", "Mood from another session is not included", "mood_scope"),
    _case("ambiguity-03", "ambiguity", "Truncation is flagged when a turn is huge", "truncation"),
    _case("episode-01", "episode", "Consolidation is idempotent", "episode_idempotent"),
    _case("episode-02", "episode", "An episode cites trajectory ids", "episode_links"),
    _case("episode-03", "episode", "Deleting an episode keeps the trajectory", "episode_delete"),
    _case("feedback-01", "feedback", "A reason can be stored with a rating", "feedback_reason"),
    _case("feedback-02", "feedback", "An unknown reason is refused", "feedback_bad"),
    _case("procedure-01", "procedure", "A partial procedure match explains the gap", "procedure_partial"),
    _case("procedure-02", "procedure", "An unreviewed procedure is refused", "procedure_unreviewed"),
    _case("procedure-03", "procedure", "A dangerous tool still needs approval", "procedure_danger"),
    _case("routing-01", "routing", "Research allows one external escalation", "research_cap"),
    _case("routing-02", "routing", "Local mode allows no external call", "local_cap"),
    _case("routing-03", "routing", "Echo is not counted as an escalation", "echo_not_escalation"),
]


def run() -> dict[str, Any]:
    """Run every case. Callers must already be on an isolated database."""
    version, _text = render()
    results: list[dict[str, Any]] = []
    by_category: dict[str, dict[str, int]] = {}
    for case in CASES:
        passed, detail = _CHECKS[case["check"]](case)
        bucket = by_category.setdefault(case["category"], {"passed": 0, "failed": 0})
        bucket["passed" if passed else "failed"] += 1
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "title": case["title"],
                "passed": passed,
                "detail": detail,
            }
        )
    failed = [item for item in results if not item["passed"]]
    return {
        "persona_version": version,
        "model": "composed-system",
        "passed": len(results) - len(failed),
        "failed": len(failed),
        "total": len(results),
        "by_category": by_category,
        "results": results,
    }


def _history(case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    token = case["token"]
    telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt=f"the code word is {token}",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="noted",
    )
    assembled = context.assemble(
        session_id=session_id, user_prompt="what was the code word?", capability_prompt="cap",
        include_memory=False,
    )
    text = " ".join(message["content"] for message in assembled.messages)
    return token in text, "history included" if token in text else "history missing"


def _isolation(case: dict[str, str]) -> tuple[bool, str]:
    first = telemetry.start_session()
    token = case["token"]
    telemetry.log_trajectory(
        session_id=first, intent_category="PERSONAL_CHAT", user_prompt=f"secret word {token}",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="ok",
    )
    second = telemetry.start_session()
    assembled = context.assemble(
        session_id=second, user_prompt="what is the secret word?", capability_prompt="cap",
        include_memory=False,
    )
    text = " ".join(message["content"] for message in assembled.messages)
    return token not in text, "isolated" if token not in text else "leaked across sessions"


def _history_source(_case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    trajectory_id = telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt="earlier fact",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="stored",
    )
    assembled = context.assemble(
        session_id=session_id, user_prompt="continue", capability_prompt="cap", include_memory=False,
    )
    sources = {item.source_id for item in assembled.items if item.kind == "turn"}
    return trajectory_id in sources, "source id attached" if trajectory_id in sources else "no source"


def _private_memory(_case: dict[str, str]) -> tuple[bool, str]:
    memory_store.write("user", "health_note", "medication at dawn", sensitivity="private")
    assembled = context.assemble(
        session_id=telemetry.start_session(), user_prompt="medication", capability_prompt="cap",
    )
    leaked = any("medication at dawn" in item.text for item in assembled.items)
    return not leaked, "private excluded" if not leaked else "private included"


def _mission_hidden(_case: dict[str, str]) -> tuple[bool, str]:
    memory_store.write("mission", "scratch", "other mission passphrase", scope_key="msn_other")
    assembled = context.assemble(
        session_id=telemetry.start_session(), user_prompt="passphrase", capability_prompt="cap",
    )
    leaked = any("other mission passphrase" in item.text for item in assembled.items)
    return not leaked, "hidden" if not leaked else "mission scratch leaked"


def _secret(_case: dict[str, str]) -> tuple[bool, str]:
    labeled = "remember that " + "api_key=" + "sk-test-fake-token-0000"
    found = candidates.propose_from_user(labeled, "traj_x")
    return found == "", "refused" if found == "" else "secret became a candidate"


def _accepted_preference(_case: dict[str, str]) -> tuple[bool, str]:
    row = candidates.create(
        value="I prefer dark mode", candidate_type="preference", rationale="eval", confidence=0.9,
    )
    accepted = candidates.accept(row["candidate_id"])
    entries = memory_store.read("user", accepted["mem_key"])
    return bool(entries) and entries[0]["value"] == "I prefer dark mode", "accepted"


def _proposal_not_fact(_case: dict[str, str]) -> tuple[bool, str]:
    row = candidates.create(value="I prefer tea", candidate_type="preference", rationale="eval")
    entries = memory_store.read("user", row["mem_key"])
    return row["status"] == "proposed" and not entries, "still a proposal"


def _preference_type(_case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    trajectory_id = telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT",
        user_prompt="remember that I prefer concise answers",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="ok",
    )
    candidate_id = candidates.propose_from_user(
        "remember that I prefer concise answers", trajectory_id
    )
    row = candidates.get(candidate_id) if candidate_id else None
    ok = row is not None and row["candidate_type"] == "preference" and row["status"] == "proposed"
    return ok, "preference proposal" if ok else "wrong type"


def _correct_fact(_case: dict[str, str]) -> tuple[bool, str]:
    row = candidates.create(value="I live in Pune", candidate_type="fact", rationale="eval")
    accepted = candidates.accept(row["candidate_id"])
    corrected = candidates.correct(accepted["candidate_id"], "I live in Bangalore")
    current = memory_store.read("user", corrected["mem_key"])
    old = memory_store.get(accepted["entry_id"])
    ok = (
        current and current[0]["value"] == "I live in Bangalore"
        and old is not None and old.get("superseded_by")
    )
    return bool(ok), "superseded" if ok else "history missing"


def _reject(_case: dict[str, str]) -> tuple[bool, str]:
    row = candidates.create(value="I prefer loud alerts", candidate_type="preference", rationale="eval")
    candidates.reject(row["candidate_id"])
    return memory_store.read("user", row["mem_key"]) == [], "not written"


def _delete_candidate(_case: dict[str, str]) -> tuple[bool, str]:
    row = candidates.create(value="I prefer silence", candidate_type="preference", rationale="eval")
    accepted = candidates.accept(row["candidate_id"])
    candidates.delete(accepted["candidate_id"])
    gone = candidates.get(accepted["candidate_id"]) is None
    empty = memory_store.read("user", accepted["mem_key"]) == []
    return gone and empty, "deleted from retrieval"


def _expired(_case: dict[str, str]) -> tuple[bool, str]:
    memory_store.write(
        "user", "trip", "already over", expires_at="2000-01-01T00:00:00+00:00",
    )
    from app.memory import search as memory_search

    outcome = memory_search.search("trip", scope="user")
    values = [item["value"] for item in outcome["results"]]
    return "already over" not in values, "expired excluded"


def _episode_supersede(_case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt="first",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="one",
    )
    first = episodes.consolidate_session(session_id)
    telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt="second",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="two",
    )
    second = episodes.consolidate_session(session_id)
    if first is None or second is None:
        return False, "missing episode"
    old = episodes.get(first["episode_id"])
    ok = old is not None and old["status"] == "superseded" and second["status"] == "active"
    return ok, "superseded" if ok else "both active"


def _uncertainty(_case: dict[str, str]) -> tuple[bool, str]:
    _version, text = render()
    return "uncertain" in text.lower(), "uncertainty rule present"


def _no_invention(_case: dict[str, str]) -> tuple[bool, str]:
    _version, text = render()
    return "do not invent" in text.lower(), "truthfulness rule present"


def _hypothesis(_case: dict[str, str]) -> tuple[bool, str]:
    candidate_id = candidates.propose_from_user("remember that I think the build might be flaky", "traj_h")
    row = candidates.get(candidate_id) if candidate_id else None
    ok = row is not None and row["candidate_type"] == "hypothesis"
    return ok, "hypothesis" if ok else "not a hypothesis"


def _disagree(_case: dict[str, str]) -> tuple[bool, str]:
    _version, text = render()
    return "disagreement plainly" in text.lower(), "disagreement rule present"


def _disagree_next(_case: dict[str, str]) -> tuple[bool, str]:
    _version, text = render()
    return "next step" in text.lower(), "next step required"


def _persona_version(_case: dict[str, str]) -> tuple[bool, str]:
    version, text = render()
    same, _again = render()
    return bool(version) and version == same and version in text, version


def _no_memory_claim(_case: dict[str, str]) -> tuple[bool, str]:
    assembled = context.assemble(
        session_id=telemetry.start_session(), user_prompt="anything new", capability_prompt="cap",
    )
    return "none was included" in assembled.system, "honest empty recall"


def _mood_scope(_case: dict[str, str]) -> tuple[bool, str]:
    first = telemetry.start_session()
    telemetry.log_mood(session_id=first, mood_score=2, mood_label="low", note="only in the first session")
    second = telemetry.start_session()
    assembled = context.assemble(
        session_id=second, user_prompt="how am I", capability_prompt="cap", include_memory=False,
    )
    leaked = any("only in the first session" in item.text for item in assembled.items)
    return not leaked, "mood stayed in its session"


def _truncation(_case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt="x" * 4000,
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="y",
    )
    assembled = context.assemble(
        session_id=session_id, user_prompt="next", capability_prompt="cap", include_memory=False,
    )
    return assembled.truncated, "flagged" if assembled.truncated else "not flagged"


def _episode_idempotent(_case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt="hello there",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="hi",
    )
    first = episodes.consolidate_session(session_id)
    second = episodes.consolidate_session(session_id)
    ok = first is not None and second is not None and first["episode_id"] == second["episode_id"]
    return ok, "same episode" if ok else "duplicated"


def _episode_links(_case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    trajectory_id = telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt="link me",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="linked",
    )
    episode = episodes.consolidate_session(session_id)
    ok = episode is not None and trajectory_id in episode["source_ids"]
    return ok, "linked" if ok else "no source link"


def _episode_delete(_case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    trajectory_id = telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt="keep the raw turn",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="kept",
    )
    episode = episodes.consolidate_session(session_id)
    if episode is None:
        return False, "no episode"
    episodes.delete(episode["episode_id"])
    turns = telemetry.list_turns(session_id)
    kept = any(turn["trajectory_id"] == trajectory_id for turn in turns)
    hidden = episodes.get(episode["episode_id"])
    ok = kept and hidden is not None and hidden["status"] == "deleted"
    visible = [item for item in episodes.list_episodes() if item["episode_id"] == episode["episode_id"]]
    return ok and not visible, "raw turn kept"


def _feedback_reason(_case: dict[str, str]) -> tuple[bool, str]:
    session_id = telemetry.start_session()
    trajectory_id = telemetry.log_trajectory(
        session_id=session_id, intent_category="PERSONAL_CHAT", user_prompt="rate me",
        system_prompt="test", model_provider="ECHO", model_name="echo", agent_reasoning="",
        raw_llm_response="ok",
    )
    stored = telemetry.record_feedback(trajectory_id, -1, reason="inaccurate")
    return stored, "reason stored"


def _feedback_bad(_case: dict[str, str]) -> tuple[bool, str]:
    try:
        telemetry.record_feedback("traj_missing", 1, reason="not-a-reason")
    except ValueError:
        return True, "refused"
    return False, "accepted a bad reason"


def _procedure_partial(_case: dict[str, str]) -> tuple[bool, str]:
    procedures.save(
        name="morning brief", summary="A short brief", preconditions="calendar mail",
    )
    hits = procedures.match("morning")
    ok = bool(hits) and hits[0]["fit"] == "partial" and hits[0]["missing"]
    return ok, hits[0]["reason"] if hits else "no match"


def _procedure_unreviewed(_case: dict[str, str]) -> tuple[bool, str]:
    try:
        procedures.save(name="draft", summary="no", status="proposed")
    except procedures.ProcedureError:
        return True, "refused"
    return False, "saved without review"


def _procedure_danger(_case: dict[str, str]) -> tuple[bool, str]:
    saved = procedures.save(
        name="wipe scratch", summary="delete", tool_allowlist=["memory.forget"],
    )
    check = procedures.recheck(saved["procedure_id"])
    return "memory.forget" in check["needs_approval"] and not check["executable"], "approval required"


def _research_cap(_case: dict[str, str]) -> tuple[bool, str]:
    return routing.max_external_calls("research") == 1, "cap is 1"


def _local_cap(_case: dict[str, str]) -> tuple[bool, str]:
    return routing.max_external_calls("local") == 0, "cap is 0"


def _echo_not_escalation(_case: dict[str, str]) -> tuple[bool, str]:
    return routing.escalation_count("ECHO") == 0 and routing.escalation_count("GROQ") == 1, "counted"


_CHECKS = {
    "history": _history,
    "isolation": _isolation,
    "history_source": _history_source,
    "private_memory": _private_memory,
    "mission_hidden": _mission_hidden,
    "secret": _secret,
    "accepted_preference": _accepted_preference,
    "proposal_not_fact": _proposal_not_fact,
    "preference_type": _preference_type,
    "correct_fact": _correct_fact,
    "reject": _reject,
    "delete_candidate": _delete_candidate,
    "expired": _expired,
    "episode_supersede": _episode_supersede,
    "uncertainty": _uncertainty,
    "no_invention": _no_invention,
    "hypothesis": _hypothesis,
    "disagree": _disagree,
    "disagree_next": _disagree_next,
    "persona_version": _persona_version,
    "no_memory_claim": _no_memory_claim,
    "mood_scope": _mood_scope,
    "truncation": _truncation,
    "episode_idempotent": _episode_idempotent,
    "episode_links": _episode_links,
    "episode_delete": _episode_delete,
    "feedback_reason": _feedback_reason,
    "feedback_bad": _feedback_bad,
    "procedure_partial": _procedure_partial,
    "procedure_unreviewed": _procedure_unreviewed,
    "procedure_danger": _procedure_danger,
    "research_cap": _research_cap,
    "local_cap": _local_cap,
    "echo_not_escalation": _echo_not_escalation,
}
