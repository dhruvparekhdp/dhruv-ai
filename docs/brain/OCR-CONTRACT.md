# Jarvis OCR contract

The OCR product stays in its own repository. Jarvis calls the versioned API
documented in that repo at `docs/V1-CONTRACT.md`.

- `POST /v1/documents` uploads one file. Do not retry it.
- `GET /v1/documents/{id}` returns `queued`, `processing`, `parsed`, `extracted`, or `failed`.
- `GET /v1/documents/{id}/evidence` returns fields with page, bbox, and locator.
- Auth is `X-API-Key` from `OCR_API_TOKEN`. The key is not logged or sent to the client.
- `extract_document` still requires approval because it is an external call.
- The tool result labels document text as untrusted evidence. It does not write memory.
