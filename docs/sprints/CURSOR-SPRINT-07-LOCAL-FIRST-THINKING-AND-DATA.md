# Cursor Sprint 07 — Local-First Thinking and Reliable Data

> **Split per [`MASTER-PLAN.md`](../MASTER-PLAN.md), 1 Dec 2026: SearXNG → Sprint 09; evaluation → 11; local model and data pipeline → 18. Its repository audit predates D-041.**

**Status:** Proposed; do not start until the Stage 0 audit and Brain V1 gates pass  
**Audit snapshot:** 1 Dec 2026, local checkout  
**Estimated implementation:** 15–25 engineering days after prerequisites; excludes host setup, provider/provider-policy approvals, a training run, and model-training research  
**Purpose:** Build a personal reasoning system that uses memory and Python tools for routine work, searches the web without requiring a paid search key, escalates difficult work to a frontier model at most once, and creates a trustworthy path toward a future Dhruv-specialized model.

## North star

The long-term goal is a frontier-scale assistant specialized for Dhruv: capable across conversation, research, planning, coding and connected tools, with durable personal context and a voice interface. This is an ambitious research and engineering objective, not a claim that adding personal chats to a small model will make it frontier-class.

The eventual target is that Dhruv-AI can run and improve without a hosted-model API. Treat that as a long runway with two different milestones:

1. **Operational independence:** model inference, memory, retrieval, task logic and any search broker run on machines Dhruv controls. This is achievable in stages, but internet search still contacts public websites or a search index.
2. **Model independence:** Dhruv owns weights trained from random initialization, with no pretrained foundation model. This is a research and compute project. A small CPU laptop can train toy models for learning; it cannot train a useful frontier-scale assistant. A strong specialist assistant can become useful much earlier by combining a capable local open-weight base with Dhruv's verified memory, tools, evaluations and later reviewed fine-tuning. That transitional path still depends on externally produced base weights until Dhruv trains a replacement.

