# Dhruv-AI — Tested by Dhruv

**Updated:** 4 Dec 2026 · This is the manual acceptance record. Only Dhruv’s observed result on a named build belongs here. Automated tests, Cursor claims, screenshots without a passing result, and merged PRs do not count as Dhruv sign-off.

The SQLite run of 563 passed tests on `492f8b7` is an automated baseline. It is not a row in the table below.

## Acceptance record

| Feature / user journey | Build SHA / URL | Steps Dhruv performed | Result | Date (IST) | Follow-up |
|---|---|---|---|---|---|
| No passing end-to-end sign-off has been recorded | — | — | **Not yet tested / no pass recorded** | — | Start after a known build SHA is available; record pass or exact failure |

## User-reported failures to retest

These are valuable manual test findings, not passing tests:

- Basic web search requested unnecessary confirmation and returned an error.
- A public page summary was reported as completed although the mission result said no model key was configured and did not contain a real page summary.
- Basic prompts such as “what is Dhruv-AI?” returned no project knowledge; simple software/SEO questions should receive useful built-in/local answers without Groq/Gemini.
- Chat history appeared as new chats after login instead of persistent, selectable conversations.
- Agency and other pages appeared empty or stuck loading.
- Authentication/session expiry produced `Unauthorized` or `Session expired` states in the UI.

Retest each against the exact SHA after the corresponding PR is merged and deployed. Mark **Pass** only when Dhruv confirms the actual user flow works. If it fails, add the precise prompt/actions, screenshot or error, URL, browser/device, time in IST, and build SHA.

## Suggested manual acceptance sequence

1. Sign in, create several chats, title them, group them, reload, sign out/in, and verify history from another browser/device.
2. Ask a greeting, basic English/Hindi question, a Dhruv-AI project question, simple arithmetic, and basic programming/SEO; verify they do not trigger provider escalation or fake missions.
3. Search a current topic and summarize a public URL; verify sources were actually fetched and displayed, or a clear unavailable reason appears.
4. Import a small approved dataset, inspect raw records and skipped/quarantined reasons, search its contents, then undo the import and verify removal.
5. Visit every navigation page; exercise each primary control and confirm real data or a helpful empty/unavailable state.
6. Complete an Agency demo workflow from client intake through project, draft, approval, estimate and reporting; verify another brand cannot access it.
7. Test a sample OCR document and confirm extracted values, confidence, page references, corrections and deletion.
8. Verify mobile layout and voice/device flows on actual devices when those builds are ready.

For every test, record pass/fail; do not mark a whole page “tested” after only opening it.
