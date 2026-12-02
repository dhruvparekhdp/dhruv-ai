# CI/CD to EC2

**Status:** Runbook, 1 Dec 2026. Nothing in this file has been applied yet.  
**Goal:**
- **Every push** runs the full checks: lint, types, tests on SQLite *and* Postgres, and security scans.
- **Every merge to `main`** deploys to a staging copy on the EC2 instance.
- **A version tag** deploys to production after Dhruv approves it in GitHub.
- **A failed health check** rolls back automatically.

**Cost:** free.
- GitHub Actions is free for this public repository.
- AWS Systems Manager Run Command, IAM and GitHub OIDC have no charge.
- Nothing new is added to the EC2 bill.

## How it fits together

```text
push / PR ──► CI: lint · typecheck · test (SQLite) · test (Postgres 16) · security
                       │ all green
merge to main ─────────┴──► deploy-staging ──► SSM Run Command ──► /opt/jarvis/bin/deploy.sh staging <sha>
                                                                      build release · backup · switch · health · smoke
tag v* ──► CI ──► [Dhruv approves "production"] ──► deploy-production ──► deploy.sh production <sha>
                                                                      auto-rollback if /ready fails
```

**Why SSM and not SSH.** The crypto engine deploys with `appleboy/ssh-action`, which needs port 22 reachable from GitHub's runners and a long-lived private key in GitHub secrets. With SSM:
- GitHub receives short-lived AWS credentials through OIDC;
- the only permission is "run a command on this one instance";
- no inbound port and no stored key are involved.

Moving the crypto engine to the same pattern later is optional (section 10).

**What production looks like today** (observed 1 Dec 2026 from outside):
- nginx 1.24 on Ubuntu serves `https://52.62.37.4/jarvis/` and redirects HTTP to HTTPS;
- the crypto engine runs on port 8080 on the same instance;
- Jarvis reports Postgres, which is Neon (master plan decision 2).

The internal layout is not visible from outside. Section 1 confirms it before anything changes.

---

## 0. What you need

| Where | Needed |
|---|---|
| Laptop | `aws` CLI v2 signed in as an admin of the account, `gh` CLI signed in as `dhruvparekhdp`, `jq` |
| GitHub | Admin on `dhruvparekhdp/dhruv-ai` |
| EC2 | A shell on the instance (current SSH or EC2 Instance Connect) for the one-time setup |

Set these once in your laptop shell. They are placeholders; **section 1 fills in the real values.**

```bash
export AWS_REGION=ap-southeast-2        # 52.62.x.x is a Sydney range; confirm in section 1
export INSTANCE_ID=i-xxxxxxxxxxxxxxxxx
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export GH_REPO=dhruvparekhdp/dhruv-ai
```

## 1. Discover the current server (read-only)

**From the laptop:**

```bash
aws ec2 describe-instances --region "$AWS_REGION" \
  --filters "Name=ip-address,Values=52.62.37.4" \
  --query 'Reservations[].Instances[].{id:InstanceId,type:InstanceType,profile:IamInstanceProfile.Arn,imds:MetadataOptions.HttpTokens,state:State.Name}' \
  --output table
```

Write down `id` as `INSTANCE_ID`. If `profile` is empty, section 3 adds one. If `imds` says `optional`, section 3 makes it `required` (Sprint 08 SKL-002).

**On the instance:**

```bash
systemctl cat jarvis                         # where the app lives, which env file, which ExecStart
sudo nginx -T 2>/dev/null | grep -n -A12 'location /jarvis'
ls -la /opt/jarvis /var/lib/jarvis 2>/dev/null
sudo grep -E '^(DATABASE_URL|MEMORY_DATABASE_URL|JARVIS_DB_PATH|JARVIS_PORT|JARVIS_SCHEDULE)=' /etc/jarvis.env | sed 's/=.*@/=***@/'
free -m; df -h /; nproc
python3.12 --version
sudo snap services amazon-ssm-agent || systemctl status amazon-ssm-agent --no-pager
curl -fsS http://127.0.0.1:${PORT:-8000}/ready
```

