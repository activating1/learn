# 💾 Deep Dive: Storage, Counting & Deduplication

[← Previous: Fraud Detection](./06-deep-dive-fraud.md) | [Next: Final HLD →](./08-final-hld.md)

---

## Problems Addressed

| Problem ID | Description | Current Impact |
|------------|-------------|----------------|
| P5 | Query performance | 5-30 seconds per query |
| P6 | No deduplication | Double-counting clicks |
| P8 | No data tiering | Storage costs grow linearly |
| P9 | Lost clicks on failures | Inaccurate billing |

---

## 1. Time-Series Storage with ClickHouse

### 1.1 Why ClickHouse?

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              OLTP vs OLAP COMPARISON                                         │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────────────────────────┐
│                              PostgreSQL (OLTP)                                              │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  Storage: Row-oriented                                                                      │
│  ┌─────┬──────────────┬────────────┬──────────┬──────────┬─────────┐                      │
│  │ Row │  timestamp   │ campaign_id│  clicks  │   cost   │ country │                      │
│  ├─────┼──────────────┼────────────┼──────────┼──────────┼─────────┤                      │
│  │  1  │ 2024-07-15   │  cmp_123   │   1523   │  761.50  │   US    │                      │
│  │  2  │ 2024-07-15   │  cmp_456   │    892   │  446.00  │   UK    │                      │
│  │  3  │ 2024-07-15   │  cmp_789   │   2341   │ 1170.50  │   CA    │                      │
│  └─────┴──────────────┴────────────┴──────────┴──────────┴─────────┘                      │
│                                                                                             │
│  Query: SELECT SUM(clicks) WHERE campaign_id = 'cmp_123'                                   │
│                                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────┐              │
│  │ Must read ENTIRE rows: timestamp, campaign_id, clicks, cost, country    │              │
│  │ Even though we only need clicks and campaign_id                          │              │
│  │                                                                          │              │
│  │ I/O: 5 columns × 1B rows = massive disk reads                           │              │
│  └─────────────────────────────────────────────────────────────────────────┘              │
│                                                                                             │
└────────────────────────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────────────────────────┐
│                              ClickHouse (OLAP)                                              │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  Storage: Column-oriented                                                                   │
│  ┌──────────────┐  ┌────────────┐  ┌──────────┐  ┌──────────┐  ┌─────────┐               │
│  │  timestamp   │  │ campaign_id│  │  clicks  │  │   cost   │  │ country │               │
│  ├──────────────┤  ├────────────┤  ├──────────┤  ├──────────┤  ├─────────┤               │
│  │ 2024-07-15   │  │  cmp_123   │  │   1523   │  │  761.50  │  │   US    │               │
│  │ 2024-07-15   │  │  cmp_456   │  │    892   │  │  446.00  │  │   UK    │               │
│  │ 2024-07-15   │  │  cmp_789   │  │   2341   │  │ 1170.50  │  │   CA    │               │
│  └──────────────┘  └────────────┘  └──────────┘  └──────────┘  └─────────┘               │
│                                                                                             │
│  Query: SELECT SUM(clicks) WHERE campaign_id = 'cmp_123'                                   │
│                                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────┐              │
│  │ Only read needed columns: campaign_id + clicks                          │              │
│  │ Columns are compressed together (high compression ratio)                │              │
│  │                                                                          │              │
│  │ I/O: 2 columns × 1B rows = much less disk reads                         │              │
│  │ + Compression: ~10x less actual I/O                                      │              │
│  └─────────────────────────────────────────────────────────────────────────┘              │
│                                                                                             │
└────────────────────────────────────────────────────────────────────────────────────────────┘

PERFORMANCE COMPARISON:
───────────────────────

Query: SUM(clicks) for 1 week, 1 campaign, grouped by day

PostgreSQL:   ████████████████████████████████████████  28.5 seconds
ClickHouse:   ██                                         0.045 seconds

