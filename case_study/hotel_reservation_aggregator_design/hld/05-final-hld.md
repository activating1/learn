# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────────────────────┐
  │         200+ Hotel Providers              │
  │  (Booking.com, Expedia, Hotels.com, ...) │
  │  REST APIs, SOAP, Feeds, Webhooks        │
  └──────────────────┬───────────────────────┘
                     │
                     ▼
  ┌────────────────────────────────────────────────────────────────┐
  │                    INGESTION LAYER                               │
  │                                                                  │
  │  ┌──────────────────┐         ┌───────────────────────────┐    │
  │  │  Crawl Scheduler │────────►│  Kafka: crawl-tasks        │    │
  │  │  (ZooKeeper      │         │  Partitioned by provider   │    │
  │  │   coordinated)   │         └──────────────┬────────────┘    │
  │  │                  │                         │                  │
  │  │  Tiered:         │         ┌───────────────┼───────────┐    │
  │  │  Hot:  15 min    │         ▼               ▼           ▼    │
  │  │  Warm: 2 hr      │    ┌─────────┐   ┌─────────┐ ┌────────┐ │
  │  │  Cold: 12 hr     │    │Booking  │   │Expedia  │ │ ...200+│ │
  │  └──────────────────┘    │Adapter  │   │Adapter  │ │Adapters│ │
  │                          └────┬────┘   └────┬────┘ └───┬────┘ │
  │                               │             │          │       │
  │                               └─────────────┼──────────┘       │
  │                                             │                   │
  │                                             ▼                   │
  │                           ┌─────────────────────────────────┐  │
  │                           │  Kafka: raw-listings             │  │
  │                           └──────────────┬──────────────────┘  │
  │                                          │                      │
  └──────────────────────────────────────────┼──────────────────────┘
                                             │
                    ┌────────────────────────┼────────────────────────┐
                    ▼                        ▼                        ▼
  ┌──────────────────────┐  ┌──────────────────────┐  ┌──────────────────────┐
  │  DEDUP & IDENTITY    │  │   PRICE UPDATER      │  │  HOTEL METADATA      │
  │  RESOLUTION          │  │                      │  │  UPDATER             │
  │                      │  │  • Parse prices      │  │                      │
  │  • Geo-blocking      │  │  • Write to Redis    │  │  • Best name/addr   │
  │  • Multi-signal      │  │    (hot prices)      │  │  • Union amenities   │
  │    similarity        │  │  • Update ES index   │  │  • Best photos       │
  │  • Auto-merge /      │  │    (warm prices)     │  │  • Update PostgreSQL │
  │    human review      │  │  • Store in PG       │  │  • Update ES index   │
  │  • Maps listing →    │  │    (price history)   │  │                      │
  │    canonical hotel   │  │  • Check price alerts│  │                      │
  └──────────┬───────────┘  └──────────┬───────────┘  └──────────┬───────────┘
             │                         │                          │
             ▼                         ▼                          ▼
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │                           DATA STORES                                        │
  │                                                                              │
  │  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐                │
  │  │  PostgreSQL     │  │  Redis         │  │ Elasticsearch  │                │
  │  │  (Source of     │  │  (Hot Cache)   │  │ (Search Index) │                │
  │  │   Truth)        │  │                │  │                │                │
  │  │                 │  │ • Hot prices   │  │ • Hotels + geo │                │
  │  │ • Hotels        │  │   (30m TTL)   │  │ • Nested prices│                │
  │  │ • Providers     │  │ • Search cache │  │ • Autocomplete │                │
  │  │ • Listings      │  │   (5m TTL)    │  │ • Fuzzy search │                │
  │  │ • Price history │  │ • Hotel meta   │  │                │                │
  │  │ • Alerts        │  │   (1hr TTL)   │  │ Shards: 5+1   │                │
  │  │ • Users         │  │ • Recently     │  │ Routing: geo   │                │
  │  │                 │  │   viewed       │  │                │                │
  │  └────────────────┘  └────────────────┘  └────────────────┘                │
  │                                                                              │
  └─────────────────────────────────────────────────────────────────────────────┘

                    ┌──────────────────────────────────────┐
                    │            CLIENT LAYER                │
                    └──────────────────┬───────────────────┘
                                       │
                                       ▼
                    ┌──────────────────────────────────────┐
                    │           CloudFront CDN              │
                    │  (Photos, Popular destinations,       │
                    │   Autocomplete, Static assets)        │
                    └──────────────────┬───────────────────┘
                                       │
                                       ▼
                    ┌──────────────────────────────────────┐
                    │          API Gateway                   │
                    │   (Rate Limit, Auth, Routing,          │
                    │    Request dedup cache)                │
                    └──────────────────┬───────────────────┘
                                       │
              ┌────────────────────────┼───────────────────────┐
              ▼                        ▼                       ▼
  ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
  │  Search Service  │    │  Hotel Detail     │    │  Price Alert     │
  │                  │    │  Service          │    │  Service         │
  │  1. ES query     │    │                  │    │                  │
  │  2. Redis MGET   │    │  1. Redis/ES for │    │  • Check prices  │
  │     (fresh price)│    │     metadata     │    │  • Notify user   │
  │  3. Multi-signal │    │  2. Redis for    │    │  • Email/push    │
  │     ranking      │    │     cached prices│    │                  │
  │  4. Assemble     │    │  3. Live fan-out │    │                  │
  │     top results  │    │     to providers │    │                  │
  │                  │    │     (SSE stream) │    │                  │
  └──────────────────┘    └──────────────────┘    └──────────────────┘
              │                        │
              ▼                        ▼
  ┌──────────────────┐    ┌──────────────────┐
  │  Autocomplete    │    │  Redirect &      │
  │  Service         │    │  Click Tracking  │
  │                  │    │                  │
  │  ES completion   │    │  302 redirect    │
  │  suggesters      │    │  + analytics     │
  │  < 30ms          │    │  event logging   │
  └──────────────────┘    └──────────────────┘
