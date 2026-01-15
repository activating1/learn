"""
Wallet Partition - Self-Contained Event Sourcing Unit

From the PDF (Architecture):
- Each partition is a Raft Group (3 nodes)
- Each partition has its own Event Log and State Machine
- Partitions handle a subset of accounts
- Cross-partition transactions coordinated by Saga

From PDF (Components):
- "Event Log (append-only, local disk)"
- "State Machine (in-memory balances)"
- "Raft consensus module"

This implementation provides:
- Local event store and state machine per partition
- Command handling with validation
- Support for saga coordination
"""

from dataclasses import dataclass
from typing import Optional, Dict, Callable, Any
import logging

from ..core.event_store import InMemoryEventStore
from ..core.state_machine import StateMachine
from ..core.command_handler import CommandHandler, CommandResult
from ..models.commands import (
    CreateAccountCommand,
    DepositCommand,
    DebitCommand,
    CreditCommand,
    CompensateDebitCommand,
)
from ..models.events import Event

logger = logging.getLogger(__name__)


@dataclass
class PartitionStats:
    """Statistics for a partition."""
    partition_id: int
    event_count: int
    account_count: int
    last_sequence: int


class WalletPartition:
    """
    A single wallet partition with its own event store and state.
    
    From PDF: "Each partition's Raft leader receives commands and 
    stores them in the command list. If valid, they are converted 
    into events."
    
    This is a simplified implementation that combines:
    - Event Store (append-only log)
    - State Machine (in-memory state)
    - Command Handler (validation + event production)
    
    In production, this would be replicated across 3 nodes using Raft.
    """
    
    def __init__(self, partition_id: int):
        self.partition_id = partition_id
        
        # Each partition has its own event store and state machine
        self.event_store = InMemoryEventStore()
        self.state_machine = StateMachine(partition_id=partition_id)
        self.command_handler = CommandHandler(self.event_store, self.state_machine)
        
        # Callbacks for saga coordination (push model)
        self._commit_callbacks: Dict[str, Callable[[str, bool, Optional[str]], None]] = {}
        
        # Register callback to notify saga on event commit
        self.event_store.register_callback(self._on_event_committed)
        
        logger.info(f"WalletPartition {partition_id} initialized")
    
    def _on_event_committed(self, event: Event) -> None:
        """
        Called when an event is committed (push model).
        
        From PDF: "The read path pushes the status back to the caller."
        """
        step_id = event.data.get("step_id") or event.metadata.get("step_id")
        if step_id and step_id in self._commit_callbacks:
            callback = self._commit_callbacks.pop(step_id)
            callback(event.event_id, True, None)
    
    # ========================================================================
    # Account Operations
    # ========================================================================
    
    def create_account(
        self,
        account_id: str,
        owner_name: str = "",
        initial_balance: int = 0,
    ) -> CommandResult:
        """
        Create a new account in this partition.
        
        Note: Caller should verify account belongs to this partition.
        """
        cmd = CreateAccountCommand(
            account_id=account_id,
            owner_name=owner_name,
            initial_balance=initial_balance,
        )
        return self.command_handler.handle(cmd)
    
    def deposit(
        self,
        account_id: str,
        amount: int,
        source: str = "deposit",
    ) -> CommandResult:
        """Deposit funds into an account."""
        cmd = DepositCommand(
            account_id=account_id,
            amount=amount,
            source=source,
        )
        return self.command_handler.handle(cmd)
    
    # ========================================================================
    # Saga Operations (Distributed Transaction Steps)
    # ========================================================================
    
    def execute_debit(
        self,
        account_id: str,
        amount: int,
        saga_id: str,
        step_id: str,
        destination_account: str,
        on_commit: Optional[Callable[[str, bool, Optional[str]], None]] = None,
    ) -> CommandResult:
        """
        Execute debit as part of a saga.
        
        From PDF: "Saga coordinator sends A:−$1 as a command to Partition 1."
        
        Args:
            account_id: Account to debit
            amount: Amount in cents
            saga_id: Saga identifier
            step_id: Step identifier (for idempotency)
            destination_account: Where money is going
            on_commit: Callback when event is committed (push model)
        
        Returns:
            CommandResult with success/failure
        """
        # Register callback for push notification
        if on_commit:
            self._commit_callbacks[step_id] = on_commit
        
        cmd = DebitCommand(
            account_id=account_id,
            amount=amount,
            saga_id=saga_id,
            step_id=step_id,
            destination_account=destination_account,
        )
        
        result = self.command_handler.handle(cmd)
        
        # If failed, remove callback and return immediately
        if not result.success:
            self._commit_callbacks.pop(step_id, None)
            if on_commit:
                on_commit("", False, result.error)
        
        return result
    
    def execute_credit(
        self,
        account_id: str,
        amount: int,
        saga_id: str,
        step_id: str,
        source_account: str,
        on_commit: Optional[Callable[[str, bool, Optional[str]], None]] = None,
    ) -> CommandResult:
        """
        Execute credit as part of a saga.
        
        From PDF: "Saga coordinator sends C:+$1 as a command to Partition 2."
        """
        if on_commit:
            self._commit_callbacks[step_id] = on_commit
        
        cmd = CreditCommand(
            account_id=account_id,
            amount=amount,
            saga_id=saga_id,
            step_id=step_id,
            source_account=source_account,
        )
        
        result = self.command_handler.handle(cmd)
        
        if not result.success:
            self._commit_callbacks.pop(step_id, None)
            if on_commit:
                on_commit("", False, result.error)
        
        return result
    
    def execute_compensate_debit(
        self,
        account_id: str,
        amount: int,
        saga_id: str,
        original_step_id: str,
        reason: str,
    ) -> CommandResult:
        """
        Execute compensation for a debit (reverse it).
        
        From PDF (Saga Compensation): "Compensating actions undo 
        previous steps if a later step fails."
        """
        cmd = CompensateDebitCommand(
            account_id=account_id,
            amount=amount,
            saga_id=saga_id,
            original_step_id=original_step_id,
            reason=reason,
        )
        return self.command_handler.handle(cmd)
    
    # ========================================================================
    # Query Operations (Read Path)
    # ========================================================================
    
    def get_balance(self, account_id: str) -> int:
        """Get current balance for an account."""
        return self.state_machine.get_balance(account_id)
    
    def get_account(self, account_id: str):
        """Get full account state."""
        return self.state_machine.get_account(account_id)
    
    def account_exists(self, account_id: str) -> bool:
        """Check if account exists in this partition."""
        return self.state_machine.account_exists(account_id)
    
    def can_debit(self, account_id: str, amount: int) -> bool:
        """Check if account can be debited."""
        return self.state_machine.can_debit(account_id, amount)
    
    def get_stats(self) -> PartitionStats:
        """Get partition statistics."""
        return PartitionStats(
            partition_id=self.partition_id,
            event_count=len(self.event_store),
            account_count=len(self.state_machine.get_all_accounts()),
            last_sequence=self.event_store.get_last_sequence(),
        )
    
    def __str__(self) -> str:
        stats = self.get_stats()
        return (
            f"Partition({self.partition_id}: "
            f"{stats.account_count} accounts, "
            f"{stats.event_count} events)"
        )

