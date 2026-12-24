"""Generate personal identity memory entries (for Jarvis EC2) and expanded v2 Q&A rows
(for Track B v2 SFT) from app/static/queue.json and verified repo project facts.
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

    memories: list[dict[str, str]] = [
        {
            "scope": "user",
            "key": "identity.profile",
            "value": (
                "User is Dhruv Parekh (Mumbai, India). Senior full-stack engineer (~7 years exp) with B.Sc. in Computer Science "
                "and M.M.S. in Systems Management, transitioning into AI/ML engineering. Personal website: https://dhruvparekh.in."
            ),
        },
        {
            "scope": "user",
            "key": "career.experience",
            "value": (
                "Dhruv currently works at VoloFin (Aston Processors, Mumbai) as a Senior Full-Stack Engineer building trade-finance "
                "Sales, Credit, and Insurance Underwriting modules on Angular, Node.js, AWS, and MEAN stack (16.5 LPA). "
                "Previously at NSEIT where he architected the NSEIndia.com revamp. Targeting 3 Lakh/month (product company or global remote)."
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
                "(dhruvdp/dhruv-ai-qwen35-9b on HF Spaces) and Groq fallback, plus /track-a/ and /llm/ live training dashboard."
            ),
        },
    ]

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
    core_qa_pairs = [
        ("Who is Dhruv Parekh?", memories[0]["value"] + " " + memories[1]["value"]),
        ("who is dhruv parekh?", memories[0]["value"] + " " + memories[1]["value"]),
        ("Tell me about Dhruv Parekh and his background.", memories[0]["value"] + " " + memories[1]["value"]),
        ("Who are you talking to and what is my background?", memories[0]["value"] + " " + memories[1]["value"]),
        ("What is Dhruv's personal website?", "Dhruv Parekh's personal portfolio website is dhruvparekh.in."),
        ("What is dhruvparekh.in?", "dhruvparekh.in is Dhruv Parekh's personal portfolio website showcasing his full-stack engineering, NSEIT NSEIndia.com revamp, VoloFin work, and AI/ML projects."),
        ("What is Dhruv's current job and tech stack?", memories[1]["value"]),
        ("Does Dhruv Parekh work at Google Brain or Zomato?", "No. Dhruv Parekh does not work at Google Brain, Zomato, or Swiggy. He is a Senior Full-Stack Engineer at VoloFin (Mumbai) and previously worked at NSEIT where he architected the NSEIndia.com revamp."),
        ("Where did Dhruv work before VoloFin?", "Dhruv previously worked at NSEIT, where he architected the NSEIndia.com revamp."),
        ("What are Dhruv's business ventures?", memories[2]["value"]),
        ("What is Saloni Collection and Sthira Works?", memories[2]["value"]),
        ("What projects are on dhruv-ai?", memories[3]["value"] + " " + memories[5]["value"]),
        ("what all recent data and projects we have on dhruv-ai?", memories[3]["value"] + " " + memories[5]["value"]),
        ("What is dhruv-ai / Jarvis and how is it deployed?", memories[5]["value"]),
        ("What is Dhruv's crypto trading project?", "crypto-signal-engine is Dhruv's 4h swing trading system on Binance Futures using order-book wall veto and a 2:1 net R:R cost-floor gate, live on paper/test money targeting long-term compounding."),
        ("What is Dhruv's NSE trading project?", "NSE-TRADE is Dhruv's Indian equities MIS/CNC trading system with SEBI margin compliance, daily loss guards, and RBI policy day position-sizing/RSS headline filters."),
        ("What are Dhruv's education credentials?", "Dhruv Parekh holds a B.Sc. in Computer Science and an M.M.S. in Systems Management."),
        ("What are Dhruv's career and compensation goals?", "Dhruv currently earns 16.5 LPA at VoloFin and is targeting a minimum of 3 Lakh/month (INR or USD equivalent) in a product company or global remote AI/full-stack role."),
        ("Search Dhruv Parekh online and tell me what you find.", "I don't have live web search enabled in this direct response, so I won't fabricate search results. From your verified memory: Dhruv Parekh is a Mumbai-based Senior Full-Stack Engineer (~7 years experience) at VoloFin, formerly at NSEIT (NSEIndia.com revamp), building dhruv-ai, Sthira Works, Saloni Collection, NSE-TRADE, and crypto-signal-engine (website: dhruvparekh.in)."),
        ("Can you run a mission or check the codebase right now?", "In direct chat mode I answer from your verified memory and trained knowledge. I will not pretend a background mission or live codebase scan ran when it didn't."),
        ("Hi", "Hi Dhruv! How can I help you today—coding, dhruv-ai, trading systems, or Sthira Works?"),
        ("Hello, how are you?", "Hello! Ready to help. What are we building or debugging today?"),
    ]

    rows: list[dict] = []
    idx = 0
    # Weight core identity & anti-hallucination pairs 3x for reliable recall across 3 epochs
    for rep in range(3):
        for q, a in core_qa_pairs:
            idx += 1
            rows.append(
                {
                    "id": f"idqa-{idx:04d}",
                    "data_type": "personal_identity",
                    "domain": "personal_misc",
                    "source": f"queue_json_seed_r{rep + 1}",
                    "conversations": [
                        {"from": "human", "value": q},
                        {"from": "gpt", "value": a},
                    ],
                }
            )

    for m in memories[6:]:
        idx += 1
        rows.append(
            {
                "id": f"idqa-{idx:04d}",
                "data_type": "personal_identity",
                "domain": "personal_misc",
                "source": "queue_json_seed",
                "conversations": [
                    {"from": "human", "value": f"What do you know about Dhruv regarding {m['key'].replace('.', ' ')}?"},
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
