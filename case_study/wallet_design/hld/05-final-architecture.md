# HLD-05: Final Architecture

---

## 📍 PROGRESS TRACKER - THE COMPLETE JOURNEY

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE COMPLETE JOURNEY                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] HLD-01: Redis sharding                                        │
│       Problem: "How to store wallet data fast?"                     │
│       Solution: Redis key-value                                     │
│       New Problem: No atomicity across nodes                        │
│                                                                      │
│   [✓] HLD-02: Distributed Transactions                              │
│       Problem: "How to make transfers atomic?"                      │
│       Solution: Saga pattern (do, undo if fail)                    │
│       New Problem: No audit trail (updates in place)               │
│                                                                      │
│   [✓] HLD-03: Event Sourcing                                         │
│       Problem: "How to keep complete history?"                      │
│       Solution: Store events, not balances                         │
│       New Problem: Single server = single point of failure         │
│                                                                      │
│   [✓] HLD-04: Distributed Event Sourcing                            │
│       Problem: "How to survive server failures?"                    │
│       Solution: Raft consensus (3+ server replication)             │
│       New Problem: One Raft group = limited throughput             │
│                                                                      │
│   [→] HLD-05: Final Architecture (YOU ARE HERE)                      │
│       Problem: "How to scale to 1,000,000 TPS?"                     │
│       Solution: Multiple Raft groups + Saga coordination           │
│       ALL REQUIREMENTS MET! ✓                                        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 REQUIREMENTS CHECK

| Requirement | Target | How We Achieve It |
|-------------|--------|-------------------|
| **Throughput** | 1,000,000 TPS | 100 partitions × 10,000 TPS each |
| **Availability** | 99.99% | Raft replication (survives failures) |
| **Atomicity** | Full ACID | Saga pattern for cross-partition |
| **Auditability** | Complete history | Event sourcing (append-only logs) |

---

## 🏗️ THE COMPLETE ARCHITECTURE

```
┌─────────────────────────────────────────────────────────────────────┐
│                     FINAL ARCHITECTURE                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│                          [CLIENTS]                                   │
│                   Mobile App / Web App / API                        │
│                              │                                       │
│                              ↓                                       │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                   LAYER 1: API GATEWAY                       │   │
│   │   - Load balancing                                           │   │
│   │   - Authentication (JWT)                                     │   │
│   │   - Rate limiting                                            │   │
│   │   - Idempotency check                                        │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ↓                                       │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                   LAYER 2: SAGA COORDINATOR                  │   │
│   │   - Routes to correct partition                              │   │
│   │   - Coordinates cross-partition transfers                   │   │
│   │   - Handles compensation on failure                         │   │
│   │   - Tracks saga state in DB                                 │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│              ┌───────────────┼───────────────┐                      │
│              ↓               ↓               ↓                      │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │
│   │  Partition 0 │  │  Partition 1 │  │ Partition N  │             │
│   │ (Raft Group) │  │ (Raft Group) │  │ (Raft Group) │             │
│   │              │  │              │  │              │             │
│   │ ┌──────────┐ │  │ ┌──────────┐ │  │ ┌──────────┐ │             │
│   │ │  Leader  │ │  │ │  Leader  │ │  │ │  Leader  │ │             │
│   │ │ Follower │ │  │ │ Follower │ │  │ │ Follower │ │             │
│   │ │ Follower │ │  │ │ Follower │ │  │ │ Follower │ │             │
│   │ └──────────┘ │  │ └──────────┘ │  │ └──────────┘ │             │
│   │              │  │              │  │              │             │
│   │ Event Log    │  │ Event Log    │  │ Event Log    │             │
│   │ Balance Cache│  │ Balance Cache│  │ Balance Cache│             │
│   └──────────────┘  └──────────────┘  └──────────────┘             │
│                                                                      │
│   Accounts A-M       Accounts N-P       Accounts Q-Z                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Bank with Multiple Branches

Think of this like a **massive bank:**

**Layer 1: Security Gate (API Gateway)**
- Guards check your ID (authentication)
- Direct you to an available teller (load balancing)
- Make sure you're not spamming (rate limiting)

**Layer 2: Branch Manager (Saga Coordinator)**
- Handles complex requests involving multiple departments
- "Transfer between branches? Let me coordinate"
- Keeps notes on every transaction in progress

**Layer 3: Bank Vaults (Partitioned Raft Groups)**
- Each vault handles specific account ranges
- Three guards per vault (Leader + 2 Followers)
- If one guard is sick, others continue working

---

## 🔄 THE COMPLETE TRANSFER FLOW

### Same Partition Transfer (Simple)

When Alice and Bob are in the SAME partition:

```mermaid
sequenceDiagram
    participant C as Client
    participant AG as API Gateway
    participant P0 as Partition 0<br/>(has Alice & Bob)
    
    C->>AG: "Send $100 Alice→Bob"
    AG->>P0: Process transfer
    
    Note over P0: Both accounts are HERE!<br/>Single atomic operation
    
    P0->>P0: Debit Alice, Credit Bob
    P0-->>AG: Success!
    AG-->>C: "Transfer complete!"
