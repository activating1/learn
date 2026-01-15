# Saga Pattern

> A pattern for managing distributed transactions through a sequence of local transactions with compensating actions for rollback.

---

## What is Saga?

A **Saga** is a sequence of local transactions where:
- Each step is a complete transaction in its own service/database
- Steps are executed **sequentially** (not parallel)
- If any step fails, compensating transactions are executed in **reverse order**
- There's no global lock; eventual consistency is achieved

---

## Saga vs TCC: Alternative Approaches

**Important**: Saga and TCC are **alternative approaches** to solve distributed transactions. You choose ONE based on your requirements.

| Aspect | TCC | Saga |
|--------|-----|------|
| **Execution** | Parallel TRY calls | Sequential steps |
| **Latency** | Lower (parallel) | Higher (sequential) |
| **Commit timing** | On CONFIRM | Each step immediately |
| **Rollback** | CANCEL (release reservation) | Compensate (undo commit) |
| **Isolation** | Partial (frozen funds) | None (intermediate visible) |

See [concept_tcc_vs_saga.md](./concept_tcc_vs_saga.md) for detailed comparison.

---

## The Problem Saga Solves

### Scenario: E-commerce Order Processing

An order involves multiple services:
```
1. Payment Service: Charge customer
2. Inventory Service: Reserve items
3. Shipping Service: Create shipment
4. Notification Service: Send confirmation
```

Each service has its own database. No single transaction can span all of them.

### What Goes Wrong Without Saga?

**Naive sequential approach:**
```python
def place_order(order):
    payment_service.charge(order.amount)      # Step 1 ✓
    inventory_service.reserve(order.items)    # Step 2 ✓
    shipping_service.create_shipment(order)   # Step 3 FAILS!
    notification_service.send_confirmation()  # Step 4 never reached
```

