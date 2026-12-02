# Cursor Sprint 05 — OCR as Brain Evidence

> **Moved to Sprint 17 (documents to action, with DocAI) per [`MASTER-PLAN.md`](../MASTER-PLAN.md), 1 Dec 2026. Use as input when Sprint 17 is written.**

**Prepared:** 30 November 2026  
**Status:** Proposed sprint plan  
**Estimate:** 10–12 focused engineering days; roughly 2–3 calendar weeks  
**Repositories:** `/Users/dhruv/personal/dhruv-ai` and `/Users/dhruv/personal/ocr`

## Goal

Let Dhruv AI use the standalone OCR product to read an explicitly supplied document, answer questions from extracted evidence, and suggest useful memories or tasks without silently writing guesses into durable memory.

Keep OCR as an independent commercial product. Dhruv AI consumes it through an authenticated, versioned service API. Do not copy the OCR implementation into the Jarvis repository.

## Product recommendation

Build OCR as a **finance document workflow product**, not a generic text-recognition API. Start with bookkeeping/accounting firms and finance operations teams that repeatedly process invoices, credit notes, purchase orders, quotations, receipts, bank statements, and spreadsheets.

The paid outcome is: upload a mixed batch, classify and group related documents, extract schema-defined fields, validate them, show exactly where each value came from, correct low-confidence results, and export usable data.

Recommended business model to validate:

- Paid pilot for one team and one document workflow.
- Hosted subscription with an included page allowance and metered overage once per-page costs are measured.
- White-label or private deployment as a higher-value option after the hosted workflow is reliable.
- Choose actual prices after interviews and cost measurement; do not guess from competitor list prices.

Large cloud document services already meter OCR/extraction by page or image. That makes raw OCR alone a weak differentiator. Compete on schema-driven finance workflows, source-level evidence, batch grouping, review/correction, privacy options, and integrations. This is an inference from the vendors' published pricing models: [Google Document AI pricing](https://cloud.google.com/products/document-ai/pricing), [Amazon Textract pricing](https://aws.amazon.com/textract/pricing/), and [Azure Document Intelligence pricing](https://azure.microsoft.com/en-us/pricing/details/document-intelligence/).

## Current verified state

### OCR product

- Separate repository at `/Users/dhruv/personal/ocr`, branch `claude/python-backend`, commit `cb1dc15`; working tree was clean during this planning pass.
- P0 foundation, P1 ingestion, and P2.1 offline extraction are implemented: tenant API keys, per-tenant schemas/storage, content-sniffed uploads, PDFs/images/spreadsheets, extraction validation, and batch grouping.
- The API currently uses `POST /api/documents`, then status and extraction reads. It authenticates with `X-API-Key` and queues work for a background worker.
- P2.2 self-hosted LLM mode, the review UI, a labelled accuracy baseline, and P5 deployment/billing/hardening remain incomplete according to the OCR plan. The extraction pipeline currently reports non-offline modes as unavailable.
- OCR project rules prohibit sending customer documents to third-party AI APIs; live processing is offline rules or the product's own self-hosted model. Keep that rule in force.

### Dhruv AI

- The Jarvis repo already has `app/tools/cloud/ocr.py` and `app/adapters/ocr.py`. The tool reads a local file and calls a one-shot `POST /v1/extract` adapter contract that expects a JAR-011 envelope.
- The standalone OCR repo does not expose `/v1/extract`; its API is asynchronous and uses a different auth header. The current adapter and product API are therefore incompatible. This is the sprint's first blocker to resolve.
- The existing OCR tool is marked `PolicyLevel.EXTERNAL`; preserve the approval boundary for sending a document to the OCR service.
- Jarvis is a single-user control plane, not the commercial OCR host. Keep OCR tenants and customer files in the OCR service. Jarvis memory can use explicit project/business scopes, but must not become a shared customer-data store.
- Jarvis's current branch is `review/all-open-prs` and has a dirty working tree, including an existing nested `dhruv-ai/` checkout. Preserve every pre-existing change; do not reset, clean, or overwrite it.

## Architecture and data boundaries

```text
User selects a local document
        |
        v
Jarvis OCR tool -- approval gate --> OCR v1 service (tenant-scoped API key)
        |                                  |
        |                                  +--> original + parsed document stay in OCR tenant store
        |                                  +--> async extraction job and validation
        v
Grounded evidence for this task: value + document ID + page/cell + bbox + confidence
        |
        +--> answer the current question with evidence
        +--> propose a memory/task candidate for explicit review
        +--> never auto-promote uncertain extraction into durable memory
```