```

**Why is this simple?**
- Both accounts in same partition
- One Raft group handles it atomically
- No coordination needed!

---

### Cross-Partition Transfer (Saga)

When Alice is in Partition 0 and Bob is in Partition 1:

```mermaid
sequenceDiagram
    participant C as Client
    participant AG as API Gateway
    participant SC as Saga Coordinator
    participant P0 as Partition 0<br/>(Alice: $1000)
    participant P1 as Partition 1<br/>(Bob: $500)
    
    C->>AG: "Send $100 Alice→Bob"
    AG->>SC: Process transfer
    
    Note over SC: Create saga record<br/>saga_id = 12345
    
    rect rgb(205, 255, 205)
        Note over SC,P1: STEP 1: Debit Alice
        SC->>P0: Debit Alice $100
        Note over P0: Raft consensus<br/>2/3 agree → Commit
        P0-->>SC: Done! (Alice: $900)
        Note over SC: saga.state = DEBITED
    end
    
    rect rgb(205, 255, 205)
        Note over SC,P1: STEP 2: Credit Bob
        SC->>P1: Credit Bob $100
        Note over P1: Raft consensus<br/>2/3 agree → Commit
        P1-->>SC: Done! (Bob: $600)
        Note over SC: saga.state = COMPLETED
    end
    
    SC-->>AG: Transfer complete!
    AG-->>C: "Sent $100 to Bob ✓"
```

### 🧑‍🏫 Step-by-Step Story

1. **Alice opens app:** "Send $100 to Bob"

2. **API Gateway checks:**
   - Is this really Alice? ✓ (JWT token)
   - Is she spamming? ✓ (Rate limit OK)
   - Did she tap twice? ✓ (Unique ID)

3. **Saga Coordinator creates checklist:**
   - saga_id: 12345
   - from: alice (Partition 0)
   - to: bob (Partition 1)
   - amount: $100
   - state: STARTED

4. **Step 1: Debit Alice**
   - Coordinator → Partition 0: "Debit Alice $100"
   - Partition 0 Leader: "Let me replicate to followers..."
   - 2/3 confirm → Committed!
   - saga.state = DEBITED

5. **Step 2: Credit Bob**
   - Coordinator → Partition 1: "Credit Bob $100"
   - Partition 1 Leader: "Let me replicate..."
   - 2/3 confirm → Committed!
   - saga.state = COMPLETED

6. **Done!**
   - Alice sees: "Sent $100 to Bob ✓"

---

## 🛡️ FAILURE HANDLING

### Scenario: Bob's Account is Closed

```mermaid
sequenceDiagram
    participant SC as Saga Coordinator
    participant P0 as Partition 0<br/>(Alice: $1000)
    participant P1 as Partition 1<br/>(Bob: CLOSED)
    
    Note over SC: saga_id = 12345<br/>saga.state = STARTED
    
    rect rgb(255, 250, 205)
        Note over SC,P1: STEP 1: Debit Alice
        SC->>P0: Debit Alice $100
        P0-->>SC: Done! (Alice: $900)
        Note over SC: saga.state = DEBITED
    end
    
    rect rgb(255, 205, 205)
        Note over SC,P1: STEP 2: Credit Bob (FAILS!)
        SC->>P1: Credit Bob $100
        P1-->>SC: ❌ ERROR: Account closed!
        Note over SC: saga.state = COMPENSATING
    end
    
    rect rgb(205, 255, 255)
        Note over SC,P0: COMPENSATION: Undo Step 1
        SC->>P0: Credit Alice $100 (UNDO)
        P0-->>SC: Done! (Alice: $1000)
        Note over SC: saga.state = COMPENSATED
    end
    
    SC-->>C: "Transfer failed: Bob's account is closed"
