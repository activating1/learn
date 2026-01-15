"""
Digital Wallet TCC Models
=========================

Based on "System Design Interview Vol. 2" - Chapter 12: Digital Wallet

This module defines all domain models for the TCC (Try-Confirm-Cancel) 
distributed transaction pattern implementation.

For detailed concept explanations, see:
- concept_tcc.md: TCC pattern deep-dive
- concept_saga.md: Saga pattern and comparison with TCC  
- concept_phase_status.md: Why Phase Status Table is needed
"""

from enum import Enum
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional
import time
import uuid


# ============================================================================
# ENUMS - Transaction & Reservation States
# ============================================================================

class TxnStatus(Enum):
    """
    Distributed transaction status tracked by the TCC Coordinator.
    
    State Machine:
        INITIATED -> TRYING -> TRIED -> CONFIRMING -> CONFIRMED
                           |-> CANCELLING -> CANCELLED
                                          |-> FAILED (if cancel fails repeatedly)
    """
    INITIATED = "INITIATED"      # Transaction created, not yet started
    TRYING = "TRYING"            # TRY phase in progress
    TRIED = "TRIED"              # All participants have reserved successfully
    CONFIRMING = "CONFIRMING"    # CONFIRM phase in progress
    CONFIRMED = "CONFIRMED"      # All participants confirmed
    CANCELLING = "CANCELLING"    # CANCEL phase in progress (rollback)
    CANCELLED = "CANCELLED"      # All participants cancelled/rolled back
    FAILED = "FAILED"            # Unrecoverable failure


class ParticipantStatus(Enum):
    """
    Per-participant phase status in the Phase Status Table.
    
    Each participant (wallet partition) independently tracks its state.
    """
    PENDING = "PENDING"          # Not yet attempted
    TRYING = "TRYING"            # TRY in progress
    TRIED = "TRIED"              # TRY succeeded, reservation held
    TRY_FAILED = "TRY_FAILED"    # TRY failed (e.g., insufficient funds)
    CONFIRMING = "CONFIRMING"    # CONFIRM in progress
    CONFIRMED = "CONFIRMED"      # CONFIRM succeeded
    CANCELLING = "CANCELLING"    # CANCEL in progress
    CANCELLED = "CANCELLED"      # CANCEL succeeded
    FAILED = "FAILED"            # Unrecoverable failure


class ParticipantRole(Enum):
    """Role of a participant in a transfer transaction."""
    DEBIT = "DEBIT"    # Source wallet - money leaves
    CREDIT = "CREDIT"  # Target wallet - money arrives


class ReservationStatus(Enum):
    """
    Reservation status held by each Wallet Partition.
    
    Reservations are the "tentative" state during TRY phase.
    """
    RESERVED = "RESERVED"      # Funds frozen (debit) or credit pending
    CONFIRMED = "CONFIRMED"    # Reservation finalized
    CANCELLED = "CANCELLED"    # Reservation rolled back
    EXPIRED = "EXPIRED"        # TTL exceeded, auto-cancelled


# ============================================================================
# WALLET PARTITION MODELS
# ============================================================================

@dataclass
class Wallet:
    """
    Individual wallet/account within a partition.
    
    Balance Management:
    -----------------
    - available_balance: Funds that can be spent/transferred
    - frozen_balance: Funds reserved by in-flight transactions (TRY phase)
    
    Why Two Balances?
    -----------------
    The separation enables concurrent transactions without double-spending.
    
    Example:
        Wallet A has $100 available
        
        Transaction 1: Transfer $60 to B (TRY phase)
          -> A.available = $40, A.frozen = $60
        
        Transaction 2: Transfer $30 to C (TRY phase)  
          -> A.available = $10, A.frozen = $90
          
        Both can proceed independently. If Txn 1 confirms:
          -> A.frozen = $30 (release the $60)
          
        If Txn 2 cancels:
          -> A.available = $40, A.frozen = $60 (restore the $30)
    
    Without frozen balance, you'd need to lock the entire wallet during
    TRY phase, blocking all other transactions.
    """
    wallet_id: str
    available_balance: Decimal
    frozen_balance: Decimal = field(default_factory=lambda: Decimal("0"))
    currency: str = "USD"
    version: int = 0  # Optimistic locking for concurrent updates
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    
    @property
    def total_balance(self) -> Decimal:
        """Total balance including frozen funds."""
        return self.available_balance + self.frozen_balance
    
    def __repr__(self):
        return (f"Wallet({self.wallet_id}, available={self.available_balance}, "
                f"frozen={self.frozen_balance}, currency={self.currency})")