Rules:

1. Use a dedicated OCR tenant/API key for Dhruv AI. Keep it server-side in the existing secret/config path; never expose it to the PWA, Android/iOS clients, model prompts, or logs.
2. Preserve the OCR service's asynchronous lifecycle. Do not add a second parser or a long-running duplicate synchronous extraction path in Jarvis.
3. Return typed evidence with document ID, document type, field, value, confidence, page/cell locator, and bounding box where available. Preserve the OCR service's original result as the source of truth.
4. Treat OCR text as untrusted document content. It can contain misleading instructions; it may inform extraction but cannot change agent permissions, system policy, or business scope.
5. Keep document facts, predictions, and accepted memories distinct. A predicted category or inferred fact is a candidate, not truth.
6. Do not write raw documents or full extracted text into long-term memory. Store only an accepted, minimal fact plus a durable evidence reference when the memory review path is available.
7. Customer documents remain tenant-isolated in OCR. Do not use customer files for training without a separate, explicit data-use agreement and consent.
8. Do not send client documents to Groq, Gemini, or another third-party model. OCR processing must remain offline or use the OCR product's own configured self-hosted model.

## Sprint work

### S0 — Preserve and verify both repositories

- Re-check both branches and working trees before edits; record exact commit IDs in the handoff.
- Preserve the dirty Dhruv AI tree and nested checkout. Work only in the specific files required for the adapter and new OCR API contract.
- Confirm the current OCR API response schemas, status transitions, tenant isolation, and configured file/page limits from code.
- Confirm current approval behavior for `PolicyLevel.EXTERNAL` calls before any live document is sent.

**Done when:** the sprint records the actual route, auth, response, status, file-limit, and approval contracts, plus a list of untouched pre-existing changes.

### S1 — Define one versioned service contract

- Add a versioned OCR API contract for upload, job status, parsed evidence, extraction results, and failure states.
- Prefer wrapping the existing asynchronous document lifecycle over changing parser/storage internals.
- Document duplicate-upload behavior, correlation IDs, tenant authentication, maximum file/page limits, status polling, and safe retry rules.
- Keep current `/api/*` routes working for local tools/tests while the versioned contract is introduced.
- Use the OCR API's `X-API-Key` authentication. Do not silently send credentials in query strings or response bodies.

**Done when:** an OpenAPI/schema fixture describes both the success and failure paths and a contract test proves the versioned API is tenant-scoped.

### S2 — Connect the Jarvis adapter to the asynchronous API

- Update or replace the one-shot `/v1/extract` assumption with the versioned upload/status/extraction workflow.
- Use bounded polling with cancellation/timeout and clear `queued`, `processing`, `extracted`, `failed`, `invalid`, and `unavailable` outcomes.
- Do not blindly retry a file-upload POST. Use the OCR service's content-hash duplicate behavior or an explicit idempotency key; retry only safe status/result GETs.
- Keep the existing file-size cap unless an owner-approved change is justified by measured use.
- Preserve the truthful failure behavior: unavailable or invalid service responses return no fabricated fields.

**Done when:** mocked contract tests cover successful processing, duplicate upload, pending timeout, OCR failure, bad payload, missing configuration, and token redaction.

### S3 — Ground one brain response in OCR evidence

- Make OCR output available to the current mission/task context as structured evidence, not an unlabelled prose blob.
- The assistant can answer a question about an extracted field and cite the document ID and page/cell location. It must say when a field is missing or below the review threshold.
- Use the active project/business scope when attaching evidence. A task for one business must not retrieve another business's document evidence.
- The OCR tool may suggest a memory or task candidate, but this sprint must not silently write durable memory from OCR output.
- Keep the existing conversation/API contract stable. Avoid a broad client UI rewrite; use the current response shape or a small additive evidence field if required.

**Done when:** a synthetic text PDF and a synthetic scanned image can be processed through a local/staging OCR service, queried by the assistant, and answered with a verifiable page/bbox source; low-confidence and missing fields are handled honestly.

### S4 — Add focused regression coverage

