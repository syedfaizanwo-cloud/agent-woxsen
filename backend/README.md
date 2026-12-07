# Backend

Launch through the project [quick start and judge walkthrough](../README.md).

| API | Purpose |
|---|---|
| GET /health, GET /agents | Schema readiness and seeded identities |
| POST /gateway/calls | Authenticated agent request |
| GET /gateway/calls/{id}, POST /gateway/calls/{id}/review | Operator inspection and one-time approval |
| GET /workflows, POST /workflows/{task} | Fixed agent workflows with role checks |
| GET /soc/state, WS /soc/live | Operator dashboard state and committed journal notifications |
| POST /soc/run/{task}, POST /soc/probe/{kind} | Run an isolated synthetic task from the console |
| POST /soc/recover/{agent} | Verify checkpoint and recover a quarantined agent |
| GET /soc/evidence, POST /soc/evaluate | Export the journal and execute the paired benchmark |
| POST /soc/advisory/{call_id} | Optional offline LoRA consultation |

To run regression tests from this folder, install requirements-test.txt then run `python -m unittest discover -s tests -v`. The default SQLite database is agentlock.db. The demo launcher automatically runs Alembic migrations. Run-local credentials are generated anew on each start.
