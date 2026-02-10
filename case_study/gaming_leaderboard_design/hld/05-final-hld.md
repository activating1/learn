# 🏆 Final HLD - Production Architecture

[← Previous: Deep Dives](./04-deep-dives.md) | [Back to README](../README.md)

---

## 🎯 Goals Achieved

| Requirement | Target | Achieved | How |
|-------------|--------|----------|-----|
| Rank Query Latency | < 100ms | < 1ms | Redis Sorted Sets |
| Top-N Query Latency | < 50ms | < 1ms | Redis + CDN Cache |
| Score Update Latency | < 100ms | < 15ms | Async event processing |
| Write Throughput | 100K/sec | 100K/sec | Sharded Redis + Kafka |
| Read Throughput | 200K/sec | 500K/sec | Multi-tier caching |
| Real-time Updates | < 5s | < 100ms | WebSocket + Pub/Sub |
| Availability | 99.9% | 99.95% | Multi-region, redundancy |

---

## 🏗️ Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    PRODUCTION ARCHITECTURE                                                        │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

                                          ┌─────────────────────────────────────┐
                                          │           GAME CLIENTS              │
                                          │    (Mobile / PC / Console / Web)    │
                                          └─────────────────┬───────────────────┘
                                                            │
                                          ┌─────────────────┴───────────────────┐
                                          │                                     │
                                          ▼                                     ▼
                              ┌───────────────────────┐           ┌───────────────────────┐
                              │      CloudFront       │           │    WebSocket LB       │
                              │      (CDN Edge)       │           │   (AWS ALB/NLB)       │
                              │                       │           │                       │
                              │  • Top-100 cache (5s) │           │  • Sticky sessions    │
                              │  • Static assets      │           │  • Health checks      │
                              │  • 60% cache hit      │           │                       │
                              └───────────┬───────────┘           └───────────┬───────────┘
                                          │                                   │
                                          ▼                                   ▼
                              ┌───────────────────────┐           ┌───────────────────────┐
                              │   Application LB      │           │   WebSocket Servers   │
                              │      (AWS ALB)        │           │      (8 nodes)        │
                              │                       │           │                       │
                              │  • Rate limiting      │           │  • 250K connections   │
                              │  • Health checks      │           │  • Redis Pub/Sub      │
                              │  • TLS termination    │           │  • Auto-scale         │
                              └───────────┬───────────┘           └───────────┬───────────┘
                                          │                                   │
                     ┌────────────────────┼────────────────────┐              │
                     │                    │                    │              │
                     ▼                    ▼                    ▼              │
            ┌──────────────┐     ┌──────────────┐     ┌──────────────┐        │
            │  API Server  │     │  API Server  │     │  API Server  │        │
            │    (K8s)     │     │    (K8s)     │     │    (K8s)     │        │
            │              │     │              │     │              │        │
            │ ┌──────────┐ │     │ ┌──────────┐ │     │ ┌──────────┐ │        │
            │ │ L1 Cache │ │     │ │ L1 Cache │ │     │ │ L1 Cache │ │        │
            │ │  (5sec)  │ │     │ │  (5sec)  │ │     │ │  (5sec)  │ │        │
            │ └──────────┘ │     │ └──────────┘ │     │ └──────────┘ │        │
            └──────┬───────┘     └──────┬───────┘     └──────┬───────┘        │
                   │                    │                    │                │
                   └────────────────────┼────────────────────┘                │
                                        │                                     │
       ┌────────────────────────────────┼─────────────────────────────────────┤
       │                                │                                     │
       ▼                                ▼                                     ▼
