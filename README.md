# COVALENT

Discover demand. Build relationships. Create opportunities.

This is a local corporate relations pilot for one cohort per institution. It includes a working synthetic demo and a separate, read-only external research adapter. No live messages or invitations are sent through the application.

## Run the demo

On this Windows machine, double-click **Start-Demo.cmd** and open [the Command Centre](http://127.0.0.1:8766). If the local server is already running, just open the link. Stop a foreground server with Ctrl+C. To stop a background instance, verify the Python process command line and port before ending that instance.

For a fresh installation, use Python 3.13, a virtual environment and the following commands from the project directory.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8766
```

The demo creates data/demo-sandbox.sqlite on first use. This file contains all local demo changes. For a fresh demo, stop the service and archive that database file before restarting. The ZIP omits databases. Use synthetic information only. The default loopback demo grants local visitors administrator privileges.

## Five-minute presentation

1. In Command Centre, toggle Trend and Funnel. The selected window applies to headline metrics and the trend. The chart uses rolling four-day totals. The small charts show the last 14 days of rolling three-day counts. The queue, funnel and priority list describe current workspace records.
2. Select Opportunity Radar, then Hidden Opportunity Radar. Open an inferred opportunity and inspect the evidence, expiry, fit, gaps and suggested approach. Demo domains ending in .example are illustrative. Return to Companies to compare a confirmed listing.
3. In Cohort Intelligence, inspect aggregated skills. With consent, try a fictitious TXT or DOCX résumé containing Python and SQL. Review detected skills and deselect unsupported matches. Enter a project and experience manually. Raw résumé text is processed transiently. PDF input requires pasting extracted text.
4. Open Outreach Queue, inspect a pending message, change the owner or campaign, and save. Approve the saved draft. The separate simulation button records a delivery. Schedule uses IST and requires a running worker. Refresh to see background results.
5. Open Conversations. Coordinate a meeting for an interested employer. In Meetings, open the brief and record the outcome. Analytics updates from these records. Use Evaluate pilot for the comparison worksheet.

## Administrator guide

The environment template documents process variables. Inject variables through the shell or your hosting secret manager. The app does not automatically load a .env file. The Windows launcher deliberately selects the local demo.

- MODE defaults to demo. Set MODE=research to create empty pilot databases. Database filenames use separate prefixes for research and demonstration.
- ACCOUNTS is a JSON object keyed by login. Each value contains org, role and password. Use lowercase ASCII organization identifiers with underscores or hyphens. Give each operator a unique secret. Admin manages cohorts, contacts, settings and approvals. Reviewer can prepare drafts and record conversations. Viewer has read-only access. All roles see employer and communication data within the organization. Only administrators receive the student list.
- For research mode, provision accounts first. The example below uses PowerShell and a secret supplied by the environment. Use HTTPS behind an authenticated private gateway. HTTP Basic credentials are held in the process environment. This implementation has no SSO, encrypted token vault or independent security assessment.

```powershell
if (-not $env:PILOT_PASSWORD) { throw "Set PILOT_PASSWORD through your secret manager" }
$env:MODE='research'
$env:ACCOUNTS=@{director=@{org='pilot';role='admin';password=$env:PILOT_PASSWORD}} | ConvertTo-Json -Compress
python -m uvicorn app:app --host 127.0.0.1 --port 8767
```

- BOARDS is a JSON object keyed by an authorized Greenhouse board token. Each value contains name, website and optionally owner. Verify the board-to-employer mapping before use. The deployment shares this public board list across organizations. Run discovery enqueues up to 100 boards. One worker checks one due job per organization every 15 seconds. Successful checks recur daily. Each request has a seven-second timeout and jobs stop after three failures. Run discovery again to requeue failed boards. Review Agent Activity. No matching listing leaves prior evidence in place until expiry. Recheck the original listing before engaging.
- The connector stores the first matching role from the first 500 returned listings per board. Unknown compensation and experience stay unknown. A provider match carries a fixed 90% confidence heuristic. Manually entered signals require a human attestation and HTTPS citation. Source checks validate syntax and provenance fields. They cannot independently establish truth. The app currently keeps one current signal, one business contact and one role per employer. Manually record emerging signals through Add company.
- Use Settings to change scoring or the cohort profile. Known evidence points are divided by the sum of applicable weights. Qualification requires current evidence, at least 60% coverage and at least 70/100. Strategic value gives equal credit to role and geographic alignment. A score is a prioritization aid. Missing salary contributes neither points nor denominator. Reassess existing drafts after profile changes. Approval is revoked on edits.
- The global pause and individual campaign holds gate simulated dispatch. Scheduled messages are checked again at execution. Replies cancel pending messages. Unsubscribe and bounce classifications suppress the address. Restrictions entered against a contact block approval. Never override a suppression. A reviewer must read the original, especially for ambiguous or sensitive responses. Research mode accepts manual records of real replies and verified calendar confirmations. Meeting times are IST. Calendar conflicts are checked against recorded meetings only.
- Consent revocation deletes the student profile. Review existing copies, notes and drafts for residual information. Keep personal information out of projects and notes. Retention is manual. Settings can redact old response bodies and remove routine events while retaining suppression, classification, delivery, approval and booking history. Review long-lived approvals, drafts and backups separately.
- Use one application process with a private persistent disk. Back up the data directory while stopped. Restore by replacing the corresponding archived file while stopped. Test recovery in a separate DATA_DIR. Do not expose the data directory as static content.

## Deployment and tests

FastAPI serves the JS/CSS client, local Geist, Geist Mono and Newsreader fonts and Lucide icons. License files are in static. SQLite schema version 1 is initialized idempotently by schema.sql. The worker runs inside the server. No frontend build step is required. Node 22 is used for UI tests.

```powershell
python -m unittest -v
node test_ui.js
docker build -t covalent .
docker run --rm -p 127.0.0.1:8767:8000 -v covalent-data:/data -e MODE -e ACCOUNTS -e BOARDS covalent
```

For the container, set MODE and ACCOUNTS before launch. A container cannot rely on the local-only login shortcut. Use one replica. No cloud resources were provisioned.

## Pilot evaluation

Select one authorized representative. Sample 100 employers across the six portfolios and aim to qualify 30–50. Record manual and assisted minutes for the same research scope. Have a reviewer rate the fraction of drafts that meet the evidence, relevance, tone and call-to-action rubric. Enter that percentage and total pilot cost in rupees under Analytics → Evaluate pilot. Zero time and cost denote unrecorded measurements.

Review the proportion qualified, fraction of employers with a verified unrestricted contact, positive responses, meetings, time saved and cost per qualification and meeting. Check underlying evidence and manually audit a sample of verified contacts. Meeting counts represent recorded bookings. Outcome quality needs human review. The seeded results are fictitious. Obtain authorization and connect a separately validated institutional delivery system before any real outreach. Review sender identity, SPF, DKIM, DMARC, retention and institutional policy with the administrator before rollout.

## Development log · 16 December 2026

Implemented the responsive 12-page workspace, synthetic seeding, evidence and portfolio filters, rules-based matching, contact review, template drafting, approval state transitions, simulated sending and scheduling, response classification, meeting briefs, outcomes, basic analytics, activity records, consent handling and administrator controls.

Verified 22 Python tests and Node rendering of 12 pages plus five behavior checks. Browser checks covered the dashboard, inferred radar filter, draft approval, return to review after saving and simulated availability. Provider failures and retries used mocks. Docker, live provider credentials, mobile device behavior, performance at scale and production deployment remain unverified.

The current pilot uses SQLite and plain browser JavaScript. Workflow stages use deterministic rules and human checkpoints. There is no autonomous LLM research fleet, web-wide discovery, automatic professional contact enrichment, inbox synchronization, external notifications or production email/calendar execution. providers.py contains unconnected Google API methods. Microsoft Graph, OAuth enrollment, delivery webhooks, multi-contact history, broad source corroboration, granular retention, production-grade authentication, PostgreSQL migration and multi-worker operation remain engineering work. Do not use real student data or deploy publicly before institutional security and privacy review.
