"""
Events - Immutable Facts That Happened

From the PDF (Event Sourcing):
- Events are FACTS that already happened (past tense)
- Events are IMMUTABLE - once stored, never modified
- Events are DETERMINISTIC - replaying gives same result
- Events are the SOURCE OF TRUTH - state is derived from events
- Events are stored in append-only log (sequential I/O)

Key Insight: "Instead of storing current state, you store EVERY event
that happened. The current balance is DERIVED by replaying all events."

Command vs Event:
- Command: "Transfer $20 from Alex to Bob" (intention, may fail)
- Event: "Transferred $20 from Alex to Bob at 2:30 PM" (fact, happened)
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, Optional
from enum import Enum, auto
import uuid
import json


class EventType(Enum):
    """
    All event types in the system.
    
    Using past tense as per event sourcing conventions.
    """
    # Account lifecycle
    ACCOUNT_CREATED = "ACCOUNT_CREATED"
    ACCOUNT_CLOSED = "ACCOUNT_CLOSED"
    
    # Balance changes
    FUNDS_DEPOSITED = "FUNDS_DEPOSITED"
    FUNDS_WITHDRAWN = "FUNDS_WITHDRAWN"
    FUNDS_DEBITED = "FUNDS_DEBITED"      # Transfer out (debit side)
    FUNDS_CREDITED = "FUNDS_CREDITED"    # Transfer in (credit side)
    
    # Compensation events (Saga pattern)
    DEBIT_REVERSED = "DEBIT_REVERSED"    # Undo a debit
    CREDIT_REVERSED = "CREDIT_REVERSED"  # Undo a credit


@dataclass
class Event:
    """
    Base event class for event sourcing.
    
    From PDF: "Events must be deterministic. Commands may contain 
    randomness or I/O, but events must be deterministic."
    
    All randomness (like timestamp, event_id) is captured at 
    event creation time, making the event deterministic for replay.
    
    Attributes:
        event_id: Unique identifier for this event
        event_type: Type of event (from EventType enum)
        aggregate_id: The entity this event belongs to (account_id)
        sequence: Order within the aggregate (for optimistic locking)
        global_sequence: Order across all events (for total ordering)
        timestamp: When the event was created (captured, not computed on replay)
        data: Event-specific payload
        metadata: Additional context (correlation_id, causation_id, etc.)
    """
    event_type: EventType
    aggregate_id: str  # The account ID
    data: Dict[str, Any]
    
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    sequence: int = 0          # Per-aggregate sequence
    global_sequence: int = 0   # Global sequence across all events
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize event to dictionary for storage."""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "aggregate_id": self.aggregate_id,
            "sequence": self.sequence,
            "global_sequence": self.global_sequence,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data,
            "metadata": self.metadata,
        }
    
    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Event":
        """Deserialize event from dictionary."""
        return cls(
            event_id=d["event_id"],
            event_type=EventType(d["event_type"]),
            aggregate_id=d["aggregate_id"],
            sequence=d["sequence"],
            global_sequence=d["global_sequence"],
            timestamp=datetime.fromisoformat(d["timestamp"]),
            data=d["data"],
            metadata=d.get("metadata", {}),
        )
    
    def to_json(self) -> str:
        """Serialize to JSON string."""
        return json.dumps(self.to_dict())
    
    @classmethod
    def from_json(cls, json_str: str) -> "Event":
        """Deserialize from JSON string."""
        return cls.from_dict(json.loads(json_str))


# ============================================================================
# Specific Event Types (Factory Methods)
# ============================================================================

