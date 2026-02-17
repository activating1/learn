# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: Client SDK Design (Reliability)

### The Problem

V1's "fire & forget" SDK:
- Each event = 1 HTTP request (300K req/sec at peak → massive overhead)
- Network failure → event silently lost
- App crash → in-memory events lost
- No deduplication → retries create duplicates

### Optimized: Resilient Client SDK

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    RESILIENT CLIENT SDK ARCHITECTURE                         │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────┐      │
│  │                    Client Application                             │      │
│  │                                                                   │      │
│  │   sdk.track("click", { button: "checkout", page: "/cart" })      │      │
│  │                          │                                        │      │
│  │                          ▼                                        │      │
│  │  ┌──────────────────────────────────────────────────────────┐    │      │
│  │  │                   Event SDK                               │    │      │
│  │  │                                                           │    │      │
│  │  │  Step 1: Generate event_id (UUID) ← for idempotency      │    │      │
│  │  │                                                           │    │      │
│  │  │  Step 2: Add to in-memory buffer                         │    │      │
│  │  │  ┌─────────────────────────────────────┐                 │    │      │
│  │  │  │ Buffer (max 100 events or 30 sec)   │                 │    │      │
│  │  │  │ [evt_1, evt_2, ..., evt_N]          │                 │    │      │
│  │  │  └───────────────┬─────────────────────┘                 │    │      │
│  │  │                  │                                        │    │      │
│  │  │  Step 3: Persist to local storage (crash safety)         │    │      │
│  │  │  ┌─────────────────────────────────────┐                 │    │      │
│  │  │  │ SQLite / IndexedDB                  │                 │    │      │
│  │  │  │ Events survive app crash + restart  │                 │    │      │
│  │  │  └───────────────┬─────────────────────┘                 │    │      │
│  │  │                  │                                        │    │      │
│  │  │  Step 4: Flush trigger (buffer full OR timer fires)      │    │      │
│  │  │                  │                                        │    │      │
│  │  │                  ▼                                        │    │      │
│  │  │  ┌─────────────────────────────────────┐                 │    │      │
│  │  │  │ HTTP POST /api/v1/events/batch       │                 │    │      │
│  │  │  │ + gzip compression                  │                 │    │      │
│  │  │  │ + batch_id for dedup                │                 │    │      │
│  │  │  └───────────────┬─────────────────────┘                 │    │      │
│  │  │                  │                                        │    │      │
│  │  │          ┌───────┴───────┐                               │    │      │
│  │  │          │               │                               │    │      │
│  │  │     Success (202)   Failure (network / 5xx)              │    │      │
│  │  │          │               │                               │    │      │
│  │  │          ▼               ▼                               │    │      │
│  │  │   Delete from       Exponential backoff retry            │    │      │
│  │  │   local storage     (1s, 2s, 4s, 8s, 16s, 32s)         │    │      │
│  │  │                     Keep in local storage                │    │      │
│  │  │                     Until successful or 24hr TTL         │    │      │
│  │  │                                                           │    │      │
│  │  └───────────────────────────────────────────────────────────┘    │      │
│  │                                                                   │      │
│  └──────────────────────────────────────────────────────────────────┘      │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### SDK Implementation

