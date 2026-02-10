# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive bank account service architecture.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────┐
  │   API Clients    │
  │  (Web, Mobile,   │
  │   ATM, Partners) │
  └────────┬────────┘
           │
           ▼
  ┌──────────────────────────────┐
  │      Load Balancer           │
  └──────────────┬───────────────┘
                 │
       ┌─────────┼─────────┐
       ▼         ▼         ▼
  ┌─────────┐ ┌─────────┐ ┌─────────┐
  │ API 1   │ │ API 2   │ │ API N   │
  │         │ │         │ │         │
  │ All ops │ │         │ │         │
  │ in one  │ │         │ │         │
  │ monolith│ │         │ │         │
  └────┬────┘ └────┬────┘ └────┬────┘
       │           │           │
       └───────────┼───────────┘
                   │
                   ▼
  ┌──────────────────────────────┐
  │     Primary PostgreSQL DB    │
  │                              │
  │  accounts | transactions     │
  │                              │
  └──────────────────────────────┘
```

### Naive Transfer Code

```python
def transfer(from_id, to_id, amount):
    # Read both balances
    from_acc = db.query("SELECT * FROM accounts WHERE id = ?", from_id)
    to_acc = db.query("SELECT * FROM accounts WHERE id = ?", to_id)

    if from_acc.balance < amount:
        raise InsufficientFunds()

    # Update both — NOT ATOMIC!
    db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", amount, from_id)
    db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", amount, to_id)

    # What if crash happens between the two UPDATEs?
    # Money disappears! Deducted from A, never credited to B.

    # Record transactions
    db.execute("INSERT INTO transactions ...", ...)
    db.execute("INSERT INTO transactions ...", ...)
```

---

## 3. Problems with V1

```
┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: Non-Atomic      │  Money can disappear │  Crash between debit and     │
│  Transfer            │  or be created       │  credit = inconsistent state  │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: Deadlock        │  Concurrent transfers│  A→B and B→A simultaneously: │
│                      │  can deadlock        │  both lock their source,     │
│                      │                      │  wait for target forever     │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: Race Condition  │  Double-spend or     │  Two concurrent withdrawals  │
│                      │  negative balance    │  both read same balance,     │
│                      │                      │  both proceed               │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: No Double-Entry │  Can't verify        │  Only recording transaction  │
│  Bookkeeping         │  system integrity    │  records, not proper ledger  │
│                      │                      │  entries                     │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: No Idempotency  │  Retry creates       │  Network timeout + retry =   │
│                      │  duplicate deduction │  two transfers executed       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: Single DB       │  Scalability limit   │  200M accounts + 10K TPS     │
│                      │                      │  exceeds single DB capacity  │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: No Audit Trail  │  Cannot resolve      │  No immutable record of      │
│                      │  disputes, fails     │  state changes; can't        │
│                      │  compliance          │  reconstruct history         │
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
│  Deep Dive 1: ACID Transactions & Transfer Atomicity                        │
│  Solve: P1 (Non-atomic), P3 (Race condition)                               │
│                                                                              │
│  Deep Dive 2: Deadlock Prevention (Lock Ordering)                           │
│  Solve: P2 (Deadlock on concurrent transfers)                               │
│                                                                              │
│  Deep Dive 3: Double-Entry Bookkeeping                                      │
│  Solve: P4 (No integrity verification)                                      │
│                                                                              │
│  Deep Dive 4: Idempotency                                                   │
│  Solve: P5 (Duplicate on retry)                                            │
│                                                                              │
│  Deep Dive 5: Database Sharding                                             │
│  Solve: P6 (Single DB scalability)                                          │
│                                                                              │
│  Deep Dive 6: Event Sourcing & Audit Trail                                  │
│  Solve: P7 (No audit trail)                                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
