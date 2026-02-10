# 🏆 Final High-Level Design

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README](../README.md)

---

## 1. Complete Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                              TWITTER-LIKE SYSTEM - FINAL ARCHITECTURE                                │
└─────────────────────────────────────────────────────────────────────────────────────────────────────┘

                                           ┌─────────────────┐
                                           │     Clients     │
                                           │ (Web, iOS, Android) │
                                           └────────┬────────┘
                                                    │
                                                    │ HTTPS
                                                    ▼
                                    ┌───────────────────────────────┐
                                    │         CloudFlare CDN        │
                                    │  • DDoS protection            │
                                    │  • Static assets caching      │
                                    │  • Edge SSL termination       │
                                    └───────────────┬───────────────┘
                                                    │
                         ┌──────────────────────────┼──────────────────────────┐
                         │                          │                          │
                         ▼                          ▼                          ▼
              ┌─────────────────┐       ┌─────────────────┐       ┌─────────────────┐
              │   API Gateway   │       │   API Gateway   │       │   API Gateway   │
              │   (Region US)   │       │  (Region EU)    │       │  (Region APAC)  │
              └────────┬────────┘       └────────┬────────┘       └────────┬────────┘
                       │                         │                         │
                       │  ┌──────────────────────┴──────────────────────┐  │
                       │  │                                              │  │
                       │  │           Service Mesh (Istio)              │  │
                       │  │     • mTLS • Rate Limiting • Tracing        │  │
                       │  │                                              │  │
                       │  └──────────────────────┬──────────────────────┘  │
                       │                         │                         │
                       └─────────────────────────┼─────────────────────────┘
                                                 │
     ┌───────────────────────────────────────────┼───────────────────────────────────────────┐
     │                                           │                                           │
     │                              MICROSERVICES LAYER                                      │
     │                                           │                                           │
     │    ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
     │    │              │  │              │  │              │  │              │           │
     │    │   Tweet      │  │   Timeline   │  │   User       │  │   Social     │           │
     │    │   Service    │  │   Service    │  │   Service    │  │   Graph Svc  │           │
     │    │              │  │              │  │              │  │              │           │
     │    └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘           │
     │           │                 │                 │                 │                   │
     │    ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
     │    │              │  │              │  │              │  │              │           │
     │    │   Search     │  │   Media      │  │   Notif      │  │   Analytics  │           │
     │    │   Service    │  │   Service    │  │   Service    │  │   Service    │           │
     │    │              │  │              │  │              │  │              │           │
     │    └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘           │
     │           │                 │                 │                 │                   │
     └───────────┼─────────────────┼─────────────────┼─────────────────┼───────────────────┘
                 │                 │                 │                 │
                 └─────────────────┼─────────────────┼─────────────────┘
                                   │                 │
                                   ▼                 ▼
     ┌─────────────────────────────────────────────────────────────────────────────────────┐
     │                              MESSAGE QUEUE (KAFKA)                                   │
     │                                                                                      │
     │   ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐   │
     │   │   tweets   │  │  follows   │  │   likes    │  │   notifs   │  │   search   │   │
     │   │   topic    │  │   topic    │  │   topic    │  │   topic    │  │   topic    │   │
     │   └──────┬─────┘  └──────┬─────┘  └──────┬─────┘  └──────┬─────┘  └──────┬─────┘   │
     │          │               │               │               │               │          │
     └──────────┼───────────────┼───────────────┼───────────────┼───────────────┼──────────┘
                │               │               │               │               │
                ▼               ▼               ▼               ▼               ▼
     ┌─────────────────────────────────────────────────────────────────────────────────────┐
     │                              WORKER LAYER (ASYNC)                                    │
     │                                                                                      │
     │   ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐   │
     │   │  Fan-out   │  │  Graph     │  │  Counter   │  │   Push     │  │  Search    │   │
     │   │  Workers   │  │  Workers   │  │  Workers   │  │  Workers   │  │  Indexer   │   │
     │   └──────┬─────┘  └──────┬─────┘  └──────┬─────┘  └──────┬─────┘  └──────┬─────┘   │
     │          │               │               │               │               │          │
     └──────────┼───────────────┼───────────────┼───────────────┼───────────────┼──────────┘
                │               │               │               │               │
                ▼               ▼               ▼               ▼               ▼
     ┌─────────────────────────────────────────────────────────────────────────────────────┐
     │                              DATA LAYER                                              │
     │                                                                                      │
     │   ┌────────────────────┐    ┌────────────────────┐    ┌────────────────────┐        │
     │   │   REDIS CLUSTER    │    │   MYSQL CLUSTER    │    │   ELASTICSEARCH    │        │
     │   │                    │    │   (Vitess)         │    │                    │        │
     │   │ • Timeline cache   │    │                    │    │ • Tweet search     │        │
     │   │ • Tweet cache      │    │ • Tweets (sharded) │    │ • User search      │        │
     │   │ • User cache       │    │ • Users (sharded)  │    │ • Trending calc    │        │
     │   │ • Social graph     │    │ • Follows          │    │                    │        │
     │   │ • Rate limiting    │    │ • Likes            │    │                    │        │
     │   │ • Sessions         │    │                    │    │                    │        │
     │   └────────────────────┘    └────────────────────┘    └────────────────────┘        │
     │                                                                                      │
     │   ┌────────────────────┐    ┌────────────────────┐    ┌────────────────────┐        │
     │   │       NEO4J        │    │         S3         │    │      CLICKHOUSE    │        │
     │   │                    │    │                    │    │                    │        │
     │   │ • Friend-of-friend │    │ • Media storage    │    │ • Analytics        │        │
     │   │ • Who to follow    │    │ • Backups          │    │ • Metrics          │        │
     │   │ • Graph analytics  │    │ • Cold storage     │    │ • Dashboards       │        │
     │   └────────────────────┘    └────────────────────┘    └────────────────────┘        │
     │                                                                                      │
     └─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Request Flows

