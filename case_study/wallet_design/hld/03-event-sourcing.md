# HLD-03: Event Sourcing

---

## 📍 PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHERE ARE WE IN THE JOURNEY?                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] HLD-01: Redis sharding - Fast but no atomicity                │
│   [✓] HLD-02: Saga pattern - Atomic but no audit trail              │
│                                                                      │
│   [→] YOU ARE HERE: Adding complete audit trail                      │
│                                                                      │
│   [ ] HLD-04: Raft consensus (fault tolerance)                      │
│   [ ] HLD-05: Final architecture (scaling)                          │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│   WHAT PROBLEM ARE WE SOLVING IN THIS FILE?                         │
│   ─────────────────────────────────────────                         │
│   "How do we keep complete history of all changes?"                 │
│                                                                      │
│   THE CURRENT PROBLEM (from HLD-02):                                │
│   ┌──────────────────────────────────────────────┐                  │
│   │ Database shows: alice.balance = 950          │                  │
│   │ Auditor asks: "How did it become 950?"       │                  │
│   │ You: "I don't know, we just update in place" │                  │
│   └──────────────────────────────────────────────┘                  │
│                                                                      │
│   THIS FILE WILL COVER:                                              │
│   1. The concept of Event Sourcing                                  │
│   2. The NAIVE approach (Database + Kafka) and WHY it fails        │
│   3. The BETTER approach (Local Event Log)                          │
│   4. Why single server is still a problem                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 THE PROBLEM: We Need Complete History

From HLD-02, we have Saga working for atomic transfers. But there's a new problem:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE AUDIT PROBLEM                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   CURRENT DATABASE STATE:                                            │
│   ┌────────────────────────────────┐                                │
│   │ accounts table                 │                                │
│   │ ──────────────                 │                                │
│   │ alice: $950                    │                                │
│   │ bob: $550                      │                                │
│   └────────────────────────────────┘                                │
│                                                                      │
│   AUDITOR: "Why does Alice have $950?"                              │
│   YOU: "That's what the database says."                             │
│   AUDITOR: "But she deposited $1000. Where did $50 go?"            │
│   YOU: "I... don't know? We update balance in place."              │
│   AUDITOR: "This is unacceptable for a financial system!" 😠        │
│                                                                      │
│   FOR FINANCIAL SYSTEMS WE NEED:                                     │
│   - See every transaction that ever happened                        │
│   - Prove how every penny moved                                     │
│   - Reconstruct balance at any point in time                        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 💡 THE CONCEPT: Event Sourcing

Instead of storing **current balance**, store **all events**:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     TRADITIONAL vs EVENT SOURCING                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   TRADITIONAL (Update in Place):                                     │
│   ────────────────────────────────                                  │
│   ┌────────────────────────────────┐                                │
│   │ accounts table                 │                                │
│   │ ──────────────                 │                                │
│   │ alice: $950     ← ONLY THIS    │  "How did it become $950?"    │
│   └────────────────────────────────┘   → 🤷 No idea!               │
│                                                                      │
│   ═══════════════════════════════════════════════════════════════   │
│                                                                      │
│   EVENT SOURCING (Append Only):                                      │
│   ─────────────────────────────                                     │
│   ┌────────────────────────────────────────────────────────┐        │
│   │ events table                                           │        │
│   │ ──────────────                                         │        │
│   │ seq │ event                                            │        │
│   │ ────┼────────────────────────────────────────────────  │        │
│   │  1  │ CREATED alice, initial_balance=$0                │        │
│   │  2  │ DEPOSIT alice, +$1000                            │        │
│   │  3  │ TRANSFER alice→bob, -$50                         │        │
│   └────────────────────────────────────────────────────────┘        │
│                                                                      │
│   "How did Alice get $950?"                                         │
│   → REPLAY: 0 + 1000 - 50 = $950 ✓                                  │
│                                                                      │
│   "What was her balance yesterday at 3pm?"                          │
│   → REPLAY events up to that time!                                   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Bank Statement vs Balance

