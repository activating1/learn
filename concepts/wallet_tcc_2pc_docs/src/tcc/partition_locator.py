"""
Partition Locator Service
=========================

Based on "System Design Interview Vol. 2" - Chapter 12: Digital Wallet

From HLD: "To distribute the key-value data among n partitions, we could 
calculate the hash value of the key and divide it by n. The remainder is 
the destination of the partition."

This service routes requests to the correct wallet partition based on
wallet_id. In production, this would use:
- ZooKeeper for centralized partition configuration
- Consistent hashing for better rebalancing
"""

from typing import Optional
from wallet_partition import WalletPartition


class PartitionLocator:
    """
    Routes wallet operations to the correct partition.
    
    Sharding Strategy:
    - Simple modulo hashing: partition = hash(wallet_id) % num_partitions
    - In production: consistent hashing with virtual nodes
    
    From HLD: "The number of partitions and addresses of all Redis nodes 
    can be stored in a centralized place. We could use ZooKeeper as a 
    highly-available configuration storage solution."
    """
    
    def __init__(self, num_partitions: int = 3):
        self.num_partitions = num_partitions
        self.partitions: dict[int, WalletPartition] = {}
        
        # Initialize partitions
        for i in range(num_partitions):
            partition_id = f"P{i}"
            self.partitions[i] = WalletPartition(partition_id)
            print(f"[PartitionLocator] Initialized partition {partition_id}")
    
    def _get_partition_index(self, wallet_id: str) -> int:
        """Calculate partition index using simple hash modulo."""
        return hash(wallet_id) % self.num_partitions
    
    def get_partition(self, wallet_id: str) -> WalletPartition:
        """Get the partition responsible for a wallet."""
        idx = self._get_partition_index(wallet_id)
        return self.partitions[idx]
    
    def get_partition_by_id(self, partition_id: str) -> Optional[WalletPartition]:
        """Get partition by its ID."""
        for partition in self.partitions.values():
            if partition.partition_id == partition_id:
                return partition
        return None
    
    def get_all_partitions(self) -> list[WalletPartition]:
        """Get all partitions (for maintenance operations)."""
        return list(self.partitions.values())
    
    def get_partition_id_for_wallet(self, wallet_id: str) -> str:
        """Get the partition ID for a wallet."""
        return self.get_partition(wallet_id).partition_id
    
    def get_global_balance_summary(self) -> dict:
        """Aggregate balance summary across all partitions."""
        summary = {}
        for partition in self.partitions.values():
            partition_summary = partition.get_balance_summary()
            for wallet_id, balance in partition_summary.items():
                summary[wallet_id] = {
                    **balance,
                    "partition": partition.partition_id,
                }
        return summary

