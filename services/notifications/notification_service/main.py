from fastapi import Depends, FastAPI, Request
from sqlalchemy.orm import Session

from notification_service.models import Base
from notification_service.seed import seed
from notification_service.service import NotificationCreate, create_notification, list_notifications, mark_all, mark_read
from securebank_common.bootstrap import assert_runtime_safety, attach_state, build_lifespan, get_db, get_principal
from securebank_common.config import Settings
from securebank_common.runtime import install_common
from securebank_common.security import Principal, require_service


def create_app(settings: Settings | None = None, redis_store=None) -> FastAPI:
    settings = settings or Settings(service_name="notifications")
    assert_runtime_safety(settings)
    app = FastAPI(
        title="SecureBank Notifications",
        version="1.0.0",
        description="In-app notifications for simulated banking activity.",
        lifespan=build_lifespan(seed),
    )
    attach_state(app, settings, redis_store=redis_store, base=Base)
    install_common(app, settings)

    @app.get("/v1/notifications", tags=["notifications"])
    def list_route(unread: bool = False, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return list_notifications(db, principal, unread)

    @app.post("/v1/notifications/{notification_id}/read", tags=["notifications"])
    def read_route(notification_id: str, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return mark_read(db, principal, notification_id)

    @app.post("/v1/notifications/read-all", tags=["notifications"])
    def read_all_route(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return mark_all(db, principal)

    @app.post("/internal/v1/notifications", tags=["internal"])
    def create_route(body: NotificationCreate, request: Request, db: Session = Depends(get_db)):
        require_service(request, request.app.state.settings)
        return create_notification(db, body)

    return app


app = create_app()