```python
class EventSDK:
    """
    Resilient event tracking SDK.
    Features: batching, local persistence, retry with backoff, idempotency.
    """
    def __init__(self, api_key: str, endpoint: str):
        self.api_key = api_key
        self.endpoint = endpoint
        self.buffer = []
        self.buffer_limit = 100
        self.flush_interval = 30  # seconds
        self.local_store = SQLiteStore("events.db")
        self.max_retries = 6
        self._start_flush_timer()
        self._sync_offline_events()  # On startup, send any persisted events

    def track(self, event_type: str, properties: dict):
        event = {
            "event_id": str(uuid.uuid4()),  # Client-generated for idempotency
            "event_type": event_type,
            "device_id": self._get_device_id(),
            "user_id": self._get_user_id(),
            "timestamp": int(time.time() * 1000),
            "session_id": self._get_session_id(),
            "properties": properties,
            "context": self._get_context()
        }

        # Persist immediately for crash safety
        self.local_store.save(event)
        self.buffer.append(event)

        if len(self.buffer) >= self.buffer_limit:
            self._flush()

    def _flush(self):
        if not self.buffer:
            return

        batch = self.buffer[:self.buffer_limit]
        self.buffer = self.buffer[self.buffer_limit:]
        batch_id = str(uuid.uuid4())

        payload = {
            "batch_id": batch_id,
            "sent_at": int(time.time() * 1000),
            "events": batch
        }

        self._send_with_retry(payload, batch)

    def _send_with_retry(self, payload: dict, events: list):
        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    f"{self.endpoint}/api/v1/events/batch",
                    json=payload,
                    headers={
                        "X-API-Key": self.api_key,
                        "Content-Encoding": "gzip"
                    },
                    timeout=5
                )
                if response.status_code in (202, 207):
                    # Success — remove from local storage
                    for event in events:
                        self.local_store.delete(event["event_id"])
                    return
                elif response.status_code == 429:
                    # Rate limited — back off
                    time.sleep(2 ** attempt)
            except (ConnectionError, Timeout):
                time.sleep(2 ** attempt)

        # All retries failed — events stay in local storage
        # Will be retried on next app startup or connectivity restore

    def _sync_offline_events(self):
        """On startup, send any events persisted during offline/crash."""
        pending = self.local_store.get_pending()
        for batch in chunks(pending, self.buffer_limit):
            self._flush_batch(batch)
```

### Performance Comparison

| Metric | V1 (Fire & Forget) | Resilient SDK |
|--------|--------------------|---------------|
| Event loss rate | 5-15% | < 0.01% |
| HTTP requests/sec | 300K (1 per event) | 3K (100 per batch) |
| Network overhead | 500 bytes × 300K = 150 MB/s | 50 KB × 3K = 150 MB/s (same data, 100x fewer requests) |
| Crash recovery | All in-flight lost | Recovered from local store |
| Duplicate prevention | None | event_id based idempotency |

---

## Deep Dive 2: Ingestion Pipeline & Buffering

### The Problem

V1 writes directly to DB on every request:
- DB can handle ~50K writes/sec, we need 300K at peak
- API servers blocked waiting for slow DB writes
- No buffer → spikes crash the system

