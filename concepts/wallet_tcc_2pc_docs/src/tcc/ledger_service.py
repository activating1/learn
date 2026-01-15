"""
Ledger Service
==============

Based on "System Design Interview Vol. 2" - Chapter 12: Digital Wallet

From HLD: "Support reproducibility, meaning we could always reconstruct 
historical balance by replaying the data from the very beginning."

The ledger provides:
- Immutable audit trail of all confirmed transfers
- Ability to replay and reconstruct balances
- Reconciliation capability against external systems
"""

import time
from typing import Optional
from decimal import Decimal
import threading

from models import LedgerEntry, TransferTxn


class LedgerService:
    """
    Append-only ledger for financial audit trail.
    
    Key Properties:
    - Immutable entries (never modified or deleted)
    - Idempotent posting (same txn_id won't create duplicates)
    - Sequential ordering for reproducibility
    
    In production, this would be:
    - Event-sourced storage
    - Replicated across multiple nodes
    - Integrated with external reconciliation systems
    """
    
    def __init__(self):
        self.entries: list[LedgerEntry] = []
        self.txn_index: set[str] = set()  # For idempotency
        self._lock = threading.RLock()
        
        # Failure simulation
        self.fail_post = False
    
    def post_transfer(self, txn: TransferTxn) -> bool:
        """
        Post a confirmed transfer to the ledger.
        
        Idempotent: Will not create duplicate entries for same txn_id.
        Should only be called after all TCC participants have confirmed.
        """
        print(f"[Ledger] POST txn={txn.txn_id[:8]}... "
              f"{txn.from_wallet}->{txn.to_wallet} {txn.amount} {txn.currency}")
        
        if self.fail_post:
            raise Exception("[Ledger] Simulated post failure")
        
        with self._lock:
            # Idempotency check
            if txn.txn_id in self.txn_index:
                print(f"[Ledger] Idempotent: txn already posted")
                return True
            
            entry = LedgerEntry.from_txn(txn)
            self.entries.append(entry)
            self.txn_index.add(txn.txn_id)
            
            print(f"[Ledger] Posted entry {entry.entry_id[:8]}...")
            return True
    
    def get_entries(self, wallet_id: Optional[str] = None) -> list[LedgerEntry]:
        """
        Get ledger entries, optionally filtered by wallet.
        
        This enables balance reconstruction by replaying entries.
        """
        with self._lock:
            if wallet_id is None:
                return list(self.entries)
            
            return [
                e for e in self.entries 
                if e.from_wallet == wallet_id or e.to_wallet == wallet_id
            ]
    
    def reconstruct_balance(self, wallet_id: str, initial_balance: Decimal = Decimal("0")) -> Decimal:
        """
        Reconstruct wallet balance by replaying all ledger entries.
        
        From HLD: "We would like to design a system with reproducibility, 
        meaning we could always reconstruct historical balance by replaying 
        the data from the very beginning."
        """
        balance = initial_balance
        
        with self._lock:
            for entry in self.entries:
                if entry.from_wallet == wallet_id:
                    balance -= entry.amount
                if entry.to_wallet == wallet_id:
                    balance += entry.amount
        
        return balance
    
    def get_entry_count(self) -> int:
        """Get total number of ledger entries."""
        return len(self.entries)
    
    def format_entries(self) -> str:
        """Format entries for display."""
        if not self.entries:
            return "  (no entries)"
        
        lines = []
        for e in self.entries:
            lines.append(f"  {e.entry_id[:8]}... | {e.from_wallet} -> {e.to_wallet} | "
                        f"{e.amount} {e.currency}")
        return "\n".join(lines)
