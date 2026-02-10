# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](./02-api-design.md) | [Next: Deep Dives →](./04-deep-dives.md)

---

## 🎯 Goal

Build a working leaderboard system that meets functional requirements. This naive approach helps us understand the core problems before optimizing.

---

## 📐 V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 ARCHITECTURE - NAIVE APPROACH                                   │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

                                    ┌──────────────┐
                                    │   Clients    │
                                    │ (Game/Web/   │
                                    │   Mobile)    │
                                    └──────┬───────┘
                                           │
                                           ▼
                              ┌────────────────────────┐
                              │     Load Balancer      │
                              │       (Nginx)          │
                              └────────────┬───────────┘
                                           │
                    ┌──────────────────────┼──────────────────────┐
                    │                      │                      │
                    ▼                      ▼                      ▼
           ┌──────────────┐       ┌──────────────┐       ┌──────────────┐
           │  API Server  │       │  API Server  │       │  API Server  │
           │     #1       │       │     #2       │       │     #3       │
           └──────┬───────┘       └──────┬───────┘       └──────┬───────┘
                  │                      │                      │
                  └──────────────────────┼──────────────────────┘
                                         │
                                         ▼
                              ┌────────────────────────┐
                              │      PostgreSQL        │
                              │    (Primary + Read     │
                              │       Replicas)        │
                              │                        │
                              │  ┌──────────────────┐  │
                              │  │  player_stats    │  │
                              │  │  game_session    │  │
                              │  │  leaderboard     │  │
                              │  └──────────────────┘  │
                              └────────────────────────┘
```

---

## 🔧 Component Responsibilities

| Component | Responsibility | Technology |
|-----------|---------------|------------|
| **Load Balancer** | Route requests, SSL termination, health checks | Nginx |
| **API Server** | Handle HTTP requests, business logic, validation | Node.js/Python |
| **PostgreSQL Primary** | Write operations, score updates | PostgreSQL 15 |
| **PostgreSQL Replicas** | Read operations, leaderboard queries | PostgreSQL 15 |

---

## 📝 Database Schema (V1)

```sql
-- Core table for leaderboard queries
CREATE TABLE player_stats (
    player_id       UUID NOT NULL,
    leaderboard_id  VARCHAR(100) NOT NULL,
    total_score     BIGINT NOT NULL DEFAULT 0,
    games_played    INTEGER NOT NULL DEFAULT 0,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (player_id, leaderboard_id)
);

-- Index for ranking queries
CREATE INDEX idx_player_stats_rank ON player_stats(leaderboard_id, total_score DESC);
```

---

## 🔄 Request Flows

### Flow 1: Submit Score

```
┌────────┐    ┌───────────┐    ┌────────────────┐    ┌──────────────┐
│ Client │───►│ API Server│───►│   PostgreSQL   │───►│    Commit    │
└────────┘    └───────────┘    │                │    └──────────────┘
                               │  BEGIN;        │
     1. POST /scores           │  UPDATE player │
                               │    _stats      │
                               │  SET score =   │
                               │    score + ?   │
                               │  COMMIT;       │
                               └────────────────┘
```

**SQL Query:**
```sql
UPDATE player_stats 
SET total_score = total_score + $1,
    games_played = games_played + 1,
    updated_at = NOW()
WHERE player_id = $2 AND leaderboard_id = $3;
```

**Latency:** ~50-100ms

---

### Flow 2: Get Top-100

```
┌────────┐    ┌───────────┐    ┌────────────────┐
│ Client │───►│ API Server│───►│ PostgreSQL     │
└────────┘    └───────────┘    │ (Read Replica) │
                               │                │
    GET /leaderboards          │ SELECT ...     │
    /global:solo:weekly/top    │ ORDER BY score │
                               │ LIMIT 100      │
                               └────────────────┘
```

**SQL Query:**
```sql
SELECT p.player_id, p.username, ps.total_score,
       ROW_NUMBER() OVER (ORDER BY ps.total_score DESC) as rank
FROM player_stats ps
JOIN player p ON ps.player_id = p.player_id
WHERE ps.leaderboard_id = $1
ORDER BY ps.total_score DESC
LIMIT 100;
```

**Latency:** ~100-500ms (depends on table size)

---

### Flow 3: Get Player Rank ("Around Me")

```
┌────────┐    ┌───────────┐    ┌────────────────┐
│ Client │───►│ API Server│───►│ PostgreSQL     │
└────────┘    └───────────┘    │ (Read Replica) │
                               │                │
    GET /leaderboards          │ 1. Get player  │
    /{id}/rank/{player}        │    score       │
                               │ 2. COUNT(*)    │
                               │    WHERE       │
                               │    score > X   │
                               └────────────────┘
