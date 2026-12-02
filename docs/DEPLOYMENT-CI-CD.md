# EC2 CI/CD Pipeline

This repository uses two GitHub Actions workflows:

- [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs `lint`, `test-sqlite`, `test-postgres` (Postgres 16), `security` (`pip-audit` + `gitleaks`), and the `ci-ok` gate on every push and pull request.
- [`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml) runs on every push to `main` (and manual `workflow_dispatch`, including an optional `rollback` input). After `ci.yml` passes, it deploys to EC2 over SSH using `appleboy/ssh-action` and [`scripts/deploy/activate_ec2_dev.sh`](../scripts/deploy/activate_ec2_dev.sh).

## Required GitHub Secrets

Configure these repository secrets under **Settings → Secrets and variables → Actions**:

| Secret | Purpose |
|---|---|
| `EC2_HOST` | Public IP or DNS name of the EC2 host |
| `EC2_USER` | SSH user (for example `ubuntu`) |
| `EC2_SSH_KEY` | Private PEM key for SSH access |
| `TELEGRAM_BOT_TOKEN` | Optional Telegram bot token for deploy notifications |
| `TELEGRAM_CHAT_ID` | Optional Telegram chat ID for deploy notifications |

## What a deployment does

1. `ci.yml` must pass (`lint`, `test-sqlite`, `test-postgres`, `security`, `ci-ok`).
2. `deploy.yml` fetches the verified commit SHA into the bare mirror `/opt/jarvis/repo.git` on EC2 and extracts tracked files into `/opt/jarvis/releases/<commit-sha>`.
3. `scripts/deploy/activate_ec2_dev.sh` validates `/etc/jarvis.env` (`JARVIS_PASSCODE`, persistent `DATABASE_URL` or `JARVIS_DB_PATH` outside `/opt/jarvis/app`, `WorkingDirectory=/opt/jarvis/app`), builds the release `.venv`, compiles `app/` and `agency/`, backs up any local SQLite databases under `/var/lib/jarvis` to `/var/backups/jarvis`, atomically updates the `/opt/jarvis/app` symlink, and restarts `jarvis.service`.
4. It polls `/health` (`auth_enabled == true`) and `/ready` (`status == "ready"`, `database == "ok"`, `memory_database == "ok"`) against `JARVIS_HOST:JARVIS_PORT` from `/etc/jarvis.env`.
5. If health or readiness fails, it automatically restores the previous release symlink and restarts `jarvis.service`. Manual rollback is also available via **Actions → Deploy to EC2 → Run workflow (`rollback=true`)**.

## Optional AWS OIDC + SSM migration

If you later attach an IAM instance profile with `AmazonSSMManagedInstanceCore` to the EC2 instance and set up GitHub OIDC per [`CI-CD-EC2.md`](CI-CD-EC2.md), `scripts/deploy/activate_ec2_dev.sh` works identically from SSM Run Command as well.