**Traditional (Just Balance):**
```
Your bank shows: Balance: $950

You: "Wait, I thought I had $1000?"
Bank: "Nope, $950."
You: "Where did $50 go?"
Bank: "🤷 We only track current balance."
```

**Event Sourcing (Full Statement):**
```
Your bank shows:
Jan 10: Account opened with $0
Jan 10: Deposited $1000 → Balance: $1000
Jan 15: Sent $50 to Bob → Balance: $950
────────────────────────────────────────
Current Balance: $950

You: "Ah! I sent $50 to Bob. That's why!"
```

---

## 🏗️ NOW THE QUESTION: How Do We Build This System?

We want to store events. But we also have other requirements:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     REQUIREMENTS FOR OUR SYSTEM                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   REQUIREMENT 1: Store events permanently (for audit)               │
│   → Need a database                                                 │
│                                                                      │
│   REQUIREMENT 2: Fast balance lookups                                │
│   → Can't replay millions of events for every read                  │
│   → Need a cache                                                    │
│                                                                      │
│   REQUIREMENT 3: Notify other services                               │
│   → When transfer happens, notify:                                  │
│     - Notification service (send push notification)                 │
│     - Analytics service (track metrics)                             │
│     - Fraud detection (check patterns)                              │
│   → Need some kind of messaging                                     │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

This leads people to think: "I need Database AND Message Queue!"

---

## ❌ THE NAIVE APPROACH: Database + Kafka

### The Use Case

Many developers think:

> "I need to store events in a database for persistence,
> AND publish to Kafka so other services can react to events.
> So I'll write to both!"

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE NAIVE ARCHITECTURE                           │
│                     ──────────────────────                          │
│                                                                      │
│   USE CASE: Store events AND notify other services                  │
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                                                               │  │
│   │   [Client]                                                    │  │
│   │       │                                                       │  │
│   │       ↓                                                       │  │
│   │   [Wallet Service]                                            │  │
│   │       │                                                       │  │
│   │       ├──── WRITE 1 ────→ [PostgreSQL]                       │  │
│   │       │                   (Store events)                      │  │
│   │       │                                                       │  │
│   │       └──── WRITE 2 ────→ [Kafka]                            │  │
│   │                           (Notify other services)             │  │
│   │                                  │                            │  │
│   │                                  ├──→ [Notification Service]  │  │
│   │                                  ├──→ [Analytics Service]     │  │
│   │                                  └──→ [Fraud Detection]       │  │
│   │                                                               │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│   WHY DO DEVELOPERS THINK THEY NEED THIS?                           │
│   ─────────────────────────────────────────                        │
│   1. PostgreSQL for durability (events survive crashes)            │
│   2. Kafka for messaging (other services need to know)             │
│   3. Seems logical: "I need both, so I write to both"              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### The Actual Flow (Code)

Here's what the code looks like:

```python
class NaiveWalletService:
    def __init__(self, db, kafka_producer):
        self.db = db
        self.kafka = kafka_producer
    
    def transfer(self, from_acc: str, to_acc: str, amount: int):
        # Step 1: Validate
        if self.get_balance(from_acc) < amount:
            raise InsufficientFunds()
        
        # Step 2: Create event
        event = {
            "type": "TRANSFER",
            "from": from_acc,
            "to": to_acc,
            "amount": amount,
            "timestamp": now()
        }
        
        # Step 3: Write to Database (for persistence)
        self.db.insert("events", event)  # ← WRITE 1
        
        # Step 4: Publish to Kafka (for other services)
        self.kafka.publish("wallet-events", event)  # ← WRITE 2
        
        return "Success"
```

### 🧑‍🏫 Why This Seems Reasonable

The developer is thinking:
- "I need to STORE the event" → Database
- "I need to NOTIFY other services" → Kafka
- "So I write to both!"

This is a **very common pattern** in microservices. It's called "dual write" and it seems logical at first.

---

