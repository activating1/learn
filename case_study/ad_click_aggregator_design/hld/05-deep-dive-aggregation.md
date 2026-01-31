# 🔄 Deep Dive: Lambda Architecture & Real-time Aggregation

[← Previous: Ingestion](./04-deep-dive-ingestion.md) | [Next: Fraud Detection →](./06-deep-dive-fraud.md)

---

## Problems Addressed

| Problem ID | Description | Current Impact |
|------------|-------------|----------------|
| P4 | 5-minute aggregation lag | Stale dashboard data |
| P5 | Slow analytical queries | 5-30 seconds per query |
| P9 | Lost clicks on failures | Inaccurate billing |

---

## 1. The Concept: Lambda Architecture

Lambda Architecture is a data processing pattern that handles both real-time and batch processing. It consists of three layers:

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              LAMBDA ARCHITECTURE OVERVIEW                                    │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

                              ┌─────────────────────────────────┐
                              │         DATA SOURCE             │
                              │      (Click Events)             │
                              └───────────────┬─────────────────┘
                                              │
                              ┌───────────────┴───────────────┐
                              ▼                               ▼
                    ┌─────────────────┐             ┌─────────────────┐
                    │  SPEED LAYER    │             │  BATCH LAYER    │
                    │  (Real-time)    │             │  (Historical)   │
                    │                 │             │                 │
                    │ • Stream        │             │ • Batch jobs    │
                    │   Processing    │             │ • Complete      │
                    │ • Low latency   │             │   recomputation │
                    │ • Approximate   │             │ • Accurate      │
                    │   counts        │             │   counts        │
                    │                 │             │                 │
                    │ Flink/Spark     │             │ Spark/Hadoop    │
                    │ Streaming       │             │ Batch           │
                    └────────┬────────┘             └────────┬────────┘
                             │                               │
                             │     Real-time Views           │     Batch Views
                             │                               │
                             ▼                               ▼
                    ┌─────────────────┐             ┌─────────────────┐
                    │     Redis       │             │   ClickHouse    │
                    │  (Last 24 hrs)  │             │   (All Data)    │
                    └────────┬────────┘             └────────┬────────┘
                             │                               │
                             └───────────────┬───────────────┘
                                             │
                                             ▼
                              ┌─────────────────────────────────┐
                              │        SERVING LAYER            │
                              │  (Merge real-time + batch)      │
                              │                                 │
                              │  Query t < 24h: Redis           │
                              │  Query t > 24h: ClickHouse      │
                              │  Query spanning: Merge both     │
                              └─────────────────────────────────┘
                                              │
                                              ▼
                              ┌─────────────────────────────────┐
                              │         API / Dashboard         │
                              └─────────────────────────────────┘
```

**Why Lambda Architecture?**

| Layer | Strength | Weakness | When to Use |
|-------|----------|----------|-------------|
| **Speed** | Low latency (<1 sec) | May have approximations | Real-time dashboards |
| **Batch** | 100% accurate | High latency (hours) | Billing, auditing |
| **Serving** | Combines both | Complexity | Production systems |

---

## 2. Naive Approach (What We Had)

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              NAIVE: CRON-BASED AGGREGATION                                   │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Timeline:
─────────
t=0min      t=5min      t=10min     t=15min     t=20min
    │           │           │           │           │
    │  Events   │  Events   │  Events   │  Events   │
    │  happen   │  happen   │  happen   │  happen   │
    │           │           │           │           │
    │           ▼           │           ▼           │
    │       ┌───────┐       │       ┌───────┐       │
    │       │ Cron  │       │       │ Cron  │       │
    │       │ Runs  │       │       │ Runs  │       │
    │       └───────┘       │       └───────┘       │
    │                       │                       │
    └───────────────────────┴───────────────────────┘
                    │
                    ▼
    Problem: Dashboard shows 5-10 minute old data!
    
    
Query Pattern:
──────────────
SELECT 
    date_trunc('minute', timestamp) as bucket,
    campaign_id,
    COUNT(*) as clicks
FROM click_events
WHERE timestamp > NOW() - INTERVAL '5 minutes'
GROUP BY 1, 2;

    This query:
    • Scans 5 minutes of data (~1.5M rows)
    • Takes ~30 seconds at peak traffic
    • Blocks the database
    • Can't keep up with insert load
```

