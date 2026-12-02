# Cursor Sprint 24 — Trusted Datasets: Reference and Measurement

**Status:** Proposed, 1 Dec 2026 · **Run order:** 11th (after Sprint 10, before Sprint 11)  
**Depends on:** Sprint 10 merged; datasets downloaded in [`LENOVO-DAY1-RUNBOOK.md`](../LENOVO-DAY1-RUNBOOK.md) step 7  
**Estimate:** 5–7 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:** Use datasets from trusted publishers (Wikimedia, OpenAI, Google, AI4Bharat) for the two jobs they are good at:
- **reference knowledge** Jarvis can search and cite;
- **measurement**, choosing models by evidence across Dhruv's languages.

Not for training. That stays behind Sprint 11's gate.

## Why these datasets, and why not training

The rented models (gpt-oss-120b, Gemini) were already trained on far more than any dataset we could add. What Jarvis lacks is:
- **citable reference text**, especially offline and in Indian languages;
- **a fair way to compare models**, including the local ones on the Lenovo, before trusting them.

Public benchmarks measure the *model*, not Jarvis. Sprint 11's own question sets measure Jarvis. Models have often seen public benchmarks during training, so their scores read high. Use them to compare models against each other, never as a claim of real-world accuracy.

## The registry (verified 1 Dec 2026 through the Hugging Face API)

| Dataset | Publisher | Licence | Job | Languages used | Size note |
|---|---|---|---|---|---|
| `wikimedia/wikipedia` `20231101.simple` | Wikimedia | CC BY-SA 3.0 / GFDL | Reference | English (simple) | 241,787 articles, 157 MB parquet |
| `wikimedia/wikipedia` `20231101.hi` / `.gu` / `.mr` | Wikimedia | same | Reference | Hindi, Gujarati, Marathi | 238 / 40 / 82 MB |
| `wikimedia/wikipedia` `20231101.ja` | Wikimedia | same | Reference, later | Japanese | 3.9 GB: lead sections only, after a disk check |
| `openai/gsm8k` | OpenAI | MIT | Measure maths reasoning | en | 10K–100K rows |
| `openai/MMMLU` | OpenAI | MIT | Measure knowledge across languages | **hi, ja** (of 14) | 100K–1M rows |
| `google/IFEval` | Google | Apache-2.0 | Measure instruction following | en | under 1K |
| `google/frames-benchmark` | Google | Apache-2.0 | Measure multi-step retrieval answers | en | under 1K |
| `ai4bharat/MILU-1.5` | AI4Bharat (IIT Madras) | CC BY 4.0 | Measure Indian-context knowledge, including civics and history | **hi, gu, mr** | not gated |
| `ai4bharat/IndicQA` | AI4Bharat | CC BY 4.0 | Measure reading comprehension | hi, gu, mr | — |
| `ai4bharat/IndicIFEval` | AI4Bharat | CC BY 4.0 | Measure instruction following | hi, gu, mr | — |
| `basicv8vc/SimpleQA` | Community mirror of OpenAI's SimpleQA | MIT | Measure short factual accuracy and abstention | en | **Mirror: verify it matches OpenAI's published file before use** |
| `HuggingFaceTB/smoltalk`, `OpenAssistant/oasst2` | Hugging Face, OpenAssistant | smoltalk: licence tag missing, check the card · oasst2: Apache-2.0 | **Training candidates only**, registered, not downloaded | — | Used only if Sprint 11's fine-tune gate opens |

Hinglish has no trusted public benchmark. It is covered by Dhruv's own Sprint 11 cases.

## Tickets

### DAT-01 — Dataset registry and policy

Add `data/registry/datasets.yaml`, one entry per dataset above:
- id, config;
- **pinned revision** (commit SHA from `PINNED.txt`);
- licence, attribution text, publisher;
- job (`reference | benchmark | training-candidate`);
- languages;
- local path on the Lenovo.

Add `docs/brain/DATASETS.md` with the rules:
- trusted publishers only;
- licence recorded;
- revision pinned;
- benchmarks never used for training or few-shot prompts;
- mirrors verified against the original.

**Acceptance:** a schema test validates the registry; CI fails on an entry without a licence or a pinned revision.

