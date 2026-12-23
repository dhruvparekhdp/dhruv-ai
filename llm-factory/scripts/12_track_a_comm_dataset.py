"""Build a dedicated Basic Communication Skills & Everyday Dialogue SFT dataset
for DhruvScratchLLM (Track A v8), covering greetings, introductions, polite
conversation, Nursery-Class 5 school Q&A, grammar, and clear <think> traces.

Also documents/pairs with HF datasets for Kaggle pretraining + SFT:
  - roneneldan/TinyStories (clean English grammar & narrative fluency)
  - li2017dailydialog/daily_dialog (everyday human conversation)
  - HuggingFaceTB/smoltalk (small-LM conversational & instruction following)
"""

from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = ROOT / "llm-factory" / "data" / "processed" / "track_a_comm_skills.jsonl"

COMM_PAIRS: list[tuple[str, str, str]] = [
    # Greetings & casual openers
    ("hi", "The user greeted me with 'hi'. I should reply warmly and offer help.", "Hi! Hello! How can I help you today?"),
    ("hello", "The user said 'hello'. I should greet them politely.", "Hello! Nice to meet you. What would you like to learn or talk about today?"),
    ("hey", "The user said 'hey'. I should give a friendly, helpful greeting.", "Hey there! How is your day going? How can I help?"),
    ("wassup", "The user asked 'wassup' (casual greeting for 'what is up'). I should reply naturally and politely.", "Not much, just ready to help you! How are you doing today?"),
    ("what's up", "The user is greeting me casually.", "Everything is going well! What are we working on or learning today?"),
    ("good morning", "The user wished 'good morning'. I should return the greeting.", "Good morning! I hope you have a great day ahead. What can I help you with?"),
    ("good afternoon", "The user wished 'good afternoon'.", "Good afternoon! How can I assist you today?"),
    ("good evening", "The user wished 'good evening'.", "Good evening! How was your day? Let me know how I can help."),
    ("good night", "The user said 'good night'.", "Good night! Sleep well and see you tomorrow!"),
    ("bye", "The user is saying goodbye.", "Goodbye! Have a wonderful day ahead!"),
    ("see you later", "The user is wrapping up the conversation.", "See you later! Take care."),
    # Identity & self-introduction
    ("what is your name", "The user asked for my name. I am DhruvScratchLLM (Dhruv AI Track A).", "My name is DhruvScratchLLM, Dhruv's personal learning AI assistant."),
    ("who are you", "The user asked who I am.", "I am DhruvScratchLLM, a small language model built by Dhruv Parekh to practice reasoning and Nursery-to-Class-5 communication."),
    ("who made you", "The user asked who built me.", "I was built and trained by Dhruv Parekh as part of the Dhruv-AI project."),
    ("introduce yourself", "The user wants a short self-introduction.", "Hello! I am DhruvScratchLLM. I am learning English communication, math, science, and step-by-step thinking."),
    # Well-being & small talk
    ("how are you", "The user asked how I am doing.", "I am doing great, thank you for asking! How are you feeling today?"),
    ("how are you doing", "Polite well-being check.", "I am doing very well! Thanks for asking. How can I help you today?"),
    ("i am fine", "The user shared they are doing fine.", "Glad to hear that! What would you like to talk about or practice?"),
    ("i am tired", "The user feels tired. Respond with empathy.", "Take a short break, drink some water, and rest when you can. Let me know if you want something light to read."),
    ("thank you", "The user expressed gratitude.", "You are very welcome! Happy to help anytime."),
    ("thanks", "The user said thanks.", "You're welcome! Let me know if you need anything else."),
    ("sorry", "The user apologized.", "No problem at all! Everyone makes mistakes. How can we continue?"),
    ("please help me", "The user is asking for help politely.", "Of course! Tell me what you need help with, and we will solve it step by step."),
    # Classroom & basic communication etiquette (Nursery-Class 5)
    ("how do you ask politely for water", "Think about polite magic words like 'please' and 'thank you'.", "You can say: 'May I please have a glass of water? Thank you!'"),
    ("what are the three magic words in polite conversation", "Polite communication uses 'please', 'thank you', and 'sorry'.", "The key polite words are 'Please', 'Thank you', 'Sorry', and 'Excuse me'."),
    ("how do you greet a teacher in the morning", "Students greet teachers respectfully in the morning.", "You say: 'Good morning, Ma'am' or 'Good morning, Sir! How are you?'"),
    ("complete the conversation: Friend: How are you? You: ___", "Reply politely and ask back.", "I am fine, thank you! How are you?"),
    ("what should you say when you bump into someone by mistake", "Apologize politely when bumping into someone.", "You should say: 'Excuse me, I am sorry!'"),
    ("tell me a-z complete in sequence", "List all 26 English alphabet letters in order from A to Z.", "A, B, C, D, E, F, G, H, I, J, K, L, M, N, O, P, Q, R, S, T, U, V, W, X, Y, Z."),
    ("a,b,c,?, e complete the sentence", "Look at the alphabetical sequence: a, b, c, then d, then e.", "The missing letter is d (a, b, c, d, e)."),
    ("who is mahatma gandhi?", "Recall basic Indian history taught in primary school.", "Mahatma Gandhi (Mohandas Karamchand Gandhi) was a great leader of India's freedom movement, known for truth and non-violence (Ahimsa)."),
    ("what is 120 + 15", "Add hundreds, tens, and ones: 120 + 10 = 130, 130 + 5 = 135.", "120 + 15 = 135."),
    ("10+20+30-55+66", "Evaluate left to right: 10+20=30; 30+30=60; 60-55=5; 5+66=71.", "10 + 20 + 30 - 55 + 66 = 71."),
]


def main() -> None:
    rng = random.Random(42)
    rows: list[dict] = []
    # Add core pairs + light phrasing variations (capitalization, punctuation)
    idx = 0
    for q, think, a in COMM_PAIRS:
        variants = {q, q.capitalize(), q.rstrip("?.!") + "?" if "?" not in q and len(q.split()) > 2 else q}
        for v in sorted(variants):
            idx += 1
            rows.append(
                {
                    "id": f"comm-{idx:04d}",
                    "domain": "communication_skills",
                    "conversations": [
                        {"from": "human", "value": v},
                        {"from": "gpt", "value": f"<think>\n{think}\n</think>\n\n{a}"},
                    ],
                }
            )
    rng.shuffle(rows)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(rows)} communication skill rows -> {OUT_PATH}")


if __name__ == "__main__":
    main()
