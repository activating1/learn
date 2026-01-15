# Problem Statement & Requirements

## 🎯 The Business Context

Payment platforms like PayPal, Venmo, and digital banks provide **digital wallet services** to customers. These wallets allow users to:

1. **Store money** - Add funds from bank cards or bank accounts
2. **Spend money** - Pay for products/services online
3. **Transfer money** - Send money directly to other users on the same platform

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         DIGITAL WALLET ECOSYSTEM                          │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│    ┌─────────────┐         ┌─────────────┐         ┌─────────────┐       │
│    │   Bank A    │         │   Digital   │         │   Bank B    │       │
│    │   Account   │◄───────►│   Wallet    │◄───────►│   Account   │       │
│    └─────────────┘  Add $  │   Platform  │  Add $  └─────────────┘       │
│                            └──────┬──────┘                                │
│                                   │                                       │
│                    ┌──────────────┼──────────────┐                       │
│                    ▼              ▼              ▼                       │
│              ┌──────────┐   ┌──────────┐   ┌──────────┐                  │
│              │  User A  │   │  User B  │   │  User C  │                  │
│              │  Wallet  │──►│  Wallet  │──►│  Wallet  │                  │
│              │  $500    │$50│  $300    │$25│  $150    │                  │
│              └──────────┘   └──────────┘   └──────────┘                  │
│                          Direct P2P Transfers                             │
│                       (Fast, Usually Free)                                │
└──────────────────────────────────────────────────────────────────────────┘
```

### Why Digital Wallets Over Bank Transfers?

| Aspect | Bank-to-Bank | Digital Wallet P2P |
|--------|--------------|-------------------|
| **Speed** | 1-3 business days | Instant |
| **Fees** | Often charged | Usually free |
| **Availability** | Business hours | 24/7 |
| **International** | Complex, expensive | Simple (same platform) |

---

## 📋 Functional Requirements

Based on the interview discussion, we need to focus on:

### Core Feature: Balance Transfer

> **Design a backend system that supports cross-wallet balance transfer operations.**

```
┌────────────────────────────────────────────────────────────────┐
│                    BALANCE TRANSFER OPERATION                   │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   BEFORE:                        AFTER:                        │
│   ┌─────────────┐                ┌─────────────┐               │
│   │  Account A  │                │  Account A  │               │
│   │  Balance:   │                │  Balance:   │               │
│   │   $1,000    │                │    $900     │               │
│   └─────────────┘                └─────────────┘               │
│                                                                 │
│   ┌─────────────┐                ┌─────────────┐               │
│   │  Account B  │   ──────►      │  Account B  │               │
│   │  Balance:   │   Transfer     │  Balance:   │               │
│   │    $500     │    $100        │    $600     │               │
│   └─────────────┘                └─────────────┘               │
│                                                                 │
│   INVARIANT: Total money in system remains CONSTANT            │
│              ($1,500 before = $1,500 after)                    │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

---

## ⚡ Non-Functional Requirements

### 1. Performance: 1,000,000 TPS

```
┌────────────────────────────────────────────────────────────────┐
│                     SCALE REQUIREMENTS                          │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Target: 1,000,000 transactions per second                    │
│                                                                 │
│   Context:                                                      │
│   ├── PayPal processes ~200 TPS on average                     │
│   ├── Visa processes ~1,700 TPS on average                     │
│   ├── Peak times can be 10-100x average                        │
│   └── We're designing for extreme scale                        │
│                                                                 │
│   Why so high?                                                  │
│   ├── Future-proofing                                          │
│   ├── Global platform ambitions                                │
│   └── Handles flash sales, promotions, etc.                    │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### 2. Reliability: 99.99% Availability

```
┌────────────────────────────────────────────────────────────────┐
│                   AVAILABILITY TARGETS                          │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   99.99% = "Four Nines"                                        │
│                                                                 │
│   Allowed Downtime:                                             │
│   ├── Per Year:  52.56 minutes                                 │
│   ├── Per Month: 4.38 minutes                                  │
│   ├── Per Week:  1.01 minutes                                  │
│   └── Per Day:   8.64 seconds                                  │
│                                                                 │
│   Implications:                                                 │
│   ├── No single points of failure                              │
│   ├── Automatic failover required                              │
│   ├── Rolling deployments only                                 │
│   └── Redundancy at every layer                                │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### 3. Correctness: ACID Transactions

```
┌────────────────────────────────────────────────────────────────┐
│                   ACID REQUIREMENTS                             │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   A - ATOMICITY                                                 │
│       "All or nothing" - Both debit AND credit succeed,        │
│       or neither does. No partial transfers.                   │
│                                                                 │
│   C - CONSISTENCY                                               │
│       System moves from one valid state to another.            │
│       Total money in system remains constant.                  │
│                                                                 │
│   I - ISOLATION                                                 │
│       Concurrent transfers don't interfere.                    │
│       No double-spending, no lost updates.                     │
│                                                                 │
│   D - DURABILITY                                                │
│       Once confirmed, transfer survives crashes.               │
│       Data persisted to stable storage.                        │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### 4. Reproducibility: Full Audit Trail

```
┌────────────────────────────────────────────────────────────────┐
│                   REPRODUCIBILITY REQUIREMENT                   │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   THE PROBLEM:                                                  │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │  Bank Statement: Account A has $1,000                   │  │
│   │  Our System:     Account A has $1,050                   │  │
│   │                                                         │  │
│   │  Discrepancy: $50 - But WHY? When? How?                │  │
│   └─────────────────────────────────────────────────────────┘  │
│                                                                 │
│   THE SOLUTION:                                                 │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │  Maintain complete history of ALL changes               │  │
│   │  Replay from beginning to reconstruct any point in time │  │
│   │                                                         │  │
│   │  Event Log:                                             │  │
│   │  ├── T1: Account A created with $0                     │  │
│   │  ├── T2: Deposit $500 to Account A                     │  │
│   │  ├── T3: Transfer $100 from A to B                     │  │
│   │  ├── T4: Deposit $600 to Account A                     │  │
│   │  └── T5: Transfer $50 from A to C                      │  │
│   │                                                         │  │
│   │  Current Balance = Replay(T1 → T5) = $950              │  │
│   └─────────────────────────────────────────────────────────┘  │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

