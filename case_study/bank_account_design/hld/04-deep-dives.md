# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: ACID Transactions & Transfer Atomicity

### The Problem

V1's transfer does two separate UPDATEs:
- Crash between debit and credit → money disappears
- No row-level locking → race conditions
- No transaction boundary → partial failure corrupts state

### Naive Approach

```python
# Two separate statements — NOT ATOMIC
db.execute("UPDATE accounts SET balance = balance - 100 WHERE id = 'A'")
# ← Server crashes here! Money gone from A, never added to B!
db.execute("UPDATE accounts SET balance = balance + 100 WHERE id = 'B'")
```

### Optimized: Single DB Transaction with SELECT FOR UPDATE

```python
class TransferService:
    def transfer(self, from_id: str, to_id: str, amount: Decimal,
                 idempotency_key: str) -> TransferResult:
        """
        Atomic transfer with proper locking.
        All operations in a single SERIALIZABLE transaction.
        """
        with db.transaction(isolation='SERIALIZABLE') as txn:
            # 1. Check idempotency
            existing = txn.query(
                "SELECT * FROM idempotency_keys WHERE key = ?",
                idempotency_key
            )
            if existing:
                return existing.cached_response

            # 2. Lock BOTH accounts (in sorted order to prevent deadlock!)
            accounts = self._lock_accounts_ordered(txn, from_id, to_id)
            from_acc, to_acc = accounts[from_id], accounts[to_id]

            # 3. Validate
            if from_acc.status != 'ACTIVE' or to_acc.status != 'ACTIVE':
                raise AccountNotActiveError()
            if from_acc.available_balance < amount:
                raise InsufficientFundsError(from_acc.available_balance)

            # 4. Update balances
            txn.execute(
                "UPDATE accounts SET balance = balance - ?, version = version + 1 WHERE id = ?",
                amount, from_id
            )
            txn.execute(
                "UPDATE accounts SET balance = balance + ?, version = version + 1 WHERE id = ?",
                amount, to_id
            )

            # 5. Create double-entry ledger records
            reference_id = str(uuid.uuid4())
            txn.execute(
                "INSERT INTO ledger_entries (transaction_id, account_id, entry_type, amount) "
                "VALUES (?, ?, 'DEBIT', ?)", reference_id, from_id, amount
            )
            txn.execute(
                "INSERT INTO ledger_entries (transaction_id, account_id, entry_type, amount) "
                "VALUES (?, ?, 'CREDIT', ?)", reference_id, to_id, amount
            )

            # 6. Record transactions
            out_txn = self._record_transaction(txn, from_id, 'TRANSFER_OUT', amount, reference_id)
            in_txn = self._record_transaction(txn, to_id, 'TRANSFER_IN', amount, reference_id)

            # 7. Store idempotency result
            result = TransferResult(out_txn, in_txn, reference_id)
            txn.execute(
                "INSERT INTO idempotency_keys (key, response, created_at) VALUES (?, ?, NOW())",
                idempotency_key, serialize(result)
            )

            # 8. COMMIT — all or nothing!
            return result
```

### What Makes This Safe

```
┌────────────────────────────────────────────────────────────────┐
│  ACID Property        How We Achieve It                        │
├────────────────────────────────────────────────────────────────┤
│  Atomicity            Single DB transaction                    │
│                       → All writes commit or all rollback      │
│                                                                │
│  Consistency          CHECK constraints + app validation       │
│                       → balance >= -overdraft_limit always     │
│                                                                │
│  Isolation            SERIALIZABLE isolation level             │
│                       → No concurrent modification possible    │
│                       → SELECT FOR UPDATE locks rows           │
│                                                                │
│  Durability           WAL (Write-Ahead Log) + sync commit     │
│                       → Committed = on disk = permanent        │
└────────────────────────────────────────────────────────────────┘
```

---

## Deep Dive 2: Deadlock Prevention (Lock Ordering)

### The Problem

Concurrent transfers A→B and B→A:

```
Thread 1: Lock A, then try to lock B  →  WAITING for Thread 2 to release B
Thread 2: Lock B, then try to lock A  →  WAITING for Thread 1 to release A
→ DEADLOCK! Both threads wait forever.
```

### Optimized: Deterministic Lock Ordering

```python
def _lock_accounts_ordered(self, txn, *account_ids) -> dict:
    """
    Always lock accounts in sorted order by account_id.
    This prevents deadlock regardless of transfer direction.

    Transfer A→B: locks [A, B] in order
    Transfer B→A: locks [A, B] in order (same!)
    → No circular dependency → No deadlock possible
    """
    sorted_ids = sorted(account_ids)
    accounts = {}

    for account_id in sorted_ids:
        acc = txn.query(
            "SELECT * FROM accounts WHERE id = ? FOR UPDATE",
            account_id
        )
        if not acc:
            raise AccountNotFoundError(account_id)
        accounts[account_id] = acc

    return accounts
```

