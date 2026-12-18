from datetime import datetime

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
from securebank_common.runtime import install_common
from securebank_common.security import Principal, require_service
from transaction_service.models import Base
from transaction_service.schemas import DepositRequest, TransactionBatch
from transaction_service.seed import seed
from transaction_service.service import create_deposit, get_transaction, record_batch, search_transactions


def create_app(settings: Settings | None = None, redis_store=None) -> FastAPI:
    settings = settings or Settings(service_name="transactions")
    assert_runtime_safety(settings)
    app = FastAPI(
        title="SecureBank Transactions",
        version="1.0.0",
        description="Synthetic transaction history and simulated mobile check deposits. Images are hashed and discarded.",
        lifespan=build_lifespan(seed),
    )
    attach_state(app, settings, redis_store=redis_store, base=Base)
    install_common(app, settings)

    @app.get("/v1/transactions", tags=["transactions"])
    def list_route(
        account_id: str | None = None,
        q: str | None = None,
        direction: str | None = None,
        category: str | None = None,
        status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        min_cents: int | None = None,
        max_cents: int | None = None,
        user_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
        principal: Principal = Depends(get_principal),
        db: Session = Depends(get_db),
    ):
        limit = min(max(limit, 1), 100)
        offset = max(offset, 0)
        return search_transactions(
            db,
            principal,
            account_id,
            q,
            direction,
            category,
            status,
            date_from,
            date_to,
            min_cents,
            max_cents,
            user_id,
            limit,
            offset,
        )

    @app.get("/v1/transactions/{transaction_id}", tags=["transactions"])
    def get_route(transaction_id: str, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return get_transaction(db, principal, transaction_id)

    @app.post("/v1/deposits", tags=["deposits"])
    async def deposit_route(
        body: DepositRequest,
        request: Request,
        principal: Principal = Depends(get_principal),
        db: Session = Depends(get_db),
    ):
        payload, status_code = await create_deposit(
            db,
            request.app.state.settings,
            principal,
            body,
            require_idempotency_key(request),
        )
        return Response(content=__import__("json").dumps(payload), status_code=status_code, media_type="application/json")

    @app.post("/internal/v1/transactions/batch", tags=["internal"])
    def batch_route(body: TransactionBatch, request: Request, db: Session = Depends(get_db)):
        require_service(request, request.app.state.settings)
        return record_batch(db, body)

    return app


app = create_app()
