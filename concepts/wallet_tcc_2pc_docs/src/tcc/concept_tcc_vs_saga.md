# TCC vs Saga: Alternative Approaches for Wallet Transfers

> TCC and Saga are TWO DIFFERENT approaches to solve the same problem (distributed wallet transfers). You choose ONE based on your requirements.

---

## The Key Insight from the HLD

The Digital Wallet chapter presents **TCC and Saga as alternatives**, not complements:

> "Once synchronous execution is adopted for every event sourcing node group, 
> we can reuse the distributed transaction solution, **TC/C or Saga**."

Both can solve the wallet transfer problem. The choice depends on **latency requirements**.

---

## The Core Difference: Parallelism

| Pattern | Execution Model | Latency |
|---------|-----------------|---------|
| **TCC** | TRY calls can be **parallel** | Lower |
| **Saga** | Steps must be **sequential** | Higher |

### TCC: Parallel Execution

```
                    ┌─── TRY_DEBIT(A) ───┐
                    │                    │
Client ──► Coordinator ──────────────────┼──► All TRYs done ──► CONFIRM
                    │                    │
                    └─── TRY_CREDIT(B) ──┘
                    
                    (parallel calls)
```

```python
# TCC: Both TRY calls can happen in parallel
async def transfer_tcc(from_wallet, to_wallet, amount):
    # Parallel TRY
    res_a, res_b = await asyncio.gather(
        partition_a.try_debit(from_wallet, amount),
        partition_b.try_credit(to_wallet, amount),
    )
    
    if not (res_a and res_b):
        await cancel_all([res_a, res_b])
        return FAILED
    
    # Parallel CONFIRM
    await asyncio.gather(
        partition_a.confirm(res_a),
        partition_b.confirm(res_b),
    )
    return SUCCESS
```

**Latency**: 2 round trips (TRY + CONFIRM), each with parallel calls

### Saga: Sequential Execution

```
Client ──► Step 1: DEBIT(A) ──► Step 2: CREDIT(B) ──► Done

                    (sequential calls)
```

```python
# Saga: Steps must be sequential
def transfer_saga(from_wallet, to_wallet, amount):
    completed = []
    
    # Step 1: Debit (commits immediately)
    try:
        partition_a.debit(from_wallet, amount)
        completed.append("debit")
    except:
        return FAILED  # Nothing to compensate
    
    # Step 2: Credit (commits immediately)
    try:
        partition_b.credit(to_wallet, amount)
        completed.append("credit")
    except:
        # Must compensate Step 1
        partition_a.credit(from_wallet, amount)  # Refund
        return FAILED
    
    return SUCCESS
```

**Latency**: N round trips (one per step, sequential)

---

## Why Saga Must Be Sequential

In Saga, each step **commits immediately**. If Step 2 fails, you need to know that Step 1 succeeded to compensate it.

```
Saga Step 1: DEBIT(A) → commits → A = $400
Saga Step 2: CREDIT(B) → fails

You MUST know Step 1 succeeded before you can compensate it.
Therefore, steps must be sequential.
```

If you tried parallel Saga:
```
Parallel:
  DEBIT(A) → in progress
  CREDIT(B) → fails immediately

Problem: Did DEBIT(A) succeed or fail? You don't know yet.
You can't decide whether to compensate.
```

---

## Why TCC Can Be Parallel

In TCC, the TRY phase **reserves without committing**. If any TRY fails, you just CANCEL the reservations.

```
Parallel TRY:
  TRY_DEBIT(A) → RESERVED (not committed)
  TRY_CREDIT(B) → RESERVED (not committed)

If either fails: CANCEL all reservations
If both succeed: CONFIRM all
```

No step depends on knowing whether a previous step committed, because **nothing commits until CONFIRM**.

---

## Decision Criteria: When to Use Each

### Use TCC When:

| Requirement | Why TCC |
|-------------|---------|
| **Latency-sensitive** | Parallel TRY calls reduce round trips |
| **Resources can be reserved** | Frozen balance, held inventory |
| **All validation upfront** | TRY validates, CONFIRM just finalizes |
| **Retry is acceptable** | CONFIRM is retried, not compensated |

### Use Saga When:

| Requirement | Why Saga |
|-------------|----------|
| **No reservation semantics** | External APIs commit immediately |
| **Simpler implementation** | No TRY/CONFIRM/CANCEL, just forward + compensate |
| **Heterogeneous systems** | Some services don't support reservations |
| **Latency not critical** | Sequential execution is acceptable |

---

## Wallet System: Both Work

