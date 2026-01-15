# Digital Wallet - TCC (Try-Confirm-Cancel) Pattern

> Based on **"System Design Interview Vol. 2"** - Chapter 12: Digital Wallet

This implementation demonstrates a production-grade TCC distributed transaction pattern for a digital wallet system supporting cross-wallet balance transfers.

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Key Concepts from HLD](#key-concepts-from-hld)
4. [TCC Pattern Explained](#tcc-pattern-explained)
5. [Component Deep Dive](#component-deep-dive)
6. [Data Models](#data-models)
7. [Transaction Flow](#transaction-flow)
8. [Failure Handling & Recovery](#failure-handling--recovery)
9. [Running the Demo](#running-the-demo)

---

## Overview

### Problem Statement

Design a digital wallet backend supporting:
- **Balance transfer** between two wallets
- **1 million TPS** throughput
- **99.99% availability**
- **Transactional guarantees** (ACID)
- **Reproducibility** (audit trail for balance reconstruction)

### Solution: TCC Pattern

TCC (Try-Confirm-Cancel) is a distributed transaction pattern where:

1. **TRY**: Reserve resources (tentative operations)
2. **CONFIRM**: Finalize all reservations (commit)
3. **CANCEL**: Roll back all reservations (abort)

Unlike 2PC, TCC doesn't hold locks during the prepare phase - it uses business-level reservations (frozen funds) instead.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         API Gateway                             │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      TCC Coordinator                            │
│  ┌─────────────────┐  ┌─────────────────┐  ┌────────────────┐  │
│  │ Transaction DB  │  │ Phase Status DB │  │ Idempotency    │  │
│  │ (txn_id→TxnObj) │  │ (per-participant│  │ Index          │  │
│  │                 │  │  state tracking)│  │ (dedup)        │  │
│  └─────────────────┘  └─────────────────┘  └────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
           │                    │                    │
           ▼                    ▼                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Partition Locator                           │
│         hash(wallet_id) % num_partitions → partition            │
└─────────────────────────────────────────────────────────────────┘
           │                    │                    │
           ▼                    ▼                    ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│   Partition 0   │  │   Partition 1   │  │   Partition 2   │
│  ┌───────────┐  │  │  ┌───────────┐  │  │  ┌───────────┐  │
│  │  Wallets  │  │  │  │  Wallets  │  │  │  │  Wallets  │  │
│  ├───────────┤  │  │  ├───────────┤  │  │  ├───────────┤  │
│  │Reservations│ │  │  │Reservations│ │  │  │Reservations│ │
│  └───────────┘  │  │  └───────────┘  │  │  └───────────┘  │
└─────────────────┘  └─────────────────┘  └─────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Ledger Service                              │
│         (Append-only audit trail for reproducibility)           │
└─────────────────────────────────────────────────────────────────┘
```

---

## Key Concepts from HLD

### 1. Sharding/Partitioning

> "To distribute the key-value data among n partitions, we could calculate the hash value of the key and divide it by n."

Each wallet belongs to exactly one partition. Transfers between wallets may span partitions, requiring distributed transactions.

```python
partition_index = hash(wallet_id) % num_partitions
```

### 2. Balance Separation: Available vs Frozen

```python
@dataclass
class Wallet:
    wallet_id: str
    available_balance: Decimal  # Can be spent
    frozen_balance: Decimal     # Reserved by in-flight transactions
```

- **Available**: Funds that can be transferred
- **Frozen**: Funds locked by TRY phase, awaiting CONFIRM/CANCEL

This prevents double-spending without blocking other transactions.

### 3. Phase Status Table

> "Saga coordinator creates a record in the phase status table to trace the status of a transaction."

The Phase Status Table tracks each participant's state independently:

```python
@dataclass
class ParticipantPhase:
    participant_id: str       # Wallet ID
    txn_id: str               # Transaction ID
    role: ParticipantRole     # DEBIT or CREDIT
    partition_id: str         # Which partition
    reservation_id: str       # Reference to reservation
    status: ParticipantStatus # PENDING→TRIED→CONFIRMED
```

This is **critical for recovery** - knowing exactly which participants succeeded after a crash.

### 4. Idempotency

All operations are idempotent:
- Same `idempotency_key` returns same transaction
- Same `reservation_id` to `confirm/cancel` is safe to retry
- Ledger rejects duplicate `txn_id` entries

### 5. Reproducibility

> "We would like to design a system with reproducibility, meaning we could always reconstruct historical balance by replaying the data from the very beginning."

The `LedgerService` provides an append-only audit trail:

```python
def reconstruct_balance(self, wallet_id: str, initial_balance: Decimal) -> Decimal:
    balance = initial_balance
    for entry in self.entries:
        if entry.from_wallet == wallet_id:
            balance -= entry.amount
        if entry.to_wallet == wallet_id:
            balance += entry.amount
    return balance
```

---

## TCC Pattern Explained

### Why TCC vs 2PC?

| Aspect | 2PC | TCC |
|--------|-----|-----|
| Lock Duration | Holds DB locks during prepare | Uses business-level reservations |
| Blocking | Coordinator failure blocks all | Reservations have TTL, auto-expire |
| Complexity | Database-level | Application-level |
| Performance | Lower (lock contention) | Higher (no blocking locks) |

### TCC Phases

#### Phase 1: TRY

Reserve resources without finalizing:

```
DEBIT TRY:
  - Check: available_balance >= amount
  - Action: available -= amount, frozen += amount
  - Create: Reservation with TTL

CREDIT TRY:
  - Check: wallet exists
  - Action: None (just record intent)
  - Create: Reservation with TTL
```

#### Phase 2: CONFIRM (on success)

Finalize all reservations:

```
DEBIT CONFIRM:
  - Action: frozen -= amount (money already left available)

CREDIT CONFIRM:
  - Action: available += amount (money arrives)
```

#### Phase 3: CANCEL (on failure)

Roll back all reservations:

```
DEBIT CANCEL:
  - Action: frozen -= amount, available += amount (restore)

CREDIT CANCEL:
  - Action: None (no balance was changed)
```

---

## Component Deep Dive

### 1. `models.py` - Domain Models

Contains all data structures:

- **Enums**: `TxnStatus`, `ParticipantStatus`, `ReservationStatus`
- **Wallet Models**: `Wallet`, `Reservation`
- **Coordinator Models**: `TransferTxn`, `ParticipantPhase`, `PhaseStatusRecord`
- **Ledger Models**: `LedgerEntry`

### 2. `wallet_partition.py` - Wallet Partition Service

Each partition is an independent service handling:
- `try_debit()`: Freeze funds
- `try_credit()`: Record credit intent
- `confirm()`: Finalize reservation
- `cancel()`: Roll back reservation
- `expire_old_reservations()`: TTL cleanup

Key design:
```python
# Reservations keyed by reservation_id, NOT txn_id
self.reservations: dict[str, Reservation] = {}

# Index for idempotency: (txn_id:wallet_id) -> reservation_id
self.txn_reservation_index: dict[str, str] = {}
```

### 3. `partition_locator.py` - Sharding Router

Routes operations to correct partition:
```python
def get_partition(self, wallet_id: str) -> WalletPartition:
    idx = hash(wallet_id) % self.num_partitions
    return self.partitions[idx]
```

In production, this would use:
- ZooKeeper for partition configuration
- Consistent hashing for rebalancing

### 4. `orchestrator.py` - TCC Coordinator

The brain of the system:
1. Receives transfer requests
2. Initializes Phase Status Record
3. Executes TRY on all participants
4. On success: CONFIRM all
5. On failure: CANCEL all
6. Posts to ledger
7. Handles recovery

### 5. `ledger_service.py` - Audit Trail

Append-only ledger for:
- Audit compliance
- Balance reconstruction
- External reconciliation

---

## Data Models

### Transaction State Machine

```
INITIATED ─────► TRYING ─────► TRIED ─────► CONFIRMING ─────► CONFIRMED
                   │              │              │
                   ▼              ▼              ▼
              CANCELLING ◄───────┴──────────────┘
                   │
                   ▼
              CANCELLED
```

### Reservation State Machine

```
RESERVED ─────► CONFIRMED
    │
    ├─────► CANCELLED
    │
    └─────► EXPIRED (TTL)
```

### Participant Phase State Machine

```
PENDING ─► TRYING ─► TRIED ─► CONFIRMING ─► CONFIRMED
              │         │          │
              ▼         ▼          ▼
         TRY_FAILED  CANCELLING ◄──┘
                         │
                         ▼
                    CANCELLED
```

---

## Transaction Flow

### Successful Transfer: Alice → Bob ($1000)

```mermaid
sequenceDiagram
    participant Client
    participant Coordinator
    participant PhaseDB
    participant PartitionA as Partition(Alice)
    participant PartitionB as Partition(Bob)
    participant Ledger

    Client->>Coordinator: POST /transfer {from: Alice, to: Bob, $1000}
    
    Note over Coordinator: Initialize Phase Status
    Coordinator->>PhaseDB: Create record (TRYING)
    
    rect rgb(200, 230, 200)
        Note over Coordinator: TRY PHASE
        Coordinator->>PartitionA: try_debit(txn, Alice, $1000)
        PartitionA-->>Coordinator: reservation_id_A
        Coordinator->>PhaseDB: Update Alice.status = TRIED
        
        Coordinator->>PartitionB: try_credit(txn, Bob, $1000)
        PartitionB-->>Coordinator: reservation_id_B
        Coordinator->>PhaseDB: Update Bob.status = TRIED
    end
    
    Coordinator->>PhaseDB: Update overall = TRIED
    
    rect rgb(200, 200, 230)
        Note over Coordinator: CONFIRM PHASE
        Coordinator->>PartitionA: confirm(reservation_id_A)
        PartitionA-->>Coordinator: OK
        Coordinator->>PhaseDB: Update Alice.status = CONFIRMED
        
        Coordinator->>PartitionB: confirm(reservation_id_B)
        PartitionB-->>Coordinator: OK
        Coordinator->>PhaseDB: Update Bob.status = CONFIRMED
    end
    
    Coordinator->>Ledger: post_transfer(txn)
    Coordinator->>PhaseDB: Update overall = CONFIRMED
    
    Coordinator-->>Client: 200 OK {status: CONFIRMED}
```

### Failed Transfer (Insufficient Funds)

```mermaid
sequenceDiagram
    participant Client
    participant Coordinator
    participant PartitionA as Partition(Alice)
    participant PartitionB as Partition(Bob)

    Client->>Coordinator: POST /transfer {from: Alice, to: Bob, $999999}
    
    rect rgb(255, 200, 200)
        Note over Coordinator: TRY PHASE
        Coordinator->>PartitionA: try_debit(txn, Alice, $999999)
        PartitionA-->>Coordinator: None (insufficient funds)
    end
    
    Note over Coordinator: TRY failed - no CANCEL needed (nothing reserved)
    
    Coordinator-->>Client: 400 {status: CANCELLED}
```

---

## Failure Handling & Recovery

### Scenario 1: TRY Fails

If any TRY fails, CANCEL all successful reservations:

```python
if not try_success:
    txn.status = TxnStatus.CANCELLING
    self._execute_cancel_phase(txn, phase_record)
    txn.status = TxnStatus.CANCELLED
```

### Scenario 2: CONFIRM Fails (Crash Recovery)

The recovery job handles incomplete transactions:

```python
def run_recovery(self):
    for txn_id, phase_record in self.phase_status_db.items():
        if phase_record.needs_confirm_recovery():
            # Retry CONFIRM for all TRIED participants
            self._execute_confirm_phase(txn, phase_record)
        
        elif phase_record.needs_cancel_recovery():
            # Retry CANCEL for all participants
            self._execute_cancel_phase(txn, phase_record)
```

### Scenario 3: TTL Expiry

Reservations that aren't confirmed/cancelled within TTL auto-expire:

```python
def expire_old_reservations(self):
    for reservation in self.reservations.values():
        if reservation.is_expired():
            # Return frozen funds to available
            if reservation.is_debit:
                wallet.frozen_balance -= reservation.amount
                wallet.available_balance += reservation.amount
            reservation.status = ReservationStatus.EXPIRED
```

---

## Running the Demo

```bash
cd backend/zzzz/concepts/wallet_tcc_2pc_docs/src/tcc
python main.py
```

### Demo Scenarios

1. **Successful Transfer**: Alice → Bob, $1000
2. **Insufficient Funds**: Alice → Charlie, $999999 (fails)
3. **Idempotency**: Duplicate request with same key
4. **Confirm Failure + Recovery**: Simulated crash during confirm
5. **Multi-Partition Transfer**: Cross-partition operation
6. **Phase Status Inspection**: View internal state
7. **Reservation Expiry**: TTL-based cleanup

### Expected Output

```
╔══════════════════════════════════════════════════════════════════════════╗
║                    DIGITAL WALLET - TCC PATTERN DEMO                      ║
╚══════════════════════════════════════════════════════════════════════════╝

🚀 Initializing system...
[PartitionLocator] Initialized partition P0
[PartitionLocator] Initialized partition P1
[PartitionLocator] Initialized partition P2

📝 Creating wallets...
[Partition-P2] Created wallet Alice with balance 10000
[Partition-P0] Created wallet Bob with balance 5000
...

# DEMO 1: Successful Transfer (A -> B, $1000)
======================================================================
[Coordinator] EXECUTE_TRANSFER txn=abc12345...
[Partition-P2] TRY_DEBIT txn=abc12345... wallet=Alice amount=1000
[Partition-P2] TRY_DEBIT success, reservation=def67890... frozen=1000
...
✅ Result: TransferTxn(id=abc12345..., Alice->Bob, amount=1000 USD, status=CONFIRMED)
```

---

## Production Considerations

### Not Covered in This Demo

1. **Persistent Storage**: Uses in-memory dicts (use PostgreSQL/Redis in prod)
2. **Distributed Coordinator**: Single coordinator (use Raft consensus for HA)
3. **Message Queues**: Direct calls (use Kafka/RabbitMQ for async)
4. **Monitoring**: No metrics (add Prometheus/Datadog)
5. **Rate Limiting**: No throttling (add per-wallet limits)

### Performance Optimizations from HLD

1. **Event Sourcing**: Store events, not state (faster writes)
2. **CQRS**: Separate read/write paths
3. **Local Execution**: mmap for fast disk access
4. **Raft Replication**: Leader-based replication for consistency

---

## References

- [System Design Interview Vol. 2 - Chapter 12: Digital Wallet](file://12_Digital_Wallet.pdf)
- [Saga Pattern](https://www.cs.cornell.edu/andru/cs711/2002fa/reading/sagas.pdf)
- [TCC Transaction Pattern](https://www.atomikos.com/Documentation/TccForTransactionProcessing)
- [Martin Kleppmann - Designing Data-Intensive Applications](https://dataintensive.net/)

