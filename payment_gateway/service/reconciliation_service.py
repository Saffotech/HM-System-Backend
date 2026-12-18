"""Re-check open orders against the provider that created them."""
from sqlalchemy.orm import Session

from payment_gateway.models.payment_order import GatewayPaymentOrder
from payment_gateway.service.payment_service import OPEN_STATUSES, apply_provider_state

def reconcile_open_orders(db: Session, limit: int = 50) -> int:
    rows = (
        db.query(GatewayPaymentOrder)
        .filter(
            GatewayPaymentOrder.status.in_(list(OPEN_STATUSES)),
            GatewayPaymentOrder.provider_order_id.isnot(None),
        )
        .order_by(GatewayPaymentOrder.id.asc())
        .limit(limit)
        .all()
    )
    checked = 0
    for order in rows:
        try:
            apply_provider_state(db, order)
            checked += 1
        except Exception:
            db.rollback()
    return checked
