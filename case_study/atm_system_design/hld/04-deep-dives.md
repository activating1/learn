# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: Transaction Atomicity (Two-Phase Withdrawal)

### The Problem

V1 deducts balance then tells ATM to dispense:
- If dispenser jams → money deducted, cash not dispensed → customer loses money
- No atomicity between balance update and physical cash dispensing

### Naive Approach

```
1. Check balance ✅
2. Deduct balance from DB ✅
3. Tell ATM to dispense cash ❌ (JAMMED!)
   → Money gone, no cash dispensed!
```

### Optimized: Two-Phase Transaction with Compensating Actions

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    TWO-PHASE WITHDRAWAL PROTOCOL                            │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Phase 1: AUTHORIZE (Reserve funds)                                        │
│  ┌─────────────────────────────────────────────────────────┐               │
│  │                                                          │               │
│  │  1. Acquire row-level lock: SELECT ... FOR UPDATE       │               │
│  │  2. Check: balance >= amount AND daily_limit OK          │               │
│  │  3. Create transaction record: status = 'AUTHORIZED'    │               │
│  │  4. Place HOLD on funds (balance unchanged yet)         │               │
│  │     available_balance = balance - hold_amount            │               │
│  │  5. Update daily_withdrawn_amount                       │               │
│  │  6. Return: APPROVED with transaction_id                │               │
│  │                                                          │               │
│  │  At this point: Money is held, not deducted             │               │
│  │  If anything fails: Release hold, no impact             │               │
│  │                                                          │               │
│  └─────────────────────────────────────────────────────────┘               │
│                          │                                                  │
│                          ▼                                                  │
│  Phase 2: COMPLETE (After successful dispensing)                            │
│  ┌─────────────────────────────────────────────────────────┐               │
│  │                                                          │               │
│  │  Path A: Cash dispensed successfully                     │               │
│  │  1. ATM confirms: dispensed_successfully = true          │               │
│  │  2. Finalize: balance = balance - amount                │               │
│  │  3. Release hold                                        │               │
│  │  4. Update transaction: status = 'COMPLETED'            │               │
│  │                                                          │               │
│  │  Path B: Cash dispensing FAILED                          │               │
│  │  1. ATM reports: dispensed_successfully = false          │               │
│  │  2. Release hold: available_balance restored             │               │
│  │  3. Reverse daily_withdrawn_amount                      │               │
│  │  4. Update transaction: status = 'REVERSED'             │               │
│  │  5. Customer sees no deduction                          │               │
│  │                                                          │               │
│  │  Path C: No response from ATM (timeout)                 │               │
│  │  1. Hold expires after 5 minutes                        │               │
│  │  2. Auto-reverse: release hold, mark 'TIMED_OUT'       │               │
│  │  3. Manual reconciliation flagged                       │               │
│  │                                                          │               │
│  └─────────────────────────────────────────────────────────┘               │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Race Condition Prevention

```sql
-- Optimistic Concurrency Control
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Lock the row and check balance
SELECT balance, version FROM accounts
WHERE account_id = :account_id
FOR UPDATE;

-- Verify sufficient balance
IF balance < amount THEN
    ROLLBACK;
    RETURN 'INSUFFICIENT_FUNDS';
END IF;

-- Place hold (not deduct)
UPDATE accounts
SET hold_amount = hold_amount + :amount,
    version = version + 1
WHERE account_id = :account_id
  AND version = :expected_version;  -- Optimistic lock

-- If version mismatch → retry (someone else modified)
IF ROW_COUNT = 0 THEN
    ROLLBACK;
    RETURN 'CONCURRENT_MODIFICATION';
END IF;

-- Record transaction
INSERT INTO transactions (...)
VALUES (:txn_id, :account_id, :amount, 'AUTHORIZED', ...);

COMMIT;
```

### Performance Comparison

| Scenario | V1 (Naive) | Two-Phase |
|----------|-----------|-----------|
| Dispenser jam | Money lost! | Auto-reversed, no impact |
| Network timeout | Unknown state | Hold expires, auto-reverse |
| Race condition | Double-spend possible | Serializable isolation prevents |
| Customer impact | Dispute required | Automatic recovery |

---

## Deep Dive 2: Network Partition & Offline Mode

### The Problem

When network between ATM and bank goes down:
- V1: ATM is completely unusable → customer frustrated
- Need to support limited operations during network partitions

