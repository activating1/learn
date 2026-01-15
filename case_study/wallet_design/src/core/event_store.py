"""
Event Store - Append-Only Event Log

From the PDF (Event Sourcing):
- "Events are stored in append-only log"
- "Sequential I/O is 50x-100x faster than random I/O"
- "Local event log + mmap can achieve ~100,000 TPS per node"

From PDF (Performance):
- "Sequential writes: 100MB/s - 500MB/s"
- "Random writes: 1MB/s - 10MB/s"
- Append-only = NO seeks required = FAST (~0.01-0.1ms)

This implementation provides:
1. InMemoryEventStore - For testing and demonstration
2. Interface for LocalEventStore - For production (file-based)
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Iterator, Optional, Dict, Callable
from threading import RLock
import logging

from ..models.events import Event, EventType

logger = logging.getLogger(__name__)


class EventStore(ABC):
    """
    Abstract base class for event stores.
    
    From PDF: "The event log is the source of truth.
    State is derived by replaying events."
    """
    
    @abstractmethod
    def append(self, event: Event) -> int:
        """
        Append event to the log.
        
        Returns: Global sequence number assigned to the event.
        """
        pass
    
    @abstractmethod
    def get_events(self, aggregate_id: str, from_sequence: int = 0) -> List[Event]:
        """Get all events for an aggregate starting from sequence."""
        pass
    
    @abstractmethod
    def get_all_events(self, from_sequence: int = 0) -> Iterator[Event]:
        """Get all events in the store starting from global sequence."""
        pass
    
    @abstractmethod
    def get_last_sequence(self) -> int:
        """Get the last global sequence number."""
        pass


class InMemoryEventStore(EventStore):
    """
    In-memory event store for testing and demonstration.
    
    Features:
    - Thread-safe append and read operations
    - Maintains both global and per-aggregate ordering
    - Supports callbacks for event notifications (push model)
    - Supports idempotency via event_id deduplication
    
    From PDF (FIFO Ordering): "Commands and events are in FIFO queues.
    Order is preserved, preventing race conditions."
    """
    
    def __init__(self):
        self._events: List[Event] = []
        self._by_aggregate: Dict[str, List[Event]] = {}
        self._global_sequence: int = 0
        self._aggregate_sequences: Dict[str, int] = {}
        self._lock = RLock()
        
        # For idempotency
        self._event_ids: set = set()
        
        # Callbacks for push model (CQRS)
        self._on_event_callbacks: List[Callable[[Event], None]] = []
        
        logger.info("InMemoryEventStore initialized")
    
    def append(self, event: Event) -> int:
        """
        Append event to the store.
        
        From PDF: "Append to end of file. NO seeks required = FAST"
        
        Returns: Global sequence number
        """
        with self._lock:
            # Idempotency check
            if event.event_id in self._event_ids:
                logger.warning(f"Duplicate event_id: {event.event_id}, skipping")
                return event.global_sequence
            
            # Assign sequences
            self._global_sequence += 1
            event.global_sequence = self._global_sequence
            
            # Per-aggregate sequence
            agg_id = event.aggregate_id
            if agg_id not in self._aggregate_sequences:
                self._aggregate_sequences[agg_id] = 0
            self._aggregate_sequences[agg_id] += 1
            event.sequence = self._aggregate_sequences[agg_id]
            
            # Store event
            self._events.append(event)
            self._event_ids.add(event.event_id)
            
            if agg_id not in self._by_aggregate:
                self._by_aggregate[agg_id] = []
            self._by_aggregate[agg_id].append(event)
            
            logger.debug(
                f"Event appended: {event.event_type.value} "
                f"for {agg_id}, global_seq={event.global_sequence}"
            )
            
            # Notify callbacks (push model)
            for callback in self._on_event_callbacks:
                try:
                    callback(event)
                except Exception as e:
                    logger.error(f"Event callback error: {e}")
            
            return event.global_sequence
    
    def get_events(self, aggregate_id: str, from_sequence: int = 0) -> List[Event]:
        """
        Get events for a specific aggregate.
        
        From PDF: "Replay events to reconstruct any point in time."
        """
        with self._lock:
            events = self._by_aggregate.get(aggregate_id, [])
            return [e for e in events if e.sequence >= from_sequence]
    
    def get_all_events(self, from_sequence: int = 0) -> Iterator[Event]:
        """
        Get all events in global order.
        
        Used for full replay on startup.
        """
        with self._lock:
            for event in self._events:
                if event.global_sequence >= from_sequence:
                    yield event
    
    def get_last_sequence(self) -> int:
        """Get current global sequence."""
        with self._lock:
            return self._global_sequence
    
    def register_callback(self, callback: Callable[[Event], None]) -> None:
        """
        Register callback for new events (push model).
        
        From PDF (Push vs Pull): "Push model provides real-time response.
        State machine pushes on commit."
        """
        self._on_event_callbacks.append(callback)
    
    def unregister_callback(self, callback: Callable[[Event], None]) -> None:
        """Unregister event callback."""
        if callback in self._on_event_callbacks:
            self._on_event_callbacks.remove(callback)
    
    def get_events_by_saga(self, saga_id: str) -> List[Event]:
        """Get all events associated with a saga."""
        with self._lock:
            return [
                e for e in self._events
                if e.metadata.get("saga_id") == saga_id
            ]
    
    def event_count(self) -> int:
        """Get total number of events."""
        with self._lock:
            return len(self._events)
    
    def __len__(self) -> int:
        return self.event_count()
    
    def __str__(self) -> str:
        return f"InMemoryEventStore(events={len(self)}, aggregates={len(self._by_aggregate)})"


@dataclass
class EventStoreSnapshot:
    """
    Snapshot of event store state for faster recovery.
    
    From PDF: "Snapshots can be used to avoid replaying
    all events from the beginning."
    """
    global_sequence: int
    aggregate_sequences: Dict[str, int]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def is_valid_for(self, current_sequence: int) -> bool:
        """Check if snapshot is still valid."""
        return self.global_sequence <= current_sequence

