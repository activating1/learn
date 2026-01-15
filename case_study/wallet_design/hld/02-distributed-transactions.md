# HLD-02: Distributed Transactions (2PC, TC/C, Saga)

---

## 📍 PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHERE ARE WE IN THE JOURNEY?                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] Problem Statement - 1M TPS, 99.99% uptime, atomicity          │
│   [✓] API Design - POST /transfer {from, to, amount}                │
│   [✓] HLD-01: Redis sharding - FAST but no atomicity                │
│                                                                      │
│   [→] YOU ARE HERE: Making operations atomic across nodes           │
│                                                                      │
│   [ ] HLD-03: Event sourcing (audit trail)                          │
│   [ ] HLD-04: Raft consensus (fault tolerance)                      │
│   [ ] HLD-05: Final architecture (scaling)                          │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│   WHAT PROBLEM ARE WE SOLVING IN THIS FILE?                         │
│   ─────────────────────────────────────────                         │
│   "How do we guarantee BOTH debit AND credit happen, or NEITHER?"   │
│                                                                      │
│   THE CURRENT FLOW (BROKEN):                                        │
│   1. Debit Alice on Node 5  ✓                                       │
│   2. 💥 CRASH!                                                       │
│   3. Credit Bob on Node 2   ✗ (never happens)                       │
│   → $100 disappeared!                                                │
│                                                                      │
│   SOLUTIONS WE'LL EXPLORE:                                          │
│   1. Two-Phase Commit (2PC) - Ask everyone, then commit             │
│   2. Try-Confirm/Cancel (TC/C) - Reserve first, commit later        │
│   3. Saga Pattern - Do it, undo if it fails                         │
│                                                                      │
│   SPOILER - WHY THEY'RE NOT ENOUGH:                                 │
│   ❌ All three UPDATE data in place - we lose history!              │
│   ❌ Auditors can't trace what happened                             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 The Problem Recap

From HLD-01, we have two Redis nodes with Alice and Bob:

```
BEFORE TRANSFER:
┌──────────────────┐     ┌──────────────────┐
│ Redis Node 5     │     │ Redis Node 2     │
│ alice: $1000     │     │ bob: $500        │
└──────────────────┘     └──────────────────┘

WE WANT:
┌──────────────────┐     ┌──────────────────┐
│ Redis Node 5     │     │ Redis Node 2     │
│ alice: $900      │     │ bob: $600        │
└──────────────────┘     └──────────────────┘

THE PROBLEM:
If we crash BETWEEN updating Node 5 and Node 2, money disappears!
```

We need a way to make BOTH updates happen together, or NEITHER.

---

## 1️⃣ Solution 1: Two-Phase Commit (2PC)

### 🧑‍🏫 The Wedding Ceremony Analogy

Think of a wedding:

**Phase 1 - "Do you?"**
- Priest asks bride: "Do you take this man?" → "I do"
- Priest asks groom: "Do you take this woman?" → "I do"
- Both have PROMISED, but nothing is final yet.

**Phase 2 - "I now pronounce you..."**
- Priest: "I now pronounce you married!"
- NOW it's official.

**What if the groom said "I don't"?**
- The wedding is OFF.
- The bride's "I do" is cancelled.
- Nobody gets married.

**This is exactly how 2PC works!**

---

### How 2PC Works in Our System

```
┌─────────────────────────────────────────────────────────────────────┐
│                     TWO-PHASE COMMIT (2PC)                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   PHASE 1: PREPARE ("Can you do this?")                             │
│   ───────────────────────────────────────                           │
│   Coordinator → Node 5: "Can you debit Alice $100?"                 │
│   Node 5: "Yes, I've LOCKED her account and I'm ready"              │
│                                                                      │
│   Coordinator → Node 2: "Can you credit Bob $100?"                  │
│   Node 2: "Yes, I've LOCKED his account and I'm ready"              │
│                                                                      │
│   PHASE 2: COMMIT ("OK, do it!")                                    │
│   ───────────────────────────────────────                           │
│   Everyone said YES?                                                 │
│   Coordinator → Node 5: "COMMIT!"                                    │
│   Coordinator → Node 2: "COMMIT!"                                    │
│   Done!                                                              │
│                                                                      │
│   What if Node 2 said NO in Phase 1?                                 │
│   Coordinator → Node 5: "ABORT! Unlock Alice's account"             │
│   Coordinator → Node 2: "ABORT!"                                     │
│   Nothing changed - safe!                                            │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### The Sequence

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant N5 as Node 5 (Alice)
    participant N2 as Node 2 (Bob)
    
    Note over C: "Transfer $100 Alice → Bob"
    
    rect rgb(255, 250, 205)
        Note over C,N2: PHASE 1: PREPARE
        C->>N5: PREPARE: Lock Alice, debit $100?
        C->>N2: PREPARE: Lock Bob, credit $100?
        N5-->>C: VOTE: YES ✓
        N2-->>C: VOTE: YES ✓
    end
    
    Note over C: Both said YES!
    
    rect rgb(205, 255, 205)
        Note over C,N2: PHASE 2: COMMIT
        C->>N5: COMMIT!
        C->>N2: COMMIT!
        N5-->>C: Done (Alice: $900)
        N2-->>C: Done (Bob: $600)
    end
    
    Note over C: Transfer complete!
```