Improvement: 633x faster!
```

---

### 1.2 ClickHouse Schema Design

```sql
-- Raw click events (for audit/replay)
CREATE TABLE click_events ON CLUSTER 'production'
(
    -- Event identification
    click_id UUID,
    impression_id UUID,
    event_time DateTime64(3),  -- Millisecond precision
    
    -- Dimensions
    campaign_id UUID,
    ad_id UUID,
    advertiser_id UUID,
    publisher_id UUID,
    
    -- User/Device
    user_id String,
    session_id String,
    device_type LowCardinality(String),
    os LowCardinality(String),
    browser LowCardinality(String),
    
    -- Geo
    country LowCardinality(FixedString(2)),
    region LowCardinality(String),
    city LowCardinality(String),
    
    -- Network
    ip_address IPv4,
    
    -- Metrics
    cost Decimal64(6),
    
    -- Fraud
    is_valid UInt8,
    fraud_score Float32,
    
    -- Processing metadata
    kafka_offset UInt64,
    processed_at DateTime DEFAULT now()
)
ENGINE = ReplicatedMergeTree('/clickhouse/tables/{shard}/click_events', '{replica}')
PARTITION BY toYYYYMMDD(event_time)  -- Daily partitions
ORDER BY (campaign_id, event_time, click_id)  -- Optimized for campaign queries
TTL event_time + INTERVAL 90 DAY TO VOLUME 'cold'  -- Move to cold storage
SETTINGS index_granularity = 8192;

-- Pre-aggregated minute-level metrics
CREATE TABLE click_aggregations_minute ON CLUSTER 'production'
(
    time_bucket DateTime,
    campaign_id UUID,
    ad_id UUID,
    publisher_id UUID,
    country LowCardinality(FixedString(2)),
    device_type LowCardinality(String),
    
    -- Metrics
    impressions AggregateFunction(sum, UInt64),
    clicks AggregateFunction(sum, UInt64),
    valid_clicks AggregateFunction(sum, UInt64),
    cost AggregateFunction(sum, Decimal64(6)),
    unique_users AggregateFunction(uniq, String),  -- HyperLogLog
    conversions AggregateFunction(sum, UInt64),
    conversion_value AggregateFunction(sum, Decimal64(6))
)
ENGINE = ReplicatedAggregatingMergeTree(
    '/clickhouse/tables/{shard}/click_agg_minute', '{replica}'
)
PARTITION BY toYYYYMM(time_bucket)
ORDER BY (campaign_id, time_bucket, publisher_id, country, device_type)
TTL time_bucket + INTERVAL 30 DAY DELETE;

-- Materialized view to populate aggregations
CREATE MATERIALIZED VIEW click_aggregations_minute_mv
TO click_aggregations_minute
AS SELECT
    toStartOfMinute(event_time) AS time_bucket,
    campaign_id,
    ad_id,
    publisher_id,
    country,
    device_type,
    sumState(toUInt64(1)) AS impressions,
    sumState(toUInt64(1)) AS clicks,
    sumState(toUInt64(is_valid)) AS valid_clicks,
    sumState(cost) AS cost,
    uniqState(user_id) AS unique_users,
    sumState(toUInt64(0)) AS conversions,  -- Updated via join
    sumState(toDecimal64(0, 6)) AS conversion_value
FROM click_events
GROUP BY time_bucket, campaign_id, ad_id, publisher_id, country, device_type;

