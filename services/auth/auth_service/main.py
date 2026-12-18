from fastapi import Depends, FastAPI, Request
from sqlalchemy.orm import Session

from auth_service.models import Base
from auth_service.schemas import LoginRequest, LogoutRequest, MfaRequest, PasswordChangeRequest, RefreshRequest
from auth_service.seed import seed
from auth_service.service import change_password, list_devices, login, logout, public_user, refresh_session, remove_device, verify_mfa
from auth_service.models import User
from securebank_common.bootstrap import (
    assert_runtime_safety,
    attach_state,
    build_lifespan,
    get_db,
    get_principal,
)
from securebank_common.config import Settings
from securebank_common.runtime import install_common
from securebank_common.security import Principal

router_description = "Simulated customer and staff authentication. MFA codes are synthetic."


def create_app(settings: Settings | None = None, redis_store=None) -> FastAPI:
    settings = settings or Settings(service_name="auth")
    assert_runtime_safety(settings)
    app = FastAPI(
        title="SecureBank Authentication",
        version="1.0.0",
        description=router_description,
        lifespan=build_lifespan(seed),
    )
    attach_state(app, settings, redis_store=redis_store, base=Base)
    install_common(app, settings)

    @app.post("/v1/auth/login", tags=["auth"])
    async def login_route(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
        return await login(db, request.app.state.settings, request.app.state.redis, body, request.client.host if request.client else "unknown")

    @app.post("/v1/auth/mfa/verify", tags=["auth"])
    async def mfa_route(body: MfaRequest, request: Request, db: Session = Depends(get_db)):
        return await verify_mfa(
            db,
            request.app.state.settings,
            request.app.state.redis,
            body.mfa_token,
            body.code,
            request.client.host if request.client else "unknown",
        )

    @app.post("/v1/auth/refresh", tags=["auth"])
    async def refresh_route(body: RefreshRequest, request: Request, db: Session = Depends(get_db)):
        return await refresh_session(db, request.app.state.settings, request.app.state.redis, body.refresh_token)

    @app.post("/v1/auth/logout", tags=["auth"])
    def logout_route(body: LogoutRequest, request: Request, principal: Principal = Depends(get_principal)):
        return logout(request.app.state.settings, request.app.state.redis, principal, body.refresh_token)

    @app.get("/v1/auth/session", tags=["auth"])
    def session_route(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        user = db.get(User, principal.id)
        return {"user": public_user(user) if user else {"id": principal.id, "role": principal.role, "email": principal.email}, "device_id": principal.device_id}

    @app.get("/v1/auth/devices", tags=["devices"])
    def devices_route(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return list_devices(db, principal)

    @app.delete("/v1/auth/devices/{device_id}", tags=["devices"])
    def delete_device_route(device_id: str, request: Request, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return remove_device(db, request.app.state.redis, principal, device_id)

    @app.post("/v1/auth/password", tags=["auth"])
    def password_route(
        body: PasswordChangeRequest,
        request: Request,
        principal: Principal = Depends(get_principal),
        db: Session = Depends(get_db),
    ):
        return change_password(db, request.app.state.settings, principal, body)

    return app


app = create_app()