---

## 3. Optimized Solution: Stream Processing with Flink

### 3.1 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                        STREAM PROCESSING ARCHITECTURE                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                   KAFKA CLUSTER                                              │
│                                                                                              │
│    ┌────────────┐     ┌────────────┐     ┌────────────┐                                    │
│    │clicks-raw  │     │clicks-valid│     │clicks-agg  │                                    │
│    │  (input)   │     │(validated) │     │ (output)   │                                    │
│    └─────┬──────┘     └─────┬──────┘     └─────┬──────┘                                    │
│          │                  │                  │                                            │
└──────────┼──────────────────┼──────────────────┼────────────────────────────────────────────┘
           │                  │                  │
           ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                               APACHE FLINK CLUSTER                                           │
│                                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │                              JOB: Click Aggregator                                   │   │
│  │                                                                                      │   │
│  │  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐     │   │
│  │  │  Source  │───▶│  Dedup   │───▶│  Filter  │───▶│ KeyedBy  │───▶│ Tumbling │     │   │
│  │  │ (Kafka)  │    │  Filter  │    │ (Fraud)  │    │ campaign │    │ Window   │     │   │
│  │  └──────────┘    └──────────┘    └──────────┘    └──────────┘    │(1 minute)│     │   │
│  │                                                                   └────┬─────┘     │   │
│  │                                                                        │           │   │
│  │                                                  ┌─────────────────────┤           │   │
│  │                                                  ▼                     ▼           │   │
│  │                                            ┌──────────┐         ┌──────────┐       │   │
│  │                                            │Aggregate │         │Aggregate │       │   │
│  │                                            │ (count,  │         │ (count,  │       │   │
│  │                                            │  sum)    │         │  HLL)    │       │   │
│  │                                            └────┬─────┘         └────┬─────┘       │   │
│  │                                                 │                    │             │   │
│  │                                                 └────────┬───────────┘             │   │
│  │                                                          ▼                         │   │
│  │                                                    ┌──────────┐                    │   │
│  │                                                    │  Sink    │                    │   │
│  │                                                    │(Multi)   │                    │   │
│  │                                                    └──────────┘                    │   │
│  │                                                          │                         │   │
│  └──────────────────────────────────────────────────────────┼─────────────────────────┘   │
│                                                              │                             │
└──────────────────────────────────────────────────────────────┼─────────────────────────────┘
                                                               │
                              ┌────────────────────────────────┼────────────────────────────┐
                              │                                │                            │
                              ▼                                ▼                            ▼
                    ┌─────────────────┐              ┌─────────────────┐          ┌─────────────────┐
                    │     Redis       │              │   ClickHouse    │          │   Kafka Topic   │
                    │  (Real-time)    │              │   (Analytics)   │          │  (Downstream)   │
                    │                 │              │                 │          │                 │
                    │ Key: campaign:  │              │ Table:          │          │ Topic:          │
                    │   minute:metric │              │ click_aggregates│          │ clicks-agg      │
                    └─────────────────┘              └─────────────────┘          └─────────────────┘
```

### 3.2 Flink Job Implementation

```java
// Flink Click Aggregation Job
public class ClickAggregationJob {
    
    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();
        
        // Enable exactly-once checkpointing
        env.enableCheckpointing(60000);  // 1 minute
        env.getCheckpointConfig().setCheckpointingMode(CheckpointingMode.EXACTLY_ONCE);
        env.getCheckpointConfig().setMinPauseBetweenCheckpoints(30000);
        
        // Kafka source
        KafkaSource<ClickEvent> source = KafkaSource.<ClickEvent>builder()
            .setBootstrapServers("kafka:9092")
            .setTopics("clicks-raw")
            .setGroupId("click-aggregator")
            .setStartingOffsets(OffsetsInitializer.committedOffsets())
            .setValueOnlyDeserializer(new ClickEventDeserializer())
            .build();
        
