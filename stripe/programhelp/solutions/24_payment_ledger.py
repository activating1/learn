"""
Stripe VO Interview: Payment Ledger System
Source: https://programhelp.net/en/vo/stripe-summer-intern-vo-coding-integration/

=============================================================================
PROBLEM
=============================================================================

Design a PaymentLedger class to record payment transactions:
- No duplicate payment_id allowed
- Track total income
- Deduct from total income on refund

FOLLOW-UPS:
1. Support partial refunds (refund < original amount)
2. Optimize get_payments_by_date for large data
3. Handle illegal timestamp formats
4. Support query by time range (e.g., a month)
5. How to persist to database

=============================================================================
APPROACH
=============================================================================

Core Design:
- payments: dict[payment_id] → payment record
- date_index: dict[date] → list of payment_ids (for O(1) date lookup)
- range_index: SortedList of (timestamp, payment_id) for range queries

Time Complexity:
- add_payment: O(log n) due to sorted list insertion
- refund_payment: O(1)
- get_payments_by_date: O(k) where k = payments on that date
- get_payments_by_range: O(log n + k)
"""

from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from sortedcontainers import SortedList
from enum import Enum


# =============================================================================
# Models
# =============================================================================

class PaymentStatus(str, Enum):
    ACTIVE = "active"
    PARTIALLY_REFUNDED = "partially_refunded"
    FULLY_REFUNDED = "fully_refunded"


class Payment(BaseModel):
    """Represents a single payment record."""
    model_config = ConfigDict(frozen=False)
    
    payment_id: str
    amount: float
    timestamp: datetime
    refunded_amount: float = 0.0
    
    @property
    def status(self) -> PaymentStatus:
        if self.refunded_amount == 0:
            return PaymentStatus.ACTIVE
        elif self.refunded_amount >= self.amount:
            return PaymentStatus.FULLY_REFUNDED
        return PaymentStatus.PARTIALLY_REFUNDED
    
    @property
    def net_amount(self) -> float:
        """Amount after refunds."""
        return self.amount - self.refunded_amount
    
    @property
    def refundable_amount(self) -> float:
        """How much can still be refunded."""
        return max(0, self.amount - self.refunded_amount)


class RefundResult(BaseModel):
    """Result of a refund operation."""
    success: bool
    message: str
    refunded_amount: float = 0.0


# =============================================================================
# PaymentLedger - Main Class
# =============================================================================

