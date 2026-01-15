"""
Distributed Components for Wallet System

This module contains:
- WalletPartition: A single partition with its own event store and state
- PartitionLocator: Hash-based routing to partitions
- RaftNode: Simplified Raft consensus (for demonstration)
"""

from .partition import WalletPartition
from .partition_locator import PartitionLocator

__all__ = [
    "WalletPartition",
    "PartitionLocator",
]