        DataStream<ClickEvent> clicks = env.fromSource(
            source, 
            WatermarkStrategy.<ClickEvent>forBoundedOutOfOrderness(Duration.ofSeconds(10))
                .withTimestampAssigner((event, ts) -> event.getTimestamp()),
            "Kafka Source"
        );
        
        // Deduplication with state
        DataStream<ClickEvent> dedupedClicks = clicks
            .keyBy(click -> click.getImpressionId())
            .process(new DeduplicationFunction())
            .name("Deduplication");
        
        // Filter fraud clicks
        DataStream<ClickEvent> validClicks = dedupedClicks
            .filter(click -> !click.isFraud())
            .name("Fraud Filter");
        
        // Tumbling window aggregation - 1 minute windows
        DataStream<ClickAggregation> minuteAggregations = validClicks
            .keyBy(click -> new AggKey(
                click.getCampaignId(),
                click.getPublisherId(),
                click.getCountry(),
                click.getDeviceType()
            ))
            .window(TumblingEventTimeWindows.of(Time.minutes(1)))
            .aggregate(
                new ClickAggregator(),    // Aggregation logic
                new AggregationWindowFunction()  // Add window metadata
            )
            .name("Minute Aggregation");
        
        // Sink to Redis (real-time)
        minuteAggregations.addSink(new RedisSink<>(redisConfig, new RedisAggMapper()))
            .name("Redis Sink");
        
        // Sink to ClickHouse (analytics)
        minuteAggregations.addSink(new ClickHouseSink<>(chConfig))
            .name("ClickHouse Sink");
        
        env.execute("Click Aggregation Job");
    }
}

// Aggregation Function
public class ClickAggregator implements AggregateFunction<ClickEvent, ClickAccumulator, ClickAggregation> {
    
    @Override
    public ClickAccumulator createAccumulator() {
        return new ClickAccumulator();
    }
    
    @Override
    public ClickAccumulator add(ClickEvent click, ClickAccumulator acc) {
        acc.incrementClicks();
        acc.addCost(click.getCost());
        acc.addUser(click.getUserId());  // HyperLogLog for unique users
        if (click.hasConversion()) {
            acc.incrementConversions();
            acc.addConversionValue(click.getConversionValue());
        }
        return acc;
    }
    
    @Override
    public ClickAggregation getResult(ClickAccumulator acc) {
        return new ClickAggregation(
            acc.getClickCount(),
            acc.getTotalCost(),
            acc.getUniqueUserCount(),  // HLL estimate
            acc.getConversionCount(),
            acc.getConversionValue()
        );
    }
    
    @Override
    public ClickAccumulator merge(ClickAccumulator a, ClickAccumulator b) {
        return a.merge(b);  // For session windows or parallel processing
    }
}

// Deduplication with TTL state
public class DeduplicationFunction extends KeyedProcessFunction<String, ClickEvent, ClickEvent> {
    
    private ValueState<Boolean> seenState;
    
    @Override
    public void open(Configuration parameters) {
        ValueStateDescriptor<Boolean> descriptor = new ValueStateDescriptor<>(
            "seen",
            Boolean.class
        );
        // State TTL - auto-expire after 30 seconds
        StateTtlConfig ttlConfig = StateTtlConfig
            .newBuilder(Time.seconds(30))
            .setUpdateType(StateTtlConfig.UpdateType.OnCreateAndWrite)
            .setStateVisibility(StateTtlConfig.StateVisibility.NeverReturnExpired)
            .build();
        descriptor.enableTimeToLive(ttlConfig);
        seenState = getRuntimeContext().getState(descriptor);
    }
    
