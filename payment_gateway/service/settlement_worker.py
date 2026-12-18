"""Poll captured orders with database claims shared across server processes."""
import logging
from datetime import datetime, timedelta, timezone
from threading import Event, Thread

from fastapi import HTTPException
from sqlalchemy import or_

from config import settings
from database import SessionLocal
from payment_gateway.models import GatewayPaymentOrder
from payment_gateway.service.settlement_service import CAPTURED_ORDER_STATUSES, import_order_settlement

logger = logging.getLogger(__name__)


def _claim_order(db):
    now = datetime.now(timezone.utc)
    order = GatewayPaymentOrder
    row = (
        db.query(order)
        .filter(
            order.provider == "cashfree",
            order.environment == settings.PAYMENT_MODE.strip().lower(),
            order.status.in_(CAPTURED_ORDER_STATUSES),
            order.provider_order_id.isnot(None),
            or_(order.settlement_checked_at.is_(None),
                order.settlement_checked_at < now - timedelta(hours=6)),
        )
        .order_by(order.settlement_checked_at.asc().nulls_first(), order.id)
        .with_for_update(skip_locked=True)
        .first()
    )
    if row is None:
        return None
    order_id = row.id
    row.settlement_checked_at = now
    db.commit()
    return order_id


def _run(stop):
    while not stop.is_set():
        for _ in range(20):
            if stop.is_set():
                return
            order_id = None
            try:
                with SessionLocal() as db:
                    order_id = _claim_order(db)
                    if order_id is None:
                        break
                    order = db.get(GatewayPaymentOrder, order_id, with_for_update=True)
                    if order is not None:
                        import_order_settlement(db, order)
            except HTTPException as exc:
                if exc.status_code != 404:
                    logger.warning("Settlement check failed for order %s (HTTP %s)", order_id, exc.status_code)
            except Exception:
                logger.exception("Settlement worker could not process order %s", order_id)
                break
        stop.wait(300)


def start_settlement_worker():
    stop = Event()
    if settings.PAYMENT_ENABLED and settings.PAYMENT_SETTLEMENT_AUTO_SYNC:
        Thread(target=_run, args=(stop,), name="cashfree-settlements", daemon=True).start()
    return stop
