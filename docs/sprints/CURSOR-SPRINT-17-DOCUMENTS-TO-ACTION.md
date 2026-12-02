# Cursor Sprint 17 — Documents to Action, with DocAI

**Status:** Proposed, 1 Dec 2026 · **Run order:** 15th · **All-in-one stage:** S13  
**Depends on:** Sprints 12 (`python.run`, sources), 20 (upload jail), 08 BRN-008 (privacy classes) and **39 (DocAI deployed on the Lenovo)** merged; DocAI (`~/personal/ocr`) phase P2 extraction available [external]  
**Estimate:** 8–12 engineering days across two repositories  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:** Dhruv's idea (1 Dec 2026). Attach documents (for example salary slips), and Jarvis:
1. has DocAI extract and rank the fields;
2. computes exact figures;
3. drafts a professional mail **without sending the figures to an AI provider**.

Both projects get consented, reviewed datasets from the work.

## Starting point (verified 1 Dec 2026)

**DocAI** (`~/personal/ocr`):
- **Done:** P0 and P1 (multi-tenant upload API, ingestion of PDFs, scans, images and spreadsheets into one document model).
- **Not done:** extraction (P2); Q&A (P3); own model (P4).
- **API:** `POST /api/documents`, `GET /api/documents/{id}`, `GET /api/documents/{id}/parsed`. Requires `X-API-Key`; tenant schemas.

**Jarvis:**
- `app/adapters/ocr.py` expects a synchronous `POST /v1/extract`, so it **does not match DocAI**.
- `extract_document` is jailed to an upload directory after Sprint 20 SEC-05.
- There is no upload endpoint.

## Flow

| Step | Owner | Detail |
|---|---|---|
| Attach | Jarvis | Upload from the PWA or iPhone; private by default |
| Extract | DocAI | Fields with value, confidence, page and bounding box, ranked by relevance to the request |
| Review | Dhruv | Only low-confidence or conflicting fields shown; corrections saved |
| Compute | Jarvis, `python.run` | Totals, month-on-month, averages, YTD |
| Draft | AI provider | Mail text with `{placeholders}` only |
| Fill | Jarvis | Values inserted locally |
| Approve | Dhruv | Edit, accept, copy or open in mail; sending arrives in Sprint 19 |

## Tickets

### DOC-01 — Uploads

1. **Endpoint.** `POST /api/v1/documents` (multipart, at most 10 files, at most 15 MB each). Types are sniffed (PDF, PNG, JPEG, XLSX, CSV) and stored under `JARVIS_UPLOAD_DIR/<doc_id>`.
2. **Table.** `documents`: id, filename, sha256, size, type, sensitivity (default `private`), consent flags, created_at, deleted_at.
3. **Read and delete.** `GET` and `DELETE` endpoints. Delete removes the file, derived fields, drafts and dataset rows.

**Acceptance:**
- Type spoofing is refused.
- Size limit enforced.
- Delete cascades (test both databases).

### DOC-02 — DocAI adapter (Jarvis side)

1. **Rewrite `app/adapters/ocr.py`:**
   - upload to `POST /api/documents`;
   - poll status (bounded: 2-minute cap, backoff);
   - read extracted fields from DocAI's P2 endpoint.
2. **Contract.** `docs/contracts/docai-v1/` holds the field schema and fixtures for a salary slip, an invoice and a bank statement.
3. **Configuration and health.** Tenant key from secrets; host through the Sprint 20 network guard (allowlisted if on the tailnet); health in `/ready`.

**Acceptance:**
- Contract tests on fixtures.
- Timeout returns "DocAI unavailable", not empty fields.

### DOC-03 — DocAI side [external repository]

In `~/personal/ocr`, on branch `sprint/17-jarvis`:
- confirm P2 extraction returns `{name, value, confidence, page, bbox}` per field, plus a `relevance` rank for a free-text query;
- add a `salary_slip` schema (employer, employee, month, gross, each earning and deduction line, net pay, PF, tax);
- add an endpoint for **corrections** (field ID → corrected value) that writes into DocAI's labelled evaluation set.

DocAI's own tests must pass.

**Acceptance:** the DocAI PR is open; Jarvis contract fixtures match its output.

### DOC-04 — Review UI and corrections

- **Review.** Fields below the review threshold, or conflicting across pages, are shown in a review card in Command mode (Sprint 22 components), with the page image region.
- **Corrections** go to DocAI's endpoint, and stay locally with the document.

**Acceptance:** UI test corrects a field; the correction reaches the fixture DocAI server.

### DOC-05 — Exact computation

A `documents` agent calls `python.run` with the reviewed fields as JSON input. It returns a typed result table: per month, totals, deltas and averages.

**Acceptance:** for three fixture slips, every figure matches a hand-computed expected table.

### DOC-06 — Placeholder drafting

1. **Prompt.** The provider receives:
   - the request ("summarise and draft a mail to HR about …");
   - the **field names and placeholder tokens** only (`{net_pay_2026_10}`);
   - the computed table's **shape**, not its values;
   - persona tone rules.
2. **Fill.** The model writes the mail with placeholders; Jarvis fills them locally.
3. **Unknown placeholders.** An unknown placeholder is rejected and the draft regenerated once.

**Acceptance:** a test captures the outgoing provider request and asserts no salary value, employee name or ID appears in it. The filled draft contains the exact values.

### DOC-07 — Consented dataset loop

Per document, Dhruv chooses (default off):
- "use corrections to improve DocAI";
- "use my final mail to improve Jarvis writing".

**Exports:**
- DocAI receives corrections only (no originals, unless separately consented).
- Jarvis stores (draft, final, rating) pairs with names and amounts redacted to placeholders. These enter Sprint 11's training-candidate pool, never the evaluation holdout.

**Acceptance:**
- Exports refuse unconsented documents.
- Redaction test: no amounts or names in the exported text.

### DOC-08 — Chat path

"Summarise these slips and draft a mail to … about …" runs the flow as one mission. Approval-free steps run automatically; the review step pauses for Dhruv. The reply links the draft.

**Acceptance:** an end-to-end scripted test from upload to filled draft.

## Out of scope

- Sending mail (Sprint 19).
- DocAI's own model distillation (DocAI P4).
- Bulk statement analytics.

## Done when

- Slips go in and a correct, figure-exact draft comes out.
- No figure reaches an AI provider.
- Corrections flow to DocAI with consent.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-17-DOCUMENTS-TO-ACTION.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Confirm DocAI P2 extraction exists before DOC-02; if not, do DOC-01, DOC-05 and DOC-06 against fixtures and mark DOC-02/03 `blocked-external`. Documents are private by default. The provider must never receive extracted values; prove it with a captured-request test.