```

---

## 2. Request Flows

### 2.1 Hotel Search (Complete Flow)

```
User searches: "Hotels in New York, July 15-18, 2 guests, 4+ stars"

Step 1: Client → CDN (MISS for personalized search)
Step 2: Client → API Gateway
        - Rate limit check: OK
        - Request dedup cache: Check if identical search in last 60s
Step 3: API Gateway → Search Service
Step 4: Search Service → Elasticsearch
        - Geo query: city = "New York"
        - Filters: star_rating >= 4, dates, guest count
        - Nested price filter: price range
        - Returns: 200 candidates with hotel data + ES prices
        - Latency: ~100ms
Step 5: Search Service → Redis (MGET)
        - Fetch fresh prices for all 200 candidates
        - Keys: price:{hotel_id}:2024-07-15:2024-07-18
        - Merge: prefer Redis price if fresher than ES price
        - Latency: ~5ms
Step 6: Search Service → Ranking
        - Multi-signal scoring (price, rating, reviews, freshness, deal quality)
        - Sort by best_match score
        - Select top 20
        - Latency: ~10ms (in-memory)
Step 7: Search Service → Assembly
        - Attach sorted provider prices per hotel
        - Generate deep-links
        - Add freshness labels ("5 min ago")
        - Add price trend badges
Step 8: Response → Client
        - Total latency: ~200ms (P99 < 350ms)

┌────────┐  ┌─────┐  ┌─────────┐  ┌────┐  ┌───────┐  ┌────────┐
│ Client │→│ CDN │→│ Gateway │→│ ES │→│ Redis │→│ Ranker │→ Response
│        │  │     │  │         │  │    │  │       │  │        │
│        │  │MISS │  │ 60s     │  │100ms│ │ 5ms  │  │ 10ms  │
│        │  │     │  │ dedup   │  │    │  │       │  │        │
└────────┘  └─────┘  └─────────┘  └────┘  └───────┘  └────────┘
                                                        Total: ~200ms
