"""Deterministic, idempotent synthetic enterprise data seeder for Wayfold.

Usage:
    python -m scripts.seed
    python -m scripts.seed --reset   # Allowed only in development/test environments
"""

import argparse
import asyncio
import random
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid5

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import get_engine, get_session_factory
from app.models.commerce import (
    Customer,
    Product,
    Transaction,
    TransactionEvent,
    TransactionItem,
)
from app.models.organization import Organization
from sqlalchemy import delete, func, select

logger = get_logger(__name__)

SEED_NAMESPACE = UUID("8b6b5d8c-3a41-4f88-9a77-11d542e80001")
DEMO_ORG_ID = uuid5(SEED_NAMESPACE, "org:spectov-ops")
RANDOM_SEED = 20260401

FIRST_NAMES = [
    "Aarav",
    "Elena",
    "Marcus",
    "Priya",
    "Daniel",
    "Sofia",
    "Liam",
    "Nadia",
    "Kenji",
    "Hannah",
    "Vikram",
    "Clara",
    "Noah",
    "Amara",
    "Lucas",
    "Mei",
    "Owen",
    "Zara",
    "Ethan",
    "Leila",
    "Caleb",
    "Ananya",
    "Julian",
    "Nora",
]
LAST_NAMES = [
    "Patel",
    "Vance",
    "Chen",
    "Kowalski",
    "Nair",
    "Lindqvist",
    "Brooks",
    "Sato",
    "Alvarez",
    "Mercer",
    "Iyer",
    "Fischer",
    "Reyes",
    "Okafor",
    "Bennett",
    "Tanaka",
    "Moreau",
    "Kapoor",
    "Sinclair",
    "Kim",
    "Diaz",
    "Hoffman",
    "Singh",
    "Weber",
]
COMPANY_PREFIXES = [
    "Northstar",
    "Vanguard",
    "Apex",
    "Meridian",
    "Cobalt",
    "Aether",
    "Keystone",
    "Summit",
    "Helios",
    "Stratos",
    "Veridian",
    "Catalyst",
    "Lattice",
    "Horizon",
]
COMPANY_SUFFIXES = ["Systems", "Logistics", "Cloud", "Labs", "Dynamics", "Holdings", "Corp"]
COUNTRIES = ["US", "GB", "DE", "SG", "IN", "CA", "AU", "FR", "JP", "NL"]
SEGMENTS = ["enterprise", "mid-market", "growth"]

CATEGORIES = [
    "Compute & Cloud",
    "Security & Compliance",
    "Data & Analytics",
    "Developer Tooling",
    "Support & SLA",
]

PAYMENT_METHODS = ["corporate_card", "ach_transfer", "wire_transfer", "sepa_debit"]
GATEWAYS = ["StripeCore", "AdyenDirect", "PayPulse Gateway", "BraintreePro"]


def _det_uuid(key: str) -> UUID:
    return uuid5(SEED_NAMESPACE, key)


