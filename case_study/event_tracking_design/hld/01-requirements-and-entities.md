# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Receive Events | Ingest events from mobile and web clients via HTTP API |
| FR-02 | Event Types | Support various event types: clicks, page views, purchases, custom events |
| FR-03 | Store Events | Reliably store all events with no data loss |
| FR-04 | Hourly Click Query | Query: "clicks per hour for the last 24 hours" |
| FR-05 | Real-time Metrics | Near-real-time aggregated metrics (< 2 min delay) |
| FR-06 | Client SDK | Provide SDK with batching, retry, and offline support |
| FR-07 | Event Properties | Support arbitrary key-value properties on events |
| FR-08 | Device Identification | Track events per device (anonymous) and per user (authenticated) |
| FR-09 | Historical Queries | Query aggregated metrics over custom time ranges |
| FR-10 | Event Filtering | Filter events by type, properties, user segments |
| FR-11 | Dashboard Support | Serve data for real-time analytics dashboards |
| FR-12 | Data Export | Export raw events for data warehouse / ML pipelines |

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Throughput** | 300K events/sec (peak) | Traffic spikes during promotions, launches |
| **Ingestion Latency** | P99 < 50ms (API ack) | Client SDK expects fast acknowledgment |
| **Metric Freshness** | < 2 minutes | Near-real-time dashboards |
| **Availability** | 99.99% | Event loss is unacceptable for analytics |
| **Durability** | No event lost once acknowledged | Basis for business decisions and billing |
| **Scalability** | Horizontal | Traffic grows with customer adoption |
| **Query Latency** | < 200ms for real-time, < 5s for historical | Responsive dashboards |
| **Spike Handling** | 5x normal traffic | Flash sales, product launches |
| **Client Resilience** | Events survive app crash / network failure | SDK must persist locally |
| **Idempotency** | Exactly-once semantics | No duplicate counting |

---

## 3. Scale Estimation

### Event Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Events/day | 5 billion | 100M DAU × 50 events |
| Events/sec (avg) | ~58,000 | 5B / 86,400 |
| Events/sec (peak) | ~300,000 | 5x average |
| Avg event payload | 500 bytes | JSON with metadata |
| Daily ingestion | 2.5 TB | 5B × 500 bytes |

### Storage Estimation

| Data Type | Daily Growth | 90-Day Retention |
|-----------|-------------|-----------------|
| Raw events (Parquet, compressed) | ~500 GB | 45 TB |
| Real-time aggregates (Redis) | ~1 GB | 90 GB (rolling) |
| Pre-aggregated (ClickHouse) | ~50 GB | 4.5 TB |
| **Total (90-day)** | | **~50 TB** |

### Throughput Estimation

| Operation | QPS (avg) | QPS (peak) |
|-----------|-----------|------------|
| Event ingestion | 58,000 | 300,000 |
| Metric queries (dashboard) | 1,000 | 5,000 |
| Historical queries | 100 | 500 |
| SDK batch flushes | 20,000 | 100,000 |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────┐
    │              │ 1     N │              │
    │    Device    │────────►│    Event     │
    │              │ generates│             │
    └──────┬───────┘         └──────┬───────┘
           │                        │
           │ N                      │ N
           │  1  ┌──────────────┐   │  1  ┌──────────────┐
           └────►│     User     │   └────►│  Event Type  │
                 │  (optional)  │         │              │
                 └──────────────┘         └──────────────┘

    ┌──────────────┐         ┌──────────────┐
    │              │         │              │
    │  Aggregate   │         │   Metric     │
    │  Bucket      │────────►│  Definition  │
    │  (hourly)    │         │              │
    └──────────────┘         └──────────────┘
```

### Entity: Event

| Field | Type | Description |
|-------|------|-------------|
| event_id | UUID | Unique event identifier (client-generated for idempotency) |
| event_type | VARCHAR(100) | Event type (e.g., 'click', 'page_view', 'purchase') |
| device_id | VARCHAR(100) | Anonymous device identifier |
| user_id | VARCHAR(100) | Authenticated user ID (nullable) |
| timestamp | TIMESTAMP | Client-side event time (epoch ms) |
| server_timestamp | TIMESTAMP | Server receipt time |
| session_id | VARCHAR(100) | Session identifier |
| properties | JSONB | Arbitrary key-value properties |
| context | JSONB | Device info, OS, app version, IP, geo |

```json
{
  "event_id": "evt_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "event_type": "click",
  "device_id": "dev_mobile_ios_x1y2z3",
  "user_id": "usr_john123",
  "timestamp": 1718913900000,
  "session_id": "sess_abc123",
  "properties": {
    "button_id": "checkout_btn",
    "page": "/product/shoes",
    "category": "footwear",
    "price": 99.99
  },
  "context": {
    "os": "iOS",
    "os_version": "17.5",
    "app_version": "3.2.1",
    "device_model": "iPhone 15",
    "ip": "203.0.113.42",
    "country": "US",
    "city": "San Francisco"
  }
}
```

### Entity: AggregateBucket

| Field | Type | Description |
|-------|------|-------------|
| metric_key | VARCHAR(200) | Composite key (event_type + dimension) |
| bucket_start | TIMESTAMP | Start of the time bucket |
| bucket_granularity | ENUM | 'MINUTE', 'HOUR', 'DAY' |
| count | BIGINT | Number of events in bucket |
| unique_users | BIGINT | Approximate unique users (HyperLogLog) |
| sum_value | DOUBLE | Sum of numeric property (if applicable) |

```json
{
  "metric_key": "click:button:checkout_btn",
  "bucket_start": "2024-06-20T14:00:00Z",
  "bucket_granularity": "HOUR",
  "count": 45230,
  "unique_users": 12450,
  "sum_value": null
}
```

### Entity: Device

| Field | Type | Description |
|-------|------|-------------|
| device_id | VARCHAR(100) (PK) | Anonymous device identifier |
| user_id | VARCHAR(100) | Associated user (nullable) |
| os | VARCHAR(50) | Operating system |
| app_version | VARCHAR(20) | App version |
| first_seen | TIMESTAMP | First event from this device |
| last_seen | TIMESTAMP | Most recent event |

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| Device → Event | One-to-Many | A device generates many events |
| User → Device | One-to-Many | A user may have multiple devices |
| Event → EventType | Many-to-One | Events categorized by type |
| AggregateBucket → Events | Aggregation | Buckets summarize many events |

---

**Next** → [🔄 API Design](02-api-design.md)
