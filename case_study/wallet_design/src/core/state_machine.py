"""State Machine - In-Memory State Projection (Read Path).

From the PDF (CQRS):
- "Read Path optimized for PERFORMANCE"
- "State machines on each node"
- "Eventually consistent with write path"
- "Rebuilt on startup by replaying events"

From PDF (Event Sourcing):
- "Current balance = REPLAY all events"
- "Balance at any point = REPLAY events up to that point"

Key Concept: The State Machine applies events to derive current state.
It's the READ MODEL in CQRS - optimized for queries.

IMPORTANT TERMINOLOGY (used throughout this case study):
- APPEND: write an event to the event log / event store (source of truth)
- COMMIT: make the appended event durable + agreed-upon (e.g., fsync/DB txn commit,
  or in a distributed log: replicated/committed via consensus)
- APPLY: update a *projection* (read model / cache) based on a committed event

In this demo:
- `event_store.append(event)` effectively acts like "append + commit" (in-memory).
- `StateMachine.apply_event(event)` is the "apply" step (projection update).

Do NOT treat `StateMachine` as the source of truth.
It is a cache/projection that exists to make reads and validations fast.
"""

from typing import Dict, Optional, Set, List
from threading import RLock
import logging

from ..models.events import Event, EventType
from ..models.state import AccountState, AccountStatus

logger = logging.getLogger(__name__)


