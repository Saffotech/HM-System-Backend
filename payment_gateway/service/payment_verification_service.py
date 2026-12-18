"""Server-side confirmation. Checkout callbacks are not treated as proof."""
from sqlalchemy.orm import Session

from Models.user import User
from payment_gateway.service.payment_service import apply_provider_state, get_order


def verify_payment(db: Session, user: User, order_id: int):
    order = get_order(db, user, order_id)
    return apply_provider_state(db, order)
