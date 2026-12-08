# Owner guide — ChatGPT and Claude history import

**Sprint 51 scaffolding.** Raw exports stay on your machines only. Jarvis never
pulls them from the network; you copy archives locally and run the survey CLI
before any model extraction.

## Where to put files

Create a private folder **outside the git repo**:

```bash
mkdir -p ~/jarvis-imports
```

| Export | Suggested filename | Notes |
|---|---|---|
| ChatGPT | `~/jarvis-imports/chatgpt-YYYY-MM-DD.zip` | Official zip from OpenAI |
| Claude | `~/jarvis-imports/claude-YYYY-MM-DD/` or `.zip` | Folder or zip both work |

`~/jarvis-imports/` and `jarvis-imports/` at the repo root are **gitignored**.
Never commit zips, `conversations.json`, or JSONL proposal files.

## Export ChatGPT

1. Open [ChatGPT](https://chatgpt.com) → **Settings** → **Data controls**.
2. **Export** → confirm email; OpenAI sends a download link (can take minutes to hours).
3. Download the zip; verify it contains `conversations.json` (large JSON array with `mapping` trees).
4. Copy only the zip to `~/jarvis-imports/` (USB, AirDrop, `scp` to the Jarvis host — not email to a third party).

## Export Claude

1. Open Claude → **Settings** → **Privacy** or **Account** → **Export data** (wording varies by client).
2. Request export; Anthropic emails a download link.
3. Unzip if needed; you should see `conversations.json` and/or `conversations-*.zip` shards.
4. Copy the folder or zip to `~/jarvis-imports/`.

## Survey (safe, no model)

From the Jarvis repo on the machine that holds the archive:

```bash
python scripts/import_chat_history.py --provider chatgpt --archive ~/jarvis-imports/chatgpt-2026-12-08.zip --dry-run
python scripts/import_chat_history.py --provider claude --archive ~/jarvis-imports/claude-2026-12-08 --dry-run
```

You should see conversation counts, user vs assistant message counts, and (ChatGPT)
how many user lines were quarantined for secrets or sensitive phrasing. **Assistant
text is never proposed as facts.**

## Full memory proposals (Claude path today)

When the Tailscale box with Ollama is available:

```bash
python scripts/feed_claude_memory.py survey --export ~/jarvis-imports/claude-2026-12-08
python scripts/feed_claude_memory.py extract --export ~/jarvis-imports/claude-2026-12-08 --out ~/jarvis-imports/claude-candidates.jsonl
python scripts/feed_claude_memory.py import --input ~/jarvis-imports/claude-candidates.jsonl        # dry run
python scripts/feed_claude_memory.py import --input ~/jarvis-imports/claude-candidates.jsonl --apply # writes review queue only
```

Review every candidate in the Jarvis UI before accept. Import **never** auto-writes memory.

ChatGPT extract via the local model uses the same review path once Sprint 51 IMP-03
lands; until then, use survey + manual review of any heuristic proposals only.

## Security checklist

- Do not store exports in iCloud/Dropbox-synced folders if you want zero cloud copies.
- Rotate any API key that ever appeared in a pasted chat before importing.
- Delete archives from `~/jarvis-imports/` after import if disk space or policy requires it; cascade delete (IMP-07) will remove derived rows in Jarvis when built.