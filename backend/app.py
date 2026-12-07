from fastapi import FastAPI, HTTPException
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from database import agents, engine

app = FastAPI(title="AgentLock 2.0")


def require_schema(connection):
    if connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all() != ["001_agents"]:
        raise HTTPException(503, "Database migration required")


@app.get("/health")
def health():
    try:
        with engine.connect() as connection:
            require_schema(connection)
            connection.execute(select(agents.c.id).limit(1))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable or migration required") from None
    return {"status": "ready", "schema": "001_agents"}


@app.get("/agents")
def registry():
    try:
        with engine.connect() as connection:
            require_schema(connection)
            return [dict(row) for row in connection.execute(select(agents).order_by(agents.c.id)).mappings()]
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable or migration required") from None