---

## 📐 Back-of-the-Envelope Estimation

### Database Node Calculation

```
┌────────────────────────────────────────────────────────────────┐
│                   CAPACITY PLANNING                             │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Assumption: Single DB node handles ~1,000 TPS                │
│   (Based on TPC-E benchmarks for typical hardware)             │
│                                                                 │
│   For 1,000,000 TPS:                                           │
│   ├── Simple calculation: 1,000,000 / 1,000 = 1,000 nodes     │
│   │                                                            │
│   └── BUT WAIT! Each transfer = 2 operations                  │
│       ├── Operation 1: Debit from source account              │
│       └── Operation 2: Credit to destination account          │
│                                                                 │
│   Actual operations: 1,000,000 × 2 = 2,000,000 ops/sec        │
│   Nodes required: 2,000,000 / 1,000 = 2,000 nodes             │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### Node Count vs Per-Node Performance

```
┌─────────────────────────────────────────────────────────────────┐
│  Per-Node TPS  │  Nodes for 1M TPS  │  Hardware Cost Impact    │
├────────────────┼────────────────────┼──────────────────────────┤
│      100       │      20,000        │  Extremely High $$$$     │
│    1,000       │       2,000        │  High $$$                │
│   10,000       │         200        │  Moderate $$             │
│  100,000       │          20        │  Low $                   │
└─────────────────────────────────────────────────────────────────┘

Key Insight: Maximizing per-node TPS reduces infrastructure costs
```

---

## 🚧 The Core Challenges

### Challenge 1: Distributed Atomicity

```
┌────────────────────────────────────────────────────────────────┐
│                 THE DISTRIBUTED ATOMICITY PROBLEM               │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Account A is on Node 1, Account B is on Node 2               │
│                                                                 │
│   ┌──────────┐                     ┌──────────┐                │
│   │  Node 1  │                     │  Node 2  │                │
│   │ ──────── │                     │ ──────── │                │
│   │ Acct A   │                     │ Acct B   │                │
│   │ $1,000   │                     │ $500     │                │
│   └────┬─────┘                     └────┬─────┘                │
│        │                                │                       │
│        │    Transfer $100 A → B         │                       │
│        │                                │                       │
│        ▼                                ▼                       │
│   Step 1: A = A - 100              Step 2: B = B + 100         │
│   (A now $900)                     (B now $600)                │
│        │                                │                       │
│        │         ╔══════════════╗       │                       │
│        └────────►║  WHAT IF?    ║◄──────┘                       │
│                  ╠══════════════╣                               │
│                  ║ Node 2 fails ║                               │
│                  ║ before Step 2║                               │
│                  ╚══════════════╝                               │
│                                                                 │
│   RESULT: $100 vanished! A lost money, B never received it.   │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### Challenge 2: Scale vs Consistency Trade-off

```mermaid
graph TD
    subgraph "CAP Theorem"
        C[Consistency] 
        A[Availability]
        P[Partition Tolerance]
    end
    
    subgraph "Our Requirements"
        R1["Must have: Consistency<br/>(ACID required)"]
        R2["Must have: Availability<br/>(99.99% uptime)"]
        R3["Must have: Partition Tolerance<br/>(Distributed system)"]
    end
    
    C --> R1
    A --> R2
    P --> R3
    
    Note["Challenge: CAP says we can only<br/>have 2 of 3. How do we achieve all 3?"]
```

### Challenge 3: Performance vs Durability

```
┌────────────────────────────────────────────────────────────────┐
│              PERFORMANCE VS DURABILITY SPECTRUM                 │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   FAST ◄───────────────────────────────────────────────► SAFE  │
│                                                                 │
│   In-Memory          Disk Write         Replicated Disk        │
│   (Redis)            (Single Node)      (Multi-Node Sync)      │
│                                                                 │
│   ┌─────────┐        ┌─────────┐        ┌─────────┐            │
│   │ ~100K   │        │ ~10K    │        │ ~1K     │            │
│   │  TPS    │        │  TPS    │        │  TPS    │            │
│   └─────────┘        └─────────┘        └─────────┘            │
│                                                                 │
│   Data lost on       Data survives      Data survives          │
│   any failure        node failure       multiple failures      │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Summary of Requirements

| Category | Requirement | Challenge Level |
|----------|-------------|-----------------|
| **TPS** | 1,000,000 transactions/second | 🔴 Extreme |
| **Availability** | 99.99% uptime | 🟠 High |
| **Consistency** | Full ACID compliance | 🔴 Extreme |
| **Reproducibility** | Reconstruct historical state | 🟡 Medium |
| **Durability** | Survive failures | 🟠 High |

---

## 📚 What's Next?

Now that we understand the problem, let's explore solutions:

1. **[API Design](./02-api-design.md)** - Define the interface
2. **[HLD: In-Memory Solution](./hld/01-in-memory-solution.md)** - Start simple, understand limitations
3. **[HLD: Distributed Transactions](./hld/02-distributed-transactions.md)** - Solve atomicity
4. **[HLD: Event Sourcing](./hld/03-event-sourcing.md)** - Achieve reproducibility
5. **[HLD: Final Architecture](./hld/05-final-architecture.md)** - Put it all together