### 2.1 Post Tweet (Write Path)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              POST TWEET - OPTIMIZED FLOW                                 │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  Client          Gateway        Tweet Svc       MySQL        Kafka        Workers      Redis
    │                │               │              │            │             │           │
    │ POST /tweets   │               │              │            │             │           │
    ├───────────────►│               │              │            │             │           │
    │                │               │              │            │             │           │
    │                │ Validate JWT  │              │            │             │           │
    │                │ Rate limit    │              │            │             │           │
    │                ├──────────────►│              │            │             │           │
    │                │               │              │            │             │           │
    │                │               │ Generate     │            │             │           │
    │                │               │ Snowflake ID │            │             │           │
    │                │               │              │            │             │           │
    │                │               │ INSERT tweet │            │             │           │
    │                │               ├─────────────►│            │             │           │
    │                │               │◄─────────────┤            │             │           │
    │                │               │              │            │             │           │
    │                │               │ Publish      │            │             │           │
    │                │               │ tweet.created│            │             │           │
    │                │               ├──────────────────────────►│             │           │
    │                │               │              │            │             │           │
    │                │ 201 Created   │              │            │             │           │
    │◄───────────────┼───────────────┤              │            │             │           │
    │                │               │              │            │             │           │
    │                │               │              │            │ Consume     │           │
    │                │               │              │            ├────────────►│           │
    │                │               │              │            │             │           │
    │                │               │              │            │ Is celebrity?           │
    │                │               │              │            │ (>10K followers)        │
    │                │               │              │            │             │           │
    │                │               │              │            │  NO: Fan-out            │
    │                │               │              │            │  to all                 │
    │                │               │              │            │  followers   │           │
    │                │               │              │            │             │           │
    │                │               │              │            │  For each follower:     │
    │                │               │              │            │  ZADD timeline:X        │
    │                │               │              │            │             ├──────────►│
    │                │               │              │            │             │           │
    │                │               │              │            │ YES: Skip   │           │
    │                │               │              │            │ (pulled on read)        │
    │                │               │              │            │             │           │

    Latency: 150ms (user sees response)
    Fan-out: Async, completes in 1-5 seconds for normal users