class PaymentLedger:
    """
    Payment transaction recording system.
    
    Answers all follow-ups:
    1. Partial refunds: refund_payment accepts optional amount
    2. Optimized date lookup: date_index provides O(1) access
    3. Illegal timestamps: parse_timestamp validates format
    4. Range queries: SortedList enables O(log n) range search
    5. Persistence: to_dict/from_dict + save/load methods
    """
    
    SUPPORTED_FORMATS = [
        "%Y-%m-%dT%H:%M:%S",      # ISO format
        "%Y-%m-%dT%H:%M:%S.%f",   # ISO with microseconds
        "%Y-%m-%d %H:%M:%S",      # Standard datetime
        "%Y-%m-%d",               # Date only
    ]
    
    def __init__(self):
        self.payments: dict[str, Payment] = {}
        self.total_income: float = 0.0
        
        # Follow-up #2: Index by date for O(1) lookup
        self.date_index: dict[date, list[str]] = {}
        
        # Follow-up #4: Sorted structure for range queries
        # Stores (timestamp, payment_id) tuples
        self.time_index: SortedList = SortedList(key=lambda x: x[0])
    
    # =========================================================================
    # Core Operations
    # =========================================================================
    
    def add_payment(self, payment_id: str, amount: float, 
                    timestamp: str) -> tuple[bool, str]:
        """
        Add a new payment.
        
        Returns: (success, message)
        
        Follow-up #3: Validates timestamp format
        """
        # Check duplicate
        if payment_id in self.payments:
            return False, f"Payment {payment_id} already exists"
        
        # Validate amount
        if amount <= 0:
            return False, "Amount must be positive"
        
        # Follow-up #3: Parse and validate timestamp
        parsed_ts = self._parse_timestamp(timestamp)
        if parsed_ts is None:
            return False, f"Invalid timestamp format: {timestamp}"
        
        # Create payment
        payment = Payment(
            payment_id=payment_id,
            amount=amount,
            timestamp=parsed_ts
        )
        
        # Store payment
        self.payments[payment_id] = payment
        self.total_income += amount
        
        # Update date index (Follow-up #2)
        payment_date = parsed_ts.date()
        if payment_date not in self.date_index:
            self.date_index[payment_date] = []
        self.date_index[payment_date].append(payment_id)
        
        # Update time index (Follow-up #4)
        self.time_index.add((parsed_ts, payment_id))
        
        return True, "Payment added successfully"
    
    def refund_payment(self, payment_id: str, 
                       amount: Optional[float] = None) -> RefundResult:
        """
        Refund a payment (full or partial).
        
        Follow-up #1: Supports partial refunds
        - If amount is None: refund remaining amount (full refund)
        - If amount is specified: partial refund
        """
        if payment_id not in self.payments:
            return RefundResult(
                success=False, 
                message=f"Payment {payment_id} not found"
            )
        
        payment = self.payments[payment_id]
        
        # Calculate refund amount
        if amount is None:
            # Full refund of remaining
            refund_amount = payment.refundable_amount
        else:
            # Partial refund - validate
            if amount <= 0:
                return RefundResult(
                    success=False, 
                    message="Refund amount must be positive"
                )
            if amount > payment.refundable_amount:
                return RefundResult(
                    success=False,
                    message=f"Cannot refund {amount}. Max refundable: {payment.refundable_amount}"
                )
            refund_amount = amount
        
        if refund_amount == 0:
            return RefundResult(
                success=False, 
                message="Payment already fully refunded"
            )
        
        # Process refund
        payment.refunded_amount += refund_amount
        self.total_income -= refund_amount
        
        return RefundResult(
            success=True,
            message=f"Refunded {refund_amount}. Status: {payment.status.value}",
            refunded_amount=refund_amount
        )
    
    # =========================================================================
    # Query Operations
    # =========================================================================
    
    def get_payments_by_date(self, query_date: date) -> list[Payment]:
        """
        Get all payments for a specific date.
        
        Follow-up #2: O(k) where k = payments on that date
        Uses date_index for direct lookup instead of scanning all payments.
        """
        payment_ids = self.date_index.get(query_date, [])
        return [self.payments[pid] for pid in payment_ids]
    
    def get_payments_by_range(self, start: datetime, 
                               end: datetime) -> list[Payment]:
        """
        Get payments within a time range [start, end].
        
        Follow-up #4: Uses SortedList for O(log n + k) lookup
        """
        # Find range in sorted list
        # SortedList.irange gives iterator over matching elements
        results = []
        for ts, payment_id in self.time_index.irange(
            (start, ""), (end, "~")  # "~" is lexicographically after all IDs
        ):
            if start <= ts <= end:
                results.append(self.payments[payment_id])
        return results
    
    def get_payments_by_month(self, year: int, month: int) -> list[Payment]:
        """
        Get all payments for a specific month.
        
        Follow-up #4: Convenience method using range query.
        """
        from calendar import monthrange
        
        start = datetime(year, month, 1, 0, 0, 0)
        last_day = monthrange(year, month)[1]
        end = datetime(year, month, last_day, 23, 59, 59)
        
        return self.get_payments_by_range(start, end)
    
    def get_total_income(self) -> float:
        """Current total income after refunds."""
        return self.total_income
    
    def get_payment(self, payment_id: str) -> Optional[Payment]:
        """Get a specific payment by ID."""
        return self.payments.get(payment_id)
    
    # =========================================================================
    # Persistence (Follow-up #5)
    # =========================================================================
    
    def to_dict(self) -> dict:
        """
        Serialize ledger to dictionary for persistence.
        
        Follow-up #5: Can be stored in JSON, database, etc.
        """
        return {
            "payments": [
                {
                    "payment_id": p.payment_id,
                    "amount": p.amount,
                    "timestamp": p.timestamp.isoformat(),
                    "refunded_amount": p.refunded_amount
                }
                for p in self.payments.values()
            ],
            "total_income": self.total_income
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "PaymentLedger":
        """
        Deserialize ledger from dictionary.
        
        Follow-up #5: Reconstruct from persisted data.
        """
        ledger = cls()
        for p in data.get("payments", []):
            # Directly reconstruct without validation (trusted source)
            payment = Payment(
                payment_id=p["payment_id"],
                amount=p["amount"],
                timestamp=datetime.fromisoformat(p["timestamp"]),
                refunded_amount=p.get("refunded_amount", 0.0)
            )
            ledger.payments[payment.payment_id] = payment
            
            # Rebuild indexes
            payment_date = payment.timestamp.date()
            if payment_date not in ledger.date_index:
                ledger.date_index[payment_date] = []
            ledger.date_index[payment_date].append(payment.payment_id)
            ledger.time_index.add((payment.timestamp, payment.payment_id))
        
        ledger.total_income = data.get("total_income", 0.0)
        return ledger
    
    def save_to_file(self, filepath: str):
        """Save to JSON file."""
        import json
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
    
    @classmethod
    def load_from_file(cls, filepath: str) -> "PaymentLedger":
        """Load from JSON file."""
        import json
        with open(filepath, 'r') as f:
            return cls.from_dict(json.load(f))
    
    # =========================================================================
    # Internal Helpers
    # =========================================================================
    
    def _parse_timestamp(self, timestamp: str) -> Optional[datetime]:
        """
        Parse timestamp string to datetime.
        
        Follow-up #3: Handles multiple formats, returns None if invalid.
        """
        for fmt in self.SUPPORTED_FORMATS:
            try:
                return datetime.strptime(timestamp, fmt)
            except ValueError:
                continue
        
        # Try ISO format parsing (handles timezone-aware strings)
        try:
            return datetime.fromisoformat(timestamp)
        except ValueError:
            return None


# =============================================================================
# Database Persistence Example (Follow-up #5)
# =============================================================================

"""
For production database persistence, you would use SQLAlchemy:

from sqlalchemy import Column, String, Float, DateTime, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()

class PaymentDB(Base):
    __tablename__ = 'payments'
    
    payment_id = Column(String, primary_key=True)
    amount = Column(Float, nullable=False)
    timestamp = Column(DateTime, nullable=False, index=True)  # Indexed for range queries
    refunded_amount = Column(Float, default=0.0)

class PaymentLedgerDB:
    def __init__(self, connection_string: str):
        self.engine = create_engine(connection_string)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
    
    def add_payment(self, payment_id: str, amount: float, timestamp: str):
        session = self.Session()
        try:
            payment = PaymentDB(payment_id=payment_id, amount=amount, 
                               timestamp=datetime.fromisoformat(timestamp))
            session.add(payment)
            session.commit()
            return True
        except IntegrityError:
            session.rollback()
            return False
        finally:
            session.close()
    
    def get_payments_by_range(self, start: datetime, end: datetime):
        session = self.Session()
        return session.query(PaymentDB).filter(
            PaymentDB.timestamp >= start,
            PaymentDB.timestamp <= end
        ).all()
"""


# =============================================================================
# Tests
# =============================================================================

if __name__ == "__main__":
    from datetime import timedelta
    
    def test_section(name: str):
        print(f"\n{'='*60}\n{name}\n{'='*60}")
    
    ledger = PaymentLedger()
    
    # -------------------------------------------------------------------------
    test_section("Test 1: Basic Payments")
    # -------------------------------------------------------------------------
    
    result = ledger.add_payment("PAY001", 100.0, "2024-01-15T10:30:00")
    print(f"Add PAY001: {result}")
    
    result = ledger.add_payment("PAY002", 250.0, "2024-01-15T14:00:00")
    print(f"Add PAY002: {result}")
    
    result = ledger.add_payment("PAY003", 75.0, "2024-01-20T09:00:00")
    print(f"Add PAY003: {result}")
    
    print(f"Total income: ${ledger.get_total_income()}")
    
    # -------------------------------------------------------------------------
    test_section("Test 2: Duplicate Payment (Should Fail)")
    # -------------------------------------------------------------------------
    
    result = ledger.add_payment("PAY001", 50.0, "2024-01-16T10:00:00")
    print(f"Add duplicate PAY001: {result}")
    
    # -------------------------------------------------------------------------
    test_section("Test 3: Invalid Timestamp (Follow-up #3)")
    # -------------------------------------------------------------------------
    
    result = ledger.add_payment("PAY004", 100.0, "not-a-date")
    print(f"Add with invalid timestamp: {result}")
    
    result = ledger.add_payment("PAY004", 100.0, "2024-13-45T99:99:99")
    print(f"Add with invalid date values: {result}")
    
    # -------------------------------------------------------------------------
    test_section("Test 4: Partial Refund (Follow-up #1)")
    # -------------------------------------------------------------------------
    
    print(f"PAY001 before refund: amount={ledger.get_payment('PAY001').amount}, "
          f"refunded={ledger.get_payment('PAY001').refunded_amount}")
    
    result = ledger.refund_payment("PAY001", 30.0)
    print(f"Partial refund $30: {result}")
    print(f"Total income after partial refund: ${ledger.get_total_income()}")
    
    result = ledger.refund_payment("PAY001", 50.0)
    print(f"Another partial refund $50: {result}")
    print(f"Total income: ${ledger.get_total_income()}")
    
    # Try to refund more than remaining
    result = ledger.refund_payment("PAY001", 50.0)
    print(f"Over-refund attempt: {result}")
    
    # -------------------------------------------------------------------------
    test_section("Test 5: Full Refund")
    # -------------------------------------------------------------------------
    
    result = ledger.refund_payment("PAY001")  # Refund remaining
    print(f"Full refund of remaining: {result}")
    print(f"PAY001 status: {ledger.get_payment('PAY001').status}")
    print(f"Total income: ${ledger.get_total_income()}")
    
    # -------------------------------------------------------------------------
    test_section("Test 6: Get Payments by Date (Follow-up #2)")
    # -------------------------------------------------------------------------
    
    payments_jan15 = ledger.get_payments_by_date(date(2024, 1, 15))
    print(f"Payments on 2024-01-15: {[p.payment_id for p in payments_jan15]}")
    
    payments_jan20 = ledger.get_payments_by_date(date(2024, 1, 20))
    print(f"Payments on 2024-01-20: {[p.payment_id for p in payments_jan20]}")
    
    payments_none = ledger.get_payments_by_date(date(2024, 2, 1))
    print(f"Payments on 2024-02-01: {[p.payment_id for p in payments_none]}")
    
    # -------------------------------------------------------------------------
    test_section("Test 7: Range Query (Follow-up #4)")
    # -------------------------------------------------------------------------
    
    # Add more payments for range testing
    ledger.add_payment("PAY005", 200.0, "2024-02-10T12:00:00")
    ledger.add_payment("PAY006", 150.0, "2024-02-15T12:00:00")
    ledger.add_payment("PAY007", 300.0, "2024-03-01T12:00:00")
    
    start = datetime(2024, 1, 14)
    end = datetime(2024, 1, 21)
    range_payments = ledger.get_payments_by_range(start, end)
    print(f"Payments from Jan 14-21: {[p.payment_id for p in range_payments]}")
    
    # -------------------------------------------------------------------------
    test_section("Test 8: Monthly Query (Follow-up #4)")
    # -------------------------------------------------------------------------
    
    jan_payments = ledger.get_payments_by_month(2024, 1)
    print(f"January 2024 payments: {[p.payment_id for p in jan_payments]}")
    
    feb_payments = ledger.get_payments_by_month(2024, 2)
    print(f"February 2024 payments: {[p.payment_id for p in feb_payments]}")
    
    # -------------------------------------------------------------------------
    test_section("Test 9: Persistence (Follow-up #5)")
    # -------------------------------------------------------------------------
    
    # Serialize
    data = ledger.to_dict()
    print(f"Serialized {len(data['payments'])} payments")
    print(f"Total income in serialized data: ${data['total_income']}")
    
    # Deserialize
    restored_ledger = PaymentLedger.from_dict(data)
    print(f"Restored ledger has {len(restored_ledger.payments)} payments")
    print(f"Restored total income: ${restored_ledger.get_total_income()}")
    
    # Verify indexes work after restoration
    restored_jan = restored_ledger.get_payments_by_date(date(2024, 1, 15))
    print(f"Restored ledger - Jan 15 payments: {[p.payment_id for p in restored_jan]}")
    
    # -------------------------------------------------------------------------
    test_section("Summary")
    # -------------------------------------------------------------------------
    
    print("""
Follow-ups Addressed:
    
1. PARTIAL REFUNDS: refund_payment(payment_id, amount=30.0)
   - Tracks refunded_amount separately
   - Validates against refundable_amount
   - Supports multiple partial refunds
    
2. OPTIMIZED DATE LOOKUP: date_index dict
   - O(1) lookup by date
   - No scanning of all payments
    
3. INVALID TIMESTAMPS: _parse_timestamp()
   - Tries multiple formats
   - Returns None on failure
   - add_payment returns (False, error_message)
    
4. RANGE QUERIES: SortedList time_index
   - O(log n + k) for range queries
   - get_payments_by_range(start, end)
   - get_payments_by_month(year, month) convenience method
    
5. PERSISTENCE: to_dict/from_dict
   - JSON serialization for file storage
   - Rebuilds all indexes on load
   - SQLAlchemy example for production DB
""")









