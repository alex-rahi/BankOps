from fastapi import Depends, FastAPI, Request, Response
from sqlalchemy.orm import Session

from securebank_common.bootstrap import (
    assert_runtime_safety,
    attach_state,
    build_lifespan,
    get_db,
    get_principal,
    require_idempotency_key,
)
from securebank_common.config import Settings
from securebank_common.runtime import enforce_rate_limit, install_common
from securebank_common.security import Principal
from transfer_service.models import Base
from transfer_service.schemas import TransferRequest
from transfer_service.seed import seed
from transfer_service.service import create_transfer, get_transfer, list_transfers


def create_app(settings: Settings | None = None, redis_store=None) -> FastAPI:
    settings = settings or Settings(service_name="transfers")
    assert_runtime_safety(settings)
    app = FastAPI(
        title="SecureBank Transfers",
        version="1.0.0",
        description="Simulated transfers between a customer's own accounts. External payments are not implemented.",
        lifespan=build_lifespan(seed),
    )
    attach_state(app, settings, redis_store=redis_store, base=Base)
    install_common(app, settings)

    @app.post("/v1/transfers", tags=["transfers"])
    async def create_route(
        body: TransferRequest,
        request: Request,
        principal: Principal = Depends(get_principal),
        db: Session = Depends(get_db),
    ):
        enforce_rate_limit(
            request.app.state.redis,
            request.app.state.settings,
            "transfer",
            principal.id,
            request.app.state.settings.transfer_rate_limit,
            request.app.state.settings.transfer_rate_window_seconds,
        )
        payload, status_code = await create_transfer(
            db,
            request.app.state.settings,
            request.app.state.redis,
            principal,
            body,
            require_idempotency_key(request),
        )
        return Response(content=__import__("json").dumps(payload), status_code=status_code, media_type="application/json")

    @app.get("/v1/transfers", tags=["transfers"])
    def list_route(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return list_transfers(db, principal)

    @app.get("/v1/transfers/{transfer_id}", tags=["transfers"])
    def get_route(transfer_id: str, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return get_transfer(db, principal, transfer_id)

    return app


app = create_app()
