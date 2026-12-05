# Dhruv-AI — Merged into `main`

**Updated:** 5 Dec 2026 · PRs listed here are merged into the stated mainline. Merge does not imply that EC2 is serving the commit or that Dhruv has manually accepted the feature. Keep those deployment and user-test records separate.

## Source of truth

`origin/main` = `454066753ea5dfd0c8c0ee5b1982d3ab79181659` — “Allow public NAT64 (64:ff9b::/96) targets in netguard after validating embedded IPv4”, 5 Dec 2026, 15:39 IST.

Fetched 5 Dec 2026. Each SHA below is an ancestor of that commit (`git merge-base --is-ancestor`).

## Confirmed PR stack included in `origin/main`

| PR | Scope / branch relationship | Commit in main | Date (IST) | Mainline status |
|---:|---|---|---|---|
| #39 | `sprint/next-wave` → `sprint/next-foundations` | `3b3d5fe75e14db7e36ff1f7c448937185e2d7a87` | 1 Dec 2026, 16:17 | Ancestor of origin/main. Not ported again. |
| #40 | `sprint/agency-closeout` → `sprint/next-wave` | `6b3244c9273925eaf89cdee5e0e5260e928617ee` | 1 Dec 2026, 16:17 | Ancestor of origin/main. Not ported again. |
| #41 | `sprint/41-44` → `sprint/agency-closeout` | `725782a87a05476ffccd2c8ac7ced070210ac178` | 1 Dec 2026, 16:17 | Ancestor of origin/main. Not ported again. |
| #46 | Private dataset indexing and review dashboard | `3a294da8ef5c6f8415601e78ff9b166289623207` | 2 Dec 2026, 17:31 | Ancestor of origin/main. |
| #47 | Simple SSH deploy for EC2 development | `7c5f79c1d1953fe1796287c31758895ae95b6ef4` | 2 Dec 2026, 18:10 | Ancestor of origin/main. |
| #48 | Expired sessions and reversible memory POC | `492f8b7b558531575aa6f67270e0fd11935bc959` | 3 Dec 2026, 12:09 | Ancestor of origin/main. |
| #49 | S0 baseline and four Dhruv-AI trackers | `c3fdec0a00b70b7c928bf820ffe77c9ec4bc98d5` | 4 Dec 2026, 02:45 | Ancestor of origin/main. |
| #50–#56 | S1–S7 integrate stack (auth/ops, chats, pages, import, brain search, evals, missions) | `0cf9d2f6bfe57fbd9cc7276a2eb74c8491a172d1` (integrate tip) | 5 Dec 2026 | Ancestor of origin/main. |
| — | Mission provider keys, public web reads, echo tool missions | `fdd17bd` | 5 Dec 2026 | Ancestor of origin/main. |
| — | AI Gateway provider form presets | `fa13c8f` | 5 Dec 2026 | Ancestor of origin/main. |
| — | NAT64 public targets in netguard | `21d055c` | 5 Dec 2026, 15:39 | Current origin/main. |

| #63 | Integrate S8–S12 tests + gitleaks allowlist | `3cefda9` (merge) | 5 Dec 2026 | Ancestor of origin/main. Supersedes #57–#61. |
| #62 | UI Happy Journey: BE-FIX + UI-BUG + UI-FEAT | `4540667` (merge) | 5 Dec 2026 | Current origin/main tip includes this merge. |

## Deployment status

| Environment | Exact running SHA | Smoke-test evidence | Status |
|---|---|---|---|
| EC2 | Not read | No health response was collected for a public host during this baseline | **Not verified** |

A merged SHA is not a deployed SHA. Update this table only after reading the release the instance is actually serving.

## Next update rule

When a PR lands, add its number, one-line scope, full merge SHA, merge date, and the main branch SHA containing it. If the work is later reverted, mark it reverted and link the revert PR rather than deleting history.