-- Hourly rollup (from minute aggregations)
CREATE TABLE click_aggregations_hour ON CLUSTER 'production'
(
    time_bucket DateTime,
    campaign_id UUID,
    publisher_id UUID,
    country LowCardinality(FixedString(2)),
    device_type LowCardinality(String),
    
    clicks UInt64,
    valid_clicks UInt64,
    cost Decimal64(6),
    unique_users UInt64,
    conversions UInt64,
    conversion_value Decimal64(6)
)
ENGINE = ReplicatedSummingMergeTree(
    '/clickhouse/tables/{shard}/click_agg_hour', '{replica}'
)
PARTITION BY toYYYYMM(time_bucket)
ORDER BY (campaign_id, time_bucket, publisher_id, country, device_type)
TTL time_bucket + INTERVAL 365 DAY DELETE;
```

---

### 1.3 Data Tiering Strategy

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              DATA TIERING ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Timeline:
─────────
    Real-time           Hot              Warm               Cold               Archive
    (Redis)         (ClickHouse)     (ClickHouse)      (ClickHouse)           (S3)
    
    ◀── 0-24 hrs ──▶ ◀── 1-7 days ──▶ ◀── 7-30 days ──▶ ◀── 30-90 days ──▶ ◀── 90+ days
    
    ┌───────────┐   ┌───────────┐   ┌───────────┐   ┌───────────┐   ┌───────────┐
    │   NVMe    │   │   NVMe    │   │    SSD    │   │    HDD    │   │    S3     │
    │   SSD     │   │   SSD     │   │           │   │           │   │  Glacier  │
    │           │   │           │   │           │   │           │   │           │
    │ Latency:  │   │ Latency:  │   │ Latency:  │   │ Latency:  │   │ Latency:  │
    │   <1ms    │   │   <5ms    │   │  <20ms    │   │  <100ms   │   │  minutes  │
    │           │   │           │   │           │   │           │   │           │
    │ Cost:     │   │ Cost:     │   │ Cost:     │   │ Cost:     │   │ Cost:     │
    │ $$$$      │   │ $$$       │   │ $$        │   │ $         │   │ ¢         │
    └───────────┘   └───────────┘   └───────────┘   └───────────┘   └───────────┘
    
    Query Routing:
    ──────────────
    
    Dashboard widgets (last 5 min)    → Redis
    Real-time reports (last 24 hrs)   → Redis + ClickHouse Hot
    Weekly reports                    → ClickHouse Hot + Warm
    Monthly reports                   → ClickHouse Warm + Cold
    Historical analysis               → ClickHouse Cold + S3 (on-demand load)


STORAGE VOLUMES:
────────────────

┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  Tier      │ Data Age  │ Storage Type │ Size (Est.) │ Cost/GB/Mo │ Monthly Cost │ Queries  │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│  Hot       │  0-7 days │   NVMe SSD   │    7 TB     │   $0.17    │    $1,190    │   95%    │
│  Warm      │ 7-30 days │     SSD      │   23 TB     │   $0.10    │    $2,300    │    4%    │
│  Cold      │30-90 days │     HDD      │   60 TB     │   $0.02    │    $1,200    │   0.9%   │
│  Archive   │  90+ days │  S3 Glacier  │  300 TB     │   $0.004   │    $1,200    │   0.1%   │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│  TOTAL     │           │              │   390 TB    │            │    $5,890    │          │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Without tiering (all on SSD): 390 TB × $0.10 = $39,000/month
With tiering: $5,890/month
SAVINGS: $33,110/month (85% reduction!)
```

---

## 2. Distributed Counting & Deduplication

### 2.1 The Deduplication Problem

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              DEDUPLICATION SCENARIOS                                         │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Scenario 1: User Double-Click
─────────────────────────────
    User clicks ad twice in 100ms (accidental)
    
    Click 1: { click_id: A, impression_id: X, timestamp: 14:32:45.123 }
    Click 2: { click_id: B, impression_id: X, timestamp: 14:32:45.223 }
    
    Both are valid requests but should only charge once!

Scenario 2: Network Retry
─────────────────────────
    Click collector times out, client retries
    
    Click 1: { click_id: A, ... }  → Network timeout, no response
    Click 1: { click_id: A, ... }  → Retry with same click_id
    
    Both requests reach server - must deduplicate!

Scenario 3: Kafka Reprocessing
──────────────────────────────
    Consumer crashes after processing but before committing offset
    
    Batch 1: [click A, click B, click C]  → Processed
    Crash before offset commit
    Restart: [click A, click B, click C]  → Reprocessed (duplicates!)

Scenario 4: Click Fraud
───────────────────────
    Same user intentionally clicking multiple times
    
    Click 1: { user_id: U, ad_id: X, timestamp: 14:32:45 }
    Click 2: { user_id: U, ad_id: X, timestamp: 14:33:15 }  (30 sec later)
    Click 3: { user_id: U, ad_id: X, timestamp: 14:34:00 }  (45 sec later)
    
    Policy: Only first click per user+ad per 24 hours should count
