# HLD-04: Distributed Event Sourcing (Raft + CQRS)

---

## 📍 PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHERE ARE WE IN THE JOURNEY?                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] HLD-01: Redis sharding - Fast but no atomicity                │
│   [✓] HLD-02: Saga pattern - Atomic but no audit trail              │
│   [✓] HLD-03: Event sourcing - Audit trail but single server        │
│                                                                      │
│   [→] YOU ARE HERE: Adding fault tolerance (survive server death)   │
│                                                                      │
│   [ ] HLD-05: Final architecture (scaling to 1M TPS)                │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│   WHAT PROBLEM ARE WE SOLVING IN THIS FILE?                         │
│   ─────────────────────────────────────────                         │
│   "How do we survive server failures?"                              │
│                                                                      │
│   THE CURRENT PROBLEM:                                               │
│   ┌────────────────────────────────────────────────┐                │
│   │   Our event log is on ONE server.              │                │
│   │   If that server dies, we lose everything.     │                │
│   │   We need 99.99% uptime (52 mins/year max).    │                │
│   └────────────────────────────────────────────────┘                │
│                                                                      │
│   SOLUTION:                                                          │
│   Replicate the event log across 3+ servers using Raft consensus.   │
│   If one dies, the others continue.                                 │
│                                                                      │
│   SPOILER - WHY IT'S NOT ENOUGH:                                    │
│   ❌ One Raft group can only handle ~10,000 TPS                     │
│   ❌ We need 1,000,000 TPS - need to shard!                         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 THE PROBLEM: Single Point of Failure

From HLD-03, we have event sourcing on a single server:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     CURRENT STATE (FRAGILE)                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌─────────────────────────────────────────────┐                   │
│   │           OUR SINGLE SERVER                  │                   │
│   │                                              │                   │
│   │   [Event Log]           [Balance Cache]     │                   │
│   │   E1: CREATED alice     alice: 900          │                   │
│   │   E2: DEPOSIT +1000     bob: 600            │                   │
│   │   E3: DEBIT -100                            │                   │
│   │   ...                                       │                   │
│   └─────────────────────────────────────────────┘                   │
│                          │                                           │
│                          ↓                                           │
│                    💥 SERVER DIES 💥                                 │
│                          │                                           │
│                          ↓                                           │
│   ┌─────────────────────────────────────────────┐                   │
│   │   ⚠️ COMPLETE SERVICE OUTAGE!               │                   │
│   │   - Cache: GONE (was in memory)             │                   │
│   │   - Event log: Maybe corrupted on disk      │                   │
│   │   - Users: CAN'T ACCESS THEIR MONEY!        │                   │
│   └─────────────────────────────────────────────┘                   │
│                                                                      │
│   We need 99.99% uptime = max 52 minutes downtime per YEAR.         │
│   One server crash could take HOURS to recover!                     │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 💡 THE SOLUTION: Replication with Raft

### 🧑‍🏫 The Notebook Problem

Imagine you and two friends keeping track of shared expenses:

**Problem:**
- Alice writes in her notebook: "Bob owes $50"
- Bob's phone died, he missed the message
- Alice's notebook says $50, Bob's says $0

**Who's right?**

**Solution: Consensus**
- Before writing anything, get MAJORITY agreement
- "I want to write: Bob owes $50. Do you agree?"
- 2 out of 3 agree → Write it!
- If Bob's offline, Alice and Carol (2/3) can still agree

This is **Raft consensus!**

---

### Raft Basics: Leader and Followers

