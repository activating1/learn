# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive architecture for our Instagram-like system. We intentionally start simple to identify bottlenecks and problems that will drive our optimization decisions.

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
              │  │ Post Svc   │  │ │  │ Post Svc   │  │ │  │ Post Svc   │  │
              │  │ User Svc   │  │ │  │ User Svc   │  │ │  │ User Svc   │  │
              │  │ Follow Svc │  │ │  │ Follow Svc │  │ │  │ Follow Svc │  │
              │  │ Feed Svc   │  │ │  │ Feed Svc   │  │ │  │ Feed Svc   │  │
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
                              │     Primary PostgreSQL DB    │
                              │                              │
                              │  ┌─────────┐  ┌─────────┐   │
                              │  │  users  │  │  posts  │   │
                              │  └─────────┘  └─────────┘   │
                              │  ┌─────────┐  ┌─────────┐   │
                              │  │ follows │  │  likes  │   │
                              │  └─────────┘  └─────────┘   │
                              │  ┌─────────┐  ┌─────────┐   │
                              │  │comments │  │  media  │   │
                              │  └─────────┘  └─────────┘   │
                              │                              │
                              └──────────────┬───────────────┘
                                             │
                                             │ Replication
                                             ▼
                              ┌──────────────────────────────┐
                              │    Read Replica (PostgreSQL)  │
                              └──────────────────────────────┘

                              ┌──────────────────────────────┐
                              │    Media Storage (Local FS)   │
                              │    /uploads/images/           │
                              │    /uploads/videos/           │
                              └──────────────────────────────┘
```

---

## 3. Component Responsibilities

| Component | Responsibility | Technology |
|-----------|---------------|------------|
| **Load Balancer** | Distribute traffic, SSL termination, health checks | Nginx / AWS ALB |
| **API Servers** | Handle all HTTP requests, business logic | Node.js / Python |
| **Post Service** | CRUD for posts, caption processing | Monolith module |
| **User Service** | Registration, authentication, profiles | Monolith module |
| **Follow Service** | Follow/unfollow, follower lists | Monolith module |
| **Feed Service** | Generate feed by querying DB at read time | Monolith module |
| **Search Service** | Search via SQL LIKE queries | Monolith module |
| **Primary DB** | All reads and writes | PostgreSQL |
| **Read Replica** | Offload read queries | PostgreSQL replica |
| **Media Storage** | Store uploaded images/videos | Local filesystem |

---

## 4. Request Flows

### 4.1 Post a Photo (Naive)

```
┌────────┐     ┌────────┐     ┌────────┐     ┌────────┐     ┌────────┐
│ Client │     │  LB    │     │  API   │     │   DB   │     │  Disk  │
└───┬────┘     └───┬────┘     └───┬────┘     └───┬────┘     └───┬────┘
    │              │              │              │              │
    │  POST /posts │              │              │              │
    │  + image     │              │              │              │
    │─────────────►│              │              │              │
    │              │─────────────►│              │              │
    │              │              │              │              │
    │              │              │  Save image  │              │
    │              │              │  to disk     │              │
    │              │              │─────────────────────────────►│
    │              │              │              │              │
    │              │              │  INSERT post │              │
    │              │              │─────────────►│              │
    │              │              │              │              │
    │              │              │  201 Created │              │
    │              │◄─────────────│              │              │
    │◄─────────────│              │              │              │
    │              │              │              │              │

    Total Latency: ~500ms - 2s (depends on image size)
    Bottleneck: Synchronous image save + DB write
```

### 4.2 Get Home Feed (Naive)

```
┌────────┐     ┌────────┐     ┌────────┐     ┌────────┐
│ Client │     │  LB    │     │  API   │     │   DB   │
└───┬────┘     └───┬────┘     └───┬────┘     └───┬────┘
    │              │              │              │
    │  GET /feed   │              │              │
    │─────────────►│              │              │
    │              │─────────────►│              │
    │              │              │              │
    │              │              │  Query 1:    │
    │              │              │  Get user's  │
    │              │              │  following   │
    │              │              │─────────────►│
    │              │              │◄─────────────│
    │              │              │              │
    │              │              │  Query 2:    │
    │              │              │  Get posts   │
    │              │              │  from all    │
    │              │              │  followed    │
    │              │              │  users       │
    │              │              │  ORDER BY    │
    │              │              │  created_at  │
    │              │              │  LIMIT 20    │
    │              │              │─────────────►│
    │              │              │◄─────────────│  ← SLOW! JOINs on millions of rows
    │              │              │              │
    │              │              │  Query 3:    │
    │              │              │  Get user    │
    │              │              │  info for    │
    │              │              │  each post   │
    │              │              │─────────────►│  ← N+1 query problem
    │              │              │◄─────────────│
    │              │              │              │
    │              │  200 OK      │              │
    │◄─────────────│◄─────────────│              │
    │              │              │              │

    Total Latency: ~2-5 seconds (!)
    Bottleneck: Multiple DB queries, large JOINs, no caching