**Record in the PR that applies this runbook:**
- app directory;
- env file path;
- port;
- database variables (masked);
- the nginx `proxy_pass` line;
- free memory and disk.

**Memory check.** If free memory is under about 600 MB with Jarvis and the crypto engine both running, skip the staging service (section 4b) and deploy production only.

## 2. Make CI check both databases

Replace `.github/workflows/ci.yml` with the following. Same jobs as today, plus a Postgres test job, plus a `ci-ok` job that branch protection can require.

```yaml
name: CI

on:
  push:
  pull_request:
  workflow_call:

permissions:
  contents: read

concurrency:
  group: ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: |
            requirements.txt
            requirements-dev.txt
            requirements-mcp.txt
      - run: python -m pip install -r requirements-dev.txt
      - run: make lint
      - run: make typecheck

  test-sqlite:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: |
            requirements.txt
            requirements-dev.txt
      - run: python -m pip install -r requirements-dev.txt
      - run: make test

  test-postgres:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_USER: jarvis
          POSTGRES_PASSWORD: jarvis
          POSTGRES_DB: jarvis_test
        ports: ["5432:5432"]
        options: >-
          --health-cmd "pg_isready -U jarvis -d jarvis_test"
          --health-interval 5s --health-timeout 5s --health-retries 10
    env:
      JARVIS_TEST_DATABASE_URL: postgresql://jarvis:jarvis@localhost:5432/jarvis_test
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: |
            requirements.txt
            requirements-dev.txt
      - run: python -m pip install -r requirements-dev.txt
      - run: make test

  security:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: |
            requirements.txt
            requirements-dev.txt
            requirements-mcp.txt
      - run: python -m pip install -r requirements-dev.txt
      - run: make security

  ci-ok:
    needs: [lint, test-sqlite, test-postgres, security]
    runs-on: ubuntu-latest
    steps:
      - run: echo "all checks passed"
```

The Postgres job runs the identical suite through `JARVIS_TEST_DATABASE_URL`, which `tests/conftest.py` already supports. Run it locally before touching storage:

```bash
docker run -d --name jarvis-pg -e POSTGRES_USER=jarvis -e POSTGRES_PASSWORD=jarvis \
  -e POSTGRES_DB=jarvis_test -p 5432:5432 postgres:16
JARVIS_TEST_DATABASE_URL=postgresql://jarvis:jarvis@localhost:5432/jarvis_test .venv/bin/python -m pytest -q
```

## 3. AWS: let GitHub run one command on one instance

### 3a. Instance role, so SSM can reach the instance

Skip this if section 1 showed a profile that already has `AmazonSSMManagedInstanceCore`.

```bash
cat > /tmp/ec2-trust.json <<'EOF'
{ "Version": "2012-10-17",
  "Statement": [{ "Effect": "Allow", "Principal": { "Service": "ec2.amazonaws.com" }, "Action": "sts:AssumeRole" }] }
EOF
aws iam create-role --role-name jarvis-ec2-ssm --assume-role-policy-document file:///tmp/ec2-trust.json
aws iam attach-role-policy --role-name jarvis-ec2-ssm \
  --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
aws iam create-instance-profile --instance-profile-name jarvis-ec2-ssm
aws iam add-role-to-instance-profile --instance-profile-name jarvis-ec2-ssm --role-name jarvis-ec2-ssm
aws ec2 associate-iam-instance-profile --region "$AWS_REGION" \
  --instance-id "$INSTANCE_ID" --iam-instance-profile Name=jarvis-ec2-ssm
```

If the instance already has a profile with other permissions, attach `AmazonSSMManagedInstanceCore` to *that* role instead of replacing the profile.

Wait about a minute, then confirm the instance is managed:

```bash
aws ssm describe-instance-information --region "$AWS_REGION" \
  --filters "Key=InstanceIds,Values=$INSTANCE_ID" \
  --query 'InstanceInformationList[].{id:InstanceId,ping:PingStatus,agent:AgentVersion}' --output table
```

`ping` must be `Online`. If it is not, restart the agent on the instance:

```bash
sudo snap restart amazon-ssm-agent
```

### 3b. Require IMDSv2

This blocks the metadata-credential risk from the skill audit (SKL-002).

