# Dhruv-AI — Merged into `main`

**Updated:** 4 Dec 2026 · PRs listed here are merged into the stated mainline. Merge does not imply that EC2 is serving the commit or that Dhruv has manually accepted the feature. Keep those deployment and user-test records separate.

## Source of truth

`origin/main` = `492f8b7b558531575aa6f67270e0fd11935bc959` — “Fix expired sessions and seed reversible memory POC”, 3 Dec 2026, 12:09 IST.

Fetched 4 Dec 2026. Each SHA below is an ancestor of that commit (`git merge-base --is-ancestor`).

## Confirmed PR stack included in `origin/main`

| PR | Scope / branch relationship | Commit in main | Date (IST) | Mainline status |
|---:|---|---|---|---|
| #39 | `sprint/next-wave` → `sprint/next-foundations` | `3b3d5fe75e14db7e36ff1f7c448937185e2d7a87` | 1 Dec 2026, 16:17 | Ancestor of origin/main. Not ported again. |
| #40 | `sprint/agency-closeout` → `sprint/next-wave` | `6b3244c9273925eaf89cdee5e0e5260e928617ee` | 1 Dec 2026, 16:17 | Ancestor of origin/main. Not ported again. |
| #41 | `sprint/41-44` → `sprint/agency-closeout` | `725782a87a05476ffccd2c8ac7ced070210ac178` | 1 Dec 2026, 16:17 | Ancestor of origin/main. Not ported again. |
| #46 | Private dataset indexing and review dashboard | `3a294da8ef5c6f8415601e78ff9b166289623207` | 2 Dec 2026, 17:31 | Ancestor of origin/main. This is the feature commit on main, not a separate merge commit. |
| #47 | Simple SSH deploy for EC2 development | `7c5f79c1d1953fe1796287c31758895ae95b6ef4` | 2 Dec 2026, 18:10 | Ancestor of origin/main. |
| #48 | Expired sessions and reversible memory POC | `492f8b7b558531575aa6f67270e0fd11935bc959` | 3 Dec 2026, 12:09 | Merged into origin/main. |
| #49 | S0 baseline and four Dhruv-AI trackers | `c3fdec0a00b70b7c928bf820ffe77c9ec4bc98d5` | 4 Dec 2026, 02:45 | Current origin/main. |

No other pull requests were open at the time of this check.

## Deployment status

| Environment | Exact running SHA | Smoke-test evidence | Status |
|---|---|---|---|
| EC2 | Not read | No health response was collected for a public host during this baseline | **Not verified** |

A merged SHA is not a deployed SHA. Update this table only after reading the release the instance is actually serving.

## Next update rule

When a PR lands, add its number, one-line scope, full merge SHA, merge date, and the main branch SHA containing it. If the work is later reverted, mark it reverted and link the revert PR rather than deleting history.
