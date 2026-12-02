"""Daily trading briefing, stored as a finished mission.

The five sections are filled in Python. A model pass can drop an as-of time
or invent a price, and this briefing is the record those times have to survive
in. Tasks are written already SUCCESS so MissionScheduler.start() has nothing
left to plan or re-run. The mission is not dispatched to an engine.
"""

from __future__ import annotations

import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from app.alerts.rules import IST, in_quiet_hours, load_rules
from app.analytics.outcomes import compute_outcomes
from app.core.db import ddl_types, execute, execute_script, fetch_one, get_conn
from app.missions import store as mission_store
from app.missions.models import Mission, MissionStatus, Task, TaskStatus, new_mission_id, new_task_id

DAILY_GOAL = "Daily trading briefing"
SECTIONS = ("market", "signals", "positions", "performance", "alerts", "todos", "watchers")
_AGENT = "trading_research"
_LIST_CAP = 8
Sender = Callable[[str], Awaitable[bool]]


@dataclass(frozen=True)
class MarketInput:
    available: bool
    as_of: str | None
    text: str = ""
    label: str = ""


@dataclass(frozen=True)
class SignalLine:
    symbol: str
    side: str
    strength: str


@dataclass(frozen=True)
class SignalsInput:
    available: bool
    as_of: str | None
    items: tuple[SignalLine, ...] = ()
    label: str = ""


@dataclass(frozen=True)
class PositionsInput:
    available: bool
    as_of: str | None
    symbols: tuple[str, ...] = ()
    label: str = ""


@dataclass(frozen=True)
class TradesInput:
    available: bool
    as_of: str | None
    trades: tuple[Any, ...] = ()
    label: str = ""


@dataclass(frozen=True)
class ListInput:
    available: bool
    as_of: str | None
    lines: tuple[str, ...] = ()
    label: str = ""


@dataclass(frozen=True)
class BriefingInputs:
    market: MarketInput
    signals: SignalsInput
    positions: PositionsInput
    trades: TradesInput
    alerts: tuple[dict[str, Any], ...] = ()
    alerts_label: str = ""
    generated_at: datetime = datetime(1970, 1, 1, tzinfo=ZoneInfo("UTC"))
    todos: ListInput = ListInput(False, None)
    watchers: ListInput = ListInput(False, None)


@dataclass(frozen=True)
class Section:
    name: str
    as_of: str
    text: str

    def render(self) -> str:
        return f"[{self.name}] as_of {self.as_of}\n{self.text}"


def briefing_due(now: datetime, briefing_at: time, last_run_date: date | None) -> bool:
    """Due once the IST clock has reached `briefing_at` and today has not run.

    `last_run_date` is an IST calendar date. A run at 08:00 does not become
    due again at 18:00 the same day.
    """
    local = now.astimezone(IST)
    if local.timetz().replace(tzinfo=None) < briefing_at:
        return False
    return last_run_date != local.date()


def assemble(inputs: BriefingInputs) -> tuple[Section, ...]:
    generated = inputs.generated_at.astimezone(IST).isoformat()
    return (
        _market(inputs.market),
        _signals(inputs.signals),
        _positions(inputs.positions),
        _performance(inputs.trades),
        _alerts(inputs.alerts, generated, inputs.alerts_label),
        _listed("todos", inputs.todos),
        _listed("watchers", inputs.watchers),
    )


def persist(inputs: BriefingInputs) -> str:
    """Write the briefing as a completed mission. Returns the mission id."""
    sections = assemble(inputs)
    summary = "\n\n".join(section.render() for section in sections)
    stamp = inputs.generated_at.astimezone(ZoneInfo("UTC")).isoformat(timespec="microseconds")
    mission = Mission(
        mission_id=new_mission_id(),
        goal=DAILY_GOAL,
        status=MissionStatus.COMPLETED,
        summary=summary,
        created_at=stamp,
    )
    mission_store.create_mission(mission)
    # SUCCESS up front: an empty task list would be planned by the echo
    # engine, which can drop an as-of or name a symbol that was not read.
    mission_store.create_tasks(
        [
            Task(
                task_id=new_task_id(),
                mission_id=mission.mission_id,
                agent_id=_AGENT,
                objective=f"Briefing section: {section.name}",
                status=TaskStatus.SUCCESS,
                result=section.render(),
                idempotency_key=f"briefing:{mission.mission_id}:{section.name}",
                created_at=stamp,
            )
            for section in sections
        ]
    )
    return mission.mission_id


def _market(market: MarketInput) -> Section:
    if not market.available:
        return Section("market", "unknown", "unavailable")
    text = market.text.strip() or "no overview text"
    return Section("market", _as_of(market.as_of), _labeled(market.label, text))