### Optimized: Store-and-Forward Offline Mode

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    OFFLINE MODE ARCHITECTURE                                 │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ATM Terminal (Embedded System)                                            │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │                                                              │          │
│  │  ┌──────────────────┐    ┌──────────────────────────────┐   │          │
│  │  │ Network Monitor  │    │ Local Decision Engine        │   │          │
│  │  │                  │    │                              │   │          │
│  │  │ Detect: online/  │    │ Rules for offline mode:      │   │          │
│  │  │ offline status   │    │ • Max offline withdrawal:$200│   │          │
│  │  │ via heartbeat    │    │ • Max transactions: 3        │   │          │
│  │  └──────────────────┘    │ • Only for known cards      │   │          │
│  │                           │   (cached locally)          │   │          │
│  │                           │ • Balance check: use cached │   │          │
│  │                           │   balance (may be stale)    │   │          │
│  │                           └──────────────────────────────┘   │          │
│  │                                                              │          │
│  │  ┌──────────────────────────────────────────────────────┐   │          │
│  │  │ Local Transaction Store (encrypted SQLite)            │   │          │
│  │  │                                                       │   │          │
│  │  │ Stores offline transactions for later sync:          │   │          │
│  │  │ {txn_id, card_hash, amount, timestamp, type}         │   │          │
│  │  │                                                       │   │          │
│  │  │ Encrypted with ATM's HSM key                         │   │          │
│  │  └──────────────────────────────────────────────────────┘   │          │
│  │                                                              │          │
│  │  ┌──────────────────────────────────────────────────────┐   │          │
│  │  │ Card Cache (encrypted)                                │   │          │
│  │  │                                                       │   │          │
│  │  │ Recently used cards with cached:                     │   │          │
│  │  │ • Card hash + PIN hash                               │   │          │
│  │  │ • Account ID                                         │   │          │
│  │  │ • Last known balance                                 │   │          │
│  │  │ • Daily limit                                        │   │          │
│  │  │ Refreshed every time card is used while online       │   │          │
│  │  └──────────────────────────────────────────────────────┘   │          │
│  │                                                              │          │
│  └──────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  On Network Restore (Store-and-Forward):                                   │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  1. ATM detects network restored                            │          │
│  │  2. Send all offline transactions to bank gateway           │          │
│  │  3. Bank processes each transaction:                        │          │
│  │     - Sufficient balance? → Approve retroactively           │          │
│  │     - Insufficient? → Flag for overdraft handling           │          │
│  │  4. Reconcile any discrepancies                             │          │
│  │  5. Refresh card cache with latest balances                │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Offline Mode Limits

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| Max offline withdrawal | $200 | Limit bank's risk exposure |
| Max offline transactions per card | 3 | Prevent abuse |
| Offline PIN verification | Cached PIN hash | Verify locally |
| Card cache TTL | 7 days | Balance may be stale after |
| Max offline duration | 4 hours | Force maintenance after |

---

## Deep Dive 3: Idempotency & Duplicate Prevention

### The Problem

Network timeout → ATM retries → bank processes twice → double deduction.

### Optimized: Idempotency Key Protocol

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    IDEMPOTENCY PROTOCOL                                      │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ATM generates idempotency_key per transaction:                            │
│  Format: {atm_id}_{date}_{timestamp}_{sequence}                           │
│  Example: ATM_NYC_001_20240620_143000_001                                  │
│                                                                             │
│  Server-side handling:                                                     │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  1. Receive request with idempotency_key                    │          │
│  │  2. Check: Redis SET NX idempotency:{key} (10 min TTL)     │          │
│  │     - If SET succeeded (new key) → process transaction      │          │
│  │     - If SET failed (key exists) → return cached response   │          │
│  │  3. Process transaction                                     │          │
│  │  4. Store response in Redis: idempotency_resp:{key}         │          │
│  │  5. Return response                                         │          │
│  │                                                              │          │
│  │  On retry: Return same response as first request            │          │
│  │  No double-deduction, no double-dispensing                  │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Sequence Diagram:                                                         │
│  ATM              Gateway             DB                                    │
│  │ Withdraw $200    │                  │                                    │
│  │ key=A_001        │                  │                                    │
│  │──────────────────►                  │                                    │
│  │                  │ Check key A_001  │                                    │
│  │                  │ (NOT EXISTS)     │                                    │
│  │                  │──────────────────►  Process                          │
│  │                  │◄──────────────────  $200 deducted                    │
│  │  ✗ TIMEOUT       │                  │                                    │
│  │                  │                  │                                    │
│  │ Withdraw $200    │                  │                                    │
│  │ key=A_001 (RETRY)│                  │                                    │
│  │──────────────────►                  │                                    │
│  │                  │ Check key A_001  │                                    │
│  │                  │ (EXISTS!)        │                                    │
│  │◄──────────────────  Return cached response                              │
│  │  Approved (same  │  NO second deduction                                 │
│  │  txn_id as first)│                  │                                    │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Deep Dive 4: Security