```

### 2.2 Hotel Detail with Live Prices

```
User clicks on "New York Marriott Marquis"

Step 1: Client → API Gateway → Hotel Detail Service
Step 2: Hotel Detail Service → Redis (GET hotel:{hotel_id})
        - Hotel metadata cache hit: ~2ms
Step 3: Hotel Detail Service → Redis (HGETALL price:{hotel_id}:{dates})
        - Cached prices returned immediately: ~2ms
Step 4: Simultaneously: Live Price Fan-Out (async)
        - Fan out to all 7 providers for this hotel in parallel
        - Stream results back via SSE as each provider responds
        - Booking.com responds in 200ms → update shown
        - Expedia responds in 500ms → update shown
        - Hotels.com responds in 1.2s → update shown
        - Agoda times out at 3s → show "unavailable"
Step 5: Write-through: each live price → Redis + Kafka → ES update

┌────────┐  ┌─────────────┐  ┌───────┐  ┌──────────────────────────┐
│ Client │→│ Detail Svc  │→│ Redis │→│ Return cached prices      │
│        │  │             │  │ (2ms) │  │ immediately               │
│        │  │             │  └───────┘  └──────────────────────────┘
│        │  │             │
│        │←─│─────────────│← SSE: Booking.com $299 (200ms)
│        │←─│─────────────│← SSE: Expedia $285 (500ms)
│        │←─│─────────────│← SSE: Hotels.com $310 (1.2s)
│        │←─│─────────────│← SSE: Agoda timeout (3s)
└────────┘  └─────────────┘
```

### 2.3 Provider Redirect

```
User clicks "Book on Expedia" → $285

Step 1: Client → GET /api/v1/redirect/prv_expedia_001/htl_marriott_nyc_001
Step 2: Redirect Service:
        - Log click event (Kafka → analytics pipeline)
        - Build deep-link with affiliate parameters
        - Track: user_id, hotel_id, provider_id, price, timestamp
