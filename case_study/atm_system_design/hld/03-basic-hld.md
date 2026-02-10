# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive ATM system architecture.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐
  │   ATM Terminal   │────►│   Bank Gateway   │────►│  Core Banking    │
  │                 │◄────│   (Single)       │◄────│  System          │
  │  1. Read card   │     │                  │     │                  │
  │  2. Get PIN     │     │  Just forwards   │     │  Single DB with  │
  │  3. Send to     │     │  requests        │     │  accounts table  │
  │     gateway     │     │                  │     │                  │
  │  4. Dispense    │     └──────────────────┘     └────────┬─────────┘
  │                 │                                        │
  └─────────────────┘                                ┌───────┴────────┐
                                                     │  PostgreSQL    │
                                                     │  (Single)      │
                                                     │                │
                                                     │  accounts      │
                                                     │  transactions  │
                                                     │  cards         │
                                                     └────────────────┘
```

### Naive Withdrawal Flow

```python
def withdraw(account_id, amount, atm_id):
    # Step 1: Check balance
    account = db.query("SELECT * FROM accounts WHERE id = ?", account_id)

    if account.balance < amount:
        return Error("INSUFFICIENT_FUNDS")

    # Step 2: Deduct balance
    db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?",
               amount, account_id)

    # Step 3: Record transaction
    db.execute("INSERT INTO transactions ...", ...)

    # Step 4: Tell ATM to dispense
    return Success(dispense_amount=amount)

    # PROBLEM: What if ATM fails to dispense after Step 2?
    # Money is deducted but user didn't get cash!
```

---

## 3. Problems with V1

```
┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: Non-Atomic      │  Money deducted but  │  Balance updated, then ATM    │
│  Withdrawal          │  cash not dispensed  │  dispenser jams → customer    │
│                      │  = customer loses $  │  loses money                  │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: Race Condition  │  Double-spend        │  Two ATMs withdraw            │
│  (No Locking)        │  possible            │  simultaneously: both read    │
│                      │                      │  same balance, both deduct    │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: No Idempotency  │  Retry creates       │  Network timeout → ATM        │
│                      │  duplicate deduction │  retries → two deductions     │
│                      │                      │  for one withdrawal           │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: Network Failure │  ATM becomes useless │  Network down = no service    │
│  = No Service        │  during outage       │  100K ATMs down at once       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: Single Gateway  │  Single point of     │  Gateway crash = all ATMs     │
│                      │  failure             │  lose connectivity            │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: No Fraud        │  Stolen cards        │  No pattern detection, no     │
│  Detection           │  drain accounts      │  velocity checks, no geo      │
│                      │                      │  anomaly detection            │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: PIN in Transit  │  PIN interception    │  PIN sent as plaintext in     │
│                      │  risk                │  request body                 │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P8: No Audit Trail  │  Cannot resolve      │  No immutable log of all      │
│                      │  disputes            │  operations and state changes │
│                      │                      │                               │
└──────────────────────┴──────────────────────┴───────────────────────────────┘
```

---

## 4. Optimization Roadmap

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          OPTIMIZATION ROADMAP                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Deep Dive 1: Transaction Atomicity (Two-Phase Withdrawal)                  │
│  Solve: P1 (Non-atomic), P2 (Race condition)                               │
│                                                                              │
│  Deep Dive 2: Network Partition & Offline Mode                              │
│  Solve: P4 (Network failure = no service)                                   │
│                                                                              │
│  Deep Dive 3: Idempotency & Duplicate Prevention                           │
│  Solve: P3 (Retry creates duplicates)                                       │
│                                                                              │
│  Deep Dive 4: Security (PIN, Encryption, Fraud Detection)                  │
│  Solve: P6 (No fraud detection), P7 (PIN in transit)                       │
│                                                                              │
│  Deep Dive 5: High Availability & Failover                                 │
│  Solve: P5 (Single gateway)                                                │
│                                                                              │
│  Deep Dive 6: Reconciliation & Audit Trail                                 │
│  Solve: P8 (No audit trail)                                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
