"""Scrub noisy, duplicate, bot-log, image-gen, and ambiguous rows from Track B dataset.

Reads all_3_types_combined.jsonl and emits clean production artifacts:
- data/processed/dhruv_production_clean.jsonl (strictly cleaned Type 1 + Type 2)
- data/processed/track_b_cleanup_audit.md (itemized summary of dropped/trimmed rows)
- Syncs clean JSONL into data/hf_dataset/data/dhruv_production_clean.jsonl

Usage:
    python llm-factory/scripts/10_clean_datasets.py
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

FACTORY_DIR = Path(__file__).resolve().parents[1]
HF_DATA_DIR = FACTORY_DIR / "data" / "hf_dataset" / "data"
PROCESSED_DIR = FACTORY_DIR / "data" / "processed"

CONTEXTLESS_TRIGGERS = {
    "yes please",
    "start research",
    "edit the research plan",
    "show preview",
    "low cost",
    "start",
    "continue",
    "try again",
    "retry",
    "check again",
    "why?",
    "error",
    "eta?",
    "done, ran it",
    "access given",
    "delete done",
    "login done",
    "now check, logged in",
    "make it little short",
    "help me get started",
    "implement the changes",
    "answer for this",
    "one more issue",
    "complete the test",
    "yes start",
    "test",
    "what is state in ss",
    "find correct answer",
    "prepare one line",
    "deploy",
    "push to main",
    "raise pr for now",
    "and start raising pr's",
    "1 minut testing",
    "create cursor prompt",
    "15000",
    "mandal",
    "tower",
    "construction",
    "windows 89",
    "bl bicknell v erel",
    "se baez v ti droguet",
    "an ilagan v l broady",
    "pooja singh",
    "raja raja",
    "bublik v struff",
    "bublik v tsitsipas",
    "prado angelo vs seggerman",
}

HARNESS_PREFIXES = (
    "the following is the codex agent history added since your last approval assessment",
    "this session is being continued from a previous conversation",
    "the app was quit while you were working",
    "<original_task>",
    "base directory for this skill:",
    "## page contract",
    "<system_notification>",
    "[image: original ",
    "draft the specification document for: ---",
)

MAX_CONV_CHARS = 16000


def _drop_reason(row: dict[str, Any]) -> str | None:
    if row.get("data_type") == "track_a_curriculum":
        return "track_a_curriculum_isolation"

    src = str(row.get("source") or "")
    title = str(row.get("title") or "")
    convs = row.get("conversations") or []
    if not convs:
        return "empty_conversations"

    h0 = str(convs[0].get("value") or "").strip()
    h0_low = h0.lower()
    full_low = "\n".join(str(c.get("value") or "") for c in convs).lower()

    if "guardian review" in title.lower() or h0_low.startswith(HARNESS_PREFIXES[0]):
        return "codex_guardian_approval_json"
    if any(h0_low.startswith(p) for p in HARNESS_PREFIXES[1:]):
        return "agent_harness_or_compaction_stub"
    if "assort" in full_low:
        return "residual_assort_company_ref"
    if row.get("domain") == "image_video_media":
        return "image_video_media_prompt"
    if "migrations/versions/" in title:
        return "alembic_migration_boilerplate"
    if src == "git:dhruvparekh.in" and "resume:" not in title.lower():
        return "portfolio_navratri_or_upload_commit"
    if " ".join(h0_low.split()) in CONTEXTLESS_TRIGGERS:
        return "contextless_trigger_or_oneoff"
    if row.get("domain") == "personal_misc" and any(
        s in title.lower() for s in ("bublik v", "prado angelo", "numerology", "cargo hold")
    ):
        return "oneoff_non_company_trivia"
    return None


def _trim_conversation(
    convs: list[dict[str, str]], max_chars: int = MAX_CONV_CHARS
) -> tuple[list[dict[str, str]], bool]:
    """Keep conversations inside max_chars (~4096 tokens) preserving turn boundaries cleanly."""
    total = sum(len(str(c.get("value") or "")) for c in convs)
    if total <= max_chars:
        return convs, False

    kept: list[dict[str, str]] = []
    remaining = max_chars
    for idx, turn in enumerate(convs):
        val = str(turn.get("value") or "")
        if len(val) <= remaining:
            kept.append({"from": turn["from"], "value": val})
            remaining -= len(val)
        else:
            if idx == 0 or remaining >= 1200:
                budget = max(800, remaining - 30)
                kept.append({"from": turn["from"], "value": val[:budget].rstrip() + "\n...[trimmed]"})
            break
    # Ensure ending turn is assistant when possible
    if len(kept) >= 2 and kept[-1]["from"] != "gpt":
        kept.pop()
    return kept, True


def clean_track_b_dataset(in_path: Path, out_path: Path, audit_path: Path) -> dict[str, Any]:
    raw_rows = [json.loads(line) for line in in_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    drop_counts: Counter[str] = Counter()
    dropped_examples: dict[str, list[str]] = {}
    candidates: list[dict[str, Any]] = []

    for r in raw_rows:
        reason = _drop_reason(r)
        if reason:
            drop_counts[reason] += 1
            dropped_examples.setdefault(reason, []).append(
                f"{r.get('id')} ({r.get('source')}): {str(r.get('title'))[:65]}"
            )
            continue
        candidates.append(r)

    # Deduplicate repeated threads (keep richest/longest conversation per normalized opening turn)
    best_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    ordered_keys: list[tuple[str, str]] = []
    dedup_dropped = 0
    for r in candidates:
        convs = r.get("conversations") or []
        h0_norm = " ".join(str(convs[0].get("value") or "").lower().split())[:160]
        agent_srcs = {"codex", "claude_code", "cursor", "antigravity"}
        src_bucket = "agent" if r.get("source") in agent_srcs else str(r.get("source"))
        key = (src_bucket, h0_norm)
        cur_len = sum(len(str(c.get("value") or "")) for c in convs)
        if key not in best_by_key:
            best_by_key[key] = r
            ordered_keys.append(key)
        else:
            dedup_dropped += 1
            prev = best_by_key[key]
            prev_len = sum(len(str(c.get("value") or "")) for c in (prev.get("conversations") or []))
            if cur_len > prev_len:
                best_by_key[key] = r
    if dedup_dropped:
        drop_counts["duplicate_thread_clones"] = dedup_dropped

    trimmed_count = 0
    cleaned_rows: list[dict[str, Any]] = []
    for key in ordered_keys:
        row = dict(best_by_key[key])
        trimmed_convs, did_trim = _trim_conversation(row["conversations"])
        if did_trim:
            trimmed_count += 1
        row["conversations"] = trimmed_convs
        row["char_count"] = sum(len(str(c.get("value") or "")) for c in trimmed_convs)
        cleaned_rows.append(row)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for row in cleaned_rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    size_mb = round(out_path.stat().st_size / (1024 * 1024), 2)
    summary = {
        "input_rows": len(raw_rows),
        "clean_rows": len(cleaned_rows),
        "removed_rows": len(raw_rows) - len(cleaned_rows),
        "trimmed_long_rows": trimmed_count,
        "clean_mb": size_mb,
        "drop_breakdown": dict(drop_counts),
        "by_data_type": dict(Counter(r.get("data_type") for r in cleaned_rows)),
        "by_source": dict(Counter(r.get("source") for r in cleaned_rows)),
    }

    lines = [
        "# Track B Production Dataset Cleanup Audit",
        "",
        f"- **Input:** `{len(raw_rows)}` rows (`all_3_types_combined.jsonl`)",
        f"- **Cleaned Output:** `{len(cleaned_rows)}` rows (`{size_mb:.2f} MB`) -> `{out_path.name}`",
        (
            f"- **Total Removed:** `{len(raw_rows) - len(cleaned_rows)}` rows | "
            f"Trimmed `>16K` chars: `{trimmed_count}` rows"
        ),
        "",
        "## Removal Breakdown",
        "| Reason | Removed Count | Sample Entries |",
        "|---|---:|---|",
    ]
    for reason, cnt in drop_counts.most_common():
        ex = "; ".join(dropped_examples.get(reason, ["(exact prompt clone)"]))[:120]
        lines.append(f"| `{reason}` | {cnt} | `{ex}` |")

    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[ok] Track B cleaned: {len(raw_rows)} -> {len(cleaned_rows)} rows ({size_mb:.2f} MB)")
    print(f"[ok] Breakdown: {dict(drop_counts)}")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HF_DATA_DIR / "all_3_types_combined.jsonl")
    parser.add_argument("--out", type=Path, default=PROCESSED_DIR / "dhruv_production_clean.jsonl")
    parser.add_argument("--hf-out", type=Path, default=HF_DATA_DIR / "dhruv_production_clean.jsonl")
    parser.add_argument("--audit", type=Path, default=PROCESSED_DIR / "track_b_cleanup_audit.md")
    args = parser.parse_args(argv)

    clean_track_b_dataset(args.input, args.out, args.audit)
    if args.hf_out and args.hf_out != args.out:
        args.hf_out.write_bytes(args.out.read_bytes())
        print(f"[ok] Mirrored clean JSONL -> {args.hf_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