Step 3: 302 Redirect → https://www.expedia.com/hotel/...?aid=12345
Step 4: Revenue: Expedia pays us CPC (cost-per-click) commission
```

---

## 3. Final Performance Metrics

| Metric | V1 (Naive) | Final Architecture | Improvement |
|--------|-----------|-------------------|-------------|
| Search latency (P99) | 2-10 seconds | 350ms | 6-28x faster |
| Autocomplete latency | N/A | 60ms | New capability |
| Hotel detail load | 5+ seconds | 200ms (cached) + 1-3s (live) | Instant + streaming |
| Price freshness (hot) | 17+ hours | 15 minutes | 68x fresher |
| Price freshness (detail) | 17+ hours | Real-time (1-3s) | Real-time |
| Dedup accuracy | ~20% | > 95% | 4.75x |
| DB queries per search | 21 | 2 (ES + Redis) | 10.5x fewer |
| Concurrent search QPS | ~500 | 10,000+ | 20x capacity |
| Cache hit rate | 0% | 95%+ | New capability |
| Provider API efficiency | Crawl everything | Tiered priority | 90% cost reduction |

---

## 4. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **Search Engine** | Elasticsearch (3-node cluster) | Geo-spatial queries, nested objects, fuzzy matching, autocomplete suggesters |
| **Hot Cache** | Redis Cluster (3 masters + 3 replicas) | Sub-millisecond reads, hash structures for multi-provider prices, TTL-based expiry |
| **Primary DB** | PostgreSQL (RDS Multi-AZ) | ACID for hotel metadata, provider mappings, user data, price history |
| **Message Queue** | Apache Kafka (5 brokers) | Decouple ingestion from processing, provider-partitioned crawl tasks, price update events |
| **CDN** | CloudFront | Global static asset delivery, popular search caching, photo delivery |
| **Crawl Coordination** | ZooKeeper + Kafka | Distributed scheduling, rate limit enforcement per provider |
| **Provider Adapters** | Python (aiohttp) | Async HTTP for parallel provider fan-out, adapter pattern for diverse APIs |
| **API Servers** | Node.js / Python FastAPI | High-concurrency request handling, async SSE for live prices |
| **Dedup/ML** | Python (rapidfuzz, scikit-learn) | Fuzzy string matching, ML-based identity resolution |
| **Monitoring** | Prometheus + Grafana | Provider health, price freshness SLOs, crawl lag, cache hit rates |
| **Orchestration** | Kubernetes (EKS) | Auto-scale crawlers during peak travel season, rolling deploys |

---

## 5. Key Design Decisions Summary

| Decision | Options Considered | Chosen | Why |
|----------|-------------------|--------|-----|
| Search engine | PostgreSQL full-text, Elasticsearch, Solr | Elasticsearch | Best geo_point + nested support, fuzzy matching, completion suggesters |
| Price storage | All in PostgreSQL, All in Redis, Tiered | Tiered (Redis + ES + PG) | Balance freshness (Redis), searchability (ES), and history (PG) |
| Dedup strategy | Exact match, Fuzzy only, ML-based, Multi-signal | Multi-signal + ML | Best precision-recall balance; geo-blocking makes it fast |
| Provider integration | Sync polling, Async crawlers, Webhooks only | Async crawlers + Webhooks | Most providers don't support webhooks; crawlers as default, webhooks when available |
| Live prices | Pre-fetch all combos, On-demand only, Hybrid | Hybrid (tiered + on-demand) | Can't pre-fetch all date combos; cached for search, live for detail |
| Ranking | Price-only, ML model, Multi-signal weighted | Multi-signal weighted | Simpler than ML, transparent, tunable; can add ML later |
| Results assembly | N+1 queries, Single denormalized query | ES + Redis batch | ES returns hotels with prices, Redis enriches in one MGET — 2 calls total |
| Cache invalidation | TTL-only, Event-driven, Write-through | Write-through + TTL | Fresh data on writes (live fetch), TTL as safety net for staleness |

---

## 6. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Why |
|--------|----------------|-----|
| Search P99 latency | > 500ms for 5 min | SLO breach, user experience degradation |
| Price freshness (hot tier) | > 30 min stale | Stale prices → bad redirects → lost trust |
| Provider crawl success rate | < 90% per provider | Provider may have changed API or blocked us |
| Dedup false merge rate | > 2% | Wrong hotel = showing wrong prices |
| ES cluster health | Yellow/Red | Search availability risk |
| Redis memory usage | > 80% | Risk of OOM, eviction of hot prices |
| Kafka consumer lag | > 10K messages | Price updates falling behind |
| Cache hit rate | < 85% | DB overloaded, investigate cache misses |

### Capacity Planning

```
┌──────────────────────────────────────────────────────────────────┐
│                    CAPACITY PLANNING                               │
├──────────────────────────────────────────────────────────────────┤
│                                                                    │
│  Elasticsearch:                                                   │
│  • Index size: ~30 GB (1M hotels + pricing)                      │
│  • 5 primary shards + 1 replica = 3 data nodes                  │
│  • 10K search QPS → ~3.3K per shard (well within limits)        │
│  • Auto-scale replicas during peak season                        │
│                                                                    │
│  Redis:                                                           │
│  • Hot prices: ~1GB (top 100K hotels × 10 date ranges × 200B)  │
│  • Search cache: ~2GB (cached search results)                    │
│  • Hotel metadata: ~500MB                                        │
│  • Total: ~5 GB → 3 masters × 16 GB RAM (comfortable headroom) │
│                                                                    │
│  PostgreSQL:                                                      │
│  • Hotels + listings + prices: ~350 GB                           │
│  • Read replicas: 2 (for analytics, price history queries)       │
│  • QPS to PG: < 500 (cache shields from user traffic)           │
│                                                                    │
│  Kafka:                                                           │
│  • Topics: crawl-tasks (64 partitions), raw-listings (32),       │
│            price-updates (32), click-events (16)                 │
│  • Retention: 7 days                                              │
│  • Throughput: ~25K messages/sec peak                            │
│                                                                    │
│  Crawlers:                                                        │
│  • 200+ provider adapters, 2-5 worker pods per provider          │
│  • Auto-scale based on crawl backlog                             │
│  • Peak: ~500 pods during holiday season                         │
│                                                                    │
└──────────────────────────────────────────────────────────────────┘
```

### Disaster Recovery

| Component | Recovery Strategy | RPO | RTO |
|-----------|------------------|-----|-----|
| PostgreSQL | Multi-AZ RDS, daily snapshots | 0 (sync replication) | < 5 min (auto failover) |
| Redis | Redis Cluster with replicas, AOF persistence | < 1 min | < 2 min |
| Elasticsearch | Snapshot to S3 every 6 hours, replicas | 0 (replicas), 6h (full rebuild) | < 5 min (replica promotion) |
| Kafka | 3x replication, multi-AZ brokers | 0 | < 5 min |

### Handling Peak Travel Season

```
Normal traffic:  10K QPS search
Holiday spike:   30-50K QPS search (3-5x)

