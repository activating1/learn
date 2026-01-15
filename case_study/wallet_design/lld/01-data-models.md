# LLD: Data Models & Schemas

## 🎯 Overview

This document defines the complete data models for the digital wallet system, covering:

1. **API Layer** - Request/Response DTOs
2. **Event Store** - Event schemas and storage
3. **Saga Store** - Transaction coordination state
4. **State Machine** - In-memory balance representation

---

## 📡 API Layer Data Models

### Request DTOs

```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional
from datetime import datetime
import uuid


@dataclass
class TransferRequest:
    """
    Request payload for balance transfer API.
    
    POST /v1/wallet/balance_transfer
    """
    from_account: str          # Source wallet ID
    to_account: str            # Destination wallet ID  
    amount: str                # Amount as string (e.g., "100.00")
    currency: str              # ISO 4217 currency code (e.g., "USD")
    transaction_id: uuid.UUID  # Client-provided idempotency key
    
    def validate(self) -> None:
        """Validate request fields."""
        # Amount validation
        try:
            amount = Decimal(self.amount)
            if amount <= 0:
                raise ValueError("Amount must be positive")
            if amount.as_tuple().exponent < -2:
                raise ValueError("Amount cannot have more than 2 decimal places")
        except Exception as e:
            raise ValidationError(f"Invalid amount: {e}")
        
        # Account validation
        if self.from_account == self.to_account:
            raise ValidationError("Cannot transfer to same account")
        
        # Currency validation
        if self.currency not in SUPPORTED_CURRENCIES:
            raise ValidationError(f"Unsupported currency: {self.currency}")
    
    @property
    def amount_cents(self) -> int:
        """Convert string amount to integer cents for internal storage."""
        return int(Decimal(self.amount) * 100)


@dataclass
class BalanceQueryRequest:
    """Request payload for balance query."""
    account_id: str
```

### Response DTOs

```python
from dataclasses import dataclass
from typing import Optional
from datetime import datetime


@dataclass
class AccountBalance:
    """Balance information for an account."""
    account_id: str
    balance: str               # Formatted as string (e.g., "900.00")
    currency: str
    available_balance: str     # Balance minus pending debits
    pending_amount: str        # Reserved but not completed


@dataclass
class TransferResponse:
    """Response for successful transfer."""
    status: str                # "success" | "pending" | "failed"
    transaction_id: str
    from_account: AccountBalance
    to_account: AccountBalance
    transferred_amount: str
    currency: str
    timestamp: datetime
    
    @classmethod
    def success(cls, txn_id: str, from_acc: AccountBalance, 
                to_acc: AccountBalance, amount: str, currency: str):
        return cls(
            status="success",
            transaction_id=txn_id,
            from_account=from_acc,
            to_account=to_acc,
            transferred_amount=amount,
            currency=currency,
            timestamp=datetime.utcnow()
        )


@dataclass
class ErrorResponse:
    """Response for failed operations."""
    status: str = "error"
    error_code: str = ""
    message: str = ""
    transaction_id: Optional[str] = None
    trace_id: Optional[str] = None
    details: Optional[dict] = None


# Error codes
class ErrorCode:
    INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS"
    ACCOUNT_NOT_FOUND = "ACCOUNT_NOT_FOUND"
    DUPLICATE_TRANSACTION = "DUPLICATE_TRANSACTION"
    ACCOUNT_CLOSED = "ACCOUNT_CLOSED"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
```

---

## 📊 Event Store Data Models

### Event Base Schema

