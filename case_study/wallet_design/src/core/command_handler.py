"""
Command Handler - Command Validation and Event Production

From the PDF (Command-Event Pattern):
- "External World → Command → Validation → Event(s) → State Update"
- "Commands may be accepted or rejected"
- "Only VALID commands produce Events"
- "Event generation may contain randomness/I/O (e.g., generate unique ID)"

Key Concept: The Command Handler is the bridge between Commands and Events.
It validates commands against current state and produces events if valid.
"""

from dataclasses import dataclass
from typing import Optional, List, Tuple
from datetime import datetime
import logging

from ..models.commands import (
    Command,
    CreateAccountCommand,
    DepositCommand,
    DebitCommand,
    CreditCommand,
    CompensateDebitCommand,
)
from ..models.events import (
    Event,
    EventType,
    AccountCreatedEvent,
    FundsDepositedEvent,
    FundsDebitedEvent,
    FundsCreditedEvent,
    DebitReversedEvent,
)
from .state_machine import StateMachine
from .event_store import EventStore

logger = logging.getLogger(__name__)


@dataclass
class CommandResult:
    """
    Result of command processing.
    
    Contains either:
    - success=True with the produced event(s)
    - success=False with an error message
    """
    success: bool
    events: List[Event] = None
    error: Optional[str] = None
    
    @classmethod
    def ok(cls, events: List[Event]) -> "CommandResult":
        return cls(success=True, events=events or [])
    
    @classmethod
    def fail(cls, error: str) -> "CommandResult":
        return cls(success=False, error=error, events=[])
    
    @property
    def event(self) -> Optional[Event]:
        """Get the first (usually only) event."""
        return self.events[0] if self.events else None


