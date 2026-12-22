import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.delivery.constants import (
    Availability,
    DeliveryStatus,
    OfferStatus,
    PartnerStatus,
    VehicleType,
)
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin


def _in(values: list[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class DeliveryPartner(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A delivery partner's profile. Created by the partner; approved or rejected by a platform administrator."""

    __tablename__ = "delivery_partners"
    __table_args__ = (
        CheckConstraint(f"status IN ({_in([s.value for s in PartnerStatus])})", name="status_valid"),
        CheckConstraint(f"availability IN ({_in([a.value for a in Availability])})", name="availability_valid"),
        CheckConstraint(f"vehicle_type IN ({_in([v.value for v in VehicleType])})", name="vehicle_type_valid"),
        CheckConstraint(
            "(last_latitude IS NULL AND last_longitude IS NULL) OR "
            "(last_latitude BETWEEN -90 AND 90 AND last_longitude BETWEEN -180 AND 180)",
            name="last_location_range",
        ),
        Index("ix_delivery_partners_dispatch", "status", "availability"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default=PartnerStatus.PENDING_REVIEW.value, index=True)
    availability: Mapped[str] = mapped_column(String(10), default=Availability.OFFLINE.value)
    vehicle_type: Mapped[str] = mapped_column(String(20))
    vehicle_number: Mapped[str | None] = mapped_column(String(20))
    city: Mapped[str] = mapped_column(String(80))
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    last_latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    last_longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    last_location_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Delivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The delivery of one ready order. Created when the restaurant marks the order ready for pickup."""

    __tablename__ = "deliveries"
    __table_args__ = (
        CheckConstraint(f"status IN ({_in([s.value for s in DeliveryStatus])})", name="status_valid"),
        CheckConstraint("offer_count BETWEEN 0 AND 20", name="offer_count_range"),
        CheckConstraint("cod_amount IS NULL OR cod_amount >= 0", name="cod_amount_non_negative"),
        Index("ix_deliveries_status_ready", "status", "ready_at"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), unique=True)
    restaurant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("restaurants.id", ondelete="RESTRICT"), index=True)
    partner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("delivery_partners.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(String(30), default=DeliveryStatus.SEARCHING.value)
    offer_count: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))
    # Cash to collect on delivery. Set only for cash-on-delivery orders.
    cod_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    cod_collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ready_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    offers: Mapped[list["DeliveryOffer"]] = relationship(
        back_populates="delivery", cascade="all, delete-orphan", lazy="raise"
    )
    history: Mapped[list["DeliveryStatusHistory"]] = relationship(
        back_populates="delivery",
        cascade="all, delete-orphan",
        order_by="DeliveryStatusHistory.created_at",
        lazy="raise",
    )


class DeliveryOffer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One partner's chance to take one delivery. A partner is offered a given delivery at most once, so a
    rejected or expired offer is never repeated to the same partner."""

    __tablename__ = "delivery_offers"
    __table_args__ = (
        CheckConstraint(f"status IN ({_in([s.value for s in OfferStatus])})", name="status_valid"),
        CheckConstraint("distance_km IS NULL OR distance_km >= 0", name="distance_non_negative"),
        UniqueConstraint("delivery_id", "partner_id", name="one_offer_per_partner"),
        # At most one open offer per delivery at any moment.
        Index(
            "uq_delivery_offers_one_open",
            "delivery_id",
            unique=True,
            postgresql_where=text("status = 'offered'"),
        ),
        Index("ix_delivery_offers_partner_status", "partner_id", "status"),
    )

    delivery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deliveries.id", ondelete="CASCADE"), index=True)
    partner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("delivery_partners.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), default=OfferStatus.OFFERED.value)
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    offered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    delivery: Mapped[Delivery] = relationship(back_populates="offers", lazy="raise")


class DeliveryStatusHistory(UUIDPrimaryKeyMixin, Base):
    """Append-only record of every delivery status change."""

    __tablename__ = "delivery_status_history"

    delivery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deliveries.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30))
    actor: Mapped[str] = mapped_column(String(20))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    delivery: Mapped[Delivery] = relationship(back_populates="history", lazy="raise")


class DeliveryLocation(UUIDPrimaryKeyMixin, Base):
    """Location pings from a partner. Used for assignment and for reviewing a delivery afterwards."""

    __tablename__ = "delivery_locations"
    __table_args__ = (
        CheckConstraint(
            "latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180", name="coordinates_range"
        ),
        Index("ix_delivery_locations_partner_recorded", "partner_id", "recorded_at"),
    )

    partner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("delivery_partners.id", ondelete="CASCADE"))
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
