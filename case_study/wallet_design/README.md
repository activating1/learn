# Digital Wallet System Design

## 📚 What This Document Is About

We're designing a **digital wallet backend** that can handle:
- **1 million transfers per second**
- **99.99% uptime** (only 52 minutes downtime per year)
- **Complete audit trail** (can prove how every penny moved)
- **Transactional guarantees** (money never disappears or duplicates)

---

## 🎯 The Core Problem

```
Alice wants to send $100 to Bob.
Both have digital wallets in our system.

Simple, right? Wrong.

PROBLEM: Alice's wallet and Bob's wallet might be on DIFFERENT servers.
         How do we guarantee BOTH the debit AND credit happen together?
         
If we debit Alice but fail to credit Bob = $100 VANISHED!
If we credit Bob but fail to debit Alice = $100 CREATED FROM NOTHING!
```

---

## 🗺️ THE COMPLETE JOURNEY MAP

This is the progression of solutions. **Each file solves a problem but reveals a new one.**

| File | Problem We're Solving | Solution | New Problem Created |
|------|----------------------|----------|---------------------|
| **[HLD-01](./hld/01-in-memory-solution.md)** | How to store wallet balances fast? | Redis (in-memory key-value) | ❌ No atomicity across servers, no durability |
| **[HLD-02](./hld/02-distributed-transactions.md)** | How to make operations atomic across servers? | 2PC, TC/C, Saga patterns | ❌ Updates overwrite data - no history/audit trail |
| **[HLD-03](./hld/03-event-sourcing.md)** | How to have complete audit trail? | Event Sourcing (store events, not balances) | ❌ Single server = single point of failure |
| **[HLD-04](./hld/04-distributed-event-sourcing.md)** | How to survive server failures? | Raft consensus (replicate across servers) | ❌ Single Raft group = limited throughput |
| **[HLD-05](./hld/05-final-architecture.md)** | How to scale to 1M TPS? | Sharding (multiple Raft groups) + Saga | ✅ All requirements met! |

---

## 🔑 KEY CONCEPTS YOU'LL LEARN

### 1. Event Sourcing (The "No Balance Field" Approach)

**Your Question:** "Does the wallet have a balance field?"

**Answer:** 
- **Source of Truth = EVENT LOG** (list of all transactions)
- **Balance Field = OPTIONAL CACHE** (for fast reads, computed from events)

```
TRADITIONAL DATABASE:
┌────────────────────────┐
│ accounts table         │
│ ─────────────────────  │
│ id: alice              │
│ balance: 950           │  ← This is ALL we have. Where did $50 go? 🤷
└────────────────────────┘

EVENT SOURCING:
┌─────────────────────────────────────┐
│ events table (SOURCE OF TRUTH)      │
│ ───────────────────────────────────│
│ 1. CREATED alice, initial=$0        │
│ 2. DEPOSIT alice, +$1000            │
│ 3. TRANSFER alice→bob, -$50         │  ← Full history!
└─────────────────────────────────────┘
                ↓ (computed on demand or cached)
┌────────────────────────┐
│ balance_cache          │
│ ─────────────────────  │
│ alice: 950             │  ← Just a cache, not the truth
└────────────────────────┘
```

### 2. Why External Queue? (And Why We DON'T Use It)

**Your Question:** "Why do we need external queue like Kafka?"

**Answer: We actually recommend AGAINST using external queues for the core transaction path!**

Here's why the document mentions it:

```
HLD-03 discusses external queue as a NAIVE APPROACH that DOESN'T WORK:

NAIVE ARCHITECTURE (with Kafka):
┌─────────┐    ┌─────────┐    ┌─────────┐
│ Service │ → │  Kafka  │ → │Database │
└─────────┘    └─────────┘    └─────────┘
     └──────────────┘
       DUAL WRITE!
       
PROBLEM: We write to TWO places (Kafka AND Database).
         What if Kafka succeeds but Database fails?
         They're now OUT OF SYNC!
         
SOLUTION: Don't use external queue. Write to LOCAL event log only.
          The event log IS the database.
```

### 3. The Data Model (Clarified)