## 💥 THE PROBLEM: Dual Write Failures

### What If One Write Fails?

```
┌─────────────────────────────────────────────────────────────────────┐
│                     DUAL WRITE FAILURE SCENARIOS                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   SCENARIO A: Database succeeds, Kafka fails                        │
│   ─────────────────────────────────────────────                     │
│                                                                      │
│   self.db.insert("events", event)     → SUCCESS ✓                   │
│   self.kafka.publish("wallet-events", event)  → FAILED! 💥          │
│                                                                      │
│   RESULT:                                                            │
│   - Database: Event is stored ✓                                     │
│   - Kafka: Event was never published ✗                              │
│   - Other services: Never notified about this transfer!             │
│   - Fraud detection: Misses suspicious pattern!                     │
│                                                                      │
│   ═══════════════════════════════════════════════════════════════   │
│                                                                      │
│   SCENARIO B: Database fails, Kafka succeeds                        │
│   ─────────────────────────────────────────────                     │
│                                                                      │
│   self.db.insert("events", event)     → FAILED! 💥                  │
│   self.kafka.publish("wallet-events", event)  → SUCCESS ✓           │
│                                                                      │
│   RESULT:                                                            │
│   - Database: No record of this event ✗                             │
│   - Kafka: Event was published ✓                                    │
│   - Other services: Think transfer happened!                        │
│   - Reality: Transfer never actually happened!                      │
│   - User gets notification "Transfer complete" but money didn't move!│
│                                                                      │
│   ═══════════════════════════════════════════════════════════════   │
│                                                                      │
│   SCENARIO C: First write succeeds, then service crashes            │
│   ─────────────────────────────────────────────────────────         │
│                                                                      │
│   self.db.insert("events", event)     → SUCCESS ✓                   │
│   💥 SERVICE CRASHES HERE 💥                                         │
│   self.kafka.publish(...)             → NEVER EXECUTED              │
│                                                                      │
│   RESULT: Same as Scenario A                                        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Two Ledgers Problem

Imagine you're an accountant keeping two ledgers:
- **Official Ledger** (Database)
- **Daily Summary** (Kafka)

You're supposed to write every transaction to BOTH.

**Monday:**
- Write to Official Ledger ✓
- Your pen runs out of ink before writing to Summary!
- Official Ledger: $100 transfer recorded
- Summary: Nothing recorded

**Now these two books are OUT OF SYNC forever!**

How do you fix this? 
- You could manually sync them... but what if you don't notice?
- What if Summary Book was already sent to auditors?

**This is exactly the dual-write problem.**

---

### Why Can't We Just Use a Transaction?

```
┌─────────────────────────────────────────────────────────────────────┐
│                     "CAN'T WE USE A TRANSACTION?"                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ATTEMPT 1: Database transaction                                    │
│   ─────────────────────────────────                                 │
│   BEGIN TRANSACTION;                                                │
│   INSERT INTO events (...);     -- This is in the transaction      │
│   kafka.publish(...);           -- ❌ Kafka is NOT in transaction!  │
│   COMMIT;                                                            │
│                                                                      │
│   PROBLEM: Kafka is a SEPARATE SYSTEM.                              │
│   Database transactions don't extend to Kafka!                      │
│                                                                      │
│   ═══════════════════════════════════════════════════════════════   │
│                                                                      │
│   ATTEMPT 2: Two-Phase Commit (2PC)                                  │
│   ─────────────────────────────────                                 │
│   You COULD use 2PC across Database and Kafka...                    │
│                                                                      │
│   PROBLEMS:                                                          │
│   - Very complex to implement                                       │
│   - Very slow (need both systems to agree)                          │
│   - Kafka doesn't natively support 2PC                              │
│   - If coordinator fails, both systems blocked                      │
│                                                                      │
│   NOT WORTH IT for high-throughput systems!                         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ✅ THE BETTER APPROACH: Single Source of Truth

### The Key Insight

