# EC2 development CI/CD

The CI workflow runs lint, type checks, SQLite tests, Postgres 16 tests, and security checks on every push and pull request. A guarded deployment job can deploy **only from `main`** to the development EC2 instance through AWS Systems Manager (SSM). It does not use SSH keys and does not deploy to production.

The deployment job remains skipped until the repository variable `EC2_DEV_DEPLOY_ENABLED=true` and the AWS and GitHub configuration below are in place. Once enabled, a successful push to `main` triggers an automatic dev deployment after all checks pass. Pull request workflows never deploy.

## One-time AWS setup

Use the EC2 instance's existing region (`ap-southeast-2`) for S3, SSM, and the GitHub deployment role.

1. Create a private S3 bucket in that region. Keep S3 Block Public Access enabled, enable default encryption, and expire `jarvis-dev/` artifacts after 14–30 days.
2. Attach an EC2 instance profile that includes `AmazonSSMManagedInstanceCore` and read access only to `arn:aws:s3:::<bucket>/jarvis-dev/*`. The instance must show as an online managed node in Systems Manager.
3. Create the GitHub OIDC identity provider for `token.actions.githubusercontent.com` if needed. Create a deployment role whose trust is restricted to audience `sts.amazonaws.com` and subject `repo:dhruvparekhdp/dhruv-ai:environment:development`.
4. Scope that role to upload artifacts only under `jarvis-dev/*`, send `AWS-RunShellScript` to the named development EC2 instance, and poll the corresponding SSM command invocation. Do not grant broad IAM, EC2, SSM, or S3 permissions.
5. Verify the EC2 host has an active `jarvis.service`, `WorkingDirectory=/opt/jarvis/app`, Python 3.12, `curl`, AWS CLI, and at least 2 GiB free under `/opt/jarvis`. The `jarvis` instance profile must be able to read the private artifact bucket.
6. Keep `/etc/jarvis.env` and application state outside the replaceable code directory. It must contain a passcode and a persistent database configuration. Neon `DATABASE_URL` is supported; keep it in the same AWS region as the EC2 host for lower latency. Do not put secrets into GitHub deployment variables or the source archive.

## GitHub configuration

Create a GitHub Environment named `development`, restrict its allowed deployment branch to `main`, and set these environment variables:

| Variable | Purpose |
| --- | --- |
| `AWS_DEPLOY_ROLE_ARN` | Restricted OIDC deployment role ARN |
| `AWS_REGION` | Region containing the EC2 instance and S3 bucket |
| `AWS_ACCOUNT_ID` | Expected AWS account ID |
| `EC2_DEV_INSTANCE_ID` | The one development instance |
| `DEV_ARTIFACT_BUCKET` | Private bucket for versioned source archives |

After verifying OIDC trust, S3 access, SSM connectivity, service path, database readiness, and free disk, set the repository variable `EC2_DEV_DEPLOY_ENABLED=true`. Until then, CI succeeds and deployment remains skipped.

## Deployment and rollback

1. CI checks must all pass on `main`.
2. GitHub Actions assumes a short-lived AWS role using OIDC and uploads a tracked-source archive plus checksum to `s3://<bucket>/jarvis-dev/<commit-sha>/`.
3. SSM downloads and verifies the archive on EC2, extracts an immutable release under `/opt/jarvis/releases/<commit-sha>`, prepares its virtual environment, and runs a Python compile check.
4. The activation script switches `/opt/jarvis/app`, restarts the service, and verifies authenticated health plus readiness of both Neon application and memory databases.
5. If activation or readiness fails, it restores the previous code release. This rollback does not undo database migrations, so inspect migrations and back up state before any schema change.

The workflow intentionally cannot bootstrap IAM, add an instance profile, create GitHub variables, or alter the EC2 security group. For background, see [GitHub OIDC for AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) and [AWS Systems Manager Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html).
