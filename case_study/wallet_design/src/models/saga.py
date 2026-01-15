"""
Saga Models - Distributed Transaction Coordination

From the PDF (Saga Pattern):
- "Execute forward, compensate backward"
- Each step commits independently (no distributed locks)
- If a step fails, compensate previous steps
- Compensating actions must be IDEMPOTENT

From PDF (Phase Status Table):
- Tracks which participants are involved
- Records state of each participant
- Records WHEN each state transition occurred
- Records external references (step_ids) for idempotency
- Enables RECOVERY when coordinator crashes

Key Insight: "The Phase Status Table is a LOCAL CACHE of remote state
that survives partition failures. You don't need to query to know what happened."
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum
import uuid


class SagaStatus(Enum):
    """
    Overall saga lifecycle states.
    
    State machine:
        CREATED → STEP_1_PENDING → STEP_1_COMPLETED → STEP_2_PENDING 
               → STEP_2_COMPLETED → COMPLETED
                        |
                        └──→ COMPENSATING → COMPENSATED
                                   |
                                   └──→ FAILED (compensation failed)
    """
    # Normal flow
    CREATED = "CREATED"
    STEP_1_PENDING = "STEP_1_PENDING"
    STEP_1_COMPLETED = "STEP_1_COMPLETED"
    STEP_2_PENDING = "STEP_2_PENDING"
    STEP_2_COMPLETED = "STEP_2_COMPLETED"
    COMPLETED = "COMPLETED"
    
    # Compensation flow
    COMPENSATING = "COMPENSATING"
    COMPENSATED = "COMPENSATED"
    FAILED = "FAILED"  # Unrecoverable (needs manual intervention)


class StepStatus(Enum):
    """Status of an individual saga step."""
    PENDING = "PENDING"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    COMPENSATING = "COMPENSATING"
    COMPENSATED = "COMPENSATED"


class StepAction(Enum):
    """Type of action for a saga step."""
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"
    COMPENSATE_DEBIT = "COMPENSATE_DEBIT"
    COMPENSATE_CREDIT = "COMPENSATE_CREDIT"


@dataclass
class SagaStep:
    """
    Individual step in a saga.
    
    From PDF: "Each saga step produces Events. Events applied to StateMachine."
    
    This tracks:
    - What action to perform
    - Which partition/account it affects
    - Current status (for recovery)
    - Event produced (if completed)
    - Timestamps (for audit trail)
    """
    step_id: str
    step_order: int
    action: StepAction
    partition_id: int
    account_id: str
    amount: int
    
    # Status tracking
    status: StepStatus = StepStatus.PENDING
    event_id: Optional[str] = None  # Event produced by this step
    error: Optional[str] = None
    retry_count: int = 0
    
    # Timestamps (for audit trail)
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    def mark_executing(self) -> None:
        """Mark step as started."""
        self.status = StepStatus.EXECUTING
        self.started_at = datetime.utcnow()
    
    def mark_completed(self, event_id: str) -> None:
        """Mark step as completed with the event it produced."""
        self.status = StepStatus.COMPLETED
        self.event_id = event_id
        self.completed_at = datetime.utcnow()
    
    def mark_failed(self, error: str) -> None:
        """Mark step as failed."""
        self.status = StepStatus.FAILED
        self.error = error
        self.completed_at = datetime.utcnow()
    
    def mark_compensated(self) -> None:
        """Mark step as compensated (undone)."""
        self.status = StepStatus.COMPENSATED
        self.completed_at = datetime.utcnow()


@dataclass
class TransferSaga:
    """
    Saga for coordinating cross-partition transfers.
    
    From PDF: "The money transfer operation contains 2 distributed 
    operations: A:−$1 and C:+$1. The Saga coordinator coordinates 
    the execution."
    
    This is the main coordination record that tracks:
    - Original transfer request
    - Steps to execute
    - Current overall status
    - Recovery information
    """
    saga_id: str
    status: SagaStatus
    
    # Original transfer details
    from_account: str
    to_account: str
    amount: int
    currency: str = "USD"
    description: str = ""
    
    # Partition mapping
    from_partition: int = 0
    to_partition: int = 0
    
    # Steps
    steps: List[SagaStep] = field(default_factory=list)
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    
    # For idempotency
    command_id: str = ""
    
    @classmethod
    def create_transfer_saga(
        cls,
        command_id: str,
        from_account: str,
        to_account: str,
        amount: int,
        from_partition: int,
        to_partition: int,
        currency: str = "USD",
        description: str = "",
    ) -> "TransferSaga":
        """
        Factory method to create a transfer saga with pre-defined steps.
        
        From PDF: "The Saga coordinator examines the order of operations
        and determines that it needs to handle A:−$1 first."
        
        Step order is critical:
        1. DEBIT source (take money first)
        2. CREDIT destination (give money)
        
        This order ensures we never credit without first debiting.
        """
        saga_id = f"saga_{command_id}"
        
        saga = cls(
            saga_id=saga_id,
            status=SagaStatus.CREATED,
            from_account=from_account,
            to_account=to_account,
            amount=amount,
            currency=currency,
            description=description,
            from_partition=from_partition,
            to_partition=to_partition,
            command_id=command_id,
        )
        
        # Define steps in order
        saga.steps = [
            SagaStep(
                step_id=f"{saga_id}_step_1_debit",
                step_order=1,
                action=StepAction.DEBIT,
                partition_id=from_partition,
                account_id=from_account,
                amount=amount,
            ),
            SagaStep(
                step_id=f"{saga_id}_step_2_credit",
                step_order=2,
                action=StepAction.CREDIT,
                partition_id=to_partition,
                account_id=to_account,
                amount=amount,
            ),
        ]
        
        return saga
    
    def get_current_step(self) -> Optional[SagaStep]:
        """Get the next step that needs execution."""
        for step in self.steps:
            if step.status in [StepStatus.PENDING, StepStatus.EXECUTING]:
                return step
        return None
    
    def get_completed_steps(self) -> List[SagaStep]:
        """Get all completed steps (for compensation)."""
        return [s for s in self.steps if s.status == StepStatus.COMPLETED]
    
    def all_steps_completed(self) -> bool:
        """Check if all steps are done."""
        return all(s.status == StepStatus.COMPLETED for s in self.steps)
    
    def update_status(self, new_status: SagaStatus) -> None:
        """Update saga status with timestamp."""
        self.status = new_status
        self.updated_at = datetime.utcnow()
        if new_status in [SagaStatus.COMPLETED, SagaStatus.COMPENSATED, SagaStatus.FAILED]:
            self.completed_at = datetime.utcnow()


@dataclass
class PhaseStatus:
    """
    Phase Status Table - Coordination record for recovery.
    
    From PDF: "The Phase Status Table is a LOCAL CACHE of remote state
    that survives partition failures."
    
    This is what the Saga Coordinator persists to enable:
    1. Recovery after coordinator crash
    2. Audit trail of all state transitions
    3. Avoid re-querying partitions
    
    Use cases from PDF:
    - Partition Unavailability: Know state without querying down partition
    - N-Way Transactions: Avoid N queries per recovery
    - Heterogeneous Participants: Normalize different participant types
    - Decision Recording: "The decision is recorded, not re-derived"
    """
    saga_id: str
    overall_status: SagaStatus
    
    # Participant states (indexed by step_id for quick lookup)
    participants: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    
    # Timestamps
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    def record_step_started(self, step: SagaStep) -> None:
        """Record that a step has started."""
        self.participants[step.step_id] = {
            "account_id": step.account_id,
            "partition_id": step.partition_id,
            "action": step.action.value,
            "amount": step.amount,
            "status": StepStatus.EXECUTING.value,
            "started_at": datetime.utcnow().isoformat(),
        }
        self.updated_at = datetime.utcnow()
    
    def record_step_completed(self, step: SagaStep) -> None:
        """Record that a step has completed."""
        if step.step_id in self.participants:
            self.participants[step.step_id].update({
                "status": StepStatus.COMPLETED.value,
                "event_id": step.event_id,
                "completed_at": datetime.utcnow().isoformat(),
            })
        self.updated_at = datetime.utcnow()
    
    def record_step_failed(self, step: SagaStep, error: str) -> None:
        """Record that a step has failed."""
        if step.step_id in self.participants:
            self.participants[step.step_id].update({
                "status": StepStatus.FAILED.value,
                "error": error,
                "failed_at": datetime.utcnow().isoformat(),
            })
        self.updated_at = datetime.utcnow()
    
    def record_step_compensated(self, step: SagaStep) -> None:
        """Record that a step has been compensated."""
        if step.step_id in self.participants:
            self.participants[step.step_id].update({
                "status": StepStatus.COMPENSATED.value,
                "compensated_at": datetime.utcnow().isoformat(),
            })
        self.updated_at = datetime.utcnow()
    
    @classmethod
    def from_saga(cls, saga: TransferSaga) -> "PhaseStatus":
        """Create PhaseStatus from a Saga."""
        return cls(
            saga_id=saga.saga_id,
            overall_status=saga.status,
            created_at=saga.created_at,
            updated_at=saga.updated_at,
        )