### Optimized: Kafka as Durable Buffer

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    INGESTION PIPELINE                                        │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────────────┐       │
│  │   Clients    │────►│ API Gateway  │────►│  Ingestion Service    │       │
│  │   (SDK)      │     │ (rate limit) │     │                      │       │
│  └──────────────┘     └──────────────┘     │  1. Validate schema  │       │
│                                             │  2. Deduplicate      │       │
│                                             │     (bloom filter    │       │
│                                             │      on event_id)   │       │
│                                             │  3. Produce to Kafka │       │
│                                             │  4. Return 202      │       │
│                                             └──────────┬───────────┘       │
│                                                        │                   │
│                                                        │ ~5ms per batch    │
│                                                        ▼                   │
│  ┌──────────────────────────────────────────────────────────────────┐     │
│  │                       Apache Kafka                                 │     │
│  │                                                                    │     │
│  │  Topic: raw-events                                                │     │
│  │  Partitions: 64 (partitioned by device_id hash)                  │     │
│  │  Replication Factor: 3                                            │     │
│  │  Retention: 7 days (safety buffer)                               │     │
│  │                                                                    │     │
│  │  Throughput: 300K+ events/sec                                     │     │
│  │  Durability: Events safe as soon as acknowledged by Kafka         │     │
│  │                                                                    │     │
│  └───────────────────────────┬──────────────────────────────────────┘     │
│                               │                                           │
│              ┌────────────────┼────────────────┐                         │
│              ▼                ▼                ▼                         │
│  ┌──────────────────┐ ┌──────────────┐ ┌──────────────────┐             │
│  │ Stream Processor │ │  Raw Store   │ │   Notification   │             │
│  │ (Flink)          │ │  (S3 writer) │ │   Worker         │             │
│  │                  │ │              │ │                  │             │
│  │ Aggregate into   │ │ Batch write  │ │ Trigger alerts   │             │
│  │ hourly buckets   │ │ Parquet to S3│ │ on thresholds    │             │
│  └──────────────────┘ └──────────────┘ └──────────────────┘             │
│                                                                          │
└────────────────────────────────────────────────────────────────────────────┘
```

### Why Kafka?

| Feature | Benefit for Event Tracking |
|---------|---------------------------|
| Durable buffer | Events safe even if downstream is slow/down |
| Back-pressure | Producers aren't blocked by slow consumers |
| Multiple consumers | Same events → stream processor + raw store + notifications |
| Replay | Reprocess events if aggregation logic changes |
| Partitioning | Ordered by device_id for session analysis |
| High throughput | 300K+ events/sec per cluster |

### Performance Comparison

| Metric | V1 (Direct DB) | Kafka Pipeline |
|--------|---------------|----------------|
| Max ingestion | ~50K events/sec | 300K+ events/sec |
| API response time | 50-500ms (DB write) | 5-30ms (Kafka produce) |
| Spike handling | Crash at 2x | Handles 5x+ (Kafka buffers) |
| Data loss risk | High (DB failure) | Near zero (3x replication) |
| Multi-consumer | Not supported | Stream + Store + Alerts |

### Clarification: S3 Writer vs Kafka Internal Snapshots

Kafka has its own **internal log segments** stored on broker disks (and optionally tiered to S3
via [Kafka Tiered Storage](https://cwiki.apache.org/confluence/display/KAFKA/KIP-405)). This is
Kafka's internal durability mechanism — it's how Kafka retains messages for the 7-day retention
window. These internal segments are **not queryable** by analytics tools; they exist purely for
Kafka's own replay/consumer capabilities.

The **S3 Writer** in the pipeline is a completely **separate Kafka consumer process** — typically
implemented using **Kafka Connect S3 Sink Connector** or a custom consumer. It:

1. Reads raw events from the `raw-events` Kafka topic
2. Buffers them into hourly batches
3. Converts to **Parquet format** (columnar, compressed)
4. Writes to S3 partitioned by `date/event_type`

```
Two different S3 interactions — don't confuse them:

┌──────────────────────────────────────────────────────────────┐
│                                                              │
│  Kafka Internal (Tiered Storage)    S3 Writer (Consumer)     │
│  ┌──────────────────────┐          ┌──────────────────────┐ │
│  │ Kafka log segments   │          │ Structured Parquet   │ │
│  │ on S3                │          │ files on S3          │ │
│  │                      │          │                      │ │
│  │ Purpose: Kafka's     │          │ Purpose: Your data   │ │
│  │ own durability &     │          │ lake for archival,   │ │
│  │ consumer replay      │          │ ML training,         │ │
│  │                      │          │ compliance, ad-hoc   │ │
│  │ Queryable? NO        │          │ queries via Athena   │ │
│  │ Format: Kafka binary │          │                      │ │
│  │ Retention: 7 days    │          │ Queryable? YES       │ │
│  │                      │          │ Format: Parquet      │ │
│  └──────────────────────┘          │ Retention: 2 years   │ │
│                                    └──────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

The S3 Writer is the **cold tier** in our tiered storage strategy (see Deep Dive 4). It's a
dedicated process whose only job is to reliably land raw events into S3 for long-term storage.

---

## Deep Dive 3: Real-Time Stream Processing

### The Problem