### 🧑‍🏫 Why This Solves Our Problem

**Before (with just Redis):**
1. Debit Alice → Done
2. 💥 CRASH!
3. Credit Bob → Never happens
4. **Money lost!**

**With 2PC:**
1. Ask Alice's node: "Can you debit?" → "Yes, LOCKED"
2. 💥 CRASH!
3. Recovery: "Alice's node was locked but never got COMMIT"
4. Coordinator: "ABORT! Unlock Alice"
5. **No money lost!**

---

### The Problem with 2PC

```
┌─────────────────────────────────────────────────────────────────────┐
│                     2PC PROBLEMS                                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   PROBLEM 1: BLOCKING                                                │
│   ──────────────────────                                            │
│   During PREPARE, Alice's account is LOCKED.                         │
│   If coordinator crashes before COMMIT, Alice's account              │
│   stays locked FOREVER!                                              │
│   She can't buy coffee, can't pay rent, can't do ANYTHING.           │
│                                                                      │
│   PROBLEM 2: SLOW                                                    │
│   ──────────────────────                                            │
│   Every transfer needs:                                              │
│   - 2 network round trips (PREPARE + COMMIT)                        │
│   - 4 disk writes (PREPARE log + COMMIT log on each node)           │
│   - Locks held the entire time                                       │
│                                                                      │
│   For 1M TPS, this is TOO SLOW!                                      │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2️⃣ Solution 2: Try-Confirm/Cancel (TC/C)

### 🧑‍🏫 The Hotel Reservation Analogy

**2PC (Locking) is like:**
- "I want Room 101"
- Hotel: "OK, I'll LOCK Room 101 for you"
- While you're deciding, NO ONE ELSE can even see Room 101

**TC/C (Reserving) is like:**
- "I want to RESERVE Room 101"
- Hotel: "Reserved! Others can see it, but can't book it"
- You decide → "CONFIRM" or "CANCEL"

**Key difference:** 
- 2PC: Account is LOCKED (can't do anything)
- TC/C: Amount is RESERVED (rest of balance still usable)

---

### How TC/C Works

```
┌─────────────────────────────────────────────────────────────────────┐
│                     TC/C DATA MODEL                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   TRADITIONAL (what gets locked in 2PC):                            │
│   ┌────────────────────────────────────┐                            │
│   │  alice: balance = $1000  (LOCKED)  │                            │
│   └────────────────────────────────────┘                            │
│                                                                      │
│   TC/C (what gets reserved):                                        │
│   ┌────────────────────────────────────┐                            │
│   │  alice:                            │                            │
│   │    total_balance = $1000           │                            │
│   │    reserved = $100                 │ ← This is for the transfer │
│   │    available = $900                │ ← Alice can still use this!│
│   └────────────────────────────────────┘                            │
│                                                                      │
│   Alice can still spend $900 while transfer is in progress!         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Credit Card "Pending" Charges

You've seen this with your credit card:
1. Swipe for $50 at restaurant
2. Card shows: "Pending: $50"
3. Available credit drops by $50
4. A day later, it "settles" and becomes final

This is TC/C in action!

---

### TC/C Flow

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant N5 as Node 5 (Alice)
    participant N2 as Node 2 (Bob)
    
    rect rgb(255, 250, 205)
        Note over C,N2: TRY PHASE
        C->>N5: TRY: Reserve $100 from Alice
        Note over N5: alice: total=1000, reserved=100, available=900
        N5-->>C: TRY OK ✓
        
        C->>N2: TRY: Prepare to receive $100
        N2-->>C: TRY OK ✓
    end
    
    rect rgb(205, 255, 205)
        Note over C,N2: CONFIRM PHASE
        C->>N5: CONFIRM: Deduct reserved $100
        Note over N5: alice: total=900, reserved=0, available=900
        N5-->>C: CONFIRMED ✓
        
        C->>N2: CONFIRM: Credit $100
        Note over N2: bob: total=600
        N2-->>C: CONFIRMED ✓
    end
