# TCC (Try-Confirm-Cancel) Pattern

> A distributed transaction pattern for coordinating operations across multiple services/partitions with business-level reservations.

---

## TCC vs Saga: Alternative Approaches

**Important**: TCC and Saga are **alternative approaches** to solve distributed transactions. You choose ONE based on your requirements.

| Aspect | TCC | Saga |
|--------|-----|------|
| **Execution** | **Parallel TRY calls** | Sequential steps |
| **Latency** | **Lower** | Higher |
| **Commit timing** | On CONFIRM | Each step immediately |
| **Rollback** | CANCEL (release) | Compensate (undo) |

**Key advantage of TCC**: TRY calls can execute in **parallel**, reducing latency.

See [concept_tcc_vs_saga.md](./concept_tcc_vs_saga.md) for detailed comparison.

---

## What is TCC?

TCC is a **distributed transaction pattern** with three phases:

1. **TRY**: Reserve resources (tentative operation) - **can be parallel**
2. **CONFIRM**: Finalize all reservations (commit) - **can be parallel**
3. **CANCEL**: Roll back all reservations (abort)

Unlike 2PC (Two-Phase Commit), TCC operates at the **application/business level**, not the database level.

---

## The Problem TCC Solves

### Scenario: Transfer $100 from Wallet A to Wallet B

Wallets A and B are on **different database partitions** (for scalability).

```
Partition 1: Wallet A (balance: $500)
Partition 2: Wallet B (balance: $200)
```

**Naive Approach:**
```python
def transfer(from_wallet, to_wallet, amount):
    partition1.debit(from_wallet, amount)   # Step 1: A = $400
    partition2.credit(to_wallet, amount)    # Step 2: B = $300
```

### What Goes Wrong Without TCC?

**Failure Scenario 1: Crash between steps**
```
Step 1: A debited -> A = $400 ✓
[CRASH HERE]
Step 2: B never credited -> B = $200

Result: $100 vanished. A lost money, B didn't receive it.
```

**Failure Scenario 2: Network timeout**
```
Step 1: A debited -> A = $400 ✓
Step 2: Credit request sent, TIMEOUT

Did B receive the money? We don't know.
- If we retry: B might get $200 (double credit)
- If we don't: B might have $200 or $300
```

**Failure Scenario 3: Business validation fails on step 2**
```
Step 1: A debited -> A = $400 ✓
Step 2: B is frozen/closed -> Credit rejected

Result: A lost $100, operation failed.
```

---

## How TCC Solves This

### Phase 1: TRY (Reserve Resources)

Don't transfer money yet. Just **reserve** it.

```python
def try_debit(wallet_id, amount):
    wallet = get_wallet(wallet_id)
    if wallet.available < amount:
        return None  # Insufficient funds
    
    # Move to frozen, not gone
    wallet.available -= amount
    wallet.frozen += amount
    
    return create_reservation(wallet_id, amount, type="DEBIT")

def try_credit(wallet_id, amount):
    wallet = get_wallet(wallet_id)
    if not wallet.is_active:
        return None  # Wallet closed
    
    # Just record intent, no balance change
    return create_reservation(wallet_id, amount, type="CREDIT")
```

After TRY:
```
Wallet A: available=$400, frozen=$100
Wallet B: has pending credit reservation
```

### Phase 2a: CONFIRM (If All TRY Succeed)

Finalize the reservations.

```python
def confirm_debit(reservation_id):
    reservation = get_reservation(reservation_id)
    wallet = get_wallet(reservation.wallet_id)
    
    # Release frozen (money already left available)
    wallet.frozen -= reservation.amount
    reservation.status = CONFIRMED

def confirm_credit(reservation_id):
    reservation = get_reservation(reservation_id)
    wallet = get_wallet(reservation.wallet_id)
    
    # Now actually credit
    wallet.available += reservation.amount
    reservation.status = CONFIRMED
```

After CONFIRM:
```
Wallet A: available=$400, frozen=$0
Wallet B: available=$300
```

### Phase 2b: CANCEL (If Any TRY Fails)

Roll back reservations.

