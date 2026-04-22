from __future__ import annotations

from fastapi import FastAPI, Response

from api.db import check_db
from api.routers.workflows import router as workflows_router

app = FastAPI(title="DataflowAI", version="1.0.0")
app.include_router(workflows_router)


@app.get("/health")
async def health(response: Response) -> dict[str, str]:
    connected = check_db()
    if not connected:
        response.status_code = 503
        return {"status": "degraded", "db": "unreachable"}
    return {"status": "ok", "db": "connected"}