```

**SQL Query (2 queries):**
```sql
-- Query 1: Get player's score
SELECT total_score FROM player_stats 
WHERE player_id = $1 AND leaderboard_id = $2;

-- Query 2: Count players with higher score (= rank)
SELECT COUNT(*) + 1 as rank
FROM player_stats
WHERE leaderboard_id = $1 AND total_score > $2;
```

**Latency:** ~200-2000ms 🔴 (full table scan for COUNT)

---

## 🔴 Problems with V1

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                CRITICAL PROBLEMS IDENTIFIED                                     │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ PROBLEM 1: SLOW RANK QUERIES                                                                    │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                 │
│   Query: "What is my rank among 100M players?"                                                  │
│                                                                                                 │
│   SELECT COUNT(*) + 1 FROM player_stats                                                         │
│   WHERE leaderboard_id = ? AND total_score > my_score;                                          │
│                                                                                                 │
│   ┌─────────────────────────────────────────────────────────┐                                   │
│   │  100M rows scanned to count players with higher score  │                                   │
│   │  Time Complexity: O(N) where N = 100M                   │                                   │
│   │  Actual Latency: 2-5 seconds 🔴                         │                                   │
│   └─────────────────────────────────────────────────────────┘                                   │
│                                                                                                 │
│   WHY IT'S BAD:                                                                                 │
│   - Every "Around Me" query scans millions of rows                                              │
│   - 80K rank queries/sec × 5 sec = System crashes                                               │
│   - Index helps but COUNT still expensive                                                       │
│                                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ PROBLEM 2: WRITE BOTTLENECK                                                                     │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                 │
│   Scenario: 100K score updates per second                                                       │
│                                                                                                 │
│   ┌────────────────────────────────────────────────────────────────┐                            │
│   │  All writes go to single PostgreSQL primary                    │                            │
│   │                                                                │                            │
│   │  [API] ──┬──► [Primary DB] ◄── Row Lock Contention             │                            │
│   │  [API] ──┤                                                     │                            │
│   │  [API] ──┤    Max: ~5K writes/sec on single table              │                            │
│   │  [API] ──┘                                                     │                            │
│   │                                                                │                            │
│   │  Result: 95K requests queue up or timeout                      │                            │
│   └────────────────────────────────────────────────────────────────┘                            │
│                                                                                                 │
│   WHY IT'S BAD:                                                                                 │
│   - PostgreSQL primary is single point of failure                                               │
│   - Row-level locks cause contention                                                            │
│   - Cannot scale writes horizontally                                                            │
│                                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ PROBLEM 3: NO REAL-TIME UPDATES                                                                 │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                 │
│   Current: Players poll API every few seconds                                                   │
│                                                                                                 │
│   ┌──────────────────────────────────────────────────────────────┐                              │
│   │  [Client] ──► GET /rank ──► [Server] ──► [DB]                │                              │
│   │     │        (every 5s)                                      │                              │
│   │     ▼                                                        │                              │
│   │  200K players × 12 req/min = 2.4M requests/min               │                              │
│   │  = 40K QPS just for polling rank updates!                    │                              │
│   └──────────────────────────────────────────────────────────────┘                              │
│                                                                                                 │
│   WHY IT'S BAD:                                                                                 │
│   - Wastes 90% of requests (rank didn't change)                                                 │
│   - High latency for rank change notification                                                   │
│   - Poor user experience during live games                                                      │
│                                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ PROBLEM 4: REPLICATION LAG                                                                      │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                 │
│   ┌────────────────────────────────────────────────────────────────┐                            │
│   │                                                                │                            │
│   │  [Primary] ─── 100K writes/sec ───► [Replica]                  │                            │
│   │      │                                  │                      │                            │
│   │      │         Replication Lag          │                      │                            │
│   │      │         = 5-30 seconds           │                      │                            │
│   │      │                                  │                      │                            │
│   │  Score: 45280              Stale Score: 42480                  │                            │
│   │                                                                │                            │
│   └────────────────────────────────────────────────────────────────┘                            │
│                                                                                                 │
│   WHY IT'S BAD:                                                                                 │
│   - Player submits score, immediately checks rank                                               │
│   - Reads from replica show old score                                                           │
│   - "I just won but my rank didn't update!"                                                     │
│                                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ PROBLEM 5: MULTIPLE LEADERBOARDS = MULTIPLIED PROBLEMS                                          │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                 │
│   500+ leaderboards: Region(6) × GameMode(5) × TimeWindow(4) × ...                              │
│                                                                                                 │
│   ┌───────────────────────────────────────────────────────────────┐                             │
│   │  One score submission updates MULTIPLE leaderboards:          │                             │
│   │                                                               │                             │
│   │  Player wins solo game in NA region:                          │                             │
│   │    → global:solo:daily                                        │                             │
│   │    → global:solo:weekly                                       │                             │
│   │    → global:solo:monthly                                      │                             │
│   │    → global:solo:alltime                                      │                             │
│   │    → na:solo:daily                                            │                             │
│   │    → na:solo:weekly                                           │                             │
│   │    → ... (12+ updates per score)                              │                             │
│   │                                                               │                             │
│   │  100K scores × 12 updates = 1.2M DB writes/sec 🔴             │                             │
│   └───────────────────────────────────────────────────────────────┘                             │
│                                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ PROBLEM 6: HOT PARTITION (TOP-N QUERIES)                                                        │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                 │
│   Query distribution is highly skewed:                                                          │
│                                                                                                 │
│   ┌─────────────────────────────────────────────────────────┐                                   │
│   │                                                         │                                   │
│   │  Top-100 queries:     50% of all reads                  │                                   │
│   │  Top-1000 queries:    30% of all reads                  │                                   │
│   │  "Around Me" queries: 15% of all reads                  │                                   │
│   │  Other:                5% of all reads                  │                                   │
│   │                                                         │                                   │
│   │  Same 100 rows served 100K times/second                 │                                   │
│   │  = Hot spot on DB index pages                           │                                   │
│   │                                                         │                                   │
│   └─────────────────────────────────────────────────────────┘                                   │
│                                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 V1 Performance Summary

| Metric | Target | V1 Actual | Gap |
|--------|--------|-----------|-----|
| Top-N Query Latency | < 50ms | 100-500ms | 2-10x slower |
| Rank Query Latency | < 100ms | 2,000-5,000ms | 20-50x slower 🔴 |
| Score Update Latency | < 100ms | 50-100ms | ✅ OK (low load) |
| Write Throughput | 100K/sec | 5K/sec | 20x lower 🔴 |
| Read Throughput | 200K/sec | 10K/sec | 20x lower 🔴 |
| Data Freshness | < 5 sec | 5-30 sec | 6x slower |

---

## 🎯 What We Need to Fix

| Problem | Root Cause | Solution Direction |
|---------|-----------|-------------------|
| Slow rank queries | O(N) COUNT operations | Use data structure with O(log N) rank |
| Write bottleneck | Single DB primary | Distributed writes, async processing |
| No real-time | Polling architecture | WebSocket + Pub/Sub |
| Replication lag | Async replication | Read from source of truth (Redis) |
| Multiple boards | Synchronous multi-update | Event-driven async updates |
| Hot partitions | No caching | Cache top-N aggressively |

---

## 🔮 V2 Preview: Key Insights

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    KEY INSIGHT                                                  │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                 │
│  PostgreSQL is WRONG for real-time leaderboards.                                                │
│                                                                                                 │
│  We need:                                                                                       │
│    ✓ O(log N) rank operations        → Redis Sorted Sets (ZRANK)                               │
│    ✓ 100K+ writes/sec                → Redis (single-threaded, no locks)                       │
│    ✓ Sub-millisecond reads           → In-memory data                                          │
│    ✓ Real-time push                  → Redis Pub/Sub + WebSocket                               │
│                                                                                                 │
│  PostgreSQL still needed for:                                                                   │
│    - Player profiles (ACID)                                                                     │
│    - Game session history (audit)                                                               │
│    - Analytics and reporting                                                                    │
│                                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ✅ What's Next

In the Deep Dives section, we'll solve each problem:

1. **Redis Sorted Sets** - O(log N) ranking operations
2. **Sharding Strategy** - Distribute writes across nodes
3. **Caching Layer** - Handle hot spots
4. **Real-time Architecture** - WebSocket + Pub/Sub
5. **Multi-board Updates** - Event-driven processing

[Next: Deep Dives →](./04-deep-dives.md)