class AccountCreatedEvent:
    """Factory for ACCOUNT_CREATED events."""
    
    @staticmethod
    def create(
        account_id: str,
        owner_name: str,
        initial_balance: int = 0,
        currency: str = "USD",
        command_id: Optional[str] = None,
    ) -> Event:
        """
        Create an AccountCreated event.
        
        Example:
            event = AccountCreatedEvent.create(
                account_id="alice",
                owner_name="Alice Smith",
                initial_balance=0,
                currency="USD"
            )
        """
        return Event(
            event_type=EventType.ACCOUNT_CREATED,
            aggregate_id=account_id,
            data={
                "owner_name": owner_name,
                "initial_balance": initial_balance,
                "currency": currency,
            },
            metadata={"command_id": command_id} if command_id else {},
        )


class FundsDepositedEvent:
    """Factory for FUNDS_DEPOSITED events."""
    
    @staticmethod
    def create(
        account_id: str,
        amount: int,
        source: str = "",
        reference: str = "",
        command_id: Optional[str] = None,
    ) -> Event:
        """
        Create a FundsDeposited event.
        
        Example:
            event = FundsDepositedEvent.create(
                account_id="alice",
                amount=10000,  # $100.00
                source="bank_transfer"
            )
        """
        return Event(
            event_type=EventType.FUNDS_DEPOSITED,
            aggregate_id=account_id,
            data={
                "amount": amount,
                "source": source,
                "reference": reference,
            },
            metadata={"command_id": command_id} if command_id else {},
        )


class FundsDebitedEvent:
    """
    Factory for FUNDS_DEBITED events.
    
    This event is created when money leaves an account
    as part of a transfer operation.
    """
    
    @staticmethod
    def create(
        account_id: str,
        amount: int,
        destination_account: str,
        saga_id: str,
        step_id: str,
    ) -> Event:
        """
        Create a FundsDebited event.
        
        Example:
            event = FundsDebitedEvent.create(
                account_id="alice",
                amount=5000,
                destination_account="bob",
                saga_id="saga_123",
                step_id="step_1"
            )
        """
        return Event(
            event_type=EventType.FUNDS_DEBITED,
            aggregate_id=account_id,
            data={
                "amount": amount,
                "destination_account": destination_account,
                "saga_id": saga_id,
                "step_id": step_id,
            },
            metadata={
                "saga_id": saga_id,
                "step_id": step_id,
            },
        )


class FundsCreditedEvent:
    """
    Factory for FUNDS_CREDITED events.
    
    This event is created when money enters an account
    as part of a transfer operation.
    """
    
    @staticmethod
    def create(
        account_id: str,
        amount: int,
        source_account: str,
        saga_id: str,
        step_id: str,
    ) -> Event:
        """
        Create a FundsCredited event.
        
        Example:
            event = FundsCreditedEvent.create(
                account_id="bob",
                amount=5000,
                source_account="alice",
                saga_id="saga_123",
                step_id="step_2"
            )
        """
        return Event(
            event_type=EventType.FUNDS_CREDITED,
            aggregate_id=account_id,
            data={
                "amount": amount,
                "source_account": source_account,
                "saga_id": saga_id,
                "step_id": step_id,
            },
            metadata={
                "saga_id": saga_id,
                "step_id": step_id,
            },
        )


class DebitReversedEvent:
    """
    Factory for DEBIT_REVERSED events (Compensation).
    
    From PDF (Saga Pattern): "Compensating actions undo previous steps
    if a later step fails. Must be idempotent (safe to retry)."
    """
    
    @staticmethod
    def create(
        account_id: str,
        amount: int,
        saga_id: str,
        original_step_id: str,
        reason: str,
    ) -> Event:
        """
        Create a DebitReversed event (compensation).
        
        Example:
            event = DebitReversedEvent.create(
                account_id="alice",
                amount=5000,
                saga_id="saga_123",
                original_step_id="step_1",
                reason="Credit to bob failed"
            )
        """
        return Event(
            event_type=EventType.DEBIT_REVERSED,
            aggregate_id=account_id,
            data={
                "amount": amount,
                "saga_id": saga_id,
                "original_step_id": original_step_id,
                "reason": reason,
                "is_compensation": True,
            },
            metadata={
                "saga_id": saga_id,
                "is_compensation": True,
            },
        )