    @Override
    public void processElement(ClickEvent click, Context ctx, Collector<ClickEvent> out) throws Exception {
        Boolean seen = seenState.value();
        if (seen == null || !seen) {
            seenState.update(true);
            out.collect(click);
        }
        // Duplicate click - silently drop
    }
}
```

---

### 3.3 Redis Data Model for Real-time

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              REDIS DATA MODEL                                                │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Key Pattern:
────────────
    agg:{granularity}:{timestamp}:{campaign_id}:{dimension}

Examples:
─────────
    agg:min:2024071514:32:cmp_123:US:mobile     → {clicks: 1523, cost: 761.50, ...}
    agg:min:2024071514:33:cmp_123:US:mobile     → {clicks: 1456, cost: 728.00, ...}
    agg:hour:2024071514:cmp_123:US              → {clicks: 45678, cost: 22839.00, ...}
    agg:day:20240715:cmp_123                    → {clicks: 234567, cost: 117283.50, ...}

Data Structure (Hash):
──────────────────────
    HSET agg:min:2024071514:32:cmp_123:US:mobile
        clicks 1523
        valid_clicks 1489
        fraud_clicks 34
        cost 761.50
        unique_users 1234    # HLL serialized
        conversions 47
        conv_value 2350.00

TTL Strategy:
─────────────
    Minute aggregations: 24 hours TTL
    Hour aggregations:   7 days TTL
    Day aggregations:    30 days TTL
    
    After TTL, queries fall back to ClickHouse
```

**Redis Query Pattern:**

```python
# Real-time aggregation query
class RealtimeAggregator:
    def __init__(self, redis_client):
        self.redis = redis_client
    
    def get_campaign_metrics(
        self, 
        campaign_id: str, 
        start_time: datetime, 
        end_time: datetime,
        granularity: str = 'minute'
    ) -> List[dict]:
        """
        Query real-time aggregations from Redis
        Falls back to ClickHouse for data older than 24 hours
        """
        results = []
        
        # Generate all time buckets
        current = start_time
        while current < end_time:
            if granularity == 'minute':
                key_suffix = current.strftime('%Y%m%d%H:%M')
                current += timedelta(minutes=1)
            elif granularity == 'hour':
                key_suffix = current.strftime('%Y%m%d%H')
                current += timedelta(hours=1)
            
            # Get all dimension combinations for this time bucket
            pattern = f"agg:{granularity[:3]}:{key_suffix}:{campaign_id}:*"
            keys = self.redis.scan_iter(pattern)
            
            bucket_total = {'time': key_suffix, 'clicks': 0, 'cost': 0.0}
            
            for key in keys:
                data = self.redis.hgetall(key)
                bucket_total['clicks'] += int(data.get('clicks', 0))
                bucket_total['cost'] += float(data.get('cost', 0))
            
            results.append(bucket_total)
        
        return results
    
    def get_realtime_totals(self, campaign_id: str, window_minutes: int = 5) -> dict:
        """
        Get real-time totals for the last N minutes
        Optimized for dashboard widgets
        """
        pipeline = self.redis.pipeline()
        
        now = datetime.utcnow()
        for i in range(window_minutes):
            ts = now - timedelta(minutes=i)
            key_suffix = ts.strftime('%Y%m%d%H:%M')
            pattern = f"agg:min:{key_suffix}:{campaign_id}:*"
            
            # Use SCAN to find matching keys
            for key in self.redis.scan_iter(pattern):
                pipeline.hgetall(key)
        
        results = pipeline.execute()
        
        totals = {
            'clicks': 0,
            'cost': 0.0,
            'unique_users': HyperLogLog(),  # Merge HLLs
            'conversions': 0
        }
        
        for data in results:
            if data:
                totals['clicks'] += int(data.get('clicks', 0))
                totals['cost'] += float(data.get('cost', 0))
                totals['conversions'] += int(data.get('conversions', 0))
                if 'unique_users' in data:
                    totals['unique_users'].merge(deserialize_hll(data['unique_users']))
        
        totals['unique_users'] = totals['unique_users'].count()
        return totals
```

---

### 3.4 ClickHouse Table Design

