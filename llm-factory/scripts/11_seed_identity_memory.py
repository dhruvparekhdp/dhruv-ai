"""Generate personal identity memory entries (for Jarvis EC2) and Q&A rows (for Track B v2 SFT)
from app/static/queue.json and verified repo project facts.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QUEUE_PATH = ROOT / "app" / "static" / "queue.json"
OUT_QA = ROOT / "llm-factory" / "data" / "processed" / "personal_identity_qa.jsonl"
OUT_MEM = ROOT / "llm-factory" / "data" / "processed" / "ec2_memories_seed.json"


def build_memories() -> list[dict[str, str]]:
    q = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
    claims = list((q.get("claims") or {}).values())
    queue_items = q.get("queue") or []

    # Group concise durable facts by topic so Jarvis memory stays high-signal and within scope caps.
    memories: list[dict[str, str]] = [
        {
            "scope": "user",
            "key": "identity.profile",
            "value": (
                "User is Dhruv Parekh (Mumbai, India). Senior full-stack engineer (~7 years exp) with B.Sc. in Computer Science "
                "and M.M.S. in Systems Management, transitioning into AI/ML engineering."
            ),
        },
        {
            "scope": "user",
            "key": "career.experience",
            "value": (
                "Dhruv currently works at VoloFin (Aston Processors, Mumbai) building trade-finance Sales, Credit, and Insurance "
                "Underwriting modules on Angular, Node.js, AWS, and MEAN stack (16.5 LPA). Previously at NSEIT where he architected "
                "the NSEIndia.com revamp. Targeting 3 Lakh/month (product company or global remote)."
            ),
        },
        {
            "scope": "user",
            "key": "business.ventures",
            "value": (
                "Dhruv is building Sthira Works (services agency for staffing, digital marketing, and WhatsApp AI automation, "
                "registered in his mother's name) and relaunching Saloni Collection (his mother's 15-year-old business) online."
            ),
        },
        {
            "scope": "user",
            "key": "projects.overview",
            "value": (
                "Active projects on dhruv-ai / personal workspace: (1) Jarvis / dhruv-ai: personal AI orchestrator with Track B "
                "fine-tuned Qwen3.5-9B brain on HF Spaces (dhruvdp/dhruv-ai) + Groq/Gemini fallback; (2) crypto-signal-engine: "
                "4h swing trading bot on Binance Futures with order-book wall veto and 2:1 R:R gate; (3) NSE-TRADE: Indian equity "
                "MIS/CNC trading system with SEBI margin & RBI policy risk gates; (4) DhruvScratchLLM / nanoGPT from scratch."
            ),
        },
        {
            "scope": "user",
            "key": "preferences.learning_and_style",
            "value": (
                "Dhruv prefers practical hands-on building over pure theory, likes building AI from scratch alongside production "
                "models, and expects concise, verified, technically accurate answers without fabrication."
            ),
        },
        {
            "scope": "project",
            "scope_key": "dhruv-ai",
            "key": "dhruv_ai.status",
            "value": (
                "dhruv-ai (Jarvis) runs on EC2 (52.62.37.4/jarvis/) with Neon Postgres telemetry/memory, Track B primary brain "
                "(dhruvdp/dhruv-ai-qwen35-9b on HF Spaces ZeroGPU) and Groq fallback, plus /llm/ live training dashboard."
            ),
        },
    ]

    # Add remaining unique claims/queue items cleanly under user scope
    seen_texts = {m["value"].lower() for m in memories}
    idx = 0
    for item in claims:
        txt = (item.get("text") or "").strip()
        if not txt or len(txt) < 12:
            continue
        low = txt.lower()
        if any(w in low for w in ("passcode", "password", "secret", "token", "assort")):
            continue
        if any(txt[:40].lower() in s for s in seen_texts):
            continue
        idx += 1
        memories.append({"scope": "user", "key": f"claim.{item.get('category', 'fact')}.{idx}", "value": txt})
        seen_texts.add(low)

    for j, item in enumerate(queue_items, 1):
        txt = (item.get("value") or "").strip()
        if not txt or len(txt) < 12:
            continue
        low = txt.lower()
        if any(txt[:40].lower() in s for s in seen_texts):
            continue
        memories.append({"scope": "user", "key": f"profile.fact.{j}", "value": txt})
        seen_texts.add(low)

    return memories


def build_qa_rows(memories: list[dict[str, str]]) -> list[dict]:
    qa_pairs = [
        ("Who is Dhruv Parekh?", memories[0]["value"] + " " + memories[1]["value"]),
        ("Who are you talking to and what is my background?", memories[0]["value"] + " " + memories[1]["value"]),
        ("What is Dhruv's current job and tech stack?", memories[1]["value"]),
        ("Where did Dhruv work before VoloFin?", "Dhruv previously worked at NSEIT, where he architected the NSEIndia.com revamp."),
        ("What are Dhruv's business ventures?", memories[2]["value"]),
        ("What is Saloni Collection and Sthira Works?", memories[2]["value"]),
        ("What recent projects and data do we have on dhruv-ai?", memories[3]["value"] + " " + memories[5]["value"]),
        ("What is dhruv-ai / Jarvis and how is it deployed?", memories[5]["value"]),
        ("What is Dhruv's crypto trading project?", "crypto-signal-engine is Dhruv's 4h swing trading system on Binance Futures using order-book wall veto and a 2:1 net R:R cost-floor gate, live on paper/test money targeting long-term compounding."),
        ("What is Dhruv's NSE trading project?", "NSE-TRADE is Dhruv's Indian equities MIS/CNC trading system with SEBI margin compliance, daily loss guards, and RBI policy day position-sizing/RSS headline filters."),
        ("What are Dhruv's education credentials?", "Dhruv Parekh holds a B.Sc. in Computer Science and an M.M.S. in Systems Management."),
        ("What are Dhruv's career and compensation goals?", "Dhruv currently earns 16.5 LPA at VoloFin and is targeting a minimum of 3 Lakh/month (INR or USD equivalent) in a product company or global remote AI/full-stack role."),
    ]
    rows: list[dict] = []
    for i, (q, a) in enumerate(qa_pairs, 1):
        rows.append(
            {
                "id": f"idqa-{i:04d}",
                "data_type": "personal_identity",
                "domain": "personal_misc",
                "source": "queue_json_seed",
                "conversations": [
                    {"from": "human", "value": q},
                    {"from": "gpt", "value": f"<think>\nRecall verified personal context about Dhruv Parekh and his active projects.\n</think>\n\n{a}"},
                ],
            }
        )
    # Also add individual memory facts as direct Q&A rows
    for k, m in enumerate(memories[6:], len(qa_pairs) + 1):
        rows.append(
            {
                "id": f"idqa-{k:04d}",
                "data_type": "personal_identity",
                "domain": "personal_misc",
                "source": "queue_json_seed",
                "conversations": [
                    {"from": "human", "value": f"What should you remember about Dhruv regarding {m['key'].replace('.', ' ')}?"},
                    {"from": "gpt", "value": m["value"]},
                ],
            }
        )
    return rows


def main() -> None:
    memories = build_memories()
    qa_rows = build_qa_rows(memories)
    OUT_MEM.parent.mkdir(parents=True, exist_ok=True)
    OUT_MEM.write_text(json.dumps(memories, indent=2, ensure_ascii=False), encoding="utf-8")
    with OUT_QA.open("w", encoding="utf-8") as f:
        for r in qa_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(memories)} memory entries -> {OUT_MEM}")
    print(f"Wrote {len(qa_rows)} identity Q&A rows -> {OUT_QA}")


if __name__ == "__main__":
    main()
