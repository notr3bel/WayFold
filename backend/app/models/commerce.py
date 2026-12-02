from datetime import datetime
from uuid import UUID, uuid4

from app.db.base import Base, TimestampMixin, utc_now
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_customers_id_org"),
        UniqueConstraint("organization_id", "email", name="uq_customers_org_email"),
        CheckConstraint(
            "status IN ('active', 'inactive', 'flagged')", name="valid_customer_status"
        ),
        Index("ix_customers_org_name", "organization_id", "name"),
        Index("ix_customers_org_created", "organization_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    company: Mapped[str | None] = mapped_column(String(160), nullable=True)
    segment: Mapped[str] = mapped_column(String(40), nullable=False, default="mid-market")
    country: Mapped[str] = mapped_column(String(2), nullable=False, default="US")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="customer",
        overlaps="transactions",
    )


class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_products_id_org"),
        UniqueConstraint("organization_id", "sku", name="uq_products_org_sku"),
        CheckConstraint("unit_price_cents >= 0", name="non_negative_unit_price"),
        Index("ix_products_org_category", "organization_id", "category"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit_price_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Transaction(Base, TimestampMixin):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="uq_transactions_id_org"),
        UniqueConstraint("organization_id", "reference", name="uq_transactions_org_reference"),
        ForeignKeyConstraint(
            ["customer_id", "organization_id"],
            ["customers.id", "customers.organization_id"],
            name="fk_transactions_customer_org",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('succeeded', 'failed', 'pending', 'refunded')",
            name="valid_transaction_status",
        ),
        CheckConstraint("amount_cents >= 0", name="non_negative_amount"),
        Index("ix_transactions_org_occurred", "organization_id", "occurred_at"),
        Index("ix_transactions_org_status_occurred", "organization_id", "status", "occurred_at"),
        Index("ix_transactions_org_customer", "organization_id", "customer_id"),
        Index("ix_transactions_org_gateway", "organization_id", "payment_gateway"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    customer_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reference: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    amount_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False)
    payment_gateway: Mapped[str] = mapped_column(String(64), nullable=False)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    customer: Mapped["Customer"] = relationship(
        back_populates="transactions",
        overlaps="transactions",
    )
    items: Mapped[list["TransactionItem"]] = relationship(
        back_populates="transaction",
        cascade="all, delete-orphan",
        overlaps="transaction",
    )
    events: Mapped[list["TransactionEvent"]] = relationship(
        back_populates="transaction",
        cascade="all, delete-orphan",
        order_by="TransactionEvent.occurred_at",
        overlaps="transaction",
    )


class TransactionItem(Base):
    __tablename__ = "transaction_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["transaction_id", "organization_id"],
            ["transactions.id", "transactions.organization_id"],
            name="fk_tx_items_transaction_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["product_id", "organization_id"],
            ["products.id", "products.organization_id"],
            name="fk_tx_items_product_org",
            ondelete="RESTRICT",
        ),
        CheckConstraint("quantity > 0", name="positive_quantity"),
        CheckConstraint("unit_price_cents >= 0", name="non_negative_item_unit_price"),
        CheckConstraint("total_cents >= 0", name="non_negative_item_total"),
        Index("ix_tx_items_org_transaction", "organization_id", "transaction_id"),
        Index("ix_tx_items_org_product", "organization_id", "product_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    transaction_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    product_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)

    transaction: Mapped["Transaction"] = relationship(
        back_populates="items",
        overlaps="items",
    )
    product: Mapped["Product"] = relationship(overlaps="items,transaction")


class TransactionEvent(Base):
    __tablename__ = "transaction_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["transaction_id", "organization_id"],
            ["transactions.id", "transactions.organization_id"],
            name="fk_tx_events_transaction_org",
            ondelete="CASCADE",
        ),
        Index("ix_tx_events_org_tx_occurred", "organization_id", "transaction_id", "occurred_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    transaction_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    gateway: Mapped[str] = mapped_column(String(64), nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    transaction: Mapped["Transaction"] = relationship(
        back_populates="events",
        overlaps="events",
    )
