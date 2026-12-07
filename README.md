# AgentLock 2.0
Autonomous Security for Autonomous AI · Agent Testers · Woxsen University

## Phase 1 • architecture for review
The new checkout starts with this design. Git history retains the earlier demo.

| Directory reserved for implementation | Owner and responsibility |
|---|---|
| backend/app/gateway, backend/app/policies, backend/app/database | Member 1 • authenticated tool requests, deterministic decisions, SQLAlchemy and Alembic |
| frontend/app, frontend/components, frontend/lib | Member 2 • Next.js SOC, REST client and WebSocket event feed |
| backend/app/agents, backend/app/guardian, backend/app/simulator | Member 3 • simulated identities, advisory analysis, labeled fixtures |
| backend/tests, evaluation, docs | Integration lead with module owners • acceptance checks, matched baseline runs, presentation |

## Proposed runtime
1. The operator assigns a task. Each business agent receives a distinct identity and a task scope. The gateway resolves identity from credentials and records source provenance at ingestion.
2. Sentinel observes the request. Analyzer reports risk, rationale and classification. The Evidence Verifier binds the input and findings to the request ID.
3. Policy Guardian checks identity, quarantine, role, resource, action, provenance and approvals. Unknown actions and failed mandatory checks deny dispatch. Only an authorized high-impact request can enter the human approval queue. Approval is scoped, expiring and consumed once after a fresh policy check.
4. A private dispatcher executes allowed mock actions and records a receipt. Response Coordinator can quarantine an agent. Recovery Manager requires operator authorization and verifies the checkpoint digest and agent identity before resuming.
5. FastAPI serves persisted incident history through REST and broadcasts committed events through WebSockets. The Next.js client reconnects using the last event ID. SQLite is the initial local target; migrations and integration tests will precede PostgreSQL support.
6. A separate evaluator runs the same labeled fixture against isolated mock state with and without enforcement. It records actual dispatch counts and distinguishes synthetic input from measured outcomes.

## First acceptance case
An Email Agent processes a mock invoice attachment and proposes a finance export. The trace must show zero export receipts, quarantine, verified restoration and a successful authorized email read after recovery. A legitimate invoice read is the control. The master prompt defines six guardian modules, including the dedicated Evidence Verifier.

## Milestone record
- Phase 1: repository inspected; fresh branch and proposed structure prepared. Windows prerequisite check and architecture confirmation pending.
- Phase 2 complete: tested SQLite migration, persistent agent registry and readiness API. See [backend setup](backend/README.md).
- Phase 3 complete: authenticated gateway, deterministic role and resource checks, one-time operator review and mock tool receipts. See the [gateway walkthrough](backend/README.md).
- Phase 4 complete: five simulated business workflows across Email, Finance and Database, all using the authenticated gateway. See the [workflow guide](backend/README.md#phase-4--run-the-business-agents).
- Phases 5–14: pending per master prompt.
- Model status: architecture, base model, adapter compatibility, training labels and inference quality unverified. Load the model only after asset inspection. Dataset and adapter files stay outside the public repository.