class CommandHandler:
    """
    Handles commands and produces events.
    
    From PDF (Command-Event Pattern):
    - Validates commands against current state
    - Produces deterministic events
    - Stores events in event log
    - Notifies state machine (via callbacks or direct call)
    
    The flow:
        Command → Validate (against StateMachine) → Produce Event 
                → Store in EventStore → Apply to StateMachine
    """
    
    def __init__(self, event_store: EventStore, state_machine: StateMachine):
        self.event_store = event_store
        self.state_machine = state_machine
        
        # Register state machine to receive events (push model)
        self.event_store.register_callback(self.state_machine.apply_event)
        
        logger.info("CommandHandler initialized")
    
    def handle(self, command: Command) -> CommandResult:
        """
        Handle a command and produce event(s) if valid.
        
        From PDF: "Command arrives → System checks validity → 
        If yes → Event created and stored"
        """
        try:
            # Dispatch to specific handler
            if isinstance(command, CreateAccountCommand):
                return self._handle_create_account(command)
            
            elif isinstance(command, DepositCommand):
                return self._handle_deposit(command)
            
            elif isinstance(command, DebitCommand):
                return self._handle_debit(command)
            
            elif isinstance(command, CreditCommand):
                return self._handle_credit(command)
            
            elif isinstance(command, CompensateDebitCommand):
                return self._handle_compensate_debit(command)
            
            else:
                return CommandResult.fail(f"Unknown command type: {type(command).__name__}")
        
        except Exception as e:
            logger.error(f"Error handling command: {e}")
            return CommandResult.fail(str(e))
    
    def _handle_create_account(self, cmd: CreateAccountCommand) -> CommandResult:
        """
        Handle CreateAccountCommand.
        
        Validates:
        - Account doesn't already exist
        """
        # Validation
        if self.state_machine.account_exists(cmd.account_id):
            return CommandResult.fail(f"Account {cmd.account_id} already exists")
        
        # Create event (this is where randomness is captured)
        event = AccountCreatedEvent.create(
            account_id=cmd.account_id,
            owner_name=cmd.owner_name,
            initial_balance=cmd.initial_balance,
            currency=cmd.currency,
            command_id=cmd.command_id,
        )
        
        # Store event (this triggers state machine update via callback)
        self.event_store.append(event)
        
        logger.info(f"Account created: {cmd.account_id}")
        return CommandResult.ok([event])
    
    def _handle_deposit(self, cmd: DepositCommand) -> CommandResult:
        """
        Handle DepositCommand.
        
        Validates:
        - Account exists
        """
        # Validation
        if not self.state_machine.account_exists(cmd.account_id):
            return CommandResult.fail(f"Account {cmd.account_id} not found")
        
        # Create event
        event = FundsDepositedEvent.create(
            account_id=cmd.account_id,
            amount=cmd.amount,
            source=cmd.source,
            reference=cmd.reference,
            command_id=cmd.command_id,
        )
        
        # Store event
        self.event_store.append(event)
        
        logger.info(f"Deposited {cmd.amount} cents to {cmd.account_id}")
        return CommandResult.ok([event])
    
    def _handle_debit(self, cmd: DebitCommand) -> CommandResult:
        """
        Handle DebitCommand (part of transfer - step 1).
        
        From PDF: "Step 1: Deduct money from source account"
        
        Validates:
        - Account exists
        - Sufficient balance
        - Step not already processed (idempotency)
        """
        # Idempotency check
        if self.state_machine.is_step_processed(cmd.step_id):
            logger.info(f"Step {cmd.step_id} already processed (idempotent)")
            # Return success but indicate it was a duplicate
            return CommandResult.ok([])  # No new event, but not an error
        
        # Validation
        if not self.state_machine.account_exists(cmd.account_id):
            return CommandResult.fail(f"Account {cmd.account_id} not found")
        
        if not self.state_machine.can_debit(cmd.account_id, cmd.amount):
            balance = self.state_machine.get_balance(cmd.account_id)
            return CommandResult.fail(
                f"Insufficient funds: {cmd.account_id} has {balance} cents, "
                f"need {cmd.amount} cents"
            )
        
        # Create event
        event = FundsDebitedEvent.create(
            account_id=cmd.account_id,
            amount=cmd.amount,
            destination_account=cmd.destination_account,
            saga_id=cmd.saga_id,
            step_id=cmd.step_id,
        )
        
        # Store event
        self.event_store.append(event)
        
        logger.info(
            f"Debited {cmd.amount} cents from {cmd.account_id}, "
            f"saga={cmd.saga_id}"
        )
        return CommandResult.ok([event])
    
    def _handle_credit(self, cmd: CreditCommand) -> CommandResult:
        """
        Handle CreditCommand (part of transfer - step 2).
        
        From PDF: "Step 2: Add money to destination account"
        
        Validates:
        - Account exists
        - Step not already processed (idempotency)
        """
        # Idempotency check
        if self.state_machine.is_step_processed(cmd.step_id):
            logger.info(f"Step {cmd.step_id} already processed (idempotent)")
            return CommandResult.ok([])  # No new event, but not an error
        
        # Validation
        if not self.state_machine.account_exists(cmd.account_id):
            return CommandResult.fail(f"Account {cmd.account_id} not found")
        
        # Create event
        event = FundsCreditedEvent.create(
            account_id=cmd.account_id,
            amount=cmd.amount,
            source_account=cmd.source_account,
            saga_id=cmd.saga_id,
            step_id=cmd.step_id,
        )
        
        # Store event
        self.event_store.append(event)
        
        logger.info(
            f"Credited {cmd.amount} cents to {cmd.account_id}, "
            f"saga={cmd.saga_id}"
        )
        return CommandResult.ok([event])
    
    def _handle_compensate_debit(self, cmd: CompensateDebitCommand) -> CommandResult:
        """
        Handle CompensateDebitCommand (Saga compensation).
        
        From PDF (Saga Pattern): "Compensating actions undo previous steps.
        Must be idempotent (safe to retry)."
        
        Validates:
        - Compensation not already done (idempotency)
        """
        compensation_step_id = f"{cmd.original_step_id}_compensation"
        
        # Idempotency check
        if self.state_machine.is_step_processed(compensation_step_id):
            logger.info(f"Compensation {compensation_step_id} already done (idempotent)")
            return CommandResult.ok([])
        
        # Create compensation event
        event = DebitReversedEvent.create(
            account_id=cmd.account_id,
            amount=cmd.amount,
            saga_id=cmd.saga_id,
            original_step_id=cmd.original_step_id,
            reason=cmd.reason,
        )
        
        # Add step_id to event for tracking
        event.data["step_id"] = compensation_step_id
        event.metadata["step_id"] = compensation_step_id
        
        # Store event
        self.event_store.append(event)
        
        logger.info(
            f"Compensated debit of {cmd.amount} cents to {cmd.account_id}, "
            f"reason: {cmd.reason}"
        )
        return CommandResult.ok([event])