### Deadlock Scenario — Solved

```
Without lock ordering:
  Thread 1: LOCK(A) → LOCK(B)  ─┐
  Thread 2: LOCK(B) → LOCK(A)  ─┤ DEADLOCK!
                                  └─────────

With lock ordering (always lock lower ID first):
  Thread 1: LOCK(A) → LOCK(B)     ✅ Gets both locks
  Thread 2: LOCK(A) → ... waits   ✅ Waits for Thread 1
  Thread 1: COMMIT → releases     ✅
  Thread 2: LOCK(A) → LOCK(B)     ✅ Proceeds safely
```

---

## Deep Dive 3: Double-Entry Bookkeeping

### The Problem

V1 only records transactions — no way to verify that the system is in balance. An off-by-one bug could silently create or destroy money.

### Optimized: Every Transaction Creates Balanced Ledger Entries

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    DOUBLE-ENTRY BOOKKEEPING                                  │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Fundamental Rule: For every transaction,                                  │
│                    ∑ DEBIT amounts = ∑ CREDIT amounts                      │
│                                                                             │
│  Example: Transfer $100 from Account A to Account B                        │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  Ledger Entries:                                             │          │
│  │                                                              │          │
│  │  Entry 1: DEBIT  Account A  $100.00                         │          │
│  │  Entry 2: CREDIT Account B  $100.00                         │          │
│  │                                                              │          │
│  │  ∑ DEBIT  = $100.00                                         │          │
│  │  ∑ CREDIT = $100.00                                         │          │
│  │  Balanced? ✅ YES                                            │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Example: Deposit $500 to Account A                                        │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  Entry 1: DEBIT  Cash Suspense Account  $500.00             │          │
│  │  Entry 2: CREDIT Account A              $500.00             │          │
│  │  Balanced? ✅ YES                                            │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Example: Withdrawal $200 from Account A                                   │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  Entry 1: DEBIT  Account A              $200.00             │          │
│  │  Entry 2: CREDIT Cash Suspense Account  $200.00             │          │
│  │  Balanced? ✅ YES                                            │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Integrity Check (run daily):                                              │
│  SELECT SUM(CASE WHEN entry_type='DEBIT' THEN amount ELSE 0 END)          │
│       - SUM(CASE WHEN entry_type='CREDIT' THEN amount ELSE 0 END)         │
│  FROM ledger_entries;                                                      │
│                                                                             │
│  Result MUST be 0.00. Any other value = CRITICAL BUG → halt system.       │
│                                                                             │
│  Account balance reconstruction:                                           │
│  Account A balance = ∑ CREDIT entries - ∑ DEBIT entries                    │
│  This must match accounts.balance. Any mismatch = investigate.             │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Deep Dive 4: Idempotency

### The Problem

Client sends transfer request → timeout → retries → bank processes twice → double deduction.

### Optimized: Idempotency Key + Stored Response

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    IDEMPOTENCY PROTOCOL                                      │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Client generates unique idempotency_key per intent:                       │
│  Format: {client_id}_{date}_{operation}_{sequence}                         │
│  Example: "app_20240620_transfer_001"                                      │
│                                                                             │
│  Server-side:                                                              │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  Within the same DB transaction:                            │          │
│  │                                                              │          │
│  │  1. Try INSERT idempotency_keys (key, ...) — unique key     │          │
│  │     Success? → This is a NEW request, proceed               │          │
│  │     Conflict? → This is a RETRY                             │          │
│  │                                                              │          │
│  │  2. If retry: return stored response                        │          │
│  │     No re-processing, no side effects                       │          │
│  │                                                              │          │
│  │  3. If new: process transaction, store response              │          │
│  │     Response stored in same transaction as business logic   │          │
│  │     → Atomically linked                                     │          │
│  │                                                              │          │
│  │  Key TTL: 24 hours (client can retry within this window)    │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Important: Idempotency key stored in SAME DB transaction as               │
│  the balance update → impossible to have key without balance update        │
│  or vice versa.                                                            │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Deep Dive 5: Database Sharding

### The Problem

200M accounts + 10K TPS → single PostgreSQL can't handle:
- Connection pool exhaustion at ~5K concurrent connections
- Lock contention on hot accounts
- Table too large for efficient indexing

