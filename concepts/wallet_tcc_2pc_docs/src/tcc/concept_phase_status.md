# Phase Status Table

> A coordinator-side record of participant states for ANY distributed transaction pattern (TCC, Saga, 2PC).

---

## What is the Phase Status Table?

The Phase Status Table is a **coordination mechanism** that tracks:
- Which participants are involved in a transaction
- What state each participant is in
- When each state transition occurred
- What external references (reservation_ids, step_ids) were returned

---

## Important Clarification

**Phase Status Table is NOT specific to any pattern.** It's a coordination mechanism used by:

| Pattern | What Phase Status Tracks |
|---------|-------------------------|
| **TCC** | Which participants TRYed, CONFIRMed, CANCELled |
| **Saga** | Which steps completed, need compensation |
| **2PC** | Which participants voted, committed |

The implementation in this codebase uses TCC, but the Phase Status Table concept applies equally to Saga or any distributed transaction coordinator.

---

## The Question You Should Ask

> "We already store reservations in each partition with txn_id. The coordinator has the TransferTxn with from_wallet and to_wallet. Why do we need ANOTHER record?"

**This is a valid question.** For simple cases, you can query partitions directly:

```python
def recover_simple(txn):
    # We know participants from TransferTxn
    res_a = partition_a.get_reservation(txn.txn_id)
    res_b = partition_b.get_reservation(txn.txn_id)
    
    if res_a.status == CONFIRMED and res_b.status == CONFIRMED:
        return  # Done
    
    if res_a and res_b:  # Both TRYed
        confirm_both()
    else:
        cancel_whatever_exists()
```

**So when is Phase Status Table necessary?**

---

## Problem 1: Partition Unavailability

### Scenario

```
Coordinator starts transfer A → B
1. TRY_DEBIT on Partition A: SUCCESS, reservation_id = "res_A"
2. TRY_CREDIT on Partition B: SUCCESS, reservation_id = "res_B"
3. Save overall status = TRIED
4. [COORDINATOR CRASHES]
5. Recovery job restarts
6. Partition B is DOWN for maintenance
```

### Without Phase Status Table

```python
def recover(txn):
    res_a = partition_a.get_reservation(txn.txn_id)  # Returns reservation
    res_b = partition_b.get_reservation(txn.txn_id)  # TIMEOUT! Partition down
    
    # What now?
    # - Did B ever receive the TRY request?
    # - Did B succeed but we crashed before recording?
    # - Is B just slow, or completely unavailable?
    
    # Options:
    # 1. Wait for B to come back (could be hours)
    # 2. Assume B failed and cancel A (what if B actually succeeded?)
    # 3. Assume B succeeded and confirm A (what if B actually failed?)
```

**All options are wrong.** You're guessing.

### With Phase Status Table

```python
# Phase Status was saved BEFORE coordinator crashed:
phase_status = {
    "txn_id": "...",
    "overall_status": "TRIED",
    "participants": {
        "wallet_A": {"status": "TRIED", "reservation_id": "res_A"},
        "wallet_B": {"status": "TRIED", "reservation_id": "res_B"}
    }
}

def recover(txn):
    phase = get_phase_status(txn.txn_id)
    
    # We KNOW both participants TRIED successfully
    # Decision was recorded: overall_status = TRIED → proceed to CONFIRM
    
    for participant in phase.participants:
        if participant.status != CONFIRMED:
            # Retry confirm, with or without partition being available
            # If partition is down, we'll retry later
            retry_confirm(participant)
```

**Key insight**: The Phase Status Table is a **LOCAL CACHE of remote state** that survives partition failures. You don't need to query to know what happened.

---

## Problem 2: N-Way Transactions (Performance)

### Scenario

Production system at scale:
- 10,000 pending transactions
- 6 participants per transaction (multi-seller marketplace)
- Recovery job runs every 30 seconds

### Without Phase Status Table

```python
def recover_all():
    for txn in get_pending_transactions():  # 10,000 txns
        for participant in txn.participants:  # 6 participants each
            status = query_partition(participant)  # Network call
            
# That's 60,000 network calls every 30 seconds = 120,000 calls/minute
```