┌─────────────────┐          ┌─────────────────────────────┐       ┌─────────────────┐
│  Kafka Cluster  │          │      Redis Cluster          │       │  Redis Pub/Sub  │
│   (3 brokers)   │          │      (16 Shards)            │       │   (Dedicated)   │
│                 │          │                             │       │                 │
│ ┌─────────────┐ │          │  ┌─────────┐ ┌─────────┐   │       │  • Channels:    │
│ │score_events │ │          │  │ Shard 0 │ │ Shard 1 │   │       │    updates:*    │
│ │rank_changes │ │          │  │ Global  │ │ Global  │   │       │    player:*     │
│ │analytics    │ │          │  │ Solo    │ │ Duo     │   │       │                 │
│ └─────────────┘ │          │  └─────────┘ └─────────┘   │       └─────────────────┘
│                 │          │  ┌─────────┐ ┌─────────┐   │
│  100K msg/sec   │          │  │ Shard 2 │ │  ...    │   │
└────────┬────────┘          │  │ NA/LATAM│ │         │   │
         │                   │  └─────────┘ └─────────┘   │
         │                   │                             │
         │                   │  Total: ~10GB RAM           │
         │                   │  100K+ ops/sec per shard    │
         │                   └─────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              SCORE PROCESSOR WORKERS (K8s)                               │
│                                                                                         │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐            │
│  │   Worker 1    │  │   Worker 2    │  │   Worker 3    │  │   Worker N    │            │
│  │               │  │               │  │               │  │               │            │
│  │ • Consume     │  │ • Consume     │  │ • Consume     │  │ • Consume     │            │
│  │   Kafka       │  │   Kafka       │  │   Kafka       │  │   Kafka       │            │
│  │ • Update all  │  │ • Update all  │  │ • Update all  │  │ • Update all  │            │
│  │   leaderboards│  │   leaderboards│  │   leaderboards│  │   leaderboards│            │
│  │ • Validate    │  │ • Validate    │  │ • Validate    │  │ • Validate    │            │
│  └───────────────┘  └───────────────┘  └───────────────┘  └───────────────┘            │
│                                                                                         │
│  Auto-scales based on Kafka consumer lag                                                │
└─────────────────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                                   DATA LAYER                                             │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                         │
│  ┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐ │
│  │      PostgreSQL         │  │     Elasticsearch       │  │     S3 (Archive)        │ │
│  │   (Aurora Cluster)      │  │      (3 nodes)          │  │                         │ │
│  │                         │  │                         │  │                         │ │
│  │  • Player profiles      │  │  • Player search        │  │  • Historical data      │ │
│  │  • Game sessions        │  │  • Username lookup      │  │  • Analytics exports    │ │
│  │  • Score events (audit) │  │  • Full-text search     │  │  • Compliance archive   │ │
│  │  • Clan data            │  │                         │  │                         │ │
│  │                         │  │  Latency: <50ms         │  │  Cost: $0.02/GB         │ │
│  │  Primary + 2 Read       │  │                         │  │                         │ │
│  │  Replicas               │  │                         │  │                         │ │
│  └─────────────────────────┘  └─────────────────────────┘  └─────────────────────────┘ │
│                                                                                         │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Request Flows

### Flow 1: Submit Score (End-to-End)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              SUBMIT SCORE FLOW                                          │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                         │
│  Client                API Server              Redis              Kafka                 │
│    │                       │                     │                  │                   │
│    │  POST /scores         │                     │                  │                   │
│    │──────────────────────►│                     │                  │                   │
│    │                       │                     │                  │                   │
│    │                       │  1. Validate JWT    │                  │                   │
│    │                       │  2. Anti-cheat check│                  │                   │
│    │                       │                     │                  │                   │
│    │                       │  ZINCRBY (primary)  │                  │                   │
│    │                       │─────────────────────►  Update          │                   │
│    │                       │                     │  global:solo:    │                   │
│    │                       │                     │  weekly          │                   │
│    │                       │◄─────────────────────                  │                   │
│    │                       │                     │                  │                   │
│    │                       │  ZREVRANK           │                  │                   │
│    │                       │─────────────────────►  Get new rank    │                   │
│    │                       │◄─────────────────────  (1247)          │                   │
│    │                       │                     │                  │                   │
│    │                       │  Publish event      │                  │                   │
│    │                       │─────────────────────────────────────────►  score_events   │
│    │                       │                     │                  │  topic            │
│    │                       │                     │                  │                   │
│    │  {rank: 1247, ...}    │                     │                  │                   │
│    │◄──────────────────────│                     │                  │                   │
│    │                       │                     │                  │                   │
│    │  Total Latency: 10-15ms                     │                  │                   │
│                                                                                         │
└─────────────────────────────────────────────────────────────────────────────────────────┘

         Background (async):
         ┌─────────────────────────────────────────────────────────────┐
         │  Kafka Consumer                          Redis              │
         │       │                                    │                │
         │       │  Consume score_events              │                │
         │       │────────────────────────►           │                │
         │       │                                    │                │
         │       │  For each leaderboard:             │                │
         │       │  ZINCRBY global:solo:monthly       │                │
         │       │  ZINCRBY global:solo:alltime       │                │
         │       │  ZINCRBY na:solo:weekly            │                │
         │       │  ... (12 boards total)             │                │
         │       │───────────────────────────────────►│                │
         │       │                                    │                │
         │  Async Latency: 100-500ms                  │                │
         └─────────────────────────────────────────────────────────────┘
