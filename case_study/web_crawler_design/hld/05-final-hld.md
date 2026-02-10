# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────┐
  │   Seed URLs     │
  └────────┬────────┘
           │
           ▼
  ┌──────────────────────────────┐
  │   Crawl Coordinator          │
  │   (ZooKeeper + Custom Svc)   │
  │                              │
  │   • Consistent hash ring     │
  │   • Domain → Worker mapping  │
  │   • Worker health monitoring │
  │   • Failover & rebalancing   │
  └──────────────┬───────────────┘
                 │
    ┌────────────┼────────────┬────────────┬────────────┐
    ▼            ▼            ▼            ▼            ▼
  ┌────────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
  │  Worker 1      │ │  Worker 2    │ │  Worker 3    │ │  ... W500    │
  │                │ │              │ │              │ │              │
  │ ┌────────────┐ │ │              │ │              │ │              │
  │ │URL Frontier│ │ │  (same       │ │  (same       │ │              │
  │ │(RocksDB +  │ │ │   structure  │ │   structure  │ │              │
  │ │ Bloom Fltr)│ │ │   as W1)    │ │   as W1)    │ │              │
  │ ├────────────┤ │ │              │ │              │ │              │
  │ │Politeness  │ │ │              │ │              │ │              │
  │ │Controller  │ │ │              │ │              │ │              │
  │ ├────────────┤ │ │              │ │              │ │              │
  │ │DNS Cache   │ │ │              │ │              │ │              │
  │ ├────────────┤ │ │              │ │              │ │              │
  │ │Robots Cache│ │ │              │ │              │ │              │
  │ ├────────────┤ │ │              │ │              │ │              │
  │ │Async HTTP  │ │ │              │ │              │ │              │
  │ │(100 conns) │ │ │              │ │              │ │              │
  │ ├────────────┤ │ │              │ │              │ │              │
  │ │HTML Parser │ │ │              │ │              │ │              │
  │ │+ SimHash   │ │ │              │ │              │ │              │
  │ └────────────┘ │ │              │ │              │ │              │
  └───────┬────────┘ └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
          │                 │                │                │
          └─────────────────┼────────────────┼────────────────┘
                            │
                            ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │                        Kafka Event Bus                                │
  │                                                                       │
  │  Topics:                                                              │
  │  • discovered-urls    (cross-worker URL routing)                     │
  │  • crawl-results      (fetched page content)                         │
  │  • crawl-errors       (failed fetches for monitoring)                │
  │  • re-crawl-schedule  (pages needing re-crawl)                       │
  └──────────────┬──────────────────────┬─────────────────────────────────┘
                 │                      │
                 ▼                      ▼
  ┌──────────────────────┐   ┌──────────────────────┐
  │  Content Store        │   │  URL State Store      │
  │  (S3)                │   │  (Cassandra)          │
  │                      │   │                      │
  │  • Raw HTML (gzip)   │   │  • URL state          │
  │  • Extracted text    │   │  • Content hashes     │
  │  • 500+ TB storage   │   │  • Re-crawl schedule  │
  │  • Lifecycle policies│   │  • 5B+ rows           │
  └──────────────────────┘   └──────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────┐
  │                    Shared Services                                     │
  │                                                                       │
  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │
  │  │  DNS Cache   │  │  Robots.txt  │  │  Blacklist   │               │
  │  │  (Redis)     │  │  Cache       │  │  Service     │               │
  │  │              │  │  (Redis)     │  │              │               │
  │  │  50M entries │  │  TTL: 24hr   │  │  URL + domain│               │
  │  └──────────────┘  └──────────────┘  │  patterns    │               │
  │                                       └──────────────┘               │
  │  ┌──────────────────────────────────────────────────┐               │
  │  │  Monitoring (Prometheus + Grafana)                │               │
  │  │  • Pages/sec, errors/sec, queue depth            │               │
  │  │  • Per-worker health, per-domain stats           │               │
  │  └──────────────────────────────────────────────────┘               │
  └──────────────────────────────────────────────────────────────────────┘
```

---

## 2. Request Flow: Crawl a URL (Optimized)

```
┌────────┐  ┌──────────┐  ┌────────┐  ┌───────┐  ┌──────┐  ┌──────┐  ┌─────┐
│Frontier│  │Politeness│  │  DNS   │  │Fetcher│  │Parser│  │Dedup │  │Store│
└───┬────┘  └────┬─────┘  └───┬────┘  └───┬───┘  └──┬───┘  └──┬───┘  └──┬──┘
    │            │            │           │         │         │         │
    │ Next URL   │            │           │         │         │         │
    │───────────►│            │           │         │         │         │
    │            │ Check delay│           │         │         │         │
    │            │ + robots   │           │         │         │         │
    │            │────────────┤           │         │         │         │
    │            │   OK       │           │         │         │         │
    │            │───────────►│           │         │         │         │
    │            │            │ Resolve   │         │         │         │
    │            │            │ (cached)  │         │         │         │ 0.01ms
    │            │            │──────────►│         │         │         │
    │            │            │           │ HTTP GET│         │         │
    │            │            │           │────────►│         │         │ 500-2000ms
    │            │            │           │         │         │         │
    │            │            │           │ HTML    │         │         │
    │            │            │           │────────►│         │         │
    │            │            │           │         │ Extract │         │
    │            │            │           │         │ links + │         │
    │            │            │           │         │ text    │         │ 50ms
    │            │            │           │         │────────►│         │
    │            │            │           │         │         │ SimHash │
    │            │            │           │         │         │ check   │ 1ms
    │            │            │           │         │         │────────►│
    │            │            │           │         │         │         │ Save
    │            │            │           │         │         │         │ to S3
    │◄───────────┤            │           │         │         │         │ + Kafka
    │ Add new    │            │           │         │         │         │
    │ URLs to    │            │           │         │         │         │
    │ frontier   │            │           │         │         │         │

    Total per-page time: ~1-3 seconds (dominated by HTTP fetch)
    With 100 async connections per worker: 100-300 pages/sec per worker
    500 workers: 1,500 pages/sec total