**Problems:**
- Network latency adds up (6 calls × 50ms = 300ms per txn)
- Any slow partition blocks recovery for that txn
- Increased load on partitions (they're handling normal traffic too)
- If one partition is slow, all 10K txns touching it are delayed

### With Phase Status Table

```python
def recover_all():
    for txn in get_pending_transactions():
        phase = get_phase_status(txn.txn_id)  # Single local DB read
        
        if phase.all_confirmed():
            continue
        
        for participant in phase.participants:
            if participant.status != CONFIRMED:
                # Only query/retry the ones that need it
                retry_confirm(participant)
```

**Benefit**: Local read is O(1), only network calls for actual retries.

---

## Problem 3: Heterogeneous Participants

### Scenario

Not all participants are wallet partitions:

```
Transaction: Pay for SaaS subscription

Participant 1: Wallet Partition (internal)
  API: wallet.try_debit(txn_id, wallet_id, amount)
  
Participant 2: Stripe (external payment gateway)
  API: stripe.create_payment_intent(customer_id, amount)
  
Participant 3: License Service (internal)
  API: license.provision(customer_id, plan_id)
  
Participant 4: CRM (HubSpot)
  API: hubspot.update_deal(deal_id, status="closed_won")
```

### Without Phase Status Table

Recovery needs to know each participant's API:

```python
def recover(txn):
    # Need different logic for each participant type
    if is_wallet(txn.participant_1):
        status = wallet_api.get_reservation(...)
    elif is_stripe(txn.participant_2):
        status = stripe_api.retrieve_payment_intent(...)
    elif is_license(txn.participant_3):
        status = license_api.get_provision_status(...)
    elif is_crm(txn.participant_4):
        status = crm_api.get_deal(...)
```

Recovery logic is tightly coupled to every participant type.

### With Phase Status Table

```python
# Normalized structure
phase_status = {
    "participants": {
        "wallet_A": {
            "status": "TRIED",
            "reservation_id": "res_123",  # Our internal ID
            "partition_type": "wallet"
        },
        "stripe_payment": {
            "status": "TRIED",
            "reservation_id": "pi_abc123",  # Stripe's payment intent ID
            "partition_type": "stripe"
        },
        "license": {
            "status": "TRIED",
            "reservation_id": "lic_xyz",
            "partition_type": "license"
        },
        "crm_deal": {
            "status": "CONFIRMED",  # Already done
            "reservation_id": "deal_456",
            "partition_type": "hubspot"
        }
    }
}

def recover(txn):
    phase = get_phase_status(txn.txn_id)
    
    for participant in phase.participants:
        if participant.status != CONFIRMED:
            # Generic retry logic, partition_type used for routing
            retry_confirm(participant.partition_type, participant.reservation_id)
```

**Benefit**: Recovery logic is uniform; participant-specific details are encapsulated.

---

## Problem 4: Recording the Decision

### Scenario (TCC)

TRY phase completes:
```
TRY_DEBIT(A): SUCCESS
TRY_CREDIT(B): SUCCESS
```

Decision is made: **Proceed to CONFIRM** (both succeeded)

Coordinator crashes BEFORE any confirm is sent.

### Scenario (Saga)

Steps execute:
```
Step 1: DEBIT(A): SUCCESS
Step 2: CREDIT(B): FAILED
```

Decision is made: **Compensate Step 1**

Coordinator crashes BEFORE compensation.

### Without Phase Status Table

Recovery restarts. What's the decision?

```python
def recover(txn):
    # For TCC: Query partitions
    res_a = partition_a.get_reservation(txn.txn_id)  # RESERVED
    res_b = partition_b.get_reservation(txn.txn_id)  # RESERVED or nothing?
    
    # For Saga: What step were we on?
    # Did Step 1 succeed? Did Step 2 fail? Do we compensate?
```

You'd need to re-derive the decision every time.

### With Phase Status Table

```python
# TCC example
phase_status = {
    "overall_status": "TRIED",  # Decision recorded: all TRYs succeeded → CONFIRM
    "participants": {...}
}

# Saga example
phase_status = {
    "overall_status": "COMPENSATING",  # Decision recorded: Step 2 failed → COMPENSATE
    "participants": {
        "step_1": {"status": "COMPLETED"},
        "step_2": {"status": "FAILED"}
    }
}

def recover(txn):
    phase = get_phase_status(txn.txn_id)
    
    if phase.overall_status == TRIED:
        confirm_all(phase.participants)
    elif phase.overall_status == COMPENSATING:
        compensate_remaining(phase.participants)
```

**The decision is recorded, not re-derived.**

---

## Problem 5: Audit Trail

### Compliance Requirements

Financial systems often require:
- Exact timestamp of each state transition
- How many retry attempts occurred
- What errors were encountered
- Who/what initiated each action

### Without Phase Status Table

```
Q: When did wallet A get debited?
A: Query partition A's logs... if they're available... if retention period hasn't expired...

Q: How many times did we retry confirming B?
A: Check coordinator logs... grep for txn_id... count occurrences...

Q: Why did the transaction fail?
A: Check all participant logs, correlate by timestamp...
```

### With Phase Status Table

```python
phase_status = {
    "txn_id": "...",
    "participants": {
        "wallet_A": {
            "status": "CONFIRMED",
            "tried_at": "2024-01-15T10:30:00Z",
            "confirmed_at": "2024-01-15T10:30:05Z",
            "retry_count": 0
        },
        "wallet_B": {
            "status": "CONFIRMED",
            "tried_at": "2024-01-15T10:30:01Z",
            "confirmed_at": "2024-01-15T10:30:12Z",
            "retry_count": 2,
            "last_error": "Connection timeout on first two attempts"
        }
    },
    "created_at": "2024-01-15T10:29:58Z",
    "updated_at": "2024-01-15T10:30:12Z"
}
```

**Complete audit trail in one place.**

---

## When is Phase Status Table Overkill?

For simple 2-party transactions with high availability, embed in the transaction:

```python
@dataclass
class SimpleTransferTxn:
    txn_id: str
    from_wallet: str
    to_wallet: str
    amount: Decimal
    status: TxnStatus
    
    # Embedded "phase status"
    debit_reservation_id: Optional[str] = None
    credit_reservation_id: Optional[str] = None
    debit_status: ParticipantStatus = PENDING
    credit_status: ParticipantStatus = PENDING
    debit_confirmed_at: Optional[datetime] = None
    credit_confirmed_at: Optional[datetime] = None
```

This works when:
- Always 2 participants
- Both are same type (wallet partitions)
- Partitions are highly available
- Low transaction volume
- Minimal audit requirements

---

## Phase Status Table Schema

```sql
CREATE TABLE phase_status (
    txn_id UUID PRIMARY KEY,
    overall_status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE TABLE participant_phase (
    id UUID PRIMARY KEY,
    txn_id UUID NOT NULL REFERENCES phase_status(txn_id),
    participant_id VARCHAR(100) NOT NULL,
    partition_id VARCHAR(50) NOT NULL,
    role VARCHAR(20) NOT NULL,  -- DEBIT, CREDIT, STEP_1, etc.
    status VARCHAR(20) NOT NULL,
    reservation_id VARCHAR(100),
    tried_at TIMESTAMP,
    confirmed_at TIMESTAMP,
    cancelled_at TIMESTAMP,
    retry_count INT DEFAULT 0,
    last_error TEXT,
    
    UNIQUE(txn_id, participant_id)
);

-- Index for recovery job
CREATE INDEX idx_phase_status_pending 
ON phase_status(overall_status) 
WHERE overall_status NOT IN ('CONFIRMED', 'CANCELLED', 'COMPENSATED');
```

---

## Summary: When to Use Phase Status Table

| Scenario | Need Phase Status? | Why |
|----------|-------------------|-----|
| 2-party, high availability | ❌ No | Query both partitions |
| 2-party, partitions can be down | ✅ Yes | Can't wait for partition |
| N-party (N > 2) | ✅ Yes | Avoid N queries per recovery |
| Heterogeneous participants | ✅ Yes | Normalize different APIs |
| Strict audit requirements | ✅ Yes | Complete history needed |
| High volume (1000s pending txns) | ✅ Yes | Performance at scale |

**Applies to BOTH TCC and Saga** - it's a coordination mechanism, not pattern-specific.

---

## References

- [concept_tcc.md](./concept_tcc.md) - TCC pattern (uses Phase Status Table)
- [concept_saga.md](./concept_saga.md) - Saga pattern (uses equivalent state tracking)
- [concept_tcc_vs_saga.md](./concept_tcc_vs_saga.md) - Choosing between patterns
- [System Design Interview Vol. 2 - Chapter 12](file://12_Digital_Wallet.pdf)
