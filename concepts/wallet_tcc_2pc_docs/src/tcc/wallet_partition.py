"""
Wallet Partition Service
========================

Based on "System Design Interview Vol. 2" - Chapter 12: Digital Wallet

Each WalletPartition is responsible for a subset of wallets (sharding).
In a real system, wallets are distributed across partitions using 
consistent hashing: partition = hash(wallet_id) % num_partitions

Key TCC responsibilities:
- TRY: Reserve funds (debit) or record pending credit
- CONFIRM: Finalize the reservation
- CANCEL: Roll back the reservation
"""

import time
import uuid
from decimal import Decimal
from typing import Optional
import threading

from models import (
    Wallet, 
    Reservation, 
    ReservationStatus,
)


class WalletPartition:
    """
    A single partition/shard of the wallet service.
    
    In production, each partition would be:
    - A separate database instance
    - Running on different nodes
    - Potentially replicated for high availability (Raft consensus per HLD)
    
    Attributes:
        partition_id: Unique identifier for this partition
        wallets: In-memory wallet storage (would be DB in production)
        reservations: Active reservations by reservation_id
        txn_reservation_index: (txn_id, wallet_id) -> reservation_id mapping
    """
    
    def __init__(self, partition_id: str):
        self.partition_id = partition_id
        self.wallets: dict[str, Wallet] = {}
        self.reservations: dict[str, Reservation] = {}
        # Index for idempotency: (txn_id:wallet_id) -> reservation_id
        self.txn_reservation_index: dict[str, str] = {}
        self._lock = threading.RLock()  # Thread safety
        
        # Failure simulation flags (for testing)
        self.fail_try = False
        self.fail_confirm = False
        self.fail_cancel = False
    
    def create_wallet(self, wallet_id: str, initial_balance: Decimal, currency: str = "USD") -> Wallet:
        """Create a new wallet in this partition."""
        with self._lock:
            wallet = Wallet(
                wallet_id=wallet_id,
                available_balance=initial_balance,
                currency=currency,
            )
            self.wallets[wallet_id] = wallet
            print(f"[Partition-{self.partition_id}] Created wallet {wallet_id} with balance {initial_balance}")
            return wallet
    
    def get_wallet(self, wallet_id: str) -> Optional[Wallet]:
        """Get wallet by ID."""
        return self.wallets.get(wallet_id)
    
    def _get_idempotency_key(self, txn_id: str, wallet_id: str) -> str:
        """Generate idempotency key for (txn_id, wallet_id) pair."""
        return f"{txn_id}:{wallet_id}"
    
    # =========================================================================
    # TRY PHASE
    # =========================================================================
    
    def try_debit(
        self, 
        txn_id: str, 
        wallet_id: str, 
        amount: Decimal, 
        ttl_seconds: int = 30
    ) -> Optional[str]:
        """
        TRY phase for debit operation.
        
        Freezes funds from available_balance to frozen_balance.
        Returns reservation_id on success, None on failure.
        
        Idempotent: Returns existing reservation_id if already tried.
        """
        print(f"[Partition-{self.partition_id}] TRY_DEBIT txn={txn_id[:8]}... "
              f"wallet={wallet_id} amount={amount}")
        
        if self.fail_try:
            raise Exception(f"[Partition-{self.partition_id}] Simulated TRY failure")
        
        with self._lock:
            # Idempotency check
            idem_key = self._get_idempotency_key(txn_id, wallet_id)
            if idem_key in self.txn_reservation_index:
                existing_res_id = self.txn_reservation_index[idem_key]
                existing_res = self.reservations.get(existing_res_id)
                if existing_res and existing_res.status == ReservationStatus.RESERVED:
                    print(f"[Partition-{self.partition_id}] TRY_DEBIT idempotent hit, "
                          f"returning existing reservation")
                    return existing_res_id
            
            # Validate wallet exists
            wallet = self.wallets.get(wallet_id)
            if not wallet:
                print(f"[Partition-{self.partition_id}] TRY_DEBIT failed: wallet not found")
                return None
            
            # Check sufficient funds
            if wallet.available_balance < amount:
                print(f"[Partition-{self.partition_id}] TRY_DEBIT failed: insufficient funds "
                      f"(available={wallet.available_balance}, requested={amount})")
                return None
            
            # Freeze funds: move from available to frozen
            wallet.available_balance -= amount
            wallet.frozen_balance += amount
            wallet.version += 1
            wallet.updated_at = time.time()
            
            # Create reservation
            reservation_id = str(uuid.uuid4())
            reservation = Reservation(
                reservation_id=reservation_id,
                txn_id=txn_id,
                wallet_id=wallet_id,
                amount=amount,
                is_debit=True,
                expires_at=time.time() + ttl_seconds,
            )
            
            self.reservations[reservation_id] = reservation
            self.txn_reservation_index[idem_key] = reservation_id
            
            print(f"[Partition-{self.partition_id}] TRY_DEBIT success, "
                  f"reservation={reservation_id[:8]}... frozen={wallet.frozen_balance}")
            return reservation_id
    
    def try_credit(
        self, 
        txn_id: str, 
        wallet_id: str, 
        amount: Decimal,
        ttl_seconds: int = 30
    ) -> Optional[str]:
        """
        TRY phase for credit operation.
        
        Records intent to credit - no balance change yet.
        The actual credit happens on CONFIRM.
        
        Returns reservation_id on success.
        Idempotent: Returns existing reservation_id if already tried.
        """
        print(f"[Partition-{self.partition_id}] TRY_CREDIT txn={txn_id[:8]}... "
              f"wallet={wallet_id} amount={amount}")
        
        if self.fail_try:
            raise Exception(f"[Partition-{self.partition_id}] Simulated TRY failure")
        
        with self._lock:
            # Idempotency check
            idem_key = self._get_idempotency_key(txn_id, wallet_id)
            if idem_key in self.txn_reservation_index:
                existing_res_id = self.txn_reservation_index[idem_key]
                existing_res = self.reservations.get(existing_res_id)
                if existing_res and existing_res.status == ReservationStatus.RESERVED:
                    print(f"[Partition-{self.partition_id}] TRY_CREDIT idempotent hit")
                    return existing_res_id
            
            # Validate wallet exists (credit doesn't need balance check)
            wallet = self.wallets.get(wallet_id)
            if not wallet:
                print(f"[Partition-{self.partition_id}] TRY_CREDIT failed: wallet not found")
                return None
            
            # Create reservation (no balance change for credit TRY)
            reservation_id = str(uuid.uuid4())
            reservation = Reservation(
                reservation_id=reservation_id,
                txn_id=txn_id,
                wallet_id=wallet_id,
                amount=amount,
                is_debit=False,
                expires_at=time.time() + ttl_seconds,
            )
            
            self.reservations[reservation_id] = reservation
            self.txn_reservation_index[idem_key] = reservation_id
            
            print(f"[Partition-{self.partition_id}] TRY_CREDIT success, "
                  f"reservation={reservation_id[:8]}...")
            return reservation_id
    
    # =========================================================================
    # CONFIRM PHASE
    # =========================================================================
    
    def confirm(self, reservation_id: str) -> bool:
        """
        CONFIRM phase - finalize the reservation.
        
        For DEBIT: Release frozen funds (already deducted from available)
        For CREDIT: Add funds to available_balance
        
        Idempotent: Returns True if already confirmed or reservation doesn't exist.
        """
        print(f"[Partition-{self.partition_id}] CONFIRM reservation={reservation_id[:8]}...")
        
        if self.fail_confirm:
            raise Exception(f"[Partition-{self.partition_id}] Simulated CONFIRM failure")
        
        with self._lock:
            reservation = self.reservations.get(reservation_id)
            
            # Idempotent: missing reservation means already confirmed/cleaned
            if not reservation:
                print(f"[Partition-{self.partition_id}] CONFIRM: no reservation found "
                      f"(idempotent OK)")
                return True
            
            # Already confirmed
            if reservation.status == ReservationStatus.CONFIRMED:
                print(f"[Partition-{self.partition_id}] CONFIRM: already confirmed (idempotent)")
                return True
            
            # Can't confirm cancelled/expired
            if reservation.status in (ReservationStatus.CANCELLED, ReservationStatus.EXPIRED):
                print(f"[Partition-{self.partition_id}] CONFIRM failed: reservation is "
                      f"{reservation.status.value}")
                return False
            
            wallet = self.wallets[reservation.wallet_id]
            
            if reservation.is_debit:
                # Debit confirm: release frozen funds (money already left available)
                wallet.frozen_balance -= reservation.amount
            else:
                # Credit confirm: add funds to available
                wallet.available_balance += reservation.amount
            
            wallet.version += 1
            wallet.updated_at = time.time()
            
            reservation.status = ReservationStatus.CONFIRMED
            reservation.confirmed_at = time.time()
            
            print(f"[Partition-{self.partition_id}] CONFIRM success, "
                  f"wallet {reservation.wallet_id} balance={wallet.available_balance}")
            return True
    
    # =========================================================================
    # CANCEL PHASE
    # =========================================================================
    
    def cancel(self, reservation_id: str) -> bool:
        """
        CANCEL phase - roll back the reservation.
        
        For DEBIT: Return frozen funds to available_balance
        For CREDIT: No-op (funds were never added)
        
        Idempotent: Returns True if already cancelled or reservation doesn't exist.
        """
        print(f"[Partition-{self.partition_id}] CANCEL reservation={reservation_id[:8]}...")
        
        if self.fail_cancel:
            raise Exception(f"[Partition-{self.partition_id}] Simulated CANCEL failure")
        
        with self._lock:
            reservation = self.reservations.get(reservation_id)
            
            # Idempotent: missing reservation
            if not reservation:
                print(f"[Partition-{self.partition_id}] CANCEL: no reservation (idempotent OK)")
                return True
            
            # Already cancelled
            if reservation.status == ReservationStatus.CANCELLED:
                print(f"[Partition-{self.partition_id}] CANCEL: already cancelled (idempotent)")
                return True
            
            # Can't cancel confirmed reservation
            if reservation.status == ReservationStatus.CONFIRMED:
                print(f"[Partition-{self.partition_id}] CANCEL failed: already confirmed")
                return False
            
            wallet = self.wallets[reservation.wallet_id]
            
            if reservation.is_debit:
                # Debit cancel: return frozen funds to available
                wallet.frozen_balance -= reservation.amount
                wallet.available_balance += reservation.amount
            # Credit cancel: no-op (funds were never added)
            
            wallet.version += 1
            wallet.updated_at = time.time()
            
            reservation.status = ReservationStatus.CANCELLED
            reservation.cancelled_at = time.time()
            
            print(f"[Partition-{self.partition_id}] CANCEL success, "
                  f"wallet {reservation.wallet_id} balance={wallet.available_balance}")
            return True
    
    # =========================================================================
    # MAINTENANCE OPERATIONS
    # =========================================================================
    
    def expire_old_reservations(self) -> list[str]:
        """
        Background job: auto-cancel expired reservations.
        
        From HLD: Reservations have a TTL. If not confirmed before expiry,
        they are automatically rolled back to prevent funds being locked forever.
        """
        expired = []
        now = time.time()
        
        with self._lock:
            for res_id, reservation in list(self.reservations.items()):
                if reservation.is_expired():
                    print(f"[Partition-{self.partition_id}] Expiring reservation {res_id[:8]}...")
                    
                    wallet = self.wallets.get(reservation.wallet_id)
                    if wallet and reservation.is_debit:
                        wallet.frozen_balance -= reservation.amount
                        wallet.available_balance += reservation.amount
                        wallet.version += 1
                        wallet.updated_at = time.time()
                    
                    reservation.status = ReservationStatus.EXPIRED
                    expired.append(res_id)
        
        if expired:
            print(f"[Partition-{self.partition_id}] Expired {len(expired)} reservations")
        return expired
    
    def get_balance_summary(self) -> dict:
        """Get summary of all wallets in this partition."""
        return {
            wallet_id: {
                "available": str(w.available_balance),
                "frozen": str(w.frozen_balance),
                "total": str(w.total_balance),
                "currency": w.currency,
            }
            for wallet_id, w in self.wallets.items()
        }

