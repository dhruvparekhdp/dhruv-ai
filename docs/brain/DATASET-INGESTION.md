# Private dataset ingestion

The Memory page accepts one or more text files or a folder. The first version
also reads ZIP exports containing JSON, JSONL, Markdown, text, CSV, or HTML.
The Claude and ChatGPT conversation layouts are recognized. JSON system,
developer, and tool messages are not indexed as conversational examples.

## What this does

This feature extracts text locally, splits it into searchable chunks, and
stores each chunk with its dataset batch and source filename in the configured
memory database. Search is local lexical matching. The original uploaded ZIP
is not retained. No LLM, embedding, OCR, or external AI API is called.

This is **dataset indexing**, not model-weight training. It does not fine-tune
or change an Ollama model. Chunks are not automatically inserted into chat
prompts; doing so would require an explicit provider/privacy policy.

## Progress and undo

The dashboard records batch status, files processed, text records and chunks,
bytes, skipped files, quarantined text, and errors. Indexing progress is saved
after each uploaded file. If the process restarts mid-batch, that batch is
marked failed; any completed chunks remain visible until the batch is removed.

Use **Undo / remove** on a completed or failed batch to delete that batch and
all of its chunks. A batch cannot be deleted while it is actively processing.
The operation does not delete accepted memories or unrelated batches.

## Safety limits

- 64 MiB total request body; 64 MiB per uploaded file.
- 1,000 uploaded files or ZIP members per batch/archive.
- 250 MiB expanded bytes per ZIP archive.
- 32 MiB maximum member size; 24 MiB maximum text member size.
- Binary files and unsupported formats are skipped. Credential-pattern text
  is quarantined as a whole record. The owner-only issue report shows the
  source path, reason, and a short raw excerpt around the match so harmless
  generated IDs and examples can be recognized as false positives.
- Quarantined records remain out of search. The excerpt is stored in the
  memory database and is only available through the authenticated owner API.
- Account/login metadata files are excluded by filename; review a folder's
  contents before import.

The app writes indexes to `MEMORY_DATABASE_URL` when configured, otherwise to
the app's primary database. This makes the same feature available on local,
EC2, and phone clients that use that server.