Querying raw events for "clicks per hour":
- 5 billion events/day in one table
- `SELECT COUNT(*) GROUP BY hour` → full table scan = 30-60 seconds
- Target: < 200ms

### Optimized: Flink Tumbling Windows + Redis Time Series

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    STREAM PROCESSING PIPELINE                                │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐                                                          │
│  │    Kafka     │                                                          │
│  │  raw-events  │                                                          │
│  └──────┬───────┘                                                          │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────────────────────────────────────────────────────────┐      │
│  │                  Apache Flink                                     │      │
│  │                                                                   │      │
│  │  1. Filter by event_type                                         │      │
│  │  2. Extract timestamp + dimensions                               │      │
│  │  3. Tumbling window (1 hour)                                     │      │
│  │  4. Aggregate: COUNT, COUNT DISTINCT (HyperLogLog), SUM          │      │
│  │  5. Emit aggregate to output                                     │      │
│  │                                                                   │      │
│  │  Window Configuration:                                           │      │
│  │  ┌────────────────────────────────────────────────────┐          │      │
│  │  │  Tumbling Window: 1 hour                           │          │      │
│  │  │  Watermark: 2 minutes (handle late events)         │          │      │
│  │  │  Allowed lateness: 5 minutes (side output)         │          │      │
│  │  │  Checkpoint: every 30 seconds (exactly-once)       │          │      │
│  │  └────────────────────────────────────────────────────┘          │      │
│  │                                                                   │      │
│  │  Also: 1-minute micro-batches for near-real-time dashboard       │      │
│  │                                                                   │      │
│  └──────────────────────┬───────────────────────────────────────────┘      │
│                          │                                                  │
│              ┌───────────┼───────────┐                                     │
│              ▼           ▼           ▼                                     │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐                       │
│  │  Redis       │ │  ClickHouse  │ │   Kafka      │                       │
│  │  TimeSeries  │ │  (Pre-agg    │ │  aggregated- │                       │
│  │              │ │   tables)    │ │  events      │                       │
│  │  Real-time   │ │              │ │              │                       │
│  │  dashboard   │ │  Historical  │ │  Downstream  │                       │
│  │  queries     │ │  analytics   │ │  consumers   │                       │
│  └──────────────┘ └──────────────┘ └──────────────┘                       │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Why Not Skip Flink and Query Raw Events in ClickHouse Directly?

A valid question: Kafka → ClickHouse (raw events) → query at read time. Why add Flink at all?

**It works for low-scale / ad-hoc queries, but breaks down for dashboards at scale:**

| Concern | Raw OLAP Query | Flink Pre-Aggregation |
|---------|---------------|----------------------|
| **Query cost** | Scans millions of rows per query (`SELECT count(*) FROM events WHERE type='click' GROUP BY toStartOfHour(ts)`) | Reads ~24 pre-computed rows (one per hour) |
| **Repeated computation** | 100 dashboard users = same expensive query runs 100 times | Flink computes **once**, stores result, 100 users read the cached result |
| **Latency** | 1-5 seconds for ClickHouse scan | < 5ms from Redis, 10-50ms from ClickHouse pre-agg table |
| **Resource contention** | Heavy dashboard queries compete with ingestion writes for ClickHouse resources | Dashboard reads are cheap lookups; ingestion path is separate |
| **Real-time** | ClickHouse is near-real-time (micro-batch inserts every few seconds) | Flink + Redis = true streaming, sub-second latency |
| **Cost at scale** | ClickHouse needs bigger cluster to handle concurrent scans | Pre-agg tables are tiny; Redis is 1 GB |

**When raw OLAP is sufficient (skip Flink):**
- Ad-hoc exploratory queries (data analyst investigating a specific anomaly)
- Low QPS dashboard (viewed by 2-3 people, refreshes every 30 seconds)
- Metrics with high cardinality breakdowns where pre-aggregation state would explode

