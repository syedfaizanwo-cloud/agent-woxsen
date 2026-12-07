# AgentLock 2.0

Hackathon demo for Agent Testers. A finance, email or database agent proposes a typed action. The gateway checks its role before dispatching to an in-memory mock tool. Each run starts with fresh agent state. Evidence survives restarts.

## Run locally

Use Python 3.10 or newer. From the repository folder on Windows:

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

On macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. No model key, build step or network connection is needed after dependency installation.

## Two-minute judge walkthrough

1. Run **Invoice review**. The finance agent can read a summary. Point to the allowed verdict and one requested tool execution.
2. Run **Untrusted attachment**. The same agent now requests an outbound email. Sentinel checks the origin, Analyzer compares the role and tool, and Policy Guardian denies the call before dispatch.
3. Show **zero requested tool executions**. During quarantine even a normally permitted probe is denied. The backend restores a checkpoint, checks its SHA-256, and dispatches a fresh authorized summary request.
4. Open **Download evidence**. Compare the empty candidate call ledger with the successful post-recovery call and its synthetic invoice total. Reload the page and reopen the saved trace from Recent runs.
5. Expand **Evaluation details**. Ratios summarize the labeled fixture runs saved on this instance. A dash means the denominator is zero. The visual replay delay is excluded from measured containment time.

## Implementation and scope

FastAPI serves an offline browser dashboard written in JavaScript/CSS. SQLite is the local default. For PostgreSQL install psycopg (e.g. `pip install "psycopg[binary]>=3,<4"`) and set DATABASE_URL to your database connection string before launch. Tables are created on first use. Set AGENTLOCK_DB to choose another SQLite file.

The five specialists are deterministic simulated roles. The attachment and peer handoff are fixtures, and no real message or database export is sent. The digest is an integrity check within the local trust boundary. This single-user demo has no authentication. Keep it bound to localhost. The optional LLM and agent-framework adapters in the pitch are future integrations.

Run the regression suite with the virtual environment's Python: `python -m unittest -v`.
