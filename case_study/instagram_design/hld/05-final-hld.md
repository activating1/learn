# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

                              ┌──────────────────────────┐
                              │      Mobile / Web        │
                              │       Clients            │
                              └────────────┬─────────────┘
                                           │
                                           ▼
                              ┌──────────────────────────┐
                              │       CloudFront CDN      │
                              │   (Media + Static Assets) │
                              └────────────┬─────────────┘
                                           │
                                           ▼
                              ┌──────────────────────────┐
                              │      API Gateway          │
                              │  (Rate Limit, Auth, Route)│
                              └────────────┬─────────────┘
                                           │
              ┌────────────────────────────┼────────────────────────────┐
              │                            │                            │
              ▼                            ▼                            ▼
   ┌──────────────────┐       ┌──────────────────┐       ┌──────────────────┐
   │                  │       │                  │       │                  │
   │   Post Service   │       │   Feed Service   │       │  User Service    │
   │                  │       │                  │       │                  │
   │ • Create post    │       │ • Get feed       │       │ • Profile CRUD   │
   │ • Delete post    │       │ • Merge & rank   │       │ • Follow/Unfollow│
   │ • Get post       │       │ • Explore feed   │       │ • Get followers  │
   │ • Like/Comment   │       │                  │       │                  │
   └────────┬─────────┘       └────────┬─────────┘       └────────┬─────────┘
            │                          │                          │
            │         ┌────────────────┼──────────┐               │
            │         │                │          │               │
            ▼         ▼                ▼          ▼               ▼
   ┌──────────────────────┐   ┌──────────────┐  ┌──────────────────────┐
   │   Redis Cluster      │   │  ML Ranking  │  │   Redis Cluster      │
   │                      │   │  Service     │  │                      │
   │ • Feed cache         │   │              │  │ • User cache         │
   │ • Post cache         │   │ • Score feed │  │ • Follow cache       │
   │ • Like counters      │   │ • Features   │  │ • Session cache      │
   │ • Celebrity posts    │   │              │  │                      │
   └──────────┬───────────┘   └──────────────┘  └──────────┬───────────┘
              │                                             │
              ▼                                             ▼
   ┌──────────────────────────────────────────────────────────────────────┐
   │                        Kafka Event Bus                                │
   │                                                                       │
   │  Topics:                                                              │
   │  • post.created    • post.deleted     • user.followed                │
   │  • post.liked      • media.uploaded   • user.unfollowed              │
   │  • post.commented  • media.processed  • feed.fanout                  │
   └──────────┬────────────────────┬──────────────────────┬───────────────┘
              │                    │                      │
              ▼                    ▼                      ▼
   ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
   │  Fan-out Workers │  │  Media Pipeline  │  │  Notification    │
   │                  │  │  Workers         │  │  Service         │
   │ • Push to feed   │  │                  │  │                  │
   │   caches         │  │ • Resize images  │  │ • Push notifs    │
   │ • Handle hybrid  │  │ • Compress       │  │ • Email digest   │
   │   fan-out logic  │  │ • Content mod    │  │ • In-app notifs  │
   └──────────────────┘  │ • Generate thumbs│  └──────────────────┘
                         └────────┬─────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │   S3 Buckets     │
                         │                  │
                         │ • /raw/          │
                         │ • /processed/    │
                         │ • /thumbnails/   │
                         └──────────────────┘

   ┌──────────────────────────────────────────────────────────────────────┐
   │                     SHARDED POSTGRESQL                                │
   │                                                                       │
   │  ┌──────────┐  ┌──────────┐  ┌──────────┐       ┌──────────┐        │
   │  │ Shard 0  │  │ Shard 1  │  │ Shard 2  │  ...  │ Shard 255│        │
   │  │ Primary  │  │ Primary  │  │ Primary  │       │ Primary  │        │
   │  │+2 Replica│  │+2 Replica│  │+2 Replica│       │+2 Replica│        │
   │  └──────────┘  └──────────┘  └──────────┘       └──────────┘        │
   │                                                                       │
   │  Tables per shard: users, posts, follows, likes, comments, media     │
   │  Shard key: user_id (consistent hashing)                             │
   └──────────────────────────────────────────────────────────────────────┘

   ┌──────────────────────────────────────────────────────────────────────┐
   │                      ELASTICSEARCH CLUSTER                            │
   │                                                                       │
   │  Indices: users, posts, hashtags                                     │
   │  Fed via CDC → Kafka → ES Connector                                  │
   │  Features: full-text search, fuzzy matching, auto-complete           │
   └──────────────────────────────────────────────────────────────────────┘
