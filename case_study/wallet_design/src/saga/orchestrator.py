"""
Saga Orchestrator - Distributed Transaction Coordination

From the PDF (Saga Pattern):
- "The Saga coordinator coordinates the execution"
- "Execute forward, compensate backward"
- "Each step commits independently"
- "If a step fails, compensate previous steps"

From PDF (Numbered Steps):
1. User sends distributed transaction to Saga coordinator
2. Saga coordinator creates record in phase status table
3. Coordinator determines operation order (A:−$1 first)
4. Partition leader receives command, validates, converts to event
5. Raft consensus synchronizes data
6. Event sourcing synchronizes to read path (CQRS)
7. Read path pushes status back to coordinator
8. Coordinator updates phase status table
9. (Repeat for next step)
15. All operations succeed, saga completed
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List
from datetime import datetime
from enum import Enum
import logging

from ..models.commands import TransferCommand
from ..models.saga import (
    TransferSaga,
    SagaStatus,
    SagaStep,
    StepStatus,
    StepAction,
    PhaseStatus,
)
from ..distributed.partition import WalletPartition
from ..distributed.partition_locator import PartitionLocator
from .saga_store import SagaStore

logger = logging.getLogger(__name__)


class TransferStatus(Enum):
    """Status of a transfer operation."""
    SUCCESS = "SUCCESS"
    INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS"
    ACCOUNT_NOT_FOUND = "ACCOUNT_NOT_FOUND"
    COMPENSATED = "COMPENSATED"
    FAILED = "FAILED"


@dataclass
class TransferResult:
    """
    Result of a transfer operation.
    
    Contains final status and relevant balances.
    """
    status: TransferStatus
    saga_id: str
    from_account: str
    to_account: str
    amount: int
    
    from_balance: Optional[int] = None  # Balance after transfer
    to_balance: Optional[int] = None
    error: Optional[str] = None
    
    @classmethod
    def success(cls, saga: TransferSaga, from_balance: int, to_balance: int):
        return cls(
            status=TransferStatus.SUCCESS,
            saga_id=saga.saga_id,
            from_account=saga.from_account,
            to_account=saga.to_account,
            amount=saga.amount,
            from_balance=from_balance,
            to_balance=to_balance,
        )
    
    @classmethod
    def compensated(cls, saga: TransferSaga, error: str):
        return cls(
            status=TransferStatus.COMPENSATED,
            saga_id=saga.saga_id,
            from_account=saga.from_account,
            to_account=saga.to_account,
            amount=saga.amount,
            error=error,
        )
    
    @classmethod
    def failed(cls, saga: TransferSaga, error: str):
        return cls(
            status=TransferStatus.FAILED,
            saga_id=saga.saga_id,
            from_account=saga.from_account,
            to_account=saga.to_account,
            amount=saga.amount,
            error=error,
        )


class SagaOrchestrator:
    """
    Orchestrates distributed transactions using Saga pattern.
    
    From PDF: "The Saga coordinator coordinates the execution as shown:
    1. User sends distributed transaction to Saga coordinator
    2. Saga coordinator creates record in phase status table
    3. Coordinator sends A:−$1 as command to Partition 1
    ...
    15. Saga coordinator responds to caller with result"
    
    This implementation:
    - Creates and persists saga state
    - Executes steps in order (DEBIT then CREDIT)
    - Compensates on failure
    - Supports recovery of incomplete sagas
    """
    
    def __init__(
        self,
        saga_store: SagaStore,
        partition_locator: PartitionLocator,
    ):
        self.saga_store = saga_store
        self.locator = partition_locator
        
        logger.info("SagaOrchestrator initialized")
    
    def execute_transfer(self, command: TransferCommand) -> TransferResult:
        """
        Execute a transfer as a distributed saga.
        
        From PDF: "The money transfer operation contains 2 distributed 
        operations: A:−$1 and C:+$1."
        
        Steps:
        1. Check idempotency (same command = same saga)
        2. Create saga with steps
        3. Execute DEBIT step
        4. Execute CREDIT step
        5. On any failure, compensate
        6. Return result
        """
        # Step 1: Idempotency check
        existing_saga = self.saga_store.get_by_command_id(command.command_id)
        if existing_saga and existing_saga.status == SagaStatus.COMPLETED:
            logger.info(f"Transfer already completed: {command.command_id}")
            from_partition = self.locator.get_partition(existing_saga.from_partition)
            to_partition = self.locator.get_partition(existing_saga.to_partition)
            return TransferResult.success(
                existing_saga,
                from_partition.get_balance(existing_saga.from_account),
                to_partition.get_balance(existing_saga.to_account),
            )
        
        # Step 2: Determine partitions
        from_partition_id = self.locator.get_partition_id(command.from_account)
        to_partition_id = self.locator.get_partition_id(command.to_account)
        
        logger.info(
            f"Transfer {command.from_account}(P{from_partition_id}) → "
            f"{command.to_account}(P{to_partition_id}), amount={command.amount}"
        )
        
        # Step 3: Create saga
        saga = TransferSaga.create_transfer_saga(
            command_id=command.command_id,
            from_account=command.from_account,
            to_account=command.to_account,
            amount=command.amount,
            from_partition=from_partition_id,
            to_partition=to_partition_id,
            currency=command.currency,
            description=command.description,
        )
        
        # From PDF: "Saga coordinator creates a record in the phase status table"
        self.saga_store.save(saga)
        logger.info(f"Created saga {saga.saga_id}")
        
        try:
            # Step 4: Execute DEBIT (Step 1)
            self._execute_step(saga, saga.steps[0])
            
            # Step 5: Execute CREDIT (Step 2)
            self._execute_step(saga, saga.steps[1])
            
            # Step 6: Mark saga complete
            saga.update_status(SagaStatus.COMPLETED)
            self.saga_store.save(saga)
            
            logger.info(f"Saga {saga.saga_id} COMPLETED successfully")
            
            # Get final balances
            from_partition = self.locator.get_partition(from_partition_id)
            to_partition = self.locator.get_partition(to_partition_id)
            
            return TransferResult.success(
                saga,
                from_partition.get_balance(command.from_account),
                to_partition.get_balance(command.to_account),
            )
        
        except SagaStepError as e:
            logger.error(f"Saga {saga.saga_id} step failed: {e}")
            return self._compensate(saga, str(e))
    
    def _execute_step(self, saga: TransferSaga, step: SagaStep) -> None:
        """
        Execute a single saga step.
        
        From PDF: 
        "Partition's Raft leader receives the command and stores it 
        in the command list. It then validates the command. If valid, 
        it is converted into an event."
        """
        # Skip if already completed (recovery case)
        if step.status == StepStatus.COMPLETED:
            logger.info(f"Step {step.step_id} already completed, skipping")
            return
        
        # Update step status
        step.mark_executing()
        saga.update_status(SagaStatus(f"STEP_{step.step_order}_PENDING"))
        self.saga_store.save(saga)
        
        # Get partition
        partition = self.locator.get_partition(step.partition_id)
        if not partition:
            raise SagaStepError(f"Partition {step.partition_id} not available")
        
        # Execute based on action type
        if step.action == StepAction.DEBIT:
            result = partition.execute_debit(
                account_id=step.account_id,
                amount=step.amount,
                saga_id=saga.saga_id,
                step_id=step.step_id,
                destination_account=saga.to_account,
            )
        elif step.action == StepAction.CREDIT:
            result = partition.execute_credit(
                account_id=step.account_id,
                amount=step.amount,
                saga_id=saga.saga_id,
                step_id=step.step_id,
                source_account=saga.from_account,
            )
        else:
            raise SagaStepError(f"Unknown action: {step.action}")
        
        # Check result
        if not result.success:
            step.mark_failed(result.error)
            raise SagaStepError(f"Step {step.step_id} failed: {result.error}")
        
        # Mark step completed
        event_id = result.event.event_id if result.event else ""
        step.mark_completed(event_id)
        saga.update_status(SagaStatus(f"STEP_{step.step_order}_COMPLETED"))
        self.saga_store.save(saga)
        
        logger.info(f"Step {step.step_id} completed, event={event_id}")
    
    def _compensate(self, saga: TransferSaga, error: str) -> TransferResult:
        """
        Execute compensating actions for failed saga.
        
        From PDF (Saga Compensation):
        "If T2 fails, compensate T1 by executing C1 (reverse of T1)"
        
        Compensation is executed in REVERSE order.
        """
        saga.update_status(SagaStatus.COMPENSATING)
        saga.error = error
        self.saga_store.save(saga)
        
        logger.info(f"Starting compensation for saga {saga.saga_id}")
        
        # Compensate completed steps in reverse order
        completed_steps = saga.get_completed_steps()
        for step in reversed(completed_steps):
            try:
                self._compensate_step(saga, step)
            except Exception as e:
                logger.error(f"Compensation failed for step {step.step_id}: {e}")
                saga.update_status(SagaStatus.FAILED)
                self.saga_store.save(saga)
                return TransferResult.failed(saga, f"Compensation failed: {e}")
        
        saga.update_status(SagaStatus.COMPENSATED)
        self.saga_store.save(saga)
        
        logger.info(f"Saga {saga.saga_id} COMPENSATED")
        return TransferResult.compensated(saga, error)
    
    def _compensate_step(self, saga: TransferSaga, step: SagaStep) -> None:
        """
        Compensate a single step.
        
        From PDF: "C1: Credit Alice $100 (undo T1 which was Debit Alice $100)"
        """
        if step.status == StepStatus.COMPENSATED:
            logger.info(f"Step {step.step_id} already compensated, skipping")
            return
        
        step.status = StepStatus.COMPENSATING
        
        partition = self.locator.get_partition(step.partition_id)
        if not partition:
            raise SagaStepError(f"Partition {step.partition_id} not available for compensation")
        
        # Compensate based on original action
        if step.action == StepAction.DEBIT:
            # Reverse debit = credit
            result = partition.execute_compensate_debit(
                account_id=step.account_id,
                amount=step.amount,
                saga_id=saga.saga_id,
                original_step_id=step.step_id,
                reason=saga.error or "Saga compensation",
            )
        else:
            # For now, we only support debit compensation
            # In a full implementation, we'd also have credit compensation
            logger.warning(f"No compensation defined for action {step.action}")
            result = type('Result', (), {'success': True})()
        
        if not result.success:
            raise SagaStepError(f"Compensation failed: {result.error}")
        
        step.mark_compensated()
        self.saga_store.save(saga)
        
        logger.info(f"Step {step.step_id} compensated")
    
    def recover_incomplete_sagas(self) -> int:
        """
        Recover incomplete sagas on startup.
        
        From PDF: "On startup, scan saga table for incomplete sagas.
        Resume or compensate based on state."
        
        Returns: Number of sagas recovered
        """
        incomplete = self.saga_store.get_incomplete()
        recovered = 0
        
        for saga in incomplete:
            try:
                logger.info(f"Recovering saga {saga.saga_id}, status={saga.status.value}")
                
                if saga.status == SagaStatus.COMPENSATING:
                    # Was in the middle of compensating - finish it
                    self._compensate(saga, saga.error or "Recovery compensation")
                    recovered += 1
                
                elif saga.status in [SagaStatus.CREATED, SagaStatus.STEP_1_PENDING]:
                    # Never started or failed early - just compensate
                    self._compensate(saga, "Recovery: saga never completed")
                    recovered += 1
                
                elif saga.status == SagaStatus.STEP_1_COMPLETED:
                    # First step done, try to complete
                    try:
                        self._execute_step(saga, saga.steps[1])
                        saga.update_status(SagaStatus.COMPLETED)
                        self.saga_store.save(saga)
                        recovered += 1
                    except SagaStepError:
                        self._compensate(saga, "Recovery: step 2 failed")
                        recovered += 1
                
                elif saga.status == SagaStatus.STEP_2_PENDING:
                    # Credit was pending - retry
                    try:
                        self._execute_step(saga, saga.steps[1])
                        saga.update_status(SagaStatus.COMPLETED)
                        self.saga_store.save(saga)
                        recovered += 1
                    except SagaStepError:
                        self._compensate(saga, "Recovery: step 2 failed on retry")
                        recovered += 1
            
            except Exception as e:
                logger.error(f"Failed to recover saga {saga.saga_id}: {e}")
        
        logger.info(f"Recovered {recovered} sagas")
        return recovered


class SagaStepError(Exception):
    """Exception raised when a saga step fails."""
    pass

