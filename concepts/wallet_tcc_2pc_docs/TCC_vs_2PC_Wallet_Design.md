# Distributed Money Movement in Wallet Systems: 2PC vs TCC (Try–Confirm–Cancel)
**A detailed, practical guide with crash scenarios, design rules, recovery strategies, and production decision framework**  
*(Designed for Wallet-to-Wallet transfers and general distributed transactional systems)*

---

## Table of Contents
1. [Why this topic matters](#1-why-this-topic-matters)
2. [The core problem: distributed atomicity](#2-the-core-problem-distributed-atomicity)
3. [Two-Phase Commit (2PC)](#3-two-phase-commit-2pc)
   - [How 2PC works](#how-2pc-works)
   - [2PC LLD (components + state)](#2pc-lld-components--state)
   - [Failure modes in 2PC (where it fails)](#failure-modes-in-2pc-where-it-fails)
4. [TCC (Try–Confirm–Cancel)](#4-tcc-tryconfirmcancel)
   - [What TCC really is](#what-tcc-really-is)
   - [The crash scenario you raised (TryDebit succeeded, TryCredit crashed)](#the-crash-scenario-you-raised-trydebit-succeeded-trycredit-crashed)
   - [TCC rules (non-negotiable)](#tcc-rules-non-negotiable)
   - [Recovery strategies](#recovery-strategies)
   - [Where TCC is appropriate vs not](#where-tcc-is-appropriate-vs-not)
5. [Do all scalable systems use TCC?](#5-do-all-scalable-systems-use-tcc)
6. [Decision framework: should *you* use TCC?](#6-decision-framework-should-you-use-tcc)
7. [Practical implementation checklist](#7-practical-implementation-checklist)
8. [How to store/read this later in PyCharm](#8-how-to-storeread-this-later-in-pycharm)
9. [Appendix: Minimal code patterns](#9-appendix-minimal-code-patterns)
10. [Glossary](#10-glossary)

---

## 1) Why this topic matters
Wallet systems are among the most difficult distributed systems because:
- Money must never be created or destroyed due to bugs, retries, outages, or partial failures
- Transfers span multiple entities (debit wallet, credit wallet, ledger)
- Systems are distributed across services, databases, and networks
- Crashes can happen at any point

Any design must be safe under:
- service crashes
- coordinator crashes
- network partitions
- duplicate deliveries
- timeouts and retries
- partial execution

---

## 2) The core problem: distributed atomicity
A wallet-to-wallet transfer touches multiple resources:

**Transfer ₹100 from A → B**
- Debit A
- Credit B
- Record ledger entry (source of truth)

If failures happen mid-operation, you can see:
- debit succeeded, credit failed → money disappears (unacceptable)
- credit succeeded, debit failed → money created (unacceptable)
- duplicated retries → double debit/credit
- ledger doesn’t match wallet balances

**Goal:** Achieve correctness across multiple services/databases.

---

## 3) Two-Phase Commit (2PC)

### How 2PC works
2PC is a distributed transaction protocol with:
- **Coordinator**
- **Participants** (wallet A, wallet B, ledger)

**Phase 1: Prepare**
Coordinator asks participants: “Can you commit?”
Participants:
- validate constraints
- lock resources
- write a prepare log
- return YES/NO

**Phase 2: Commit**
If all YES → Coordinator sends COMMIT  
Else → Coordinator sends ABORT

2PC is conceptually strong: “all or nothing”.

---

### 2PC LLD (components + state)
**Coordinator stores:**
- transfer_transaction table
- status machine:
  - INITIATED → PREPARING → PREPARED → COMMITTING → COMMITTED
  - INITIATED → PREPARING → ABORTING → ABORTED
  - UNKNOWN for uncertain outcomes

**Participants store:**
- prepared logs: txn_id → state (PREPARED/COMMITTED/ABORTED)
- locks on resources during PREPARED state
- idempotent operations for prepare/commit/abort

---

### Failure modes in 2PC (where it fails)
Even with correct code, 2PC has fundamental operational problems:

1) **Coordinator crashes after PREPARE** (blocking problem)
- participants remain PREPARED holding locks
- wallets can become unusable while locks are held

2) **Network partition during COMMIT**
- coordinator cannot reach some participants
- some commit, some don’t
- coordinator may mark txn UNKNOWN and needs probing logic

3) **Participant crashes after PREPARE**
- lock stays until service restarts/recover
- reduces availability

4) **Commit ACK lost**
- coordinator retries COMMIT
- if commit is not perfectly idempotent → double-debit/credit

5) **High throughput causes lock contention**
- 2PC requires locks held across phases
- throughput collapses under load

**Bottom line:** 2PC is correct but can block and reduce availability.  
This is why wallet systems typically avoid 2PC at large scale.

---

## 4) TCC (Try–Confirm–Cancel)

### What TCC really is
TCC is a distributed transaction pattern where:
- TRY reserves resources (no irreversible changes)
- CONFIRM finalizes (irreversible)
- CANCEL compensates (undo reservation)

**TCC uses business-level reservations** rather than global locks.

In wallet context:
- TRY(DEBIT): move funds from available → frozen
- TRY(CREDIT): create pending credit reservation
- CONFIRM: finalize debit/credit, post ledger
- CANCEL: release funds and drop pending credit

---

### The crash scenario you raised (TryDebit succeeded, TryCredit crashed)

**Scenario:**
- Orchestrator begins transfer
- TryDebit(A) succeeded → A funds frozen
- Orchestrator crashes before TryCredit(B) completes

**State:**
- Debit reservation exists (A frozen)
- Credit reservation does not exist (B untouched)
- Transfer status is TRYING (or unknown, if crash before status write)

✅ **This is expected and safe in TCC** because:
- No final debit happened; only frozen funds
- No credit was applied
- System can retry TryCredit or cancel debit reservation later

**How it resolves (only two valid outcomes):**
1. Retry TryCredit → if successful, proceed to CONFIRM
2. If TryCredit fails after retries/timeouts, CANCEL debit reservation

This is why TCC is designed around:
- durable reservations
- idempotency
- retries and timeouts
- recovery jobs

---

### TCC rules (non-negotiable)
To be crash-safe, every TCC system must follow these rules:

#### Rule 1: TRY must be durable + idempotent
- store reservation record with `txn_id` UNIQUE
- if same txn_id arrives again → return the prior result (no double-reserve)

#### Rule 2: CONFIRM must be idempotent
- if already confirmed → OK
- if reservation missing but already confirmed earlier → OK
- must not double apply credits/debits

#### Rule 3: CANCEL must be idempotent
- if already cancelled → OK
- if reservation never existed → OK
- must not double-release funds

#### Rule 4: Every step must assume at-least-once delivery
- network timeouts and retries cause duplicates
- message queues may deliver duplicates

#### Rule 5: Orchestrator must not rely on memory state
- transfer state must be stored in DB
- orchestrator can crash and restart safely

#### Rule 6: There must be a timeout/expiry mechanism
- frozen funds must not stay frozen forever
- use `expires_at` on reservations
- run cleanup job to cancel expired reservations

#### Rule 7: Recovery job is mandatory
- detect stuck transactions
- re-drive TRY/CONFIRM/CANCEL based on state and timeouts

---

### Recovery strategies
The winning pattern in production is:

1) **Durable transaction record**
- `transfer_transaction(txn_id, status, retry_count, error, created_at...)`

2) **Durable reservations**
- `wallet_reservation(txn_id, wallet_id, type, status, expires_at...)`

3) **Recovery scheduler**
Runs periodically:
- if status TRYING/TRIED for too long → retry confirm
- if status TRYING for too long and credit not reserved → cancel debit
- if confirm partially done → retry confirm until all participants confirmed

4) **Expiry cleanup**
- auto cancel debit holds that are TRIED but never confirmed

5) **Ledger idempotency**
- ledger posting must be idempotent: txn_id unique index

6) **Reconciliation (final safety net)**
Nightly or continuous:
- recompute balances from ledger
- compare with stored balances
- detect and correct mismatches

---

### Where TCC is appropriate vs not

#### Use TCC when:
- operations span multiple services/DBs
- correctness must be very high (money, inventory)
- you can reserve resources safely
- you can compensate (cancel is meaningful)
- you need high availability (avoid blocking locks)

**Popular uses:**
- Wallet transfers (freeze funds)
- Card authorization → capture later
- Inventory reservation for checkout
- Seat booking systems
- Credit limit reservations
- Split payments and settlements

#### Avoid TCC when:
- side effects cannot be undone
- “Try” is irreversible
- compensation is impossible or very expensive

**Examples:**
- Bank rail transfer (IMPS/UPI) where money already moved externally
- Sending email/SMS
- Shipping a package

These are better handled by:
- Saga (orchestration + compensations)
- escrow/settlement layers
- ledger-first eventual consistency

---

## 5) Do all scalable systems use TCC?
✅ No.

Different systems use different mechanisms depending on domain needs:

1) **Single DB / single shard**
- use DB transactions + row locks
- serializable isolation or optimistic concurrency

2) **Multi-DB / microservices**
- use TCC for reservable resources
- or Saga for workflows
- or event sourcing
- or transactional outbox + idempotent consumers

3) **Distributed databases**
- Spanner/Cockroach/Yugabyte provide cross-node transactions
- still expensive and may not fit all constraints

**TCC is chosen when correctness is high and resources are reservable.**  
Not every service needs it, because TCC adds complexity and operational cost.

---

## 6) Decision framework: should *you* use TCC?
Use TCC if all are true:
- multi-service/multi-db write required
- correctness must be near-perfect
- you can freeze/reserve resources
- you can undo reservations (cancel is correct)
- your system needs to continue operating during partial outages

Don’t use TCC if:
- you can put data in one DB transaction
- you can tolerate eventual consistency without reservations
- operations are irreversible
- complexity outweighs benefit

---

## 7) Practical implementation checklist

### Idempotency
- txn_id generated client-side or server-side
- unique constraint on reservation and ledger entry by txn_id

### Storage
- transfer_transaction table for state machine
- wallet_reservation table with expires_at

### State machine design
- INITIATED → TRYING → TRIED → CONFIRMING → CONFIRMED
- INITIATED → TRYING → CANCELLING → CANCELLED

### Recovery + timeout
- background job scans transactions for stuck states
- cancel or confirm based on age, retries, and reservation presence

### Observability
- metrics:
  - frozen funds total
  - stuck txns count
  - retries count
- logs by txn_id
- alerts on high stuck count or mismatch

### Reconciliation
- periodic recompute ledger-based balances
- alert + fix mismatches

---

## 8) How to store/read this later in PyCharm

### Option A (Best): Save as Markdown inside your project
1. Create folder: `docs/`
2. Create file: `docs/tcc_vs_2pc_wallet.md`
3. Paste this document inside it
4. In PyCharm:
   - Right-click file → “Open Preview” (Markdown rendering)

### Option B: Convert into a PyCharm-friendly “notes” module
Create: `docs/tcc_notes.py`
Use triple-quoted strings and keep links.

### Option C: Put code + docs together
Create repository layout:

```
wallet-tcc-2pc/
  docs/
    tcc_vs_2pc_wallet.md
  src/
    two_phase_commit/
    tcc/
  README.md
```

### Option D: Export to PDF
- Use Markdown preview → “Export to PDF”
- Or use `pandoc` locally if you have it installed.

### Option E: Use Notion / Confluence (if preferred)
- Paste markdown into Notion
- Add diagrams + links to your repo

---

## 9) Appendix: Minimal code patterns

### A) Idempotent Reservation Pattern (Try)
- insert reservation with txn_id unique
- if conflict → treat as retry and return existing state

### B) Confirm pattern
- if reservation already CONFIRMED → OK
- else apply finalize and set CONFIRMED

### C) Cancel pattern
- if reservation already CANCELLED → OK
- else release resources and set CANCELLED

### D) Background recovery loop
- query txns where status in (TRYING, TRIED, CONFIRMING, CANCELLING)
- apply deterministic retry logic based on timestamps and retry counts

---

## 10) Glossary
- **Idempotency:** multiple calls produce same final effect as one call.
- **Reservation/Frozen funds:** funds moved to a held state, not final debit.
- **Compensation:** undoing a previous step logically.
- **At-least-once delivery:** messages/calls can happen multiple times.
- **Outbox pattern:** store event in DB transaction, publish later.
- **Reconciliation:** periodic verification/correction of state using source of truth.

---

## Summary
- **2PC:** strong atomicity but can block and reduce availability.
- **TCC:** uses reservation + confirm/cancel; survives crashes with idempotency, recovery jobs, and timeouts.
- In modern wallet systems, **TCC + ledger-first + reconciliation** is the standard scalable approach.

---