```python
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, Optional
from enum import Enum
import uuid


class EventType(Enum):
    """All event types in the system."""
    # Account lifecycle
    ACCOUNT_CREATED = "ACCOUNT_CREATED"
    ACCOUNT_CLOSED = "ACCOUNT_CLOSED"
    
    # Balance changes
    FUNDS_DEPOSITED = "FUNDS_DEPOSITED"
    FUNDS_WITHDRAWN = "FUNDS_WITHDRAWN"
    FUNDS_DEBITED = "FUNDS_DEBITED"
    FUNDS_CREDITED = "FUNDS_CREDITED"
    
    # Compensation
    DEBIT_REVERSED = "DEBIT_REVERSED"
    CREDIT_REVERSED = "CREDIT_REVERSED"


@dataclass
class Event:
    """
    Base event schema for event sourcing.
    
    All events are immutable once created.
    """
    event_id: str                          # Unique event identifier
    event_type: EventType                  # Type of event
    aggregate_id: str                      # Account ID (aggregate root)
    aggregate_type: str = "Account"        # Type of aggregate
    sequence: int = 0                      # Order within aggregate
    global_sequence: int = 0               # Global order (across all aggregates)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_bytes(self) -> bytes:
        """Serialize event for storage."""
        import json
        return json.dumps({
            'event_id': self.event_id,
            'event_type': self.event_type.value,
            'aggregate_id': self.aggregate_id,
            'aggregate_type': self.aggregate_type,
            'sequence': self.sequence,
            'global_sequence': self.global_sequence,
            'timestamp': self.timestamp.isoformat(),
            'data': self.data,
            'metadata': self.metadata
        }).encode('utf-8')
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'Event':
        """Deserialize event from storage."""
        import json
        d = json.loads(data.decode('utf-8'))
        return cls(
            event_id=d['event_id'],
            event_type=EventType(d['event_type']),
            aggregate_id=d['aggregate_id'],
            aggregate_type=d['aggregate_type'],
            sequence=d['sequence'],
            global_sequence=d['global_sequence'],
            timestamp=datetime.fromisoformat(d['timestamp']),
            data=d['data'],
            metadata=d['metadata']
        )
```

### Specific Event Types

```python
@dataclass
class AccountCreatedEvent(Event):
    """Event: New account created."""
    event_type: EventType = EventType.ACCOUNT_CREATED
    
    @classmethod
    def create(cls, account_id: str, initial_balance: int = 0, 
               currency: str = "USD", owner_id: str = None):
        return cls(
            event_id=str(uuid.uuid4()),
            aggregate_id=account_id,
            data={
                'initial_balance': initial_balance,
                'currency': currency,
                'owner_id': owner_id
            }
        )


@dataclass
class FundsDebitedEvent(Event):
    """Event: Funds debited from account (transfer out)."""
    event_type: EventType = EventType.FUNDS_DEBITED
    
    @classmethod
    def create(cls, account_id: str, amount: int, transaction_id: str,
               destination_account: str, saga_id: str = None):
        return cls(
            event_id=str(uuid.uuid4()),
            aggregate_id=account_id,
            data={
                'amount': amount,
                'transaction_id': transaction_id,
                'destination_account': destination_account,
                'saga_id': saga_id
            }
        )


@dataclass
class FundsCreditedEvent(Event):
    """Event: Funds credited to account (transfer in)."""
    event_type: EventType = EventType.FUNDS_CREDITED
    
    @classmethod
    def create(cls, account_id: str, amount: int, transaction_id: str,
               source_account: str, saga_id: str = None):
        return cls(
            event_id=str(uuid.uuid4()),
            aggregate_id=account_id,
            data={
                'amount': amount,
                'transaction_id': transaction_id,
                'source_account': source_account,
                'saga_id': saga_id
            }
        )


@dataclass
class DebitReversedEvent(Event):
    """Event: Debit reversed (compensation)."""
    event_type: EventType = EventType.DEBIT_REVERSED
    
    @classmethod
    def create(cls, account_id: str, amount: int, 
               original_transaction_id: str, saga_id: str, reason: str):
        return cls(
            event_id=str(uuid.uuid4()),
            aggregate_id=account_id,
            data={
                'amount': amount,
                'original_transaction_id': original_transaction_id,
                'saga_id': saga_id,
                'reason': reason
            }
        )
```

### Event Storage Schema (SQL)

```sql
-- Event log table (append-only)
CREATE TABLE events (
    -- Identifiers
    event_id UUID PRIMARY KEY,
    global_sequence BIGSERIAL UNIQUE,  -- Global ordering
    
    -- Aggregate info
    aggregate_id VARCHAR(64) NOT NULL,
    aggregate_type VARCHAR(32) NOT NULL DEFAULT 'Account',
    sequence BIGINT NOT NULL,          -- Per-aggregate sequence
    
    -- Event data
    event_type VARCHAR(32) NOT NULL,
    data JSONB NOT NULL,
    metadata JSONB DEFAULT '{}',
    
    -- Timestamps
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    UNIQUE (aggregate_id, sequence)    -- No gaps in aggregate sequence
);

-- Indexes for efficient queries
CREATE INDEX idx_events_aggregate ON events(aggregate_id, sequence);
CREATE INDEX idx_events_type ON events(event_type);
CREATE INDEX idx_events_timestamp ON events(timestamp);
CREATE INDEX idx_events_global_seq ON events(global_sequence);

-- Event log is append-only - prevent updates/deletes
CREATE RULE no_update_events AS ON UPDATE TO events DO INSTEAD NOTHING;
CREATE RULE no_delete_events AS ON DELETE TO events DO INSTEAD NOTHING;
```

