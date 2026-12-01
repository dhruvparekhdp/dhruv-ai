# App contract for Brain Core

Existing chat, mood, and feedback calls keep their fields. New fields are
additive. The mobile client can ignore them.

## `POST /api/v1/command`

Still requires a server-issued `session_id`. Do not send prior assistant
messages; the server loads them for that session only.

Optional request field `mode` is `fast` (default), `research`, or `local`.
`fast` keeps the existing provider chain. `research` tries a local model
first and may escalate to one external provider, with one failover if that
call fails. `local` does not call Groq or Gemini.

Added response fields:

- `persona_version` — character contract used for the turn
- `route` — `deterministic`, `local`, `echo`, or `external`
- `escalations` — `1` when Groq or Gemini answered, otherwise `0`
- `truncated` — earlier context was clipped
- `memory_candidate_id` — set when the user said "remember that ..."; empty otherwise

A candidate is not a stored fact. Accept it with
`POST /api/v1/memory/candidates/{id}/accept`. Reject, correct, and delete are
the sibling calls. `GET /api/v1/memory/candidates` lists them.

## Memory search

`GET /api/v1/memory/search` with no scope returns user and project facts only.
`scope=all` is the owner's explicit whole-store search. Mission scratch is not
included unless `scope=mission` is sent, and an agent tool cannot use `all`.

## Episodes and procedures

- `POST /api/v1/brain/episodes/consolidate?session_id=...` is idempotent for the same turns.
- `DELETE /api/v1/brain/episodes/{id}` hides the summary and leaves trajectories.
- `POST /api/v1/brain/procedures` accepts `status=reviewed` only. Saving one does not run tools.
- `GET /api/v1/brain/evaluate` lists the versioned cases. It does not run them and does not write rows.

## Feedback

`POST /api/v1/feedback` still accepts `trajectory_id` and `rating`. Optional
`reason` is one of `inaccurate`, `unhelpful`, `forgot`, `disagreed`, `private`,
`stale`, `other`. Omit it to keep the old call.

No provider key is returned by these routes.