```

---

## 2. Request Flow: Post a Photo (Optimized)

```
┌────────┐  ┌─────┐  ┌─────────┐  ┌──────┐  ┌─────┐  ┌───────┐  ┌───────┐  ┌───────┐
│ Client │  │ CDN │  │ API GW  │  │ Post │  │ S3  │  │ Kafka │  │Fan-out│  │ Redis │
└───┬────┘  └──┬──┘  └───┬─────┘  │ Svc  │  └──┬──┘  └───┬───┘  │Workers│  └───┬───┘
    │          │          │        └──┬───┘     │         │      └───┬───┘      │
    │ 1. Get presigned URL│          │         │         │          │          │
    │─────────────────────►          │         │         │          │          │
    │          │          │──────────►│         │         │          │          │
    │          │          │          │──────────►         │          │          │
    │          │          │          │  Generate│         │          │          │
    │          │          │          │◄─────────│         │          │          │
    │◄─────────────────────────────────         │         │          │          │
    │          │          │          │          │         │          │          │
    │ 2. Upload directly to S3      │          │         │          │          │
    │─────────────────────────────────────────►│         │          │          │
    │          │          │          │          │         │          │          │
    │ 3. Create post      │          │         │         │          │          │
    │─────────────────────►          │         │         │          │          │
    │          │          │──────────►│         │         │          │          │
    │          │          │          │ Write DB │         │          │          │
    │          │          │          │──────────┤         │          │          │
    │          │          │          │          │         │          │          │
    │          │          │          │ Publish event      │          │          │
    │          │          │          │────────────────────►          │          │
    │          │          │          │          │         │          │          │
    │◄─────────────────────────────── 201      │         │          │          │
    │          │          │          │          │         │          │          │
    │          │          │          │          │  4. Async fan-out  │          │
    │          │          │          │          │         │─────────►│          │
    │          │          │          │          │         │          │─────────►│
    │          │          │          │          │         │          │ ZADD to  │
    │          │          │          │          │         │          │ follower │
    │          │          │          │          │         │          │ feeds    │
    │          │          │          │          │         │          │          │

    Total user-perceived latency: ~200ms (steps 1+3)
    Async processing: media resize + fan-out happen in background
```

---

## 3. Request Flow: Get Feed (Optimized)

```
┌────────┐  ┌─────────┐  ┌──────┐  ┌───────┐  ┌──────┐  ┌────┐
│ Client │  │ API GW  │  │ Feed │  │ Redis │  │  ML  │  │ DB │
└───┬────┘  └───┬─────┘  │ Svc  │  └───┬───┘  │ Rank │  └─┬──┘
    │           │         └──┬───┘      │      └──┬───┘    │
    │ GET /feed │            │          │         │        │
    │──────────►│            │          │         │        │
    │           │───────────►│          │         │        │
    │           │            │          │         │        │
    │           │            │ 1. Get feed cache  │        │
    │           │            │─────────►│         │        │
    │           │            │◄─────────│         │        │ 5ms
    │           │            │          │         │        │
    │           │            │ 2. Get celebrity posts      │
    │           │            │─────────►│         │        │
    │           │            │◄─────────│         │        │ 5ms
    │           │            │          │         │        │
    │           │            │ 3. Hydrate post data        │
    │           │            │─────────►│         │        │
    │           │            │◄─────────│         │        │ 10ms
    │           │            │          │         │        │
    │           │            │ 4. ML Ranking      │        │
    │           │            │───────────────────►│        │
    │           │            │◄───────────────────│        │ 20ms
    │           │            │          │         │        │
    │◄──────────│◄───────────│ 200 OK   │         │        │
    │           │            │          │         │        │

    Total latency: ~50ms
    Cache hit rate: ~95%
    DB hit: only on cache miss
