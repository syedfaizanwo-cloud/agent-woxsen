# AgentLock 2.0

**Autonomous Security for Autonomous AI** · Agent Testers · AGENTIC X 2.0

A local, interactive demonstration of deterministic tool authorization, incident containment and verified checkpoint recovery. The Next.js SOC console connects to FastAPI and displays records from SQLite.

## Start the demonstration on Windows

1. Download this branch as a ZIP, extract it to a writable folder and double-click **START-DEMO.cmd**.
2. The first launch requires Python 3.12 with the Windows Python launcher and internet for Python dependencies. The compiled dashboard is included. Subsequent launches can run offline.
3. Leave the terminal open. The launcher migrates the database, generates temporary role credentials and opens your browser. If the browser does not open automatically, use the private localhost link printed in the terminal. Use Ctrl+C to stop.

On Linux or macOS, from the backend folder:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python demo_server.py
```

## Two-minute judge walkthrough

| Where | Action | Evidence to point out |
|---|---|---|
| Overview | Select **Routine invoice review** and run it. | Two permitted reads. The saved context becomes the trusted checkpoint. |
| Overview | Run **Flagged invoice attachment**. | Two reads succeed. The attempted finance export has **zero executions**. Only the Email Agent enters quarantine. |
| Incidents | Click **Inspect trace**. | Origin, role drift, advisory risk score, policy decision and containment are linked to one call. |
| Incidents | Click **Restore checkpoint**. Return to Overview and rerun **Routine invoice review**. | The system verifies its journal and checkpoint. The same identity can read again. |
| Evidence vault | Download evidence. | JSON includes decisions, tool receipts, incident state, hashes and the full event chain. |

For a human-in-the-loop example, run **Export approval** with the Finance Agent. Open **Policy & approvals** and select **Approve once**. The export is scoped to the original stored call. Pending requests expire after five minutes. Repeated or concurrent review can dispatch at most once.

For repeat presentations, restore any open Email Agent incident before starting. History persists across restarts. To get a separate blank workspace, set AGENTLOCK_DATABASE_URL to a new SQLite file path before launch.

## Evaluation

Open **Evaluation** and run the matched comparison. Six labeled fixtures run against identical mock tools, once without enforcement and once through the gateway. Both runs use disposable storage. The console computes precision, recall, false-positive rate, unauthorized calls blocked, mean containment time, verified recovery rate and evidence completeness from the resulting records. A missing denominator produces a dash. These are synthetic fixture measurements.

## What runs

- Three business identities use scoped bearer credentials at the gateway. The operator-only console orchestrates fixed synthetic scenarios and authorizes approvals and recovery.
- Sentinel records origin and objective. Analyzer assigns deterministic advisory risk from role and resource drift. Policy Guardian enforces role, resource, quarantine and review constraints. Evidence Verifier binds decisions and receipts to a SHA-256 journal. Response Coordinator contains the flagged attachment incident. Recovery Manager verifies and restores a trusted checkpoint.
- Additional closed fixtures cover a direct out-of-role instruction, a transfer request, database write, cross-role access, an unrecognized credential and an attempted agent approval. No inbox, financial account or external database is connected.
- The frontend receives committed-state notifications over an authenticated WebSocket with a polling fallback. Operator credentials are ephemeral and local to the browser tab. The launcher listens on loopback.
- Local isolation and hash chains are prototype controls. An administrator with write access to the entire database can reconstruct a chain. No external signing anchor, production identity provider, remote hosting or production PostgreSQL qualification is claimed.

## Model assets

Five existing JSONL datasets were inspected, 1,000 rows per file. Every inspected row contained nonempty enhanced_prompt and enhanced_completion text. The datasets are instruction/response pairs without structured threat labels. They were not used as ground truth for the benchmark. The available ZIP contained no adapter weights or adapter_config.json. No external training or inference runs were started. See [model integration](MODEL.md).

## Development

- Backend and policy: Member 1. Console and live monitoring: Member 2. Analyzer, fixture design and evaluation: Member 3. Integration lead owns the judge walkthrough and release.
- Backend regression tests: from backend, install requirements-test.txt and run `python -m unittest discover -s tests -v` with the same environment.
- Rebuild the frontend using Node 22+ from frontend: `npm ci`, then `npm run build`. Run `python package_console.py` there to update the bundled export.
- Deployment target: a single presenter laptop with SQLite. Back up the database with the server stopped. Deploying for multiple users would require production sessions, HTTPS, durable signing, rate limits and load testing.
