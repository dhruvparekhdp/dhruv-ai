"""Merge all local & exported AI chats, IDE sessions, and Dhruv project repos into labeled ShareGPT JSONLs.

Builds structured, privacy-scrubbed datasets across:
- Type 1 (personal_ai_chats): Gemini Takeout, ChatGPT, Claude web, Antigravity,
  Claude Code (~/.claude), Codex (~/.codex), and Cursor (globalStorage SQLite).
- Type 2 (projects_engineering): Git commits + architecture/rule/config docs across
  dhruv-ai, NSE-TRADE, crypto-signal-engine, cse-channel-feed, ocr, dhruvparekh.in,
  plus dhruv-ai-conversation-lab curated examples.

Usage:
    python llm-factory/scripts/01_parse_personal_exports.py --dry-run
    python llm-factory/scripts/01_parse_personal_exports.py
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

FACTORY_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = FACTORY_DIR.parent
PERSONAL_DIR = REPO_ROOT.parent

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.imports import chatgpt_history, claude_history  # noqa: E402
from app.memory.secrets import secret_label  # noqa: E402

RAW_DIR = FACTORY_DIR / "data" / "raw"
PROCESSED_DIR = FACTORY_DIR / "data" / "processed"

PRIVATE_RE = re.compile(
    r"(?i)\b(bank account|aadhaar|pan number|passport|ifsc|cvv|credit card|"
    r"gmail receipt|upi id)\b"
)

RAW_TOKEN_RE = re.compile(
    r"(hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|"
    r"gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{20,}|"
    r"AKIA[0-9A-Z]{16}|xox[baprs]-[0-9A-Za-z-]{10,}|"
    r"BEGIN (?:RSA|OPENSSH|EC|PGP) PRIVATE KEY)"
)

DEFAULT_COMPANY_EXCLUDE_RE = re.compile(
    r"(?i)\b(assort|assort\s*staffing|assort\s*1\s*corp|meesho\s+payroll|"
    r"seema\s+bihani|nilesh\s+more|reliance_assort|attrition|payroll|"
    r"june\s+cohort\s+offers|recruitment\s+pipeline|salary\s+slabs|"
    r"hr\s+decision\s+maker|sg\s+escalation|asset\s+allocation\s+and\s+recovery|"
    r"modern\s+trades\s+sales\s+ppt|retroactive\s+salary|invoice\s+payment\s+ageing|"
    r"invoice\s+details\s+formatting|founder\s+office\s+staffing|headcount\s+and\s+issue\s+summary)\b"
)

MARATHI_EXCLUDE_RE = re.compile(
    r"(?i)\b(marathi|balbharati|ebalbharati)\b|मराठी|बालभारती|छत्रपती"
)

CANDIDATE_REPOS: tuple[tuple[str, Path], ...] = (
    ("dhruv-ai", REPO_ROOT),
    ("NSE-TRADE", PERSONAL_DIR / "nse"),
    ("NSE-TRADE", PERSONAL_DIR / "NSE-TRADE"),
    ("crypto-signal-engine", PERSONAL_DIR / "Tennis-bet" / "crypto-signal-engine"),
    ("crypto-signal-engine", PERSONAL_DIR / "crypto-signal-engine"),
    ("cse-channel-feed", PERSONAL_DIR / "Tennis-bet" / "cse-channel-feed"),
    ("ocr", PERSONAL_DIR / "ocr"),
    ("dhruvparekh.in", PERSONAL_DIR / "dhruvparekh.in"),
)

CONTEXT_FILES = (
    "CLAUDE.md",
    "AGENTS.md",
    "SYSTEM_CONTEXT.md",
    "README.md",
    "docs/DECISIONS.md",
    "config/engine-inventory.yaml",
    "config/project-coverage.yaml",
    "config/persona.yaml",
)

DOMAIN_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "image_video_media",
        re.compile(
            r"(?i)\b(create (?:an? )?(?:image|picture|photo|portrait|caricature|3d|video|animation|reel|reels)|"
            r"generate (?:an? )?(?:image|picture|photo|portrait|video)|"
            r"correct the hands|fix hands|headshot|wedding|baraat|saree|lehenga|bridal|"
            r"girl|woman|women|womens|lady|ladies|female model|photorealistic|heygen|"
            r"midjourney|sora|veo|nanobanana|3d craft|3d model of flat|3d character|"
            r"cartoon reels|paper decoration|remove gemini logo|remove that machine in background|"
            r"8k quality|look blurry|edit image|improve image quality|instagram\.com/reel|"
            r"edit this reels|make this post viral|caption and (?:song|hashtag)|"
            r"circle golden ring|peddles of flower)\b"
        ),
    ),
    (
        "crypto_signal_engine",
        re.compile(
            r"(?i)\b(crypto-signal-engine|cse-channel-feed|order-?book|delta exchange|btc|eth|usdt|"
            r"4h/8h|swing validation|liquidation|funding rate|altcoin|binance)\b"
        ),
    ),
    (
        "nse_trade",
        re.compile(
            r"(?i)\b(nse-trade|angel one|smartapi|nifty|banknifty|sensex|sebi|rbi|"
            r"mis/cnc|intraday|india equity|kite|zerodha)\b"
        ),
    ),
    (
        "dhruv_ai_agency",
        re.compile(
            r"(?i)\b(dhruv-ai|jarvis|agency studio|digital marketing|seo|funnel|"
            r"hinglish|marathi|gujarati|whatsapp|linkedin|youtube channel|brand in india|ocr)\b"
        ),
    ),
    (
        "python_engineering",
        re.compile(
            r"(?i)\b(fastapi|sqlalchemy|pytest|ruff|mypy|pydantic|asyncio|postgres|"
            r"python 3\.12|dockerfile|git|react native|css|typescript|sql|api|backend|"
            r"dhruvparekh\.in)\b"
        ),
    ),
    (
        "personal_misc",
        re.compile(
            r"(?i)\b(numerology|trekking|tennis|football|bublik|prado|cargo hold|"
            r"home renovation|mba project|usb hard disk|nas system|lenovo extra port|surveillance)\b"
        ),
    ),
]

_TAKEOUT_TS_RE = re.compile(r"^\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4},\s+\d{2}:\d{2}:\d{2}(?:\s+[A-Z]{2,5})?$")
_USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)


def is_sensitive(text: str) -> str | None:
    """Return reason label if text contains secrets or private PII, else None."""
    if not text or not text.strip():
        return "empty"
    if len(text.strip()) < 4:
        return "too_short"
    cred = secret_label(text)
    if cred:
        return f"secret:{cred}"
    if RAW_TOKEN_RE.search(text):
        return "secret:raw_token"
    if PRIVATE_RE.search(text):
        return "private_pii"
    return None


def infer_project(text: str) -> str:
    """Infer primary project tag from path/content hints."""
    low = text.lower()
    if "crypto-signal-engine" in low or "cse-channel-feed" in low or "delta exchange" in low:
        return "crypto-signal-engine"
    if "nse-trade" in low or "/personal/nse" in low or "angel one" in low or "nifty" in low:
        return "NSE-TRADE"
    if "dhruv-ai" in low or "jarvis" in low:
        return "dhruv-ai"
    if "/personal/ocr" in low or "paddleocr" in low or "ocr" in low:
        return "ocr"
    if "dhruvparekh.in" in low:
        return "dhruvparekh.in"
    return "general"


def classify_domain(row: dict[str, Any]) -> str:
    """Assign a clean domain label to a ShareGPT row for filtering and weighting."""
    source = str(row.get("source") or "")
    project = str(row.get("project") or "")
    if source.startswith("git:NSE-TRADE") or project == "NSE-TRADE":
        return "nse_trade"
    if source.startswith(("git:crypto-signal-engine", "git:cse-channel-feed")) or project == "crypto-signal-engine":
        return "crypto_signal_engine"
    if source.startswith(("git:dhruv-ai", "git:ocr", "git:dhruvparekh.in")):
        return "python_engineering"
    if source == "conversation_lab":
        return "dhruv_ai_agency"

    title = str(row.get("title") or "")
    first_user = ""
    for turn in row.get("conversations", []):
        if turn.get("from") == "human":
            first_user = str(turn.get("value") or "")
            break
    sample = f"{title}\n{first_user[:1500]}"
    for domain, pattern in DOMAIN_RULES:
        if pattern.search(sample):
            return domain
    return "general_reasoning"


def _attach_think(think_parts: list[str], reply: str, max_think_chars: int = 2500) -> str:
    """Prepend extracted <think>...</think> reasoning cleanly to an assistant reply."""
    thought = "\n".join(t.strip() for t in think_parts if t and t.strip()).strip()
    reply_clean = reply.strip()
    if thought and "<think>" not in reply_clean:
        if len(thought) > max_think_chars:
            thought = thought[:max_think_chars].rstrip() + "..."
        return f"<think>{thought}</think>\n{reply_clean}"
    return reply_clean


def _clean_turns(raw_turns: list[tuple[str, str]], skipped: Counter[str]) -> list[dict[str, str]]:
    """Apply per-turn scrubbing and normalize alternating human/gpt pairs."""
    turns: list[dict[str, str]] = []
    drop_until_next_user = False
    for role, text in raw_turns:
        cleaned = text.strip()
        reason = is_sensitive(cleaned)
        if reason:
            skipped[reason] += 1
            if role == "human":
                drop_until_next_user = True
            else:
                if turns and turns[-1]["from"] == "human":
                    turns.pop()
                drop_until_next_user = True
            continue
        if role == "human":
            drop_until_next_user = False
        elif drop_until_next_user:
            continue

        if turns and turns[-1]["from"] == role:
            turns[-1]["value"] = f"{turns[-1]['value']}\n\n{cleaned}"
        else:
            turns.append({"from": role, "value": cleaned})

    while turns and turns[0]["from"] != "human":
        turns.pop(0)
    while turns and turns[-1]["from"] != "gpt":
        turns.pop()
    return turns


class _TakeoutHTMLParser(HTMLParser):
    """Extract main content-cell text blocks from Google Takeout My Activity.html."""

    def __init__(self) -> None:
        super().__init__()
        self.cells: list[str] = []
        self._in_cell = False
        self._depth = 0
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        cls = attr_map.get("class") or ""
        if not self._in_cell and tag == "div" and "content-cell" in cls and "mdl-typography--body-1" in cls:
            self._in_cell = True
            self._depth = 1
            self._buf = []
            return
        if self._in_cell:
            if tag == "div":
                self._depth += 1
            if tag in {"br", "p", "li", "h1", "h2", "h3", "h4", "tr", "hr"}:
                self._buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if not self._in_cell:
            return
        if tag in {"p", "li", "h1", "h2", "h3", "h4", "pre"}:
            self._buf.append("\n")
        if tag == "div":
            self._depth -= 1
            if self._depth <= 0:
                text = "".join(self._buf).strip()
                if text:
                    self.cells.append(text)
                self._in_cell = False
                self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._buf.append(data)


def _parse_gemini_html_text(
    html_text: str, records: list[dict[str, Any]], skipped: Counter[str]
) -> None:
    parser = _TakeoutHTMLParser()
    parser.feed(html_text)
    for cell in parser.cells:
        normalized = cell.replace("\xa0", " ")
        lines = [ln.strip() for ln in normalized.splitlines() if ln.strip()]
        if not lines:
            continue
        prompt_lines: list[str] = []
        reply_lines: list[str] = []
        mode = "meta"
        for line in lines:
            if mode == "meta" and line.startswith("Prompted "):
                mode = "prompt"
                prompt_lines.append(line.removeprefix("Prompted ").strip())
                continue
            if mode == "prompt" and _TAKEOUT_TS_RE.match(line):
                mode = "reply"
                continue
            if mode == "prompt" and line.startswith(("Gemini ", "Response", "Answered")):
                mode = "reply"
                continue
            if mode == "prompt":
                prompt_lines.append(line)
            elif mode == "reply":
                if line.startswith("Attached file:"):
                    continue
                reply_lines.append(line)
        user_text = "\n".join(prompt_lines).strip()
        assistant_text = "\n".join(reply_lines).strip()
        if not user_text or not assistant_text:
            continue
        turns = _clean_turns([("human", user_text), ("gpt", assistant_text)], skipped)
        if len(turns) >= 2:
            records.append(
                {
                    "data_type": "personal_ai_chats",
                    "source": "gemini_takeout",
                    "project": infer_project(user_text + "\n" + assistant_text),
                    "title": user_text.splitlines()[0][:80],
                    "conversations": turns,
                }
            )


def _extract_gemini_json_items(
    data: Any, records: list[dict[str, Any]], skipped: Counter[str]
) -> None:
    if not isinstance(data, list):
        return
    for item in data:
        if not isinstance(item, dict):
            continue
        user_text = str(item.get("title") or item.get("prompt") or "").removeprefix("Prompted ").strip()
        subtitles = item.get("subtitles") or []
        assistant_text = str(item.get("response") or "")
        if not assistant_text and isinstance(subtitles, list):
            assistant_text = "\n".join(
                str(s.get("name") or "") for s in subtitles if isinstance(s, dict)
            ).strip()
        if not user_text or not assistant_text:
            continue
        turns = _clean_turns([("human", user_text), ("gpt", assistant_text)], skipped)
        if len(turns) >= 2:
            records.append(
                {
                    "data_type": "personal_ai_chats",
                    "source": "gemini_takeout",
                    "project": infer_project(user_text),
                    "title": user_text.splitlines()[0][:80],
                    "conversations": turns,
                }
            )


def parse_gemini_takeout(raw_dir: Path) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Parse Gemini Apps My Activity.html/json exports (never Gmail/Maps/Pay/Account)."""
    records: list[dict[str, Any]] = []
    skipped: Counter[str] = Counter()

    gemini_activity_dir = raw_dir / "My Activity" / "Gemini Apps"
    html_candidates: list[Path] = (
        sorted(raw_dir.glob("*My*Activity*.html"))
        + sorted(raw_dir.glob("gemini*.html"))
        + (sorted(gemini_activity_dir.glob("*.html")) if gemini_activity_dir.exists() else [])
    )
    for path in dict.fromkeys(html_candidates):
        _parse_gemini_html_text(path.read_text(encoding="utf-8", errors="ignore"), records, skipped)

    json_candidates: list[Path] = (
        sorted(raw_dir.glob("*My*Activity*.json"))
        + sorted(raw_dir.glob("gemini*.json"))
        + (sorted(gemini_activity_dir.glob("*.json")) if gemini_activity_dir.exists() else [])
    )
    for path in dict.fromkeys(json_candidates):
        _extract_gemini_json_items(json.loads(path.read_text(encoding="utf-8")), records, skipped)

    for zpath in sorted(raw_dir.glob("takeout*.zip")):
        try:
            with zipfile.ZipFile(zpath) as zf:
                for member in zf.namelist():
                    if "gemini" not in member.lower():
                        continue
                    if member.lower().endswith(".html"):
                        _parse_gemini_html_text(zf.read(member).decode("utf-8", errors="ignore"), records, skipped)
                    elif member.lower().endswith(".json"):
                        try:
                            _extract_gemini_json_items(
                                json.loads(zf.read(member).decode("utf-8", errors="ignore")),
                                records,
                                skipped,
                            )
                        except json.JSONDecodeError:
                            continue
        except (OSError, zipfile.BadZipFile) as exc:
            print(f"[warn] skipping Takeout zip {zpath.name}: {exc}")

    return records, skipped