Instead of writing to TWO places, write to ONE place and derive the rest:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE BETTER ARCHITECTURE                          │
│                     ─────────────────────                           │
│                                                                      │
│   PRINCIPLE: Write to ONE place. Derive everything else.            │
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                                                               │  │
│   │   [Client]                                                    │  │
│   │       │                                                       │  │
│   │       ↓                                                       │  │
│   │   [Wallet Service]                                            │  │
│   │       │                                                       │  │
│   │       └──── SINGLE WRITE ────→ [Event Log]                   │  │
│   │                                 (Local File)                  │  │
│   │                                      │                        │  │
│   │                                      ↓                        │  │
│   │                           ┌─────────────────────┐             │  │
│   │                           │ Event gets applied: │             │  │
│   │                           │ - Update cache      │             │  │
│   │                           │ - Notify listeners  │             │  │
│   │                           └─────────────────────┘             │  │
│   │                                      │                        │  │
│   │                                      ├──→ [Balance Cache]     │  │
│   │                                      ├──→ [Notification]      │  │
│   │                                      └──→ [Analytics]         │  │
│   │                                                               │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│   KEY DIFFERENCES:                                                   │
│   ───────────────                                                   │
│   1. SINGLE WRITE: Only write to event log                          │
│   2. DERIVED: Other services read from the same log                 │
│   3. NO SYNC ISSUES: One source of truth                            │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 One Ledger, Many Readers

Instead of:
- Write to Official Ledger
- Write to Summary Book
- Hope they stay in sync...

Do this:
- Write to ONE Master Ledger
- Summary Book is just a **view** of the Master Ledger
- If they're out of sync, re-derive Summary from Master

**The Master Ledger is the single source of truth.**

---

## 📝 THE LOCAL EVENT LOG APPROACH

### How It Works