```

---

### 2.2 Multi-Level Deduplication Strategy

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                        MULTI-LEVEL DEDUPLICATION                                             │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    ┌─────────────────────────────────────────────────────────────────────────────────────┐
    │                              LEVEL 1: CLICK COLLECTOR                                │
    │                           (Immediate Dedup - 30 seconds)                            │
    │                                                                                      │
    │  Purpose: Prevent double-clicks and network retries                                 │
    │  Key: impression_id                                                                 │
    │  Window: 30 seconds                                                                 │
    │  Storage: Local in-memory cache (LRU)                                              │
    │                                                                                      │
    │  if cache.contains(impression_id):                                                  │
    │      return cached_redirect  # Don't send to Kafka                                  │
    │  else:                                                                              │
    │      cache.put(impression_id, redirect_url, ttl=30s)                               │
    │      send_to_kafka(click_event)                                                    │
    │      return redirect_url                                                            │
    │                                                                                      │
    └─────────────────────────────────────────────────────────────────────────────────────┘
                                          │
                                          ▼
    ┌─────────────────────────────────────────────────────────────────────────────────────┐
    │                              LEVEL 2: STREAM PROCESSOR                               │
    │                           (Flink State - 5 minutes)                                  │
    │                                                                                      │
    │  Purpose: Deduplicate across collector instances                                    │
    │  Key: click_id                                                                      │
    │  Window: 5 minutes                                                                  │
    │  Storage: Flink RocksDB state with TTL                                             │
    │                                                                                      │
    │  // Flink keyed process function                                                   │
    │  if (!seenState.value()):                                                          │
    │      seenState.update(true)  # TTL will auto-expire                                │
    │      emit(click_event)                                                             │
    │  // else: duplicate, silently drop                                                 │
    │                                                                                      │
    └─────────────────────────────────────────────────────────────────────────────────────┘
                                          │
                                          ▼
    ┌─────────────────────────────────────────────────────────────────────────────────────┐
    │                              LEVEL 3: REDIS BLOOM FILTER                             │
    │                        (Distributed Dedup - 24 hours)                                │
    │                                                                                      │
    │  Purpose: Enforce one click per user+ad per 24 hours                               │
    │  Key: user_id + ad_id                                                               │
    │  Window: 24 hours                                                                   │
    │  Storage: Redis Bloom Filter (memory efficient)                                    │
    │                                                                                      │
    │  bloom_key = f"dedup:{date}:{ad_id}"                                               │
    │  if redis.bf_exists(bloom_key, user_id):                                           │
    │      mark_as_duplicate()                                                            │
    │  else:                                                                              │
    │      redis.bf_add(bloom_key, user_id)                                              │
    │      mark_as_valid()                                                                │
    │                                                                                      │
    └─────────────────────────────────────────────────────────────────────────────────────┘
                                          │
                                          ▼
    ┌─────────────────────────────────────────────────────────────────────────────────────┐
    │                              LEVEL 4: CLICKHOUSE                                     │
    │                           (Idempotent Upsert)                                        │
    │                                                                                      │
    │  Purpose: Final deduplication at storage level                                      │
    │  Key: click_id (primary key)                                                        │
    │  Storage: ClickHouse ReplacingMergeTree                                            │
    │                                                                                      │
    │  ReplacingMergeTree automatically deduplicates on merge                            │
    │  based on primary key (click_id)                                                   │
    │                                                                                      │
    │  Even if duplicate writes occur, final merged result                               │
    │  will have only one row per click_id                                               │
    │                                                                                      │
    └─────────────────────────────────────────────────────────────────────────────────────┘


DEDUPLICATION SUMMARY:
──────────────────────

Level │ Scope               │ Key              │ TTL        │ False Negative │ Storage
──────┼─────────────────────┼──────────────────┼────────────┼────────────────┼─────────────
  1   │ Single collector    │ impression_id    │ 30 sec     │ ~0%            │ Local memory
  2   │ All collectors      │ click_id         │ 5 min      │ ~0%            │ Flink state
  3   │ User+Ad policy      │ user_id+ad_id    │ 24 hours   │ ~0.01%*        │ Redis Bloom
  4   │ Storage             │ click_id         │ Forever    │ 0%             │ ClickHouse

* Bloom filter false positive rate, not false negative
```

