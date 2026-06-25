"""
Seed script: populates the database with realistic demo data.

Per the assessment spec:
    5 customers, 15 credit gaps, 20 offers, including:
    - a poor-credit customer
    - an excellent-credit customer
    - a customer with no score
    - a customer with resolved gaps
    - a customer with mixed (open + resolved) gaps

Run with:  python scripts/seed.py
Safe to re-run: it wipes and recreates all rows each time.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models.models import CreditGap, Customer, Offer  # noqa: E402


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # Wipe existing data for a clean, repeatable seed.
        db.query(Offer).delete()
        db.query(CreditGap).delete()
        db.query(Customer).delete()
        db.commit()

        now = datetime.now(timezone.utc)

        # --- Customers -----------------------------------------------
        # C1: poor credit
        c1 = Customer(
            name="Ravi Kumar",
            mobile="9876543210",
            pan="ABCDE1234F",
            cibil_score=580,
            score_fetched_at=now - timedelta(days=5),
        )
        # C2: excellent credit
        c2 = Customer(
            name="Anita Sharma",
            mobile="9876543211",
            pan="FGHIJ5678K",
            cibil_score=810,
            score_fetched_at=now - timedelta(days=2),
        )
        # C3: no score yet
        c3 = Customer(
            name="Vikram Singh",
            mobile="9876543212",
            pan="KLMNO9012P",
            cibil_score=None,
            score_fetched_at=None,
        )
        # C4: has only resolved gaps
        c4 = Customer(
            name="Priya Reddy",
            mobile="9876543213",
            pan="QRSTU3456V",
            cibil_score=700,
            score_fetched_at=now - timedelta(days=10),
        )
        # C5: mixed gaps (some open, some resolved)
        c5 = Customer(
            name="Arjun Mehta",
            mobile="9876543214",
            pan="WXYZA7890B",
            cibil_score=645,
            score_fetched_at=now - timedelta(days=1),
        )

        db.add_all([c1, c2, c3, c4, c5])
        db.commit()  # commit so each customer gets an id

        # --- Credit gaps (15 total) ------------------------------------
        gaps = [
            # C1 (poor credit) - 4 open gaps
            CreditGap(customer_id=c1.id, factor="Credit utilisation", current_value="91%",
                       ideal_value="below 30%", impact="high", estimated_score_gain=35,
                       action_description="Pay down credit cards to under 30% utilisation.",
                       status="open"),
            CreditGap(customer_id=c1.id, factor="Missed EMI", current_value="3 missed in 2024",
                       ideal_value="0 missed", impact="high", estimated_score_gain=25,
                       action_description="Clear all overdue EMIs immediately.", status="open"),
            CreditGap(customer_id=c1.id, factor="Written-off account", current_value="1 account",
                       ideal_value="0 accounts", impact="high", estimated_score_gain=40,
                       action_description="Settle the written-off account with the lender.",
                       status="open"),
            CreditGap(customer_id=c1.id, factor="Credit age", current_value="0.8 years",
                       ideal_value="3+ years", impact="medium", estimated_score_gain=10,
                       action_description="Keep oldest accounts open and active.", status="open"),

            # C2 (excellent credit) - 1 minor open gap
            CreditGap(customer_id=c2.id, factor="Hard enquiries", current_value="4 in 6 months",
                       ideal_value="below 3", impact="low", estimated_score_gain=5,
                       action_description="Avoid applying for new credit for a few months.",
                       status="open"),

            # C3 (no score yet) - 2 open gaps (data exists even without a score)
            CreditGap(customer_id=c3.id, factor="Credit utilisation", current_value="65%",
                       ideal_value="below 30%", impact="medium", estimated_score_gain=20,
                       action_description="Reduce credit card balances.", status="open"),
            CreditGap(customer_id=c3.id, factor="No active credit line", current_value="0 active",
                       ideal_value="1+ active", impact="medium", estimated_score_gain=15,
                       action_description="Open and responsibly use a credit line.", status="open"),

            # C4 (only resolved gaps) - 3 resolved
            CreditGap(customer_id=c4.id, factor="Missed EMI", current_value="1 missed in 2023",
                       ideal_value="0 missed", impact="high", estimated_score_gain=25,
                       action_description="Cleared overdue EMI on personal loan.",
                       status="resolved", resolved_at=now - timedelta(days=20)),
            CreditGap(customer_id=c4.id, factor="Credit utilisation", current_value="45%",
                       ideal_value="below 30%", impact="medium", estimated_score_gain=15,
                       action_description="Paid down credit card balance.",
                       status="resolved", resolved_at=now - timedelta(days=15)),
            CreditGap(customer_id=c4.id, factor="Hard enquiries", current_value="5 in 6 months",
                       ideal_value="below 3", impact="low", estimated_score_gain=5,
                       action_description="Stopped applying for new credit.",
                       status="resolved", resolved_at=now - timedelta(days=8)),

            # C5 (mixed: open + resolved) - 5 gaps
            CreditGap(customer_id=c5.id, factor="Credit utilisation", current_value="55%",
                       ideal_value="below 30%", impact="high", estimated_score_gain=30,
                       action_description="Reduce utilisation across all cards.", status="open"),
            CreditGap(customer_id=c5.id, factor="Credit age", current_value="2 years",
                       ideal_value="3+ years", impact="medium", estimated_score_gain=10,
                       action_description="Avoid closing your oldest account.", status="open"),
            CreditGap(customer_id=c5.id, factor="Hard enquiries", current_value="4 in 6 months",
                       ideal_value="below 3", impact="low", estimated_score_gain=5,
                       action_description="Limit new credit applications.", status="open"),
            CreditGap(customer_id=c5.id, factor="Missed EMI", current_value="1 missed in 2023",
                       ideal_value="0 missed", impact="high", estimated_score_gain=25,
                       action_description="Cleared the overdue EMI.",
                       status="resolved", resolved_at=now - timedelta(days=30)),
            CreditGap(customer_id=c5.id, factor="Account status error", current_value="1 incorrect",
                       ideal_value="0 incorrect", impact="medium", estimated_score_gain=15,
                       action_description="Disputed and corrected an inaccurate account status.",
                       status="resolved", resolved_at=now - timedelta(days=12)),
        ]
        db.add_all(gaps)
        db.commit()

        # --- Offers (20 total) -----------------------------------------
        offers = [
            # C1 (score 580) - mostly locked offers
            Offer(customer_id=c1.id, lender="Bajaj Finserv", amount=150000, interest_rate=15.5,
                   tenure_months=24, min_score_required=550, status="active"),
            Offer(customer_id=c1.id, lender="HDFC Bank", amount=300000, interest_rate=12.0,
                   tenure_months=36, min_score_required=650, status="pending"),
            Offer(customer_id=c1.id, lender="ICICI Bank", amount=500000, interest_rate=11.0,
                   tenure_months=48, min_score_required=700, status="pending"),
            Offer(customer_id=c1.id, lender="IDFC First Bank", amount=200000, interest_rate=14.0,
                   tenure_months=24, min_score_required=600, status="pending"),

            # C2 (score 810) - all unlocked, varied statuses
            Offer(customer_id=c2.id, lender="HDFC Bank", amount=1000000, interest_rate=9.5,
                   tenure_months=60, min_score_required=750, status="disbursed"),
            Offer(customer_id=c2.id, lender="ICICI Bank", amount=750000, interest_rate=10.0,
                   tenure_months=48, min_score_required=700, status="active"),
            Offer(customer_id=c2.id, lender="SBI", amount=500000, interest_rate=9.8,
                   tenure_months=36, min_score_required=720, status="pending"),
            Offer(customer_id=c2.id, lender="Axis Bank", amount=600000, interest_rate=10.2,
                   tenure_months=48, min_score_required=780, status="pending"),

            # C3 (no score) - all effectively locked
            Offer(customer_id=c3.id, lender="Bajaj Finserv", amount=100000, interest_rate=16.0,
                   tenure_months=12, min_score_required=600, status="pending"),
            Offer(customer_id=c3.id, lender="HDFC Bank", amount=250000, interest_rate=13.0,
                   tenure_months=24, min_score_required=650, status="pending"),
            Offer(customer_id=c3.id, lender="ICICI Bank", amount=400000, interest_rate=12.5,
                   tenure_months=36, min_score_required=680, status="pending"),

            # C4 (score 700) - boundary-testing offers
            Offer(customer_id=c4.id, lender="HDFC Bank", amount=500000, interest_rate=10.5,
                   tenure_months=36, min_score_required=700, status="active"),  # exact boundary
            Offer(customer_id=c4.id, lender="ICICI Bank", amount=600000, interest_rate=10.8,
                   tenure_months=48, min_score_required=650, status="pending"),
            Offer(customer_id=c4.id, lender="SBI", amount=450000, interest_rate=9.9,
                   tenure_months=36, min_score_required=720, status="pending"),  # still locked

            # C5 (score 645) - boundary-testing offers
            Offer(customer_id=c5.id, lender="Bajaj Finserv", amount=300000, interest_rate=13.0,
                   tenure_months=24, min_score_required=620, status="active"),
            Offer(customer_id=c5.id, lender="HDFC Bank", amount=350000, interest_rate=12.0,
                   tenure_months=30, min_score_required=645, status="pending"),  # exact boundary
            Offer(customer_id=c5.id, lender="IDFC First Bank", amount=200000, interest_rate=14.5,
                   tenure_months=18, min_score_required=600, status="pending"),
            Offer(customer_id=c5.id, lender="ICICI Bank", amount=500000, interest_rate=11.5,
                   tenure_months=48, min_score_required=700, status="pending"),  # locked
            Offer(customer_id=c5.id, lender="Axis Bank", amount=250000, interest_rate=13.5,
                   tenure_months=24, min_score_required=650, status="pending"),  # locked by 5 pts
            Offer(customer_id=c5.id, lender="SBI", amount=400000, interest_rate=10.9,
                   tenure_months=36, min_score_required=640, status="pending"),
        ]
        db.add_all(offers)
        db.commit()

        print("Seed complete:")
        print(f"  Customers: {db.query(Customer).count()}")
        print(f"  Credit gaps: {db.query(CreditGap).count()}")
        print(f"  Offers: {db.query(Offer).count()}")
        print("\nCustomer IDs for quick testing:")
        for c in db.query(Customer).all():
            label = {
                c1.id: "poor credit",
                c2.id: "excellent credit",
                c3.id: "no score yet",
                c4.id: "resolved gaps only",
                c5.id: "mixed gaps",
            }.get(c.id, "")
            print(f"  id={c.id}  {c.name}  score={c.cibil_score}  ({label})")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