```

### 🧑‍🏫 The Refund Story

1. We took $100 from Alice ✓
2. But wait... Bob's account is closed!
3. Alice has $900 and Bob can't receive it
4. **Compensation:** Refund Alice's $100
5. Alice is back to $1000
6. No money lost!

---

### Scenario: Saga Coordinator Dies

```
┌─────────────────────────────────────────────────────────────────────┐
│                     COORDINATOR FAILURE RECOVERY                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   BEFORE CRASH:                                                      │
│   ┌──────────────────────────────────────────────────────┐          │
│   │  Saga #12345                                         │          │
│   │  State: DEBITED                                      │          │
│   │  ☑ Step 1: Debit Alice $100                         │          │
│   │  ☐ Step 2: Credit Bob $100 (not done yet)           │          │
│   └──────────────────────────────────────────────────────┘          │
│                                                                      │
│   💥 COORDINATOR CRASHES                                             │
│                                                                      │
│   ON RESTART:                                                        │
│   1. New coordinator scans saga database                            │
│   2. Finds saga #12345 with state = DEBITED                        │
│   3. "Step 1 done, Step 2 not done. Let me finish!"                │
│   4. Retries Step 2: Credit Bob                                     │
│   5. If success → saga.state = COMPLETED                            │
│   6. If fail → Compensate Step 1                                    │
│                                                                      │
│   KEY: Saga database remembers everything!                          │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Manager's Notepad Saves the Day

The Project Manager was halfway through Alice→Bob transfer:
- Took money from Alice ✓
- About to give to Bob...
- 💥 Manager faints!

**Why we're OK:**
- Manager wrote everything in notepad (Saga DB)
- New manager picks up the notepad
- "Saga #12345... Step 1 done, Step 2 pending"
- New manager finishes the job!

---

## 📊 CAPACITY PLANNING

