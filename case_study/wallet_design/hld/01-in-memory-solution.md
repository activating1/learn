# HLD-01: In-Memory Sharding Solution (Redis)

---

## 📍 PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHERE ARE WE IN THE JOURNEY?                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] Problem Statement - We need 1M TPS, 99.99% uptime, atomicity  │
│   [✓] API Design - POST /transfer {from, to, amount}                │
│                                                                      │
│   [→] YOU ARE HERE: First attempt at a solution                     │
│                                                                      │
│   [ ] HLD-02: Fix atomicity with distributed transactions           │
│   [ ] HLD-03: Add audit trail with event sourcing                   │
│   [ ] HLD-04: Add fault tolerance with Raft                         │
│   [ ] HLD-05: Scale with partitioning                               │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│   WHAT PROBLEM ARE WE SOLVING IN THIS FILE?                         │
│   ─────────────────────────────────────────                         │
│   "How do we store wallet balances and handle transfers?"           │
│                                                                      │
│   SOLUTION WE'LL TRY:                                               │
│   Redis (in-memory key-value store) with sharding                   │
│                                                                      │
│   SPOILER - WHY IT FAILS:                                           │
│   ❌ No atomicity when accounts are on different Redis nodes        │
│   ❌ Data lost if Redis crashes (it's in-memory!)                   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 The Idea

A digital wallet is basically: `{user_id: balance}`

This is a perfect fit for a **key-value store** like Redis:

```
Redis:
┌─────────────────────────────────────┐
│  Key              │  Value          │
│  ─────────────────│───────────────  │
│  wallet:alice     │  1000           │
│  wallet:bob       │  500            │
│  wallet:charlie   │  750            │
└─────────────────────────────────────┘
```

### 🧑‍🏫 Why Redis?

Think of Redis like a **super-fast phone book** that lives entirely in your computer's RAM:

- **Traditional database:** Data on hard drive → slow (like flipping through a physical book)
- **Redis:** Data in RAM → fast (like having the answer already in your head)

**Speed comparison:**
- Hard drive lookup: 5-10 milliseconds
- RAM lookup: 0.001 milliseconds (10,000x faster!)

---

## 🏗️ Architecture: Sharding for Scale

### The Problem: One Redis Isn't Enough

```
┌──────────────────────────────────────────────────────────────┐
│                    THE SCALE PROBLEM                          │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│   One Redis node: ~100,000 operations/second                 │
│                                                               │
│   Our requirement: 1,000,000 TPS                             │
│   Each transfer = 2 operations (debit + credit)              │
│   So we need: 2,000,000 operations/second                    │
│                                                               │
│   SOLUTION: Use MULTIPLE Redis nodes (sharding)              │
│   2,000,000 / 100,000 = 20 Redis nodes needed               │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Layman Explanation: The Restaurant Analogy

**Problem:** 
- You run a restaurant with ONE cashier
- Cashier handles 100 customers/hour
- Lunch rush: 1,000 customers show up
- 900 people waiting in line! 😠

**Solution: Add more cashiers (sharding)**
- Hire 10 cashiers
- Split customers: A-C → Cashier 1, D-F → Cashier 2, etc.
- 10 cashiers × 100 customers = 1,000 customers served!

---

### How Sharding Works

Each account is assigned to a specific Redis node using a **hash function**:

```python
def get_partition(account_id: str, num_partitions: int) -> int:
    """Which Redis node holds this account?"""
    hash_value = hash(account_id)
    partition = hash_value % num_partitions
    return partition

# Example:
# hash("alice") % 7 = 5  → Alice is on Node 5
# hash("bob") % 7 = 2    → Bob is on Node 2
```

```
VISUAL:
                hash("alice") % 7 = 5
                        ↓
┌────────┬────────┬────────┬────────┬────────┬────────┬────────┐
│ Node 0 │ Node 1 │ Node 2 │ Node 3 │ Node 4 │ Node 5 │ Node 6 │
├────────┼────────┼────────┼────────┼────────┼────────┼────────┤
│ bob    │ dave   │ frank  │ henry  │ james  │ ALICE  │ kate   │
│ carol  │ eve    │ grace  │ ivan   │        │        │        │
└────────┴────────┴────────┴────────┴────────┴────────┴────────┘
```

### 🧑‍🏫 Layman Explanation: The Locker Room

**Problem:** Gym has 1,000 lockers. How do you find yours?

**Solution using hashing:**
- Your name is "Alice"
- hash("Alice") % 1000 = 523
- Your locker is ALWAYS #523
- No need to ask anyone - you can calculate it!

**Why this works:**
1. **Deterministic:** Same name → same locker, always
2. **Even distribution:** Names spread evenly across lockers
3. **No lookup needed:** You can find your locker instantly

---

## 🔄 The Transfer Flow

### What Happens When Alice Sends $100 to Bob

```mermaid
sequenceDiagram
    participant Client
    participant WalletSvc as Wallet Service
    participant R5 as Redis Node 5<br/>(has Alice)
    participant R2 as Redis Node 2<br/>(has Bob)
    
    Client->>WalletSvc: POST /transfer<br/>{from: alice, to: bob, amount: 100}
    
    Note over WalletSvc: Step 1: Find Alice's node
    Note over WalletSvc: hash("alice") % 7 = 5 → Node 5
    
    Note over WalletSvc: Step 2: Find Bob's node
    Note over WalletSvc: hash("bob") % 7 = 2 → Node 2
    
    WalletSvc->>R5: DECRBY wallet:alice 100
    R5-->>WalletSvc: OK (alice now has 900)
    
    WalletSvc->>R2: INCRBY wallet:bob 100
    R2-->>WalletSvc: OK (bob now has 600)
    
    WalletSvc-->>Client: 200 OK - Transfer complete!
```

### 🧑‍🏫 Step-by-Step Story

1. **Alice opens her app:** "Send $100 to Bob"
2. **Wallet Service calculates:** 
   - hash("alice") → Node 5
   - hash("bob") → Node 2
3. **Talk to Node 5:** "Subtract $100 from Alice" → Done!
4. **Talk to Node 2:** "Add $100 to Bob" → Done!
5. **Tell Alice:** "Transfer complete!"

**Seems perfect, right? But there's a HUGE problem...**

---

## ❌ THE CRITICAL FAILURE: No Atomicity

### What If Something Goes Wrong Between Steps?

```mermaid
sequenceDiagram
    participant WS as Wallet Service
    participant R5 as Redis Node 5<br/>(Alice: $1000)
    participant R2 as Redis Node 2<br/>(Bob: $500)
    
    Note over WS: "Transfer $100 from Alice to Bob"
    
    WS->>R5: DECRBY alice 100
    R5-->>WS: OK (Alice: $1000 → $900)
    
    Note over WS: 💥💥💥 CRASH! 💥💥💥<br/>Network failure!<br/>Power outage!<br/>Service dies!
    
    Note over R5,R2: DISASTER STATE:<br/>Alice: $900 (lost $100)<br/>Bob: $500 (never received it)<br/>$100 VANISHED!
```

### 🧑‍🏫 The Broken ATM Story

Imagine this scenario at an ATM:

1. **You transfer $100** from your account to a friend's account
2. **Step 1:** ATM takes $100 OUT of your account ✓
   - Your balance: $1000 → $900
3. **💥 POWER OUTAGE!** Screen goes black.
4. **Step 2 NEVER HAPPENS:** The $100 never reaches your friend

**Result:**
- Your account: $900 (lost $100)
- Friend's account: $500 (unchanged)
- **$100 DISAPPEARED INTO THIN AIR!** 💸

---

### Why Redis Can't Fix This

```
┌──────────────────────────────────────────────────────────────┐
│              WHY REDIS TRANSACTIONS DON'T HELP                │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│   Redis has MULTI/EXEC for transactions, but...              │
│                                                               │
│   MULTI                                                       │
│   DECRBY wallet:alice 100    ← This is on Node 5             │
│   INCRBY wallet:bob 100      ← This is on Node 2  ❌         │
│   EXEC                                                        │
│                                                               │
│   PROBLEM: Redis transactions only work on ONE node!         │
│   Alice and Bob are on DIFFERENT nodes!                       │
│                                                               │
│   It's like trying to do ONE bank transaction that            │
│   involves Bank of America AND Chase at the same time.        │
│   They're separate systems!                                   │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Two Banks Problem

**Why can't Redis just "do both at once"?**

Alice banks at **Bank of America**, Bob banks at **Chase**.

- Within ONE bank: Atomic ✓
  - "Transfer $50 from checking to savings" at BoA works!
  
- Across TWO banks: NOT atomic ❌
  - "Take $100 from BoA AND give to Chase" 
  - These are separate companies, separate computers
  - If BoA takes money but Chase's system is down... money is lost!

**Redis nodes are like different banks:**
- Node 5 and Node 2 don't "talk" to each other
- There's no built-in way to say "do both or do neither"

---

## 📊 Summary: Redis Sharding Evaluation

### ✅ What's Good

| Aspect | Benefit |
|--------|---------|
| **Speed** | ~100,000 ops/sec per node |
| **Simplicity** | Easy to understand |
| **Latency** | Sub-millisecond responses |
| **Scalability** | Add more nodes for more capacity |

### ❌ What's Bad

| Aspect | Problem |
|--------|---------|
| **Atomicity** | ❌ Can't guarantee both operations succeed |
| **Durability** | ❌ Data lost if node crashes (it's in memory!) |
| **Consistency** | ❌ Partial failures corrupt data |
| **Auditability** | ❌ No transaction history |

---

## 🎯 Key Takeaway

> **Redis is FAST but UNSAFE for financial operations.**
> 
> It's like a sports car with no brakes — great speed, but you'll crash!

---

## ➡️ What's Next?

**THE PROBLEM WE JUST DISCOVERED:**
> How do we ensure that BOTH the debit AND credit happen together, or NEITHER happens?

This is called **ATOMICITY**, and we'll solve it in the next file.

**Solutions we'll explore:**
1. **Two-Phase Commit (2PC)** - "Everyone agree before we commit"
2. **Saga Pattern** - "Do it, but have an undo button"

→ **[HLD-02: Distributed Transactions](./02-distributed-transactions.md)**

---

## 📍 UPDATED PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     JOURNEY PROGRESS                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] Problem Statement                                              │
│   [✓] API Design                                                     │
│   [✓] HLD-01: Redis sharding (FAST but no atomicity) ← COMPLETED    │
│                                                                      │
│   PROBLEMS SOLVED SO FAR:                                            │
│   ✓ Storage mechanism chosen (key-value)                            │
│   ✓ Sharding strategy for scale (hash-based)                        │
│                                                                      │
│   PROBLEMS REMAINING:                                                │
│   ✗ No atomicity across nodes                                        │
│   ✗ No durability (data lost on crash)                              │
│   ✗ No audit trail                                                   │
│   ✗ Single point of failure                                         │
│                                                                      │
│   NEXT: How to make cross-node operations atomic?                    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```
