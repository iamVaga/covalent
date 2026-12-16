# Operating COVALENT

## Release boundary

Run the demonstration on loopback with synthetic data only. The cloud profile serves the UI and API from the same container. It uses PostgreSQL schemas scoped to institution and a durable SQL queue. A single scheduler in the web process claims daily research jobs and checks scheduled mail. Keep one server process online for continuous operation. A sleeping free instance cannot guarantee timely dispatch. The blueprint is for staging. Budget for always-on compute, persistent PostgreSQL with backups and appropriate monitoring before institutional rollout.

Do not publish credentials, employer records or database dumps. Use a dedicated production database and a least-privilege service role with permission to create its own schemas. PostgreSQL requires TLS outside a trusted network. Each institution has a separate schema selected by trusted account configuration. The shared service role can access all schemas. Use separate deployments for independent institutions. Configure only one institutional mailbox per deployment. Do not set MODE=demo in the cloud.

## Install and provision

Run Python 3.13 and Node 22 for tests. Install requirements.txt, then run the checks below. On Render, deploy render.yaml from the selected public repository after reviewing resource pricing. Set the secret variables in the hosting console. Alternatively run Dockerfile with a private env file and a persistent database. Uvicorn access logs are disabled because OAuth callback URLs contain short-lived codes. Redact query strings in upstream logs as well.

- MODE=research and OUTBOUND=off initially. The server reads process environment variables. The sample file has no secrets.
- DATABASE_URL points to the managed PostgreSQL instance. Without this variable, the local research fallback uses a different SQLite file from the demo. The application initializes schema version 2 and acquires a tenant transaction lock before mutations. Save a database backup before every release. Restore into a separate database and run smoke checks before switching traffic.
- ACCOUNTS is a JSON object mapping unique logins to org, role and password_hash. Use lowercase org names with digits, dashes or underscores. Roles are admin, reviewer and viewer. Admin controls contacts, approvals, configuration, invitations and mailbox connection. Reviewers can draft messages, annotate outcomes and record replies. All roles see correspondence, so restrict access to authorized staff. HTTP Basic requires HTTPS. Put an identity-aware gateway with MFA in front of the service before external production use. Unauthenticated requests must never return employer data.
- Generate a fresh hash locally with this command and insert only the result in the hosting secret store. Keep TOKEN_KEY stable across releases. Back it up separately from PostgreSQL. Rotating it without re-encryption requires reconnecting the mailbox.