def _signals(signals: SignalsInput) -> Section:
    if not signals.available:
        return Section("signals", "unknown", "unavailable")
    if not signals.items:
        return Section("signals", _as_of(signals.as_of), _labeled(signals.label, "no signals"))
    lines = [
        f"{item.symbol} {item.side} strength {item.strength}"
        for item in signals.items
    ]
    return Section("signals", _as_of(signals.as_of), _labeled(signals.label, "\n".join(lines)))


def _positions(positions: PositionsInput) -> Section:
    if not positions.available:
        return Section("positions", "unknown", "unavailable")
    symbols = tuple(symbol for symbol in positions.symbols if symbol.strip())
    if not symbols:
        return Section("positions", _as_of(positions.as_of), _labeled(positions.label, "no open positions"))
    return Section("positions", _as_of(positions.as_of), _labeled(positions.label, "\n".join(symbols)))


def _performance(trades: TradesInput) -> Section:
    if not trades.available:
        return Section("performance", "unknown", "unavailable")
    analysis = compute_outcomes(trades.trades)
    if not analysis.reports:
        body = _labeled(trades.label, "sample size 0; period unknown")
        return Section("performance", _as_of(trades.as_of), body)
    lines = []
    for report in analysis.reports:
        start = report.period_start.isoformat() if report.period_start else "unknown"
        end = report.period_end.isoformat() if report.period_end else "unknown"
        lines.append(
            f"{report.mode} {report.currency}: sample size {report.sample_size}; "
            f"period {start} to {end}"
        )
    return Section("performance", _as_of(trades.as_of), _labeled(trades.label, "\n".join(lines)))


def _alerts(
    alerts: tuple[dict[str, Any], ...], generated_as_of: str, label: str
) -> Section:
    if label == "failed":
        return Section("alerts", "unknown", "failed")
    if not alerts:
        return Section("alerts", generated_as_of, _labeled(label, "no delivered alerts"))
    lines = []
    for alert in alerts:
        as_of = alert.get("data_as_of") or "unknown"
        lines.append(f"{alert.get('severity', '')} {alert.get('title', '')} (data_as_of {as_of})")
    return Section("alerts", generated_as_of, _labeled(label, "\n".join(lines)))


def _listed(name: str, source: ListInput) -> Section:
    if source.label == "unconfigured":
        return Section(name, "unknown", "unconfigured")
    if source.label == "failed" or not source.available:
        text = "failed" if source.label == "failed" else "unavailable"
        return Section(name, "unknown", text)
    body = "\n".join(source.lines) if source.lines else "none"
    return Section(name, _as_of(source.as_of), _labeled(source.label, body))


def _labeled(label: str, text: str) -> str:
    if label in {"stale", "partial"}:
        return f"{label}\n{text}"
    return text


def _as_of(value: str | None) -> str:
    if value is None or not str(value).strip():
        return "unknown"
    return str(value)


def briefing_enabled() -> bool:
    """Opt-in. A blank or unrecognized value does not deliver a briefing."""
    return os.getenv("JARVIS_BRIEFING", "").strip().lower() in {"1", "true", "yes", "on"}


def init_db() -> None:
    t = ddl_types()
    script = """
    CREATE TABLE IF NOT EXISTS briefing_deliveries (
        local_date  TEXT PRIMARY KEY,
        status      TEXT NOT NULL,
        mission_id  TEXT,
        detail      TEXT,
        created_at  {ts} NOT NULL
    );
    """.format(**t)
    with get_conn() as conn:
        execute_script(conn, script)


def latest() -> dict[str, Any] | None:
    """Newest delivery row. The briefing text stays on the mission, not here."""
    init_db()
    with get_conn() as conn:
        row = fetch_one(
            conn,
            "SELECT local_date, status, mission_id, detail, created_at"
            " FROM briefing_deliveries ORDER BY local_date DESC LIMIT 1",
        )
    return dict(row) if row else None


def latest_local_date() -> date | None:
    row = latest()
    if row is None:
        return None
    return date.fromisoformat(str(row["local_date"]))


def claim(local_day: date, now: datetime) -> bool:
    """Insert today's row before any send. A second caller finds the row and stops."""
    init_db()
    stamp = now.astimezone(ZoneInfo("UTC")).isoformat(timespec="microseconds")
    with get_conn() as conn:
        existing = fetch_one(
            conn,
            "SELECT local_date FROM briefing_deliveries WHERE local_date = ?",
            (local_day.isoformat(),),
        )
        if existing:
            return False
        execute(
            conn,
            "INSERT INTO briefing_deliveries (local_date, status, mission_id, detail, created_at)"
            " VALUES (?, ?, '', '', ?)",
            (local_day.isoformat(), "pending", stamp),
        )
    return True