---

### 2.3 Bloom Filter Implementation

```python
# Redis Bloom Filter for User+Ad Deduplication
import redis
from typing import Tuple

class ClickDeduplicator:
    """
    Multi-level deduplication for ad clicks.
    Uses Bloom Filters for memory-efficient user+ad dedup.
    """
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        
        # Bloom filter config
        self.BF_CAPACITY = 100_000_000      # 100M items per filter
        self.BF_ERROR_RATE = 0.0001         # 0.01% false positive rate
        # Memory: ~120 MB per bloom filter (per ad per day)
        
    def check_and_mark(
        self, 
        click_id: str,
        user_id: str, 
        ad_id: str,
        timestamp: int
    ) -> Tuple[bool, str]:
        """
        Check if click is duplicate and mark as seen.
        
        Returns: (is_duplicate: bool, reason: str)
        """
        date = self._timestamp_to_date(timestamp)
        
        # Level 1: Exact click_id dedup (using SET with NX)
        click_key = f"click:{click_id}"
        if not self.redis.set(click_key, "1", ex=300, nx=True):  # 5 min TTL
            return True, "duplicate_click_id"
        
        # Level 2: User+Ad dedup (using Bloom Filter)
        bloom_key = f"dedup:bf:{date}:{ad_id}"
        
        # Check if bloom filter exists, create if not
        if not self.redis.exists(bloom_key):
            self.redis.execute_command(
                'BF.RESERVE', bloom_key, 
                self.BF_ERROR_RATE, 
                self.BF_CAPACITY
            )
            self.redis.expire(bloom_key, 86400 * 2)  # 2 day TTL
        
        # Check and add atomically
        exists = self.redis.execute_command('BF.ADD', bloom_key, user_id)
        
        # BF.ADD returns 0 if item already existed (probably)
        if exists == 0:
            # Double-check with exact key for billing accuracy
            exact_key = f"dedup:exact:{date}:{ad_id}:{user_id}"
            if self.redis.exists(exact_key):
                return True, "duplicate_user_ad"
            else:
                # Bloom filter false positive - rare but possible
                self.redis.set(exact_key, "1", ex=86400)  # 24 hour TTL
                return False, "valid"
        else:
            # New click - mark in exact store for billing
            exact_key = f"dedup:exact:{date}:{ad_id}:{user_id}"
            self.redis.set(exact_key, "1", ex=86400)
            return False, "valid"
    
    def _timestamp_to_date(self, timestamp_ms: int) -> str:
        from datetime import datetime
        return datetime.utcfromtimestamp(timestamp_ms / 1000).strftime('%Y%m%d')


# Memory estimation for bloom filters
"""
Daily unique users per ad: ~50,000 (average)
Unique ads per day: ~100,000

Bloom filter per ad:
- Capacity: 100,000 users
- Error rate: 0.01%
- Size: ~120 KB per filter

Total memory for all bloom filters:
- 100,000 ads × 120 KB = 12 GB

Compare to exact storage:
- 100,000 ads × 50,000 users × 64 bytes = 320 GB

Memory savings: 96%!
"""
```

---

### 2.4 Exactly-Once Processing with Flink

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              EXACTLY-ONCE SEMANTICS                                          │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

The Problem: At-Least-Once Can Cause Double Counting
─────────────────────────────────────────────────────

    Kafka Consumer  ──▶  Process  ──▶  Write to DB  ──▶  Commit Offset
                              │              │
                              │              │
                              ▼              ▼
                           Success        Failure!
                              │              │
                              │              ▼
                              │        Consumer Restarts
                              │              │
                              │              ▼
                              │        Reprocesses from last
                              │        committed offset
                              │              │
                              └──────────────┘
                                      │
                                      ▼
                              DOUBLE PROCESSED!