```bash
aws ec2 modify-instance-metadata-options --region "$AWS_REGION" --instance-id "$INSTANCE_ID" \
  --http-tokens required --http-put-response-hop-limit 1 --http-endpoint enabled
```

Then, on the instance, check that both apps still start cleanly:

```bash
sudo systemctl restart jarvis crypto-engine
curl -fsS http://127.0.0.1:8000/ready
curl -fsS http://127.0.0.1:8080/health
```

The AWS SDKs and the SSM agent already use IMDSv2.

### 3c. GitHub OIDC provider and deploy role

Create the OIDC provider once per account:

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com
```

If your CLI version insists on a thumbprint, add `--thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1`. AWS no longer relies on it for GitHub.

**Trust policy.** Only this repository's `staging` and `production` environments may assume the role:

```bash
cat > /tmp/gh-trust.json <<EOF
{ "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Federated": "arn:aws:iam::${ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com" },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": { "token.actions.githubusercontent.com:aud": "sts.amazonaws.com" },
      "StringLike": { "token.actions.githubusercontent.com:sub": [
        "repo:${GH_REPO}:environment:staging",
        "repo:${GH_REPO}:environment:production" ] }
    } }] }
EOF
aws iam create-role --role-name jarvis-github-deploy --assume-role-policy-document file:///tmp/gh-trust.json
```

**Permissions.** Run the stock shell document on this one instance and read the result; nothing else:

```bash
cat > /tmp/gh-deploy-policy.json <<EOF
{ "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": "ssm:SendCommand",
      "Resource": [
        "arn:aws:ec2:${AWS_REGION}:${ACCOUNT_ID}:instance/${INSTANCE_ID}",
        "arn:aws:ssm:${AWS_REGION}::document/AWS-RunShellScript" ] },
    { "Effect": "Allow",
      "Action": ["ssm:GetCommandInvocation", "ssm:ListCommandInvocations"],
      "Resource": "*" } ] }
EOF
aws iam put-role-policy --role-name jarvis-github-deploy \
  --policy-name jarvis-ssm-deploy --policy-document file:///tmp/gh-deploy-policy.json
aws iam get-role --role-name jarvis-github-deploy --query Role.Arn --output text   # → AWS_DEPLOY_ROLE_ARN
```

## 4. One-time server setup

All commands run on the instance as a sudo user.

### 4a. Release layout and the deploy script

Releases live side by side, and `current` is a symlink, so switching and rolling back are instant:

```text
/opt/jarvis/
  repo.git/                  bare mirror of GitHub
  releases/<sha>/            one checkout + its own .venv per deploy (last 5 kept)
  current -> releases/<sha>  production
  staging -> releases/<sha>  staging (optional)
  bin/deploy.sh              root-owned; installed by hand, not pulled on each deploy
/var/lib/jarvis/             production state (HOME, model cache, SQLite files)
/var/lib/jarvis-staging/     staging state
/var/backups/jarvis/         pre-deploy backups (last 10)
```

```bash
sudo mkdir -p /opt/jarvis/releases /opt/jarvis/bin /var/backups/jarvis
sudo chown -R jarvis:jarvis /opt/jarvis/releases
sudo -u jarvis git clone --mirror https://github.com/dhruvparekhdp/dhruv-ai.git /opt/jarvis/repo.git
sudo apt install -y sqlite3 jq
```

**Install the deploy script.** It is root-owned and installed by hand. A change to it is a reviewed, manual step, so a bad commit cannot rewrite the deployer.

```bash
sudo install -o root -g root -m 0755 /dev/stdin /opt/jarvis/bin/deploy.sh <<'DEPLOY'
#!/usr/bin/env bash
# Usage: deploy.sh <production|staging> <git-sha> | deploy.sh <production|staging> --rollback
set -euo pipefail
ENVIRONMENT="$1"; TARGET="$2"
case "$ENVIRONMENT" in
  production) SERVICE=jarvis;          LINK=/opt/jarvis/current; PORT=8000; ENV_FILE=/etc/jarvis.env;;
  staging)    SERVICE=jarvis-staging;  LINK=/opt/jarvis/staging; PORT=8001; ENV_FILE=/etc/jarvis-staging.env;;
  *) echo "unknown environment $ENVIRONMENT" >&2; exit 2;;