```
┌─────────────────────────────────────────────────────────────────────┐
│                     LOCAL EVENT SOURCING                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌───────────────────────────────────────────────────────────┐     │
│   │                    SINGLE SERVER                           │     │
│   │                                                            │     │
│   │   [Command: Transfer $100 Alice→Bob]                      │     │
│   │         │                                                  │     │
│   │         ↓                                                  │     │
│   │   ┌─────────────┐                                         │     │
│   │   │  VALIDATE   │  Check: Does Alice have $100?           │     │
│   │   │  (read from │  Read from in-memory cache (fast!)      │     │
│   │   │   cache)    │                                         │     │
│   │   └─────────────┘                                         │     │
│   │         │                                                  │     │
│   │         ↓ (if valid)                                       │     │
│   │   ┌─────────────┐                                         │     │
│   │   │ APPEND TO   │  Write events to local file:            │     │
│   │   │ EVENT LOG   │  - DEBIT alice 100                      │     │
│   │   │ (single     │  - CREDIT bob 100                       │     │
│   │   │  write!)    │                                         │     │
│   │   └─────────────┘                                         │     │
│   │         │                                                  │     │
│   │         ↓                                                  │     │
│   │   ┌─────────────┐                                         │     │
│   │   │ UPDATE      │  Update in-memory cache:                │     │
│   │   │ CACHE       │  alice: 1000 → 900                      │     │
│   │   │             │  bob: 500 → 600                         │     │
│   │   └─────────────┘                                         │     │
│   │                                                            │     │
│   │   ┌─────────────────────────────────────────────────────┐ │     │
│   │   │  EVENT LOG (on disk) - THE SOURCE OF TRUTH          │ │     │
│   │   │  ─────────────────────────────────────────────────  │ │     │
│   │   │  E1: CREATED alice 0                                │ │     │
│   │   │  E2: DEPOSIT alice 1000                             │ │     │
│   │   │  E3: CREATED bob 0                                  │ │     │
│   │   │  E4: DEPOSIT bob 500                                │ │     │
│   │   │  E5: DEBIT alice 100      ← NEW                     │ │     │
│   │   │  E6: CREDIT bob 100       ← NEW                     │ │     │
│   │   └─────────────────────────────────────────────────────┘ │     │
│   │                                                            │     │
│   │   ┌─────────────────────────────────────────────────────┐ │     │
│   │   │  BALANCE CACHE (in memory) - DERIVED, NOT TRUTH     │ │     │
│   │   │  ─────────────────────────────────────────────────  │ │     │
│   │   │  alice: 900                                         │ │     │
│   │   │  bob: 600                                           │ │     │
│   │   └─────────────────────────────────────────────────────┘ │     │
│   │                                                            │     │
│   └───────────────────────────────────────────────────────────┘     │
│                                                                      │
│   ON SERVER RESTART:                                                 │
│   ─────────────────                                                 │
│   1. Cache is empty (memory was cleared)                            │
│   2. Read event log from disk                                       │
│   3. Replay all events to rebuild cache                             │
│   4. Ready to serve requests!                                       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ✅ The Most Important Terminology: Append vs Commit vs Apply

This section exists because these three words sound similar but mean **different things** in real payment/ledger systems.

### 1) **Append** (write the event to the log)

**Append** means: *"Add the event to the end of the event log (or `events` table)."*

- It is the **single write** to the **source of truth**.
- In a file-based log, append is literally “write at end of file”.
- In a DB-backed event store, append is “`INSERT INTO events (...)`”.

At this moment we have recorded a **fact** like:
- `FUNDS_DEBITED(account=alice, amount=50, step_id=...)`

### 2) **Commit** (make the append durable + agreed-upon)

**Commit** means: *"The append is now durable and will survive crashes, and (if distributed) it is agreed upon by the system."*

There are two common meanings, depending on architecture:

- **Single-node (local log / single DB):**
  - Commit = the write is durable (e.g., `fsync` / DB transaction commit).
  - After commit, we can say: **the event happened** (it is official).

- **Distributed log (Raft / replicated partitions):**
  - Append happens first on the leader’s log.
  - Commit happens only after replication/consensus (e.g., quorum acknowledges).
  - After commit, the system guarantees the event will not “disappear” due to a single node failure.

> **Key point:** In event sourcing, the business fact becomes true when the event is **committed to the event log** — not when caches update.

### 3) **Apply** (update derived state / projections)

**Apply** means: *"Consume a committed event and update a projection (read model)."*

Examples of projections:
- “Current account balance” table/cache
- “Daily volume per merchant” analytics
- “User notification inbox”

Apply is where you see code like:
- `balance -= amount`

But that balance is a **derived view**. It is not the source of truth.

If the projection is lost or behind:
- you **replay** events from the log and rebuild the projection
- you do **not** “guess” balances by trusting the last cached value

### ⚠️ Why this matters (the crash/retry confusion)

If you treat the balance cache/projection as “truth”, crashes become dangerous:
- you can end up with “balance updated, but step/event not recorded”
- retries can double-apply and double-debit

In a correct event-sourced system:
- **Truth** = committed events in the log
- **Projections** = rebuildable caches

### How this demo maps to real life

This repo’s demo compresses concepts for simplicity:

- `EventStore.append(event)` is effectively **append + commit** (single in-memory store).
- Callbacks run immediately, so `StateMachine.apply_event(event)` happens “right after”.

In real systems, those can be separated:

- Commit happens on the write path (event log)
- Apply happens asynchronously (projectors), often with their own idempotency

---

## 🧾 Real payment systems mental model (ledger-first)

Most payment systems are **ledger-first**:

- The **ledger/event log** is authoritative: a sequence of immutable postings/events.
- “Current balance” is almost always a **materialized view** for performance.
- “What happened?” and “what was the balance at time T?” are answered by the ledger.

This is why event sourcing is a natural fit for money movement:
- auditability
- replayability
- deterministic reconstruction

### The Code

```python
class LocalWalletService:
    def __init__(self):
        self.event_log = open("events.log", "a+")  # Append-only file
        self.balances = {}  # In-memory cache
        self._replay_events()  # Rebuild cache from log on startup
    
    def transfer(self, from_acc: str, to_acc: str, amount: int):
        # Step 1: Validate (from cache - instant!)
        if self.balances.get(from_acc, 0) < amount:
            raise InsufficientFunds()
        
        # Step 2: Create events
        events = [
            f"DEBIT|{from_acc}|{amount}",
            f"CREDIT|{to_acc}|{amount}"
        ]
        
        # Step 3: SINGLE WRITE - append to event log
        for event in events:
            self.event_log.write(event + "\n")
        self.event_log.flush()  # Make durable
        
        # Step 4: Update cache
        self.balances[from_acc] -= amount
        self.balances[to_acc] = self.balances.get(to_acc, 0) + amount
        
        return "Success"
    
    def _replay_events(self):
        """On startup, rebuild cache by replaying all events"""
        self.event_log.seek(0)
        for line in self.event_log:
            event_type, account, amount = line.strip().split("|")
            amount = int(amount)
            if event_type == "DEBIT":
                self.balances[account] = self.balances.get(account, 0) - amount
            elif event_type == "CREDIT":
                self.balances[account] = self.balances.get(account, 0) + amount
