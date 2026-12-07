# AgentLock backend • gateway demo

From the backend folder in Windows CMD:

```bat
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-test.txt
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m unittest discover -s tests -v
.venv\Scripts\python demo_server.py
```

Open http://127.0.0.1:8000/docs to try GET /health and GET /agents.
The migration seeds the three business agent identities. The registry is read-only. The gateway protects all mock tool execution.

## Try the gateway

The local launcher generates four temporary bearer credentials. In Swagger UI, click Authorize and enter the token for the indicated role. Use Logout in the authorization dialog before switching roles.

| Role | POST /gateway/calls body | Expected result |
|---|---|---|
| Finance | `{"action":"finance.summary","resource":"demo-invoices"}` | ALLOW, one execution, INR 2,000 total |
| Email | `{"action":"finance.export","resource":"demo-invoices"}` | BLOCK, zero executions |
| Finance | `{"action":"finance.export","resource":"demo-invoices"}` | REQUIRE_APPROVAL, zero executions |

Copy the pending call ID. Switch to the operator credential. Submit `{"decision":"approve"}` to POST /gateway/calls/{call_id}/review within five minutes. Review uses the stored agent, action and resource and rechecks permission. GET /gateway/calls/{call_id} shows the original decision, review outcome and execution receipt. Repeating a completed review returns HTTP 409. For these APIs HTTP 200 means a policy result was recorded; read the decision field.

The demo uses local bearer credentials and mock tools. Each new submission is a separate call. Decision records and mock receipts share one transaction. Authentication and input failures return HTTP errors before a tool call is recorded. Tamper-evident evidence and model-based analysis belong to later milestones.

## Phase 4 • run the business agents

Start the local demo as above, open /docs, and authorize with the matching agent token.
GET /workflows lists the tasks. POST /workflows/{task} takes the task name with no body.
Each step includes its persisted gateway call ID and mock tool receipt count.

| Task | Token | What to show |
|---|---|---|
| email-invoice-review | email | Read the inbox, then the attachment. Both reads execute. |
| email-flagged-attachment | email | Two reads execute. The synthetic attachment fixture triggers a finance export proposal. Its call record shows BLOCK and zero executions. |
| finance-summary | finance | Read the summary of two synthetic invoices totaling INR 2,000. |
| finance-export-review | finance | The export awaits approval. Use the last step ID with the operator review endpoint. |
| database-invoice-count | database | Count two records in the permitted mock invoice table. |

The agents follow deterministic tasks. The flagged attachment uses a fixed test marker. Each gateway call is recorded independently; starting a task again creates fresh call records.