**Result after failure:**
- Customer was charged ✓ (shouldn't have been)
- Inventory was reserved ✓ (shouldn't have been)
- No shipment created
- No notification sent

**The money is gone, inventory is locked, but order failed.**

---

## How Saga Solves This

### Define Compensating Actions

For every action, define how to undo it:

| Step | Forward Action | Compensating Action |
|------|----------------|---------------------|
| 1 | Charge payment | Refund payment |
| 2 | Reserve inventory | Release inventory |
| 3 | Create shipment | Cancel shipment |
| 4 | Send confirmation | Send cancellation |

### Execute with Compensation on Failure

```python
def place_order_saga(order):
    completed_steps = []
    
    try:
        # Step 1
        payment_service.charge(order.amount)
        completed_steps.append(("payment", order))
        
        # Step 2
        inventory_service.reserve(order.items)
        completed_steps.append(("inventory", order))
        
        # Step 3
        shipping_service.create_shipment(order)
        completed_steps.append(("shipping", order))
        
        # Step 4
        notification_service.send_confirmation()
        completed_steps.append(("notification", order))
        
        return SUCCESS
        
    except Exception as e:
        # COMPENSATE in reverse order
        for step_name, data in reversed(completed_steps):
            compensate(step_name, data)
        
        return FAILED

def compensate(step_name, data):
    if step_name == "payment":
        payment_service.refund(data.amount)
    elif step_name == "inventory":
        inventory_service.release(data.items)
    elif step_name == "shipping":
        shipping_service.cancel(data.shipment_id)
    elif step_name == "notification":
        notification_service.send_cancellation()
```

---

## Why Saga Steps Must Be Sequential

Unlike TCC where TRY calls can be parallel, Saga steps MUST be sequential:

### The Problem with Parallel Saga

```python
# WRONG: Parallel Saga
async def parallel_saga(order):
    results = await asyncio.gather(
        payment_service.charge(order.amount),
        inventory_service.reserve(order.items),
        shipping_service.create_shipment(order),
    )
```

What if `shipping` fails immediately but `payment` is still in progress?

```
Timeline:
  t=0ms: All three start
  t=50ms: shipping FAILS
  t=100ms: payment still running...
  
Do we compensate payment? We don't know if it succeeded yet!
```

### Why Sequential Works

```python
# CORRECT: Sequential Saga
def sequential_saga(order):
    # Step 1: We KNOW it succeeded before Step 2
    payment_service.charge(order.amount)
    
    # Step 2: We KNOW Step 1 succeeded
    inventory_service.reserve(order.items)
    
    # Step 3: If this fails, we KNOW Steps 1 and 2 succeeded
    # So we can compensate them
    shipping_service.create_shipment(order)
```

---

## Saga for Wallet Transfer

If you choose Saga instead of TCC for wallet transfers:

```python
def transfer_saga(from_wallet, to_wallet, amount):
    completed = []
    
    try:
        # Step 1: Debit source (COMMITS IMMEDIATELY)
        partition_a.debit(from_wallet, amount)
        completed.append(("debit", from_wallet, amount))
        
        # Step 2: Credit destination (COMMITS IMMEDIATELY)
        partition_b.credit(to_wallet, amount)
        completed.append(("credit", to_wallet, amount))
        
        return SUCCESS
        
    except Exception as e:
        # Compensate in reverse order
        for step in reversed(completed):
            if step[0] == "debit":
                # Compensation: credit back
                partition_a.credit(step[1], step[2])
            elif step[0] == "credit":
                # Compensation: debit back
                partition_b.debit(step[1], step[2])
        
        return FAILED
```

### State During Saga

```
Initial:
  A.available = $500
  B.available = $200

After Step 1 (before Step 2):
  A.available = $400  ← COMMITTED, visible to other transactions!
  B.available = $200

After Step 2:
  A.available = $400
  B.available = $300

If Step 2 fails, compensation runs:
  A.available = $500  ← restored
  B.available = $200
```

**Key point**: Between Step 1 and Step 2, other transactions can see A with $400.

---

## Saga Orchestration vs Choreography

### Orchestration (Centralized Coordinator)

```
┌─────────────────────────────────────────────────────────────────┐
│                      SAGA ORCHESTRATOR                          │
│  (knows the full workflow, calls each service in order)         │
└─────────────────────────────────────────────────────────────────┘
         │           │           │           │
         ▼           ▼           ▼           ▼
    ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐
    │Payment │  │Inventory│  │Shipping│  │Notify  │
    │Service │  │Service  │  │Service │  │Service │
    └────────┘  └────────┘  └────────┘  └────────┘
```

**Pros:**
- Clear workflow visibility
- Easy to add/modify steps
- Centralized error handling and compensation

**Cons:**
- Single point of failure
- Orchestrator can become bottleneck
- Tight coupling to orchestrator

### Choreography (Event-Driven)

```
Payment     ──publish──▶  "PaymentCompleted"
Service                          │
                                 ▼
                          ┌────────────┐
                          │ Inventory  │──publish──▶ "InventoryReserved"
                          │ Service    │                   │
                          └────────────┘                   ▼
                                                   ┌────────────┐
                                                   │ Shipping   │
                                                   │ Service    │
                                                   └────────────┘
```

**Pros:**
- Loose coupling
- No single point of failure
- Services are independent

**Cons:**
- Hard to track workflow state
- Complex failure handling (who compensates?)
- Difficult to debug

---

## Saga Failure Scenarios

### Scenario 1: Forward Step Fails

```
Step 1: Charge payment ✓
Step 2: Reserve inventory ✓
Step 3: Create shipment ✗ (failed)

Compensate:
  - Step 2: Release inventory
  - Step 1: Refund payment
```

### Scenario 2: Compensation Fails

```
Step 1: Charge payment ✓
Step 2: Reserve inventory ✓
Step 3: Create shipment ✗

Compensating Step 2: Release inventory ✓
Compensating Step 1: Refund payment ✗ (payment service down!)

Now what?
```

**Solutions:**
1. **Retry with backoff**: Keep retrying compensation
2. **Dead letter queue**: Store failed compensation for manual handling
3. **Idempotent compensations**: Safe to retry indefinitely

### Scenario 3: Coordinator Crashes

```
Step 1: Charge payment ✓
Step 2: Reserve inventory ✓
[COORDINATOR CRASHES]
Step 3: Never executed
```

**Solution: Persist saga state (Phase Status Table)**

```python
class SagaState:
    saga_id: str
    current_step: int
    completed_steps: list[str]
    status: RUNNING | COMPENSATING | COMPLETED | FAILED
    
# Before each step
db.save(saga_state)

# Recovery job
def recover_sagas():
    for saga in db.get_incomplete_sagas():
        if saga.status == RUNNING:
            continue_from_step(saga.current_step)
        elif saga.status == COMPENSATING:
            continue_compensating(saga.completed_steps)
```

---

## Implementation Considerations

### 1. Idempotency is Critical

Every forward and compensating action must be idempotent:

```python
def charge_payment(order_id, amount):
    existing = db.get_payment(order_id)
    if existing:
        return existing  # Already charged
    
    # Charge and record
    ...

def refund_payment(order_id):
    payment = db.get_payment(order_id)
    if payment.status == REFUNDED:
        return True  # Already refunded
    
    # Refund and update status
    ...
```

### 2. Ordering of Compensations

Always compensate in **reverse order**:

```python
steps = ["payment", "inventory", "shipping", "notification"]

# If shipping fails, compensate inventory then payment
# NOT payment then inventory (could leave inventory reserved)
```

### 3. Timeout Handling

```python
saga = Saga(
    steps=[...],
    timeout=5_minutes,
    on_timeout=COMPENSATE  # or CONTINUE or ALERT
)
```

---

## When to Use Saga

✅ **Good fit:**
- Long-running business transactions
- Cross-service workflows
- Operations with clear compensation semantics
- Systems that can tolerate temporary inconsistency
- **Latency not critical** (sequential execution)

❌ **Not ideal:**
- Operations requiring strong isolation
- **Latency-sensitive** transactions (use TCC for parallel execution)
- Simple single-service operations

---

## Saga vs TCC for Wallet

| Factor | Saga | TCC |
|--------|------|-----|
| Latency | Higher (sequential) | Lower (parallel TRY) |
| Implementation | Simpler (forward + compensate) | More complex (TRY/CONFIRM/CANCEL) |
| Isolation | None (intermediate visible) | Partial (frozen funds) |
| Compensation | Required | Not needed |

For wallet transfers specifically, TCC is often preferred because:
1. Latency matters for user experience
2. "Frozen balance" is a natural reservation concept
3. No compensation logic needed

But Saga works if latency is acceptable and you prefer simpler implementation.

---

## References

- [Original Saga Paper by Garcia-Molina](https://www.cs.cornell.edu/andru/cs711/2002fa/reading/sagas.pdf)
- [Microservices Patterns - Chris Richardson](https://microservices.io/patterns/data/saga.html)
- [concept_tcc.md](./concept_tcc.md) - TCC pattern (alternative approach)
- [concept_tcc_vs_saga.md](./concept_tcc_vs_saga.md) - Detailed comparison
- [System Design Interview Vol. 2 - Chapter 12](file://12_Digital_Wallet.pdf)
