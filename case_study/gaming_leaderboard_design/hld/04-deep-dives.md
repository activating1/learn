# ⚡ Deep Dives

[← Previous: Basic HLD](./03-basic-hld.md) | [Next: Final HLD →](./05-final-hld.md)

---

## 📚 Deep Dive Overview

| # | Topic | Problem Solved | Key Technique |
|---|-------|----------------|---------------|
| 1 | [Redis Sorted Sets](#deep-dive-1-redis-sorted-sets) | O(N) rank queries | ZRANK = O(log N) |
| 2 | [Sharding Strategy](#deep-dive-2-sharding-strategy) | Write bottleneck | Shard by leaderboard |
| 3 | [Caching Layer](#deep-dive-3-caching-layer) | Hot spot on top-N | Multi-tier cache |
| 4 | [Real-time Architecture](#deep-dive-4-real-time-architecture) | Polling overhead | WebSocket + Pub/Sub |
| 5 | [Multi-board Updates](#deep-dive-5-multi-board-event-processing) | 12x write amplification | Async Kafka pipeline |
| 6 | [Friends Leaderboard](#deep-dive-6-friends-leaderboard) | Dynamic subset ranking | On-demand computation |

---

# Deep Dive 1: Redis Sorted Sets

## 🎯 Problem

Getting a player's rank requires counting all players with higher scores.

```sql
-- O(N) operation - scans millions of rows
SELECT COUNT(*) + 1 FROM player_stats 
WHERE leaderboard_id = ? AND total_score > ?;
```

**At 100M players:** 2-5 seconds per query ❌

---

## 💡 Solution: Redis Sorted Sets

Redis Sorted Set (ZSET) is a data structure that maintains elements sorted by score with O(log N) operations.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         REDIS SORTED SET INTERNALS                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Implementation: Skip List + Hash Table                                     │
│                                                                             │
│  Skip List Structure (for 5 players):                                       │
│                                                                             │
│  Level 3:  HEAD ─────────────────────────────────► 128450 ──────► NIL      │
│                                                    (rank 1)                 │
│  Level 2:  HEAD ───────► 67890 ─────────────────► 128450 ──────► NIL      │
│                          (rank 3)                  (rank 1)                 │
│  Level 1:  HEAD ► 45280 ► 67890 ► 98760 ► 125890 ► 128450 ► NIL           │
│            (rank 5)(rank 4)(rank 3)(rank 2) (rank 1)                       │
│                                                                             │
│  Hash Table: player_id → node pointer (O(1) lookup)                         │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Key Operations

| Operation | Command | Complexity | Use Case |
|-----------|---------|------------|----------|
| Add/Update | `ZADD` | O(log N) | Submit score |
| Get Rank | `ZREVRANK` | O(log N) | "My rank" |
| Get Score | `ZSCORE` | O(1) | Get player score |
| Top-N | `ZREVRANGE` | O(log N + M) | Leaderboard |
| Around Me | `ZREVRANGE` by rank | O(log N + M) | Neighbors |
| Count | `ZCARD` | O(1) | Total players |

---

## 📝 Implementation

### Key Naming Convention

```
leaderboard:{scope}:{game_mode}:{time_window}:{period}

Examples:
- leaderboard:global:solo:weekly:2026w03
- leaderboard:na:duo:daily:20260118
- leaderboard:global:squad:alltime
```

### Score Submission

```python
def submit_score(player_id: str, score: int, game_mode: str, region: str):
    """Update player score across all relevant leaderboards."""
    
    pipe = redis.pipeline()
    leaderboards = get_affected_leaderboards(game_mode, region)
    
    for lb_key in leaderboards:
        # ZADD with INCR - atomically increment score
        # Score is the sorting key, player_id is the member
        pipe.zincrby(lb_key, score, player_id)
    
    pipe.execute()
```

### Get Top-100

```python
def get_top_n(leaderboard_id: str, n: int = 100) -> List[dict]:
    """Get top N players from leaderboard."""
    
    # ZREVRANGE returns highest scores first
    # WITHSCORES includes the score in results
    results = redis.zrevrange(
        f"leaderboard:{leaderboard_id}",
        0, n - 1,  # 0-indexed range
        withscores=True
    )
    
    return [
        {"player_id": player_id, "score": int(score), "rank": idx + 1}
        for idx, (player_id, score) in enumerate(results)
    ]
```

### Get Player Rank

```python
def get_player_rank(leaderboard_id: str, player_id: str) -> dict:
    """Get player's rank and surrounding players."""
    
    key = f"leaderboard:{leaderboard_id}"
    
    pipe = redis.pipeline()
    pipe.zrevrank(key, player_id)   # 0-indexed rank (highest = 0)
    pipe.zscore(key, player_id)     # Player's score
    pipe.zcard(key)                 # Total players
    
    rank_0idx, score, total = pipe.execute()
    
    if rank_0idx is None:
        return None  # Player not in leaderboard
    
    rank = rank_0idx + 1  # 1-indexed for display
    
    # Get neighbors (5 above, 5 below)
    start = max(0, rank_0idx - 5)
    end = rank_0idx + 5
    
    neighbors = redis.zrevrange(key, start, end, withscores=True)
    
    return {
        "player_id": player_id,
        "rank": rank,
        "score": int(score),
        "total_players": total,
        "percentile": round((1 - rank / total) * 100, 2),
        "neighbors": neighbors
    }
```

---

## ⚡ Performance Analysis

| Operation | PostgreSQL | Redis Sorted Set | Improvement |
|-----------|------------|------------------|-------------|
| Get Rank | O(N) = 2-5s | O(log N) = 0.1ms | **20,000x** |
| Update Score | O(log N) = 50ms | O(log N) = 0.1ms | **500x** |
| Top-100 | O(N log N) = 500ms | O(log N + 100) = 0.2ms | **2,500x** |
| Count Total | O(N) = 1s | O(1) = 0.01ms | **100,000x** |

**Memory Usage:**
- 100M players × 50 bytes/entry ≈ **5 GB RAM**
- With replication: 10 GB total

---

## 🔧 Handling Score Ties

When players have the same score, we need deterministic ordering.

**Solution: Composite Score**

```python
def create_composite_score(score: int, timestamp: float) -> float:
    """
    Combine score and timestamp into single sortable value.
    
    Format: score.inverse_timestamp
    - Higher score = higher rank
    - Earlier timestamp = higher rank (for ties)
    """
    # Inverse timestamp so earlier = higher
    max_ts = 9999999999.999999
    inverse_ts = max_ts - timestamp
    
    # Decimal places for timestamp precision
    return float(f"{score}.{int(inverse_ts * 1000000):015d}")

# Example:
# Player A: score=100, ts=1000 → 100.998999999000000
# Player B: score=100, ts=1001 → 100.998998999000000
# Player A ranks higher (earlier submission)
```

---

## 🏗️ Architecture Improvement

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        ARCHITECTURE AFTER DEEP DIVE 1                        │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌──────────────┐
                              │   Clients    │
                              └──────┬───────┘
                                     │
                              ┌──────▼───────┐
                              │ Load Balancer│
                              └──────┬───────┘
                                     │
                    ┌────────────────┼────────────────┐
                    ▼                ▼                ▼
             ┌────────────┐   ┌────────────┐   ┌────────────┐
             │ API Server │   │ API Server │   │ API Server │
             └─────┬──────┘   └─────┬──────┘   └─────┬──────┘
                   │                │                │
        ┌──────────┴────────────────┴────────────────┴──────────┐
        │                                                        │
        ▼                                                        ▼
┌───────────────────┐                               ┌───────────────────┐
│ REDIS CLUSTER     │                               │   PostgreSQL      │
│ (Sorted Sets)     │                               │   (Profiles)      │
│                   │                               │                   │
│ ┌───────────────┐ │                               │ ┌───────────────┐ │
│ │ global:solo:  │ │  ◄── Rankings (O(log N))      │ │ player        │ │
│ │ weekly        │ │                               │ │ game_session  │ │
│ └───────────────┘ │                               │ │ score_event   │ │
│ ┌───────────────┐ │                               │ └───────────────┘ │
│ │ na:duo:daily  │ │                               │                   │
│ └───────────────┘ │                               │  ◄── ACID Data    │
└───────────────────┘                               └───────────────────┘

```

**Before vs After:**

| Metric | Before (V1) | After (Deep Dive 1) |
|--------|-------------|---------------------|
| Rank Query | 2,000-5,000ms | < 1ms |
| Top-100 Query | 100-500ms | < 1ms |
| Throughput (reads) | 10K/sec | 500K/sec |

---

# Deep Dive 2: Sharding Strategy

## 🎯 Problem

Single Redis instance bottleneck:
- Max 100K ops/sec per node
- 5 GB memory limit per node
- Single point of failure

---

## 💡 Solution: Shard by Leaderboard

Each leaderboard is independent, making it a natural sharding key.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           SHARDING STRATEGY                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Hash Ring Distribution:                                                     │
│                                                                             │
│              ┌─────────────────────────────────┐                            │
│              │                                 │                            │
│         ┌────┴────┐                       ┌────┴────┐                       │
│         │ Shard 0 │                       │ Shard 1 │                       │
│         │         │                       │         │                       │
│         │ global: │                       │ global: │                       │
│         │  solo   │                       │  duo    │                       │
│         │  :*     │                       │  :*     │                       │
│         └────┬────┘                       └────┬────┘                       │
│              │                                 │                            │
│              │         ┌─────────────┐         │                            │
│              │         │             │         │                            │
│              └─────────┤  Hash Ring  ├─────────┘                            │
│                        │             │                                      │
│              ┌─────────┤             ├─────────┐                            │
│              │         └─────────────┘         │                            │
│         ┌────┴────┐                       ┌────┴────┐                       │
│         │ Shard 2 │                       │ Shard 3 │                       │
│         │         │                       │         │                       │
│         │ na:*    │                       │ eu:*    │                       │
│         │ latam:* │                       │ apac:*  │                       │
│         └─────────┘                       └─────────┘                       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Shard Assignment

```python
import hashlib

class LeaderboardShardRouter:
    def __init__(self, num_shards: int = 16):
        self.num_shards = num_shards
        self.shard_connections = self._init_connections()
    
    def get_shard(self, leaderboard_id: str) -> RedisConnection:
        """Consistent hashing to determine shard."""
        hash_value = int(hashlib.md5(leaderboard_id.encode()).hexdigest(), 16)
        shard_idx = hash_value % self.num_shards
        return self.shard_connections[shard_idx]
    
    def submit_score(self, player_id: str, score: int, leaderboard_id: str):
        shard = self.get_shard(leaderboard_id)
        shard.zincrby(f"lb:{leaderboard_id}", score, player_id)
```

---

## 📊 Shard Distribution

| Shard | Leaderboards | Est. Size | Load |
|-------|--------------|-----------|------|
| 0-3 | Global boards | 500 MB each | High |
| 4-7 | NA + LATAM regions | 300 MB each | Medium |
| 8-11 | EU + APAC regions | 400 MB each | Medium |
| 12-15 | Time-based (daily) | 200 MB each | Low |

**Total: 16 shards × 2 replicas = 32 Redis instances**

---

## ⚡ Hot Shard Handling

Global leaderboards get 10x more traffic. Solution: **Virtual Shards**

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        HOT SHARD MITIGATION                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Problem: global:solo:weekly gets 50% of all queries                        │
│                                                                             │
│  Solution: Replicate hot data to multiple read replicas                     │
│                                                                             │
│                     ┌──────────────────┐                                    │
│                     │  Primary Shard   │                                    │
│                     │  (writes only)   │                                    │
│                     └────────┬─────────┘                                    │
│                              │ Replication                                  │
│              ┌───────────────┼───────────────┐                              │
│              ▼               ▼               ▼                              │
│       ┌───────────┐   ┌───────────┐   ┌───────────┐                         │
│       │ Read      │   │ Read      │   │ Read      │                         │
│       │ Replica 1 │   │ Replica 2 │   │ Replica 3 │                         │
│       └───────────┘   └───────────┘   └───────────┘                         │
│                                                                             │
│  Load balancer distributes reads across replicas                            │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Architecture Improvement

**Before vs After:**

| Metric | Before | After (Sharded) |
|--------|--------|-----------------|
| Write Throughput | 100K/sec | 1.6M/sec (16 shards) |
| Memory Capacity | 5 GB | 80 GB total |
| Fault Tolerance | Single failure = down | Partial degradation |

---

# Deep Dive 3: Caching Layer

## 🎯 Problem

Top-100 queries for global leaderboards hit same data repeatedly.
- 100K requests/sec for same 100 entries
- Even Redis has limits

---

## 💡 Solution: Multi-Tier Cache

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MULTI-TIER CACHING                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Request Flow:                                                               │
│                                                                             │
│  ┌────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐        │
│  │ Client │───►│ CDN Cache   │───►│ API Cache   │───►│ Redis       │        │
│  └────────┘    │ (Edge)      │    │ (L1)        │    │ (Source)    │        │
│                └─────────────┘    └─────────────┘    └─────────────┘        │
│                                                                             │
│  Layer Details:                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────┐│
│  │ LAYER    │ TTL      │ HIT RATE │ WHAT'S CACHED                          ││
│  │──────────┼──────────┼──────────┼────────────────────────────────────────││
│  │ CDN      │ 5-10 sec │ 60%      │ Top-100 (static JSON)                  ││
│  │ L1 (App) │ 1-5 sec  │ 25%      │ Top-1000, player profiles             ││
│  │ Redis    │ N/A      │ 15%      │ Full leaderboard (source of truth)    ││
│  └─────────────────────────────────────────────────────────────────────────┘│
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### CDN Caching Strategy

```python
@app.get("/api/v1/leaderboards/{leaderboard_id}/top")
async def get_top_n(leaderboard_id: str, limit: int = 100):
    # Set cache headers for CDN
    response = await fetch_leaderboard(leaderboard_id, limit)
    
    return JSONResponse(
        content=response,
        headers={
            "Cache-Control": "public, max-age=5, stale-while-revalidate=10",
            "CDN-Cache-Control": "max-age=10",
            "Vary": "Accept-Encoding"
        }
    )
```

### Application-Level Cache

```python
from cachetools import TTLCache
import asyncio

class LeaderboardCache:
    def __init__(self):
        # In-memory cache: 1000 entries, 5 second TTL
        self.cache = TTLCache(maxsize=1000, ttl=5)
        self.locks = {}
    
    async def get_top_n(self, leaderboard_id: str, n: int) -> List[dict]:
        cache_key = f"{leaderboard_id}:top:{n}"
        
        # Check cache first
        if cache_key in self.cache:
            return self.cache[cache_key]
        
        # Prevent thundering herd with lock
        if cache_key not in self.locks:
            self.locks[cache_key] = asyncio.Lock()
        
        async with self.locks[cache_key]:
            # Double-check after acquiring lock
            if cache_key in self.cache:
                return self.cache[cache_key]
            
            # Fetch from Redis
            result = await redis.zrevrange(
                f"lb:{leaderboard_id}", 0, n-1, withscores=True
            )
            
            self.cache[cache_key] = result
            return result
```

---

## 📊 Cache Efficiency

| Leaderboard Type | Requests/sec | Cache Hit Rate | Redis Load |
|------------------|--------------|----------------|------------|
| Global Top-100 | 80K | 95% | 4K |
| Regional Top-100 | 30K | 85% | 4.5K |
| Player Rank | 50K | 0% (unique) | 50K |
| **Total** | 160K | 75% avg | 58.5K |

**Redis load reduced from 160K to 58.5K ops/sec (63% reduction)**

---

## 🏗️ Architecture Improvement

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    ARCHITECTURE AFTER DEEP DIVE 3                           │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌──────────────┐
                              │   Clients    │
                              └──────┬───────┘
                                     │
                              ┌──────▼───────┐
                              │     CDN      │ ◄── 60% cache hit
                              │ (CloudFront) │
                              └──────┬───────┘
                                     │
                              ┌──────▼───────┐
                              │ Load Balancer│
                              └──────┬───────┘
                                     │
                    ┌────────────────┼────────────────┐
                    ▼                ▼                ▼
             ┌────────────┐   ┌────────────┐   ┌────────────┐
             │ API Server │   │ API Server │   │ API Server │
             │ ┌────────┐ │   │ ┌────────┐ │   │ ┌────────┐ │
             │ │L1 Cache│ │   │ │L1 Cache│ │   │ │L1 Cache│ │ ◄── 25% hit
             │ └────────┘ │   │ └────────┘ │   │ └────────┘ │
             └─────┬──────┘   └─────┬──────┘   └─────┬──────┘
                   │                │                │
                   └────────────────┴────────────────┘
                                    │
                   ┌────────────────┼────────────────┐
                   ▼                                 ▼
           ┌──────────────┐                 ┌──────────────┐
           │ Redis Cluster│                 │  PostgreSQL  │
           │ (16 Shards)  │                 │              │
           └──────────────┘                 └──────────────┘
```

---

# Deep Dive 4: Real-time Architecture

## 🎯 Problem

Players polling for rank updates:
- 2M concurrent players × 12 polls/min = 24M requests/min
- 90% of polls return "no change"
- Poor UX: 5-second delay to see rank update

---

## 💡 Solution: WebSocket + Redis Pub/Sub

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        REAL-TIME ARCHITECTURE                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                         Score Update Flow                                    │
│                                                                             │
│  ┌────────┐   POST /scores   ┌───────────┐                                  │
│  │ Client │─────────────────►│API Server │                                  │
│  └────────┘                  └─────┬─────┘                                  │
│                                    │                                        │
│                                    ▼                                        │
│                   ┌────────────────────────────────┐                        │
│                   │         Redis Cluster          │                        │
│                   │  ┌──────────────────────────┐  │                        │
│                   │  │ 1. ZINCRBY (update score)│  │                        │
│                   │  │ 2. ZREVRANK (get rank)   │  │                        │
│                   │  │ 3. PUBLISH (notify)      │  │                        │
│                   │  └──────────────────────────┘  │                        │
│                   └────────────────┬───────────────┘                        │
│                                    │ Pub/Sub                                │
│                                    ▼                                        │
│                   ┌────────────────────────────────┐                        │
│                   │     WebSocket Servers          │                        │
│                   │  ┌──────────────────────────┐  │                        │
│                   │  │ SUBSCRIBE rank:updates   │  │                        │
│                   │  │ Push to connected clients│  │                        │
│                   │  └──────────────────────────┘  │                        │
│                   └───────────────┬────────────────┘                        │
│                                   │ WebSocket                               │
│                    ┌──────────────┼──────────────┐                          │
│                    ▼              ▼              ▼                          │
│              ┌──────────┐  ┌──────────┐  ┌──────────┐                       │
│              │ Client 1 │  │ Client 2 │  │ Client N │                       │
│              └──────────┘  └──────────┘  └──────────┘                       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Score Update with Notification

```python
async def submit_score_with_notification(
    player_id: str, 
    score: int, 
    leaderboard_id: str
):
    """Submit score and notify affected players."""
    
    pipe = redis.pipeline()
    lb_key = f"lb:{leaderboard_id}"
    
    # 1. Get old rank before update
    old_rank = await redis.zrevrank(lb_key, player_id)
    
    # 2. Update score
    pipe.zincrby(lb_key, score, player_id)
    
    # 3. Get new rank
    pipe.zrevrank(lb_key, player_id)
    pipe.zscore(lb_key, player_id)
    
    _, new_rank, new_score = await pipe.execute()
    
    # 4. If rank changed significantly, publish notification
    if old_rank is None or abs(new_rank - old_rank) > 0:
        await publish_rank_change(
            leaderboard_id=leaderboard_id,
            player_id=player_id,
            old_rank=old_rank + 1 if old_rank else None,
            new_rank=new_rank + 1,
            score=new_score
        )
    
    return {"new_rank": new_rank + 1, "score": new_score}

async def publish_rank_change(
    leaderboard_id: str,
    player_id: str,
    old_rank: int,
    new_rank: int,
    score: int
):
    """Publish rank change to Redis Pub/Sub."""
    
    message = json.dumps({
        "type": "rank_change",
        "leaderboard_id": leaderboard_id,
        "player_id": player_id,
        "old_rank": old_rank,
        "new_rank": new_rank,
        "score": score,
        "timestamp": datetime.utcnow().isoformat()
    })
    
    # Publish to leaderboard-specific channel
    await redis.publish(f"updates:{leaderboard_id}", message)
    
    # Publish to player-specific channel (for "your rank changed")
    await redis.publish(f"player:{player_id}", message)
```

### WebSocket Server

```python
from fastapi import WebSocket
from typing import Dict, Set

class ConnectionManager:
    def __init__(self):
        # player_id -> WebSocket connection
        self.player_connections: Dict[str, WebSocket] = {}
        # leaderboard_id -> set of player_ids subscribed
        self.leaderboard_subscribers: Dict[str, Set[str]] = {}
    
    async def connect(self, websocket: WebSocket, player_id: str):
        await websocket.accept()
        self.player_connections[player_id] = websocket
    
    async def subscribe_leaderboard(self, player_id: str, leaderboard_id: str):
        if leaderboard_id not in self.leaderboard_subscribers:
            self.leaderboard_subscribers[leaderboard_id] = set()
        self.leaderboard_subscribers[leaderboard_id].add(player_id)
    
    async def broadcast_to_leaderboard(self, leaderboard_id: str, message: dict):
        if leaderboard_id not in self.leaderboard_subscribers:
            return
        
        for player_id in self.leaderboard_subscribers[leaderboard_id]:
            if player_id in self.player_connections:
                ws = self.player_connections[player_id]
                await ws.send_json(message)

# Redis Pub/Sub listener
async def redis_listener(manager: ConnectionManager):
    pubsub = redis.pubsub()
    await pubsub.psubscribe("updates:*")
    
    async for message in pubsub.listen():
        if message["type"] == "pmessage":
            leaderboard_id = message["channel"].split(":")[1]
            data = json.loads(message["data"])
            await manager.broadcast_to_leaderboard(leaderboard_id, data)
```

---

## 📊 Impact Analysis

| Metric | Polling (Before) | WebSocket (After) |
|--------|------------------|-------------------|
| Requests/min | 24M | 100K (score updates only) |
| Server load | 400K req/sec | 2K req/sec |
| Update latency | 5 seconds avg | < 100ms |
| Bandwidth | 4.8 GB/min | 200 MB/min |

---

# Deep Dive 5: Multi-board Event Processing

## 🎯 Problem

One score updates 12+ leaderboards synchronously:
```
Player wins solo in NA → Updates:
  global:solo:daily, global:solo:weekly, global:solo:monthly, 
  global:solo:alltime, na:solo:daily, na:solo:weekly, 
  na:solo:monthly, na:solo:alltime, clan leaderboard...
```

**100K scores × 12 updates = 1.2M synchronous Redis ops**

---

## 💡 Solution: Async Event Processing

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      EVENT-DRIVEN ARCHITECTURE                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌────────┐  POST /scores  ┌───────────┐  ┌────────────────────────────────┐│
│  │ Client │───────────────►│API Server │  │ Synchronous (fast path):      ││
│  └────────┘                └─────┬─────┘  │ - Update primary leaderboard  ││
│                                  │        │ - Return immediate response    ││
│                 ┌────────────────┤        └────────────────────────────────┘│
│                 │                │                                          │
│                 ▼                ▼                                          │
│  ┌──────────────────┐   ┌──────────────┐                                    │
│  │ Redis (Primary   │   │    Kafka     │                                    │
│  │  Leaderboard)    │   │ score_events │                                    │
│  └──────────────────┘   └──────┬───────┘                                    │
│                                │                                            │
│                                ▼                                            │
│           ┌────────────────────────────────────────┐                        │
│           │          Score Processor Workers        │                        │
│           │                                        │                        │
│           │  ┌────────────────────────────────────┐│                        │
│           │  │ For each affected leaderboard:     ││                        │
│           │  │   - global:solo:weekly             ││                        │
│           │  │   - global:solo:monthly            ││                        │
│           │  │   - na:solo:weekly                 ││                        │
│           │  │   - clan:elite:weekly              ││                        │
│           │  │   → ZINCRBY on each               ││                        │
│           │  └────────────────────────────────────┘│                        │
│           └────────────────────────────────────────┘                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Implementation

```python
# API Server - Fast path
async def submit_score(player_id: str, score: int, game_mode: str, region: str):
    """Submit score with async fan-out."""
    
    # 1. Update primary leaderboard synchronously (for immediate rank)
    primary_lb = f"global:{game_mode}:weekly"
    new_rank = await update_leaderboard(primary_lb, player_id, score)
    
    # 2. Publish event to Kafka for async processing
    event = {
        "event_id": str(uuid4()),
        "player_id": player_id,
        "score": score,
        "game_mode": game_mode,
        "region": region,
        "timestamp": datetime.utcnow().isoformat()
    }
    await kafka_producer.send("score_events", event)
    
    # 3. Return immediately with primary leaderboard rank
    return {"rank": new_rank, "leaderboard": primary_lb}

# Kafka Consumer - Background processing
async def process_score_events():
    """Process score events and update all leaderboards."""
    
    async for message in kafka_consumer:
        event = message.value
        
        # Calculate all affected leaderboards
        leaderboards = get_affected_leaderboards(
            game_mode=event["game_mode"],
            region=event["region"]
        )
        
        # Batch update all leaderboards
        pipe = redis.pipeline()
        for lb_id in leaderboards:
            pipe.zincrby(f"lb:{lb_id}", event["score"], event["player_id"])
        
        await pipe.execute()
        
        # Commit Kafka offset
        await kafka_consumer.commit()

def get_affected_leaderboards(game_mode: str, region: str) -> List[str]:
    """Return all leaderboards affected by a score."""
    
    time_windows = ["daily", "weekly", "monthly", "alltime"]
    
    leaderboards = []
    for tw in time_windows:
        leaderboards.append(f"global:{game_mode}:{tw}")
        leaderboards.append(f"{region}:{game_mode}:{tw}")
    
    return leaderboards
```

---

## 📊 Impact

| Metric | Sync (Before) | Async (After) |
|--------|---------------|---------------|
| API latency | 120ms (12 updates) | 10ms (1 update) |
| Throughput | 8K scores/sec | 100K scores/sec |
| Eventual consistency | N/A | < 1 second |

---

# Deep Dive 6: Friends Leaderboard

## 🎯 Problem

Friends leaderboard is unique per player - can't pre-compute 100M variants.
- Player has 50-500 friends
- Need to rank among just those friends
- Changes when friends list changes

---

## 💡 Solution: On-Demand Computation

```python
async def get_friends_leaderboard(
    player_id: str,
    game_mode: str,
    time_window: str,
    limit: int = 50
) -> dict:
    """Compute friends leaderboard on-demand."""
    
    # 1. Get friend list from cache/DB
    friends = await get_friends(player_id)  # O(1) from cache
    friend_ids = [f["friend_id"] for f in friends]
    friend_ids.append(player_id)  # Include self
    
    # 2. Get scores for all friends from Redis
    lb_key = f"lb:global:{game_mode}:{time_window}"
    
    pipe = redis.pipeline()
    for fid in friend_ids:
        pipe.zscore(lb_key, fid)
    
    scores = await pipe.execute()
    
    # 3. Build and sort friend scores locally
    friend_scores = []
    for fid, score in zip(friend_ids, scores):
        if score is not None:
            friend_scores.append({"player_id": fid, "score": int(score)})
    
    # Sort by score descending
    friend_scores.sort(key=lambda x: x["score"], reverse=True)
    
    # Assign ranks
    for idx, entry in enumerate(friend_scores):
        entry["rank"] = idx + 1
    
    # Find player's position
    player_rank = next(
        (e["rank"] for e in friend_scores if e["player_id"] == player_id),
        None
    )
    
    return {
        "player_rank": player_rank,
        "total_friends": len(friend_scores),
        "entries": friend_scores[:limit]
    }
```

### Optimization: Cache Friend Scores

```python
class FriendScoreCache:
    """Cache friend scores with smart invalidation."""
    
    def __init__(self):
        self.cache = TTLCache(maxsize=100000, ttl=30)
    
    async def get_friend_scores(
        self,
        player_id: str,
        friend_ids: List[str],
        leaderboard_key: str
    ) -> Dict[str, int]:
        """Get scores with caching."""
        
        result = {}
        uncached = []
        
        for fid in friend_ids:
            cache_key = f"{leaderboard_key}:{fid}"
            if cache_key in self.cache:
                result[fid] = self.cache[cache_key]
            else:
                uncached.append(fid)
        
        # Fetch uncached from Redis
        if uncached:
            pipe = redis.pipeline()
            for fid in uncached:
                pipe.zscore(leaderboard_key, fid)
            
            scores = await pipe.execute()
            
            for fid, score in zip(uncached, scores):
                if score is not None:
                    result[fid] = int(score)
                    self.cache[f"{leaderboard_key}:{fid}"] = int(score)
        
        return result
```

---

## 📊 Performance

| Friends Count | Latency | Redis Ops |
|---------------|---------|-----------|
| 50 friends | 5ms | 1 pipeline (50 ZSCORE) |
| 200 friends | 15ms | 1 pipeline (200 ZSCORE) |
| 500 friends | 35ms | 1 pipeline (500 ZSCORE) |

**Within 100ms target for all reasonable friend counts**

---

## 📊 Cumulative Improvements

| Metric | V1 Naive | After All Deep Dives | Improvement |
|--------|----------|---------------------|-------------|
| Rank Query | 2,000ms | 0.5ms | **4,000x** |
| Top-100 Query | 500ms | 0.2ms | **2,500x** |
| Score Submit | 120ms | 10ms | **12x** |
| Write Throughput | 5K/sec | 100K/sec | **20x** |
| Read Throughput | 10K/sec | 500K/sec | **50x** |
| Update Latency | 5,000ms | 100ms | **50x** |
| Server Cost | $50K/mo | $15K/mo | **70% reduction** |

---

## ✅ What's Next

With all optimizations designed, we'll integrate them into the final production architecture.

[Next: Final HLD →](./05-final-hld.md)