```

### Flow 2: Get Top-100 (With Caching)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              GET TOP-100 FLOW                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                         │
│  Case A: CDN Cache Hit (60% of requests)                                                │
│  ────────────────────────────────────────                                               │
│                                                                                         │
│  Client ──► CDN ──► Cached Response (< 5ms total)                                       │
│                                                                                         │
│                                                                                         │
│  Case B: L1 Cache Hit (25% of requests)                                                 │
│  ────────────────────────────────────────                                               │
│                                                                                         │
│  Client ──► CDN (miss) ──► LB ──► API Server ──► L1 Cache ──► Response (< 15ms)        │
│                                                                                         │
│                                                                                         │
│  Case C: Redis (15% of requests)                                                        │
│  ────────────────────────────────────────                                               │
│                                                                                         │
│  Client ──► CDN (miss) ──► LB ──► API Server ──► L1 (miss) ──► Redis ──► Response      │
│                                                                                         │
│    ZREVRANGE leaderboard:global:solo:weekly 0 99 WITHSCORES                             │
│                                                                                         │
│  Total Latency: < 25ms                                                                  │
│                                                                                         │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Flow 3: Real-time Rank Update

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                           REAL-TIME UPDATE FLOW                                          │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                         │
│                                                                                         │
│  Player A                 API Server           Redis Pub/Sub        WebSocket Server   │
│  submits score                │                     │                      │            │
│       │                       │                     │                      │            │
│       │  Score processed      │                     │                      │            │
│       │──────────────────────►│                     │                      │            │
│       │                       │                     │                      │            │
│       │                       │  PUBLISH updates:   │                      │            │
│       │                       │  global:solo:weekly │                      │            │
│       │                       │─────────────────────►                      │            │
│       │                       │                     │                      │            │
│       │                       │                     │  Push to channel     │            │
│       │                       │                     │─────────────────────►│            │
│       │                       │                     │                      │            │
│       │                       │                     │      WebSocket       │            │
│       │                       │                     │      Push to         │            │
│       │                       │                     │      subscribers     │            │
│       │                       │                     │                      │            │
│       │                       │                     │                      ▼            │
│       │                       │                     │  ┌───────────────────────────┐   │
│       │                       │                     │  │ Player B, C, D...         │   │
│       │                       │                     │  │ viewing leaderboard       │   │
│       │                       │                     │  │                           │   │
│       │                       │                     │  │ Receive: {                │   │
│       │                       │                     │  │   type: "rank_change",    │   │
│       │                       │                     │  │   player: "PlayerA",      │   │
│       │                       │                     │  │   new_rank: 1247          │   │
│       │                       │                     │  │ }                         │   │
│       │                       │                     │  └───────────────────────────┘   │
│                                                                                         │
│  End-to-End Latency: < 100ms                                                            │
│                                                                                         │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Final Performance Metrics

| Metric | Target | Achieved | Notes |
|--------|--------|----------|-------|
| **Latency** ||||
| Top-100 Query (p50) | < 50ms | 2ms | CDN cache hit |
| Top-100 Query (p99) | < 100ms | 25ms | Redis fetch |
| Rank Query (p50) | < 100ms | 0.5ms | Redis ZREVRANK |
| Rank Query (p99) | < 200ms | 5ms | With neighbors |
| Score Submit (p50) | < 100ms | 10ms | Sync path only |
| Score Submit (p99) | < 200ms | 45ms | Including validation |
| Real-time Update | < 5s | 80ms | Pub/Sub + WebSocket |
| **Throughput** ||||
| Read Operations | 200K/sec | 500K/sec | With caching |
| Write Operations | 100K/sec | 100K/sec | Kafka buffering |
| WebSocket Connections | 2M concurrent | 2M | 8 WS servers |
| **Availability** ||||
| Uptime SLA | 99.9% | 99.95% | Multi-region |
| MTTR | < 15 min | < 5 min | Auto-recovery |

---

## 🛠️ Technology Stack

| Layer | Technology | Rationale |
|-------|------------|-----------|
| **CDN** | AWS CloudFront | Global edge caching, 5-10s TTL for top-N |
| **Load Balancer** | AWS ALB/NLB | Layer 7 routing, health checks, rate limiting |
| **API Servers** | Node.js on K8s | Async I/O, auto-scaling, 12 pods |
| **WebSocket** | Socket.io on K8s | Sticky sessions, horizontal scaling |
| **Leaderboard Store** | Redis Cluster | Sorted Sets, O(log N) operations, 16 shards |
| **Pub/Sub** | Redis Pub/Sub | Real-time notifications, dedicated cluster |
| **Message Queue** | Apache Kafka | Event sourcing, exactly-once delivery |
| **Primary Database** | Aurora PostgreSQL | ACID for profiles, 3 nodes |
| **Search** | Elasticsearch | Player search, username autocomplete |
| **Object Storage** | AWS S3 | Historical archives, analytics exports |
| **Monitoring** | Datadog + PagerDuty | Metrics, logs, alerts |
| **Infrastructure** | Terraform + K8s | IaC, auto-scaling, multi-region |

---

## 💰 Cost Estimation

| Component | Specification | Monthly Cost |
|-----------|--------------|--------------|
| **Redis Cluster** | 16 shards × r6g.xlarge (32GB) | $4,800 |
| **Kafka** | 3 brokers × m6i.2xlarge | $1,500 |
| **API Servers** | 12 pods × m6i.large | $900 |
| **WebSocket Servers** | 8 pods × m6i.xlarge | $1,200 |
| **Aurora PostgreSQL** | db.r6g.2xlarge × 3 | $2,400 |
| **Elasticsearch** | 3 × r6g.large.search | $600 |
| **CloudFront** | 50TB transfer | $2,000 |
| **Kafka Workers** | 10 pods × m6i.medium | $400 |
| **Monitoring** | Datadog Pro | $1,500 |
| **Misc (S3, networking)** | - | $700 |
| **Total** | - | **~$16,000/month** |

**Cost per 1M daily active users: ~$1.60**

---

## 🔑 Key Design Decisions

| Decision | Choice | Alternatives Considered | Rationale |
|----------|--------|------------------------|-----------|
| **Ranking Engine** | Redis Sorted Sets | PostgreSQL, Custom B-tree | O(log N) ops, in-memory, proven scale |
| **Async Updates** | Kafka | RabbitMQ, SQS | Exactly-once, replay, high throughput |
| **Real-time** | WebSocket + Pub/Sub | Long polling, SSE | Bidirectional, low latency |
| **Sharding** | By leaderboard | By player_id, consistent hash | Natural partition, no cross-shard queries |
| **Caching** | Multi-tier (CDN+L1) | Single cache layer | Hot spots, different TTLs |
| **Primary DB** | Aurora PostgreSQL | DynamoDB, CockroachDB | ACID, familiar SQL, managed |
| **Score Aggregation** | Pre-computed | On-demand | Trade storage for latency |

---

## 🚨 Production Considerations

### Monitoring & Alerting

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           MONITORING DASHBOARD                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Key Metrics:                                                                │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │ API Latency p99 │  │ Redis Ops/sec   │  │ Kafka Lag       │             │
│  │     45ms        │  │    847K         │  │    12K msgs     │             │
│  │  ▓▓▓▓▓░░░░░     │  │  ▓▓▓▓▓▓▓▓░░     │  │  ▓▓░░░░░░░░     │             │
│  │  Target: <100ms │  │  Limit: 1.6M    │  │  Target: <50K   │             │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘             │
│                                                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │ WS Connections  │  │ Cache Hit Rate  │  │ Error Rate      │             │
│  │     1.2M        │  │    87.3%        │  │    0.02%        │             │
│  │  ▓▓▓▓▓▓░░░░     │  │  ▓▓▓▓▓▓▓▓▓░     │  │  ░░░░░░░░░░     │             │
│  │  Limit: 2M      │  │  Target: >80%   │  │  Alert: >0.5%   │             │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘             │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Alert Rules

| Alert | Condition | Severity | Action |
|-------|-----------|----------|--------|
| High API Latency | p99 > 200ms for 5min | P2 | Scale API pods |
| Redis Memory | > 80% usage | P2 | Add shard or evict |
| Kafka Lag | > 100K messages | P1 | Scale consumers |
| WebSocket Disconnects | > 1000/min | P2 | Check WS server health |
| Error Rate | > 0.5% | P1 | Investigate logs |
| Leaderboard Stale | No updates 1min | P1 | Check Kafka pipeline |

### Capacity Planning

| Resource | Current | Peak (2x) | Headroom |
|----------|---------|-----------|----------|
| Redis Memory | 10GB | 20GB | 60GB available |
| Kafka Throughput | 100K/sec | 200K/sec | 500K/sec capacity |
| API Pods | 12 | 24 | Auto-scales to 50 |
| WebSocket Connections | 1.2M | 2.4M | Scales to 4M |
| PostgreSQL IOPS | 5K | 10K | 20K provisioned |

---

## 🔄 Disaster Recovery

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MULTI-REGION FAILOVER                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Primary Region (us-east-1)              Secondary Region (us-west-2)       │
│  ┌─────────────────────────┐             ┌─────────────────────────┐        │
│  │  ┌─────────────────┐    │             │  ┌─────────────────┐    │        │
│  │  │  Redis Cluster  │    │  Async      │  │  Redis Replica  │    │        │
│  │  │    (Primary)    │────┼──Replication─►│    (Standby)    │    │        │
│  │  └─────────────────┘    │             │  └─────────────────┘    │        │
│  │                         │             │                         │        │
│  │  ┌─────────────────┐    │             │  ┌─────────────────┐    │        │
│  │  │ Aurora Primary  │────┼──────────────►│ Aurora Replica  │    │        │
│  │  └─────────────────┘    │             │  └─────────────────┘    │        │
│  │                         │             │                         │        │
│  │  ┌─────────────────┐    │             │  ┌─────────────────┐    │        │
│  │  │  Kafka Cluster  │────┼──MirrorMaker─►│  Kafka Standby  │    │        │
│  │  └─────────────────┘    │             │  └─────────────────┘    │        │
│  └─────────────────────────┘             └─────────────────────────┘        │
│                                                                             │
│  RPO: < 1 minute (async replication)                                        │
│  RTO: < 5 minutes (automated failover)                                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🛡️ Security Considerations

| Concern | Mitigation |
|---------|------------|
| **Score Manipulation** | Server-side validation, anti-cheat, rate limiting |
| **DDoS** | CloudFront WAF, rate limiting, auto-scaling |
| **Data Breach** | Encryption at rest (AES-256), in transit (TLS 1.3) |
| **API Abuse** | JWT auth, per-player rate limits, anomaly detection |
| **Replay Attacks** | Session nonce, timestamp validation, idempotency keys |

---

## 📈 Future Improvements

| Enhancement | Impact | Effort |
|-------------|--------|--------|
| **ML Anti-cheat** | Better fraud detection | High |
| **Geo-distributed Redis** | Lower latency globally | Medium |
| **Personalized Leaderboards** | ML-based skill matching | High |
| **Event Sourcing UI** | Replay any point in time | Medium |
| **GraphQL API** | Flexible queries | Low |

---

## ✅ Summary

This architecture successfully delivers:

1. **Sub-millisecond rankings** via Redis Sorted Sets
2. **100K+ writes/sec** through async Kafka processing
3. **Real-time updates** with WebSocket + Pub/Sub
4. **85%+ cache hit rate** via multi-tier caching
5. **99.95% availability** with multi-region redundancy
6. **Cost-efficient** at ~$1.60 per 1M DAU

The system is ready for production deployment and can scale to support 100M+ players across global regions.

---

[Back to README](../README.md)












