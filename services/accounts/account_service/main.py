from fastapi import Depends, FastAPI, Request
from sqlalchemy.orm import Session

from account_service.models import Base
from account_service.schemas import LedgerRequest, ProfileUpdate
from account_service.seed import seed
from account_service.service import (
    apply_ledger,
    get_account,
    get_profile,
    internal_account,
    list_accounts,
    update_profile,
)
from securebank_common.bootstrap import (
    assert_runtime_safety,
    attach_state,
    build_lifespan,
    get_db,
    get_principal,
)
from securebank_common.config import Settings
from securebank_common.runtime import install_common
from securebank_common.security import Principal, require_service


def create_app(settings: Settings | None = None, redis_store=None) -> FastAPI:
    settings = settings or Settings(service_name="accounts")
    assert_runtime_safety(settings)
    app = FastAPI(
        title="SecureBank Accounts",
        version="1.0.0",
        description="Synthetic checking and savings accounts. Full account numbers are never stored.",
        lifespan=build_lifespan(seed),
    )
    attach_state(app, settings, redis_store=redis_store, base=Base)
    install_common(app, settings)

    @app.get("/v1/accounts", tags=["accounts"])
    def accounts_route(
        user_id: str | None = None,
        principal: Principal = Depends(get_principal),
        db: Session = Depends(get_db),
    ):
        return list_accounts(db, principal, user_id)

    @app.get("/v1/accounts/{account_id}", tags=["accounts"])
    def account_route(account_id: str, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return get_account(db, principal, account_id)

    @app.get("/v1/profile", tags=["profile"])
    def profile_route(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)):
        return get_profile(db, principal)

    @app.patch("/v1/profile", tags=["profile"])
    def profile_update_route(
        body: ProfileUpdate,
        principal: Principal = Depends(get_principal),
        db: Session = Depends(get_db),
    ):
        return update_profile(db, principal, body)

    @app.get("/internal/v1/accounts/{account_id}", tags=["internal"])
    def internal_get(account_id: str, request: Request, db: Session = Depends(get_db)):
        require_service(request, request.app.state.settings)
        return internal_account(db, account_id)

    @app.post("/internal/v1/ledger", tags=["internal"])
    def internal_ledger(body: LedgerRequest, request: Request, db: Session = Depends(get_db)):
        require_service(request, request.app.state.settings)
        result, _created = apply_ledger(db, body)
        return result

    return app


app = create_app()