esac
RELEASES=/opt/jarvis/releases
STATE="/opt/jarvis/.previous-$ENVIRONMENT"
log(){ echo "[deploy:$ENVIRONMENT] $*"; }

health() {
  for i in $(seq 1 20); do
    if body=$(curl -fsS --max-time 5 "http://127.0.0.1:$PORT/ready") && echo "$body" | jq -e '.status=="ready"' >/dev/null; then
      log "ready after $i attempt(s)"; return 0; fi
    sleep 3
  done
  return 1
}

smoke() {
  local pass; pass=$(grep -E '^JARVIS_PASSCODE=' "$ENV_FILE" | cut -d= -f2-)
  curl -fsS --max-time 10 -H "X-Jarvis-Passcode: $pass" "http://127.0.0.1:$PORT/api/v1/greeting" >/dev/null
  curl -fsS --max-time 10 -H "X-Jarvis-Passcode: $pass" "http://127.0.0.1:$PORT/api/v1/agents" | jq -e '.agents|length>0' >/dev/null
}

switch_to() { ln -sfn "$1" "$LINK.new" && mv -T "$LINK.new" "$LINK"; systemctl restart "$SERVICE"; }

if [ "$TARGET" = "--rollback" ]; then
  PREV=$(cat "$STATE" 2>/dev/null || true); [ -n "$PREV" ] && [ -d "$PREV" ] || { log "no previous release"; exit 1; }
  log "rolling back to $PREV"; switch_to "$PREV"; health && exit 0; exit 1
fi

SHA="$TARGET"; [[ "$SHA" =~ ^[0-9a-f]{40}$ ]] || { log "expected a full commit sha"; exit 2; }
REL="$RELEASES/$SHA"

log "fetching $SHA"
sudo -u jarvis git -C /opt/jarvis/repo.git fetch --prune origin '+refs/heads/*:refs/heads/*' '+refs/tags/*:refs/tags/*'
if [ ! -d "$REL" ]; then
  sudo -u jarvis mkdir -p "$REL"
  sudo -u jarvis git -C /opt/jarvis/repo.git archive "$SHA" | sudo -u jarvis tar -x -C "$REL"
  log "building venv"
  sudo -u jarvis python3.12 -m venv "$REL/.venv"
  sudo -u jarvis env PIP_CACHE_DIR=/opt/jarvis/.pip-cache "$REL/.venv/bin/pip" install -q --upgrade pip
  sudo -u jarvis env PIP_CACHE_DIR=/opt/jarvis/.pip-cache "$REL/.venv/bin/pip" install -q -r "$REL/requirements.txt"
fi

log "backing up state"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
for db in $(find "/var/lib/$SERVICE" -maxdepth 2 -name '*.db' 2>/dev/null); do
  sqlite3 "$db" ".backup '/var/backups/jarvis/$(basename "$db" .db)-$ENVIRONMENT-$STAMP.db'"
done
ls -1t /var/backups/jarvis/* 2>/dev/null | tail -n +11 | xargs -r rm -f

readlink -f "$LINK" > "$STATE" 2>/dev/null || true
log "switching to $SHA"; switch_to "$REL"

if health && smoke; then
  log "healthy"
  ls -1dt "$RELEASES"/*/ | tail -n +6 | while read -r old; do
    [ "$(readlink -f /opt/jarvis/current)/" = "$old" ] || [ "$(readlink -f /opt/jarvis/staging 2>/dev/null)/" = "$old" ] || rm -rf "$old"
  done
  exit 0
fi