Flink's Exactly-Once with Two-Phase Commit:
───────────────────────────────────────────

    ┌─────────────────────────────────────────────────────────────────────────────────────┐
    │                          CHECKPOINT CYCLE                                            │
    │                                                                                      │
    │  Barrier    Operator    Operator    Operator    Kafka Sink                         │
    │  ──────▶   ──────────▶ ──────────▶ ──────────▶ ────────────▶                       │
    │                                                                                      │
    │   t=0      t=1         t=2         t=3         t=4                                  │
    │                                                                                      │
    │  Phase 1: Pre-Commit                                                                │
    │  ─────────────────────                                                              │
    │  • Barrier flows through pipeline                                                   │
    │  • Each operator snapshots state to durable storage                                │
    │  • Kafka sink opens transaction, writes data                                        │
    │                                                                                      │
    │  Phase 2: Commit                                                                    │
    │  ────────────────────                                                               │
    │  • JobManager confirms all operators checkpointed                                  │
    │  • Kafka sink commits transaction                                                   │
    │  • Kafka consumer offset committed                                                  │
    │                                                                                      │
    │  If failure during Phase 1:                                                        │
    │  • All operators restore from previous checkpoint                                  │
    │  • Kafka transaction aborted (data not visible)                                    │
    │  • Consumer resumes from previous offset                                           │
    │  • No duplicates!                                                                   │
    │                                                                                      │
    │  If failure during Phase 2:                                                        │
    │  • Kafka transaction may be committed or aborted                                   │
    │  • On restart, Flink checks transaction status                                     │
    │  • Commits if pre-commit succeeded, aborts otherwise                               │
    │  • No duplicates!                                                                   │
    │                                                                                      │
    └─────────────────────────────────────────────────────────────────────────────────────┘
```

**Flink Exactly-Once Configuration:**

```java
public class ExactlyOnceClickProcessor {
    
    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();
        
        // Enable exactly-once checkpointing
        env.enableCheckpointing(60000, CheckpointingMode.EXACTLY_ONCE);
        env.getCheckpointConfig().setMinPauseBetweenCheckpoints(30000);
        env.getCheckpointConfig().setCheckpointTimeout(120000);
        env.getCheckpointConfig().setMaxConcurrentCheckpoints(1);
        env.getCheckpointConfig().setTolerableCheckpointFailureNumber(3);
        
        // Enable incremental checkpoints for RocksDB
        env.setStateBackend(new EmbeddedRocksDBStateBackend(true));
        env.getCheckpointConfig().setCheckpointStorage("s3://flink-checkpoints/");
        
        // Kafka source with exactly-once
        KafkaSource<ClickEvent> source = KafkaSource.<ClickEvent>builder()
            .setBootstrapServers("kafka:9092")
            .setTopics("clicks-validated")
            .setGroupId("click-aggregator")
            .setStartingOffsets(OffsetsInitializer.committedOffsets())
            .setValueOnlyDeserializer(new ClickEventDeserializer())
            .build();
        
        DataStream<ClickEvent> clicks = env.fromSource(
            source,
            WatermarkStrategy.forBoundedOutOfOrderness(Duration.ofSeconds(10)),
            "Kafka Source"
        );
        
        // Process clicks
        DataStream<ClickAggregation> aggregations = clicks
            .keyBy(click -> click.getCampaignId())
            .window(TumblingEventTimeWindows.of(Time.minutes(1)))
            .aggregate(new ClickAggregator());
        
        // Kafka sink with exactly-once (transactional producer)
        KafkaSink<ClickAggregation> kafkaSink = KafkaSink.<ClickAggregation>builder()
            .setBootstrapServers("kafka:9092")
            .setRecordSerializer(new ClickAggregationSerializer())
            .setDeliveryGuarantee(DeliveryGuarantee.EXACTLY_ONCE)  // Key setting!
            .setTransactionalIdPrefix("click-agg")
            .build();
        
        aggregations.sinkTo(kafkaSink);
        