@dataclass
class Reservation:
    """
    Reservation record held by a Wallet Partition.
    
    Why reservation_id instead of just txn_id?
    ------------------------------------------
    A single distributed transaction (txn_id) creates MULTIPLE reservations:
      - One in the debit partition (freeze funds)
      - One in the credit partition (pending credit)
    
    If we keyed by txn_id alone, the credit reservation would OVERWRITE
    the debit reservation in a shared data structure. The reservation_id
    ensures each reservation is independently identifiable.
    
    TTL (expires_at):
    -----------------
    Reservations must have a time-to-live to prevent funds being locked
    forever if the coordinator crashes and never sends CONFIRM/CANCEL.
    
    Background job periodically checks:
        if reservation.status == RESERVED and now > reservation.expires_at:
            cancel_reservation()  # Return frozen funds to available
    
    Attributes:
        reservation_id: Unique ID for THIS specific reservation
        txn_id: Parent distributed transaction ID
        wallet_id: The wallet this reservation affects
        amount: Amount reserved
        is_debit: True = debit hold (freeze), False = credit pending
        status: Current state of the reservation
        expires_at: TTL - auto-cancel if not confirmed before this time
    """
    reservation_id: str
    txn_id: str
    wallet_id: str
    amount: Decimal
    is_debit: bool
    status: ReservationStatus = ReservationStatus.RESERVED
    expires_at: float = field(default_factory=lambda: time.time() + 30)
    created_at: float = field(default_factory=time.time)
    confirmed_at: Optional[float] = None
    cancelled_at: Optional[float] = None
    
    def is_expired(self) -> bool:
        return time.time() > self.expires_at and self.status == ReservationStatus.RESERVED
    
    def __repr__(self):
        return (f"Reservation({self.reservation_id[:8]}..., txn={self.txn_id[:8]}..., "
                f"wallet={self.wallet_id}, amount={self.amount}, "
                f"is_debit={self.is_debit}, status={self.status.value})")


# ============================================================================
# COORDINATOR MODELS
# ============================================================================

@dataclass
class TransferTxn:
    """
    Distributed transfer transaction tracked by the TCC Coordinator.
    
    From HLD API Design:
    - from_account: The debit account
    - to_account: The credit account  
    - amount: The amount of money (string for precision)
    - currency: The currency type (ISO 4217)
    - transaction_id: ID used for deduplication (idempotency_key)
    
    idempotency_key vs txn_id:
    --------------------------
    - idempotency_key: Client-provided, used for deduplication
      "If client sends same idempotency_key twice, return existing transaction"
    
    - txn_id: System-generated, used internally
      "Unique identifier for this transaction in our system"
    
    Why both? Client might retry with same idempotency_key but we need
    a stable internal ID that doesn't depend on client behavior.
    """
    txn_id: str
    idempotency_key: str  # Client-provided for deduplication
    from_wallet: str
    to_wallet: str
    amount: Decimal
    currency: str
    status: TxnStatus = TxnStatus.INITIATED
    retry_count: int = 0
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    
    @classmethod
    def create(
        cls,
        from_wallet: str,
        to_wallet: str,
        amount: Decimal,
        currency: str = "USD",
        idempotency_key: Optional[str] = None
    ) -> "TransferTxn":
        """Factory method to create a new transfer transaction."""
        return cls(
            txn_id=str(uuid.uuid4()),
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            from_wallet=from_wallet,
            to_wallet=to_wallet,
            amount=amount,
            currency=currency,
        )
    
    def __repr__(self):
        return (f"TransferTxn(id={self.txn_id[:8]}..., {self.from_wallet}->{self.to_wallet}, "
                f"amount={self.amount} {self.currency}, status={self.status.value})")