```
┌─────────────────────────────────────────────────────────────────────┐
│                     RAFT CLUSTER (3 SERVERS)                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐        │
│   │   Server 1    │   │   Server 2    │   │   Server 3    │        │
│   │   (LEADER)    │   │  (FOLLOWER)   │   │  (FOLLOWER)   │        │
│   │               │   │               │   │               │        │
│   │  Event Log    │   │  Event Log    │   │  Event Log    │        │
│   │  E1, E2, E3   │   │  E1, E2, E3   │   │  E1, E2, E3   │        │
│   │               │   │               │   │               │        │
│   └───────────────┘   └───────────────┘   └───────────────┘        │
│          ↑                   ↑                   ↑                  │
│          │                   │                   │                  │
│          └───────────────────┴───────────────────┘                  │
│                              │                                       │
│                         [Clients]                                    │
│                              │                                       │
│                 ALL WRITES GO TO LEADER                              │
│                 Leader replicates to followers                       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Team Captain Model

**Three Roles:**

1. **LEADER (Captain)**
   - ONE person is the captain
   - ALL writes go through the captain
   - Captain tells teammates what to write

2. **FOLLOWER (Team Member)**
   - Does what the captain says
   - Keeps their notebook in sync
   - Says "I'm here!" regularly

3. **CANDIDATE (During Elections)**
   - If captain goes missing, someone steps up
   - "Can I be captain? Vote for me!"
   - If majority agrees → new captain!

---

### The Magic Number: Majority

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHY MAJORITY?                                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   3 servers → Need 2 to agree (can lose 1)                          │
│   5 servers → Need 3 to agree (can lose 2)                          │
│   7 servers → Need 4 to agree (can lose 3)                          │
│                                                                      │
│   Formula: Can tolerate (N-1)/2 failures                            │
│                                                                      │
│   ─────────────────────────────────────────────────────────────     │
│                                                                      │
│   WHY NOT REQUIRE ALL SERVERS?                                       │
│   - If we need all 3 to agree...                                    │
│   - And one is offline...                                           │
│   - WE CAN'T DO ANYTHING!                                            │
│                                                                      │
│   WHY NOT JUST 1?                                                    │
│   - If one server can decide alone...                               │
│   - Two servers might decide different things!                      │
│   - CHAOS!                                                           │
│                                                                      │
│   MAJORITY IS THE SWEET SPOT:                                        │
│   - Requires agreement (no one decides alone)                       │
│   - Tolerates failures (don't need everyone)                        │
│   - No conflicts (two majorities MUST overlap)                      │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

### How a Write Gets Committed

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    
    C->>L: Transfer $100<br/>Alice → Bob
    
    Note over L: 1. Append to MY log (not committed yet)
    
    par Replicate to followers
        L->>F1: "Write this event"
        L->>F2: "Write this event"
    end
    
    F1-->>L: OK, I wrote it ✓
    F2-->>L: OK, I wrote it ✓
    
    Note over L: 2. Majority (2/3) confirmed!<br/>Mark as COMMITTED
    
    L-->>C: SUCCESS!
    
    par Notify followers
        L->>F1: "Event is committed"
        L->>F2: "Event is committed"
    end
```

### 🧑‍🏫 The 5-Step Process

1. **Client sends request:** "Transfer $100 from Alice to Bob"

2. **Leader writes locally (in pencil):**
   - Writes the event to its log
   - NOT committed yet - just a draft

3. **Leader tells team:**
   - "Write this in your notebooks too"
   - Sends to Follower 1 and Follower 2

4. **Team confirms:**
   - Follower 1: "Done!"
   - Follower 2: "Done!"
   - Leader: "Great! 2/3 confirmed = MAJORITY!"

5. **Leader commits and responds:**
   - Leader: "This is now PERMANENT"
   - Leader → Client: "Transfer complete!"
   - Leader → Followers: "You can commit too"

**The Key:** Only commit AFTER majority confirms!

---

### What Happens When Leader Dies?