log "FAILED health/smoke; rolling back"
journalctl -u "$SERVICE" -n 60 --no-pager || true
PREV=$(cat "$STATE" 2>/dev/null || true)
if [ -n "$PREV" ] && [ -d "$PREV" ]; then switch_to "$PREV"; health || log "previous release also unhealthy"; fi
exit 1
DEPLOY
```

**What the smoke check does not do.** It uses only endpoints that do not call a model, so a deploy never spends tokens. The live model smoke (Sprint 08 BRN-001's table) is run by Dhruv after a deploy, not by the pipeline.

**Database changes.** Jarvis creates and extends tables at startup (`CREATE TABLE IF NOT EXISTS`, additive columns). A rollback is safe while schema changes stay additive. A destructive schema change needs its own reviewed migration and a fresh Neon branch or `pg_dump` backup before deploy.

**Neon backups.** Neon keeps a point-in-time restore window; check the length on your plan in the Neon console. For a copy you control, run before risky releases:

```bash
sudo apt install -y postgresql-client-16   # match Neon's major version
pg_dump --format=custom "$DATABASE_URL" -f /var/backups/jarvis/neon-$(date -u +%Y%m%dT%H%M%SZ).dump
```

### 4b. Point systemd at `current`, and add staging

Change the production unit to run from the symlink. Keep the existing env file and state directory exactly as section 1 found them:

```bash
sudo systemctl edit --full jarvis
#   WorkingDirectory=/opt/jarvis/current
#   ExecStart=/opt/jarvis/current/.venv/bin/python -m app
#   ReadWritePaths=/var/lib/jarvis
```

**Staging** (optional; skip if section 1 showed little free memory). It uses its own port, state, passcode and SQLite database, and never Neon. It also uses no Telegram token and has the scheduler off, so it never messages Dhruv or touches production data.

```bash
sudo install -o root -g jarvis -m 0640 /dev/null /etc/jarvis-staging.env
sudoedit /etc/jarvis-staging.env
#   JARVIS_PASSCODE=<different long random value>
#   JARVIS_HOST=127.0.0.1
#   JARVIS_PORT=8001
#   JARVIS_DB_PATH=/var/lib/jarvis-staging/jarvis_system.db
#   JARVIS_SCHEDULE=0
#   JARVIS_TELEGRAM_POLL=0
#   GROQ_API_KEY=<same key is fine; staging usage counts against the same quota>

sudo cp /etc/systemd/system/jarvis.service /etc/systemd/system/jarvis-staging.service
sudo sed -i -e 's#/opt/jarvis/current#/opt/jarvis/staging#g' \
  -e 's#/etc/jarvis.env#/etc/jarvis-staging.env#' \
  -e 's#StateDirectory=jarvis#StateDirectory=jarvis-staging#' \
  -e 's#/var/lib/jarvis\b#/var/lib/jarvis-staging#g' \
  -e 's#^Description=.*#Description=Jarvis (staging)#' /etc/systemd/system/jarvis-staging.service
