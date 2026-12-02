# Self-hosted mail for `dhruvparekh.in`

> **Scheduled as Sprint 19 (mail and calendar) per [`MASTER-PLAN.md`](MASTER-PLAN.md), 1 Dec 2026.**

**Status:** planning and private staging preparation  
**Updated:** 2026-11-27

## Goal

Run a personal mail service for `dhruvparekh.in` that can connect to Jarvis. Start with an isolated EC2 staging instance, then make the home server primary when the static IP is ready and the ISP has passed the mail-network checks. Keep EC2 as a recovery/queueing option. Netlify serves neither mail nor mail DNS.

## Proposed components

- **Mail server:** Stalwart, isolated from the Jarvis web process. It supports SMTP and standard mailbox access protocols.
- **Jarvis integration:** a backend-only mail client/API adapter. Keep credentials and tokens on the server; never put them in browser code or local storage. Mail reading can be added first. Any send action must use Jarvis's approval mechanism and show recipient, subject, and message before submission.
- **Home host:** intended primary mail server after ISP/IP checks and a controlled cutover.
- **EC2:** staging first. Later, consider it as a backup MX that queues mail for the home primary. Do not run two independently writable mailbox copies and call that failover; that risks split-brain and lost mail.
- **DNS:** keep authoritative DNS wherever it is currently managed. Add mail records there only at cutover. GoDaddy's screenshot said DNS was managed elsewhere (NS1), so GoDaddy's DNS editor may not be authoritative.
- **Outbound relay:** only consider Amazon SES after account approval and a successful deliverability test. SES is a sending relay, not a mailbox host. EC2 account defaults block outbound port 25, and SES starts in a restricted sandbox.

## Phases

### Phase 0 — preflight, now

1. Confirm the AWS account's plan and current EC2 pricing/credit eligibility. The billing snapshot reviewed on 2026-11-27 showed $42.35 nominally remaining on the general AWS credit, but only $2.09 estimated remaining; the separate $60 was tied to specific product tasks. Treat usable credit as **unconfirmed** until AWS billing shows the actual plan and estimate for the exact setup.
2. Keep the budget ceiling at **$0 out of pocket**. No instance, Elastic IP, storage, snapshot, or other paid AWS resource should be created until the console confirms it fits that ceiling. AWS public IPv4 addresses can incur charges even while attached to an instance.
3. Check whether the home ISP will provide a static public IPv4, allow inbound TCP 25, permit outbound TCP 25, and configure reverse DNS/PTR. A static IP alone does not guarantee mail service will work.
4. Inventory current DNS records and determine the authoritative DNS provider before editing anything. Preserve the existing Netlify website records.
5. Choose the mailbox addresses and retention needs (initial recommendation: one personal mailbox plus aliases such as `hello@` and `mail@`).

### Phase 1 — isolated EC2 staging

1. Only after the $0 cost check, deploy one small Linux instance and persistent encrypted storage. Prefer private administration through AWS Systems Manager; if unavailable, SSH must be limited to the owner's current IP.
2. Install Stalwart privately, with no public SMTP/IMAP ingress and no production MX record. Use a staging hostname and test mailbox data only.
3. Set up automated encrypted backups to a separate location and verify a restore before storing real mail.
4. Create the Jarvis adapter behind a feature flag. Start with connection health and read-only mailbox listing. Keep secrets in the server's secret store/environment, not source control.
5. Test send approval behavior with a non-production recipient only if SES and the account permit it; never send bulk outreach from the initial setup.

### Phase 2 — home network readiness (when static IP arrives)

1. Confirm the IP is static and has a clean reputation.
2. Ask the ISP to set PTR for the mail host (for example, `mail.dhruvparekh.in`) and verify forward/reverse DNS match.
3. Verify required TCP ports are reachable from outside, especially inbound 25. If the ISP blocks port 25 or refuses PTR, home cannot be the public primary for direct SMTP delivery.
4. Measure uptime and power/network recovery. Configure UPS and monitoring if available.
5. Restore the staging backup onto the home host and validate mailbox access before changing DNS.

### Phase 3 — controlled public launch

1. Configure TLS certificates and firewall rules for only the protocols in use. Enable SMTP receive (25), authenticated submission (465/587), and IMAPS/JMAP as required. Use strong unique credentials and automatic security updates.
2. Set up and verify MX, SPF, DKIM, and DMARC at the authoritative DNS provider. Keep TTL low during the change window and preserve the website records.
3. Configure outbound mail through an approved relay if direct EC2/home sending is not available. Start with low-volume personal messages and verify reputation and spam placement.
4. Switch the primary MX to home only after external delivery and send/receive checks pass. Add EC2 as a secondary MX only after proving it queues for the home mailbox and forwards safely when home returns.
5. Keep rollback instructions: restore the previous MX set and verify mail queue status; never delete the old mail data during a cutover.

## Failover model

An MX secondary is a **store-and-forward queue**, not a second active mailbox. It should accept mail only for configured recipients, retain it safely, and deliver it to the home primary when available. Test outage, queue growth, recovery, duplicate delivery, and backup restoration before depending on it. If these tests or cost constraints fail, use EC2 only as an encrypted backup/staging host rather than claiming live failover.

## Launch gates

- Confirmed $0 out-of-pocket AWS configuration (including public IPv4 and storage), or pause cloud deployment.
- Home ISP confirms TCP 25 and PTR support before planning home as MX primary.
- Restorable encrypted backups exist before real mail is stored.
- Public ports and production DNS are changed only in an explicit cutover step; they are not part of private staging.
- Jarvis sending remains approval-gated and rate-limited.

## Current progress

- Existing Jarvis host, EC2 setup notes, and mail-related roadmap/decision notes were reviewed.
- No EC2 resources were created, no public mail ports were opened, and no DNS records were changed.
- Next operational step: verify AWS plan/estimated spend in the console and get the ISP's port-25/PTR answer. Then begin the private EC2 staging deployment if it satisfies the $0 ceiling.

## References

- [AWS Free Tier FAQs](https://aws.amazon.com/free/free-tier-faqs/)
- [AWS Free Tier usage and billing](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier.html)
- [AWS EC2 port 25 restriction](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-resource-limits.html)
- [AWS public IPv4 pricing details](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-ip-addressing.html)
- [Amazon SES production access and sandbox](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html)
- [Stalwart system requirements](https://stalw.art/docs/install/requirements/)