```

### 2.2 Get Home Timeline (Read Path)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                           GET HOME TIMELINE - OPTIMIZED FLOW                             │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  Client          Gateway       Timeline Svc      Redis           MySQL         Celebrity
    │                │               │               │               │            Cache
    │ GET /timeline  │               │               │               │              │
    ├───────────────►│               │               │               │              │
    │                │               │               │               │              │
    │                │ Validate JWT  │               │               │              │
    │                ├──────────────►│               │               │              │
    │                │               │               │               │              │
    │                │               │ ZREVRANGE     │               │              │
    │                │               │ timeline:user │               │              │
    │                │               │ 0 199         │               │              │
    │                │               ├──────────────►│               │              │
    │                │               │◄──────────────┤               │              │
    │                │               │ [tweet_ids]   │               │              │
    │                │               │               │               │              │
    │                │               │ Get celebrity │               │              │
    │                │               │ followees     │               │              │
    │                │               ├───────────────────────────────────────────►│
    │                │               │◄───────────────────────────────────────────┤
    │                │               │ [celeb_ids]   │               │              │
    │                │               │               │               │              │
    │                │               │ For each celeb:               │              │
    │                │               │ GET recent    │               │              │
    │                │               │ tweets        │               │              │
    │                │               ├───────────────────────────────────────────►│
    │                │               │◄───────────────────────────────────────────┤
    │                │               │ [celeb_tweets]│               │              │
    │                │               │               │               │              │
    │                │               │ Merge & sort  │               │              │
    │                │               │ all tweet IDs │               │              │
    │                │               │               │               │              │
    │                │               │ MGET          │               │              │
    │                │               │ tweet:id1,id2 │               │              │
    │                │               ├──────────────►│               │              │
    │                │               │◄──────────────┤               │              │
    │                │               │ [tweet objects]               │              │
    │                │               │               │               │              │
    │                │               │ Cache misses? │               │              │
    │                │               │ (if any)      │               │              │
    │                │               ├───────────────────────────────►│              │
    │                │               │◄───────────────────────────────┤              │
    │                │               │               │               │              │
    │                │ 200 OK        │               │               │              │
    │◄───────────────┼───────────────┤               │               │              │
    │                │               │               │               │              │

    Latency: 15ms P50, 80ms P99
    Cache hit rate: 99%+
```

### 2.3 Follow User Flow

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              FOLLOW USER - OPTIMIZED FLOW                                │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  Client          Gateway       Social Svc        MySQL          Redis          Kafka
    │                │               │               │              │              │
    │ POST /follow   │               │               │              │              │
    ├───────────────►│               │               │              │              │
    │                │               │               │              │              │
    │                │ Validate JWT  │               │              │              │
    │                ├──────────────►│               │              │              │
    │                │               │               │              │              │
    │                │               │ Check not     │              │              │
    │                │               │ already       │              │              │
    │                │               │ following     │              │              │
    │                │               │ SISMEMBER     │              │              │
    │                │               ├──────────────────────────────►│              │
    │                │               │◄──────────────────────────────┤              │
    │                │               │               │              │              │
    │                │               │ INSERT follow │              │              │
    │                │               ├──────────────►│              │              │
    │                │               │◄──────────────┤              │              │
    │                │               │               │              │              │
    │                │               │ SADD          │              │              │
    │                │               │ following:me  │              │              │
    │                │               │ SADD          │              │              │
    │                │               │ followers:them│              │              │
    │                │               ├──────────────────────────────►│              │
    │                │               │◄──────────────────────────────┤              │
    │                │               │               │              │              │
    │                │               │ Publish       │              │              │
    │                │               │ follow.created│              │              │
    │                │               ├─────────────────────────────────────────────►│
    │                │               │               │              │              │
    │                │ 200 OK        │               │              │              │
    │◄───────────────┼───────────────┤               │              │              │
    │                │               │               │              │              │

    Latency: 100ms P99
    
    Async workers triggered by Kafka:
    • Notification worker: Send "X followed you" notification
    • Timeline worker: Backfill recent tweets from followed user
    • Analytics worker: Update follow metrics