```sql
-- ClickHouse table for aggregated data
CREATE TABLE click_aggregations ON CLUSTER 'production'
(
    -- Time dimension
    time_bucket DateTime,
    granularity Enum8('minute' = 1, 'hour' = 2, 'day' = 3),
    
    -- Dimensions
    campaign_id UUID,
    ad_id Nullable(UUID),
    publisher_id UUID,
    country LowCardinality(String),
    device_type LowCardinality(String),
    
    -- Metrics
    impression_count UInt64,
    click_count UInt64,
    valid_click_count UInt64,
    fraud_click_count UInt64,
    total_cost Decimal(18, 6),
    unique_users AggregateFunction(uniq, String),  -- HyperLogLog
    conversion_count UInt64,
    conversion_value Decimal(18, 6),
    
    -- Metadata
    created_at DateTime DEFAULT now()
)
ENGINE = ReplicatedReplacingMergeTree('/clickhouse/tables/{shard}/click_aggregations', '{replica}', created_at)
PARTITION BY toYYYYMM(time_bucket)
ORDER BY (granularity, time_bucket, campaign_id, publisher_id, country, device_type)
TTL time_bucket + INTERVAL 90 DAY DELETE
SETTINGS index_granularity = 8192;

-- Materialized view for hourly rollups
CREATE MATERIALIZED VIEW click_aggregations_hourly
ENGINE = ReplicatedSummingMergeTree('/clickhouse/tables/{shard}/click_agg_hourly', '{replica}')
PARTITION BY toYYYYMM(time_bucket)
ORDER BY (time_bucket, campaign_id, publisher_id, country)
AS
SELECT
    toStartOfHour(time_bucket) AS time_bucket,
    'hour' AS granularity,
    campaign_id,
    publisher_id,
    country,
    sum(click_count) AS click_count,
    sum(valid_click_count) AS valid_click_count,
    sum(total_cost) AS total_cost,
    uniqMerge(unique_users) AS unique_users,
    sum(conversion_count) AS conversion_count,
    sum(conversion_value) AS conversion_value
FROM click_aggregations
WHERE granularity = 'minute'
GROUP BY time_bucket, campaign_id, publisher_id, country;
```

---

## 4. Handling Late Events

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              LATE EVENT HANDLING                                             │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Problem:
────────
Events may arrive out of order due to:
- Network delays
- Mobile app buffering
- Retry mechanisms

Timeline:
─────────
    Window [14:00 - 14:01)     Window [14:01 - 14:02)
          │                          │
    ──────┼──────────────────────────┼──────────────────────▶ time
          │                          │
    Event A (14:00:30)               │
    arrives at 14:00:35              │
    ✓ In window                      │
                                     │
    Event B (14:00:45)               │
    arrives at 14:02:00              │
    ✗ Late! Window closed            │
    
Solution: Allowed Lateness + Side Output
────────────────────────────────────────

    ┌─────────────────────────────────────────────────────────────────────┐
    │                     Flink Late Event Handling                        │
    │                                                                      │
    │  1. Set watermark with bounded out-of-orderness (10 seconds)        │
    │  2. Allow additional lateness (5 minutes)                           │
    │  3. Route very late events to side output                           │
    │                                                                      │
    │  ┌──────────────────────────────────────────────────────────────┐  │
    │  │                                                               │  │
    │  │    Event Time       Watermark        Window End               │  │
    │  │        │               │                  │                   │  │
    │  │    ────┼───────────────┼──────────────────┼────▶             │  │
    │  │        │   10s buffer  │     Allowed      │                   │  │
    │  │        │               │    Lateness      │                   │  │
    │  │        │               │    (5 min)       │                   │  │
    │  │        │               │                  │                   │  │
    │  │  Events in this range still processed                        │  │
    │  │  (updates previous aggregation)                               │  │
    │  │                                                               │  │
    │  └──────────────────────────────────────────────────────────────┘  │
    │                                                                      │
    └─────────────────────────────────────────────────────────────────────┘
```

**Flink Late Event Configuration:**

```java
DataStream<ClickAggregation> aggregations = validClicks
    .keyBy(click -> click.getCampaignId())
    .window(TumblingEventTimeWindows.of(Time.minutes(1)))
    .allowedLateness(Time.minutes(5))  // Process late events up to 5 min
    .sideOutputLateData(lateEventsTag)  // Route very late to side output
    .aggregate(new ClickAggregator(), new AggregationWindowFunction());