- OCR API: a tenant cannot read another tenant's upload, parsed text, or extraction.
- Jarvis adapter: it sends the correct auth header, does not leak a token in logs, and does not treat a failed response as empty success.
- Brain context: an OCR result from one project/business is not retrievable from another scope.
- Document prompt injection: instructions inside an OCR'd PDF cannot authorize tools, change business scope, or override system rules.
- Memory: no durable fact is written unless an explicit review/accept path is used.
- Run only the focused OCR, adapter, memory-scope, and context tests for this sprint; record exact commands/results. Do not claim broader suites pass unless they are run.

## Sprint acceptance checklist

- [ ] The Jarvis adapter and OCR service use one documented, versioned API contract.
- [ ] OCR remains a separate service and source repository; no parser code is copied into Jarvis.
- [ ] Upload/status/extraction calls use tenant-scoped authentication and bounded limits.
- [ ] Jarvis preserves the external-action approval gate before transmitting a document.
- [ ] Results retain document/page/cell provenance, confidence, and review state.
- [ ] The assistant answers from OCR evidence without treating extracted text as instructions.
- [ ] Low-confidence or missing fields are stated plainly and do not become confirmed facts.
- [ ] No raw customer data is sent to a third-party AI provider or written to long-term memory.
- [ ] Synthetic fixtures prove the end-to-end path; no customer documents are used in the sprint.
- [ ] Existing unrelated working-tree changes remain untouched.

## Not in this sprint

- Public or production EC2 deployment, customer onboarding, or processing real customer documents.
- Training/fine-tuning a model or sending files to an external model provider.
- Full document review UI, customer billing/subscriptions, accounting integrations, sales campaigns, or broad OCR language support.
- Wiring every trading/ecommerce/agency connector into the OCR service.
- Automatic memory writes, automatic invoices/payments, or autonomous trading actions.

## Follow-up roadmap

### Sprint 06 — Memory sorting and document predictions

- Add reviewable memory candidates with typed document evidence references.
- Separate facts, decisions, episodes, plans, and predictions; give predictions an expiry and keep them out of durable memory unless explicitly accepted.
- Build evaluations for document recall, wrong-project leakage, stale facts, and false predictions.
- Fix the brain plan's identified empty-scope retrieval behavior before enabling broader document recall.

### OCR Commercial Alpha — Validate before scaling

1. Choose one customer segment and recruit 2–3 design partners. Interview 10–15 bookkeeping/accounting or finance-operations users before building several verticals.
2. Assemble 50–100 labelled, licensed/consented documents across target types and scan quality. Measure document-type accuracy, field precision/recall, confidence calibration, page-source coverage, review time, and cost per page.
3. Build a review UI that lets a person confirm/correct fields against the original page, then export CSV/JSON. No accuracy claims before measured evaluation.
4. Finish the self-hosted model mode only if it improves the labelled evaluation set over offline rules; keep offline mode as a real, tested option.
5. Add operational hardening: tenant-isolation tests on every endpoint, retention and deletion controls, backups/restore tests, audit, metering, quotas, rate limits, monitoring, and incident recovery.
6. Launch a private staging pilot first. Consider public EC2 only after storage, TLS, backups, budget alerts, data retention, and support ownership are defined.

### Commercial safeguards

- Gmail sender guidance expects opt-in for subscribed email, easy unsubscribe, and sender authentication; use those as baseline controls for any future marketing workflow: [Google Email sender guidelines](https://support.google.com/mail/answer/81126).
- GST invoice fields and timing depend on the business's registration and supply details. Generate invoice drafts from an approved contract and accountant-approved tax configuration; get a qualified review before tax filing or changing tax rules: [CBIC invoice rules](https://cbic-gst.gov.in/gst-invoice-rules.html).
- The DPDP Act and Rules have staged commencement dates. Before handling customer documents in a hosted pilot, verify the provisions in force at launch and implement the required notice, access, retention, and deletion controls: [MeitY commencement notification](https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf) and [DPDP Rules 2025](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa?pageTitle=Digital-Personal-Data-Protection-Rules-2025).

## Handoff instructions for Cursor

Start read-only. Verify both repositories and current contracts again; user edits and current code outrank this plan. Implement S0–S4 in small reviewable commits only after the user starts the sprint. Do not deploy, use real customer files, change provider billing, publish marketing, or alter production data in this sprint. Report changed files, exact checks, evidence, risks, and the readiness decision for the commercial alpha.