@dataclass
class ParticipantPhase:
    """
    Phase Status Table Entry - tracks each participant's state.
    
    ============================================================================
    WHY THIS EXISTS (Production Justification)
    ============================================================================
    
    You asked: "Can't we just query partitions for reservation status?"
    
    Yes, for simple cases. But this model exists for:
    
    1. PARTITION UNAVAILABILITY
       -------------------------
       Scenario: Coordinator crashed after TRY(A) but before TRY(B).
       Recovery runs. Partition B is down for maintenance.
       
       Without ParticipantPhase:
         - Query A → RESERVED
         - Query B → TIMEOUT
         - What now? We don't know if B was ever called.
       
       With ParticipantPhase:
         - A.status = TRIED
         - B.status = PENDING (never attempted)
         - Decision: CANCEL A, don't wait for B
       
    2. AVOIDING N QUERIES ON EVERY RECOVERY CHECK
       -------------------------------------------
       If you have 10,000 pending transactions and run recovery every 30s,
       without local state you'd make 20,000+ partition queries per minute.
       
       With ParticipantPhase, it's a single local DB read per transaction.
       
    3. HETEROGENEOUS PARTICIPANTS
       ---------------------------
       Not all participants are wallet partitions:
         - Participant A: WalletPartition (has .get_reservation())
         - Participant B: PaymentGateway (has .check_status())
         - Participant C: InventoryService (has .check_hold())
       
       ParticipantPhase normalizes all of these into:
         {participant_id, status, reservation_id/external_ref}
       
       Recovery logic doesn't need to know each participant's API.
       
    4. RECORDING THE DECISION
       -----------------------
       The forward/backward decision happens ONCE at the end of TRY phase:
         - All TRYs succeeded → overall_status = TRIED → will CONFIRM
         - Any TRY failed → overall_status = CANCELLING → will CANCEL
       
       Without this, recovery would need to re-query ALL participants to
       re-derive the decision every time.
       
    5. AUDIT TRAIL
       -----------
       Financial compliance requires knowing:
         - Exactly when each participant was tried/confirmed/cancelled
         - How many retries occurred
         - What errors were encountered
       
       This model captures that history at the coordinator level.
    
    ============================================================================
    
    Attributes:
        participant_id: Wallet ID being affected
        txn_id: Parent transaction
        role: DEBIT or CREDIT
        partition_id: Which partition handles this wallet
        reservation_id: Reference to the reservation (for confirm/cancel calls)
        status: Current phase status
        tried_at/confirmed_at/cancelled_at: Timestamps for audit
        retry_count: How many times we've retried this participant
        last_error: Most recent error message
    """
    participant_id: str       # Wallet ID being affected
    txn_id: str
    role: ParticipantRole     # DEBIT or CREDIT
    partition_id: str         # Which partition handles this wallet
    reservation_id: Optional[str] = None
    status: ParticipantStatus = ParticipantStatus.PENDING
    tried_at: Optional[float] = None
    confirmed_at: Optional[float] = None
    cancelled_at: Optional[float] = None
    retry_count: int = 0
    last_error: Optional[str] = None
    
    def __repr__(self):
        return (f"ParticipantPhase({self.participant_id}, role={self.role.value}, "
                f"status={self.status.value}, res={self.reservation_id[:8] if self.reservation_id else 'None'}...)")


