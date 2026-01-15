"""
Core Components for Event Sourcing and CQRS

This module contains:
- EventStore: Append-only event log (Write Path)
- StateMachine: In-memory state projection (Read Path)
- CommandHandler: Command validation and event production
"""

from .event_store import EventStore, InMemoryEventStore
from .state_machine import StateMachine
from .command_handler import CommandHandler, CommandResult

__all__ = [
    "EventStore",
    "InMemoryEventStore",
    "StateMachine",
    "CommandHandler",
    "CommandResult",
]