```python
def cancel_debit(reservation_id):
    reservation = get_reservation(reservation_id)
    wallet = get_wallet(reservation.wallet_id)
    
    # Return frozen to available
    wallet.frozen -= reservation.amount
    wallet.available += reservation.amount
    reservation.status = CANCELLED

def cancel_credit(reservation_id):
    # No-op, nothing was credited
    reservation.status = CANCELLED
```

After CANCEL:
```
Wallet A: available=$500, frozen=$0  (restored)
Wallet B: available=$200  (unchanged)
```

---

## TCC vs 2PC (Two-Phase Commit)

| Aspect | 2PC | TCC |
|--------|-----|-----|
| **Level** | Database/transaction manager | Application/business logic |
| **Lock Type** | Database row locks | Business-level reservations |
| **Lock Duration** | Held during prepare phase | Released immediately, frozen balance instead |
| **Blocking** | Coordinator failure blocks all | Reservations have TTL, auto-expire |
| **Implementation** | Requires XA-compatible DBs | Pure application code |
| **Compensations** | Automatic rollback | Must implement cancel logic |

### Why TCC Over 2PC for Wallets?

1. **Cross-partition**: 2PC requires all participants in same transaction manager
2. **Performance**: 2PC holds locks; TCC uses frozen balance (no blocking)
3. **Timeout safety**: TCC reservations expire; 2PC locks can hang forever
4. **Heterogeneous systems**: TCC works with any service; 2PC needs XA support

---

## TCC Flow Diagram

```
┌──────────────────────────────────────────────────────────────────────────┐
│                            TCC COORDINATOR                                │
└──────────────────────────────────────────────────────────────────────────┘
        │                                                       │
        │  1. TRY_DEBIT                         2. TRY_CREDIT   │
        ▼                                                       ▼
┌──────────────────┐                              ┌──────────────────┐
│   PARTITION A    │                              │   PARTITION B    │
│                  │                              │                  │
│  Wallet A:       │                              │  Wallet B:       │
│  available: 400  │                              │  (no change yet) │
│  frozen: 100     │                              │                  │
│                  │                              │  Reservation:    │
│  Reservation:    │                              │  CREDIT_PENDING  │
│  DEBIT_HOLD      │                              │  amount: 100     │
│  amount: 100     │                              │                  │
└──────────────────┘                              └──────────────────┘
        │                                                       │
        │  If both TRY succeed:                                 │
        │  3. CONFIRM_DEBIT                    4. CONFIRM_CREDIT│
        ▼                                                       ▼
┌──────────────────┐                              ┌──────────────────┐
│   PARTITION A    │                              │   PARTITION B    │
│                  │                              │                  │
│  Wallet A:       │                              │  Wallet B:       │
│  available: 400  │                              │  available: 300  │
│  frozen: 0       │                              │                  │
│                  │                              │  Reservation:    │
│  Reservation:    │                              │  CONFIRMED       │
│  CONFIRMED       │                              │                  │
└──────────────────┘                              └──────────────────┘
```

---

## Key Properties of TCC

### 1. **Idempotency**
Every operation must be safe to retry:

```python
def try_debit(txn_id, wallet_id, amount):
    # Check if already tried
    existing = get_reservation_by_txn(txn_id, wallet_id)
    if existing:
        return existing.reservation_id  # Return same result
    
    # First time, create reservation
    ...
```

### 2. **TTL (Time-To-Live)**
Reservations must expire to prevent funds locked forever:

```python
reservation = Reservation(
    ...
    expires_at=now() + 30_seconds
)

# Background job
def expire_reservations():
    for r in get_expired_reservations():
        cancel(r.reservation_id)
```

### 3. **Available vs Frozen Balance**
Enables concurrent transactions:

```
Initial: A.available = $500

Txn1: TRY debit $100 → A.available=$400, A.frozen=$100
Txn2: TRY debit $200 → A.available=$200, A.frozen=$300

Both can proceed independently!

Txn1 CONFIRM: A.frozen=$200
Txn2 CANCEL: A.available=$400, A.frozen=$100

Final: A.available=$400, A.frozen=$0
```

Without frozen balance, you'd lock the entire wallet during TRY phase.

