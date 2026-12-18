from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from database import get_db
from payment_gateway.service.webhook_service import handle_cashfree_webhook

router = APIRouter(prefix="/payments/webhooks", tags=["Payment Webhooks"])


@router.post("/cashfree")
async def cashfree_webhook(request: Request, db: Session = Depends(get_db)):
    raw = await request.body()
    try:
        return handle_cashfree_webhook(db, raw, dict(request.headers))
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