        // ClickHouse sink with idempotent writes
        aggregations.addSink(new ClickHouseIdempotentSink());
        
        env.execute("Exactly-Once Click Aggregation");
    }
}
```

---

## 3. Unique User Counting with HyperLogLog

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              HYPERLOGLOG FOR UNIQUE COUNTING                                 │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

The Problem: Counting Unique Users is Expensive
────────────────────────────────────────────────

Exact Counting:
    Store all user_ids in memory/disk
    Memory for 100M unique users: 100M × 36 bytes = 3.6 GB per campaign per day!
    
    Total for 100K campaigns: 360 TB just for unique counting!


HyperLogLog Solution:
─────────────────────

    HyperLogLog is a probabilistic data structure that estimates cardinality
    with ~0.81% standard error using only 12 KB of memory!
    
    Memory for 100K campaigns: 100K × 12 KB = 1.2 GB total!
    
    Savings: 99.99%!

How It Works (Simplified):
──────────────────────────

    1. Hash each user_id to get uniform distribution
    2. Count leading zeros in binary representation
    3. More leading zeros = seen more unique values
    
    user_id          hash(user_id)                    leading zeros
    ─────────────    ────────────────────────────     ─────────────
    "user_123"   →   00001011010101010101010101   →   4 zeros
    "user_456"   →   00000001101010101010101010   →   7 zeros
    "user_789"   →   01010101010101010101010101   →   1 zero
    
    Max leading zeros seen: 7
    Estimated unique users: 2^7 = 128 (with corrections)


Accuracy:
─────────

    ┌─────────────────────────────────────────────────────────────────┐
    │   Actual Count   │   HLL Estimate   │   Error                   │
    ├─────────────────────────────────────────────────────────────────┤
    │       1,000      │      1,008       │   +0.8%                   │
    │      10,000      │      9,918       │   -0.8%                   │
    │     100,000      │    100,650       │   +0.6%                   │
    │   1,000,000      │    994,231       │   -0.6%                   │
    │  10,000,000      │  10,081,234      │   +0.8%                   │
    └─────────────────────────────────────────────────────────────────┘
    
    Standard error: 0.81% (using 16384 registers)
    
    For billing purposes: Use HLL for dashboards, exact count for invoices
```

**HyperLogLog in ClickHouse:**

```sql
-- Store HLL state in aggregation table
CREATE TABLE click_aggregations_with_hll
(
    time_bucket DateTime,
    campaign_id UUID,
    
    clicks UInt64,
    cost Decimal64(6),
    
    -- HLL for unique users - can be merged across rows!
    unique_users AggregateFunction(uniq, String)
)
ENGINE = AggregatingMergeTree()
ORDER BY (campaign_id, time_bucket);

-- Insert with HLL aggregation
INSERT INTO click_aggregations_with_hll
SELECT
    toStartOfMinute(event_time) AS time_bucket,
    campaign_id,
    count() AS clicks,
    sum(cost) AS cost,
    uniqState(user_id) AS unique_users  -- Creates HLL state
FROM click_events
WHERE event_time >= now() - INTERVAL 1 MINUTE
GROUP BY time_bucket, campaign_id;

-- Query with HLL merge (works across time ranges!)
SELECT
    campaign_id,
    sum(clicks) AS total_clicks,
    sum(cost) AS total_cost,
    uniqMerge(unique_users) AS unique_users  -- Merges HLL states!
FROM click_aggregations_with_hll
WHERE time_bucket >= now() - INTERVAL 7 DAY
GROUP BY campaign_id;

-- The magic: This query is FAST because:
-- 1. We're not scanning raw click events
-- 2. We're merging pre-computed HLL states
-- 3. Memory usage is constant regardless of data size
```

---

## 4. Performance Analysis

### Query Performance Comparison

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              QUERY PERFORMANCE COMPARISON                                    │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Query: Get clicks, cost, unique users for campaign over 7 days