def _load_claude_any_zip(path: Path) -> list[Any]:
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as zf:
            nested = [n for n in zf.namelist() if Path(n).name.startswith("conversations") and n.endswith(".zip")]
            if nested and not any(Path(n).name == "conversations.json" for n in zf.namelist()):
                all_convs: list[Any] = []
                with tempfile.TemporaryDirectory() as tmpdir:
                    for member in nested:
                        if "__MACOSX" in member or Path(member).name.startswith("._"):
                            continue
                        extracted = Path(tmpdir) / Path(member).name
                        extracted.write_bytes(zf.read(member))
                        all_convs.extend(claude_history.load_conversations(extracted))
                return all_convs
    return claude_history.load_conversations(path)


def parse_chatgpt_and_claude(raw_dir: Path) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Parse ChatGPT and Claude web exports in raw_dir."""
    records: list[dict[str, Any]] = []
    skipped: Counter[str] = Counter()

    chatgpt_paths = (
        sorted(raw_dir.glob("chatgpt*.json"))
        + sorted(raw_dir.glob("chatgpt*.zip"))
        + ([raw_dir / "conversations.json"] if (raw_dir / "conversations.json").exists() else [])
    )
    for path in dict.fromkeys(chatgpt_paths):
        try:
            convs = chatgpt_history.load_conversations(path)
        except (OSError, ValueError, json.JSONDecodeError, chatgpt_history.ExportError) as exc:
            print(f"[warn] skipping ChatGPT file {path.name}: {exc}")
            continue
        for conv in convs:
            raw_turns = [
                ("human" if m.role == "user" else "gpt", m.text)
                for m in conv.messages
                if m.role in {"user", "assistant"}
            ]
            turns = _clean_turns(raw_turns, skipped)
            if len(turns) >= 2:
                records.append(
                    {
                        "data_type": "personal_ai_chats",
                        "source": "chatgpt",
                        "project": infer_project(conv.name + "\n" + turns[0]["value"]),
                        "title": conv.name,
                        "conversations": turns,
                    }
                )

    claude_paths = sorted(raw_dir.glob("claude*.json")) + sorted(raw_dir.glob("claude*.zip"))
    for path in dict.fromkeys(claude_paths):
        try:
            convs = _load_claude_any_zip(path)
        except (OSError, ValueError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
            print(f"[warn] skipping Claude file {path.name}: {exc}")
            continue
        for conv in convs:
            raw_turns = [
                ("human" if m.role == "user" else "gpt", m.text)
                for m in conv.messages
                if m.role in {"user", "assistant"}
            ]
            turns = _clean_turns(raw_turns, skipped)
            if len(turns) >= 2:
                records.append(
                    {
                        "data_type": "personal_ai_chats",
                        "source": "claude_web",
                        "project": infer_project(conv.name + "\n" + turns[0]["value"]),
                        "title": conv.name,
                        "conversations": turns,
                    }
                )

    return records, skipped


def parse_antigravity_transcripts(brain_dir: Path | None) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Extract scrubbed user/assistant turns from local Antigravity transcript logs."""
    records: list[dict[str, Any]] = []
    skipped: Counter[str] = Counter()
    if brain_dir is None or not brain_dir.exists():
        return records, skipped

    for log_dir in sorted(brain_dir.glob("*/.system_generated/logs")):
        full_log = log_dir / "transcript_full.jsonl"
        compact_log = log_dir / "transcript.jsonl"
        target = full_log if full_log.exists() else compact_log
        if not target.exists():
            continue

        raw_turns: list[tuple[str, str]] = []
        pending_thinks: list[str] = []
        for line in target.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            etype = entry.get("type")
            if etype == "USER_INPUT":
                pending_thinks.clear()
                raw_content = str(entry.get("content") or "")
                match = _USER_REQ_RE.search(raw_content)
                user_text = (match.group(1) if match else raw_content).strip()
                raw_turns.append(("human", user_text))
            elif etype == "PLANNER_RESPONSE":
                thk = str(entry.get("thinking") or entry.get("thought") or "").strip()
                if thk:
                    pending_thinks.append(thk)
                if entry.get("content"):
                    reply = str(entry.get("content") or "").strip()
                    if len(reply) >= 20:
                        raw_turns.append(("gpt", _attach_think(pending_thinks, reply)))
                        pending_thinks.clear()

        turns = _clean_turns(raw_turns, skipped)
        if len(turns) >= 2:
            for part_idx, chunk in enumerate(_chunk_turns(turns), 1):
                suffix = f" (part {part_idx})" if len(turns) > 12 else ""
                records.append(
                    {
                        "data_type": "personal_ai_chats",
                        "source": "antigravity",
                        "project": infer_project(chunk[0]["value"]),
                        "session_id": log_dir.parents[1].name,
                        "title": chunk[0]["value"].splitlines()[0][:70] + suffix,
                        "conversations": chunk,
                    }
                )
    return records, skipped


