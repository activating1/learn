# Low-Level Design (LLD) — Wallet-to-Wallet Money Movement using 2PC and TCC
**Practical, implementation-ready LLD with schemas, APIs, state machines, sequence flows, failure handling, and background jobs**

---

## Contents
1. [Scope & Assumptions](#1-scope--assumptions)
2. [Core Requirements](#2-core-requirements)
3. [Common Domain Model (both approaches)](#3-common-domain-model-both-approaches)
4. [LLD for 2PC (Two-Phase Commit)](#4-lld-for-2pc-two-phase-commit)
   - [Components](#components)
   - [State Machine](#state-machine)
   - [APIs](#apis)
   - [Participant Storage & Locks](#participant-storage--locks)
   - [Sequence Flow](#sequence-flow)
   - [Failure Matrix (2PC)](#failure-matrix-2pc)
5. [LLD for TCC (Try–Confirm–Cancel)](#5-lld-for-tcc-tryconfirmcancel)
   - [Components](#components-1)
   - [State Machine](#state-machine-1)
   - [DB Schemas](#db-schemas)
   - [APIs](#apis-1)
   - [Sequence Flow](#sequence-flow-1)
   - [Recovery & Cleanup Jobs](#recovery--cleanup-jobs)
   - [Failure Matrix (TCC)](#failure-matrix-tcc)
6. [Cross-cutting Concerns](#6-cross-cutting-concerns)
7. [Operational Playbook](#7-operational-playbook)
8. [Implementation Notes](#8-implementation-notes)

---

## 1) Scope & Assumptions
We design wallet-to-wallet transfers in a distributed system:
- Wallet balances stored in DB (sharded)
- Ledger is the source of truth (append-only)
- Services may crash, restart, and calls may be retried
- Network partitions and timeouts occur
- Clients may retry same transfer request

**Money representation:** integer in minor units (paise)

---

## 2) Core Requirements

### Functional
- Transfer amount from wallet A to wallet B
- Provide transaction status to clients
- Preserve correctness (no double spend, no money loss/creation)

### Non-functional
- Handle partial failures
- Idempotency: repeated calls must be safe
- Consistency: ledger and balances must converge
- High availability, scalability to millions/billions
- Auditability (ledger + immutable logs)
- Observability and reconciliation

---

## 3) Common Domain Model (both approaches)

### Tables

#### `wallet`
| field | type | note |
|------|------|------|
| wallet_id | uuid | PK |
| user_id | uuid | owner |
| currency | varchar | |
| available_balance | bigint | in paise |
| frozen_balance | bigint | only TCC |
| status | enum | ACTIVE/FROZEN/CLOSED |
| version | int | optimistic lock |
| updated_at | timestamp | |

**Invariants**
- available_balance ≥ 0
- available_balance + frozen_balance = total_balance (optional model)

---

#### `transfer_transaction`
| field | type | note |
|------|------|------|
| txn_id | uuid | PK / idempotency key |
| from_wallet | uuid | |
| to_wallet | uuid | |
| amount | bigint | |
| status | enum | differs per approach |
| retry_count | int | |
| error_code | varchar | |
| created_at | timestamp | |
| updated_at | timestamp | |

---

#### `ledger_entry` (immutable)
| field | type |
|------|------|
| entry_id | uuid (PK) |
| txn_id | uuid (unique) |
| wallet_id | uuid |
| direction | enum DEBIT/CREDIT |
| amount | bigint |
| balance_before | bigint |
| balance_after | bigint |
| status | enum PENDING/POSTED/REVERSED |
| created_at | timestamp |

**Ledger is source of truth**  
Balances can be derived; stored balances are performance optimizations.

---

### Core API (same for both)
`POST /wallet/transfer`
```json
{
  "txn_id": "uuid",
  "from_wallet": "A",
  "to_wallet": "B",
  "amount": 10000
}
```

Response:
```json
{
  "txn_id": "uuid",
  "status": "PROCESSING"
}
```

`GET /wallet/transfer/{txn_id}`
returns status + details.

---

## 4) LLD for 2PC (Two-Phase Commit)

### Components
- **Transfer Coordinator Service**
- **Wallet Participant Service(s)**
- **Ledger Participant Service**
- (Optional) Notification service (async)

**Coordinator DB** stores transaction state.

---

### State Machine
`transfer_transaction.status`:
- INITIATED
- PREPARING
- PREPARED
- COMMITTING
- COMMITTED
- ABORTING
- ABORTED
- UNKNOWN (needs recovery/probing)

---

### APIs
Coordinator:
- `POST /transfer/start`
- `GET /transfer/{txn_id}`

Participants (Wallet, Ledger):
- `POST /participant/prepare`
- `POST /participant/commit`
- `POST /participant/abort`
- `GET /participant/txn/{txn_id}` (for recovery probing)

---

### Participant Storage & Locks

#### `participant_txn_log`
| txn_id | state | payload | updated_at |
|-------|-------|---------|------------|

State: PREPARED/COMMITTED/ABORTED

Participants must:
- lock wallet rows during PREPARED
- write durable prepare log before responding YES
- on commit, apply delta and release lock
- on abort, release lock

---

### Sequence Flow

#### Phase 1: Prepare
1. Coordinator inserts txn (INITIATED → PREPARING)
2. Coordinator calls:
   - Wallet(A).prepare(-amount)
   - Wallet(B).prepare(+amount)
   - Ledger.prepare(pending entry)
3. If all YES → txn PREPARED
4. Else → ABORT

#### Phase 2: Commit
1. Coordinator sets COMMITTING
2. send commit to all participants
3. if all commit → COMMITTED

---

### Failure Matrix (2PC)

| Failure | When | Result | Why it’s hard |
|--------|------|--------|---------------|
| Coordinator crash | after PREPARED | participants hold locks | blocking problem |
| Network partition | during COMMIT | partial commit possible | coordinator may not know outcome |
| Participant crash | after PREPARE | lock held until recovery | availability loss |
| Lost ACK | after COMMIT | retries can duplicate without idempotency | requires perfect idempotency |
| High load | normal operation | lock contention | throughput collapse |

**Operational note:**  
2PC correctness is good, but the availability/blocking risk makes it unsuitable for high-scale wallet services.

---

## 5) LLD for TCC (Try–Confirm–Cancel)

### Components
- **Transfer Orchestrator**
- **Wallet Service (A side)**
- **Wallet Service (B side)** (or same service but different shard)
- **Ledger Service**
- **Event Bus / Outbox Publisher** (recommended)
- **Recovery Scheduler**
- **Reservation Expiry Cleaner**
- **Reconciliation Worker**

---

### State Machine
`transfer_transaction.status`:
- INITIATED
- TRYING
- TRIED
- CONFIRMING
- CONFIRMED
- CANCELLING
- CANCELLED
- FAILED
- EXPIRED

---

### DB Schemas

#### `wallet_reservation`
| field | type | note |
|------|------|------|
| reservation_id | uuid PK | |
| txn_id | uuid UNIQUE | idempotency |
| wallet_id | uuid | |
| amount | bigint | |
| type | enum DEBIT_HOLD/CREDIT_HOLD | |
| status | enum TRIED/CONFIRMED/CANCELLED | |
| expires_at | timestamp | |
| created_at | timestamp | |
| updated_at | timestamp | |

---

### APIs

Wallet service:
- `POST /wallet/try-debit`
- `POST /wallet/try-credit`
- `POST /wallet/confirm`
- `POST /wallet/cancel`

Ledger service:
- `POST /ledger/post-transfer` (idempotent via txn_id)

Orchestrator:
- `POST /transfer/start`
- `GET /transfer/{txn_id}`

---

### Sequence Flow

#### TRY
1. Orchestrator creates txn row: TRYING
2. Call Wallet(A).try_debit(txn_id)
   - atomic DB transaction:
     - check available >= amount
     - create reservation(txn_id)
     - available -= amount, frozen += amount
3. Call Wallet(B).try_credit(txn_id)
   - create credit reservation (pending credit)

If either try fails:
- Orchestrator cancels whatever succeeded

#### CONFIRM
4. Orchestrator sets CONFIRMING
5. Wallet(A).confirm(txn_id)
   - frozen -= amount, reservation status CONFIRMED
6. Wallet(B).confirm(txn_id)
   - available += amount, reservation status CONFIRMED
7. Ledger.post(txn_id) (idempotent)
8. Orchestrator marks txn CONFIRMED

---

### Recovery & Cleanup Jobs

#### Recovery Scheduler (every 30s / 1m)
- Find txns in TRYING/TRIED/CONFIRMING older than threshold
- For TRYING:
  - if debit reserved but credit not reserved → retry try_credit or cancel
- For TRIED/CONFIRMING:
  - retry confirm until success
- For CANCELLING:
  - retry cancel until success
- Apply exponential backoff, dead-letter after max attempts

#### Reservation Expiry Cleaner (every 1m)
- scan reservations with status TRIED and expires_at < now
- cancel them and mark txn EXPIRED/CANCELLED as appropriate

#### Reconciliation (nightly or continuous)
- recompute balances from ledger
- compare with wallet table
- fix mismatches, alert anomalies

---

### Failure Matrix (TCC)

| Failure | When | What happens | How it recovers |
|--------|------|--------------|-----------------|
| Orchestrator crash | after try_debit | funds frozen | recovery scheduler continues |
| Wallet service down | during try_credit | debit hold exists | retry try_credit or cancel |
| Crash before status update | anytime | txn status stale | infer from reservations + retry |
| Confirm fails | after partial confirm | debit may be finalized, credit not | retry confirm, idempotent |
| Cancel fails | after partial cancel | funds may remain frozen | retry cancel + expiry cleanup |
| Duplicate calls | retries | safe if idempotent | unique txn_id + reservation log |

**Key:** No global locks. Stuck states are recoverable through retries/cleanup.

---

## 6) Cross-cutting Concerns

### Idempotency
- txn_id unique across transfer
- reservations unique on txn_id
- ledger unique on txn_id

### Concurrency control
- lock wallet row in try_debit transaction OR use optimistic version
- prevent two simultaneous debits from overspending

### Outbox pattern (recommended)
- On DB transaction commit, write outbox event
- publisher sends to Kafka/SQS later
- consumers are idempotent

### Observability
- metrics: stuck txns, frozen funds, retry counts
- tracing by txn_id

---

## 7) Operational Playbook
- Alert if frozen funds rise unexpectedly
- Alert if stuck txns > threshold
- Alert if ledger mismatch detected
- Run manual reconciliation / repair tooling
- Provide admin endpoint to retry/cancel txn by id

---

## 8) Implementation Notes
- TCC assumes business can support reservation + compensation
- Confirm and Cancel must be robust and idempotent
- Never rely on orchestrator memory state
- Always assume at-least-once execution

---

## Quick Summary
- **2PC:** atomic but blocks under coordinator failure and lock contention → not ideal at scale.
- **TCC:** atomicity via reservation + confirm/cancel + recovery jobs → standard for wallet transfers.

---