---

## Failure Handling

### TRY Phase Failure

```python
try:
    res_a = partition_a.try_debit(txn_id, wallet_a, amount)
    res_b = partition_b.try_credit(txn_id, wallet_b, amount)
    
    if not res_a or not res_b:
        # One failed, cancel whatever succeeded
        if res_a:
            partition_a.cancel(res_a)
        if res_b:
            partition_b.cancel(res_b)
        return CANCELLED
    
    # Both succeeded, proceed to confirm
    ...
```

### CONFIRM Phase Failure (Crash Recovery)

```python
# Recovery job finds transaction in CONFIRMING state
def recover_confirming(txn):
    for participant in txn.participants:
        if participant.status != CONFIRMED:
            # Retry confirm
            partition = get_partition(participant.wallet_id)
            partition.confirm(participant.reservation_id)
```

**Key insight**: Once TRY succeeds, we MUST eventually confirm. Confirm is retried until success.

### Network Partition

```
Coordinator → Partition A: CONFIRM ✓
Coordinator → Partition B: TIMEOUT

What now?
- Partition B might have received and processed CONFIRM
- Or might not have received it at all
```

Solution: **Idempotent confirms + retry**

```python
def confirm(reservation_id):
    reservation = get_reservation(reservation_id)
    if reservation.status == CONFIRMED:
        return True  # Already done, safe to return success
    
    if reservation.status == CANCELLED:
        return False  # Can't confirm cancelled
    
    # Do the confirm
    ...
```

---

## When to Use TCC

✅ **Good fit:**
- **Latency-sensitive** transactions (parallel TRY reduces round trips)
- Cross-database/partition transactions
- Cross-service transactions
- Financial operations requiring atomicity
- Operations with clear reserve/confirm/cancel semantics
- Resources that can be **reserved** (frozen balance, held inventory)

❌ **Not ideal:**
- Single database transactions (just use DB transactions)
- Operations without natural "reservation" concept
- Fire-and-forget operations
- Systems where sequential execution is acceptable (consider Saga)

---

## Code Structure in This Implementation

```
models.py
  └── Reservation          # The TRY phase artifact
  └── ReservationStatus    # RESERVED, CONFIRMED, CANCELLED, EXPIRED

wallet_partition.py
  └── try_debit()          # TRY: freeze funds
  └── try_credit()         # TRY: record intent
  └── confirm()            # CONFIRM: finalize
  └── cancel()             # CANCEL: rollback

orchestrator.py
  └── execute_transfer()   # Coordinates TRY → CONFIRM/CANCEL
  └── run_recovery()       # Handles incomplete transactions
```

---

## Parallel Execution Advantage

The key advantage of TCC over Saga is **parallel execution**:

```python
# TCC: Parallel TRY calls
async def transfer_tcc(from_wallet, to_wallet, amount):
    # Both TRY calls execute in parallel
    res_a, res_b = await asyncio.gather(
        partition_a.try_debit(from_wallet, amount),
        partition_b.try_credit(to_wallet, amount),
    )
    
    if not (res_a and res_b):
        await cancel_all([res_a, res_b])
        return FAILED
    
    # Both CONFIRM calls execute in parallel
    await asyncio.gather(
        partition_a.confirm(res_a),
        partition_b.confirm(res_b),
    )
    return SUCCESS
```

For N-party transactions:

| Pattern | Round Trips | With 50ms latency |
|---------|-------------|-------------------|
| TCC (parallel) | 2 | 100ms |
| Saga (sequential) | N | N × 50ms |

For 6 participants: TCC = 100ms, Saga = 300ms.

---

## References

- [Atomikos TCC Pattern](https://www.atomikos.com/Documentation/TccForTransactionProcessing)
- [concept_saga.md](./concept_saga.md) - Saga pattern (alternative approach)
- [concept_tcc_vs_saga.md](./concept_tcc_vs_saga.md) - Detailed comparison
- [System Design Interview Vol. 2 - Chapter 12](file://12_Digital_Wallet.pdf)
- [Compensating Transactions](https://en.wikipedia.org/wiki/Compensating_transaction)