@dataclass
class PhaseStatusRecord:
    """
    Complete Phase Status Table for a single distributed transaction.
    
    Contains the overall transaction status and all participant phases.
    This is the source of truth for recovery operations.
    
    ============================================================================
    RECOVERY DECISION MATRIX
    ============================================================================
    
    overall_status    |  Action
    ------------------|----------------------------------------------------------
    INITIATED         |  Transaction never started, clean up
    TRYING            |  Crashed during TRY, check participants and decide
    TRIED             |  All TRYs succeeded, proceed to CONFIRM
    CONFIRMING        |  Crashed during CONFIRM, retry CONFIRM for non-confirmed
    CONFIRMED         |  Complete, no action needed
    CANCELLING        |  Crashed during CANCEL, retry CANCEL for non-cancelled
    CANCELLED         |  Complete, no action needed
    FAILED            |  Manual intervention required
    
    ============================================================================
    WHY overall_status + per-participant status?
    ============================================================================
    
    The overall_status records THE DECISION:
      - TRIED means "we decided to go forward with CONFIRM"
      - CANCELLING means "we decided to roll back"
    
    The per-participant status tracks EXECUTION of that decision:
      - Some participants may be CONFIRMED while others are still CONFIRMING
    
    Recovery uses both:
      1. Check overall_status to know the decision (CONFIRM or CANCEL)
      2. Check participant status to know who still needs the action
    
    ============================================================================
    """
    txn_id: str
    participants: dict  # participant_id -> ParticipantPhase
    overall_status: TxnStatus = TxnStatus.INITIATED
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    
    def all_tried(self) -> bool:
        return all(p.status == ParticipantStatus.TRIED for p in self.participants.values())
    
    def all_confirmed(self) -> bool:
        return all(p.status == ParticipantStatus.CONFIRMED for p in self.participants.values())
    
    def any_try_failed(self) -> bool:
        return any(p.status == ParticipantStatus.TRY_FAILED for p in self.participants.values())
    
    def needs_confirm_recovery(self) -> bool:
        """True if we're in a state where confirm should be retried."""
        return self.overall_status in (TxnStatus.TRIED, TxnStatus.CONFIRMING)
    
    def needs_cancel_recovery(self) -> bool:
        """True if we're in a state where cancel should be retried."""
        return self.overall_status == TxnStatus.CANCELLING
    
    def __repr__(self):
        return f"PhaseStatusRecord(txn={self.txn_id[:8]}..., status={self.overall_status.value})"


# ============================================================================
# LEDGER MODELS
# ============================================================================

@dataclass
class LedgerEntry:
    """
    Immutable ledger entry for audit trail.
    
    From HLD: "Support reproducibility, meaning we could always reconstruct 
    historical balance by replaying the data from the very beginning."
    
    Why Ledger is Separate from Wallet State
    -----------------------------------------
    Wallet balance is MUTABLE state (updated on every transaction).
    Ledger is IMMUTABLE history (append-only, never modified).
    
    If wallet state gets corrupted, you can reconstruct it:
        balance = initial_balance
        for entry in ledger.get_entries(wallet_id):
            if entry.from_wallet == wallet_id:
                balance -= entry.amount
            if entry.to_wallet == wallet_id:
                balance += entry.amount
    
    When to Write to Ledger
    -----------------------
    ONLY after all participants have CONFIRMED.
    
    If you write to ledger before confirm and then confirm fails,
    you'd have a ledger entry for a transaction that didn't complete.
    
    Ledger = source of truth for what ACTUALLY happened.
    """
    entry_id: str
    txn_id: str
    from_wallet: str
    to_wallet: str
    amount: Decimal
    currency: str
    created_at: float = field(default_factory=time.time)
    
    @classmethod
    def from_txn(cls, txn: TransferTxn) -> "LedgerEntry":
        return cls(
            entry_id=str(uuid.uuid4()),
            txn_id=txn.txn_id,
            from_wallet=txn.from_wallet,
            to_wallet=txn.to_wallet,
            amount=txn.amount,
            currency=txn.currency,
        )
    
    def __repr__(self):
        return (f"LedgerEntry({self.entry_id[:8]}..., {self.from_wallet}->{self.to_wallet}, "
                f"{self.amount} {self.currency})")