async def seed_database(reset: bool = False) -> None:
    settings = get_settings()
    if reset and settings.ENVIRONMENT not in ("development", "test"):
        raise RuntimeError(
            f"Refusing --reset in '{settings.ENVIRONMENT}' environment. "
            "Reset is restricted to development and test."
        )

    rng = random.Random(RANDOM_SEED)
    anchor_now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    factory = get_session_factory()

    async with factory() as session:
        if reset:
            logger.warning("resetting_demo_organization_data", org_id=str(DEMO_ORG_ID))
            await session.execute(
                delete(TransactionEvent).where(TransactionEvent.organization_id == DEMO_ORG_ID)
            )
            await session.execute(
                delete(TransactionItem).where(TransactionItem.organization_id == DEMO_ORG_ID)
            )
            await session.execute(
                delete(Transaction).where(Transaction.organization_id == DEMO_ORG_ID)
            )
            await session.execute(delete(Product).where(Product.organization_id == DEMO_ORG_ID))
            await session.execute(delete(Customer).where(Customer.organization_id == DEMO_ORG_ID))
            await session.flush()

        org = (
            await session.execute(select(Organization).where(Organization.id == DEMO_ORG_ID))
        ).scalar_one_or_none()
        if org is None:
            org = Organization(
                id=DEMO_ORG_ID,
                name="Meridian Commerce",
                slug="spectov-ops",
                plan="enterprise",
            )
            session.add(org)
            await session.flush()

        existing_tx_count = int(
            (
                await session.execute(
                    select(func.count(Transaction.id)).where(
                        Transaction.organization_id == DEMO_ORG_ID
                    )
                )
            ).scalar_one()
            or 0
        )
        if existing_tx_count > 0 and not reset:
            logger.info(
                "seed_skipped_already_populated",
                org_id=str(DEMO_ORG_ID),
                existing_transactions=existing_tx_count,
            )
            await session.commit()
            return

        # 1. Seed 500 synthetic customers
        customers: list[Customer] = []
        for idx in range(500):
            first = FIRST_NAMES[idx % len(FIRST_NAMES)]
            last = LAST_NAMES[(idx * 7) % len(LAST_NAMES)]
            comp = (
                f"{COMPANY_PREFIXES[idx % len(COMPANY_PREFIXES)]} "
                f"{COMPANY_SUFFIXES[(idx * 3) % len(COMPANY_SUFFIXES)]}"
            )
            status = (
                "active"
                if rng.random() < 0.92
                else ("inactive" if rng.random() < 0.7 else "flagged")
            )
            created_at = anchor_now - timedelta(days=rng.randint(90, 365))
            customers.append(
                Customer(
                    id=_det_uuid(f"customer:{idx}"),
                    organization_id=DEMO_ORG_ID,
                    name=f"{first} {last}",
                    email=f"{first.lower()}.{last.lower()}.{idx:03d}@example-corp.test",
                    company=comp,
                    segment=rng.choices(SEGMENTS, weights=[0.25, 0.45, 0.30])[0],
                    country=rng.choice(COUNTRIES),
                    status=status,
                    created_at=created_at,
                    updated_at=created_at,
                )
            )
        session.add_all(customers)
        await session.flush()

        # 2. Seed 60 products
        products: list[Product] = []
        for idx in range(60):
            category = CATEGORIES[idx % len(CATEGORIES)]
            tier_price = rng.choice([4900, 9900, 19900, 49900, 99900, 249900])
            products.append(
                Product(
                    id=_det_uuid(f"product:{idx}"),
                    organization_id=DEMO_ORG_ID,
                    sku=f"WF-{category[:3].upper()}-{idx + 101:03d}",
                    name=f"{category.split('&')[0].strip()} Module {idx + 1:02d}",
                    category=category,
                    description=(
                        f"Enterprise {category.lower()} capability license (SKU {idx + 101})."
                    ),
                    unit_price_cents=tier_price,
                    currency="USD",
                    is_active=idx < 56,
                    created_at=anchor_now - timedelta(days=180),
                    updated_at=anchor_now - timedelta(days=180),
                )
            )
        session.add_all(products)
        await session.flush()

        # 3. Seed 5,000 transactions over previous 90 days + deliberate PayPulse Gateway incident
        tx_batch: list[Transaction] = []
        item_batch: list[TransactionItem] = []
        event_batch: list[TransactionEvent] = []

        incident_start = anchor_now - timedelta(hours=48)

        for idx in range(5000):
            cust = customers[rng.randrange(len(customers))]
            # Spread across 90 days with slight recency weighting
            days_ago = int((rng.random() ** 1.15) * 90)
            minutes_offset = rng.randint(0, 1439)
            occurred_at = anchor_now - timedelta(days=days_ago, minutes=minutes_offset)

            method = rng.choices(PAYMENT_METHODS, weights=[0.52, 0.24, 0.14, 0.10])[0]
            gateway = rng.choices(GATEWAYS, weights=[0.38, 0.24, 0.24, 0.14])[0]

            # Deliberate PayPulse Gateway timeout incident in the last 48 hours
            in_incident_window = occurred_at >= incident_start and gateway == "PayPulse Gateway"
            if in_incident_window:
                status = rng.choices(
                    ["succeeded", "failed", "pending", "refunded"],
                    weights=[0.32, 0.60, 0.06, 0.02],
                )[0]
            else:
                status = rng.choices(
                    ["succeeded", "failed", "pending", "refunded"],
                    weights=[0.88, 0.05, 0.04, 0.03],
                )[0]

            # Build 1-3 line items
            num_items = rng.choices([1, 2, 3], weights=[0.65, 0.25, 0.10])[0]
            chosen_products = rng.sample(products, k=num_items)
            tx_id = _det_uuid(f"tx:{idx}")
            total_cents = 0

            for item_idx, prod in enumerate(chosen_products):
                qty = rng.randint(1, 4)
                line_total = prod.unit_price_cents * qty
                total_cents += line_total
                item_batch.append(
                    TransactionItem(
                        id=_det_uuid(f"tx_item:{idx}:{item_idx}"),
                        organization_id=DEMO_ORG_ID,
                        transaction_id=tx_id,
                        product_id=prod.id,
                        quantity=qty,
                        unit_price_cents=prod.unit_price_cents,
                        total_cents=line_total,
                    )
                )

            failure_code: str | None = None
            failure_reason: str | None = None
            if status == "failed":
                if in_incident_window:
                    failure_code = "GATEWAY_TIMEOUT"
                    failure_reason = "Upstream settlement timeout after 15000ms on PayPulse Gateway"
                else:
                    failure_code, failure_reason = rng.choice(
                        [
                            (
                                "INSUFFICIENT_FUNDS",
                                "Issuing bank declined due to insufficient funds",
                            ),
                            ("CARD_EXPIRED", "Payment instrument expired"),
                            ("RISK_DECLINED", "Automated fraud rule declined authorization"),
                        ]
                    )

            tx_batch.append(
                Transaction(
                    id=tx_id,
                    organization_id=DEMO_ORG_ID,
                    customer_id=cust.id,
                    reference=f"TXN-{occurred_at.strftime('%Y%m%d')}-{idx + 10000:05d}",
                    status=status,
                    amount_cents=total_cents,
                    currency="USD",
                    payment_method=method,
                    payment_gateway=gateway,
                    failure_code=failure_code,
                    failure_reason=failure_reason,
                    occurred_at=occurred_at,
                    created_at=occurred_at,
                    updated_at=occurred_at,
                )
            )

            # Lifecycle events
            event_batch.append(
                TransactionEvent(
                    id=_det_uuid(f"tx_ev:{idx}:0"),
                    organization_id=DEMO_ORG_ID,
                    transaction_id=tx_id,
                    event_type="payment_initiated",
                    status="ok",
                    gateway=gateway,
                    latency_ms=rng.randint(35, 110),
                    message=f"Payment request dispatched to {gateway}",
                    metadata_json={"method": method},
                    occurred_at=occurred_at,
                )
            )

            if status == "succeeded":
                event_batch.append(
                    TransactionEvent(
                        id=_det_uuid(f"tx_ev:{idx}:1"),
                        organization_id=DEMO_ORG_ID,
                        transaction_id=tx_id,
                        event_type="payment_captured",
                        status="succeeded",
                        gateway=gateway,
                        latency_ms=rng.randint(140, 480),
                        message="Authorization and settlement confirmed",
                        metadata_json=None,
                        occurred_at=occurred_at + timedelta(seconds=2),
                    )
                )
            elif status == "failed":
                is_timeout = failure_code == "GATEWAY_TIMEOUT"
                event_batch.append(
                    TransactionEvent(
                        id=_det_uuid(f"tx_ev:{idx}:1"),
                        organization_id=DEMO_ORG_ID,
                        transaction_id=tx_id,
                        event_type="gateway_timeout" if is_timeout else "authorization_declined",
                        status="failed",
                        gateway=gateway,
                        latency_ms=15000 if is_timeout else rng.randint(180, 620),
                        message=failure_reason or "Payment authorization failed",
                        metadata_json={"failure_code": failure_code},
                        occurred_at=occurred_at + timedelta(seconds=15 if is_timeout else 1),
                    )
                )
            elif status == "pending":
                event_batch.append(
                    TransactionEvent(
                        id=_det_uuid(f"tx_ev:{idx}:1"),
                        organization_id=DEMO_ORG_ID,
                        transaction_id=tx_id,
                        event_type="settlement_pending",
                        status="pending",
                        gateway=gateway,
                        latency_ms=rng.randint(210, 500),
                        message="Awaiting clearing house confirmation",
                        metadata_json=None,
                        occurred_at=occurred_at + timedelta(seconds=2),
                    )
                )
            elif status == "refunded":
                event_batch.append(
                    TransactionEvent(
                        id=_det_uuid(f"tx_ev:{idx}:1"),
                        organization_id=DEMO_ORG_ID,
                        transaction_id=tx_id,
                        event_type="payment_captured",
                        status="succeeded",
                        gateway=gateway,
                        latency_ms=rng.randint(140, 390),
                        message="Initial capture completed",
                        metadata_json=None,
                        occurred_at=occurred_at + timedelta(seconds=2),
                    )
                )
                event_batch.append(
                    TransactionEvent(
                        id=_det_uuid(f"tx_ev:{idx}:2"),
                        organization_id=DEMO_ORG_ID,
                        transaction_id=tx_id,
                        event_type="payment_refunded",
                        status="refunded",
                        gateway=gateway,
                        latency_ms=rng.randint(190, 450),
                        message="Full refund processed to original payment instrument",
                        metadata_json=None,
                        occurred_at=occurred_at + timedelta(hours=4),
                    )
                )

            if len(tx_batch) >= 1000:
                session.add_all(tx_batch)
                session.add_all(item_batch)
                session.add_all(event_batch)
                await session.flush()
                tx_batch.clear()
                item_batch.clear()
                event_batch.clear()

        if tx_batch:
            session.add_all(tx_batch)
            session.add_all(item_batch)
            session.add_all(event_batch)
            await session.flush()

        await session.commit()
        logger.info(
            "seed_completed",
            organization_id=str(DEMO_ORG_ID),
            customers=500,
            products=60,
            transactions=5000,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Wayfold synthetic enterprise data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear and reseed demo organization data (development/test only).",
    )
    args = parser.parse_args()

    configure_logging(log_level="INFO", json_logs=False)

    async def _run() -> None:
        try:
            await seed_database(reset=args.reset)
        finally:
            await get_engine().dispose()

    asyncio.run(_run())


if __name__ == "__main__":
    main()