**When Flink pre-aggregation is necessary:**
- High QPS dashboards (100+ concurrent viewers, 1-second refresh)
- Sub-second latency requirements (live monitoring, alerting)
- Known, well-defined metrics that are repeatedly queried (clicks/hour, DAU, revenue/hour)
- Feeding downstream systems (alerts, anomaly detection) without polling a DB

In this design, we do **both**: raw events go to ClickHouse for ad-hoc queries, AND Flink
pre-aggregates for dashboards. They serve different access patterns.

### Where Exactly Does Flink Output Data?

Flink has **three output sinks**, each serving a different access pattern:

```
                    ┌──────────────────────────────────────────────┐
                    │             Apache Flink                       │
                    │                                               │
                    │  keyBy(event_type)                            │
                    │    .window(TumblingEventTime(1 hour))        │
                    │    .aggregate(count, countDistinct, sum)     │
                    │                                               │
                    │  Also: 1-minute micro-batch windows          │
                    │        for near-real-time dashboard           │
                    └────────┬──────────┬──────────┬───────────────┘
                             │          │          │
                    ┌────────┘          │          └────────┐
                    ▼                   ▼                   ▼
        ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
        │  Redis TimeSeries │ │   ClickHouse     │ │  Kafka Topic     │
        │                  │ │  Pre-Agg Tables   │ │ aggregated-events│
        ├──────────────────┤ ├──────────────────┤ ├──────────────────┤
        │ WHAT: Minute &   │ │ WHAT: Rows like  │ │ WHAT: Same agg   │
        │ hour-level       │ │ (hour, type,     │ │ results as Kafka │
        │ counters, e.g.   │ │  count, uniques) │ │ messages         │
        │ ts:click:hourly  │ │                  │ │                  │
        │ = 45230          │ │ INSERT INTO      │ │                  │
        │                  │ │ hourly_aggs      │ │                  │
        ├──────────────────┤ ├──────────────────┤ ├──────────────────┤
        │ WHY: Powers      │ │ WHY: Powers      │ │ WHY: Downstream  │
        │ real-time        │ │ historical       │ │ consumers:       │
        │ dashboards       │ │ analytics UI,    │ │ alerting,        │
        │ with < 5ms reads │ │ trend reports    │ │ anomaly          │
        │                  │ │ 10-50ms reads    │ │ detection,       │
        │                  │ │                  │ │ external systems │
        ├──────────────────┤ ├──────────────────┤ ├──────────────────┤
        │ RETENTION:       │ │ RETENTION:       │ │ RETENTION:       │
        │ 7 days (minute)  │ │ 90 days          │ │ 7 days (Kafka)   │
        │ 90 days (hourly) │ │                  │ │                  │
        └──────────────────┘ └──────────────────┘ └──────────────────┘
```

**Why three sinks instead of one?**
- Redis = optimized for **speed** (< 5ms, but limited storage and no complex queries)
- ClickHouse = optimized for **flexibility** (supports GROUP BY, filters, joins on pre-agg data)
- Kafka topic = optimized for **decoupling** (downstream systems subscribe without querying a DB)

### Different Metrics: New Windows or New Keys?

For a new metric, the approach depends on **what's changing**:

**Same time granularity, different grouping → add a new `keyBy`, same window:**
```python
# Clicks per hour (existing)
events.keyBy("event_type") \
      .window(TumblingEventTimeWindows.of(Time.hours(1))) \
      .aggregate(CountAgg())

# Clicks per hour PER USER → same window, different key
events.keyBy("user_id", "event_type") \
      .window(TumblingEventTimeWindows.of(Time.hours(1))) \
      .aggregate(CountAgg())

# Clicks per hour PER PAGE → same window, different key
events.keyBy("page_url", "event_type") \
      .window(TumblingEventTimeWindows.of(Time.hours(1))) \
      .aggregate(CountAgg())
```

