# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────┐
  │   Mobile / Web Clients    │
  │   (Resilient SDK)         │
  │                           │
  │   • Batching (100 events) │
  │   • Local persistence     │
  │   • Retry with backoff    │
  │   • gzip compression      │
  └────────────┬──────────────┘
               │
               ▼
  ┌──────────────────────────┐
  │      API Gateway          │
  │   • Rate limiting         │
  │   • API key auth          │
  │   • Request validation    │
  └────────────┬──────────────┘
               │
               ▼
  ┌──────────────────────────┐
  │   Ingestion Service       │
  │   (Auto-scaling)          │
  │                           │
  │   • Schema validation     │
  │   • Bloom filter dedup    │
  │   • Produce to Kafka      │
  │   • Return 202 in ~5ms    │
  └────────────┬──────────────┘
               │
               ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │                        Apache Kafka                                   │
  │                                                                       │
  │   Topic: raw-events (64 partitions, RF=3, 7-day retention)          │
  │   Throughput: 300K+ events/sec                                       │
  └───────────┬──────────────────────┬──────────────────┬───────────────┘
              │                      │                  │
              ▼                      ▼                  ▼
  ┌──────────────────┐    ┌──────────────────┐  ┌──────────────────┐
  │  Apache Flink    │    │  S3 Writer       │  │  Alert Worker    │
  │  (Stream Proc)   │    │  (Batch hourly)  │  │                  │
  │                  │    │                  │  │  Threshold-based │
  │  • 1-min windows │    │  Raw events →    │  │  notifications   │
  │  • 1-hour windows│    │  Parquet on S3   │  │                  │
  │  • HyperLogLog   │    │  Partitioned by  │  │                  │
  │  • Late event    │    │  date/event_type │  │                  │
  │    handling      │    │                  │  │                  │
  └───────┬──────────┘    └──────────────────┘  └──────────────────┘
          │
     ┌────┴────┐
     ▼         ▼
  ┌──────────────┐  ┌──────────────────┐
  │  Redis       │  │  ClickHouse      │
  │  TimeSeries  │  │  (Columnar DB)   │
  │              │  │                  │
  │  HOT TIER   │  │  WARM TIER       │
  │  0-24 hours  │  │  1-90 days       │
  │  < 5ms query │  │  100ms-3s query  │
  └──────┬───────┘  └────────┬─────────┘
         │                   │
         └─────────┬─────────┘
                   │
                   ▼
  ┌──────────────────────────┐
  │    Query Service          │
  │                           │
  │   • Route to hot/warm    │
  │   • Merge results        │
  │   • Cache frequent queries│
  │   • Serve dashboards     │
  └──────────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────┐
  │                     COLD TIER (S3)                                    │
  │                                                                       │
  │   Raw events in Parquet format                                       │
  │   Partitioned: /year/month/day/event_type/                           │
  │   Queryable via: Athena / Presto                                     │
  │   Lifecycle: Standard → Glacier after 1 year                         │
  │   Retention: 2 years                                                 │
  └──────────────────────────────────────────────────────────────────────┘
```

---

## 2. Request Flow: Track Event (Optimized)

```
┌────────┐  ┌─────┐  ┌─────────┐  ┌────────┐  ┌───────┐
│  SDK   │  │ API │  │Ingestion│  │ Kafka  │  │ Flink │
│        │  │ GW  │  │ Service │  │        │  │       │
└───┬────┘  └──┬──┘  └───┬─────┘  └───┬────┘  └───┬───┘
    │          │          │           │          │
    │ Batch of 100 events │           │          │
    │─────────►│          │           │          │
    │          │─────────►│           │          │
    │          │          │ Validate  │          │
    │          │          │ + Dedup   │          │ 2ms
    │          │          │──────────►│          │
    │          │          │ Produce   │          │ 3ms
    │          │          │◄──────────│          │
    │◄─────────│◄─────────│ 202      │          │
    │          │          │          │          │ 5ms total
    │          │          │          │          │
    │  Delete from local storage     │          │
    │          │          │          │          │
    │          │          │          │ Consume  │
    │          │          │          │─────────►│
    │          │          │          │          │ Aggregate
    │          │          │          │          │ into window
    │          │          │          │          │ → Redis + CH

    SDK → API → Kafka: ~30ms (user-perceived)
    Kafka → Redis (real-time metric): ~60 seconds
    Kafka → S3 (raw archival): ~1 hour batch