```
┌─────────────────────────────────────────────────────────────────────┐
│                     HOW MANY SERVERS DO WE NEED?                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   TARGET: 1,000,000 transfers per second                            │
│                                                                      │
│   PARTITION LAYER:                                                   │
│   - Each partition: 10,000 TPS                                      │
│   - Partitions needed: 1,000,000 / 10,000 = 100                    │
│   - With 2x safety margin: 200 partitions                          │
│   - Servers per partition: 3 (for Raft)                             │
│   - Raft servers: 200 × 3 = 600                                     │
│                                                                      │
│   COORDINATION LAYER:                                                │
│   - Saga coordinators: 20 (stateless, scalable)                    │
│   - API gateways: 50                                                │
│                                                                      │
│   TOTAL: ~670 servers                                               │
│                                                                      │
│   COST:                                                              │
│   - 670 servers × $500/month = $335,000/month                      │
│                                                                      │
│   ALTERNATIVE (naive sharded database):                             │
│   - Would need ~2,000 servers = $1,000,000/month                   │
│                                                                      │
│   SAVINGS: $665,000/month = $8 million/year! 🎉                    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📋 THE DATA MODEL (FINAL CLARIFICATION)

Your question was: "What is the source of truth?"

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE COMPLETE DATA MODEL                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   EACH PARTITION HAS:                                                │
│                                                                      │
│   1. EVENT LOG (SOURCE OF TRUTH - on disk, replicated)              │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  seq  │ timestamp  │ type     │ account │ amount │ saga_id  │   │
│   │ ─────┼────────────┼──────────┼─────────┼────────┼───────── │   │
│   │  1   │ 10:00:00   │ CREATED  │ alice   │   0    │          │   │
│   │  2   │ 10:00:01   │ DEPOSIT  │ alice   │ +1000  │          │   │
│   │  3   │ 10:30:00   │ DEBIT    │ alice   │ -100   │ saga_123 │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   2. BALANCE CACHE (derived, in-memory, for fast reads)             │
│   ┌────────────────────────────────┐                                │
│   │  account  │  balance           │                                │
│   │ ──────────┼─────────────────── │                                │
│   │  alice    │  900               │ ← computed from events         │
│   └────────────────────────────────┘                                │
│                                                                      │
│   On restart: Replay events → rebuild cache                         │
│                                                                      │
│   ═══════════════════════════════════════════════════════════════   │
│                                                                      │
│   SAGA COORDINATOR HAS:                                              │
│                                                                      │
│   3. SAGA STATE TABLE (for tracking cross-partition transfers)      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  saga_id  │ state       │ from_acc │ to_acc │ amount │ ... │   │
│   │ ──────────┼─────────────┼──────────┼────────┼────────┼──── │   │
│   │  saga_123 │ COMPLETED   │ alice    │ bob    │ 100    │     │   │
│   │  saga_124 │ DEBITED     │ carol    │ dave   │ 50     │     │   │
│   │  saga_125 │ COMPENSATED │ eve      │ frank  │ 200    │     │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Quick Answers

**Q: Does the wallet have a balance field?**
A: Yes, as a CACHE for fast reads. But it's computed from events.

**Q: What is the source of truth?**
A: The EVENT LOG. Balance cache is just for speed.

**Q: Where does Kafka fit?**
A: It doesn't! We write directly to local event log. No dual-write problem.

**Q: Where does Saga state live?**
A: In a separate Saga State Table, used for coordination and recovery.

---

## 🎯 FINAL SUMMARY: THE EVOLUTION

```
┌─────────────────────────────────────────────────────────────────────┐
│                     HOW WE GOT HERE                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   V1: REDIS                                                          │
│   ├── ✅ Fast                                                        │
│   ├── ❌ No atomicity across nodes                                  │
│   └── ❌ Data lost on crash                                         │
│                                                                      │
│   V2: DATABASE + SAGA                                                │
│   ├── ✅ Atomic transfers                                            │
│   ├── ❌ No history (updates in place)                              │
│   └── ❌ Slow writes                                                 │
│                                                                      │
│   V3: EVENT SOURCING                                                 │
│   ├── ✅ Complete audit trail                                        │
│   ├── ✅ Fast sequential writes                                      │
│   └── ❌ Single server = single point of failure                    │
│                                                                      │
│   V4: EVENT SOURCING + RAFT                                          │
│   ├── ✅ Survives server failures                                    │
│   ├── ✅ Auto-recovery                                               │
│   └── ❌ One Raft group = limited throughput                        │
│                                                                      │
│   V5: FINAL ARCHITECTURE                                             │
│   ├── ✅ 1,000,000 TPS (multiple Raft groups)                       │
│   ├── ✅ 99.99% uptime (Raft replication)                           │
│   ├── ✅ Complete history (event sourcing)                          │
│   ├── ✅ Handles failures (Saga compensation)                       │
│   └── ✅ Fast reads (CQRS)                                           │
│                                                                      │
│   ALL REQUIREMENTS MET! 🎉                                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📚 CONCEPTS QUICK REFERENCE

| Concept | What It Does | Where It Lives |
|---------|--------------|----------------|
| **Event Sourcing** | Stores events, derives state | Each partition's event log |
| **Raft Consensus** | Replicates across 3 servers | Within each partition |
| **CQRS** | Separates read/write paths | Reads from cache, writes to log |
| **Saga Pattern** | Coordinates cross-partition ops | Saga Coordinator |
| **Sharding** | Splits accounts across partitions | hash(account_id) % N |

---

## 📚 Next Steps

For implementation details:

→ **[LLD: Data Models](../lld/01-data-models.md)** - The exact schemas
→ **[LLD: Implementation](../lld/02-implementation-snippets.md)** - Working code

---

## 📖 References

1. [Raft Consensus Paper](https://raft.github.io/raft.pdf)
2. [Martin Fowler - Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)
3. [Martin Fowler - CQRS](https://martinfowler.com/bliki/CQRS.html)
4. [Saga Pattern](https://microservices.io/patterns/data/saga.html)
5. [Designing Data-Intensive Applications](https://dataintensive.net/)