sudo systemctl daemon-reload
```

### 4c. First deploy by hand: the cutover

```bash
SHA=$(git ls-remote https://github.com/dhruvparekhdp/dhruv-ai.git refs/heads/main | cut -f1)
sudo /opt/jarvis/bin/deploy.sh production "$SHA"
sudo systemctl enable --now jarvis-staging && sudo /opt/jarvis/bin/deploy.sh staging "$SHA"   # if staging
```

**If the cutover fails:**
1. Restore the unit with `sudo systemctl revert jarvis`. Use `systemctl edit --full` back to `/opt/jarvis/app` if `revert` does not apply.
2. Run `sudo systemctl restart jarvis`.

The old `/opt/jarvis/app` directory is left untouched until a week of clean deploys.

### 4d. nginx: staging route

Production's `location /jarvis/` stays as it is. Add staging beside it, in the same `server` block that section 1's `nginx -T` showed:

```nginx
location /jarvis-staging/ {
    proxy_pass http://127.0.0.1:8001/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 120s;
}
```

Apply it:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

WebSocket headers are required: the PWA's live feed and node agents use WebSockets.

## 5. GitHub: environments, secrets, protection

```bash
gh auth status
ME=$(gh api user --jq .id)

# Environments. Production waits for Dhruv's approval; staging does not.
gh api -X PUT "repos/$GH_REPO/environments/staging" >/dev/null
gh api -X PUT "repos/$GH_REPO/environments/production" --input - <<EOF
{ "reviewers": [ { "type": "User", "id": $ME } ],
  "deployment_branch_policy": { "protected_branches": false, "custom_branch_policies": true } }
EOF
gh api -X POST "repos/$GH_REPO/environments/production/deployment-branch-policies" \
  -f name='v*' -f type=tag

# Values the workflow needs. The role ARN and instance id are not secrets, but keep them out of the YAML.
gh variable set AWS_REGION --body "$AWS_REGION"
gh variable set EC2_INSTANCE_ID --body "$INSTANCE_ID"
gh variable set AWS_DEPLOY_ROLE_ARN --body "arn:aws:iam::${ACCOUNT_ID}:role/jarvis-github-deploy"
# Optional: the same Telegram bot the crypto engine uses for deploy notices
gh secret set TELEGRAM_BOT_TOKEN
gh secret set TELEGRAM_CHAT_ID

# main only accepts changes whose checks passed
gh api -X PUT "repos/$GH_REPO/branches/main/protection" --input - <<'EOF'
{ "required_status_checks": { "strict": true, "contexts": ["ci-ok"] },
  "enforce_admins": false,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "allow_force_pushes": false, "allow_deletions": false }
EOF
```

`enforce_admins: false` keeps an emergency path for Dhruv. Set it to `true` once the pipeline has run cleanly for a few weeks.

## 6. The deploy workflow

Create `.github/workflows/deploy.yml`:

```yaml
name: Deploy

on:
  push:
    branches: [main]
    tags: ["v*"]
  workflow_dispatch:
    inputs:
      environment:
        description: staging or production
        required: true
        default: staging
        type: choice
        options: [staging, production]
      rollback:
        description: Roll back to the previous release instead of deploying
        type: boolean
        default: false

permissions:
  contents: read
  id-token: write          # OIDC token for AWS; no stored AWS keys

concurrency:
  group: deploy-${{ github.ref }}
  cancel-in-progress: false   # never interrupt a deploy halfway

jobs:
  ci:
    if: ${{ !inputs.rollback }}
    uses: ./.github/workflows/ci.yml

  plan:
    runs-on: ubuntu-latest
    outputs:
      environment: ${{ steps.pick.outputs.environment }}
    steps:
      - id: pick
        run: |
          if [ "${{ github.event_name }}" = "workflow_dispatch" ]; then env="${{ inputs.environment }}"
          elif [[ "${{ github.ref }}" == refs/tags/v* ]]; then env=production
          else env=staging; fi
          echo "environment=$env" >> "$GITHUB_OUTPUT"

  deploy:
    needs: [ci, plan]
    if: ${{ always() && (needs.ci.result == 'success' || (inputs.rollback && needs.ci.result == 'skipped')) }}
    runs-on: ubuntu-latest
    environment: ${{ needs.plan.outputs.environment }}   # production pauses here for approval
    timeout-minutes: 30
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.AWS_DEPLOY_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Run deploy.sh on the instance via SSM
        env:
          ENVIRONMENT: ${{ needs.plan.outputs.environment }}
          TARGET: ${{ inputs.rollback && '--rollback' || github.sha }}
        run: |
          set -euo pipefail
          params=$(jq -nc --arg c "/opt/jarvis/bin/deploy.sh $ENVIRONMENT $TARGET" '{commands:[$c], executionTimeout:["1500"]}')
          id=$(aws ssm send-command --instance-ids "${{ vars.EC2_INSTANCE_ID }}" \
                 --document-name AWS-RunShellScript --comment "jarvis $ENVIRONMENT ${GITHUB_SHA::7}" \
                 --parameters "$params" --query Command.CommandId --output text)
          echo "SSM command $id"
          for i in $(seq 1 150); do
            status=$(aws ssm get-command-invocation --command-id "$id" --instance-id "${{ vars.EC2_INSTANCE_ID }}" \
                       --query Status --output text 2>/dev/null || echo Pending)
            case "$status" in Success|Failed|Cancelled|TimedOut) break;; esac
            sleep 10
          done
          aws ssm get-command-invocation --command-id "$id" --instance-id "${{ vars.EC2_INSTANCE_ID }}" \
            --query '[StandardOutputContent, StandardErrorContent]' --output text | tail -n 80
          [ "$status" = "Success" ] || { echo "::error::deploy $status"; exit 1; }

      - name: Telegram notice
        if: ${{ always() }}
        env:
          TG_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TG_CHAT: ${{ secrets.TELEGRAM_CHAT_ID }}
          RESULT: ${{ job.status }}
          ENVIRONMENT: ${{ needs.plan.outputs.environment }}
        run: |
          [ -n "$TG_TOKEN" ] && [ -n "$TG_CHAT" ] || exit 0
          curl -s -X POST "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" -d "chat_id=${TG_CHAT}" \
            --data-urlencode "text=Jarvis ${ENVIRONMENT} deploy ${RESULT}: ${GITHUB_SHA::7} (${GITHUB_REF_NAME})" >/dev/null || true