```sh
python -c "import secrets,hashlib,getpass,json; s=secrets.token_bytes(16); h=hashlib.scrypt(getpass.getpass().encode(),salt=s,n=16384,r=8,p=1); print(json.dumps(dict(director=dict(org='pilot',role='admin',password_hash=s.hex()+':'+h.hex()))))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

- PUBLIC_URL is the exact external HTTPS origin with no path. SENDER is the allowed institutional mailbox. Never use a personal account as a fallback.
- /healthz checks process liveness. /readyz checks configured accounts and database availability. Require both to pass and verify authorization before importing any records.

## OAuth and self-tests

Register a confidential web application with the institution. Use only the provider required for the pilot. Register the exact redirect URI under PUBLIC_URL.

| Provider | Redirect path | Environment | Delegated access |
| --- | --- | --- | --- |
| Google Workspace | /oauth/google/callback | GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET | gmail.send, gmail.readonly, calendar.events, calendar.freebusy |
| Microsoft 365 | /oauth/microsoft/callback | MICROSOFT_CLIENT_ID and MICROSOFT_CLIENT_SECRET | User.Read, Mail.Send, Mail.Read, Calendars.ReadWrite, offline_access |

Enable Gmail and Calendar APIs for Google or configure organizational accounts in Microsoft Entra. Obtain required institutional approval. See [Google web server consent](https://developers.google.com/identity/protocols/oauth2/web-server) and [Microsoft authorization code flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-auth-code-flow). In Settings choose Connect, sign in and consent. The server verifies the mailbox against SENDER. State expires after ten minutes. PKCE binds the exchange to the initiating session and Fernet encrypts token data at rest. Disconnect removes local credentials and revokes pending approvals. Revoke provider access in the provider’s own console as well.

For an authorized test, set OUTBOUND=self-test. In Settings, confirm one email and one invitation to the connected mailbox. No other recipient is permitted. Verify the received message and actual calendar entry at the provider. The invitation reserves the first free weekday slot among 10, 11, 15 and 16 IST over the next week. Resolve any Pending dispatch manually before retrying. Return OUTBOUND to off. Production dispatch requires separate approval and OUTBOUND=approved. Never use the self-test authorization for external outreach.

## Research and communications

BOARDS accepts up to 100 administrator-approved source mappings. Provide official domains and verify every board mapping before use. Keys are public board identifiers. Greenhouse, Lever, Ashby and official-domain RSS feeds are supported. For RSS alone use provider rss and include rss. Optional contact fields person, title, email and reference are imported as unverified. Do not store private contact details in this setting.

```json
{"example":{"name":"Example","website":"https://company.example","provider":"ashby","industry":"Software","owner":"Director"}}
```

The V2 scanner checks all available pages within the configured request budget and resumes from checkpoints. See [V2](V2.md). RSS headlines are inference only. The strongest matching signal represents the employer. Keyword skills and experience are heuristics, and every source requires human review. A verified contact and authorized student profiles are prerequisites for automatic draft generation. Research jobs stop after three failed attempts. Run discovery to retry failures. An expired signal blocks approval. Do not rely on platform terms or pay estimates inferred from text.

Each outgoing message needs human approval. Changes return it to review. Sending syncs the inbox first, checks for restrictions and reserves a unique dispatch before contacting the provider. Submitted means the provider accepted the request. It does not prove delivery. A timeout can leave an uncertain or pending reservation. Check the provider’s sent folder before operator reconciliation. Never retry an ambiguous send blindly. A received reply stops pending follow-ups. The inbox reads metadata since connection and retrieves text for known verified business addresses and recognizable delivery failures. Check original mail for HTML-only replies, unusual bounce formats, referrals and classification mistakes. Scheduled work and inbox sync require an awake web process. Monitor Agent Activity. All operator times are IST.

Use Settings to pause dispatch or apply campaign holds. Revoke student consent to delete a profile. Review residual project details, drafts and backups separately. Retention redacts old response text and removes routine events. Historical approvals, suppressions and booking records need separate institutional retention policies.

## Verification and outstanding dependencies

```sh
python -m unittest -v
node test_ui.js
```

Set TEST_DATABASE_URL to a disposable PostgreSQL instance to repeat the integration suite there. Each test creates a new isolated schema. The hosted verification workflow also builds Docker and probes health and unauthorized access.

Development log, 16 December 2026. Added source normalization and recurring research, encrypted Google and Microsoft OAuth grants, mailbox synchronization, calendar checks, a dispatch ledger, PostgreSQL support, CI and Render configuration. The automated provider suite uses mock HTTP responses. It is not evidence of institutional OAuth approval, actual provider delivery, a hosted release or successful disaster recovery. Before rollout complete live tests, monitoring, load testing, credential rotation, backup restoration, institutional privacy and security review and verification of SPF, DKIM and DMARC. The implementation uses rules and templates, limited contact import, one active contact per company and one cohort per organization. It does not independently verify contact ownership or provide a commercial enrichment subscription.

## Hosted public preview

The Vercel project deploys an isolated demo with short-lived SQLite files under the instance temporary directory. A random session cookie separates visitors. Instance changes can reset synthetic changes. Profile, résumé, new company and contact uploads are disabled in this deployment. The institutional scheduler is disabled in this environment. Live research reads selected public ATS boards without credentials, caches a public summary for up to an hour and refreshes on demand. A daily Vercel cron requests /market. This public read-only route is separate from institutional accounts and uses no student data. Set PUBLIC_MARKET=1 to enable that endpoint explicitly outside Vercel. Review the board list in market.py before expanding coverage.

## Restricted Vercel pilot

Use a separate Vercel project for the authenticated pilot. In addition to the variables above, configure SELF_ONLY=1 to pin recipients to SENDER independently of dispatch mode. Set CRON_SECRET to a high-entropy secret. The daily schedule calls /market with Vercel's cron authorization header and runs a bounded batch of research jobs. The Market Scanner advances a checkpointed run from the browser. Use Sync inbox for immediate mailbox updates. Serverless hosting cannot guarantee continuous scheduling. Use the continuously running container profile before enabling time-sensitive workflows. Keep OUTBOUND=self-test and SELF_ONLY=1 in this pilot. Never add production credentials to the public demo or GitHub.
