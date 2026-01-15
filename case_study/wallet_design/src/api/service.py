"""
Wallet Service - High-Level API

This is the main entry point for the digital wallet system.
It wires together all components and provides a clean API.

From PDF (Architecture Layers):
- API Gateway → Saga Coordinator → Partitions → Event Log → State Machine

This service:
1. Initializes partitions
2. Wires up the saga orchestrator
3. Provides high-level API for transfers
"""

from dataclasses import dataclass
from typing import Dict, List, Optional
import logging

from ..distributed.partition import WalletPartition
from ..distributed.partition_locator import PartitionLocator
from ..saga.saga_store import InMemorySagaStore
from ..saga.orchestrator import SagaOrchestrator, TransferResult
from ..models.commands import TransferCommand
from ..models.state import AccountState

logger = logging.getLogger(__name__)


@dataclass
class WalletServiceConfig:
    """Configuration for the wallet service."""
    num_partitions: int = 3  # Number of partitions (in production: ~100)
    log_level: str = "INFO"


class WalletService:
    """
    High-level wallet service that coordinates all components.
    
    This is the main entry point for:
    - Creating accounts
    - Depositing funds
    - Transferring between accounts
    - Querying balances
    
    Architecture:
        WalletService
            ├── PartitionLocator (routes accounts to partitions)
            ├── SagaOrchestrator (coordinates distributed transactions)
            └── Partitions (1..N)
                    ├── EventStore (append-only log)
                    ├── StateMachine (in-memory state)
                    └── CommandHandler (validation + events)
    """
    
    def __init__(self, config: Optional[WalletServiceConfig] = None):
        self.config = config or WalletServiceConfig()
        
        # Initialize partition locator
        self.locator = PartitionLocator(num_partitions=self.config.num_partitions)
        
        # Initialize partitions
        self.partitions: Dict[int, WalletPartition] = {}
        for i in range(self.config.num_partitions):
            partition = WalletPartition(partition_id=i)
            self.partitions[i] = partition
            self.locator.register_partition(i, partition)
        
        # Initialize saga components
        self.saga_store = InMemorySagaStore()
        self.orchestrator = SagaOrchestrator(
            saga_store=self.saga_store,
            partition_locator=self.locator,
        )
        
        logger.info(
            f"WalletService initialized with {self.config.num_partitions} partitions"
        )
    
    # ========================================================================
    # Account Management
    # ========================================================================
    
    def create_account(
        self,
        account_id: str,
        owner_name: str = "",
        initial_balance: int = 0,
    ) -> bool:
        """
        Create a new wallet account.
        
        Args:
            account_id: Unique account identifier
            owner_name: Name of account owner
            initial_balance: Initial balance in cents
        
        Returns:
            True if created, False if already exists
        """
        # Find the correct partition
        partition = self.locator.get_partition_for_account(account_id)
        if not partition:
            logger.error(f"No partition found for account {account_id}")
            return False
        
        result = partition.create_account(
            account_id=account_id,
            owner_name=owner_name,
            initial_balance=initial_balance,
        )
        
        return result.success
    
    def deposit(self, account_id: str, amount: int, source: str = "deposit") -> bool:
        """
        Deposit funds into an account.
        
        Args:
            account_id: Account to deposit into
            amount: Amount in cents
            source: Source of the deposit
        
        Returns:
            True if successful
        """
        partition = self.locator.get_partition_for_account(account_id)
        if not partition:
            logger.error(f"No partition found for account {account_id}")
            return False
        
        result = partition.deposit(
            account_id=account_id,
            amount=amount,
            source=source,
        )
        
        return result.success
    
    # ========================================================================
    # Transfer Operations (Saga)
    # ========================================================================
    
    def transfer(
        self,
        from_account: str,
        to_account: str,
        amount: int,
        description: str = "",
    ) -> TransferResult:
        """
        Transfer funds between accounts.
        
        This is the main operation demonstrating:
        - Saga pattern for distributed transactions
        - Event sourcing for state changes
        - CQRS for read/write separation
        
        Args:
            from_account: Source account ID
            to_account: Destination account ID
            amount: Amount in cents
            description: Optional description
        
        Returns:
            TransferResult with status and details
        """
        command = TransferCommand(
            from_account=from_account,
            to_account=to_account,
            amount=amount,
            description=description,
        )
        
        return self.orchestrator.execute_transfer(command)
    
    # ========================================================================
    # Query Operations (Read Path)
    # ========================================================================
    
    def get_balance(self, account_id: str) -> int:
        """Get current balance for an account."""
        partition = self.locator.get_partition_for_account(account_id)
        if not partition:
            return 0
        return partition.get_balance(account_id)
    
    def get_account(self, account_id: str) -> Optional[AccountState]:
        """Get full account state."""
        partition = self.locator.get_partition_for_account(account_id)
        if not partition:
            return None
        return partition.get_account(account_id)
    
    def account_exists(self, account_id: str) -> bool:
        """Check if account exists."""
        partition = self.locator.get_partition_for_account(account_id)
        if not partition:
            return False
        return partition.account_exists(account_id)
    
    def get_all_accounts(self) -> List[AccountState]:
        """Get all accounts across all partitions."""
        accounts = []
        for partition in self.partitions.values():
            accounts.extend(partition.state_machine.get_all_accounts())
        return accounts
    
    # ========================================================================
    # Statistics and Debugging
    # ========================================================================
    
    def get_stats(self) -> Dict:
        """Get system statistics."""
        stats = {
            "num_partitions": self.config.num_partitions,
            "partitions": {},
            "sagas": {
                "total": self.saga_store.count(),
                "incomplete": len(self.saga_store.get_incomplete()),
            },
        }
        
        for pid, partition in self.partitions.items():
            p_stats = partition.get_stats()
            stats["partitions"][pid] = {
                "events": p_stats.event_count,
                "accounts": p_stats.account_count,
                "last_sequence": p_stats.last_sequence,
            }
        
        return stats
    
    def print_state(self) -> None:
        """Print current system state (for debugging)."""
        print("\n" + "=" * 60)
        print("WALLET SYSTEM STATE")
        print("=" * 60)
        
        for pid, partition in self.partitions.items():
            print(f"\nPartition {pid}:")
            for account in partition.state_machine.get_all_accounts():
                print(f"  {account}")
        
        print("\nSagas:")
        for saga in self.saga_store.get_all():
            print(f"  {saga.saga_id}: {saga.status.value}")
        
        print("=" * 60 + "\n")
    
    def recover(self) -> int:
        """
        Recover incomplete sagas.
        
        Call this on startup to resume any incomplete transactions.
        """
        return self.orchestrator.recover_incomplete_sagas()

