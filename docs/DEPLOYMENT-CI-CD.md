# EC2 development CI/CD

This pipeline runs the existing CI jobs for every pull request and push. After every successful push to `main`, it can publish an immutable source archive to S3 and deploy it to the EC2 **development** host through Systems Manager (SSM). It does not deploy pull request branches or production.

Deployment is disabled until `EC2_DEV_DEPLOY_ENABLED=true` and the AWS configuration below exists. The EC2 deployment uses an atomic `/opt/jarvis/app` release symlink, preserves `/etc/jarvis.env` and data outside the code directory, runs an authenticated health check, and restores the previous code release if startup fails. A rollback restores application code only; it does not roll back database migrations.

## One-time AWS setup

Use the EC2 instance's existing region. The instance must be an SSM managed node with a working SSM Agent and an instance profile. Do not open SSH, app, Postgres, or Ollama inbound ports for this pipeline.

1. Create a private S3 bucket in the same region as the EC2 instance. Enable S3 Block Public Access and default encryption. Add a lifecycle rule to expire `jarvis-dev/` objects after 14–30 days.
2. Give the EC2 instance profile `AmazonSSMManagedInstanceCore` and `s3:GetObject` only for `arn:aws:s3:::<artifact-bucket>/jarvis-dev/*` (plus bucket listing only if your S3 policy requires it). Do not give the instance role access to upload artifacts.
3. Create the GitHub Actions OIDC provider for `token.actions.githubusercontent.com` if it is not already present. Create a role trusted only for this repository's `development` GitHub Environment. Use audience `sts.amazonaws.com` and a subject condition for `repo:dhruvparekhdp/dhruv-ai:environment:development`. Verify the repository's actual OIDC `sub` claim in an initial run before finalizing the trust policy; GitHub documents claim formats that can vary by repository and environment.
4. Limit the GitHub deploy role to `s3:PutObject` for `arn:aws:s3:::<artifact-bucket>/jarvis-dev/*`; `ssm:SendCommand` for the EC2 instance ARN and `AWS-RunShellScript` document; and `ssm:GetCommandInvocation` for polling. Do not grant `iam:*`, `ec2:*`, `ssm:*`, or broad S3 access. Restrict the instance ID/SSM target to the dev instance.
5. Check the host: SSM online; `jarvis.service` installed and active; `WorkingDirectory=/opt/jarvis/app`; Python 3.12, `curl`, and AWS CLI present; `/etc/jarvis.env` readable by root and contains a passcode plus a persistent database setting (`DATABASE_URL` or `JARVIS_DB_PATH`); SQLite data, if used, lives outside `/opt/jarvis/app`. The deploy script refuses a local SQLite file inside the replaceable app directory. Keep provider keys and database URLs only on the host.
6. Check at least 2 GiB is free under `/opt/jarvis`; each release gets its own virtual environment so the previous release remains available for rollback. Monitor disk after deployments.

The workflow uses short-lived GitHub OIDC credentials through the official AWS credentials action; do not create long-lived AWS access keys in GitHub. See [GitHub OIDC for AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) and [AWS Systems Manager Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html).

## GitHub Environment variables

Create a GitHub Environment named `development`, then set these **environment variables** (they are identifiers, not credentials):

| Variable | Value |
|---|---|
| `EC2_DEV_DEPLOY_ENABLED` | `true` only after all setup and the first deployment review are complete; unset/false keeps deploy skipped |
| `AWS_DEPLOY_ROLE_ARN` | ARN of the restricted OIDC deployment role |
| `AWS_REGION` | Region containing the dev EC2/SSM node |
| `AWS_ACCOUNT_ID` | Expected AWS account ID, used by the credentials action |
| `EC2_DEV_INSTANCE_ID` | The one EC2 dev instance ID |
| `DEV_ARTIFACT_BUCKET` | Private S3 bucket for versioned release archives |

Set the GitHub Environment deployment branch rule to `main`. Optionally require a human reviewer for the first deployment; ordinary pushes still deploy automatically once the environment is configured.

## What a deployment does

1. `lint`, `test`, and `security` must pass in the same CI run.
2. On a push or manual run for `main`, the gated deployment job packages only tracked files at that commit with `git archive`; untracked files, the nested clone, local database files and private exports are excluded.
3. GitHub Actions assumes the restricted AWS role with OIDC, uploads the archive and checksum to `s3://<bucket>/jarvis-dev/<commit-sha>/`, then starts one SSM Run Command.
4. The EC2 host verifies the archive checksum, extracts to `/opt/jarvis/releases/<commit-sha>`, installs dependencies in that release's `.venv`, and runs a compile check.
5. `scripts/deploy/activate_ec2_dev.sh` atomically switches `/opt/jarvis/app`, restarts `jarvis.service`, and checks `GET /health` on loopback for a successful response with `auth_enabled: true`.
6. Failed activation restores the previous application path and restarts the service. Database changes are not automatically reverted; review migrations and make a database backup before deployment when a change requires one.

## First activation and later operation

Keep `EC2_DEV_DEPLOY_ENABLED` unset until the OIDC trust, S3 bucket, EC2 instance profile, SSM connectivity, service path, auth and persistent database path have been verified. Then enable the variable and use **Actions → CI → Run workflow** on `main` for the first deployment. Once that run is successful, every later successful CI run caused by a push to `main` deploys automatically. Pull request runs never deploy.

The current setup guide describes the instance service and environment file: [`SETUP-EC2.md`](SETUP-EC2.md). This pipeline does not set up AWS roles, upload secrets, change the instance security group, merge feature PRs, or deploy to production.