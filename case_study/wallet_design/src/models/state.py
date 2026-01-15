"""
State Models - Derived State from Events

From the PDF (Event Sourcing):
- "Current state is DERIVED from events"
- "State can be rebuilt by replaying events"
- "Multiple views from same events" (CQRS)

From PDF (CQRS):
- Write Path: Commands → Events → Event Log
- Read Path: Event Log → State Machine → Queries

Key Insight: The State Machine is IN-MEMORY for fast reads.
It's rebuilt from the Event Log on startup (replay).
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Set
from enum import Enum


class AccountStatus(Enum):
    """Account lifecycle states."""
    ACTIVE = "ACTIVE"
    FROZEN = "FROZEN"
    CLOSED = "CLOSED"


@dataclass
class AccountState:
    """
    In-memory representation of account state.
    
    From PDF: "State machines on each node. Eventually consistent
    with write path. Can use specialized read replicas."
    
    This is the READ MODEL in CQRS - optimized for queries.
    It's derived entirely from events and can be rebuilt at any time.
    
    Note: All monetary values are in CENTS to avoid floating-point issues.
    """
    account_id: str
    
    # Balance information (all in cents)
    balance: int = 0
    reserved_balance: int = 0  # Money reserved for pending transactions
    
    # Account metadata
    owner_name: str = ""
    currency: str = "USD"
    status: AccountStatus = AccountStatus.ACTIVE
    
    # Event tracking (for idempotency and versioning)
    version: int = 0  # Last applied event sequence
    processed_step_ids: Set[str] = field(default_factory=set)
    
    # Timestamps
    created_at: Optional[datetime] = None
    last_updated: Optional[datetime] = None
    
    @property
    def available_balance(self) -> int:
        """
        Balance available for new transactions.
        
        From PDF (TC/C pattern): "Reserve funds in a separate field.
        Resources remain usable during TRY phase."
        """
        return self.balance - self.reserved_balance
    
    @property
    def balance_dollars(self) -> float:
        """Balance in dollars (for display only)."""
        return self.balance / 100
    
    @property
    def available_balance_dollars(self) -> float:
        """Available balance in dollars (for display only)."""
        return self.available_balance / 100
    
    def can_debit(self, amount: int) -> bool:
        """Check if account has sufficient available balance."""
        return self.available_balance >= amount and self.status == AccountStatus.ACTIVE
    
    def is_step_processed(self, step_id: str) -> bool:
        """
        Check if a step has already been processed (idempotency).
        
        From PDF: "Idempotent operations ensure safe retry."
        """
        return step_id in self.processed_step_ids
    
    def __str__(self) -> str:
        return (
            f"Account({self.account_id}: "
            f"${self.balance_dollars:.2f} available, "
            f"${self.reserved_balance/100:.2f} reserved, "
            f"status={self.status.value})"
        )


@dataclass
class TransactionRecord:
    """
    Read model for transaction history.
    
    This is a denormalized view built from events for
    efficient querying of transaction history.
    """
    transaction_id: str
    from_account: str
    to_account: str
    amount: int
    currency: str
    status: str  # "completed", "pending", "failed", "compensated"
    timestamp: datetime
    description: str = ""
    
    @property
    def amount_dollars(self) -> float:
        return self.amount / 100
    
    def __str__(self) -> str:
        return (
            f"Transaction({self.transaction_id[:8]}...: "
            f"{self.from_account} → {self.to_account}, "
            f"${self.amount_dollars:.2f}, {self.status})"
        )

