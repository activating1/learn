"""
Data Models for Digital Wallet System

This module contains all domain models following DDD principles:
- Commands: Intentions/requests from clients
- Events: Immutable facts that happened
- Saga: Distributed transaction state
- State: Current derived state
"""

from .commands import (
    Command,
    CreateAccountCommand,
    DepositCommand,
    TransferCommand,
)
from .events import (
    Event,
    EventType,
    AccountCreatedEvent,
    FundsDepositedEvent,
    FundsDebitedEvent,
    FundsCreditedEvent,
    DebitReversedEvent,
)
from .saga import (
    SagaStatus,
    SagaStep,
    StepStatus,
    TransferSaga,
    PhaseStatus,
)
from .state import (
    AccountState,
    AccountStatus,
)

__all__ = [
    # Commands
    "Command",
    "CreateAccountCommand",
    "DepositCommand",
    "TransferCommand",
    # Events
    "Event",
    "EventType",
    "AccountCreatedEvent",
    "FundsDepositedEvent",
    "FundsDebitedEvent",
    "FundsCreditedEvent",
    "DebitReversedEvent",
    # Saga
    "SagaStatus",
    "SagaStep",
    "StepStatus",
    "TransferSaga",
    "PhaseStatus",
    # State
    "AccountState",
    "AccountStatus",
]