PostgreSQL (Naive):
───────────────────
    SELECT 
        date_trunc('day', timestamp) as day,
        COUNT(*) as clicks,
        SUM(cost) as total_cost,
        COUNT(DISTINCT user_id) as unique_users
    FROM click_events
    WHERE campaign_id = 'cmp_123'
      AND timestamp >= NOW() - INTERVAL '7 days'
    GROUP BY 1;
    
    Execution time: 28,456 ms (28 seconds!)
    Rows scanned: 50,000,000
    Memory used: 4.2 GB (for DISTINCT)


ClickHouse with Pre-Aggregation + HLL:
──────────────────────────────────────
    SELECT
        toDate(time_bucket) AS day,
        sum(clicks) AS clicks,
        sum(cost) AS total_cost,
        uniqMerge(unique_users) AS unique_users
    FROM click_aggregations_with_hll
    WHERE campaign_id = 'cmp_123'
      AND time_bucket >= now() - INTERVAL 7 DAY
    GROUP BY day;
    
    Execution time: 12 ms (0.012 seconds!)
    Rows scanned: 10,080 (minute aggregations)
    Memory used: 48 KB


IMPROVEMENT:
────────────

    Latency:   28,456 ms  →  12 ms    = 2,371x faster!
    Rows:      50,000,000 →  10,080   = 4,960x fewer rows
    Memory:    4.2 GB     →  48 KB    = 89,600x less memory
```

---

## 5. Architecture Improvement

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                     ARCHITECTURE WITH OPTIMIZED STORAGE & COUNTING                           │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                              │
│     ┌──────────┐         ┌──────────┐                                                       │
│     │  Flink   │────────▶│  Kafka   │                                                       │
│     │ Pipeline │         │(validated)                                                       │
│     └──────────┘         └────┬─────┘                                                       │
│          │                    │                                                             │
│          │                    │                                                             │
│   ┌──────┴──────┐             │                                                             │
│   │ Dedup Layer │             │                                                             │
│   │             │◀────────────┘                                                             │
│   │ L1: Local   │                                                                           │
│   │ L2: Flink   │                                                                           │
│   │ L3: Redis BF│                                                                           │
│   └──────┬──────┘                                                                           │
│          │                                                                                  │
│          │ Exactly-Once                                                                     │
│          │                                                                                  │
│          ▼                                                                                  │
│   ┌────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                              DATA LAYER                                             │   │
│   │                                                                                     │   │
│   │   ┌─────────────┐    ┌─────────────────────────────────────────────────────────┐  │   │
│   │   │    Redis    │    │                   ClickHouse                             │  │   │
│   │   │             │    │                                                          │  │   │
│   │   │ • Real-time │    │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐ │  │   │
│   │   │   aggs      │    │  │   HOT    │  │   WARM   │  │   COLD   │  │  ARCHIVE │ │  │   │
│   │   │ • Bloom     │    │  │  0-7d    │  │  7-30d   │  │  30-90d  │  │   90d+   │ │  │   │
│   │   │   filters   │    │  │  NVMe    │  │   SSD    │  │   HDD    │  │    S3    │ │  │   │
│   │   │ • HLL       │    │  └──────────┘  └──────────┘  └──────────┘  └──────────┘ │  │   │
│   │   │   states    │    │                                                          │  │   │
│   │   └─────────────┘    │  Pre-aggregated + HLL for unique users                  │  │   │
│   │                      └─────────────────────────────────────────────────────────┘  │   │
│   │                                                                                     │   │
│   └────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Metrics After Storage Optimization

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Query Latency (7 day) | 28 sec | 12 ms | **2,371x** |
| Unique User Memory | 3.6 GB/campaign | 12 KB/campaign | **300,000x** |
| Storage Cost | $39K/mo | $5.9K/mo | **85% savings** |
| Duplicate Rate | 5% | 0.01% | **500x** |
| Data Accuracy | ~95% | 99.99% | **Billing-ready** |

---

## What's Next

The next document presents the **Final HLD** with:
- Complete architecture diagram
- All optimizations integrated
- Production deployment considerations
- Technology stack summary

[Next: Final HLD →](./08-final-hld.md)

---

[← Previous: Fraud Detection](./06-deep-dive-fraud.md) | [Next: Final HLD →](./08-final-hld.md)