```

---

## 3. Technology Stack

| Layer | Technology | Why This Choice |
|-------|------------|-----------------|
| **CDN** | CloudFlare | DDoS protection, global edge, reasonable cost |
| **API Gateway** | Kong / AWS API Gateway | Rate limiting, auth, routing |
| **Service Mesh** | Istio | mTLS, observability, traffic control |
| **Services** | Go / Java | Performance, type safety, mature ecosystem |
| **Message Queue** | Kafka | High throughput, durability, exactly-once semantics |
| **Cache** | Redis Cluster | Speed, data structures (sorted sets), clustering |
| **Primary DB** | MySQL (Vitess) | Battle-tested, Vitess for sharding |
| **Search** | Elasticsearch | Full-text search, aggregations, real-time indexing |
| **Graph DB** | Neo4j | Friend-of-friend queries, recommendations |
| **Object Storage** | S3 | Infinite scale, 11 nines durability |
| **Analytics DB** | ClickHouse | Columnar, fast aggregations |
| **Monitoring** | Prometheus + Grafana | Industry standard, great dashboards |
| **Tracing** | Jaeger | Distributed tracing for debugging |
| **Logging** | ELK Stack | Log aggregation and search |

---

## 4. Service Responsibilities

| Service | Responsibilities | SLA |
|---------|------------------|-----|
| **Tweet Service** | Create, read, delete tweets; validate content | P99 < 200ms |
| **Timeline Service** | Home timeline, user timeline; merge celebrity tweets | P99 < 100ms |
| **User Service** | Profile CRUD, authentication, account settings | P99 < 150ms |
| **Social Graph Service** | Follow/unfollow, follower lists, blocking | P99 < 100ms |
| **Search Service** | Tweet search, user search, trending topics | P99 < 300ms |
| **Media Service** | Upload, processing, URL generation | P99 < 2s |
| **Notification Service** | Push notifications, in-app notifications | Best effort |
| **Analytics Service** | View counts, engagement metrics | Eventually consistent |

---

## 5. Data Flow Summary

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              DATA FLOW SUMMARY                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   WRITE PATH                              READ PATH                                      │
│   ──────────                              ─────────                                      │
│                                                                                          │
│   ┌─────────┐                             ┌─────────┐                                   │
│   │  Tweet  │                             │ Timeline│                                   │
│   │  Posted │                             │ Request │                                   │
│   └────┬────┘                             └────┬────┘                                   │
│        │                                       │                                         │
│        ▼                                       ▼                                         │
│   ┌─────────┐                             ┌─────────┐                                   │
│   │  MySQL  │───────────────┐             │  Redis  │──── 99% cache hit                 │
│   │ (SoT)   │               │             │ (Cache) │                                   │
│   └────┬────┘               │             └────┬────┘                                   │
│        │                    │                  │                                         │
│        ▼                    │                  │ 1% cache miss                          │
│   ┌─────────┐               │                  ▼                                         │
│   │  Kafka  │               │             ┌─────────┐                                   │
│   │ (Event) │               │             │  MySQL  │                                   │
│   └────┬────┘               │             │ (Read)  │                                   │
│        │                    │             └─────────┘                                   │
│        ▼                    │                                                            │
│   ┌─────────┐               │                                                            │
│   │ Workers │               ▼                                                            │
│   │ (Async) │         ┌─────────┐                                                       │
│   └────┬────┘         │  Elastic│                                                       │
│        │              │ (Search)│                                                       │
│        ▼              └─────────┘                                                       │
│   ┌─────────┐                                                                            │
│   │  Redis  │                                                                            │
│   │(Fanout) │                                                                            │
│   └─────────┘                                                                            │
│                                                                                          │
│   Latency: 150ms                          Latency: 15ms (P50)                           │
│   (synchronous)                           (cache hit)                                    │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Capacity Planning

### Compute Resources

| Service | Instance Type | Count | Auto-scaling |
|---------|--------------|-------|--------------|
| API Gateway | c6g.xlarge | 20 | 10-50 based on CPU |
| Tweet Service | c6g.2xlarge | 30 | 20-100 based on RPS |
| Timeline Service | r6g.2xlarge | 50 | 30-150 based on RPS |
| User Service | c6g.xlarge | 20 | 10-40 based on RPS |
| Social Graph Service | c6g.xlarge | 15 | 10-30 based on RPS |
| Search Service | r6g.2xlarge | 20 | 15-50 based on RPS |
| Fan-out Workers | c6g.xlarge | 100 | 50-500 based on queue depth |

### Storage Resources

| Storage | Type | Size | Replication |
|---------|------|------|-------------|
| MySQL (tweets) | r6g.4xlarge | 16 shards × 2 TB | 1 primary + 2 replicas |
| MySQL (users) | r6g.2xlarge | 4 shards × 500 GB | 1 primary + 2 replicas |
| Redis Cluster | r6g.2xlarge | 30 nodes × 64 GB | 3-way replication |
| Elasticsearch | r6g.2xlarge | 20 nodes × 1 TB | 2 replicas |
| S3 (media) | Standard | 5 PB | 11 nines durability |

### Network Bandwidth

| Component | Ingress | Egress |
|-----------|---------|--------|
| API Gateway | 10 Gbps | 50 Gbps |
| CDN Origin | 5 Gbps | 500 Gbps (CDN served) |
| Database | 20 Gbps | 20 Gbps |
| Kafka | 10 Gbps | 50 Gbps |

---

## 7. Final Performance Metrics

| Metric | Target | Achieved | Notes |
|--------|--------|----------|-------|
| **Timeline P50** | 30ms | 15ms | 2x better than target |
| **Timeline P99** | 100ms | 80ms | Includes celebrity merge |
| **Post Tweet P99** | 200ms | 150ms | Synchronous path only |
| **Follow User P99** | 150ms | 100ms | Cache + DB write |
| **Search P99** | 300ms | 250ms | Elasticsearch optimized |
| **Media Upload** | 2s | 1.5s | Direct to S3 |
| **Availability** | 99.99% | 99.99% | Multi-region active-active |
| **Concurrent Users** | 1M | 2M | 2x headroom |
| **Tweets/second (peak)** | 150K | 200K | Event-ready |

---

## 8. Key Design Decisions Summary

| Decision | Choice | Alternatives Considered | Why This Choice |
|----------|--------|------------------------|-----------------|
| Timeline Strategy | Hybrid Fan-out | Pure push, Pure pull | Handles celebrities, fast reads |
| Timeline Storage | Redis Sorted Sets | Cassandra, DynamoDB | O(log n) operations, simple |
| Sharding Strategy | Vitess (MySQL) | CockroachDB, Spanner | Proven, cost-effective, control |
| Message Queue | Kafka | RabbitMQ, SQS | Throughput, replay, ordering |
| Search Engine | Elasticsearch | Solr, Algolia | Real-time, aggregations, scale |
| Media Storage | S3 + CDN | GCS, Cloudinary | Cost, durability, ecosystem |
| ID Generation | Snowflake | UUID, Auto-increment | Sortable, no coordination |
| Graph Storage | Hybrid (Neo4j + Redis) | Pure Neo4j, Pure Redis | Best of both worlds |

---

## 9. Production Considerations

### Monitoring & Alerting

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          MONITORING STACK                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Metrics (Prometheus)                    Alerts (PagerDuty)                 │
│  ────────────────────                    ─────────────────                  │
│  • Request rate (RPS)                    • P99 latency > 500ms              │
│  • Error rate (5xx)                      • Error rate > 1%                  │
│  • Latency percentiles                   • Cache hit rate < 95%             │
│  • Cache hit/miss ratio                  • Kafka lag > 100K                 │
│  • Queue depth                           • DB replication lag > 5s          │
│  • CPU/Memory/Disk                       • Disk usage > 80%                 │
│                                                                              │
│  Tracing (Jaeger)                        Logging (ELK)                      │
│  ───────────────                         ─────────────                      │
│  • Request tracing across services       • Structured JSON logs            │
│  • Latency breakdown                     • Log correlation IDs             │
│  • Error propagation                     • 7-day retention (hot)           │
│  • Dependency mapping                    • 90-day retention (cold)         │
│                                                                              │
│  Dashboards (Grafana)                                                        │
│  ────────────────────                                                       │
│  • Real-time system health                                                  │
│  • Business metrics (DAU, tweets/day)                                       │
│  • SLO tracking                                                              │
│  • Capacity planning                                                         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Disaster Recovery

| Scenario | RTO | RPO | Strategy |
|----------|-----|-----|----------|
| Single node failure | 0 | 0 | Auto-failover, replicas |
| AZ failure | 5 min | 0 | Multi-AZ deployment |
| Region failure | 15 min | < 1 min | Active-active multi-region |
| Data corruption | 1 hour | 1 hour | Point-in-time recovery from backups |

### Security Measures

| Layer | Protection |
|-------|------------|
| Edge | DDoS protection (CloudFlare), WAF rules |
| Network | VPC isolation, private subnets, NACLs |
| Transport | TLS 1.3 everywhere, mTLS between services |
| Application | JWT auth, rate limiting, input validation |
| Data | Encryption at rest (AES-256), field-level encryption for PII |
| Access | IAM roles, principle of least privilege |

---

## 10. Cost Estimation (Monthly)

| Category | Service | Cost |
|----------|---------|------|
| **Compute** | EC2 instances | $150,000 |
| **Database** | MySQL RDS, Redis | $80,000 |
| **Storage** | S3, EBS | $100,000 |
| **CDN** | CloudFlare Enterprise | $30,000 |
| **Network** | Data transfer | $50,000 |
| **Search** | Elasticsearch | $40,000 |
| **Kafka** | MSK | $20,000 |
| **Monitoring** | Datadog/Prometheus | $10,000 |
| **Misc** | Backups, DR | $20,000 |
| **Total** | | **~$500,000/month** |

Cost per DAU: $500,000 / 200M = **$0.0025/user/month**

---

## 11. Evolution & Future Considerations

| Phase | Timeline | Focus |
|-------|----------|-------|
| **Current** | Now | Core functionality, scale to 200M DAU |
| **Phase 2** | 6 months | ML-based timeline ranking, better recommendations |
| **Phase 3** | 12 months | Real-time features (Spaces), live streaming |
| **Phase 4** | 18 months | Global expansion, more edge locations |
| **Phase 5** | 24 months | Advanced analytics, creator monetization |

---

## Summary

This architecture successfully addresses all the problems identified in V1:

| V1 Problem | Solution | Result |
|------------|----------|--------|
| Slow timeline (800ms+) | Hybrid fan-out + Redis cache | 15ms P50 |
| No caching | Multi-layer caching | 99%+ cache hit |
| Celebrity problem | Hybrid fan-out | Handles 100M followers |
| Single DB bottleneck | Sharded MySQL (Vitess) | 10x write capacity |
| Monolithic services | Microservices | Independent scaling |
| No async processing | Kafka + Workers | Non-blocking writes |
| Poor search | Elasticsearch | Full-text, trending |
| No media optimization | S3 + CDN | Global <50ms |

The system is now ready for production at Twitter-scale: 200M DAU, 500M tweets/day, 10B timeline reads/day.

---

**[← Back to README](../README.md)**












