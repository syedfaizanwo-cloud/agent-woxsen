# Phase 2 • backend and storage

From the backend folder in Windows CMD:

```bat
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m unittest discover -s tests -v
.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs to try GET /health and GET /agents.
The migration seeds the three business agent identities. This phase exposes a read-only registry. Gateway authentication and tool execution belong to later milestones.