```

---

## 3. Final Performance Metrics

| Metric | V1 (Naive) | Final (Optimized) | Improvement |
|--------|-----------|-------------------|-------------|
| Throughput | 1 page/sec | 1,500 pages/sec | 1,500x |
| Pages/day | 86K | 100M+ | 1,100x |
| URL dedup memory | 400 GB | 1.2 GB | 333x reduction |
| DNS overhead | 50-100ms/page | 0.01ms (cached) | 5,000-10,000x |
| Content dedup | None | ~90% detection | New capability |
| Re-crawl | Never | Adaptive 1hr-30d | New capability |
| Fault tolerance | Total loss | Per-worker failover | New capability |
| Storage | 10 TB (local max) | Petabyte (S3) | 100x+ |
| Politeness | None (get banned) | Per-domain adaptive | New capability |

---

## 4. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **Crawler Workers** | Go / Rust | Async I/O, low memory, high concurrency |
| **URL Frontier** | RocksDB (local) | Fast disk-based KV, embedded in worker |
| **URL Dedup** | Bloom Filter (in-memory) | 1.2 GB for 10B URLs, O(1) lookup |
| **Coordination** | ZooKeeper | Consistent hashing, leader election, health checks |
| **Message Queue** | Apache Kafka | Cross-worker URL routing, results pipeline |
| **Content Storage** | AWS S3 | Petabyte scale, durability, lifecycle policies |
| **URL State** | Apache Cassandra | Billions of rows, high write throughput |
| **DNS Cache** | Redis (shared) + local HashMap | Two-tier for speed and sharing |
| **Robots Cache** | Redis | Shared across workers, TTL-based |
| **HTTP Client** | aiohttp / hyper | Async, connection pooling, timeout handling |
| **HTML Parser** | selectolax / scraper | Fast HTML parsing, link extraction |
| **Content Fingerprint** | SimHash (custom) | Near-duplicate detection, 64-bit per page |
| **Monitoring** | Prometheus + Grafana | Per-worker metrics, alerting |

---

## 5. Key Design Decisions Summary

| # | Decision | Choice | Why |
|---|----------|--------|-----|
| 1 | Worker assignment | Domain-based consistent hashing | Politeness, DNS, robots.txt locality per worker |
| 2 | URL frontier | Local RocksDB per worker | No network hop, crash-recoverable |
| 3 | URL dedup | Bloom filter + RocksDB confirmation | 1.2 GB vs 400 GB, acceptable false positive rate |
| 4 | Content dedup | SimHash fingerprinting | Catches near-duplicates, compact storage |
| 5 | Cross-worker routing | Kafka topics | Decoupled, fault-tolerant, ordered delivery |
| 6 | Content storage | S3 | Petabyte scale at low cost, 11 nines durability |
| 7 | Re-crawl | Adaptive interval | Focus resources on frequently changing pages |
| 8 | Politeness | Per-domain adaptive delay | Respect servers, avoid bans, maximize throughput |

---

## 6. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Action |
|--------|----------------|--------|
| Pages/sec | < 1,000 | Check worker health, network |
| Error rate (timeouts) | > 5% | Check target sites, increase timeout |
| Worker heartbeat miss | 2 consecutive | Reassign domains, restart worker |
| Frontier depth | > 500M | Add workers or increase crawl rate |
| S3 upload failures | > 1% | Check S3 health, retry pipeline |
| DNS cache miss rate | > 10% | Increase cache size |
| Bloom filter capacity | > 80% | Resize or add partition |

### Capacity Planning

| Resource | Current | Scale Trigger | Action |
|----------|---------|--------------|--------|
| Crawler workers | 500 | Frontier grows faster than drain | Add workers |
| S3 storage | 500 TB | Approaching 1 PB | Lifecycle policies, archive old |
| Kafka brokers | 10 | Consumer lag > 10K | Add brokers |
| Cassandra nodes | 20 | Write latency > 10ms | Add nodes |
| Redis (DNS/Robots) | 3 nodes | Memory > 80% | Add nodes |

---

**Back to** → [🕷️ README](../README.md)
