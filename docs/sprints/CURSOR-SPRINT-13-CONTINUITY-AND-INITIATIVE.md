# Cursor Sprint 13 — Continuity and Initiative

**Status:** Proposed, 1 Dec 2026 · **Run order:** 13th  
**Depends on:** Sprints 12 and 08 (SKL-004 memory proposals, BRN-006 world snapshots) merged  
**Estimate:** 7–10 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:** Deliver four vision properties (`VISION.md`):
- **continuity:** Jarvis remembers weeks, not just a session;
- **initiative:** it reaches out first;
- **attunement:** it notices mood with consent;
- **one conversation** across devices.

## Starting point (verified 1 Dec 2026)

- **Session history:** chat uses the last 8 turns of one session (`telemetry.recent_turns`).
- **Missing:** no episodes; no automatic memory extraction.
- **Briefing:** `app/alerts/briefing.py` builds a trading briefing, but no scheduled job runs it. `app/schedule/jobs.py` has only reminders and watchers.
- **Sessions:** web, iOS, Telegram and the watch each start separate sessions.
- **Feedback:** thumbs only, no reason.

## Tickets

### CON-01 — Episodes

**Table** `episodes`:
- `episode_id`, `period` (`day` or `week`), `starts_at`, `ends_at`;
- `summary`, `decisions[]`, `open_threads[]`;
- `source_turn_ids[]`, `source_mission_ids[]`;
- `confidence`, `superseded_by`, `created_at`.

Must pass on both databases.

**Nightly job** (02:00 IST; weekly roll-up on Monday):
- summarise the day's turns and missions with the fast model, using structured output;
- the prompt asks for decisions and open threads explicitly;
- inputs are bounded (truncate the longest turns first).

**Rules:**
- **Idempotent:** a period already summarised is skipped unless sources changed.
- **Deletion:** deleting a source turn or mission marks its episode for re-consolidation.
- **Privacy:** private memory content is excluded from summaries sent to `public-only` providers.

**Acceptance:**
- Re-running a night creates no duplicate.
- Deletion triggers re-consolidation.
- The weekly roll-up references its day episodes.

### CON-02 — `episodes.search` and context

Add a READ tool, hybrid search over episodes reusing the memory search helpers. Plug it into Sprint 12's context assembler: the top 2 relevant episodes, labelled with dates.

**Acceptance:** "What did we decide last week about the crawler token?" cites the episode and its date (scripted test).

### CON-03 — Automatic memory candidates

After each conversation goes idle (30 minutes), extract candidate facts and preferences with source turn IDs into the Sprint 08 SKL-004 review queue.

- **Never** extract health, finance, identity, relationship or emotional inferences (brain plan rule). These are filtered by a deterministic category check after extraction.
- **Never** accepted automatically.

**Acceptance:**
- A conversation saying "I moved to Pune" produces a candidate.
- "I feel low" produces none.
- Nothing becomes a fact without acceptance.

### CON-04 — Morning brief, scheduled

A scheduled job at a configurable IST time (default 08:00) builds the brief in Python, with no model writing numbers. Sections:

| Section | Content |
|---|---|
| Trading | The existing briefing |
| World | Sprint 08 BRN-006 |
| Today | Next todo per active track; reminders due today |
| Devices | Phone battery and its age; offline machines; Lenovo health (Sprint 23 HS-07) |
| Yesterday | The day episode's decisions and open threads |
| Mood | Last check-in, if any |

An optional model pass writes a two-line greeting only.

**Delivery:** the app inbox and Telegram, **once per day**, idempotent per date. A section that is unavailable says so; the brief still sends.

**Acceptance:**
- Two ticks on the same day deliver once.
- A missing trading feed shows "unavailable" in that section only.

### CON-05 — One conversation across clients

`session_id` becomes per person per day by default, shared by web, iOS, Telegram and the watch. Each turn records its `channel`. "New conversation" in any client starts a fresh session explicitly. History rendering shows the channel icon.

**Acceptance:**
- A Telegram turn appears in the web app's history.
- iOS and the watch keep working (`tests/test_ios_contract.py` extended).

### CON-06 — Mood in context (opt-in)

With the setting on, the context assembler adds today's check-in and the 7-day trend as one line ("checked in 2/5 today; trend down"). Jarvis adjusts its tone, never diagnoses, and never stores language-derived mood (brain plan rule).

**Acceptance:** the line is present only with the setting on; a test confirms no mood is written from chat text.

### CON-07 — Feedback with reasons

A thumbs-down asks for a reason: wrong fact, outdated, wrong tool, tone, too long, other text. The reason is stored on the trajectory and included in `GET /api/v1/dataset/export`. Telegram gets inline reason buttons.

**Acceptance:** API and Telegram tests; the export carries reasons.

## Out of scope

- The UI for episodes and review queues (Sprint 22).
- Mail and calendar in the brief (Sprint 19).

## Done when

- Week-old decisions are answerable with dates.
- The brief arrives once each morning.
- Candidates queue for review.
- One conversation spans every client.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-13-CONTINUITY-AND-INITIATIVE.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. The nightly and morning jobs must be idempotent and survive a restart. Numbers in the brief come from Python, never from a model. Memory candidates are never auto-accepted, and sensitive categories are never extracted.