Strategy:
1. CDN absorbs popular destination searches (NYC, Paris, London)
2. API Gateway request dedup cache (identical searches within 60s)
3. Redis cache absorbs 95%+ of remaining traffic
4. Auto-scale ES read replicas (3 → 6 during peak)
5. Auto-scale API pods (10 → 30)
6. Crawlers focus on hot tier only during spike (reduce cold crawling)
7. Circuit breaker on slow providers (don't let 1 slow provider degrade all)
```

---

## 7. Data Flow Summary

```
┌────────────────────────────────────────────────────────────────────────────┐
│                         END-TO-END DATA FLOW                                │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  WRITE PATH (Ingestion):                                                   │
│                                                                             │
│  Provider API → Crawler Adapter → Kafka (raw-listings)                     │
│                                      │                                      │
│                           ┌──────────┼──────────┐                          │
│                           ▼          ▼          ▼                          │
│                      Dedup Svc   Price Upd   Metadata Upd                  │
│                           │          │          │                          │
│                           ▼          ▼          ▼                          │
│                    PostgreSQL    Redis + ES   PostgreSQL + ES               │
│                   (mappings)   (hot prices)  (hotel data)                  │
│                                                                             │
│  READ PATH (Search):                                                       │
│                                                                             │
│  Client → CDN → API Gateway → Search Service                              │
│                                    │                                        │
│                           ┌────────┴────────┐                              │
│                           ▼                 ▼                              │
│                     Elasticsearch        Redis                             │
│                     (200 candidates)   (fresh prices)                      │
│                           │                 │                              │
│                           └────────┬────────┘                              │
│                                    ▼                                        │
│                              Ranker + Assembler → Response                 │
│                                                                             │
│  READ PATH (Hotel Detail):                                                 │
│                                                                             │
│  Client → API Gateway → Detail Service                                     │
│                              │                                              │
│                    ┌─────────┴─────────┐                                   │
│                    ▼                   ▼                                   │
│               Redis (cached)    Live Fan-Out (async)                       │
│               (instant response)    │                                      │
│                                     ├─→ Provider 1 (200ms) → SSE          │
│                                     ├─→ Provider 2 (500ms) → SSE          │
│                                     ├─→ Provider 3 (1.2s)  → SSE          │
│                                     └─→ Provider 4 (timeout)→ SSE         │
│                                                                             │
│  REVENUE PATH (Redirect):                                                  │
│                                                                             │
│  User clicks "Book" → Redirect Service → 302 to Provider                  │
│                             │                                               │
│                             └→ Kafka (click-events) → Analytics            │
│                                                        → Revenue tracking  │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

**Back to** → [📖 README](../README.md)