### DAT-02 — Reproducible fetch

Add `scripts/datasets/fetch.py`: reads the registry and downloads with `huggingface_hub` at the pinned revision into `JARVIS_DATA_DIR` (Lenovo: `/srv/data/hf`). It verifies file hashes and writes a manifest. It is idempotent and resumable. No network in tests: use a fixture repository.

**Acceptance:** re-running does nothing. A changed upstream revision is ignored until the registry pin changes.

### DAT-03 — Multilingual reference packs

Using Sprint 10's pack store and ingestion, add packs `reference-en` (simple), `reference-hi`, `reference-gu` and `reference-mr` from the parquet files:
- lead section plus infobox-free body;
- chunked;
- attribution line and article URL on every chunk;
- licence recorded per chunk.

**Storage** follows the master plan:
- packs live in the Lenovo's Postgres or a SQLite file there;
- EC2 Jarvis queries them through a small read-only pack API on the Lenovo (`/packs/search`, tailnet-only, guarded by Sprint 20's allowlist);
- or, if Dhruv prefers, a copy goes on EC2 after a disk check [OWNER decision].

`knowledge.search` gains a `language` filter. A Hindi, Gujarati or Marathi question searches its own language pack first.

**Acceptance:**
- "राज्यसभा कैसे चुनी जाती है?" returns the Hindi article with its URL.
- The licence line is present.
- Search latency is recorded.

### DAT-04 — Japanese, sized for the disk

Lead sections only, from the 3.9 GB Japanese snapshot: stream the parquet and keep the first section of each article.

**Acceptance:** the resulting size is recorded, and the pack only ships if it is under 600 MB.

### DAT-05 — Benchmark adapters into the evaluation harness

Convert each benchmark to Sprint 11's case format with a `source: public-benchmark` flag, so they never mix with Dhruv's own cases. Small, fixed, seeded samples keep cost low:

| Benchmark | Sample |
|---|---|
| gsm8k | 100 |
| MMMLU | 100 Hindi + 100 Japanese |
| IFEval | 100 |
| frames | 50 |
| MILU-1.5 | 100 each for Hindi, Gujarati, Marathi |
| IndicQA | 50 per language |
| IndicIFEval | 50 per language |
| SimpleQA | 100 |

Scoring uses each dataset's own metric: exact match for gsm8k and MILU multiple choice; IFEval's rule checks; SimpleQA's correct / incorrect / not-attempted.

**Acceptance:** converters are tested on fixtures; sample selection is deterministic.

### DAT-06 — Model bake-off

Run the benchmark samples through each available model:
- Groq `gpt-oss-120b`;
- the Gemini deep model;
- an OpenRouter free model;
- the Lenovo's local models (Sprint 23).

**Two modes:** the plain model, and Jarvis's full chat path (tools plus verification) where it applies (frames, SimpleQA, MILU).

**Report per model and language:**
- score;
- abstention rate (SimpleQA);
- latency;
- cost.

**Output:** a recommended role table (fast / deep / fallback / local) written to the master plan's "Providers" section, with the evidence linked.

**[OWNER]** Token budget. Free tiers rate-limit, so the runner paces calls and resumes.

**Acceptance:** a stored run and a written recommendation; a role is changed only on recorded evidence.

### DAT-07 — Training candidates stay parked

`smoltalk` and `oasst2` are registry entries with `job: training-candidate` and `download: false`. `fetch.py` refuses them unless the fine-tune gate decision (Sprint 11 EVL-005) is recorded as open.

**Acceptance:** a test proves the refusal.

## Out of scope

- Any fine-tuning or training run.
- Scraping websites into datasets.
- Datasets without a clear licence.

## Done when

- Reference packs in four languages (Japanese if it fits) answer with citations.
- Benchmarks are pinned and sampled.
- A model bake-off decided provider roles on evidence.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-24-TRUSTED-DATASETS.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Use only the registry's datasets at their pinned revisions; verify the SimpleQA mirror against OpenAI's original before using it. Benchmarks measure models and never enter training or prompts. Ask Dhruv where the packs live (Lenovo API or EC2 copy) and for the bake-off budget before spending tokens.