// Handle very late events separately
DataStream<ClickEvent> veryLateEvents = aggregations.getSideOutput(lateEventsTag);
veryLateEvents.addSink(new LateEventHandler());  // Write to special table for reconciliation
```

---

## 5. Batch Reconciliation

Even with late event handling, we need periodic batch reconciliation:

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              BATCH RECONCILIATION                                            │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Why Reconciliation?
───────────────────
1. Stream processing may have approximations (HyperLogLog)
2. Some events may be lost in extreme edge cases
3. Need accurate numbers for billing
4. Compliance requires audit trail

Process:
────────
    ┌─────────────┐                                        ┌─────────────┐
    │   Nightly   │                                        │   Weekly    │
    │ Batch Job   │                                        │ Batch Job   │
    │  (T+1 day)  │                                        │  (T+7 days) │
    └──────┬──────┘                                        └──────┬──────┘
           │                                                      │
           ▼                                                      ▼
    ┌─────────────────────────────────────────────┐    ┌─────────────────┐
    │  Recompute yesterday's aggregations from    │    │  Full recompute │
    │  raw events in ClickHouse                   │    │  for billing    │
    │                                             │    │  reconciliation │
    │  Compare with streaming aggregations        │    │                 │
    │  If diff > 0.1%, alert and update           │    │  Output: CSV    │
    │                                             │    │  for finance    │
    └─────────────────────────────────────────────┘    └─────────────────┘

Spark Batch Job:
────────────────
```

```python
# Daily reconciliation job (Spark)
from pyspark.sql import SparkSession
from pyspark.sql.functions import *

def run_daily_reconciliation(date: str):
    spark = SparkSession.builder \
        .appName("ClickReconciliation") \
        .config("spark.sql.catalog.clickhouse", "com.clickhouse.spark.ClickHouseCatalog") \
        .getOrCreate()
    
    # Read raw events for the date
    raw_events = spark.read \
        .format("clickhouse") \
        .option("table", "click_events") \
        .load() \
        .filter(f"toDate(timestamp) = '{date}'")
    
    # Compute accurate aggregations
    accurate_aggs = raw_events \
        .groupBy(
            date_trunc("minute", col("timestamp")).alias("time_bucket"),
            col("campaign_id"),
            col("publisher_id"),
            col("country"),
            col("device_type")
        ) \
        .agg(
            count("*").alias("click_count_accurate"),
            countDistinct("user_id").alias("unique_users_accurate"),
            sum("cost").alias("total_cost_accurate")
        )
    
    # Read streaming aggregations
    streaming_aggs = spark.read \
        .format("clickhouse") \
        .option("table", "click_aggregations") \
        .load() \
        .filter(f"toDate(time_bucket) = '{date}'")
    
    # Compare
    comparison = accurate_aggs.join(
        streaming_aggs,
        ["time_bucket", "campaign_id", "publisher_id", "country", "device_type"],
        "outer"
    ).withColumn(
        "click_diff", 
        abs(col("click_count_accurate") - col("click_count")) / col("click_count_accurate")
    ).withColumn(
        "cost_diff",
        abs(col("total_cost_accurate") - col("total_cost")) / col("total_cost_accurate")
    )
    
    # Find discrepancies > 0.1%
    discrepancies = comparison.filter(
        (col("click_diff") > 0.001) | (col("cost_diff") > 0.001)
    )
    
    if discrepancies.count() > 0:
        # Alert and fix
        discrepancies.write \
            .format("clickhouse") \
            .option("table", "aggregation_discrepancies") \
            .mode("append") \
            .save()
        
        send_alert(f"Found {discrepancies.count()} aggregation discrepancies for {date}")
        
        # Update with accurate values
        accurate_aggs.write \
            .format("clickhouse") \
            .option("table", "click_aggregations") \
            .mode("overwrite") \
            .option("replaceWhere", f"toDate(time_bucket) = '{date}'") \
            .save()
    
    spark.stop()
```

---

## 6. Performance Analysis