```

---

## 3. Query Flow: "Clicks per hour, last 24 hours"

```
┌────────┐  ┌───────┐  ┌───────┐  ┌───────┐
│ Client │  │ Query │  │ Redis │  │  CH   │
│        │  │  Svc  │  │  TS   │  │       │
└───┬────┘  └───┬───┘  └───┬───┘  └───┬───┘
    │           │           │          │
    │ GET /metrics/timeseries           │
    │ ?event_type=click                │
    │ &granularity=hour                │
    │ &from=24h_ago                    │
    │──────────►│           │          │
    │           │           │          │
    │           │ Query hot tier       │
    │           │──────────►│          │ < 5ms
    │           │◄──────────│          │
    │           │           │          │
    │           │ All 24 buckets found │
    │◄──────────│ 200 OK    │          │
    │           │           │          │

    Total: ~10ms (all data in Redis hot tier)
    If query spans >24h → also query ClickHouse (warm tier)
    If query spans >90d → query Athena/S3 (cold tier)
```

---

## 4. Final Performance Metrics

| Metric | V1 (Naive) | Final (Optimized) | Improvement |
|--------|-----------|-------------------|-------------|
| Event loss rate | 5-15% | < 0.01% | 500-1,500x |
| Ingestion latency (P99) | 50-500ms | 30ms | 2-17x |
| Max throughput | 50K events/sec | 300K+ events/sec | 6x |
| "Clicks/hour" query | 30-60 seconds | 5ms | 6,000-12,000x |
| Spike handling | Crash at 2x | Handles 5x+ | New capability |
| Storage cost (90d) | $12,500 (PG) | $1,547 (tiered) | 8x cheaper |
| Crash recovery | Events lost | SDK persists locally | New capability |

---

## 5. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **Client SDK** | Native (iOS/Android/JS) | Platform-specific local storage, background sync |
| **API Gateway** | Kong / AWS API Gateway | Rate limiting, API key auth |
| **Ingestion Service** | Go | Low latency, efficient Kafka producer |
| **Message Queue** | Apache Kafka | High throughput, durability, multiple consumers |
| **Stream Processing** | Apache Flink | Exactly-once, tumbling windows, state management |
| **Real-time Store** | Redis TimeSeries | Sub-millisecond time series queries |
| **Analytics DB** | ClickHouse | Columnar, fast aggregations on billions of rows |
| **Raw Storage** | S3 (Parquet) | Cost-effective columnar format, query via Athena |
| **Monitoring** | Prometheus + Grafana | Pipeline health, consumer lag, throughput metrics |

---

## 6. Key Design Decisions Summary

| # | Decision | Choice | Why |
|---|----------|--------|-----|
| 1 | Client reliability | SDK with local persist + retry | No event loss, even during crashes |
| 2 | Ingestion buffer | Kafka (not direct DB) | Absorb spikes, decouple ingestion from processing |
| 3 | Aggregation | Flink streaming (not batch SQL) | Near-real-time metrics, exactly-once |
| 4 | Real-time queries | Redis TimeSeries | < 5ms for dashboard queries |
| 5 | Historical queries | ClickHouse | Fast columnar scans on 90 days of data |
| 6 | Archival | S3 Parquet | 8x cheaper than keeping in DB |
| 7 | Idempotency | Client-generated event_id + Bloom filter | No duplicate counting |
| 8 | Spike handling | Kafka buffer + auto-scaling | No data loss during 5x spikes |

---

## 7. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Action |
|--------|----------------|--------|
| Kafka consumer lag | > 100K events | Scale Flink parallelism |
| Ingestion error rate | > 1% | Check validation rules, API health |
| Redis memory | > 80% | Increase retention eviction |
| ClickHouse query latency | > 5s for standard queries | Add replicas, optimize schema |
| SDK retry rate | > 10% | Check API availability, network |
| Event loss detection | Mismatch in sent vs received | Investigate pipeline failures |

### Capacity Planning

| Resource | Current | Scale Trigger | Action |
|----------|---------|--------------|--------|
| Ingestion instances | 20 | CPU > 70% | Auto-scale (max 100) |
| Kafka partitions | 64 | Consumer lag sustained | Add partitions + consumers |
| Flink slots | 32 | Processing lag > 2 min | Scale parallelism |
| ClickHouse nodes | 6 | Query latency > 3s | Add shards |
| Redis nodes | 3 | Memory > 75% | Add nodes |

---

**Back to** → [📊 README](../README.md)