def finish(local_day: date, status: str, mission_id: str, detail: str) -> None:
    with get_conn() as conn:
        execute(
            conn,
            "UPDATE briefing_deliveries SET status = ?, mission_id = ?, detail = ? WHERE local_date = ?",
            (status, mission_id, detail[:80], local_day.isoformat()),
        )


def collect_inputs(now: datetime) -> BriefingInputs:
    """Local lists only. Market and portfolio reads are not attempted.

    Those upstreams are a separate dependency. An unread book is unavailable,
    which is not a zero balance.
    """
    moment = now.astimezone(IST)
    alerts, alerts_label = _local_alerts()
    return BriefingInputs(
        market=MarketInput(False, None),
        signals=SignalsInput(False, None),
        positions=PositionsInput(False, None),
        trades=TradesInput(False, None),
        alerts=alerts,
        alerts_label=alerts_label,
        generated_at=moment,
        todos=_local_todos(moment),
        watchers=_local_watchers(moment),
    )


async def deliver(now: datetime | None = None, sender: Sender | None = None) -> dict[str, Any]:
    """Send at most one briefing for the local day. Quiet hours do not consume the day."""
    if not briefing_enabled():
        return {"status": "disabled", "local_date": "", "mission_id": ""}
    moment = now or datetime.now(IST)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=IST)
    rules = load_rules()
    local_day = moment.astimezone(IST).date()
    stamp = local_day.isoformat()
    if in_quiet_hours(moment, rules.quiet_start, rules.quiet_end):
        return {"status": "quiet", "local_date": stamp, "mission_id": ""}
    if not briefing_due(moment, rules.briefing_at, latest_local_date()):
        return {"status": "not_due", "local_date": stamp, "mission_id": ""}
    if not claim(local_day, moment):
        return {"status": "already", "local_date": stamp, "mission_id": ""}

    mission_id = ""
    try:
        inputs = collect_inputs(moment)
        mission_store.init_db()
        mission_id = persist(inputs)
        text = "\n\n".join(section.render() for section in assemble(inputs))
        send = sender if sender is not None else _default_sender
        sent = await send(text)
    except Exception as exc:  # noqa: BLE001 - record the class, never the message
        finish(local_day, "failed", mission_id, type(exc).__name__)
        return {"status": "failed", "local_date": stamp, "mission_id": mission_id}
    status = "sent" if sent else "stored"
    finish(local_day, status, mission_id, "telegram" if sent else "not_configured")
    return {"status": status, "local_date": stamp, "mission_id": mission_id}


async def _default_sender(text: str) -> bool:
    from app.channels.telegram import send_owner_text

    return await send_owner_text(text)


def _local_alerts() -> tuple[tuple[dict[str, Any], ...], str]:
    try:
        from app.alerts import store as alert_store

        alert_store.init_db()
        rows = alert_store.inbox()
    except Exception:  # noqa: BLE001 - a failed read must not look like an empty inbox
        return (), "failed"
    label = "partial" if len(rows) > _LIST_CAP else ""
    return tuple(rows[:_LIST_CAP]), label


def _local_todos(now: datetime) -> ListInput:
    try:
        from app.todos import store as todo_store

        todo_store.init_db()
        rows = todo_store.list_todos(due_before=now, limit=_LIST_CAP + 1)
    except Exception:  # noqa: BLE001
        return ListInput(False, None, label="failed")
    as_of = now.astimezone(IST).isoformat()
    extra = len(rows) > _LIST_CAP
    lines = tuple(item.title for item in rows[:_LIST_CAP])
    if extra:
        lines = (*lines, "and more")
    if not lines:
        lines = ("none",)
    return ListInput(True, as_of, lines=lines, label="partial" if extra else "")


def _local_watchers(now: datetime) -> ListInput:
    try:
        from app.watchers import store as watcher_store

        watcher_store.init_db()
        rows = watcher_store.list_watchers()
    except Exception:  # noqa: BLE001
        return ListInput(False, None, label="failed")
    if not rows:
        return ListInput(True, None, label="unconfigured")
    as_of = now.astimezone(IST).isoformat()
    extra = len(rows) > _LIST_CAP
    lines = tuple(
        f"{row.get('name')} {row.get('state') or 'unknown'}"
        for row in rows[:_LIST_CAP]
    )
    if extra:
        lines = (*lines, "and more")
    return ListInput(True, as_of, lines=lines, label="partial" if extra else "")