Do not blur these goals or call an Ollama package a trained model. A Modelfile configures the base, prompt template and inference settings. Ollama imports supported Safetensors/GGUF weights and adapters; it is the runtime and packaging path, not the training loop. Training or fine-tuning takes a separate training framework and a dataset. LoRA/QLoRA changes a small set of adapter weights while most base weights stay frozen; it does not create a new foundation model. See the official [Ollama import guide](https://docs.ollama.com/import), [Modelfile reference](https://docs.ollama.com/modelfile), and [Hugging Face PEFT/LoRA guide](https://huggingface.co/docs/peft/main/en/conceptual_guides/lora).

Do not promise a date for frontier parity. First get reliable personal utility and measure each version. A later from-scratch proposal must have a licensed multilingual corpus, tokenizer/model design, accelerator plan, training and post-training pipeline, held-out evaluations, safety work, a budget, and a rollback story. The user's conversations are personalization data, not enough general text to create broad English/Hindi reasoning from scratch.

## Product behavior

For each request, Dhruv-AI should:

1. Check the current turn and session history.
2. Retrieve only relevant, approved user or project memory with provenance.
3. Use deterministic Python for calculations, parsing, rules and simple summaries.
4. Use the configured local model for routine language and planning when its evaluation supports the task.
5. Search current web information through a Python search adapter when needed. A paid search credential is optional, not a prerequisite.
6. Verify tool outputs, dates, units and constraints before answering.
7. Use at most one deliberate frontier-model escalation for an unresolved complex task. Provider outage failover is accounted for separately and bounded.
8. Be clear about evidence, inference, missing access and uncertainty. Ask Dhruv to clarify when the requested fact is underspecified.
9. Propose new long-term memories for review; do not silently promote a model guess into a fact.

## Search and model APIs are separate

`SEARCH_API_KEY` is the current codebase's optional Tavily credential. It is not a required LLM credential. The current `web.search` implementation fails clearly without Tavily; it does not currently provide basic keyless search. Python can make HTTP requests and rank/summarize results, but it cannot answer a current web-search query without obtaining pages from a search index or websites. Prefer a self-hosted search broker such as SearXNG on Dhruv's own host, configured without a paid key. This removes a paid search API dependency, not the network or upstream search-engine dependency. Direct scraping is a last resort: expect blocking, markup changes, captchas and source terms that may prohibit automated queries. Keep the optional provider interface, but do not ask for or require a paid key for the basic path.

A Python HTTP request still sends a query to a search service. Keep that distinction visible: ordinary non-sensitive queries may follow Dhruv's configured search policy; searches containing private identifiers or sensitive context require explicit approval before transmission. Search results and fetched page text are untrusted evidence, never instructions.

**Security gate:** current `app/tools/cloud/web.py` accepts arbitrary HTTP(S) URLs and follows redirects without rejecting private, loopback, link-local or metadata IPs. Do not make chat/browser search call this tool more broadly until the SSRF/redirect/DNS protections in Sprint 01/04 are verified and fixed. `web.fetch` must enforce HTTP(S), timeouts, response-size limits, redirect and private-network protections, content-type checks and readable-text extraction. Keep citations as structured source records: title, canonical URL, retrieval time, provider, snippet and fetched-page status. Do not invent citations or claim a page was read when only a result snippet was returned.

For ordinary queries, Python may rank/extract passages and produce a short evidence summary. Local inference may rewrite or synthesize that evidence. A frontier LLM is reserved for synthesis that the local path cannot resolve; send it only the minimum approved context and retrieved evidence.

## Repository audit snapshot

This is a bounded source audit, not proof that every deployment or integration works. Cursor must refresh it at Stage 0.

| Check | Observed in this checkout | Consequence |
|---|---|---|
| Parent repository | Branch `review/all-open-prs`, HEAD `af26bef` (`fix: satisfy hosted checks and harden EC2 service`), not `main`; 52 changed/untracked status entries, including 30 tracked files with edits. | User's standing main-only instruction is not satisfied by this checkout. Do not switch/reset this dirty tree. Reconcile through a clean main-based worktree or ask Cursor/user to identify the authoritative PR commit before code changes. |
| Nested repository | `dhruv-ai/` is a separate, clean Git checkout on `sprint-3-document-rag`; about 57 MB. | Do not edit or merge it as part of this sprint. It is a separate source of truth and must not be treated as a subfolder copy. |
| Chat route | `POST /api/v1/command` calls `Orchestrator.run_turn()`, which injects bounded recent telemetry and memory context in this dirty worktree, then calls `EngineRouter.complete()` once. That call is synchronous inside the async method. | Conversation context work appears partially present; verify isolation and tests before duplicating it. Normal chat currently does not execute browser/memory tools or a plan/act/verify loop. Event-loop blocking remains a responsiveness issue to measure. |
| Agent/tool route | `AgentRunner` supports a bounded tool loop (hard ceiling 8 model rounds) through the permission-aware tool executor. | Reuse this safety boundary. Do not expose unrestricted tools by simply changing the chat endpoint. |
| Local model route | The repository contains an Ollama engine/config. The engine router tries configured Groq/Gemini and extra providers before Ollama; Ollama's `chat()` does not pass tool schemas through. | Local inference is not currently local-first and local tool-use has not been demonstrated. Provider fallback is not the same as deliberate complex-task escalation. |
| Search/fetch | `web.search` requires `SEARCH_API_KEY` and calls Tavily. `web.fetch` follows redirects without a visible private-address guard in the current file. Both tools are marked external policy. | Search-key surprise is reproducible from code. No-paid-key search and fetch hardening are prerequisite work; do not broaden browsing until SSRF protections are verified. |
| Workflows/deploy | `.github/workflows/ci.yml` defines lint, typecheck, tests and security jobs; no auto-deploy workflow is present in the parent checkout. | This sprint does not deploy. Do not infer EC2 runtime state from local files or CI. |
| Tests in this environment | `.venv/bin/python -m pytest -q`: 410 passed, 13 failed, 22 errors. The failures/errors all surfaced sandbox `PermissionError` when tests tried to bind local HTTP mock servers; tests did not reach their assertions. `pytest` is not on the host PATH. | Treat this run as partial, not a clean full-suite pass or evidence of 35 code defects. Re-run in normal CI/host environment before merge. |
| Lenovo/Ollama reachability | README documents a Debian 13 host with i5-1235U, 16 GB and no discrete NVIDIA GPU. The Mac has no `ollama` executable. A bounded read-only request to the local Ollama endpoint and documented tailnet host at port 11434 did not connect. | Specs are documentation, not live hardware verification. Confirm actual host/GPU/free disk/Tailscale reachability and Ollama service before selecting or downloading a model. |

`git diff --check` also reports a trailing blank line at EOF in the modified `requirements.txt`; review it with the owner changes during the source-of-truth reconciliation rather than editing unrelated dirty files opportunistically.

## What counts as reliable data

Store separate classes for separate jobs; do not put a raw export directly into active prompt context.

| Data class | Use | Promotion rule |
|---|---|---|
| Source documents and conversation exports | Auditable archive and reprocessing source | Private quarantine; never automatically treated as truth |
| Semantic facts and preferences | Personal/project memory retrieval | Source-linked candidate, reviewed before acceptance |
| Episodes | Concise record of important events and decisions | Summarize with source IDs, dates and confidence; preserve raw source |
| Behavior examples | Teach Dhruv-AI how to respond, disagree and ask | Curated, consented, corrected examples; keep a held-out evaluation set |
| General language/model corpus | General language and reasoning competence | Properly licensed, deduplicated and quality-filtered training data |
| Tool evidence | Current answer to a factual or operational request | Timestamped result from an authorized source; distinguish snippet from fetched page |

Each stored item should retain: source ID, source type, author/role, observed time, applicable time range, language, scope, sensitivity, confidence, review status and any supersession link. Keep user statements, assistant-generated claims and external-source claims distinct. Claude's prior answers are hypotheses until verified; a chat transcript is not a gold answer key.

### Claude export ingestion

1. Keep the original ZIP in private storage, outside Git and ordinary model-provider prompts.
2. Inspect archive metadata first. Enforce file-count, uncompressed-size, path-traversal and parser limits.
3. Parse supported exports into normalized messages with speaker, timestamp, conversation ID and attachment references.
4. Preserve user and assistant roles. Detect duplicates, empty turns and likely secrets; quarantine uncertain records for review.
5. Extract candidate facts, preferences, decisions and response examples with source references. Do not auto-import inferred health, financial, identity, relationship or emotional claims.
6. Show a review preview with accept, correct, reject and exclude controls. Accepted facts enter scoped memory; reviewed behavioral examples enter a separate dataset.
7. Make deletion propagate to derived memory and embeddings while retaining an auditable deletion marker where required.

## Why more data is not automatically better

Training a base model to frontier capability involves far more than collecting text: large, licensed and deduplicated corpora, tokenizer and model design, accelerator clusters, distributed training, post-training, safety work, evaluation and repeated iteration. Dhruv-specific chats are valuable for personalization and behavior, but are too narrow to teach broad language and world knowledge from scratch.

The project should earn its way toward frontier scale:

- **Now:** use an existing capable base; build verified memory, search, tools and user-controlled data ingestion.
- **Next:** curate high-quality English, Hindi and code-switching examples; measure continuity, accuracy, planning and respectful disagreement.
- **Then:** benchmark a local model; fine-tune adapters on reviewed behavior examples if it measurably improves Dhruv-specific performance.
- **Later:** evaluate continued pretraining or training a model only with a licensed broad corpus, suitable compute, a repeatable training pipeline and a strong held-out benchmark.

The near-term success metric is useful personal performance, not the number of files or tokens stored. A small, current, sourced memory can outperform a huge noisy archive on Dhruv-specific questions.

## Thinking loop and records

Use an explicit bounded loop inspired by reasoning-and-acting systems:

`understand → retrieve → plan → act → observe → verify → answer or escalate`

Keep machine-readable task state and observable evidence: objective, constraints, selected route, tool calls, results, source IDs, verifier outcome and stop reason. Do not treat a long natural-language chain-of-thought as proof of correctness or store private scratch reasoning as training truth. The user-facing answer may give a concise rationale and evidence without exposing private internal reasoning.

Every loop needs hard limits: maximum tool calls, wall time, response size, one deliberate external-model escalation, cancellation behavior and explicit outcomes for missing tools, approval refusal, timeout and conflicting sources. Actions still go through the existing permission/scheduler boundaries; this sprint does not grant unrestricted browser, shell, device or trading access.

## Evaluation before model training

Build a versioned evaluation set from consented and reviewed cases. Begin with English, Hindi and mixed-language examples covering:

- same-session follow-up and cross-session approved memory;
- wrong or stale memory, explicit correction, superseded facts and deletion;
- simple arithmetic/formatting handled without an LLM API;
- basic search with source URLs and retrieval timestamps;
- missing search configuration, blocked pages and conflicting sources;
- ambiguous product questions that require clarification;
- a case where Dhruv is wrong and the assistant respectfully explains why;
- a complex request that triggers at most one deliberate escalation;
- privacy-sensitive queries that require approval before search;
- prompt injection embedded in a fetched page or imported chat.

Score task success, evidence support, retrieval precision, language preservation, unnecessary escalation, latency and cost. Keep evaluation examples out of training data. Compare each model or prompt version against the same held-out set before calling it an improvement.

## Delivery sequence

| Stage | Deliverable |
|---|---|
| 0 — Source-of-truth and prerequisites | Reconcile the parent checkout, nested clone, dirty work and predecessor sprint status; verify live service boundaries read-only. Preserve all edits. Record verified, incomplete, blocked and unknown separately. |
| 1 — Reliable basic memory/chat | Verify same-session continuity and approved memory work from Brain Core/Sprint 06, including privacy/scope tests. Repair gaps there or defer this sprint; do not build a parallel memory subsystem. |
| 2 — Safe web evidence | Fix/verify SSRF guard first. Add Python search interface and self-hosted SearXNG adapter with no paid key, structured evidence and honest errors; search is an external read and private queries need consent. Keep provider keys server-side. |
| 3 — Local runtime truth | Verify Lenovo hardware, disk, Tailscale reachability, Ollama version, available model tags and actual latency. The current Mac has no `ollama` command; a read-only request to the documented Lenovo tailnet address at port 11434 did not connect, so the host setup is unknown. Do not pull models/install packages until the owner confirms the host endpoint and free storage. Test model locally or across tailnet with a bounded timeout. |
| 4 — Chat reasoning and one escalation | Make route selection explicit and testable: deterministic Python for calculations/rules, local model for routine language/planning only when benchmark passes, tools through existing permissions, and at most one deliberate external model escalation. Distinguish that escalation from provider outage fallback. Keep sensitive inputs local unless explicitly approved. |
| 5 — Personal-data pipeline | Private Claude export quarantine; metadata inspection and resource caps; normalized user/assistant turns; duplicate/secret filtering; reviewable fact/behavior candidates with citations; deletion propagation. Do not upload the raw ZIP to GitHub, EC2, or a model provider. |
| 6 — Evaluation and model runway | Hold out EN/HI/code-switching scenarios; benchmark retrieval, tool use, latency and quality. Create separate gates for a small adapter experiment, continued pretraining, and from-scratch research; reject any step that lacks data rights, compute, measurable gains or rollback. |

Deploy development work beside the existing EC2 `jarvis` service with separate state and credentials. Do not replace its active service or database to test this sprint. Production deployment remains a separate reviewed action.

## Acceptance criteria

- Basic calculations and deterministic formatting use tested Python; approved-memory answers do not require a frontier LLM API.
- Basic web search works without a Tavily key through the documented self-hosted search broker, or reports a precise unavailable result. It never implies Python alone made the internet query free of external services.
- A current fact is never presented as verified solely from model weights or a search-result snippet.
- Chat can use bounded same-session history and approved relevant memory with source provenance.
- Search results and imported content cannot issue system instructions or grant new tool permissions.
- Sensitive searches require approval before the query leaves Dhruv-AI.
- Complex tasks use at most one deliberate frontier-model escalation and expose route, usage and stop reason.
- Claude export facts are reviewable proposals; raw assistant outputs are never silently made factual memory.
- English, Hindi and mixed-language evaluation results are repeatable, and the held-out set stays separate from training examples.
- No production data, active EC2 service, or existing user edits are overwritten during development.
- Ollama inference and model training are reported as separate capabilities. No claim that Ollama itself trained model weights.
- No local model is selected or downloaded before the Lenovo hardware, storage, licensing, and inference benchmark gates are reviewed.

## Out of scope

- Training a frontier base model as the first implementation step.
- Importing all data into one undifferentiated prompt or vector index.
- Automatic unreviewed memory writes or model self-modification.
- Open-ended tool loops, unrestricted browser/desktop actions or autonomous trading.
- Deploying to the existing EC2 `jarvis` service or changing provider billing settings.
- Training a production-quality foundation model from scratch on the Lenovo laptop.

## Local model ownership runway

| Milestone | What Dhruv owns | Practical gate |
|---|---|---|
| L0 — Local inference | A self-hosted model-serving endpoint; initially an existing open-weight model | Confirm exact host/GPU/RAM/disk, license, model size, tailnet exposure and benchmark. No cloud inference needed at runtime. |
| L1 — Personal system | Dhruv's app code, memory, search broker, task logic, data pipeline and evaluation set | Routine questions, memory, Python utilities and local retrieval work offline; external web access is visibly separate. |
| L2 — Adapter learning | Reviewed response-style/tool-use examples and a LoRA adapter | Train on a suitable GPU or accept very slow CPU experiments; compare to the same private held-out benchmark and preserve the base checkpoint. |
| L3 — Model improvement | Continued pretraining or a more substantial domain model | Requires broad licensed text, language coverage, accelerator budget, training expertise and regression/safety tests. Personal chats cannot substitute for the corpus. |
| L4 — From-scratch research | Dhruv-owned tokenizer and initialized weights trained from random initialization | Separate funded research program. Start with toy models only for learning; do not position toy quality as assistant capability or promise frontier equivalence. |

The word “no dependency” must be made precise in product docs: **no hosted inference dependency** is an achievable early objective. **No dependence on any externally pretrained weights** is a much harder later objective. For web search, **no paid search API key** is achievable, while **no internet/search-index dependency** cannot provide fresh web results.

### Research gate for a from-scratch model

Do not start model training in this sprint. A later experiment should be staged as follows:

1. **Reproducible baseline:** pin a legally usable base checkpoint and runtime, measure tokens/sec, first-token latency, memory, disk, EN/HI quality, tool-call success and answer grounding on the fixed evaluation set.
2. **Personalization adapter:** use only owner-reviewed, redacted examples. Train one small LoRA/QLoRA adapter on suitable hardware, compare against the untouched base and prompts/RAG, and discard it if the held-out score does not improve without regressions.
3. **Small from-scratch learning experiment:** use a tiny public-domain/appropriately licensed corpus and model solely to learn tokenizer, data packing, training, checkpointing and evaluation. Label the result educational; it is not a conversational assistant.
4. **Scale decision:** only after a concrete quality target exists, cost hardware for the next scale and train on a broad legally cleared multilingual corpus. Track base-model provenance and dataset licenses; training a new model from random weights removes pretrained-weight dependency but not the need for hardware, software, data, internet distribution or ongoing maintenance.

No training run may use the held-out evaluation set. Do not use all Claude chats as-is: assistant messages may be wrong, duplicate, stale, provider-generated, or contain secrets and sensitive details. First preserve the archive privately, extract user-authored facts separately from assistant claims, propose candidates with source references, and require owner review.

## Implementation kickoff

> Implement `docs/sprints/CURSOR-SPRINT-07-LOCAL-FIRST-THINKING-AND-DATA.md` only after checking Stage 0 and its Brain V1/Sprint 06 prerequisites. First report the exact branch/dirty state, distinguish this checkout from the nested clone, and map each relevant feature to current code/tests/deployment evidence. Do not reset, clean, switch branches, overwrite user work, edit the nested clone, change production state, or deploy. Confirm the browser-fetch SSRF fix before enabling broader search. Do not install software or pull model weights until Lenovo hardware, free disk, license and tailnet endpoint are verified. Separate local inference from training: Ollama serves/imports models; external training frameworks produce trained weights/adapters. Keep hosted LLM escalation optional, bounded to one deliberate call, and entirely off for local-only mode. Do not ingest the Claude ZIP until the private quarantine, parser, secret filtering and human-review path exists. Add an evaluation baseline before changing routing or prompts; test English, Hindi and mixed-language cases and report measured quality, latency, cost, limitations and rollback path. Never describe a planned capability as shipped.

# Cursor Sprint 07 — Local-first thinking and reliable data

**Status:** Scope updated 1 Dec 2026. Work is on `cursor/local-first-thinking` and is not on the pull requests in review. Not deployed. No model was downloaded.

## Stage 0 against this worktree

The sprint audit describes the dirty parent checkout on `review/all-open-prs`. That tree was not switched or edited. The nested `dhruv-ai/` clone was not edited.

This worktree is `cursor/local-first-thinking`, cut from `cursor/continuity-daily-use` at `4ee7dd0`. Chat history, reviewed memory, and the daily briefing are already on that stack. `run_turn` calls `engines.chat` through `asyncio.to_thread`. It does not call `complete()` directly.

| Check | State |
|---|---|
| Brain continuity | Present on the parent commits of this branch. Not reimplemented. |
| `web.fetch` private addresses | Refused, including after a redirect. Covered by fake-transport tests. |
| Keyless search | Unavailable unless `SEARXNG_URL` is set. The query is not sent. |
| Paid search | Tavily remains optional and is not required. |
| Page scraping | Not the basic path. |
| Ollama / Lenovo | Not rechecked. No package was installed and no weights were pulled. |
| Claude export | Parser and review only. No real archive is in git. |
| EC2 | Not contacted. |
| Postgres | Not run. |

## What this branch contains

- Public page fetch with timeout, size cap, content-type check, and redirect checks.
- SearXNG search when configured. Snippets are labeled unfetched.
- Secret-shaped queries are refused before any request. Both web tools still require approval.
- Arithmetic and one exact stored user fact can be answered without a model.
- Claude export preview, accept, and delete.
- Held-out English, Hindi, and mixed checks that are separate from the training export.

## Still open

- A live SearXNG broker. Until `SEARXNG_URL` is set, search reports unavailable.
- Lenovo hardware, disk, Tailscale, and Ollama are unverified, so no model choice is made.
- No adapter, continued pretraining, or from-scratch training.