### Binary Event Log Format (for Local Storage)

```
┌────────────────────────────────────────────────────────────────┐
│                 BINARY EVENT LOG FORMAT                         │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Each event record:                                            │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │  Offset  │  Size   │  Field                             │  │
│   ├──────────┼─────────┼────────────────────────────────────┤  │
│   │  0       │  4      │  Record length (uint32)            │  │
│   │  4       │  8      │  Global sequence (uint64)          │  │
│   │  12      │  8      │  Timestamp (unix nanos, uint64)    │  │
│   │  20      │  2      │  Event type (uint16)               │  │
│   │  22      │  4      │  Aggregate ID length (uint32)      │  │
│   │  26      │  N      │  Aggregate ID (string)             │  │
│   │  26+N    │  4      │  Data length (uint32)              │  │
│   │  30+N    │  M      │  Data (JSON bytes)                 │  │
│   │  30+N+M  │  4      │  CRC32 checksum                    │  │
│   └─────────────────────────────────────────────────────────┘  │
│                                                                 │
│   File structure:                                               │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │  [Header: 64 bytes]                                     │  │
│   │  [Event 1]                                              │  │
│   │  [Event 2]                                              │  │
│   │  [Event 3]                                              │  │
│   │  ...                                                    │  │
│   │  [Event N]                                              │  │
│   └─────────────────────────────────────────────────────────┘  │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

```python
import struct
import zlib

class EventLogFormat:
    """Binary format for local event log."""
    
    HEADER_SIZE = 64
    RECORD_HEADER_FORMAT = ">IQHHI"  # length, seq, timestamp, type, agg_len
    RECORD_HEADER_SIZE = struct.calcsize(RECORD_HEADER_FORMAT)
    
    @staticmethod
    def serialize_event(event: Event) -> bytes:
        """Serialize event to binary format."""
        aggregate_bytes = event.aggregate_id.encode('utf-8')
        data_bytes = json.dumps(event.data).encode('utf-8')
        
        # Build record body
        body = struct.pack(
            ">QHI",
            int(event.timestamp.timestamp() * 1e9),  # nanos
            event.event_type.value,
            len(aggregate_bytes)
        )
        body += aggregate_bytes
        body += struct.pack(">I", len(data_bytes))
        body += data_bytes
        
        # Add CRC
        crc = zlib.crc32(body)
        body += struct.pack(">I", crc)
        
        # Prepend length and sequence
        record = struct.pack(">IQ", len(body), event.global_sequence)
        record += body
        
        return record
    
    @staticmethod
    def deserialize_event(data: bytes) -> Event:
        """Deserialize event from binary format."""
        offset = 0
        
        # Read length and sequence
        length, global_seq = struct.unpack_from(">IQ", data, offset)
        offset += 12
        
        # Read timestamp, type, aggregate length
        timestamp_ns, event_type, agg_len = struct.unpack_from(
            ">QHI", data, offset
        )
        offset += 14
        
        # Read aggregate ID
        aggregate_id = data[offset:offset + agg_len].decode('utf-8')
        offset += agg_len
        
        # Read data length and data
        data_len = struct.unpack_from(">I", data, offset)[0]
        offset += 4
        event_data = json.loads(data[offset:offset + data_len])
        offset += data_len
        
        # Verify CRC
        stored_crc = struct.unpack_from(">I", data, offset)[0]
        calculated_crc = zlib.crc32(data[12:offset])
        if stored_crc != calculated_crc:
            raise CorruptedEventError("CRC mismatch")
        
        return Event(
            event_id="",  # Will be set from data
            event_type=EventType(event_type),
            aggregate_id=aggregate_id,
            global_sequence=global_seq,
            timestamp=datetime.fromtimestamp(timestamp_ns / 1e9),
            data=event_data
        )
```

---

## 🔄 Saga Store Data Models

### Saga State Machine

```python
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


class SagaStatus(Enum):
    """Saga lifecycle states."""
    CREATED = "CREATED"           # Initial state
    STEP_1_PENDING = "STEP_1_PENDING"
    STEP_1_COMPLETED = "STEP_1_COMPLETED"
    STEP_2_PENDING = "STEP_2_PENDING"
    STEP_2_COMPLETED = "STEP_2_COMPLETED"
    COMPLETED = "COMPLETED"       # All steps done
    COMPENSATING = "COMPENSATING" # Rollback in progress
    COMPENSATED = "COMPENSATED"   # Rollback complete
    FAILED = "FAILED"             # Unrecoverable failure