```

### Why TC/C is Better Than 2PC

- **Less blocking:** Only $100 is reserved, not Alice's entire account
- **More concurrent:** Other transfers can use Alice's $900
- **Still safe:** If CONFIRM never comes, reserved amount is released

---

## 3️⃣ Solution 3: Saga Pattern (BEST FOR OUR USE CASE)

### 🧑‍🏫 The "Undo Button" Philosophy

2PC and TC/C ask: "Can everyone commit together?"

Saga says: "Just do it! If something fails, undo what you did."

**Real World Example: Planning a Trip**

```
Forward Actions:
1. Book flight → Done! (Paid $400)
2. Book hotel → Done! (Paid $200)
3. Book rental car → FAILED! No cars available

Compensation (Undo):
1. Cancel hotel → Refunded $200
2. Cancel flight → Refunded $400

Result: Back to where you started. No money lost.
```

---

### How Saga Works for Transfers

```
┌─────────────────────────────────────────────────────────────────────┐
│                     SAGA PATTERN                                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   FORWARD EXECUTION (Normal case):                                   │
│   ────────────────────────────────                                   │
│   Step 1: Debit Alice $100  → COMMITTED immediately                 │
│   Step 2: Credit Bob $100   → COMMITTED immediately                 │
│   Done! ✓                                                            │
│                                                                      │
│   COMPENSATION (If Step 2 fails):                                    │
│   ────────────────────────────────                                   │
│   Step 1: Debit Alice $100  → Already committed                     │
│   Step 2: Credit Bob $100   → FAILED! (Bob's account closed)        │
│   UNDO Step 1: Credit Alice $100 back → Done!                       │
│   Alice is back to $1000 ✓                                          │
│                                                                      │
│   KEY INSIGHT:                                                       │
│   Each step COMMITS immediately. No locks held across steps.         │
│   If later steps fail, we UNDO earlier steps.                        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

### Saga: Happy Path

```mermaid
sequenceDiagram
    participant SC as Saga Coordinator
    participant N5 as Node 5 (Alice: $1000)
    participant N2 as Node 2 (Bob: $500)
    
    Note over SC: "Transfer $100 Alice → Bob"
    
    rect rgb(205, 255, 205)
        Note over SC,N2: FORWARD EXECUTION
        
        SC->>N5: T1: Debit Alice $100
        N5-->>SC: ✓ COMMITTED (Alice: $900)
        
        SC->>N2: T2: Credit Bob $100
        N2-->>SC: ✓ COMMITTED (Bob: $600)
    end
    
    Note over SC: Saga COMPLETE! ✓
```

### Saga: Failure + Compensation

```mermaid
sequenceDiagram
    participant SC as Saga Coordinator
    participant N5 as Node 5 (Alice: $1000)
    participant N2 as Node 2 (Bob: CLOSED)
    
    Note over SC: "Transfer $100 Alice → Bob"
    
    rect rgb(255, 250, 205)
        Note over SC,N2: FORWARD EXECUTION
        
        SC->>N5: T1: Debit Alice $100
        N5-->>SC: ✓ COMMITTED (Alice: $900)
        
        SC->>N2: T2: Credit Bob $100
        N2-->>SC: ❌ FAILED! Account closed
    end
    
    rect rgb(255, 205, 205)
        Note over SC,N5: COMPENSATION
        
        SC->>N5: C1: Credit Alice $100 (UNDO T1)
        N5-->>SC: ✓ COMPENSATED (Alice: $1000)
    end
    
    Note over SC: Saga ROLLED BACK ✓
```

### 🧑‍🏫 The Undo Stack

Think of Saga like your browser's back button or Ctrl+Z:

```
Do Step 1 → Push "Undo Step 1" to undo stack
Do Step 2 → Push "Undo Step 2" to undo stack
Do Step 3 → FAIL!

Pop: Execute "Undo Step 2"
Pop: Execute "Undo Step 1"

Back to original state!
```

---

### Why Saga is Best for Our Use Case

```
┌─────────────────────────────────────────────────────────────────────┐
│                     COMPARING THE THREE APPROACHES                   │
├─────────┬───────────────┬───────────────┬───────────────────────────┤
│ Aspect  │      2PC      │     TC/C      │         Saga              │
├─────────┼───────────────┼───────────────┼───────────────────────────┤
│ Locking │ ENTIRE account│ Just reserved │ NO LOCKS                  │
│         │ is locked     │ amount        │                           │
├─────────┼───────────────┼───────────────┼───────────────────────────┤
│ Speed   │ Slow (waits   │ Medium        │ Fast (no waiting)         │
│         │ for everyone) │               │                           │
├─────────┼───────────────┼───────────────┼───────────────────────────┤
│ Failure │ If coordinator│ If coordinator│ Can resume from any step  │
│ Recovery│ dies, stuck   │ dies, reserved│ using saga state          │
│         │               │ expires       │                           │
├─────────┼───────────────┼───────────────┼───────────────────────────┤
│ Downside│ Blocking      │ Complex data  │ Intermediate states       │
│         │               │ model         │ visible (see below)       │
└─────────┴───────────────┴───────────────┴───────────────────────────┘
```

### The Saga Trade-off: Intermediate States

**Between Step 1 and Step 2:**
- Alice has $900 (debited)
- Bob still has $500 (not yet credited)
- $100 is "in flight"

If someone checks total balance RIGHT NOW:
- Total: $900 + $500 = $1400
- Should be: $1500
- **$100 is temporarily "missing"!**

This is called **reduced isolation** - the trade-off for speed.

---

## ⚠️ THE REMAINING PROBLEM: No History!

All three solutions (2PC, TC/C, Saga) share a critical flaw:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE AUDIT PROBLEM                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Current state after transfers:                                     │
│   ┌────────────────────────────────┐                                │
│   │  alice: $950                   │                                │
│   │  bob: $550                     │                                │
│   └────────────────────────────────┘                                │
│                                                                      │
│   Auditor: "Why does Alice have $950?"                              │
│   You: "That's what the database says."                             │
│   Auditor: "But what HAPPENED? How did she get there?"              │
│   You: "I... don't know? We just store the current balance."        │
│   Auditor: 😠                                                        │
│                                                                      │
│   THE PROBLEM:                                                       │
│   We UPDATE balances in place. Old values are OVERWRITTEN.          │
│   We have no record of what happened!                               │
│                                                                      │
│   For financial systems, we NEED:                                    │
│   - Complete transaction history                                    │
│   - Ability to prove how money moved                                │
│   - Way to detect and debug errors                                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Detective Problem

You're a bank auditor. Account shows $950 but should be $1000.

**What you have:**
```
Database: alice.balance = 950
```

**Your questions:**
- "How did it become $950?" → No idea
- "What was it yesterday?" → No record
- "What transactions happened?" → Can't tell

**The problem:** We're erasing history! Once you update `balance = 950`, the old value is GONE.

---

## 🎯 Key Takeaways

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHAT WE LEARNED                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   2PC:   Safe but SLOW and BLOCKING                                 │
│   TC/C:  Better than 2PC, but complex data model                    │
│   Saga:  Fast and recoverable, but no history                       │
│                                                                      │
│   ALL THREE UPDATE DATA IN PLACE → NO AUDIT TRAIL!                   │
│                                                                      │
│   We need a different approach that:                                 │
│   ✓ Records WHAT happened (not just current state)                  │
│   ✓ Never overwrites data                                           │
│   ✓ Allows us to reconstruct any point in time                      │
│                                                                      │
│   This is called EVENT SOURCING.                                     │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ➡️ What's Next?

**THE PROBLEM WE JUST DISCOVERED:**
> How do we keep a complete history of all changes?

**The Solution:**
Instead of storing `balance = 950`, store:
```
events:
1. CREATED alice, initial=$0
2. DEPOSIT alice, +$1000
3. TRANSFER alice→bob, -$50
```

Balance is COMPUTED from events: 0 + 1000 - 50 = $950

→ **[HLD-03: Event Sourcing](./03-event-sourcing.md)**

---

## 📍 UPDATED PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     JOURNEY PROGRESS                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] Problem Statement                                              │
│   [✓] API Design                                                     │
│   [✓] HLD-01: Redis sharding (fast but no atomicity)                │
│   [✓] HLD-02: Distributed transactions (Saga!) ← COMPLETED          │
│                                                                      │
│   PROBLEMS SOLVED SO FAR:                                            │
│   ✓ Storage mechanism (key-value)                                   │
│   ✓ Sharding strategy (hash-based)                                  │
│   ✓ Atomicity across nodes (Saga pattern)                           │
│                                                                      │
│   PROBLEMS REMAINING:                                                │
│   ✗ No audit trail (updates overwrite history)                      │
│   ✗ No durability (still in-memory)                                 │
│   ✗ Single point of failure                                         │
│                                                                      │
│   NEXT: How to keep complete history?                                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```