### Latency Comparison

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              DATA FRESHNESS COMPARISON                                       │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  NAIVE (Cron-based):                                                                        │
│  ───────────────────                                                                        │
│                                                                                              │
│  Event → DB Insert → Cron (5 min) → Dashboard                                               │
│    │         │           │              │                                                   │
│    │         │           │              │                                                   │
│    └─────────┴───────────┴──────────────┘                                                   │
│           Latency: 5-10 minutes                                                             │
│                                                                                              │
│  OPTIMIZED (Stream Processing):                                                             │
│  ──────────────────────────────                                                             │
│                                                                                              │
│  Event → Kafka → Flink (window) → Redis → Dashboard                                        │
│    │       │         │             │          │                                             │
│    │       │         │             │          │                                             │
│    └───────┴─────────┴─────────────┴──────────┘                                             │
│           Latency: 1-2 seconds (window end)                                                 │
│                                                                                              │
│  IMPROVEMENT: 300x faster data freshness!                                                   │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Query Performance

| Query Type | Naive (PostgreSQL) | Optimized | Improvement |
|------------|-------------------|-----------|-------------|
| Last 5 min totals | 30 sec | 5 ms | **6000x** |
| Last 24 hr by hour | 2 min | 50 ms | **2400x** |
| Last 7 days by day | 10 min | 200 ms | **3000x** |
| Campaign comparison | 5 min | 100 ms | **3000x** |

---

## 7. Architecture Improvement

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              ARCHITECTURE WITH LAMBDA                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                              │
│     ┌──────────┐         ┌──────────┐                                                       │
│     │  Click   │────────▶│  Kafka   │                                                       │
│     │Collectors│         │ Cluster  │                                                       │
│     └──────────┘         └────┬─────┘                                                       │
│                               │                                                             │
│                    ┌──────────┴──────────┐                                                  │
│                    │                     │                                                  │
│                    ▼                     ▼                                                  │
│           ┌────────────────┐    ┌────────────────┐                                         │
│           │  SPEED LAYER   │    │  BATCH LAYER   │                                         │
│           │                │    │                │                                         │
│           │  Apache Flink  │    │  Spark Batch   │                                         │
│           │  (Real-time)   │    │   (Nightly)    │                                         │
│           │                │    │                │                                         │
│           └───────┬────────┘    └───────┬────────┘                                         │
│                   │                     │                                                  │
│          ┌────────┴────────┐            │                                                  │
│          │                 │            │                                                  │
│          ▼                 ▼            ▼                                                  │
│    ┌──────────┐     ┌──────────┐  ┌──────────┐                                            │
│    │  Redis   │     │ClickHouse│  │ClickHouse│                                            │
│    │(Hot Data)│     │(Recent)  │  │(Archive) │                                            │
│    │ <24 hrs  │     │ <90 days │  │  >90 days│                                            │
│    └────┬─────┘     └────┬─────┘  └────┬─────┘                                            │
│         │                │             │                                                  │
│         └────────────────┼─────────────┘                                                  │
│                          │                                                                │
│                          ▼                                                                │
│                 ┌────────────────┐                                                        │
│                 │ SERVING LAYER  │                                                        │
│                 │                │                                                        │
│                 │ Query Router   │                                                        │
│                 │ - t < 24h: Redis                                                        │
│                 │ - t > 24h: ClickHouse                                                   │
│                 │ - Spanning: Merge                                                       │
│                 │                │                                                        │
│                 └────────────────┘                                                        │
│                          │                                                                │
│                          ▼                                                                │
│                 ┌────────────────┐                                                        │
│                 │   Query API    │                                                        │
│                 └────────────────┘                                                        │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Metrics After Lambda Architecture

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Data Freshness | 5-10 min | 1-2 sec | **300x** |
| Query P99 Latency | 30 sec | 50 ms | **600x** |
| Max Query Volume | 10 QPS | 10,000 QPS | **1000x** |
| Accuracy | 99% (cron issues) | 99.99% (reconciled) | **100x** |
| Scalability | Vertical only | Horizontal | **Unlimited** |

---

## What's Next

The next deep dive covers **Fraud Detection Pipeline**, addressing:
- Real-time fraud scoring
- ML-based detection
- Click farm identification
- Protecting advertiser spend

[Next: Fraud Detection →](./06-deep-dive-fraud.md)

---

[← Previous: Ingestion](./04-deep-dive-ingestion.md) | [Next: Fraud Detection →](./06-deep-dive-fraud.md)