@dataclass
class SagaStep:
    """Individual step in a saga."""
    step_id: str
    step_order: int
    action_type: str           # "DEBIT" | "CREDIT"
    partition: int
    account_id: str
    amount: int
    status: str = "PENDING"    # PENDING | COMPLETED | FAILED | COMPENSATED
    event_id: Optional[str] = None
    error: Optional[str] = None
    executed_at: Optional[datetime] = None
    compensated_at: Optional[datetime] = None


@dataclass
class TransferSaga:
    """
    Saga for coordinating cross-partition transfers.
    
    Stored in PostgreSQL for durability and recovery.
    """
    saga_id: str                     # Same as transaction_id
    status: SagaStatus
    
    # Transfer details
    from_account: str
    to_account: str
    amount: int                      # In cents
    currency: str
    
    # Partition mapping
    from_partition: int
    to_partition: int
    
    # Steps
    steps: List[SagaStep] = field(default_factory=list)
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    retry_count: int = 0
    
    @classmethod
    def create_transfer_saga(cls, txn_id: str, from_acc: str, to_acc: str,
                             amount: int, from_part: int, to_part: int) -> 'TransferSaga':
        """Factory method for transfer saga."""
        saga = cls(
            saga_id=txn_id,
            status=SagaStatus.CREATED,
            from_account=from_acc,
            to_account=to_acc,
            amount=amount,
            currency="USD",
            from_partition=from_part,
            to_partition=to_part
        )
        
        # Define steps
        saga.steps = [
            SagaStep(
                step_id=f"{txn_id}_debit",
                step_order=1,
                action_type="DEBIT",
                partition=from_part,
                account_id=from_acc,
                amount=amount
            ),
            SagaStep(
                step_id=f"{txn_id}_credit",
                step_order=2,
                action_type="CREDIT",
                partition=to_part,
                account_id=to_acc,
                amount=amount
            )
        ]
        
        return saga
```

### Saga Store SQL Schema

```sql
-- Saga table
CREATE TABLE sagas (
    saga_id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    
    -- Transfer details
    from_account VARCHAR(64) NOT NULL,
    to_account VARCHAR(64) NOT NULL,
    amount BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    
    -- Partition info
    from_partition INT NOT NULL,
    to_partition INT NOT NULL,
    
    -- Metadata
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    error TEXT,
    retry_count INT DEFAULT 0,
    
    -- Indexes
    INDEX idx_saga_status (status),
    INDEX idx_saga_created (created_at),
    INDEX idx_saga_incomplete (status) WHERE status NOT IN ('COMPLETED', 'COMPENSATED', 'FAILED')
);

-- Saga steps table
CREATE TABLE saga_steps (
    step_id UUID PRIMARY KEY,
    saga_id UUID NOT NULL REFERENCES sagas(saga_id),
    step_order INT NOT NULL,
    
    -- Step details
    action_type VARCHAR(16) NOT NULL,
    partition INT NOT NULL,
    account_id VARCHAR(64) NOT NULL,
    amount BIGINT NOT NULL,
    
    -- Status
    status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    event_id UUID,
    error TEXT,
    
    -- Timestamps
    executed_at TIMESTAMPTZ,
    compensated_at TIMESTAMPTZ,
    
    -- Ordering
    UNIQUE (saga_id, step_order)
);

-- Recovery query: Find incomplete sagas
CREATE VIEW incomplete_sagas AS
SELECT s.*, 
       array_agg(ss ORDER BY ss.step_order) as steps
FROM sagas s
LEFT JOIN saga_steps ss ON s.saga_id = ss.saga_id
WHERE s.status NOT IN ('COMPLETED', 'COMPENSATED', 'FAILED')
GROUP BY s.saga_id;
```

---

## 💾 State Machine Data Models

### In-Memory State

```python
from dataclasses import dataclass, field
from typing import Dict, Set
from datetime import datetime
from threading import RLock


@dataclass
class AccountState:
    """
    In-memory representation of account state.
    
    Derived from events, not persisted directly.
    """
    account_id: str
    balance: int = 0              # In cents
    reserved_balance: int = 0     # Pending debits
    currency: str = "USD"
    status: str = "ACTIVE"        # ACTIVE | CLOSED | FROZEN
    created_at: datetime = None
    last_updated: datetime = None
    version: int = 0              # Last applied event sequence
    
    @property
    def available_balance(self) -> int:
        """Balance available for new transactions."""
        return self.balance - self.reserved_balance