```
┌────────────────────────────────────────────────────────────────────┐
│                    WHAT IS THE SOURCE OF TRUTH?                     │
├────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   SOURCE OF TRUTH = EVENT LOG (append-only file/table)             │
│   ┌─────────────────────────────────────────────────────────────┐  │
│   │  seq  │  timestamp   │  event_type  │  data                 │  │
│   ├───────┼──────────────┼──────────────┼───────────────────────│  │
│   │  1    │  10:00:00    │  CREATED     │  {id:alice, bal:0}    │  │
│   │  2    │  10:00:01    │  DEPOSIT     │  {id:alice, amt:1000} │  │
│   │  3    │  10:30:00    │  DEBIT       │  {id:alice, amt:100}  │  │
│   │  4    │  10:30:00    │  CREDIT      │  {id:bob, amt:100}    │  │
│   └─────────────────────────────────────────────────────────────┘  │
│                                                                     │
│   DERIVED STATE = IN-MEMORY CACHE (for fast reads)                 │
│   ┌────────────────────────────────┐                               │
│   │  account  │  balance (cached)  │                               │
│   ├───────────┼────────────────────│                               │
│   │  alice    │  900               │  ← computed: 0+1000-100      │
│   │  bob      │  100               │  ← computed: 0+100           │
│   └────────────────────────────────┘                               │
│                                                                     │
│   If cache is lost (server restart), REPLAY events to rebuild it. │
│                                                                     │
└────────────────────────────────────────────────────────────────────┘
```

---

## 📁 Documentation Structure

```
wallet_design/
├── README.md                          # ← YOU ARE HERE
├── 01-problem-statement.md            # Requirements & Constraints
├── 02-api-design.md                   # RESTful API Design
│
├── hld/                               # High-Level Design (read in order!)
│   ├── 01-in-memory-solution.md       # Try 1: Redis (fails on atomicity)
│   ├── 02-distributed-transactions.md # Try 2: 2PC/Saga (no audit trail)
│   ├── 03-event-sourcing.md           # Try 3: Event sourcing (single server)
│   ├── 04-distributed-event-sourcing.md # Try 4: Raft (limited scale)
│   └── 05-final-architecture.md       # FINAL: All pieces together!
│
└── lld/                               # Low-Level Design
    ├── 01-data-models.md              # Database schemas
    └── 02-implementation-snippets.md  # Code examples
```

---

## 🚀 Reading Order

**Follow this exact order to understand the progression:**

1. **[01-problem-statement.md](./01-problem-statement.md)** - What are we building?
2. **[02-api-design.md](./02-api-design.md)** - What's the API?
3. **[hld/01-in-memory-solution.md](./hld/01-in-memory-solution.md)** - First attempt (fails)
4. **[hld/02-distributed-transactions.md](./hld/02-distributed-transactions.md)** - Fix atomicity
5. **[hld/03-event-sourcing.md](./hld/03-event-sourcing.md)** - Add audit trail
6. **[hld/04-distributed-event-sourcing.md](./hld/04-distributed-event-sourcing.md)** - Add fault tolerance
7. **[hld/05-final-architecture.md](./hld/05-final-architecture.md)** - Put it all together

---

## 💡 Quick Answers to Common Questions

### Q: Does the wallet table have a balance column?
**A:** The balance can be stored as a **cached value** for fast reads, but it's NOT the source of truth. The event log is. The cached balance is recomputed from events on startup.

### Q: Why not just use a traditional database with transactions?
**A:** 
1. Traditional DBs don't scale to 1M TPS
2. Updating balance in place loses history (no audit trail)
3. Transactions across servers are slow (2PC blocking)

### Q: What is Event Sourcing in simple terms?
**A:** Instead of storing "Alice has $900", store "Alice was created → Alice deposited $1000 → Alice sent $100 to Bob". The balance ($900) is calculated from these events.

### Q: Why do we need Saga pattern?
**A:** When Alice (Server A) sends money to Bob (Server B), we can't do a single atomic transaction across servers. Saga breaks it into steps: "Debit Alice" then "Credit Bob". If "Credit Bob" fails, we undo "Debit Alice".

### Q: What is Raft?
**A:** A way to replicate data across 3+ servers so if one dies, the others continue. Requires majority (2/3) to agree before committing.

---

## 📊 Final Architecture Preview

```
┌─────────────────────────────────────────────────────────────────┐
│                    THE COMPLETE SOLUTION                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   [Client]                                                       │
│       ↓                                                          │
│   [Load Balancer] ──→ [API Gateway]                             │
│                            ↓                                     │
│                   [Saga Coordinator]                             │
│                    ↓              ↓                              │
│        [Partition 0]         [Partition 1]                       │
│        (Raft Group)          (Raft Group)                        │
│        ┌─────────┐           ┌─────────┐                        │
│        │ Leader  │           │ Leader  │                        │
│        │ Follow1 │           │ Follow1 │                        │
│        │ Follow2 │           │ Follow2 │                        │
│        └─────────┘           └─────────┘                        │
│                                                                  │
│   Each partition:                                                │
│   - Has its own event log (source of truth)                     │
│   - Has its own in-memory balance cache                         │
│   - Handles ~10,000 TPS                                         │
│                                                                  │
│   100 partitions = 1,000,000 TPS                                │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📖 References

- [Raft Consensus Algorithm](https://raft.github.io/)
- [Martin Fowler - Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)
- [Martin Fowler - CQRS](https://martinfowler.com/bliki/CQRS.html)
- [Saga Pattern](https://microservices.io/patterns/data/saga.html)