**Different time granularity → add a new window:**
```python
# Clicks per 5 minutes (for alerting)
events.keyBy("event_type") \
      .window(TumblingEventTimeWindows.of(Time.minutes(5))) \
      .aggregate(CountAgg())

# Clicks per day (for daily reports)
events.keyBy("event_type") \
      .window(TumblingEventTimeWindows.of(Time.days(1))) \
      .aggregate(CountAgg())
```

**All these can run in the same Flink job** using a fan-out pattern:

```
                         Kafka raw-events
                              │
                              ▼
                    ┌─────────────────────┐
                    │     Flink Job        │
                    │                     │
                    │  Source: Kafka       │
                    │         │            │
                    │    ┌────┴────┐       │
                    │    │ Fan-out │       │
                    │    └┬───┬───┬┘       │
                    │     │   │   │        │
                    │     ▼   ▼   ▼        │
                    │   ┌───┐┌───┐┌───┐    │
                    │   │W1 ││W2 ││W3 │    │
                    │   │1hr││1hr││5m │    │
                    │   │by ││by ││by │    │
                    │   │typ││usr││typ│    │
                    │   └─┬─┘└─┬─┘└─┬─┘    │
                    │     │    │    │       │
                    │     ▼    ▼    ▼       │
                    │   Sinks (Redis,       │
                    │   ClickHouse, Kafka)  │
                    └─────────────────────┘
```

**Scalability concern — high cardinality keys:**

| Key | Cardinality | Flink State | Recommendation |
|-----|------------|-------------|----------------|
| `event_type` | ~50 | Tiny | Pre-aggregate in Flink |
| `page_url` | ~10,000 | Moderate | Pre-aggregate in Flink |
| `user_id` | ~50 million | Huge (GB of state) | **Don't pre-aggregate in Flink** — write raw events to ClickHouse and let it handle per-user breakdowns at query time |
| `user_id × page_url` | Billions | Explodes | Definitely use ClickHouse raw queries |

**Rule of thumb:** Pre-aggregate in Flink for **low-to-medium cardinality** dimensions that are
queried frequently. Use ClickHouse raw tables for **high-cardinality** or **exploratory** queries.

### Redis Time Series Structure

```
Key: ts:click:hourly
Type: Time Series

Samples:
  timestamp: 2024-06-20T14:00:00Z, value: 45230
  timestamp: 2024-06-20T15:00:00Z, value: 52100
  timestamp: 2024-06-20T16:00:00Z, value: 61500

Query: TS.RANGE ts:click:hourly (now - 24h) now AGGREGATION none
Result: 24 data points, latency: < 5ms

Retention: 7 days (minute-level), 90 days (hour-level)
```

### Performance Comparison

| Metric | V1 (SQL COUNT) | Flink + Redis |
|--------|---------------|---------------|
| "Clicks per hour" query | 30-60 seconds | < 5ms (Redis lookup) |
| Aggregation delay | At query time | < 2 minutes (streaming) |
| Dashboard refresh | 60s+ polling | Real-time push (WebSocket) |
| Late events | Not handled | 5-minute window with correction |
| Unique user counting | COUNT DISTINCT (slow) | HyperLogLog (~2% error, instant) |

---

## Deep Dive 4: Storage Strategy (Hot/Warm/Cold)

### The Problem

Storing 5B events/day × 90 days in one PostgreSQL table = 450B rows:
- Table too large for any single database
- Queries on recent data penalized by old data
- Storage cost prohibitive at full retention

