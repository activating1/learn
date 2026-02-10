# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────┐
  │    50K+ News Sources     │
  │   (RSS, APIs, Scrapers)  │
  └────────────┬─────────────┘
               │
               ▼
  ┌──────────────────────────┐        ┌──────────────────────┐
  │   Crawl Scheduler        │───────►│    Kafka: crawl-tasks │
  │   (ZooKeeper coordinated)│        └──────────┬───────────┘
  └──────────────────────────┘                   │
                                    ┌────────────┼────────────┐
                                    ▼            ▼            ▼
                              ┌──────────┐ ┌──────────┐ ┌──────────┐
                              │Crawler W1│ │Crawler W2│ │ ... W100 │
                              └────┬─────┘ └────┬─────┘ └────┬─────┘
                                   │            │            │
                                   └────────────┼────────────┘
                                                │
                                                ▼
                              ┌──────────────────────────────┐
                              │  Kafka: raw-articles          │
                              └──────────────┬───────────────┘
                                             │
                    ┌────────────────────────┼────────────────────────┐
                    ▼                        ▼                        ▼
           ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
           │   SimHash    │         │   NLP        │         │   Content    │
           │   Dedup      │         │   Embedding  │         │   Store     │
           │   Service    │         │   + Cluster  │         │   (DB + S3) │
           └──────┬───────┘         └──────┬───────┘         └──────────────┘
                  │                        │
                  └────────────┬───────────┘
                               │
                               ▼
                  ┌──────────────────────────┐
                  │  Kafka: cluster-updates   │
                  └──────────────┬────────────┘
                                │
               ┌────────────────┼────────────────┐
               ▼                ▼                ▼
      ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
      │ Cache Updater│  │  Trending    │  │  ES Indexer  │
      │ (Redis)      │  │  Computer   │  │              │
      └──────────────┘  └──────────────┘  └──────────────┘

              ┌──────────────────────────────────────┐
              │            CLIENT LAYER                │
              └──────────────────┬───────────────────┘
                                │
                                ▼
              ┌──────────────────────────────────────┐
              │           CloudFront CDN              │
              │  (Trending, Category feeds, Images)   │
              └──────────────────┬───────────────────┘
                                │
                                ▼
              ┌──────────────────────────────────────┐
              │          API Gateway                   │
              │   (Rate Limit, Auth, Routing)          │
              └──────────────────┬───────────────────┘
                                │
           ┌────────────────────┼────────────────────┐
           ▼                    ▼                    ▼
  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
  │  Feed Service│    │ Search Svc   │    │ Trending Svc │
  │              │    │              │    │              │
  │ Personalized │    │ Elasticsearch│    │ Pre-computed │
  │ ranking      │    │ queries      │    │ from Redis   │
  └──────┬───────┘    └──────┬───────┘    └──────┬───────┘
         │                   │                   │
         ▼                   ▼                   ▼
  ┌──────────────────────────────────────────────────────┐
  │                  Redis Cluster                         │
  │  • Feed cache    • Cluster cache   • Trending cache   │
  │  • Article cache • User preferences                   │
  └──────────────────────────┬───────────────────────────┘
                             │
                             ▼
  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
  │ PostgreSQL   │    │ Elasticsearch│    │ Vector DB    │
  │ (Primary +   │    │ Cluster      │    │ (Milvus)     │
  │  Replicas)   │    │              │    │              │
  └──────────────┘    └──────────────┘    └──────────────┘
```

---

## 2. Request Flow: Get Personalized Feed (Optimized)

```
┌────────┐  ┌─────┐  ┌─────────┐  ┌──────┐  ┌───────┐  ┌──────┐  ┌────┐
│ Client │  │ CDN │  │ API GW  │  │ Feed │  │ Redis │  │  ML  │  │ DB │
└───┬────┘  └──┬──┘  └───┬─────┘  │ Svc  │  └───┬───┘  │ Rank │  └─┬──┘
    │          │          │        └──┬───┘      │      └──┬───┘    │
    │ GET /feed│          │           │          │         │        │
    │─────────►│          │           │          │         │        │
    │          │ Miss     │           │          │         │        │
    │          │─────────►│           │          │         │        │
    │          │          │──────────►│          │         │        │
    │          │          │           │          │         │        │
    │          │          │           │ Get user interests  │        │
    │          │          │           │─────────►│         │        │ 2ms
    │          │          │           │◄─────────│         │        │
    │          │          │           │          │         │        │
    │          │          │           │ Get candidate clusters       │
    │          │          │           │─────────►│         │        │ 5ms
    │          │          │           │◄─────────│         │        │
    │          │          │           │          │         │        │
    │          │          │           │ ML Ranking         │        │
    │          │          │           │───────────────────►│        │ 15ms
    │          │          │           │◄───────────────────│        │
    │          │          │           │          │         │        │
    │◄─────────│◄─────────│◄──────────│ 200 OK   │         │        │
    │          │          │           │          │         │        │

    Total latency: ~50ms (Redis hit) to 120ms (personalized)
