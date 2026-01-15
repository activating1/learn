"""
TCC Orchestrator (Coordinator)
==============================

Based on "System Design Interview Vol. 2" - Chapter 12: Digital Wallet

The TCC Coordinator manages the distributed transaction lifecycle:
1. TRY: Ask all participants to reserve resources
2. CONFIRM: If all TRY succeed, confirm all reservations
3. CANCEL: If any TRY fails, cancel all reservations

From HLD: "The Saga coordinator coordinates the execution... creates a 
record in the phase status table to trace the status of a transaction."

Key Responsibilities:
- Coordinate TRY/CONFIRM/CANCEL across partitions
- Maintain Phase Status Table for recovery
- Handle failures and retries
- Ensure eventual consistency
"""

import time
from typing import Optional
from decimal import Decimal
import threading

from models import (
    TransferTxn,
    TxnStatus,
    ParticipantPhase,
    ParticipantStatus,
    ParticipantRole,
    PhaseStatusRecord,
)
from partition_locator import PartitionLocator
from ledger_service import LedgerService


class TCCCoordinator:
    """
    TCC (Try-Confirm-Cancel) Coordinator for distributed wallet transfers.
    
    From HLD: "Once synchronous execution is adopted for every event sourcing 
    node group, we can reuse the distributed transaction solution, TC/C or Saga."
    
    Components:
    - partition_locator: Routes to correct wallet partition
    - ledger: Records confirmed transactions for audit
    - phase_status_db: Tracks per-participant states (THE CRITICAL PIECE!)
    - idempotency_index: Prevents duplicate transaction processing
    """
    
    def __init__(self, partition_locator: PartitionLocator, ledger: LedgerService):
        self.partition_locator = partition_locator
        self.ledger = ledger
        
        # Phase Status Table - critical for recovery
        self.phase_status_db: dict[str, PhaseStatusRecord] = {}
        
        # Idempotency index: client idempotency_key -> txn_id
        self.idempotency_index: dict[str, str] = {}
        
        # Transaction storage
        self.txn_db: dict[str, TransferTxn] = {}
        
        self._lock = threading.RLock()
    
    # =========================================================================
    # MAIN ENTRY POINT
    # =========================================================================
    
    def execute_transfer(self, txn: TransferTxn) -> TransferTxn:
        """
        Execute a distributed transfer transaction using TCC pattern.
        
        Flow:
        1. Initialize phase status record
        2. TRY phase: Reserve on both partitions
        3. If TRY fails: CANCEL phase
        4. If TRY succeeds: CONFIRM phase
        5. Post to ledger on success
        
        Returns the transaction with updated status.
        """
        print(f"\n{'='*60}")
        print(f"[Coordinator] EXECUTE_TRANSFER txn={txn.txn_id[:8]}...")
        print(f"[Coordinator] {txn.from_wallet} -> {txn.to_wallet}: {txn.amount} {txn.currency}")
        print(f"{'='*60}")
        
        with self._lock:
            # Idempotency check
            if txn.idempotency_key in self.idempotency_index:
                existing_txn_id = self.idempotency_index[txn.idempotency_key]
                existing_txn = self.txn_db.get(existing_txn_id)
                if existing_txn:
                    print(f"[Coordinator] Idempotent: returning existing txn {existing_txn_id[:8]}...")
                    return existing_txn
            
            # Store transaction
            self.txn_db[txn.txn_id] = txn
            self.idempotency_index[txn.idempotency_key] = txn.txn_id
        
        # Get partitions for both wallets
        debit_partition = self.partition_locator.get_partition(txn.from_wallet)
        credit_partition = self.partition_locator.get_partition(txn.to_wallet)
        
        # Initialize Phase Status Record
        phase_record = self._init_phase_status(txn, debit_partition, credit_partition)
        
        try:
            # === TRY PHASE ===
            txn.status = TxnStatus.TRYING
            phase_record.overall_status = TxnStatus.TRYING
            self._update_phase_status(phase_record)
            
            try_success = self._execute_try_phase(txn, phase_record, debit_partition, credit_partition)
            
            if not try_success:
                # === CANCEL PHASE (rollback) ===
                txn.status = TxnStatus.CANCELLING
                phase_record.overall_status = TxnStatus.CANCELLING
                self._update_phase_status(phase_record)
                
                self._execute_cancel_phase(txn, phase_record)
                
                txn.status = TxnStatus.CANCELLED
                phase_record.overall_status = TxnStatus.CANCELLED
                self._update_phase_status(phase_record)
                
                print(f"[Coordinator] Transaction CANCELLED")
                return txn
            
            # TRY succeeded
            txn.status = TxnStatus.TRIED
            phase_record.overall_status = TxnStatus.TRIED
            self._update_phase_status(phase_record)
            
            # === CONFIRM PHASE ===
            txn.status = TxnStatus.CONFIRMING
            phase_record.overall_status = TxnStatus.CONFIRMING
            self._update_phase_status(phase_record)
            
            self._execute_confirm_phase(txn, phase_record)
            
            # Post to ledger
            self.ledger.post_transfer(txn)
            
            txn.status = TxnStatus.CONFIRMED
            phase_record.overall_status = TxnStatus.CONFIRMED
            self._update_phase_status(phase_record)
            
            print(f"[Coordinator] Transaction CONFIRMED")
            return txn
            
        except Exception as e:
            txn.retry_count += 1
            txn.error = str(e)
            print(f"[Coordinator] ERROR: {e}")
            
            # Don't change status - recovery job will handle
            return txn
    
    # =========================================================================
    # PHASE IMPLEMENTATIONS
    # =========================================================================
    
    def _init_phase_status(self, txn: TransferTxn, debit_partition, credit_partition) -> PhaseStatusRecord:
        """Initialize the Phase Status Record for this transaction."""
        phase_record = PhaseStatusRecord(
            txn_id=txn.txn_id,
            participants={
                txn.from_wallet: ParticipantPhase(
                    participant_id=txn.from_wallet,
                    txn_id=txn.txn_id,
                    role=ParticipantRole.DEBIT,
                    partition_id=debit_partition.partition_id,
                ),
                txn.to_wallet: ParticipantPhase(
                    participant_id=txn.to_wallet,
                    txn_id=txn.txn_id,
                    role=ParticipantRole.CREDIT,
                    partition_id=credit_partition.partition_id,
                ),
            }
        )
        
        with self._lock:
            self.phase_status_db[txn.txn_id] = phase_record
        
        print(f"[Coordinator] Initialized phase status for txn={txn.txn_id[:8]}...")
        return phase_record
    
    def _update_phase_status(self, phase_record: PhaseStatusRecord):
        """Persist phase status update (would be DB write in production)."""
        phase_record.updated_at = time.time()
        with self._lock:
            self.phase_status_db[phase_record.txn_id] = phase_record
    
    def _execute_try_phase(
        self, 
        txn: TransferTxn, 
        phase_record: PhaseStatusRecord,
        debit_partition,
        credit_partition
    ) -> bool:
        """
        Execute TRY phase for all participants.
        
        Returns True if all TRY operations succeed, False otherwise.
        """
        print(f"\n[Coordinator] === TRY PHASE ===")
        
        debit_phase = phase_record.participants[txn.from_wallet]
        credit_phase = phase_record.participants[txn.to_wallet]
        
        # TRY debit
        debit_phase.status = ParticipantStatus.TRYING
        try:
            debit_res_id = debit_partition.try_debit(txn.txn_id, txn.from_wallet, txn.amount)
            if debit_res_id:
                debit_phase.reservation_id = debit_res_id
                debit_phase.status = ParticipantStatus.TRIED
                debit_phase.tried_at = time.time()
            else:
                debit_phase.status = ParticipantStatus.TRY_FAILED
                print(f"[Coordinator] Debit TRY failed for {txn.from_wallet}")
                return False
        except Exception as e:
            debit_phase.status = ParticipantStatus.TRY_FAILED
            debit_phase.last_error = str(e)
            print(f"[Coordinator] Debit TRY error: {e}")
            return False
        
        # TRY credit
        credit_phase.status = ParticipantStatus.TRYING
        try:
            credit_res_id = credit_partition.try_credit(txn.txn_id, txn.to_wallet, txn.amount)
            if credit_res_id:
                credit_phase.reservation_id = credit_res_id
                credit_phase.status = ParticipantStatus.TRIED
                credit_phase.tried_at = time.time()
            else:
                credit_phase.status = ParticipantStatus.TRY_FAILED
                print(f"[Coordinator] Credit TRY failed for {txn.to_wallet}")
                return False
        except Exception as e:
            credit_phase.status = ParticipantStatus.TRY_FAILED
            credit_phase.last_error = str(e)
            print(f"[Coordinator] Credit TRY error: {e}")
            return False
        
        print(f"[Coordinator] TRY phase complete - all participants reserved")
        return True
    
    def _execute_confirm_phase(self, txn: TransferTxn, phase_record: PhaseStatusRecord):
        """Execute CONFIRM phase for all participants."""
        print(f"\n[Coordinator] === CONFIRM PHASE ===")
        
        for participant_id, phase in phase_record.participants.items():
            # Confirm if TRIED or CONFIRMING (retry case)
            if phase.status in (ParticipantStatus.TRIED, ParticipantStatus.CONFIRMING) and phase.reservation_id:
                phase.status = ParticipantStatus.CONFIRMING
                
                partition = self.partition_locator.get_partition(participant_id)
                
                try:
                    success = partition.confirm(phase.reservation_id)
                    if success:
                        phase.status = ParticipantStatus.CONFIRMED
                        phase.confirmed_at = time.time()
                    else:
                        phase.status = ParticipantStatus.FAILED
                        phase.last_error = "Confirm returned False"
                except Exception as e:
                    phase.last_error = str(e)
                    # Don't change status - retry later
                    raise
    
    def _execute_cancel_phase(self, txn: TransferTxn, phase_record: PhaseStatusRecord):
        """Execute CANCEL phase for all participants that have reservations."""
        print(f"\n[Coordinator] === CANCEL PHASE ===")
        
        for participant_id, phase in phase_record.participants.items():
            # Only cancel if we have a reservation
            if phase.reservation_id and phase.status in (
                ParticipantStatus.TRIED, 
                ParticipantStatus.TRYING,
                ParticipantStatus.TRY_FAILED
            ):
                phase.status = ParticipantStatus.CANCELLING
                
                partition = self.partition_locator.get_partition(participant_id)
                
                try:
                    success = partition.cancel(phase.reservation_id)
                    if success:
                        phase.status = ParticipantStatus.CANCELLED
                        phase.cancelled_at = time.time()
                    else:
                        phase.last_error = "Cancel returned False"
                except Exception as e:
                    phase.last_error = str(e)
                    phase.retry_count += 1
            elif phase.status == ParticipantStatus.PENDING:
                # Never tried, just mark as cancelled
                phase.status = ParticipantStatus.CANCELLED
    
    # =========================================================================
    # RECOVERY
    # =========================================================================
    
    def run_recovery(self, max_age_seconds: int = 300):
        """
        Recovery job for in-flight transactions.
        
        From HLD: The coordinator must be able to recover and complete
        transactions after a crash. The Phase Status Table enables this.
        
        Recovery Strategy:
        - TRYING/TRIED/CONFIRMING -> Retry CONFIRM (forward recovery)
        - CANCELLING -> Retry CANCEL (backward recovery)
        """
        print(f"\n{'='*60}")
        print(f"[Coordinator] RECOVERY JOB")
        print(f"{'='*60}")
        
        now = time.time()
        
        with self._lock:
            records_to_recover = [
                (txn_id, record) 
                for txn_id, record in self.phase_status_db.items()
                if now - record.created_at < max_age_seconds
                and record.overall_status not in (TxnStatus.CONFIRMED, TxnStatus.CANCELLED, TxnStatus.FAILED)
            ]
        
        for txn_id, phase_record in records_to_recover:
            txn = self.txn_db.get(txn_id)
            if not txn:
                continue
            
            print(f"\n[Recovery] Processing txn={txn_id[:8]}... status={phase_record.overall_status.value}")
            
            try:
                if phase_record.needs_confirm_recovery():
                    print(f"[Recovery] Retrying CONFIRM phase")
                    phase_record.overall_status = TxnStatus.CONFIRMING
                    self._execute_confirm_phase(txn, phase_record)
                    
                    if phase_record.all_confirmed():
                        self.ledger.post_transfer(txn)
                        txn.status = TxnStatus.CONFIRMED
                        phase_record.overall_status = TxnStatus.CONFIRMED
                        print(f"[Recovery] Transaction recovered and CONFIRMED")
                    
                elif phase_record.needs_cancel_recovery():
                    print(f"[Recovery] Retrying CANCEL phase")
                    self._execute_cancel_phase(txn, phase_record)
                    
                    all_cancelled = all(
                        p.status == ParticipantStatus.CANCELLED 
                        for p in phase_record.participants.values()
                    )
                    if all_cancelled:
                        txn.status = TxnStatus.CANCELLED
                        phase_record.overall_status = TxnStatus.CANCELLED
                        print(f"[Recovery] Transaction recovered and CANCELLED")
                        
            except Exception as e:
                txn.retry_count += 1
                txn.error = str(e)
                print(f"[Recovery] Error: {e}")
            
            self._update_phase_status(phase_record)
    
    # =========================================================================
    # UTILITIES
    # =========================================================================
    
    def get_transaction(self, txn_id: str) -> Optional[TransferTxn]:
        """Get a transaction by ID."""
        return self.txn_db.get(txn_id)
    
    def get_phase_status(self, txn_id: str) -> Optional[PhaseStatusRecord]:
        """Get phase status for a transaction."""
        return self.phase_status_db.get(txn_id)
    
    def get_pending_transactions(self) -> list[TransferTxn]:
        """Get all transactions not yet completed."""
        return [
            txn for txn in self.txn_db.values()
            if txn.status not in (TxnStatus.CONFIRMED, TxnStatus.CANCELLED, TxnStatus.FAILED)
        ]