### Multi-Layer Security Architecture

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    SECURITY ARCHITECTURE                                     │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 1: Physical Security (ATM Terminal)                                 │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  • Tamper-evident enclosure with sensors                    │          │
│  │  • HSM (Hardware Security Module) for PIN encryption        │          │
│  │  • Encrypted hard drive (keys in HSM)                      │          │
│  │  • Camera for transaction photo capture                     │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Layer 2: Communication Security                                           │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  • TLS 1.3 for all ATM ↔ Gateway communication            │          │
│  │  • PIN encrypted at ATM keypad (never in plaintext)         │          │
│  │  • Mutual TLS (mTLS) authentication                        │          │
│  │  • VPN tunnel (ATM → bank network)                         │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Layer 3: PIN Processing                                                   │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  PIN entered on ATM keypad                                  │          │
│  │       │                                                     │          │
│  │       ▼                                                     │          │
│  │  HSM encrypts PIN with zone key → PIN Block                │          │
│  │       │                                                     │          │
│  │       ▼                                                     │          │
│  │  Transmitted encrypted to bank's HSM                       │          │
│  │       │                                                     │          │
│  │       ▼                                                     │          │
│  │  Bank HSM decrypts with zone key, re-encrypts with         │          │
│  │  storage key, compares with stored PIN hash                │          │
│  │       │                                                     │          │
│  │  PIN is NEVER in plaintext outside HSM                     │          │
│  │  3 failed attempts → card blocked                          │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Layer 4: Fraud Detection (Real-time)                                      │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  Rules Engine + ML Model:                                   │          │
│  │                                                              │          │
│  │  • Velocity check: > 3 withdrawals in 10 min → flag        │          │
│  │  • Geographic anomaly: LA then NYC in 1 hour → block       │          │
│  │  • Amount anomaly: withdrawal >> historical avg → flag     │          │
│  │  • Time anomaly: unusual hour for this customer → flag     │          │
│  │  • Compromised ATM: multiple failed PINs on same ATM       │          │
│  │                                                              │          │
│  │  Decision: APPROVE / CHALLENGE (extra verification) / BLOCK │          │
│  │  Latency: < 100ms (inline with authorization)               │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Deep Dive 5: High Availability & Failover

### Optimized: Active-Active Bank Gateway

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    HA ARCHITECTURE                                           │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐     ┌──────────────┐                                    │
│  │   ATM Pool    │     │  DNS / VIP   │                                    │
│  │  (100K ATMs)  │────►│  (Active-    │                                    │
│  └──────────────┘     │   Active)    │                                    │
│                        └──────┬───────┘                                    │
│                               │                                            │
│                    ┌──────────┼──────────┐                                │
│                    ▼          ▼          ▼                                │
│              ┌──────────┐ ┌──────────┐ ┌──────────┐                      │
│              │ Gateway  │ │ Gateway  │ │ Gateway  │                      │
│              │ DC-East  │ │ DC-West  │ │ DC-Central                      │
│              └────┬─────┘ └────┬─────┘ └────┬─────┘                      │
│                   │            │            │                             │
│                   └────────────┼────────────┘                             │
│                                │                                          │
│                    ┌───────────┼───────────┐                              │
│                    ▼           ▼           ▼                              │
│              ┌──────────┐ ┌──────────┐ ┌──────────┐                      │
│              │  DB      │ │  DB      │ │  DB      │                      │
│              │ Primary  │ │ Replica  │ │ Replica  │                      │
│              │ (writes) │ │ (reads)  │ │ (reads)  │                      │
│              └──────────┘ └──────────┘ └──────────┘                      │
│                                                                           │
│  Failover: If DC-East fails, DNS routes ATMs to DC-West                  │
│  RPO: 0 (synchronous replication for financial data)                     │
│  RTO: < 30 seconds (DNS failover)                                        │
│                                                                           │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Deep Dive 6: Reconciliation & Audit Trail

### Immutable Audit Log

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    AUDIT & RECONCILIATION                                    │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Every state change → append-only audit log:                               │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  Audit Event:                                                │          │
│  │  {                                                           │          │
│  │    "event_id": "aud_001",                                   │          │
│  │    "transaction_id": "txn_x1y2z3",                          │          │
│  │    "event_type": "WITHDRAWAL_AUTHORIZED",                   │          │
│  │    "timestamp": "2024-06-20T14:30:00.123Z",                │          │
│  │    "actor": "ATM_NYC_001",                                  │          │
│  │    "account_id": "acc_a1b2c3d4",                            │          │
│  │    "amount": 200.00,                                        │          │
│  │    "balance_before": 5432.10,                               │          │
│  │    "balance_after": 5432.10,                                │          │
│  │    "hold_amount": 200.00,                                   │          │
│  │    "metadata": {                                            │          │
│  │      "ip": "10.0.5.42",                                    │          │
│  │      "atm_location": "123 Main St, NYC"                    │          │
│  │    }                                                        │          │
│  │  }                                                           │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Storage: Append-only table (no UPDATE/DELETE allowed)                     │
│  Retention: 7 years (regulatory requirement)                               │
│  Backed up to: S3 + Glacier for long-term archival                        │
│                                                                             │
│  Daily Reconciliation:                                                     │
│  ┌─────────────────────────────────────────────────────────────┐          │
│  │  1. Sum of all ATM-reported dispensing = Sum of all DB debits│          │
│  │  2. Each ATM's cash level = starting - dispensed + deposited│          │
│  │  3. Flag any mismatches for manual investigation            │          │
│  │  4. Generate settlement reports for interbank transactions  │          │
│  └─────────────────────────────────────────────────────────────┘          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