For a digital wallet transfer (A → B), both approaches solve the problem:

### TCC Approach

```python
# TRY phase (parallel)
res_a = try_debit(A, $100)    # A: available=$400, frozen=$100
res_b = try_credit(B, $100)   # B: pending credit reservation

# CONFIRM phase (parallel)
confirm(res_a)  # A: frozen=$0
confirm(res_b)  # B: available=$300
```

**State during transaction**:
- A's $100 is frozen (visible in frozen_balance)
- B hasn't received money yet
- **Isolation**: Partial (other transactions can see frozen funds)

### Saga Approach

```python
# Step 1: Debit (commits immediately)
debit(A, $100)  # A: available=$400

# Step 2: Credit (commits immediately)  
credit(B, $100)  # B: available=$300

# If Step 2 fails: compensate
credit(A, $100)  # Refund A
```

**State during transaction**:
- After Step 1: A has $400, B has $200 (intermediate state visible!)
- After Step 2: A has $400, B has $300
- **Isolation**: None (other transactions see intermediate states)

---

## Latency Comparison

For a 2-party transfer with 50ms network latency:

| Pattern | Round Trips | Formula | Total Latency |
|---------|-------------|---------|---------------|
| **TCC (parallel)** | 2 | 2 × 50ms | 100ms |
| **TCC (sequential)** | 4 | 4 × 50ms | 200ms |
| **Saga** | 2 | 2 × 50ms | 100ms |

For a 6-party transaction:

| Pattern | Round Trips | Formula | Total Latency |
|---------|-------------|---------|---------------|
| **TCC (parallel)** | 2 | 2 × 50ms | 100ms |
| **TCC (sequential)** | 12 | 12 × 50ms | 600ms |
| **Saga** | 6 | 6 × 50ms | 300ms |

**Key insight**: TCC with parallel execution is fastest for N-party transactions.

---

## Isolation Comparison

| Pattern | During Transaction | After Failure |
|---------|-------------------|---------------|
| **TCC** | Partial (frozen funds visible) | Clean (reservations cancelled) |
| **Saga** | None (committed changes visible) | Compensated (may have delay) |

### TCC Isolation Example

```
Transaction: A → B, $100

During TRY:
  Other transactions see:
    A.available = $400
    A.frozen = $100  ← visible!
    B.available = $200
    
If CANCELLED:
  A.available = $500  ← immediately restored
  A.frozen = $0
```

### Saga Isolation Example

```
Transaction: A → B, $100

After Step 1 (before Step 2):
  Other transactions see:
    A.available = $400  ← $100 already gone!
    B.available = $200  ← not yet received
    
If Step 2 fails:
  Compensation runs:
    A.available = $500  ← restored after compensation
    
But during compensation, A briefly had $400.
```

---

## Failure Handling Comparison

### TCC: CONFIRM Fails → Retry

```
TRY(A) ✓
TRY(B) ✓
CONFIRM(A) ✓
CONFIRM(B) ✗ (network timeout)

Action: RETRY CONFIRM(B) until success
Reason: TRY validated everything, CONFIRM must eventually succeed
```

### Saga: Step Fails → Compensate

```
DEBIT(A) ✓ (committed)
CREDIT(B) ✗ (failed)

Action: COMPENSATE Step 1 (refund A)
Reason: Step 1 already committed, must undo it
```

---

## Summary: Choose Based on Requirements

| Factor | Choose TCC | Choose Saga |
|--------|------------|-------------|
| Latency requirement | Strict (<100ms) | Relaxed |
| Reservation support | Available | Not available |
| Parallel execution | Required | Not required |
| Implementation complexity | Higher (3 operations) | Lower (2 operations) |
| Isolation | Partial (frozen) | None |
| Compensation logic | Not needed | Required |

### For Digital Wallet Specifically

The HLD recommends **TCC** for wallet transfers because:
1. **Latency-sensitive**: Users expect instant transfers
2. **Reservation natural**: Frozen balance is a clear reservation
3. **Parallel TRY**: Reduces latency for multi-party transfers
4. **No compensation**: CONFIRM is retried, simpler logic

But **Saga would also work** if:
1. Latency is not critical
2. Simpler implementation is preferred
3. Sequential execution is acceptable

---

## References

- [concept_tcc.md](./concept_tcc.md) - TCC pattern details
- [concept_saga.md](./concept_saga.md) - Saga pattern details
- [concept_phase_status.md](./concept_phase_status.md) - Coordination mechanism for both patterns
- [System Design Interview Vol. 2 - Chapter 12](file://12_Digital_Wallet.pdf)
