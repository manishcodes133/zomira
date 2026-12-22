from app.modules.delivery.constants import ACTIVE_DELIVERY_STATUSES
from app.modules.delivery.models import Delivery, DeliveryPartner
from app.modules.delivery.schemas import AddressOut, DeliveryOut, PartnerOut, PartnerReviewOut, StatusEventOut
from app.modules.orders.models import Order
from app.modules.restaurants.models import Restaurant
from app.modules.users.models import User


def partner_out(partner: DeliveryPartner) -> PartnerOut:
    return PartnerOut.model_validate(partner, from_attributes=True)


def partner_review_out(partner: DeliveryPartner, user: User) -> PartnerReviewOut:
    base = partner_out(partner).model_dump()
    return PartnerReviewOut(
        **base,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        reviewed_at=partner.reviewed_at,
    )


def delivery_out(delivery: Delivery, order: Order, restaurant: Restaurant, *, for_partner: bool) -> DeliveryOut:
    # The customer's details are shared only while the partner is carrying the order.
    holds_order = for_partner and delivery.status in ACTIVE_DELIVERY_STATUSES
    customer = (
        AddressOut(
            name=order.recipient_name,
            line1=order.line1,
            line2=order.line2,
            landmark=order.landmark,
            city=order.city,
            postal_code=order.postal_code,
        )
        if holds_order
        else None
    )
    return DeliveryOut(
        id=delivery.id,
        order_id=order.id,
        order_number=order.order_number,
        status=delivery.status,
        restaurant_name=restaurant.name,
        restaurant_address=AddressOut(
            name=restaurant.name,
            line1=restaurant.address_line1,
            line2=restaurant.address_line2,
            landmark=None,
            city=restaurant.city,
            postal_code=restaurant.postal_code,
        ),
        customer=customer,
        customer_phone=order.phone if holds_order else None,
        total=order.total,
        payment_method=order.payment_method,
        cod_amount=delivery.cod_amount,
        cod_collected_at=delivery.cod_collected_at,
        ready_at=delivery.ready_at,
        assigned_at=delivery.assigned_at,
        picked_up_at=delivery.picked_up_at,
        delivered_at=delivery.delivered_at,
        history=[
            StatusEventOut(
                from_status=event.from_status,
                to_status=event.to_status,
                actor=event.actor,
                note=event.note,
                created_at=event.created_at,
            )
            for event in delivery.history
        ],
    )