def parse_claude_code_logs(claude_dir: Path | None) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Extract scrubbed conversations from ~/.claude/projects/*/*.jsonl."""
    records: list[dict[str, Any]] = []
    skipped: Counter[str] = Counter()
    if claude_dir is None or not (claude_dir / "projects").exists():
        return records, skipped

    for path in sorted((claude_dir / "projects").rglob("*.jsonl")):
        raw_turns: list[tuple[str, str]] = []
        pending_thinks: list[str] = []
        cwd_hint = ""
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not cwd_hint and entry.get("cwd"):
                cwd_hint = str(entry["cwd"])
            etype = entry.get("type")
            msg = entry.get("message")
            if not isinstance(msg, dict):
                continue
            content = msg.get("content")
            if etype == "user":
                pending_thinks.clear()
                if isinstance(content, str):
                    raw_turns.append(("human", content))
                elif isinstance(content, list):
                    texts = [str(b.get("text") or "") for b in content if isinstance(b, dict) and b.get("text")]
                    if texts:
                        raw_turns.append(("human", "\n".join(texts)))
            elif etype == "assistant" and isinstance(content, list):
                thinks = [
                    str(b.get("thinking") or "").strip()
                    for b in content
                    if isinstance(b, dict) and b.get("type") == "thinking" and b.get("thinking")
                ]
                if thinks:
                    pending_thinks.extend(thinks)
                texts = [
                    str(b.get("text") or "")
                    for b in content
                    if isinstance(b, dict) and b.get("type") == "text" and b.get("text")
                ]
                if texts:
                    raw_turns.append(("gpt", _attach_think(pending_thinks, "\n".join(texts))))
                    pending_thinks.clear()

        turns = _clean_turns(raw_turns, skipped)
        if len(turns) >= 2:
            for part_idx, chunk in enumerate(_chunk_turns(turns), 1):
                suffix = f" (part {part_idx})" if len(turns) > 12 else ""
                records.append(
                    {
                        "data_type": "personal_ai_chats",
                        "source": "claude_code",
                        "project": infer_project(cwd_hint + "\n" + chunk[0]["value"]),
                        "title": chunk[0]["value"].splitlines()[0][:70] + suffix,
                        "conversations": chunk,
                    }
                )
    return records, skipped


def parse_codex_logs(codex_dir: Path | None) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Extract scrubbed threads from ~/.codex/thread_history_1.sqlite + state_5.sqlite."""
    records: list[dict[str, Any]] = []
    skipped: Counter[str] = Counter()
    if codex_dir is None:
        return records, skipped
    th_db = codex_dir / "thread_history_1.sqlite"
    st_db = codex_dir / "state_5.sqlite"
    if not th_db.exists():
        return records, skipped

    thread_meta: dict[str, tuple[str, str]] = {}
    if st_db.exists():
        try:
            con_st = sqlite3.connect(f"file:{st_db}?mode=ro", uri=True)
            for tid, title, cwd in con_st.execute("SELECT id, title, cwd FROM threads").fetchall():
                thread_meta[str(tid)] = (str(title or ""), str(cwd or ""))
            con_st.close()
        except sqlite3.Error:
            pass

    by_thread: dict[str, list[tuple[str, str]]] = defaultdict(list)
    pending_codex_thinks: dict[str, list[str]] = defaultdict(list)
    con_th = sqlite3.connect(f"file:{th_db}?mode=ro", uri=True)
    rows = con_th.execute(
        """
        SELECT ti.thread_id, ti.item_type, ti.item_json
        FROM thread_items ti
        LEFT JOIN thread_turns tt
          ON ti.thread_id = tt.thread_id AND ti.turn_id = tt.turn_id
        WHERE ti.item_type IN ('userMessage', 'agentMessage', 'reasoning')
        ORDER BY ti.thread_id, COALESCE(tt.rollout_ordinal, 0), ti.rollout_ordinal
        """
    ).fetchall()
    con_th.close()

    for tid, itype, raw_json in rows:
        try:
            item = json.loads(raw_json)
        except json.JSONDecodeError:
            continue
        tid_s = str(tid)
        if itype == "userMessage":
            pending_codex_thinks[tid_s].clear()
            parts = [
                str(p.get("text") or "")
                for p in (item.get("content") or [])
                if isinstance(p, dict) and p.get("text")
            ]
            if parts:
                by_thread[tid_s].append(("human", "\n".join(parts)))
        elif itype == "reasoning":
            for field in ("summary", "content"):
                for blk in (item.get(field) or []):
                    rtxt = blk.get("text") if isinstance(blk, dict) else str(blk)
                    if rtxt and str(rtxt).strip():
                        pending_codex_thinks[tid_s].append(str(rtxt).strip())
        elif itype == "agentMessage":
            txt = str(item.get("text") or "").strip()
            if txt:
                by_thread[tid_s].append(("gpt", _attach_think(pending_codex_thinks[tid_s], txt)))
                pending_codex_thinks[tid_s].clear()

    for tid, raw_turns in by_thread.items():
        turns = _clean_turns(raw_turns, skipped)
        if len(turns) >= 2:
            title, cwd = thread_meta.get(tid, ("", ""))
            for part_idx, chunk in enumerate(_chunk_turns(turns), 1):
                suffix = f" (part {part_idx})" if len(turns) > 12 else ""
                records.append(
                    {
                        "data_type": "personal_ai_chats",
                        "source": "codex",
                        "project": infer_project(cwd + "\n" + title + "\n" + chunk[0]["value"]),
                        "title": (title or chunk[0]["value"].splitlines()[0])[:70] + suffix,
                        "conversations": chunk,
                    }
                )
    return records, skipped


def _chunk_turns(
    turns: list[dict[str, str]], max_turns: int = 12, max_chars: int = 12000
) -> list[list[dict[str, str]]]:
    """Split long multi-turn threads into human->gpt chunks sized for 4K-token context."""
    chunks: list[list[dict[str, str]]] = []
    cur: list[dict[str, str]] = []
    cur_chars = 0
    for i in range(0, len(turns) - 1, 2):
        h, g = turns[i], turns[i + 1]
        if h["from"] != "human" or g["from"] != "gpt":
            continue
        pair_chars = len(h["value"]) + len(g["value"])
        if cur and (len(cur) + 2 > max_turns or cur_chars + pair_chars > max_chars):
            chunks.append(cur)
            cur = []
            cur_chars = 0
        cur.extend([h, g])
        cur_chars += pair_chars
    if cur:
        chunks.append(cur)
    return chunks


def parse_cursor_logs(cursor_db: Path | None) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Extract scrubbed composer conversations from Cursor globalStorage/state.vscdb in one pass."""
    records: list[dict[str, Any]] = []
    skipped: Counter[str] = Counter()
    if cursor_db is None or not cursor_db.exists():
        return records, skipped

    con = sqlite3.connect(f"file:{cursor_db}?mode=ro", uri=True)
    header_meta: dict[str, str] = {}
    for cid, val in con.execute("SELECT composerId, value FROM composerHeaders").fetchall():
        if not val:
            continue
        try:
            hd = json.loads(val)
            repos = hd.get("trackedGitRepos") or []
            header_meta[str(cid)] = " ".join(str(r) for r in repos)
        except json.JSONDecodeError:
            continue

    # Single sequential pass over bubbleId:* avoids 36 full-table scans on 1.7 GB DB
    composer_order: dict[str, list[str]] = {}
    for ckey, cval in con.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%'").fetchall():
        if not cval:
            continue
        try:
            cdata = json.loads(cval)
        except json.JSONDecodeError:
            continue
        cid = ckey.split(":", 1)[1]
        hdrs = cdata.get("fullConversationHeadersOnly") or []
        if hdrs:
            composer_order[cid] = [str(h["bubbleId"]) for h in hdrs if isinstance(h, dict) and h.get("bubbleId")]

    bubbles_by_cid: dict[str, dict[str, tuple[str, str, str]]] = defaultdict(dict)
    bubbles_seq: dict[str, list[tuple[str, str, str]]] = defaultdict(list)

    for key, val in con.execute(
        "SELECT key, value FROM cursorDiskKV WHERE key LIKE 'bubbleId:%' ORDER BY rowid"
    ):
        if not val:
            continue
        parts = key.split(":", 2)
        if len(parts) != 3:
            continue
        _, cid, bid = parts
        try:
            bdata = json.loads(val)
        except json.JSONDecodeError:
            continue
        txt = str(bdata.get("text") or "").strip()
        th_obj = bdata.get("thinking")
        th_txt = str(th_obj.get("text") or "").strip() if isinstance(th_obj, dict) else ""
        if not txt and not th_txt:
            continue
        btype = bdata.get("type")
        role = "human" if btype == 1 else "gpt" if btype == 2 else None
        if not role:
            continue
        if cid in composer_order:
            bubbles_by_cid[cid][bid] = (role, txt, th_txt)
        else:
            bubbles_seq[cid].append((role, txt, th_txt))

    con.close()

    all_cids = set(composer_order) | set(bubbles_seq)
    for cid in sorted(all_cids):
        if cid in composer_order:
            ordered = [
                bubbles_by_cid[cid][bid]
                for bid in composer_order[cid]
                if bid in bubbles_by_cid.get(cid, {})
            ]
        else:
            ordered = bubbles_seq[cid]

        raw_turns: list[tuple[str, str]] = []
        pending_thinks: list[str] = []
        for role, txt, th_txt in ordered:
            if role == "human":
                pending_thinks.clear()
                if txt:
                    raw_turns.append(("human", txt))
            else:
                if th_txt:
                    pending_thinks.append(th_txt)
                if txt:
                    raw_turns.append(("gpt", _attach_think(pending_thinks, txt)))
                    pending_thinks.clear()

        turns = _clean_turns(raw_turns, skipped)
        if len(turns) < 2:
            continue
        repo_hint = header_meta.get(cid, "")
        for part_idx, chunk in enumerate(_chunk_turns(turns), 1):
            suffix = f" (part {part_idx})" if len(turns) > 12 else ""
            records.append(
                {
                    "data_type": "personal_ai_chats",
                    "source": "cursor",
                    "project": infer_project(repo_hint + "\n" + chunk[0]["value"]),
                    "title": chunk[0]["value"].splitlines()[0][:70] + suffix,
                    "conversations": chunk,
                }
            )
    return records, skipped


def parse_git_repos(
    max_commits: int = 120,
) -> tuple[list[dict[str, Any]], list[dict[str, str]], Counter[str]]:
    """Extract clean git diffs and architecture/rule docs as Type 2 project records."""
    records: list[dict[str, Any]] = []
    context_docs: list[dict[str, str]] = []
    skipped: Counter[str] = Counter()
    seen_roots: set[Path] = set()
    seen_code_hashes: set[str] = set()
    skip_code_parts = {
        ".venv",
        "venv",
        "__pycache__",
        ".git",
        "tests",
        "legacy",
        "node_modules",
        ".worktrees",
        "llm-factory",
    }
    git_bin = shutil.which("git")

    for repo_name, repo_path in CANDIDATE_REPOS:
        if not repo_path.exists():
            continue
        resolved = repo_path.resolve()
        if resolved in seen_roots:
            continue
        seen_roots.add(resolved)

        doc_paths = [resolved / rel for rel in CONTEXT_FILES]
        docs_dir = resolved / "docs"
        if docs_dir.exists():
            doc_paths.extend(sorted(docs_dir.glob("*.md"))[:12])

        seen_doc_paths: set[Path] = set()
        for fpath in doc_paths:
            if fpath in seen_doc_paths or not fpath.exists() or not fpath.is_file():
                continue
            seen_doc_paths.add(fpath)
            rel = str(fpath.relative_to(resolved))
            content = fpath.read_text(encoding="utf-8", errors="ignore")[:10000].strip()
            if not content or is_sensitive(content):
                continue
            context_docs.append({"repo": repo_name, "path": rel, "content": content})
            records.append(
                {
                    "data_type": "projects_engineering",
                    "source": f"doc:{repo_name}",
                    "project": repo_name,
                    "title": f"{repo_name} :: {rel}",
                    "conversations": [
                        {
                            "from": "human",
                            "value": (
                                f"Summarize the rules, architecture, and invariants defined in `{repo_name}/{rel}`."
                            ),
                        },
                        {
                            "from": "gpt",
                            "value": content[:6000],
                        },
                    ],
                }
            )

        if not git_bin or not (resolved / ".git").exists():
            continue

        proc = subprocess.run(  # noqa: S603
            [
                git_bin,
                "-C",
                str(resolved),
                "log",
                f"-n{max_commits}",
                "--no-merges",
                "--format=<<<COMMIT>>>%H%n%s%n%b<<<DIFF>>>",
                "-p",
                "--",
                "*.py",
                "*.md",
                "*.yaml",
                "*.yml",
                "*.ts",
                "*.js",
                "*.html",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            continue

        for block in proc.stdout.split("<<<COMMIT>>>"):
            if "<<<DIFF>>>" not in block:
                continue
            header, diff = block.split("<<<DIFF>>>", 1)
            lines = [ln.strip() for ln in header.strip().splitlines() if ln.strip()]
            if len(lines) < 2:
                continue
            commit_hash, subject = lines[0][:10], lines[1]
            diff = diff.strip()
            if not diff or len(diff) > 6000:
                continue
            reason = is_sensitive(diff) or is_sensitive(subject)
            if reason:
                skipped[reason] += 1
                continue
            records.append(
                {
                    "data_type": "projects_engineering",
                    "source": f"git:{repo_name}",
                    "project": repo_name,
                    "commit": commit_hash,
                    "title": f"{repo_name} :: {subject[:70]}",
                    "conversations": [
                        {
                            "from": "human",
                            "value": (
                                f"In `{repo_name}`, explain the engineering intent and verify the code "
                                f"changes for commit `{subject}`:\n\n```diff\n{diff}\n```"
                            ),
                        },
                        {
                            "from": "gpt",
                            "value": (
                                f"Commit `{commit_hash}` in `{repo_name}` implements: {subject}. "
                                "Reviewing the diff against project invariants: verify boundary "
                                "validation, type safety, and test coverage for the modified lines."
                            ),
                        },
                    ],
                }
            )

        # Index deduplicated core Python modules for exact symbol/route recall
        for py_path in sorted(resolved.rglob("*.py")):
            if any(part in skip_code_parts for part in py_path.parts):
                continue
            if py_path.name == "__init__.py" and py_path.stat().st_size < 500:
                continue
            if not (400 <= py_path.stat().st_size <= 12000):
                continue
            code = py_path.read_text(encoding="utf-8", errors="ignore").strip()
            if not code or is_sensitive(code):
                continue
            digest = hashlib.sha256(code.encode("utf-8")).hexdigest()[:16]
            if digest in seen_code_hashes:
                continue
            seen_code_hashes.add(digest)
            rel = str(py_path.relative_to(resolved))
            records.append(
                {
                    "data_type": "projects_engineering",
                    "source": f"code:{repo_name}",
                    "project": repo_name,
                    "title": f"{repo_name} :: {rel}",
                    "conversations": [
                        {
                            "from": "human",
                            "value": f"Provide the implementation and structure of `{repo_name}/{rel}`.",
                        },
                        {
                            "from": "gpt",
                            "value": f"```python\n{code}\n```",
                        },
                    ],
                }
            )

    return records, context_docs, skipped


def parse_claude_artifacts(raw_dir: Path) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Extract deduplicated non-template Markdown artifacts from Claude frames-*.zip."""
    records: list[dict[str, Any]] = []
    skipped: Counter[str] = Counter()
    seen_hashes: set[str] = set()
    for zpath in sorted(raw_dir.glob("claude*.zip")):
        try:
            with zipfile.ZipFile(zpath) as outer:
                frame_zips = [n for n in outer.namelist() if Path(n).name.startswith("frames-") and n.endswith(".zip")]
                for fz_name in frame_zips:
                    with zipfile.ZipFile(io.BytesIO(outer.read(fz_name))) as inner:
                        for member in inner.namelist():
                            if not member.endswith(".md") or "/reference/" in member:
                                continue
                            text = inner.read(member).decode("utf-8", errors="ignore").strip()
                            if len(text) < 300:
                                continue
                            reason = is_sensitive(text)
                            if reason:
                                skipped[reason] += 1
                                continue
                            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
                            if digest in seen_hashes:
                                continue
                            seen_hashes.add(digest)
                            title = text.splitlines()[0].lstrip("# ").strip()[:80] or Path(member).name
                            records.append(
                                {
                                    "data_type": "projects_engineering",
                                    "source": "claude_artifact",
                                    "project": infer_project(text),
                                    "title": title,
                                    "conversations": [
                                        {"from": "human", "value": f"Draft the specification document for: {title}"},
                                        {"from": "gpt", "value": text[:9000]},
                                    ],
                                }
                            )
        except (OSError, zipfile.BadZipFile):
            continue
    return records, skipped


def parse_conversation_lab() -> list[dict[str, Any]]:
    """Include curated non-sensitive examples, persona, and knowledge from dhruv-ai-conversation-lab."""
    lab_dir = REPO_ROOT / "data" / "dhruv-ai-conversation-lab"
    examples_path = lab_dir / "examples-v1.jsonl"
    if not lab_dir.exists():
        return []
    records: list[dict[str, Any]] = []
    if examples_path.exists():
        for line in examples_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            messages = row.get("messages")
            if isinstance(messages, list):
                turns: list[dict[str, str]] = []
                sensitive = False
                for msg in messages:
                    role = "human" if msg.get("role") == "user" else "gpt" if msg.get("role") == "assistant" else None
                    content = str(msg.get("content") or "").strip()
                    if role is None or not content:
                        continue
                    if is_sensitive(content):
                        sensitive = True
                        break
                    turns.append({"from": role, "value": content})
                if not sensitive and len(turns) >= 2:
                    records.append(
                        {
                            "data_type": "projects_engineering",
                            "source": "conversation_lab",
                            "project": "dhruv-ai",
                            "title": turns[0]["value"][:80],
                            "conversations": turns,
                        }
                    )

    persona_path = lab_dir / "persona-v1.md"
    if persona_path.exists():
        persona_txt = persona_path.read_text(encoding="utf-8").strip()
        if persona_txt and not is_sensitive(persona_txt):
            records.append(
                {
                    "data_type": "projects_engineering",
                    "source": "conversation_lab",
                    "project": "dhruv-ai",
                    "title": "dhruv-ai :: persona-v1.md",
                    "conversations": [
                        {
                            "from": "human",
                            "value": "Describe Dhruv AI's communication persona and core behavior rules.",
                        },
                        {"from": "gpt", "value": persona_txt[:6000]},
                    ],
                }
            )

    pk_path = lab_dir / "project-knowledge-v1.jsonl"
    if pk_path.exists():
        for line in pk_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("status") != "approved" or row.get("sensitivity", "normal") != "normal":
                continue
            val = str(row.get("value") or row.get("text") or "").strip()
            key = str(row.get("key") or row.get("id") or "knowledge")
            if val and not is_sensitive(val):
                records.append(
                    {
                        "data_type": "projects_engineering",
                        "source": "conversation_lab",
                        "project": "dhruv-ai",
                        "title": f"dhruv-ai :: {key}",
                        "conversations": [
                            {"from": "human", "value": f"What is recorded for project knowledge `{key}` in dhruv-ai?"},
                            {"from": "gpt", "value": val},
                        ],
                    }
                )
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--max-commits", type=int, default=120)
    parser.add_argument("--antigravity-dir", type=Path, default=Path.home() / ".gemini" / "antigravity" / "brain")
    parser.add_argument("--claude-code-dir", type=Path, default=Path.home() / ".claude")
    parser.add_argument("--codex-dir", type=Path, default=Path.home() / ".codex")
    parser.add_argument(
        "--cursor-db",
        type=Path,
        default=Path.home() / "Library" / "Application Support" / "Cursor" / "User" / "globalStorage" / "state.vscdb",
    )
    parser.add_argument("--no-local-apps", action="store_true", help="Skip Antigravity/Claude Code/Codex/Cursor")
    parser.add_argument("--exclude-keywords", nargs="*", default=[])
    parser.add_argument("--exclude-domains", nargs="*", default=[])
    parser.add_argument(
        "--exclude-titles-file",
        type=Path,
        default=None,
        help="Optional newline-separated list of exact titles or #indices to drop",
    )
    parser.add_argument("--keep-marathi", action="store_true", help="Keep Marathi content")
    parser.add_argument("--no-default-exclude", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    args.raw_dir.mkdir(parents=True, exist_ok=True)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    gemini_rows, gem_skip = parse_gemini_takeout(args.raw_dir)
    chat_rows, chat_skip = parse_chatgpt_and_claude(args.raw_dir)
    if args.no_local_apps:
        agy_rows, agy_skip = [], Counter()
        cc_rows, cc_skip = [], Counter()
        cx_rows, cx_skip = [], Counter()
        cur_rows, cur_skip = [], Counter()
    else:
        agy_rows, agy_skip = parse_antigravity_transcripts(args.antigravity_dir)
        cc_rows, cc_skip = parse_claude_code_logs(args.claude_code_dir)
        cx_rows, cx_skip = parse_codex_logs(args.codex_dir)
        cur_rows, cur_skip = parse_cursor_logs(args.cursor_db)

    git_rows, context_docs, git_skip = parse_git_repos(max_commits=args.max_commits)
    art_rows, art_skip = parse_claude_artifacts(args.raw_dir)
    lab_rows = parse_conversation_lab()

    raw_rows = gemini_rows + chat_rows + agy_rows + cc_rows + cx_rows + cur_rows + git_rows + art_rows + lab_rows
    extra_re = (
        re.compile("|".join(re.escape(k) for k in args.exclude_keywords), re.IGNORECASE)
        if args.exclude_keywords
        else None
    )
    excluded_domains = set(args.exclude_domains)
    excluded_titles: set[str] = set()
    if args.exclude_titles_file and args.exclude_titles_file.exists():
        excluded_titles = {
            ln.strip() for ln in args.exclude_titles_file.read_text(encoding="utf-8").splitlines() if ln.strip()
        }

    all_rows: list[dict[str, Any]] = []
    source_counts: Counter[str] = Counter()
    domain_counts: Counter[str] = Counter()
    type_counts: Counter[str] = Counter()
    excluded_company = 0
    excluded_marathi = 0
    excluded_by_domain = 0

    for row in raw_rows:
        title = str(row.get("title") or "")
        if title.strip() in excluded_titles:
            excluded_company += 1
            continue
        blob = title + "\n" + "\n".join(t.get("value", "") for t in row.get("conversations", []))
        if "jarvis ai orchestrator" not in title.lower():
            hit_default = (not args.no_default_exclude) and bool(DEFAULT_COMPANY_EXCLUDE_RE.search(blob))
            hit_extra = bool(extra_re and extra_re.search(blob))
            if hit_default or hit_extra:
                excluded_company += 1
                continue
        if not args.keep_marathi and MARATHI_EXCLUDE_RE.search(blob):
            excluded_marathi += 1
            continue
        domain = classify_domain(row)
        if domain in excluded_domains:
            excluded_by_domain += 1
            continue
        row["domain"] = domain
        source_counts[str(row.get("source"))] += 1
        domain_counts[domain] += 1
        type_counts[str(row.get("data_type"))] += 1
        all_rows.append(row)

    total_skipped = gem_skip + chat_skip + agy_skip + cc_skip + cx_skip + cur_skip + git_skip + art_skip

    print("=== Detailed Personal + IDE + Project Dataset Summary ===")
    print(f"By source:           {dict(source_counts)}")
    print(f"By data_type:        {dict(type_counts)}")
    print(f"By domain:           {dict(domain_counts)}")
    print(f"Excluded (company):  {excluded_company}")
    print(f"Excluded (Marathi):  {excluded_marathi}")
    if excluded_by_domain:
        print(f"Excluded (domain):   {excluded_by_domain}")
    print(f"Repo context docs:   {len(context_docs)}")
    print(f"Total T1+T2 rows:    {len(all_rows)}")
    if total_skipped:
        print(f"Scrubbed/skipped:    {dict(total_skipped)}")

    if args.dry_run:
        print("Dry-run complete. Re-run without --dry-run to write output files.")
        return 0

    type1_rows = [r for r in all_rows if r.get("data_type") == "personal_ai_chats"]
    type2_rows = [r for r in all_rows if r.get("data_type") == "projects_engineering"]

    for fname, subset in (
        ("personal_sharegpt.jsonl", all_rows),
        ("type1_personal_ai_chats.jsonl", type1_rows),
        ("type2_projects_engineering.jsonl", type2_rows),
    ):
        fpath = args.out_dir / fname
        with fpath.open("w", encoding="utf-8") as fh:
            for row in subset:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"Wrote {fpath} ({len(subset)} rows)")

    context_out = args.out_dir / "repo_context.json"
    context_out.write_text(json.dumps(context_docs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {context_out} ({len(context_docs)} docs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
