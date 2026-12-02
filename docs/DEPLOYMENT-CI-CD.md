# EC2 development CI/CD

CI runs lint, type checks, SQLite and Postgres 16 tests, and security checks on every push and pull request. After all checks pass, a guarded job can deploy **only `main`** to the development EC2 instance over SSH. Pull requests never deploy. This temporary setup uses the same SSH key pattern as the Crypto project; it does not require a new IAM role, S3 bucket, OIDC provider, or SSM setup.

## GitHub setup

Add these as GitHub Actions secrets in the `dhruv-ai` repository (or in its `development` environment):

| Secret | Value |
| --- | --- |
| `EC2_HOST` | Public DNS name or IP address of the development EC2 instance |
| `EC2_USER` | SSH login user for that instance, commonly `ubuntu` |
| `EC2_SSH_KEY` | The matching private SSH key, including its BEGIN/END lines |

The Crypto repository's secrets are repository-scoped, so they do not automatically appear in `dhruv-ai`. Copy them from your local credential source or configure the same values directly in this repository. Never paste the private key into chat, source code, or a GitHub variable.

Add this **repository variable** (not a secret):

| Variable | Value |
| --- | --- |
| `EC2_DEV_DEPLOY_ENABLED` | `true` |

The workflow checks the variable before it will deploy. It also requires all three SSH secrets. If any are missing or malformed, deployment fails with the secret names only; secret values are never printed.

For the current `main` commit, use **Actions → CI → Run workflow → main** after adding the settings. Future successful pushes to `main` deploy automatically. The job remains skipped for pull requests and other branches.

## EC2 requirements

The deployment user must be able to SSH to the instance and run the activation script with `sudo` without an interactive password. The instance must already have:

- A `jarvis` system user and an active `jarvis.service` whose working directory is `/opt/jarvis/app`.
- Python 3.12 and `curl` installed.
- `/etc/jarvis.env` containing `JARVIS_PASSCODE` and a persistent `DATABASE_URL` (Neon) or `JARVIS_DB_PATH` outside the replaceable application directory.
- At least 2 GiB free under `/opt/jarvis` for a release and rollback copy.

The workflow transfers a source archive and checksum to `/tmp` over SCP. EC2 verifies the checksum, extracts the commit into `/opt/jarvis/releases/<commit-sha>`, installs that release's dependencies, switches `/opt/jarvis/app`, restarts the service, and checks `/health` and `/ready`, including both application and memory database readiness. If activation fails, the server switches back to the previous release. Deployment does not reverse database migrations.

The workflow scans the SSH host key at the start of each run and uses strict host-key verification for both transfer and remote activation. To protect against first-connection interception, verify the instance address and later consider pinning a known host key. When the server is managed from home, we can move to OIDC/SSM and tighten deployment identity without changing the release activation checks.
