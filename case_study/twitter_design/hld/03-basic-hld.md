# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive architecture for our Twitter-like system. We intentionally start simple to identify bottlenecks and problems that will drive our optimization decisions.

**Philosophy**: Start simple, identify problems, then optimize with clear justification.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

                                    ┌─────────────────┐
                                    │                 │
                                    │   Mobile Apps   │
                                    │   Web Clients   │
                                    │                 │
                                    └────────┬────────┘
                                             │
                                             │ HTTPS
                                             ▼
                              ┌──────────────────────────────┐
                              │                              │
                              │        Load Balancer         │
                              │         (Nginx/ALB)          │
                              │                              │
                              └──────────────┬───────────────┘
                                             │
                        ┌────────────────────┼────────────────────┐
                        │                    │                    │
                        ▼                    ▼                    ▼
              ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
              │                  │ │                  │ │                  │
              │   API Server 1   │ │   API Server 2   │ │   API Server N   │
              │                  │ │                  │ │                  │
              │  ┌────────────┐  │ │  ┌────────────┐  │ │  ┌────────────┐  │
              │  │ Tweet Svc  │  │ │  │ Tweet Svc  │  │ │  │ Tweet Svc  │  │
              │  │ User Svc   │  │ │  │ User Svc   │  │ │  │ User Svc   │  │
              │  │ Follow Svc │  │ │  │ Follow Svc │  │ │  │ Follow Svc │  │
              │  │ Timeline   │  │ │  │ Timeline   │  │ │  │ Timeline   │  │
              │  │ Search Svc │  │ │  │ Search Svc │  │ │  │ Search Svc │  │
              │  └────────────┘  │ │  └────────────┘  │ │  └────────────┘  │
              │                  │ │                  │ │                  │
              └────────┬─────────┘ └────────┬─────────┘ └────────┬─────────┘
                       │                    │                    │
                       └────────────────────┼────────────────────┘
                                            │
                                            ▼
                              ┌──────────────────────────────┐
                              │                              │
                              │     Primary MySQL Database   │
                              │                              │
                              │  ┌─────────┐  ┌─────────┐   │
                              │  │  users  │  │ tweets  │   │
                              │  └─────────┘  └─────────┘   │
                              │  ┌─────────┐  ┌─────────┐   │
                              │  │ follows │  │  likes  │   │
                              │  └─────────┘  └─────────┘   │
                              │                              │
                              └──────────────┬───────────────┘
                                             │
                                             │ Replication
                                             ▼
                              ┌──────────────────────────────┐
                              │     Read Replica (MySQL)     │
                              └──────────────────────────────┘
```

---

## 3. Component Responsibilities

| Component | Responsibility | Technology |
|-----------|---------------|------------|
| Load Balancer | Distribute traffic, SSL termination, health checks | Nginx / AWS ALB |
| API Server | Handle HTTP requests, business logic, validation | Node.js / Python |
| Tweet Service | Create, read, delete tweets | Part of API Server |
| User Service | User profile management, authentication | Part of API Server |
| Follow Service | Manage follow relationships | Part of API Server |
| Timeline Service | Generate user timelines | Part of API Server |
| Search Service | Full-text search on tweets | Part of API Server |
| Primary DB | Write operations, source of truth | MySQL 8.0 |
| Read Replica | Read operations, reduce primary load | MySQL 8.0 |

---

## 4. Request Flow Walkthroughs

### 4.1 Post Tweet Flow

```
┌────────────────────────────────────────────────────────────────────────────┐
│                          POST TWEET FLOW (V1)                               │
└────────────────────────────────────────────────────────────────────────────┘

  User                 LB              API Server           MySQL Primary
   │                   │                    │                     │
   │  POST /tweets     │                    │                     │
   ├──────────────────►│                    │                     │
   │                   │  Route request     │                     │
   │                   ├───────────────────►│                     │
   │                   │                    │                     │
   │                   │                    │  Validate user      │
   │                   │                    │  (auth check)       │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │                     │
   │                   │                    │  INSERT tweet       │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │                     │
   │                   │                    │  UPDATE user        │
   │                   │                    │  tweet_count++      │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │                     │
   │                   │  201 Created       │                     │
   │◄──────────────────┼────────────────────┤                     │
   │                   │                    │                     │

   Total Latency: ~50-100ms (simple case)