```
┌─────────────────────────────────────────────────────────────────────┐
│                     LEADER FAILURE → ELECTION                        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   TIME 0: Normal operation                                           │
│   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐         │
│   │   Server 1    │   │   Server 2    │   │   Server 3    │         │
│   │   (LEADER)    │   │  (FOLLOWER)   │   │  (FOLLOWER)   │         │
│   └───────────────┘   └───────────────┘   └───────────────┘         │
│                                                                      │
│   TIME 1: Leader crashes! 💥                                         │
│   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐         │
│   │   Server 1    │   │   Server 2    │   │   Server 3    │         │
│   │      💀       │   │  "Leader?"    │   │  "Leader?"    │         │
│   └───────────────┘   └───────────────┘   └───────────────┘         │
│                                                                      │
│   TIME 2: Election (after 500ms timeout)                             │
│   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐         │
│   │   Server 1    │   │   Server 2    │   │   Server 3    │         │
│   │      💀       │   │ "Vote for me!"│   │  "I vote yes" │         │
│   └───────────────┘   └───────────────┘   └───────────────┘         │
│                                                                      │
│   TIME 3: New leader elected!                                        │
│   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐         │
│   │   Server 1    │   │   Server 2    │   │   Server 3    │         │
│   │      💀       │   │  (NEW LEADER) │   │  (FOLLOWER)   │         │
│   └───────────────┘   └───────────────┘   └───────────────┘         │
│                                                                      │
│   TOTAL DOWNTIME: ~500ms (election time)                             │
│   Users barely notice!                                               │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Class President Story

**Normal Day:**
- Class president (Leader) runs the meeting
- Secretary and Treasurer (Followers) take notes

**President Gets Sick:**
- Secretary: "President hasn't talked in 5 minutes..."
- Treasurer: "Something's wrong"

**Emergency Election:**
- Secretary: "I'll be temporary president! Vote for me?"
- Treasurer: "You have my vote!"
- Secretary: "2/2 votes = I'm president now!"

**Life Goes On:**
- Students don't even notice
- Old president recovers, becomes a regular member

---

## 🔄 CQRS: Separating Reads from Writes

### The Problem: Consensus is Slow for Reads

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHY SEPARATE READS AND WRITES?                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   WRITES need consensus (safety):                                    │
│   - "Transfer $100" must be agreed by majority                      │
│   - Takes 5-10ms (network round trips)                              │
│   - Worth it for safety!                                             │
│                                                                      │
│   READS don't need consensus (just looking):                        │
│   - "What's my balance?" is just reading                            │
│   - Why wait for 3 servers to agree?                                │
│   - Can read from any server!                                        │
│                                                                      │
│   CQRS = Command Query Responsibility Segregation                    │
│   - Commands (writes) → Go through consensus                        │
│   - Queries (reads) → Read from any server                          │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Library vs Bank Teller

**Bank Teller (Writes):**
- "I want to transfer $1000"
- Bank: "Let me verify, check fraud, log it..."
- This SHOULD be careful. It's real money!

**Library (Reads):**
- "What books do you have?"
- Librarian: "Let me get committee approval..."
- That's RIDICULOUS! Just look at the shelves!

**CQRS Insight:**
- **Writes (Commands):** Be careful, use consensus
- **Reads (Queries):** Just look at what we have!

---

### CQRS Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                     CQRS: TWO PATHS                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   WRITE PATH (Commands) - Slow but Safe                             │
│   ──────────────────────────────────────                            │
│   Client → Leader → Replicate to Followers → Majority → Commit     │
│   Takes: 5-10ms                                                      │
│                                                                      │
│   READ PATH (Queries) - Fast                                         │
│   ──────────────────────────────────────                            │
│   Client → ANY server → Read from local cache → Return              │
│   Takes: <1ms                                                        │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                                                              │   │
│   │   [Client]                                                   │   │
│   │       │                                                      │   │
│   │       ├── "Transfer $100" ──→ [LEADER] ──→ Consensus        │   │
│   │       │                              ↓                       │   │
│   │       │                        [Followers]                   │   │
│   │       │                                                      │   │
│   │       └── "What's my balance?" ──→ [ANY SERVER] ──→ Reply   │   │
│   │                                                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### The Trade-off: Eventual Consistency for Reads

Followers might be slightly behind the leader:

```
TIME 0: Alice has $1000 (all servers agree)
TIME 1: Transfer $100 (Leader commits)
TIME 2: Leader shows $900, Follower still shows $1000
TIME 3: Follower syncs, shows $900

