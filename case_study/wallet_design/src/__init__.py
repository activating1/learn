"""
Digital Wallet System Implementation

This implementation demonstrates all concepts from the System Design Interview 
Vol. 2 - Chapter 12 (Digital Wallet):

1. Command-Event Pattern - Commands are intentions, Events are facts
2. Event Sourcing - Store all changes as immutable events
3. CQRS - Separate read (State Machine) and write (Event Log) paths
4. Saga Pattern - Distributed transaction coordination
5. Phase Status Table - Track participant states for recovery
6. Raft Consensus - Replicate event log across nodes (simplified)
7. Local Event Log - Sequential I/O for high performance

Architecture:
    Client → API → Saga Orchestrator → Partitions (Raft Groups) → Event Log → State Machine
"""