class StateMachine:
    """
    In-memory state machine for a partition.
    
    Rebuilt from event log on startup.
    Thread-safe for concurrent reads.
    """
    
    def __init__(self, partition_id: int):
        self.partition_id = partition_id
        self.accounts: Dict[str, AccountState] = {}
        self.processed_transactions: Set[str] = set()  # For idempotency
        self.last_sequence: int = 0
        self._lock = RLock()
    
    def apply_event(self, event: Event) -> None:
        """Apply event to update state."""
        with self._lock:
            account_id = event.aggregate_id
            
            # Initialize account if needed
            if account_id not in self.accounts:
                if event.event_type != EventType.ACCOUNT_CREATED:
                    raise InvalidEventError(
                        f"First event for {account_id} must be ACCOUNT_CREATED"
                    )
                self.accounts[account_id] = AccountState(account_id=account_id)
            
            account = self.accounts[account_id]
            
            # Apply based on event type
            if event.event_type == EventType.ACCOUNT_CREATED:
                account.balance = event.data.get('initial_balance', 0)
                account.currency = event.data.get('currency', 'USD')
                account.created_at = event.timestamp
                
            elif event.event_type == EventType.FUNDS_DEPOSITED:
                account.balance += event.data['amount']
                
            elif event.event_type == EventType.FUNDS_DEBITED:
                account.balance -= event.data['amount']
                txn_id = event.data.get('transaction_id')
                if txn_id:
                    self.processed_transactions.add(txn_id)
                    
            elif event.event_type == EventType.FUNDS_CREDITED:
                account.balance += event.data['amount']
                txn_id = event.data.get('transaction_id')
                if txn_id:
                    self.processed_transactions.add(txn_id)
                    
            elif event.event_type == EventType.DEBIT_REVERSED:
                account.balance += event.data['amount']  # Reverse the debit
                
            elif event.event_type == EventType.ACCOUNT_CLOSED:
                account.status = "CLOSED"
            
            # Update metadata
            account.last_updated = event.timestamp
            account.version = event.sequence
            self.last_sequence = event.global_sequence
    
    def get_balance(self, account_id: str) -> int:
        """Get current balance for account."""
        with self._lock:
            account = self.accounts.get(account_id)
            return account.balance if account else 0
    
    def is_processed(self, transaction_id: str) -> bool:
        """Check if transaction was already processed (idempotency)."""
        with self._lock:
            return transaction_id in self.processed_transactions
    
    def get_state_snapshot(self) -> Dict[str, AccountState]:
        """Get copy of current state for backup/debugging."""
        with self._lock:
            return {k: AccountState(**v.__dict__) for k, v in self.accounts.items()}
```

---

## 📊 Data Model Relationships

```
┌────────────────────────────────────────────────────────────────┐
│                    DATA MODEL RELATIONSHIPS                     │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────┐                                               │
│   │  API Layer  │                                               │
│   │ ─────────── │                                               │
│   │ TransferReq │─────────────────────────────────┐            │
│   │ TransferRes │                                 │            │
│   └─────────────┘                                 │            │
│         │                                         │            │
│         ▼                                         ▼            │
│   ┌─────────────┐                          ┌─────────────┐     │
│   │ Saga Store  │                          │ Event Store │     │
│   │ ─────────── │                          │ ─────────── │     │
│   │ Saga        │───creates──────────────► │ Event       │     │
│   │ SagaStep    │                          │             │     │
│   └─────────────┘                          └─────────────┘     │
│         │                                         │            │
│         │                                         │            │
│         │                                         ▼            │
│         │                                  ┌─────────────┐     │
│         │                                  │State Machine│     │
│         │                                  │ ─────────── │     │
│         └──────────reads state from───────►│AccountState │     │
│                                            │             │     │
│                                            └─────────────┘     │
│                                                                 │
│   Flow:                                                         │
│   1. API receives TransferRequest                              │
│   2. Saga created to coordinate transaction                    │
│   3. Each saga step produces Events                            │
│   4. Events applied to StateMachine                            │
│   5. StateMachine provides data for TransferResponse          │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

---

## 📚 Next Steps

See the implementation details:

→ **[LLD: Implementation Snippets](./02-implementation-snippets.md)**