```

**Naive Feed SQL Query:**

```sql
-- Step 1: Get users I follow
SELECT followee_id FROM follows WHERE follower_id = :user_id;

-- Step 2: Get their recent posts (VERY SLOW at scale)
SELECT p.*, u.username, u.profile_pic_url
FROM posts p
JOIN users u ON p.user_id = u.user_id
WHERE p.user_id IN (
    SELECT followee_id FROM follows WHERE follower_id = :user_id
)
ORDER BY p.created_at DESC
LIMIT 20;

-- This query scans millions of rows when user follows thousands of people!
```

---

## 5. Problems with V1 Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     ⚠️  V1 PROBLEMS IDENTIFIED                               │
└─────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: Feed Query      │  Feed latency        │  SELECT with IN clause on     │
│  Bottleneck          │  2-5 seconds         │  millions of rows + JOINs     │
│                      │  (target: 200ms)     │  = full table scans           │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: Celebrity       │  Celebrity posts     │  Fan-out to 10M+ followers    │
│  Problem             │  cause DB hotspot    │  = thundering herd on read    │
│                      │  and timeout         │                               │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: No Caching      │  Every request       │  100K+ identical feed reads   │
│                      │  hits database       │  per second, all hitting DB   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: Media on        │  Disk I/O bottleneck │  Serving images from local    │
│  Local Storage       │  No CDN, high latency│  disk = no geo-distribution   │
│                      │  for global users    │  200ms+ for distant users     │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: Single DB       │  DB becomes          │  Single PostgreSQL can handle │
│  Bottleneck          │  bottleneck at 50K   │  ~10K QPS; we need 200K+     │
│                      │  QPS                 │                               │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: Synchronous     │  Post upload takes   │  Image processing (resize,    │
│  Media Processing    │  seconds; poor UX    │  compress) is blocking the    │
│                      │                      │  API response                 │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: SQL LIKE        │  Search is slow and  │  LIKE '%query%' = full table  │
│  Search              │  doesn't support     │  scan, no fuzzy matching,     │
│                      │  fuzzy matching      │  no ranking                   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P8: Monolith        │  Hard to scale       │  Can't scale feed service     │
│  Architecture        │  independently       │  separately from post service │
│                      │                      │                               │
└──────────────────────┴──────────────────────┴───────────────────────────────┘
```

### Problem Impact Summary

| Problem | Latency Impact | Scale Impact | User Impact |
|---------|---------------|-------------|-------------|
| P1: Feed query | 2-5s (target 200ms) | Degrades linearly with follows | Feed unusable at scale |
| P2: Celebrity storm | Spikes to 10s+ | DB connection pool exhaustion | Cascading failure |
| P3: No caching | 10x DB load | Limits QPS to ~10K | Slow response times |
| P4: Local media | 200ms+ per image | Can't serve global users | Poor international UX |
| P5: Single DB | N/A | Hard ceiling at 50K QPS | Service outages |
| P6: Sync processing | +2-5s per upload | Blocks API threads | Upload timeouts |
| P7: SQL search | 500ms+ | Full table scan | Irrelevant results |
| P8: Monolith | N/A | Deployment bottleneck | Slow feature velocity |

---

## 6. What Needs to Change

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          OPTIMIZATION ROADMAP                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Deep Dive 1: Feed Generation Strategy                                      │
│  ────────────────────────────────────                                       │
│  Solve: P1 (Feed query), P2 (Celebrity problem)                            │
│  How: Hybrid fan-out (push for regular users, pull for celebrities)         │
│                                                                              │
│  Deep Dive 2: Media Storage & CDN Pipeline                                  │
│  ──────────────────────────────────────────                                 │
│  Solve: P4 (Local media), P6 (Sync processing)                             │
│  How: S3 + CDN + async media processing pipeline                           │
│                                                                              │
│  Deep Dive 3: Caching Architecture                                          │
│  ────────────────────────────────────                                       │
│  Solve: P3 (No caching), P5 (Single DB)                                    │
│  How: Multi-layer caching with Redis (feed cache, post cache, user cache)   │
│                                                                              │
│  Deep Dive 4: Database Sharding                                             │
│  ────────────────────────────────                                           │
│  Solve: P5 (Single DB bottleneck)                                           │
│  How: Horizontal sharding by user_id for posts, consistent hashing          │
│                                                                              │
│  Deep Dive 5: Search & Discovery                                            │
│  ────────────────────────────────                                           │
│  Solve: P7 (SQL LIKE search)                                                │
│  How: Elasticsearch for full-text search, ML-based explore feed             │
│                                                                              │
│  Deep Dive 6: Feed Ranking & Personalization                                │
│  ─────────────────────────────────────────────                              │
│  Solve: Engagement optimization beyond chronological                        │
│  How: ML ranking model with engagement signals                              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
