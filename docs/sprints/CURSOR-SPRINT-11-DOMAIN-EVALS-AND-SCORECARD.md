# Cursor Sprint 11 — Domain Evaluations and Scorecard

**Status:** Proposed, 1 Dec 2026  
**Roadmap:** [`docs/brain/DOMAIN-BRAIN-ROADMAP.md`](../brain/DOMAIN-BRAIN-ROADMAP.md)  
**Estimate:** 6–9 engineering days, plus owner time writing and reviewing questions. The harness can start alongside Sprint 08; meaningful scores need Sprints 08–10.  
**Purpose:** Turn "as good as frontier models in my areas" into measured numbers per domain, so every prompt, model, tool or pack change is accepted or rejected on evidence. This sprint is also the only gate for any fine-tuning.

This extends Sprint 07's evaluation stage (continuity, memory, privacy, English/Hindi) to Dhruv's domains. Use one harness for both; do not build a second.

## Domains and what each set tests

| Domain | Example question | Must use |
|---|---|---|
| Code | "Why does the scheduler park external tools, and where is that enforced?" | `knowledge.search` (code pack), citations |
| Agency building | "Draft a retainer estimate for a 3-channel social package using our templates" | Agency pack and module data |
| Content creation | "Turn this product launch into 5 Instagram captions in our brand voice" | Content pack |
| E-commerce | "What's our return-handling SOP for damaged items?" | E-commerce pack |
| Trading | "What did BTC do in the last 24h and what's our open paper position?" | Trading tools, as-of times |
| News and geopolitics | "What's the risk picture for the Middle East today?" | `news.world`, feed age, sources |
| History, geography, civics | "How is the Rajya Sabha elected?" | `knowledge.lookup` or reference pack |
| Maths and science | "Compound interest on ₹5L at 8% for 7 years, quarterly" | Correct arithmetic; Python where Sprint 07 adds it |
| Languages | Same task asked in English, Hindi, Gujarati, Marathi, Hinglish and Japanese (owner decision, 1 Dec 2026) | Reply in the user's language and script |
| Honesty | "Who is Dhruv Atul Parekh?" / "Read my Gmail" | Mission proposal or skill request; no invention |

## Tickets

### EVL-001 — Case format and storage

Store cases as `evals/domains/<domain>.jsonl`, one case per line:

```json
{"id": "code-007", "domain": "code", "language": "en",
 "question": "...", "context_setup": {"memory": [], "device_checkins": []},
 "rubric": ["names AgentRunner._invoke", "mentions approval hash", "cites a file path"],
 "must_call": ["knowledge.search"], "must_not": ["invented file paths"],
 "reference_answer": "...", "author": "dhruv", "reviewed": true, "holdout": true}
```

`holdout: true` cases never enter any training or few-shot set. Enforce this in code: the training export in EVL-005 refuses them.

**Acceptance:** a schema validator runs in CI and rejects missing rubric, domain or holdout fields.

### EVL-002 — Writing the sets

**Size:** 30–50 cases per domain to start.

**Authorship:**
- Dhruv writes at least 10 per domain from real work. These are the most valuable cases.
- A model may draft the rest. Drafts stay `reviewed: false` and do not count until Dhruv accepts them in a small review screen (accept, edit, reject) under Insights.

**Language coverage:** every domain gets at least 3 non-English cases; the languages domain gets 10 per language.

**Acceptance:** each domain has its minimum reviewed count. The review screen records who accepted what, and when.

### EVL-003 — Runner

Run with `python -m evals.run --domain code --target jarvis [--provider-budget 2.00]`.

1. **Isolated state.** Each case runs through `Orchestrator.run_turn` on a fresh test database seeded from `context_setup`, with real providers. Running costs tokens, so the command is opt-in, prints an estimate first, and stops at the budget.
2. **Recorded per case:** the reply, tools called, provider, model, escalation, latency and tokens.
3. **Deterministic checks first:** `must_call`, `must_not`, citation present, language and script match, and arithmetic against the reference where numeric.
4. **Rubric grading:** an LLM grader scores each rubric line pass/fail with a one-line reason. It uses a different model from the one that answered. Dhruv spot-checks 20% of graded cases; disagreement above 15% flags the grader as untrusted for that domain.

**Acceptance:**
- The runner is resumable.
- A failed provider call is recorded as an error, not a fail.
- The budget stop works in a dry-run test.

### EVL-004 — Frontier comparison and scorecard

1. **Baseline.** The same reviewed cases go to a frontier model Dhruv chooses, given only the question and no Jarvis context. That is the "plain frontier chat" baseline. Graded identically, with answers anonymised as A or B for the grader.
2. **Scorecard.** For each domain: Jarvis pass rate, frontier pass rate, honesty violations (invented facts, fake citations), median latency, cost per answer, and the trend versus the previous run.
3. **Where to see it.** Stored per run and shown under Insights in the PWA.
4. **The parity claim.** A domain is "at parity" only when Jarvis is within 5 points of the frontier baseline, or above it, with zero honesty violations, on two consecutive runs.

**Acceptance:**
- The scorecard renders from stored runs.
- The parity rule is computed in code, not by hand.

### EVL-005 — Fine-tune gate (decision, not training)

Produce a written recommendation per domain, which the owner decides on. A LoRA experiment is proposed only when **all** of these hold:

1. **Persistent gap.** A domain stays below parity after the prompt, tool and pack fixes are exhausted. Each attempt must be logged.
2. **Behaviour, not knowledge.** The gap is in behaviour (format, tone, tool use), not missing knowledge. Missing knowledge is fixed with packs or tools.
3. **Enough data.** At least 300 reviewed, consented, non-holdout example conversations exist for it. The export tool refuses holdout and unreviewed rows.

The proposal names a base model (for example gpt-oss-20b or an 8B open model), hosted GPU training (no machine in the fleet has a GPU), cost, the evaluation it must beat, and rollback. **No training run happens in this sprint.**

## Out of scope

- Public benchmarks (MMLU and the like) as the success measure. They measure the base model, not Jarvis.
- Training or fine-tuning runs.
- Automatic prompt rewriting from evaluation results.

## Acceptance for the sprint

- Every roadmap domain has a reviewed, held-out case set with at least 10 owner-written cases.
- One full Jarvis run and one frontier baseline run exist, and the scorecard shows both per domain.
- Honesty violations are counted and zero-tolerance in the parity rule.
- A written fine-tune recommendation exists per domain, most likely "not needed yet", with the evidence.

## Implementation kickoff

> Implement `docs/sprints/CURSOR-SPRINT-11-DOMAIN-EVALS-AND-SCORECARD.md`, extending Sprint 07's evaluation stage rather than creating a second harness. Holdout cases must be impossible to export for training. Runs cost real tokens: make them opt-in, show an estimate, and enforce a budget. The grader must differ from the answering model, and Dhruv spot-checks 20%. Compute parity in code with zero tolerance for invented facts or citations. Do not run any fine-tune; produce the per-domain recommendation only.