```

---

## 3. Final Performance Metrics

| Metric | V1 (Naive) | Final (Optimized) | Improvement |
|--------|-----------|-------------------|-------------|
| Content freshness | 30+ min | < 3 min | 10x |
| Feed latency (P99) | 2-5s | 120ms | 20-40x |
| Search latency (P99) | 10s+ | 50ms | 200x |
| Trending computation | Per-request | Pre-computed (60s refresh) | Eliminated |
| Dedup accuracy | ~20% | > 95% | ~5x |
| DB QPS | 50K+ (overloaded) | ~5K (90% cached) | 10x reduction |
| Crawl throughput | 0.5 sources/sec | 50 sources/sec | 100x |

---

## 4. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **API Gateway** | Kong / AWS API Gateway | Rate limiting, auth, routing |
| **API Services** | Go / Java | High throughput, low latency |
| **Crawler Workers** | Python (Scrapy/aiohttp) | Rich HTTP/RSS parsing libraries |
| **Message Queue** | Apache Kafka | High throughput, durability, streaming |
| **Primary Database** | PostgreSQL + Read Replicas | ACID, mature, extensible (pgvector) |
| **Search Engine** | Elasticsearch | Full-text search, relevance, auto-complete |
| **Vector Database** | Milvus / pgvector | Semantic similarity for clustering |
| **Cache** | Redis Cluster | Low latency, versatile data structures |
| **CDN** | CloudFront | Global edge caching |
| **NLP Processing** | Sentence-Transformers (BERT) | High-quality embeddings for clustering |
| **Stream Processing** | Kafka Streams / Flink | Real-time dedup, clustering, trending |
| **Monitoring** | Prometheus + Grafana | Metrics, alerting, dashboards |

---

## 5. Key Design Decisions Summary

| # | Decision | Choice | Why |
|---|----------|--------|-----|
| 1 | Crawl architecture | Distributed workers + Kafka | Parallel crawling, fault-tolerant, priority scheduling |
| 2 | Deduplication | SimHash + semantic embeddings | Catches near-duplicates, not just URL matches |
| 3 | Clustering | Online incremental DBSCAN | Real-time clustering without full recomputation |
| 4 | Search | Elasticsearch | Full-text, fuzzy, autocomplete, custom ranking |
| 5 | Personalization | Hybrid (collaborative + content) | Blends explicit interests with implicit behavior |
| 6 | Caching | CDN + Redis multi-layer | CDN for shared content, Redis for personalized |
| 7 | Freshness | Kafka streaming pipeline | End-to-end < 3 min from source to user |

---

## 6. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Action |
|--------|----------------|--------|
| Crawl failure rate | > 5% | Check source availability, retry |
| Content freshness P95 | > 5 min | Scale crawler workers |
| Feed latency P99 | > 200ms | Scale feed service, check Redis |
| Search latency P99 | > 300ms | Scale ES cluster |
| Kafka consumer lag | > 10K messages | Scale consumers |
| Dedup false positive rate | > 5% | Tune SimHash threshold |
| Cache hit rate | < 85% | Review TTL policies |

### Capacity Planning

| Resource | Current | Scale Trigger | Action |
|----------|---------|--------------|--------|
| Crawler workers | 100 | Crawl cycle > 5 min | Add workers |
| API servers | 30 | CPU > 70% | Auto-scale |
| Redis cluster | 20 nodes | Memory > 75% | Add nodes |
| ES cluster | 10 nodes | Query latency > 100ms | Add nodes |
| Kafka brokers | 15 | Throughput > 80% | Add brokers |

---

**Back to** → [📰 README](../README.md)
