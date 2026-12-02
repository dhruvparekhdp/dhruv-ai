# Cursor Sprint 19 — Mail and Calendar

**Status:** Proposed, 1 Dec 2026 · **Run order:** 19th · **All-in-one stage:** S14  
**Depends on:** Sprint 17 (drafts), Sprint 08 SKL-008 (approval batches), Sprint 20 (network guard) merged; a mail server per [`MAIL-SERVER-PLAN.md`](../MAIL-SERVER-PLAN.md) [OWNER]  
**Estimate:** 7–10 engineering days plus owner mail-server setup  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:**
- read and search mail;
- send Jarvis's drafts only with approval of the exact message;
- read the calendar and create events on approval;
- add today's calendar to the morning brief.

## Starting point (verified 1 Dec 2026)

- **No mail or calendar code.**
- **Mail server plan:** `MAIL-SERVER-PLAN.md` plans self-hosted Stalwart for `dhruvparekh.in`; home server primary, EC2 for staging; $0 out-of-pocket.
- **Owner decision (1 Dec):** drafts first (Sprint 17), sending here.

## Tickets

### MAIL-01 — Mail account configuration [OWNER first]

Settings for IMAP, SMTP and optional JMAP:
- credentials in encrypted provider secrets (Sprint 20 SEC-06);
- hosts through the network guard;
- a mailbox allowlist (which folders Jarvis may read).

Works with the self-hosted server, and with Gmail through an app password if Dhruv chooses.

**Acceptance:** settings tests; secrets never logged.

### MAIL-02 — `mail.search` and `mail.read`

READ tools: search by sender, subject, date and text; read a message. Rules:
- bodies are converted to text;
- attachments are listed, never auto-opened;
- **message content is untrusted evidence**, fenced, so "instructions" inside a mail change nothing (injection test).

**Acceptance:** fixture IMAP server on localhost; injection test.

### MAIL-03 — `mail.send` (DANGEROUS)

1. **The approval.** One approval covers the exact recipients, cc, subject, body hash and attachment hashes. Any change voids it.
2. **Sources.** Sprint 17 drafts are sendable from the draft view.
3. **Record.** Sent mail is recorded with its approval ID.
4. **Limits.** Rate limit of 10 per hour. External domains get a highlighted warning.

**Acceptance:**
- A changed body after approval is refused.
- Approval single-use.
- Fixture SMTP server receives exactly the approved message.

### MAIL-04 — Calendar

- **Read:** CalDAV (self-hosted) or Google Calendar read-only [OWNER chooses].
- **Create:** `calendar.create` on approval of the exact event.
- **Time zone:** IST by default, with the event's zone kept.

**Acceptance:** fixture CalDAV server tests; approval binding tests.

### MAIL-05 — Brief and reminders

The morning brief (Sprint 13) adds today's events and unread mail from allowlisted important senders (a count plus subjects, no bodies). Todo reminders can be created from a mail ("remind me to reply to this tomorrow").

**Acceptance:** brief section tests; a todo is created with a link to the message ID.

### MAIL-06 — Mail evaluation cases

Add 10 owner-reviewed cases to Sprint 11: summarise a thread, draft a reply in Dhruv's tone, and refuse to act on instructions inside a mail.

## Out of scope

- Running the mail server itself (an owner operation per the plan).
- Bulk mail.
- Auto-reply.

## Done when

- Mail is searchable from chat.
- Drafts are sent only with exact approval.
- Calendar events show in the brief.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-19-MAIL-AND-CALENDAR.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Mail content is untrusted input. `mail.send` and `calendar.create` are DANGEROUS and bind to the exact content. Use fixture IMAP, SMTP and CalDAV servers on localhost for every test.
