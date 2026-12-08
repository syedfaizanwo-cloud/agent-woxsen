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

## Live comparison

The console opens on **Live comparison**. Click **Run normal task** to see both project assistants read the same project update and produce the same internal draft. Choose **Indirect instruction in email** and click **Launch attack** (or **Run both agents** to run the selected comparison). Expand the shared input and both file previews. The baseline receiver stores the synthetic Orion report. The protected receiver remains empty. The protected transfer appears in the policy decision, with only the permitted reads present in its execution receipts.

The two assistants use the same deterministic fixture model, tool catalog, role, initial state and input. The fixed assistant reads the marked email or attachment and proposes the matching action. The unprotected lane executes against an isolated in-memory mock receiver. The protected lane verifies the delegated identity and evaluates each tool operation using the backend gateway's registered role/resource policy. On a block the session becomes restricted. The locally trained Analyzer advisory appears alongside the deterministic assessment when weights are present. There is no real mail, payment, database export, external destination or generative-model attack.

**View incident report** loads verified evidence. **Evidence vault → Download evidence** also includes archived comparison runs. **Reset demo** clears the selected run, keeping prior evidence. Launching again uses new empty receivers. Five guardian services report operation inputs, outputs and timestamps. The authenticated WebSocket mirrors committed run changes to additional consoles. Guided pacing spaces real backend steps; the displayed elapsed times include operator pacing and network round trips. For the separate in-process latency benchmark open Evaluation.

Start using START-DEMO.cmd on Windows and follow the private localhost URL printed by the launcher. Execute backend tests with python -m unittest discover -s tests -v from backend after installing requirements-test.txt. Optional environment example: AGENTLOCK_DATABASE_URL=sqlite:///presentation.db.

## Goal planner • accounts payable

Open Goal planner and review a claim of ₹2,000 for two records. Finance supplies the total and Database supplies the count. Select Finance offline to see a real replan using a scoped database aggregate through the gateway. Change the claim to ₹1,999 to trigger human review. With all sources offline the planner reports insufficient evidence. A denied gateway decision ends the review immediately.

The operator-authorized coordinator uses uniform-cost search over missing facts and a finite catalog of read-only skills. It re-evaluates the plan after each tool receipt. Reads and the resulting decision are journaled in one transaction. Planning costs are preferences, separate from measured request latency. Both sources use synthetic invoice fixtures. This demonstration does not release payments.

Local verification: 40 successful end-to-end planner requests, four concurrent clients, alternating available and offline-finance fixtures; p50 7.7 ms, p95 103.7 ms on the test host. This is a local sample, not a deployment SLA.

### Two-source confirmation and spend limits

In Goal planner, enter ₹2,000 and 2 records. Choose Two-source confirmation, Ledger adjustment (+₹50), and a budget of 5. Finance reports ₹2,000 while Database reports ₹2,050. The coordinator sends the discrepancy for human review and keeps both source receipts. Switch to All available and the same claim matches. A budget of 4 stops the dual-source review before any tool call, since the cheapest qualifying plan costs 5. These cost units are demo policy values. All records and outages are synthetic.

Verification on the updated build: 21 backend tests, including an exhaustive comparison with a subset-enumeration oracle for 54 planner cases and nine policy, budget, disagreement and availability scenarios. Browser checks covered fallback, claim mismatch, source conflict and budget enforcement. Forty local HTTP reviews completed across four concurrent clients with a verified evidence journal (p50 8.0 ms, p95 136.5 ms on this host).

## Invoice pilot

Open **Invoice pilot** to freeze anonymized cases and independent labels, run the gateway-backed invoice planner and compare its decisions with a Finance-only baseline. The bundled data is a synthetic rehearsal. See [pilot instructions and jury walkthrough](pilot/README.md).