```

**Why the deploy job waits for CI.** `ci.yml` is reused through `workflow_call`, so a deploy never runs code that failed any check. The `production` environment pauses the job until Dhruv clicks **Approve** in GitHub, or on the GitHub mobile app.

## 7. Day-to-day use

```bash
# Develop on a branch, open a PR: CI runs (both databases)
gh pr create --fill

# Merge: CI runs again on main, then staging deploys automatically
gh pr merge --squash

# Check staging: https://52.62.37.4/jarvis-staging/  (staging passcode)

# Release to production: tag, then approve in GitHub
git tag -a v2026.12.01 -m "Sprint 08 Part A" && git push origin v2026.12.01
gh run watch                                  # shows "waiting for approval" until you approve

# Roll back production to the previous release
gh workflow run deploy.yml -f environment=production -f rollback=true

# See what is running
aws ssm send-command --instance-ids "$INSTANCE_ID" --document-name AWS-RunShellScript \
  --parameters 'commands=["readlink -f /opt/jarvis/current /opt/jarvis/staging; systemctl is-active jarvis jarvis-staging"]' \
  --query Command.CommandId --output text
```

**After a production deploy, Dhruv:**
1. Runs the live smoke prompts from Sprint 08 BRN-001 in the app. These are model calls, so a person runs them.
2. Approves any data migrations noted in the release.

## 8. Verify the pipeline once, end to end

| Check | How | Expected |
|---|---|---|
| CI blocks bad code | Push a branch with a failing test | `ci-ok` red; merge blocked |
| Postgres coverage | Look at the `test-postgres` job | Same test count as SQLite |
| Staging deploys | Merge a docs-only PR | Staging serves the new commit (`readlink -f /opt/jarvis/staging`) |
| Production waits | Push a `v*` tag | Run pauses at "Waiting for review" |
| Auto-rollback | On staging, deploy a commit whose `/ready` fails (e.g. an env check that refuses start) | Job fails; staging back on the previous release; Telegram says failed |
| Manual rollback | `gh workflow run deploy.yml -f environment=production -f rollback=true` | Previous release serving |
| No open ports added | `aws ec2 describe-security-groups` for the instance | No new inbound rules |
| IMDSv2 | `aws ec2 describe-instances … MetadataOptions.HttpTokens` | `required` |

Record the results, with dates, in the PR that introduces the workflow.

## 9. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | Job not in a `staging`/`production` environment, or repo name differs in the trust policy | Check `environment:` in the job and the `sub` patterns |
| SSM `InvalidInstanceId` | Agent offline or no instance profile | Section 3a; `sudo snap restart amazon-ssm-agent` |
| Deploy times out during `pip install` | Low memory on a small instance (FastEmbed/ONNX wheels) | Add 1–2 GB swap; the pip cache makes later deploys fast |
| `/ready` reports a database error | Neon asleep or credentials changed | Retry; check `DATABASE_URL` in `/etc/jarvis.env` |
| Staging messages Dhruv on Telegram | Staging env has a bot token | Remove it from `/etc/jarvis-staging.env` |

## 10. Later: the crypto engine on the same pattern

The crypto engine's workflow can switch from SSH to the same OIDC + SSM pattern:
- add `repo:dhruvparekhdp/<crypto repo>:environment:production` to the trust policy;
- give it its own `deploy.sh` mode.

After that, port 22 can be closed to the internet, and both repositories deploy without any stored server key.