### Optimized: Account-Based Sharding

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    SHARDING ARCHITECTURE                                     │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Shard Key: account_id (consistent hashing)                                │
│  Shards: 64 (expandable to 256)                                           │
│  Each shard: ~3.1M accounts                                                │
│  QPS per shard: ~160 (well within PG limits)                              │
│                                                                             │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐       ┌──────────┐              │
│  │ Shard 0  │ │ Shard 1  │ │ Shard 2  │  ...  │ Shard 63 │              │
│  │ Primary  │ │ Primary  │ │ Primary  │       │ Primary  │              │
│  │+2 Sync   │ │+2 Sync   │ │+2 Sync   │       │+2 Sync   │              │
│  │ Replicas │ │ Replicas │ │ Replicas │       │ Replicas │              │
│  └──────────┘ └──────────┘ └──────────┘       └──────────┘              │
│                                                                             │
│  Same-Shard Transfer (accounts on same shard):                             │
│  → Single transaction, same as before ✅                                   │
│                                                                             │
│  Cross-Shard Transfer (accounts on different shards):                      │
│  → Cannot use single DB transaction!                                       │
│  → Use SAGA pattern:                                                       │
│                                                                             │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  SAGA: Cross-Shard Transfer                       │                      │
│  │                                                   │                      │
│  │  Step 1: Reserve (hold) funds on source shard    │                      │
│  │  Step 2: Credit funds on destination shard       │                      │
│  │  Step 3: Confirm debit on source shard           │                      │
│  │                                                   │                      │
│  │  If Step 2 fails: Release hold on source shard   │                      │
│  │  (compensating transaction)                       │                      │
│  │                                                   │                      │
│  │  Orchestrated by Transfer Coordinator service     │                      │
│  │  with idempotency at each step                   │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Cross-Shard Transfer Flow

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  Coordinator │     │  Shard A     │     │  Shard B     │
│  (Transfer   │     │  (source)    │     │  (dest)      │
│   Service)   │     │              │     │              │
└──────┬───────┘     └──────┬───────┘     └──────┬───────┘
       │                    │                    │
       │ 1. Hold $100      │                    │
       │───────────────────►│                    │
       │◄───────────────────│ HELD               │
       │                    │                    │
       │ 2. Credit $100    │                    │
       │────────────────────────────────────────►│
       │◄────────────────────────────────────────│ CREDITED
       │                    │                    │
       │ 3. Confirm debit  │                    │
       │───────────────────►│                    │
       │◄───────────────────│ COMPLETED          │
       │                    │                    │

       If Step 2 fails:
       │ Compensate: Release hold on Shard A    │
       │───────────────────►│                    │
       │◄───────────────────│ RELEASED           │
```

---

## Deep Dive 6: Event Sourcing & Audit Trail

### The Problem

V1 only stores current state — no history of how we got there:
- Can't answer "what happened to account X on June 15?"
- Can't prove compliance to auditors
- Can't reconstruct state if corruption occurs

### Optimized: Event Sourcing + Append-Only Audit Log

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    EVENT SOURCING ARCHITECTURE                               │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Every state change emits an immutable event:                              │
│                                                                             │
│  Events for Account A:                                                     │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  1. ACCOUNT_OPENED   {balance: 0}                │ → balance: 0         │
│  │  2. DEPOSIT          {amount: 1000}              │ → balance: 1000      │
│  │  3. WITHDRAWAL       {amount: 200}               │ → balance: 800       │
│  │  4. TRANSFER_OUT     {amount: 100, to: B}        │ → balance: 700       │
│  │  5. DEPOSIT          {amount: 3000}              │ → balance: 3700      │
│  │  6. INTEREST_APPLIED {amount: 2.10}              │ → balance: 3702.10   │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
│  Properties:                                                               │
│  • Events are IMMUTABLE — never updated or deleted                        │
│  • Current balance = replay of all events (or cached snapshot)            │
│  • Can reconstruct state at ANY point in time                             │
│  • Complete audit trail built-in                                          │
│                                                                             │
│  Snapshot optimization:                                                    │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Snapshot every 100 events or daily:             │                      │
│  │  {account_id: A, balance: 3700, event_seq: 5}   │                      │
│  │                                                   │                      │
│  │  To get current state:                           │                      │
│  │  1. Load latest snapshot                         │                      │
│  │  2. Replay events after snapshot                 │                      │
│  │  3. Much faster than replaying all events        │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
│  Compliance reporting:                                                     │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  • "Show all changes to account X in June"       │                      │
│  │  • "What was account X's balance on June 15?"    │                      │
│  │  • "Who authorized this transaction?"            │                      │
│  │  • All answerable from event log                 │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Performance Comparison (All Deep Dives)

| Scenario | V1 | Optimized |
|----------|----|----|
| Transfer atomicity | Money can disappear | All-or-nothing within single txn |
| Concurrent transfers | Deadlock possible | Lock ordering prevents |
| Race conditions | Double-spend possible | SERIALIZABLE isolation |
| Integrity check | Not possible | Double-entry (∑debits = ∑credits) |
| Retry safety | Double deduction | Idempotency key |
| Scalability | Single DB (5K TPS) | 64 shards (10K+ TPS) |
| Cross-shard transfer | N/A | SAGA with compensation |
| Audit trail | None | Complete event sourcing |
| State reconstruction | Not possible | Replay events from any point |

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