```

### 4.2 Get Home Timeline Flow (THE PROBLEM)

```
┌────────────────────────────────────────────────────────────────────────────┐
│                      GET HOME TIMELINE FLOW (V1)                            │
│                        ⚠️  PROBLEMATIC FLOW ⚠️                              │
└────────────────────────────────────────────────────────────────────────────┘

  User                 LB              API Server           MySQL Replica
   │                   │                    │                     │
   │  GET /timeline    │                    │                     │
   ├──────────────────►│                    │                     │
   │                   │  Route request     │                     │
   │                   ├───────────────────►│                     │
   │                   │                    │                     │
   │                   │                    │  Step 1: Get users  │
   │                   │                    │  I follow           │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │  Returns 200 users  │
   │                   │                    │                     │
   │                   │                    │  Step 2: Get tweets │
   │                   │                    │  from ALL 200 users │
   │                   │                    │  sorted by time     │
   │                   │                    ├────────────────────►│
   │                   │                    │                     │
   │                   │                    │  ⚠️ EXPENSIVE QUERY │
   │                   │                    │  SELECT * FROM tweets
   │                   │                    │  WHERE author_id IN (
   │                   │                    │    ...200 IDs...   │
   │                   │                    │  )                  │
   │                   │                    │  ORDER BY created_at
   │                   │                    │  DESC LIMIT 20      │
   │                   │                    │                     │
   │                   │                    │◄────────────────────┤
   │                   │                    │  Returns 20 tweets  │
   │                   │                    │                     │
   │                   │                    │  Step 3: Hydrate    │
   │                   │                    │  tweet authors      │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │                     │
   │                   │  200 OK            │                     │
   │◄──────────────────┼────────────────────┤                     │
   │                   │                    │                     │

   Total Latency: 500ms - 2000ms+ ⚠️ UNACCEPTABLE
```

### 4.3 Follow User Flow

```
┌────────────────────────────────────────────────────────────────────────────┐
│                        FOLLOW USER FLOW (V1)                                │
└────────────────────────────────────────────────────────────────────────────┘

  User                 LB              API Server           MySQL Primary
   │                   │                    │                     │
   │  POST /follow     │                    │                     │
   ├──────────────────►│                    │                     │
   │                   │  Route request     │                     │
   │                   ├───────────────────►│                     │
   │                   │                    │                     │
   │                   │                    │  Check not already  │
   │                   │                    │  following          │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │                     │
   │                   │                    │  INSERT follow      │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │                     │
   │                   │                    │  UPDATE follower    │
   │                   │                    │  following_count++  │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │                     │
   │                   │                    │  UPDATE followee    │
   │                   │                    │  follower_count++   │
   │                   │                    ├────────────────────►│
   │                   │                    │◄────────────────────┤
   │                   │                    │                     │
   │                   │  200 OK            │                     │
   │◄──────────────────┼────────────────────┤                     │
   │                   │                    │                     │

   Total Latency: ~80ms
```

---

## 5. The Timeline Query Problem - Deep Analysis

### The Naive Query

```sql
-- Step 1: Get who I follow
SELECT followee_id 
FROM follows 
WHERE follower_id = :my_user_id;
-- Returns: [user_1, user_2, ..., user_200]

-- Step 2: Get their tweets (THE PROBLEM)
SELECT t.*, u.username, u.display_name, u.profile_image
FROM tweets t
JOIN users u ON t.author_id = u.user_id
WHERE t.author_id IN (user_1, user_2, ..., user_200)
  AND t.is_deleted = FALSE