```

---

## 4. Final Performance Metrics

| Metric | V1 (Naive) | Final (Optimized) | Improvement |
|--------|-----------|-------------------|-------------|
| Feed latency (P99) | 2-5s | 50ms | 40-100x |
| Post upload (user-perceived) | 3-5s | 200ms | 15-25x |
| Like action | 50ms | 2ms | 25x |
| Search latency | 500ms-2s | 20-50ms | 10-40x |
| DB read QPS | 200K (overloaded) | ~10K (95% offloaded) | 20x reduction |
| Media serve latency (global) | 200-500ms | 10-20ms (CDN) | 10-50x |
| Max throughput | ~50K QPS | ~2M QPS | 40x |
| Availability | ~99% | 99.99% | 100x fewer outages |

---

## 5. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **API Gateway** | Kong / AWS API Gateway | Rate limiting, auth, routing, circuit breaking |
| **API Services** | Go / Java | High throughput, low latency, strong typing |
| **Feed Cache** | Redis Cluster (Sorted Sets) | O(1) operations, built-in TTL, cluster mode for HA |
| **Post/User Cache** | Redis Cluster (Hashes) | Low latency, versatile data structures |
| **Primary Database** | PostgreSQL (sharded) | ACID transactions, strong consistency, mature tooling |
| **Media Storage** | AWS S3 | 11 nines durability, unlimited scale, low cost |
| **CDN** | CloudFront / Akamai | Global edge caching, TLS termination |
| **Message Queue** | Apache Kafka | High throughput, durability, exactly-once semantics |
| **Search** | Elasticsearch | Full-text search, fuzzy matching, relevance scoring |
| **ML Ranking** | TensorFlow Serving | Low-latency model inference, GPU support |
| **Media Processing** | FFmpeg + Sharp | Image/video resize, compress, format conversion |
| **Monitoring** | Prometheus + Grafana | Metrics, alerting, dashboards |
| **Tracing** | Jaeger / Zipkin | Distributed tracing across microservices |
| **Log Aggregation** | ELK Stack | Centralized logging, search, alerting |

---

## 6. Key Design Decisions Summary

| # | Decision | Choice | Alternative Considered | Why This Choice |
|---|----------|--------|----------------------|-----------------|
| 1 | Feed strategy | Hybrid fan-out | Pure push or pure pull | Push for normal users (fast reads), pull for celebrities (no write storm) |
| 2 | Feed storage | Redis Sorted Sets | Cassandra, DynamoDB | O(1) insert, O(log n) range, built-in TTL, proven at scale |
| 3 | Media upload | Presigned URL → S3 | Direct to API server | Offloads bandwidth from API servers, scales independently |
| 4 | Media processing | Async pipeline via Kafka | Synchronous processing | Non-blocking uploads, retry on failure, independent scaling |
| 5 | DB sharding | User-based sharding | Post-based, range-based | Co-locates user data, avoids cross-shard feed queries |
| 6 | Search | Elasticsearch | PostgreSQL full-text | Superior relevance, fuzzy matching, auto-complete |
| 7 | Feed ranking | ML model | Reverse chronological | Higher engagement, personalized experience |
| 8 | Like/comment counts | Redis counters + async flush | Direct DB write | 25x faster, handles burst traffic, DB writes batched |

---

## 7. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Action |
|--------|----------------|--------|
| Feed latency P99 | > 200ms | Scale feed service, check Redis |
| Redis memory usage | > 80% | Add nodes, increase eviction |
| Kafka consumer lag | > 10K messages | Scale consumers |
| DB connection pool | > 80% utilized | Add read replicas |
| Error rate (5xx) | > 0.1% | Investigate, enable circuit breaker |
| S3 upload failures | > 1% | Check S3 health, retry pipeline |
| CDN cache hit rate | < 90% | Review TTL policies, cache headers |

### Capacity Planning

| Resource | Current Capacity | Scale Trigger | Action |
|----------|-----------------|--------------|--------|
| API servers | 50 instances | CPU > 70% | Auto-scale (max 200) |
| Redis cluster | 100 nodes | Memory > 75% | Add nodes |
| DB shards | 256 shards | QPS > 600/shard | Split shards |
| Kafka brokers | 30 brokers | Throughput > 80% | Add brokers |
| Fan-out workers | 200 workers | Kafka lag > 5K | Scale workers |
| Media workers | 100 workers | Queue depth > 10K | Scale workers |

### Disaster Recovery

| Strategy | RPO | RTO | Implementation |
|----------|-----|-----|----------------|
| Multi-AZ deployment | 0 | < 30s | Active-active across AZs |
| Cross-region replication | < 1 min | < 5 min | Async replication to DR region |
| S3 cross-region replication | < 15 min | Immediate (S3 handles) | Built-in S3 CRR |
| Redis persistence | < 1s | < 30s | AOF with 1s fsync + RDB snapshots |
| Kafka replication | 0 | < 10s | Replication factor = 3 |

---

**Back to** → [📸 README](../README.md)