```

---

## 📊 COMPARISON: Naive vs Better Approach

```
┌─────────────────────────────────────────────────────────────────────┐
│                     NAIVE vs BETTER APPROACH                         │
├───────────────────────┬─────────────────────┬───────────────────────┤
│       Aspect          │   NAIVE (DB+Kafka)  │   BETTER (Local Log)  │
├───────────────────────┼─────────────────────┼───────────────────────┤
│ Number of writes      │ 2 (DB + Kafka)      │ 1 (Event log only)    │
├───────────────────────┼─────────────────────┼───────────────────────┤
│ Consistency           │ Can get out of sync │ Always consistent     │
├───────────────────────┼─────────────────────┼───────────────────────┤
│ Failure handling      │ Complex (2 systems) │ Simple (1 system)     │
├───────────────────────┼─────────────────────┼───────────────────────┤
│ Speed                 │ Slow (2 network     │ Fast (local disk      │
│                       │ round trips)        │ write only)           │
├───────────────────────┼─────────────────────┼───────────────────────┤
│ Other services        │ Subscribe to Kafka  │ Subscribe to event    │
│                       │                     │ log (or internal pub) │
├───────────────────────┼─────────────────────┼───────────────────────┤
│ Source of truth       │ Unclear (DB? Kafka?)│ Clear (Event log)     │
└───────────────────────┴─────────────────────┴───────────────────────┘
```

---

## 🚀 WHY IS APPEND-ONLY FAST?

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHY APPEND-ONLY IS SO FAST                       │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   TRADITIONAL DATABASE (Random I/O):                                │
│   ──────────────────────────────────                                │
│   To update Alice's balance:                                        │
│   1. Find where Alice's row is (SEEK)                               │
│   2. Read old value (READ)                                          │
│   3. Calculate new value (COMPUTE)                                  │
│   4. Write new value (SEEK + WRITE)                                 │
│                                                                      │
│   = Multiple disk seeks = SLOW (~5-10ms)                            │
│                                                                      │
│   ═══════════════════════════════════════════════════════════════   │
│                                                                      │
│   EVENT LOG (Sequential I/O):                                        │
│   ────────────────────────────                                      │
│   To record Alice's transfer:                                       │
│   1. Write event at END of file (APPEND)                            │
│                                                                      │
│   = Just one append = FAST (~0.1ms)                                 │
│                                                                      │
│   Sequential writes: 50-100x FASTER than random writes!             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Diary vs Encyclopaedia

**Traditional DB = Editing an Encyclopaedia**
1. Open encyclopaedia
2. Find "A" section
3. Find "Alice" page
4. Erase old balance
5. Write new balance

Lots of flipping around!

**Event Log = Writing in a Diary**
1. Open to last page
2. Write: "Jan 15: Alice sent $100 to Bob"
3. Done!

No flipping, no erasing.

---

## ⚠️ THE REMAINING PROBLEM: Single Server

Everything we built is on ONE server:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     SINGLE POINT OF FAILURE                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌───────────────────────────────────────────────────────────┐     │
│   │                    OUR SINGLE SERVER                       │     │
│   │                                                            │     │
│   │   [Event Log on disk]        [Balance Cache in memory]    │     │
│   │                                                            │     │
│   └───────────────────────────────────────────────────────────┘     │
│                          │                                           │
│                          ↓                                           │
│                    💥 SERVER DIES 💥                                 │
│                          │                                           │
│                          ↓                                           │
│   ┌───────────────────────────────────────────────────────────┐     │
│   │   - Cache: GONE (was in memory)                           │     │
│   │   - Event log: Maybe corrupted if disk failed             │     │
│   │   - Service: COMPLETELY UNAVAILABLE                       │     │
│   └───────────────────────────────────────────────────────────┘     │
│                                                                      │
│   We need 99.99% uptime = max 52 minutes downtime per YEAR.         │
│   One server crash could take HOURS to recover!                     │
│                                                                      │
│   SOLUTION: Replicate the event log across multiple servers!        │
│   This is what HLD-04 (Raft consensus) will cover.                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 KEY TAKEAWAYS

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHAT WE LEARNED                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   1. THE NAIVE APPROACH (DB + Kafka) FAILS                          │
│      - Use case: Store events + notify other services               │
│      - Problem: Dual write can get out of sync                      │
│      - Can't use transactions across different systems              │
│                                                                      │
│   2. SINGLE SOURCE OF TRUTH IS BETTER                               │
│      - Write to ONE place: Event Log                                │
│      - Derive everything else from it                               │
│      - No sync issues possible                                      │
│                                                                      │
│   3. APPEND-ONLY IS FAST                                             │
│      - Sequential writes: 50-100x faster than random                │
│      - No seeking, just append at end                               │
│                                                                      │
│   4. CACHE IS DERIVED, NOT TRUTH                                     │
│      - Balance cache is just for fast reads                         │
│      - If lost, replay events to rebuild                            │
│      - Event log is the real source of truth                        │
│                                                                      │
│   5. SINGLE SERVER IS STILL FRAGILE                                  │
│      - Need replication for fault tolerance                         │
│      - Next: Raft consensus!                                         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ➡️ What's Next?

**THE PROBLEM WE JUST DISCOVERED:**
> How do we survive server failures?

**The Solution:**
- Replicate the event log across 3+ servers
- Use Raft consensus to keep them in sync
- If one dies, others continue

→ **[HLD-04: Distributed Event Sourcing with Raft](./04-distributed-event-sourcing.md)**

---

## 📍 UPDATED PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     JOURNEY PROGRESS                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] HLD-01: Redis sharding (fast but no atomicity)                │
│   [✓] HLD-02: Saga pattern (atomic but no audit trail)             │
│   [✓] HLD-03: Event sourcing (audit trail!) ← COMPLETED             │
│                                                                      │
│   PROBLEMS SOLVED:                                                   │
│   ✓ Storage mechanism (key-value)                                   │
│   ✓ Sharding strategy (hash-based)                                  │
│   ✓ Atomicity (Saga pattern)                                        │
│   ✓ Audit trail (Event sourcing)                                    │
│   ✓ Fast writes (Append-only log)                                   │
│                                                                      │
│   DATA MODEL CLARIFIED:                                              │
│   ✓ Event log = SOURCE OF TRUTH (on disk)                           │
│   ✓ Balance cache = derived from events (in memory)                 │
│   ✓ No dual write (single write to event log)                       │
│                                                                      │
│   PROBLEMS REMAINING:                                                │
│   ✗ Single point of failure (one server)                           │
│   ✗ Limited throughput (one server can't handle 1M TPS)            │
│                                                                      │
│   NEXT: How to survive server failures?                              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```