ORDER BY t.created_at DESC
LIMIT 20;
```

### Why This Is Terrible

| Issue | Impact | Scale |
|-------|--------|-------|
| Large IN clause | Query planner struggles with 200+ values | O(n) where n = following count |
| No index optimization | Can't use single index for IN + ORDER BY | Full index scan |
| Sorting in memory | 200 users × 100 tweets each = 20K rows to sort | O(n log n) |
| JOIN overhead | Must join users table for each tweet | Additional I/O |
| No caching | Every timeline request hits DB | 100K requests/sec to DB |

### Query Execution Analysis

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    QUERY EXECUTION BREAKDOWN                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  User follows 200 accounts                                                  │
│  Each account tweets ~10/day on average                                     │
│  Looking at last 24 hours = 2000 potential tweets                           │
│                                                                              │
│  Step 1: Get followee IDs                                                   │
│  ┌─────────────────────────────────────────┐                                │
│  │ Index lookup on follower_id             │  ~1ms                          │
│  │ Returns 200 IDs                         │                                │
│  └─────────────────────────────────────────┘                                │
│                                                                              │
│  Step 2: Fetch tweets for 200 users                                         │
│  ┌─────────────────────────────────────────┐                                │
│  │ For EACH user_id:                       │                                │
│  │   - Index seek on author_id             │  ~5ms × 200 = 1000ms           │
│  │   - Fetch recent tweets                 │                                │
│  │   - Return to query executor            │                                │
│  └─────────────────────────────────────────┘                                │
│                                                                              │
│  Step 3: Sort all fetched tweets                                            │
│  ┌─────────────────────────────────────────┐                                │
│  │ Sort 2000 tweets by created_at DESC     │  ~50ms                         │
│  │ Memory: 2000 × 500 bytes = 1MB          │                                │
│  └─────────────────────────────────────────┘                                │
│                                                                              │
│  Step 4: JOIN with users table                                              │
│  ┌─────────────────────────────────────────┐                                │
│  │ For each of 20 tweets:                  │  ~20ms                         │
│  │   - Lookup user details                 │                                │
│  └─────────────────────────────────────────┘                                │
│                                                                              │
│  Total: 1ms + 1000ms + 50ms + 20ms = ~1070ms                               │
│                                                                              │
│  ⚠️ This is PER REQUEST! With 100K req/sec = SYSTEM MELTDOWN               │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Problems with V1 Architecture

### Problem Summary Table

| # | Problem | Symptom | Impact | Severity |
|---|---------|---------|--------|----------|
| 1 | Timeline query is O(n) | High latency (>1s) | Poor UX, timeouts | 🔴 Critical |
| 2 | No caching | Every request hits DB | DB overload | 🔴 Critical |
| 3 | Celebrity problem | 1 tweet → millions of timeline queries | Thundering herd | 🔴 Critical |
| 4 | Single DB bottleneck | All writes to one server | Scalability limit | 🟡 High |
| 5 | Monolithic service | Can't scale independently | Resource waste | 🟡 High |
| 6 | No async processing | Slow operations block requests | Latency spikes | 🟡 High |
| 7 | Full-text search on MySQL | Poor search performance | Bad search UX | 🟠 Medium |
| 8 | No media optimization | Large files served directly | Slow media loads | 🟠 Medium |

### Detailed Problem Analysis

#### Problem 1: Timeline Query Explosion

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM 1: TIMELINE QUERY EXPLOSION                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  User opens app → GET /timeline/home                                        │
│                                                                              │
│  Query complexity: O(F × T)                                                 │
│  Where: F = users followed, T = tweets per user                             │
│                                                                              │
│  Example: User follows 500 accounts                                         │
│  Each account has 50 recent tweets                                          │
│  Query must scan: 500 × 50 = 25,000 rows                                   │
│  Then sort 25,000 rows                                                      │
│  Then return top 20                                                         │
│                                                                              │
│  Latency: 2-5 seconds ❌                                                    │
│  Target: < 100ms                                                            │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Problem 2: No Caching Layer

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM 2: DATABASE OVERLOAD                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Read traffic: 100,000 requests/second                                      │
│  Each timeline request: 3-5 DB queries                                      │
│  Total DB load: 300,000 - 500,000 queries/second                           │
│                                                                              │
│  MySQL capacity: ~50,000 queries/second (optimistic)                       │
│                                                                              │
│  Result: Database immediately overwhelmed                                   │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │               DB CPU Usage Over Time                                 │   │
│  │  100% ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ▓▓▓   │   │
│  │   75% ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ▓▓▓▓▓▓▓       │   │
│  │   50% ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ▓▓▓▓▓▓▓▓▓               │   │
│  │   25% ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ▓▓▓▓▓▓▓▓▓▓▓▓▓                         │   │
│  │    0% ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓                                       │   │
│  │        └────────┬────────┘└────────┬────────┘└──────┬───────┘     │   │
│  │             1K users          10K users         50K users         │   │
│  │                                                 ← CRASH →         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Problem 3: Celebrity Tweet Storm

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM 3: CELEBRITY THUNDERING HERD                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Celebrity with 50 million followers posts a tweet                          │
│                                                                              │
│  Scenario:                                                                   │
│  - 10% of followers have app open = 5 million users                        │
│  - Each refreshes timeline within 1 minute                                  │
│  - Each timeline query includes this tweet                                  │
│                                                                              │
│  Impact:                                                                     │
│  - 5 million additional timeline queries                                    │
│  - All hitting the same celebrity's tweet data                             │
│  - Database hot spot on celebrity's user_id partition                      │
│                                                                              │
│                        ┌─────────────────┐                                  │
│  Celebrity tweets ────►│     DB Row      │◄──── 5M concurrent reads        │
│                        │ (single record) │                                  │
│                        └─────────────────┘                                  │
│                              ▲                                              │
│                              │                                              │
│                         HOT SPOT!                                           │
│                                                                              │
│  Result: Cascading failures, slow timelines for ALL users                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### Problem 4: Write Scalability Limit

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM 4: SINGLE PRIMARY BOTTLENECK                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  All writes go to single MySQL primary:                                     │
│  - Tweet inserts: 6,000/sec average, 150,000/sec peak                      │
│  - Like updates: 50,000/sec                                                 │
│  - Follow inserts: 5,000/sec                                                │
│  - Counter updates: 100,000/sec                                             │
│                                                                              │
│  Total writes: 300,000+ operations/sec during peak                         │
│                                                                              │
│  Single MySQL limits:                                                        │
│  - ~20,000 writes/sec with good hardware                                    │
│  - Connection limit: 10,000 concurrent                                      │
│  - Write ahead log (WAL) becomes bottleneck                                │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     Single Primary Problem                           │   │
│  │                                                                       │   │
│  │     All Writes                                                        │   │
│  │         │                                                             │   │
│  │    ┌────┴────┐                                                       │   │
│  │    │         │                                                       │   │
│  │    ▼         ▼                                                       │   │
│  │   ┌─────────────────┐                                                │   │
│  │   │  MySQL Primary  │ ← Single point of failure                      │   │
│  │   │   (bottleneck)  │   No horizontal scaling                        │   │
│  │   └─────────────────┘                                                │   │
│  │                                                                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Performance Metrics (V1)

| Metric | Target | V1 Actual | Gap |
|--------|--------|-----------|-----|
| Timeline P50 latency | 30ms | 800ms | 26x worse |
| Timeline P99 latency | 100ms | 5000ms | 50x worse |
| Post tweet latency | 50ms | 80ms | 1.6x worse |
| Max concurrent users | 1M | 50K | 20x worse |
| DB queries/sec capacity | 100K | 300K needed | 3x over |
| System availability | 99.99% | 99% | 100x worse |

---

## 8. Why We Need to Improve

### The Business Impact

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         BUSINESS IMPACT OF V1                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  User Experience:                                                            │
│  ├── Timeline takes 2-5 seconds to load                                    │
│  ├── 40% of users abandon after 3 seconds                                  │
│  ├── App feels "broken" during peak times                                  │
│  └── Users migrate to competitors                                           │
│                                                                              │
│  Technical Debt:                                                             │
│  ├── Cannot scale beyond 50K concurrent users                              │
│  ├── Peak events (sports, elections) cause outages                         │
│  ├── Celebrity tweets crash the system                                      │
│  └── Adding features makes it worse                                         │
│                                                                              │
│  Cost:                                                                       │
│  ├── Massive over-provisioning to handle peaks                             │
│  ├── Expensive database instances                                           │
│  ├── High cloud bills for low utilization                                  │
│  └── Engineering time fighting fires                                        │
│                                                                              │
│  ─────────────────────────────────────────────────────────────────────────  │
│                                                                              │
│  We need a fundamentally different approach.                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Optimization Roadmap

| Priority | Problem | Solution (Deep Dive) | Expected Improvement |
|----------|---------|---------------------|---------------------|
| 1 | Slow timelines | Fan-out on Write + Caching | 100x faster |
| 2 | No caching | Redis Timeline Cache | 10x fewer DB queries |
| 3 | Celebrity problem | Hybrid Fan-out Strategy | Handle 100M follower accounts |
| 4 | Single DB | Sharding + Read replicas | 10x write capacity |
| 5 | Media latency | CDN + Async processing | Global < 50ms |
| 6 | Poor search | Elasticsearch | Full-text search < 200ms |

---

## 9. What We'll Build

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    FROM V1 TO OPTIMIZED ARCHITECTURE                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  V1 (Current)                       Optimized (Target)                      │
│  ─────────────                      ────────────────────                    │
│                                                                              │
│  ┌─────────┐                        ┌─────────┐                             │
│  │   API   │                        │   API   │                             │
│  └────┬────┘                        └────┬────┘                             │
│       │                                  │                                   │
│       ▼                                  ▼                                   │
│  ┌─────────┐                        ┌─────────┐                             │
│  │   DB    │                        │  Cache  │ ◄─── Timeline Cache         │
│  └─────────┘                        └────┬────┘                             │
│                                          │                                   │
│                                          ▼                                   │
│                                     ┌─────────┐                             │
│                                     │ Sharded │ ◄─── Horizontal Scale       │
│                                     │   DB    │                             │
│                                     └────┬────┘                             │
│                                          │                                   │
│                                          ▼                                   │
│                                     ┌─────────┐                             │
│                                     │  Kafka  │ ◄─── Async Processing       │
│                                     └────┬────┘                             │
│                                          │                                   │
│                                     ┌────┴────┐                             │
│                                     ▼         ▼                             │
│                               ┌─────────┐ ┌─────────┐                       │
│                               │ Fan-out │ │ Search  │                       │
│                               │ Workers │ │ Indexer │                       │
│                               └─────────┘ └─────────┘                       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 10. Summary

| Aspect | V1 Status | Key Issue |
|--------|-----------|-----------|
| Timeline Generation | ❌ Pull-based, on-demand | O(n) query complexity |
| Caching | ❌ None | Every request hits DB |
| Celebrity Handling | ❌ No special handling | Thundering herd |
| Database | ❌ Single primary | Bottleneck at 20K writes/sec |
| Media | ❌ Stored in DB/file system | No CDN, slow globally |
| Search | ❌ MySQL LIKE queries | Poor relevance, slow |
| Async Processing | ❌ None | All work in request path |

---

## What's Next?

Our first and most critical optimization is changing how timelines are generated. Instead of computing timelines on every read, we'll pre-compute them when tweets are posted.

**[Next: Deep Dives - All Optimizations →](04-deep-dives.md)**

