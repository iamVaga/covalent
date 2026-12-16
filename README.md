# COVALENT V2

[Scanner and exports guide](V2.md) · [Investigation](AUDIT.md) · [Deployment](OPERATIONS.md)

Discover demand. Build relationships. Create opportunities.

A corporate relations workspace with an isolated synthetic demo and a server mode for institutional pilots. See [Operations](OPERATIONS.md) for PostgreSQL, Google Workspace, Microsoft 365, source configuration and release checks. External sending defaults to off.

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

## Pilot evaluation

Select one authorized representative. Sample 100 employers across the six portfolios and aim to qualify 30–50. Record manual and assisted minutes for the same research scope. Have a reviewer rate the fraction of drafts that meet the evidence, relevance, tone and call-to-action rubric. Enter that percentage and total pilot cost in rupees under Analytics → Evaluate pilot. Zero time and cost denote unrecorded measurements.

Review the proportion qualified, fraction of employers with a verified unrestricted contact, positive responses, meetings, time saved and cost per qualification and meeting. Check underlying evidence and manually audit a sample of verified contacts. Meeting counts represent recorded bookings. Outcome quality needs human review. The seeded results are fictitious. Obtain authorization and validate the authorized institutional mailbox before any real outreach. Review sender identity, SPF, DKIM, DMARC, retention and institutional policy with the administrator before rollout.

