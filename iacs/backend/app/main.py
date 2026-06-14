import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.flowable import deploy_bpmn, FlowableError
from app.routers import cases, tasks, admin, reference, notifications


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all tables
    Base.metadata.create_all(bind=engine)

    # Deploy BPMN to Flowable (idempotent — Flowable allows re-deploy)
    bpmn_path = os.path.join(os.path.dirname(__file__), "bpmn", "entity_request.bpmn20.xml")
    try:
        await deploy_bpmn(bpmn_path)
    except FlowableError as e:
        print(f"[startup] BPMN deploy skipped (Flowable not reachable): {e}")

    yield


def create_app() -> FastAPI:
    app = FastAPI(title="IACS Case Management", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(cases.router, prefix="/api/cases", tags=["cases"])
    app.include_router(tasks.router, prefix="/api/tasks", tags=["tasks"])
    app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
    app.include_router(reference.router, prefix="/api/reference", tags=["reference"])
    app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])

    @app.get("/api/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()
