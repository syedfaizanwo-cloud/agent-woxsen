from fastapi.responses import JSONResponse
from business_agents import router as workflow_router
from gateway import router
from fastapi import FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from database import SCHEMA, agents, engine, schema_ready

app = FastAPI(title="AgentLock 2.0")


def require_schema(connection):
    if not schema_ready(connection):
        raise HTTPException(503, "Database migration required")


@app.get("/health")
def health():
    try:
        with engine.connect() as connection:
            require_schema(connection)
            connection.execute(select(agents.c.id).limit(1))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable or migration required") from None
    return {"status": "ready", "schema": SCHEMA}


@app.get("/agents")
def registry():
    try:
        with engine.connect() as connection:
            require_schema(connection)
            return [dict(row) for row in connection.execute(select(agents).order_by(agents.c.id)).mappings()]
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable or migration required") from None


app.include_router(router)
app.include_router(workflow_router)


@app.exception_handler(SQLAlchemyError)
async def unavailable(request, exc):
    return JSONResponse(status_code=503, content={"detail": "Gateway storage unavailable"})

from pathlib import Path
from fastapi.staticfiles import StaticFiles
from soc import router as soc_router

from comparison import router as comparison_router, live_router
from planner import router as planner_router
app.include_router(planner_router)
from invoice_pilot import router as invoice_pilot_router
app.include_router(invoice_pilot_router)
app.include_router(live_router)
app.include_router(comparison_router)
app.include_router(soc_router)
console_dir = Path(__file__).resolve().parents[1] / "frontend" / "out"
if console_dir.is_dir():
    app.mount("/", StaticFiles(directory=console_dir, html=True), name="console")
