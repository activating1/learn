"""
Partition Locator - Hash-Based Routing

From the PDF (Sharding):
- "Partition accounts across groups"
- "partition = hash(account_id) % NUM_PARTITIONS"
- "Each partition is a Raft group"

Example from PDF:
    account_id = "alice"
    hash("alice") = 458923
    458923 % 7 = 5  → Partition 5
"""

import hashlib
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)


class PartitionLocator:
    """
    Routes account IDs to partitions using consistent hashing.
    
    From PDF: "We need to set up a cluster of nodes and evenly 
    distribute user accounts among them. This process is called 
    partitioning or sharding."
    
    This implementation:
    - Uses MD5 hash for distribution (deterministic)
    - Supports dynamic partition registration
    - Provides lookup for any account ID
    """
    
    def __init__(self, num_partitions: int = 3):
        """
        Initialize with number of partitions.
        
        Args:
            num_partitions: Number of partitions to distribute across.
                            In production, this would be ~100 for 1M TPS.
        """
        self.num_partitions = num_partitions
        self._partitions: Dict[int, 'WalletPartition'] = {}
        
        logger.info(f"PartitionLocator initialized with {num_partitions} partitions")
    
    def get_partition_id(self, account_id: str) -> int:
        """
        Get partition ID for an account.
        
        From PDF: "partition = hash(account_id) % NUM_PARTITIONS"
        
        Uses MD5 for consistent hashing - same input always gets
        same output, evenly distributed.
        """
        # Use MD5 hash for deterministic distribution
        hash_bytes = hashlib.md5(account_id.encode('utf-8')).digest()
        hash_int = int.from_bytes(hash_bytes[:4], byteorder='big')
        partition_id = hash_int % self.num_partitions
        
        logger.debug(f"Account {account_id} → Partition {partition_id}")
        return partition_id
    
    def register_partition(self, partition_id: int, partition: 'WalletPartition') -> None:
        """Register a partition instance."""
        self._partitions[partition_id] = partition
        logger.info(f"Registered partition {partition_id}")
    
    def get_partition(self, partition_id: int) -> Optional['WalletPartition']:
        """Get partition instance by ID."""
        return self._partitions.get(partition_id)
    
    def get_partition_for_account(self, account_id: str) -> Optional['WalletPartition']:
        """Get partition instance for an account."""
        partition_id = self.get_partition_id(account_id)
        return self._partitions.get(partition_id)
    
    def all_partitions(self):
        """Get all registered partitions."""
        return list(self._partitions.values())
    
    def __str__(self) -> str:
        return f"PartitionLocator(partitions={self.num_partitions}, registered={len(self._partitions)})"