If client reads from Follower at TIME 2 → sees $1000 (stale)
```

**Is this OK?** For most cases, YES!
- Displaying balance? Refresh in a moment.
- Historical queries? Old data is fine.

**Not OK for:** Checking if you CAN transfer (always ask Leader)

---

## ⚠️ THE REMAINING PROBLEM: Limited Throughput

```
┌─────────────────────────────────────────────────────────────────────┐
│                     ONE RAFT GROUP ISN'T ENOUGH                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Single Raft Group Limits:                                         │
│   - Leader handles ALL writes                                       │
│   - ~10,000 TPS per group                                           │
│   - Single leader = bottleneck                                      │
│                                                                      │
│   Our requirement: 1,000,000 TPS                                    │
│   1,000,000 / 10,000 = 100 Raft groups needed!                     │
│                                                                      │
│   SOLUTION: SHARDING (multiple Raft groups)                         │
│                                                                      │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │
│   │ Raft Group 0 │  │ Raft Group 1 │  │ Raft Group N │             │
│   │ Accounts A-M │  │ Accounts N-Z │  │    ....      │             │
│   │   (3 nodes)  │  │   (3 nodes)  │  │   (3 nodes)  │             │
│   └──────────────┘  └──────────────┘  └──────────────┘             │
│                                                                      │
│   Each group handles 10,000 TPS                                     │
│   100 groups = 1,000,000 TPS!                                       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Classroom Problem

**One Teacher (One Raft Group):**
- 1 teacher grades 50 papers/day
- You have 1,000 papers
- Takes 20 days! 😩

**Multiple Teachers (Multiple Raft Groups):**
- 20 teachers, each grades 50 papers/day
- Split by student name: A-B → Teacher 1, C-D → Teacher 2...
- All 1,000 papers done in 1 day! 🎉

---

## 🎯 Key Takeaways

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHAT WE LEARNED                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   1. RAFT CONSENSUS                                                  │
│      - Replicate event log across 3+ servers                        │
│      - Majority must agree before commit                            │
│      - If leader dies, new one elected in ~500ms                    │
│                                                                      │
│   2. CQRS                                                            │
│      - Writes go through consensus (safe)                           │
│      - Reads from any server (fast)                                 │
│      - Trade-off: reads might be slightly stale                     │
│                                                                      │
│   3. SHARDING FOR SCALE                                              │
│      - One Raft group: ~10,000 TPS                                  │
│      - Need 100 groups for 1,000,000 TPS                            │
│      - Cross-group transactions need Saga!                          │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ➡️ What's Next?

We now have all the pieces:
- ✅ Event sourcing (audit trail)
- ✅ Raft consensus (fault tolerance)
- ✅ CQRS (fast reads)
- ✅ Sharding (scale)
- ✅ Saga (cross-partition transactions)

Let's put them all together!

→ **[HLD-05: Final Architecture](./05-final-architecture.md)**

---

## 📍 UPDATED PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     JOURNEY PROGRESS                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] HLD-01: Redis sharding (fast but no atomicity)                │
│   [✓] HLD-02: Saga pattern (atomic but no audit trail)             │
│   [✓] HLD-03: Event sourcing (audit trail but single server)       │
│   [✓] HLD-04: Raft + CQRS (fault tolerant!) ← COMPLETED             │
│                                                                      │
│   PROBLEMS SOLVED:                                                   │
│   ✓ Storage mechanism (key-value)                                   │
│   ✓ Sharding strategy (hash-based)                                  │
│   ✓ Atomicity (Saga pattern)                                        │
│   ✓ Audit trail (Event sourcing)                                    │
│   ✓ Fault tolerance (Raft replication)                              │
│   ✓ Fast reads (CQRS)                                               │
│                                                                      │
│   PROBLEMS REMAINING:                                                │
│   ✗ Need to combine everything into final architecture             │
│   ✗ Cross-partition transfers (Saga coordination)                  │
│                                                                      │
│   NEXT: Put all pieces together!                                     │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```