### Optimized: Tiered Storage

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    TIERED STORAGE ARCHITECTURE                               │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  HOT (0-24 hours) — Real-time queries                                      │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Redis Time Series                                │                      │
│  │  • Minute-level + hour-level aggregates          │                      │
│  │  • ~1 GB                                         │                      │
│  │  • Query latency: < 5ms                          │                      │
│  │  • Used by: Real-time dashboards                 │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
│  WARM (1-90 days) — Interactive analytics                                  │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  ClickHouse (Columnar)                            │                      │
│  │  • Pre-aggregated hourly/daily tables            │                      │
│  │  • Raw events (partitioned by day)               │                      │
│  │  • ~5 TB (compressed columnar)                   │                      │
│  │  • Query latency: 100ms - 3s                     │                      │
│  │  • Used by: Analytics UI, ad-hoc queries         │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
│  COLD (90 days - 2 years) — Archival / compliance                          │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  S3 (Parquet format)                              │                      │
│  │  • Compressed columnar format                    │                      │
│  │  • Partitioned by date/event_type                │                      │
│  │  • ~45 TB (90 days), ~365 TB (2 years)           │                      │
│  │  • Query: Via Athena/Presto (minutes)            │                      │
│  │  • Used by: ML training, compliance, backfill    │                      │
│  │  • Lifecycle: Glacier after 1 year               │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
│  Data Flow:                                                                │
│  Kafka → Flink → Redis (hot)                                               │
│            ↓                                                                │
│          Flink → ClickHouse (warm, batch insert every minute)              │
│            ↓                                                                │
│          S3 Writer → S3 Parquet (cold, batch every hour)                   │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Cost Comparison

| Storage Tier | Cost/GB/month | 90-Day Cost | Query Speed |
|-------------|---------------|-------------|-------------|
| Redis (hot) | $12.00 | $12 (1 GB) | < 5ms |
| ClickHouse (warm) | $0.10 | $500 (5 TB) | 100ms-3s |
| S3 Standard (cold) | $0.023 | $1,035 (45 TB) | Minutes (Athena) |
| S3 Glacier (archive) | $0.004 | $1,460 (365 TB) | Hours |
| **V1 PostgreSQL** | **$0.25** | **$12,500 (50 TB)** | **30-60s** |

---

## Deep Dive 5: Traffic Spike Handling

### The Problem

Flash sales, product launches → 5x traffic spike:
- V1: API servers overwhelmed, DB connection pool exhausted, events lost
- Need to absorb spikes without data loss

### Optimized: Multi-Layer Spike Protection

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    SPIKE HANDLING STRATEGY                                    │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 1: Client SDK Batching (buffers micro-spikes)                       │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Buffer 100 events → send 1 batch                │                      │
│  │  Reduces HTTP requests by 100x                   │                      │
│  │  Natural smoothing of client-side bursts          │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
│  Layer 2: API Gateway Rate Limiting                                        │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Token bucket per API key                        │                      │
│  │  Return 429 with Retry-After header              │                      │
│  │  SDK backs off and retries                       │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
│  Layer 3: Kafka as Shock Absorber                                          │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Producers write at spike rate (300K/sec)        │                      │
│  │  Consumers process at steady rate                │                      │
│  │  Kafka absorbs the difference (7-day retention)  │                      │
│  │                                                   │                      │
│  │  Normal: produce 58K/sec, consume 58K/sec        │                      │
│  │  Spike:  produce 300K/sec, consume 100K/sec      │                      │
│  │          → lag grows but no data loss             │                      │
│  │  After:  produce 58K/sec, consume 100K/sec       │                      │
│  │          → lag drains, catches up                 │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
│  Layer 4: Auto-scaling Consumers                                           │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Monitor Kafka consumer lag                      │                      │
│  │  If lag > threshold → scale up consumers         │                      │
│  │  Scale down when lag < threshold for 10 min      │                      │
│  │                                                   │                      │
│  │  Ingestion service: Auto-scale on CPU/request    │                      │
│  │  Flink: Scale parallelism based on throughput    │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Spike Handling Timeline

```
Traffic: [=====][=====][=================][=====][=====]
         normal normal    5x SPIKE         drain  normal

Kafka Lag:    0      0     growing→         ←draining  0

Consumers:    10     10    10→30 (scaling)  30→10      10
```

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
