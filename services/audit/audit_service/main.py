from fastapi import Depends, FastAPI, Request
from sqlalchemy.orm import Session

from audit_service.models import Base
from audit_service.seed import seed
from audit_service.service import AuditCreate, recent, record, search
from securebank_common.bootstrap import assert_runtime_safety, attach_state, build_lifespan, get_db, get_principal
from securebank_common.config import Settings
from securebank_common.runtime import install_common
from securebank_common.security import Principal, require_service


def create_app(settings: Settings | None = None, redis_store=None) -> FastAPI:
    settings = settings or Settings(service_name="audit")
    assert_runtime_safety(settings)
    app = FastAPI(
        title="SecureBank Audit",
        version="1.0.0",
        description="Append-only style audit events for simulated banking activity. Auditor role required to read.",
        lifespan=build_lifespan(seed),
    )
    attach_state(app, settings, redis_store=redis_store, base=Base)
    install_common(app, settings)

    @app.get("/v1/audit/events", tags=["audit"])
    def list_route(
        action: str | None = None,
        limit: int = 50,
        offset: int = 0,
        principal: Principal = Depends(get_principal),
        db: Session = Depends(get_db),
    ):
        return search(db, principal, action, min(max(limit, 1), 200), max(offset, 0))

    @app.post("/internal/v1/events", tags=["internal"])
    def create_route(body: AuditCreate, request: Request, db: Session = Depends(get_db)):
        require_service(request, request.app.state.settings)
        return record(db, body)

    @app.get("/internal/v1/events", tags=["internal"])
    def internal_list(request: Request, limit: int = 20, db: Session = Depends(get_db)):
        require_service(request, request.app.state.settings)
        return recent(db, min(max(limit, 1), 50))

    return app


app = create_app()