class StateMachine:
    """
    In-memory state machine for wallet partition.
    
    From PDF: "The state machine maintains current balances.
    Rebuilt on startup by replaying events."
    
    Features:
    - Derives state from events (event sourcing)
    - Tracks processed step_ids for idempotency
    - Thread-safe for concurrent reads
    - Can rebuild from any point in event stream

    Source-of-truth reminder:
    - The authoritative history is the event log (EventStore).
    - This state machine is a derived projection (a cache).
      If it is lost or behind, it can be rebuilt by replaying committed events.
    """
    
    def __init__(self, partition_id: int = 0):
        self.partition_id = partition_id
        self._accounts: Dict[str, AccountState] = {}
        self._processed_step_ids: Set[str] = set()
        self._last_applied_sequence: int = 0
        self._lock = RLock()
        
        logger.info(f"StateMachine initialized for partition {partition_id}")
    
    def apply_event(self, event: Event) -> None:
        """
        Apply a single event to update the in-memory projection (cache).
        
        From PDF (Event Sourcing): "Events are applied to state machine
        after synchronization is complete."
        
        This is the core of event sourcing - state is DERIVED from events.

        Reliability note (real systems):
        - Applying an event MUST be idempotent because events may be re-delivered
          (retries, recovery, restarts).
        - In a DB-backed projector, "apply balance update" and "mark event/step applied"
          must be in ONE atomic transaction (or protected by a unique constraint) to
          avoid double-debits on retries.
        """
        with self._lock:
            # Idempotency (demo):
            # We assume events are delivered in increasing `global_sequence` order.
            # If an event is re-delivered with an already-applied global sequence,
            # skip it to avoid re-applying the projection change.
            if event.global_sequence <= self._last_applied_sequence:
                logger.debug(f"Skipping already applied event: {event.global_sequence}")
                return
            
            account_id = event.aggregate_id
            
            # APPLY: update the projection based on event type (this mutates the cache).
            if event.event_type == EventType.ACCOUNT_CREATED:
                self._apply_account_created(account_id, event)
            
            elif event.event_type == EventType.FUNDS_DEPOSITED:
                self._apply_funds_deposited(account_id, event)
            
            elif event.event_type == EventType.FUNDS_DEBITED:
                self._apply_funds_debited(account_id, event)
            
            elif event.event_type == EventType.FUNDS_CREDITED:
                self._apply_funds_credited(account_id, event)
            
            elif event.event_type == EventType.DEBIT_REVERSED:
                self._apply_debit_reversed(account_id, event)
            
            elif event.event_type == EventType.ACCOUNT_CLOSED:
                self._apply_account_closed(account_id, event)
            
            # Track step_id for command-level idempotency (Saga pattern).
            # This is what allows `CommandHandler` to treat repeated step commands as safe retries.
            step_id = event.data.get("step_id") or event.metadata.get("step_id")
            if step_id:
                self._processed_step_ids.add(step_id)
            
            # Update apply/checkpoint tracking (projection bookkeeping).
            self._last_applied_sequence = event.global_sequence
            if account_id in self._accounts:
                self._accounts[account_id].version = event.sequence
                self._accounts[account_id].last_updated = event.timestamp
            
            logger.debug(
                f"Applied {event.event_type.value} to {account_id}, "
                f"seq={event.global_sequence}"
            )
    
    def _apply_account_created(self, account_id: str, event: Event) -> None:
        """Apply ACCOUNT_CREATED event."""
        if account_id in self._accounts:
            logger.warning(f"Account {account_id} already exists, skipping creation")
            return
        
        self._accounts[account_id] = AccountState(
            account_id=account_id,
            balance=event.data.get("initial_balance", 0),
            owner_name=event.data.get("owner_name", ""),
            currency=event.data.get("currency", "USD"),
            status=AccountStatus.ACTIVE,
            created_at=event.timestamp,
            last_updated=event.timestamp,
        )
        logger.info(f"Account created: {account_id}")
    
    def _apply_funds_deposited(self, account_id: str, event: Event) -> None:
        """Apply FUNDS_DEPOSITED event."""
        account = self._get_or_create_account(account_id)
        amount = event.data["amount"]
        account.balance += amount
        logger.info(f"Deposited {amount} cents to {account_id}, new balance: {account.balance}")
    
    def _apply_funds_debited(self, account_id: str, event: Event) -> None:
        """
        Apply FUNDS_DEBITED event (transfer out).
        
        From PDF: "Step 1: Deduct money from source account"
        """
        account = self._get_or_create_account(account_id)
        amount = event.data["amount"]
        account.balance -= amount
        logger.info(
            f"Debited {amount} cents from {account_id} → {event.data.get('destination_account')}, "
            f"new balance: {account.balance}"
        )
    
    def _apply_funds_credited(self, account_id: str, event: Event) -> None:
        """
        Apply FUNDS_CREDITED event (transfer in).
        
        From PDF: "Step 2: Add money to destination account"
        """
        account = self._get_or_create_account(account_id)
        amount = event.data["amount"]
        account.balance += amount
        logger.info(
            f"Credited {amount} cents to {account_id} ← {event.data.get('source_account')}, "
            f"new balance: {account.balance}"
        )
    
    def _apply_debit_reversed(self, account_id: str, event: Event) -> None:
        """
        Apply DEBIT_REVERSED event (compensation).
        
        From PDF (Saga Pattern): "Compensating actions undo previous steps."
        """
        account = self._get_or_create_account(account_id)
        amount = event.data["amount"]
        account.balance += amount  # Reverse the debit
        logger.info(
            f"Reversed debit of {amount} cents to {account_id}, "
            f"new balance: {account.balance}, reason: {event.data.get('reason')}"
        )
    
    def _apply_account_closed(self, account_id: str, event: Event) -> None:
        """Apply ACCOUNT_CLOSED event."""
        account = self._get_or_create_account(account_id)
        account.status = AccountStatus.CLOSED
        logger.info(f"Account closed: {account_id}")
    
    def _get_or_create_account(self, account_id: str) -> AccountState:
        """Get account or create a placeholder (for partial replays)."""
        if account_id not in self._accounts:
            # This shouldn't happen in normal flow, but handle gracefully
            logger.warning(f"Account {account_id} not found, creating placeholder")
            self._accounts[account_id] = AccountState(account_id=account_id)
        return self._accounts[account_id]
    
    # ========================================================================
    # Query Methods (Read Path)
    # ========================================================================
    
    def get_account(self, account_id: str) -> Optional[AccountState]:
        """Get account state by ID."""
        with self._lock:
            return self._accounts.get(account_id)
    
    def get_balance(self, account_id: str) -> int:
        """Get current balance for account."""
        with self._lock:
            account = self._accounts.get(account_id)
            return account.balance if account else 0
    
    def get_available_balance(self, account_id: str) -> int:
        """Get available balance (balance - reserved)."""
        with self._lock:
            account = self._accounts.get(account_id)
            return account.available_balance if account else 0
    
    def account_exists(self, account_id: str) -> bool:
        """Check if account exists."""
        with self._lock:
            return account_id in self._accounts
    
    def can_debit(self, account_id: str, amount: int) -> bool:
        """
        Check if account can be debited.
        
        From PDF: "Validate command against current state."
        """
        with self._lock:
            account = self._accounts.get(account_id)
            if not account:
                return False
            return account.can_debit(amount)
    
    def is_step_processed(self, step_id: str) -> bool:
        """
        Check if a step has been processed (idempotency).
        
        From PDF: "Idempotent operations ensure safe retry."
        """
        with self._lock:
            return step_id in self._processed_step_ids
    
    def get_all_accounts(self) -> List[AccountState]:
        """Get all accounts (for debugging/display)."""
        with self._lock:
            return list(self._accounts.values())
    
    def get_last_applied_sequence(self) -> int:
        """Get the last applied event sequence."""
        with self._lock:
            return self._last_applied_sequence
    
    # ========================================================================
    # Replay Methods
    # ========================================================================
    
    def replay_events(self, events: List[Event]) -> int:
        """
        Replay a list of events to rebuild state.
        
        From PDF: "State can be rebuilt by replaying events."
        
        Returns: Number of events applied
        """
        count = 0
        for event in events:
            self.apply_event(event)
            count += 1
        logger.info(f"Replayed {count} events")
        return count
    
    def reset(self) -> None:
        """Reset state machine to empty state."""
        with self._lock:
            self._accounts.clear()
            self._processed_step_ids.clear()
            self._last_applied_sequence = 0
        logger.info("StateMachine reset")
    
    def __str__(self) -> str:
        with self._lock:
            accounts = ", ".join(
                f"{a.account_id}=${a.balance_dollars:.2f}"
                for a in self._accounts.values()
            )
            return f"StateMachine(partition={self.partition_id}, accounts=[{accounts}])"

