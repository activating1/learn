"""
Saga Store - Persistence for Saga State

From the PDF (Phase Status Table):
- "Coordinator creates a record in the phase status table"
- "The decision is recorded, not re-derived"
- "Complete audit trail in one place"

From PDF (Recovery):
- "On startup, scan incomplete sagas"
- "Resume or compensate based on state"
- "Idempotent operations ensure safe retry"

The Saga Store is critical for:
1. Durability - Saga state survives coordinator crashes
2. Recovery - Resume incomplete sagas on restart
3. Audit Trail - Track all state transitions
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict
from datetime import datetime
import logging

from ..models.saga import TransferSaga, SagaStatus, PhaseStatus

logger = logging.getLogger(__name__)


class SagaStore(ABC):
    """
    Abstract base class for saga persistence.
    
    From PDF: "The Phase Status Table is a LOCAL CACHE of remote state
    that survives partition failures."
    """
    
    @abstractmethod
    def save(self, saga: TransferSaga) -> None:
        """Save or update a saga."""
        pass
    
    @abstractmethod
    def get(self, saga_id: str) -> Optional[TransferSaga]:
        """Get saga by ID."""
        pass
    
    @abstractmethod
    def get_by_command_id(self, command_id: str) -> Optional[TransferSaga]:
        """Get saga by original command ID (for idempotency)."""
        pass
    
    @abstractmethod
    def get_incomplete(self) -> List[TransferSaga]:
        """Get all incomplete sagas (for recovery)."""
        pass
    
    @abstractmethod
    def get_all(self) -> List[TransferSaga]:
        """Get all sagas (for debugging/display)."""
        pass


class InMemorySagaStore(SagaStore):
    """
    In-memory saga store for testing and demonstration.
    
    In production, this would be backed by PostgreSQL or similar
    for durability across coordinator restarts.
    """
    
    def __init__(self):
        self._sagas: Dict[str, TransferSaga] = {}
        self._by_command_id: Dict[str, str] = {}  # command_id → saga_id
        
        logger.info("InMemorySagaStore initialized")
    
    def save(self, saga: TransferSaga) -> None:
        """
        Save saga state.
        
        From PDF: "Saga coordinator creates a record, indicating 
        the operation in Partition 1 is successful, in the phase status table."
        """
        saga.updated_at = datetime.utcnow()
        self._sagas[saga.saga_id] = saga
        
        if saga.command_id:
            self._by_command_id[saga.command_id] = saga.saga_id
        
        logger.debug(f"Saved saga {saga.saga_id}, status={saga.status.value}")
    
    def get(self, saga_id: str) -> Optional[TransferSaga]:
        """Get saga by ID."""
        return self._sagas.get(saga_id)
    
    def get_by_command_id(self, command_id: str) -> Optional[TransferSaga]:
        """
        Get saga by original command ID.
        
        Used for idempotency - same command_id returns existing saga.
        """
        saga_id = self._by_command_id.get(command_id)
        if saga_id:
            return self._sagas.get(saga_id)
        return None
    
    def get_incomplete(self) -> List[TransferSaga]:
        """
        Get incomplete sagas for recovery.
        
        From PDF: "On startup, scan saga table for incomplete sagas."
        
        Incomplete means status not in terminal states:
        - COMPLETED
        - COMPENSATED
        - FAILED
        """
        terminal_states = {
            SagaStatus.COMPLETED,
            SagaStatus.COMPENSATED,
            SagaStatus.FAILED,
        }
        
        incomplete = [
            saga for saga in self._sagas.values()
            if saga.status not in terminal_states
        ]
        
        logger.info(f"Found {len(incomplete)} incomplete sagas for recovery")
        return incomplete
    
    def get_all(self) -> List[TransferSaga]:
        """Get all sagas."""
        return list(self._sagas.values())
    
    def count(self) -> int:
        """Get total saga count."""
        return len(self._sagas)
    
    def __str__(self) -> str:
        incomplete = len(self.get_incomplete())
        return f"InMemorySagaStore(total={len(self._sagas)}, incomplete={incomplete})"

