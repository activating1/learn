# ⚡ Deep Dive: High-Throughput Click Ingestion

[← Previous: Basic HLD](./03-basic-hld.md) | [Next: Lambda Architecture →](./05-deep-dive-aggregation.md)

---

## Problems Addressed

| Problem ID | Description | Current Impact |
|------------|-------------|----------------|
| P1 | Synchronous DB writes | 100-200ms latency |
| P2 | Single database bottleneck | Max 10K writes/sec |
| P10 | No backpressure handling | System crashes under load |

---

## 1. The Concept

**High-Throughput Ingestion** decouples the act of receiving data from processing it. Instead of synchronously writing to a database, we:

1. **Accept** the click with minimal validation
2. **Acknowledge** immediately (fire-and-forget)
3. **Buffer** in a durable message queue
4. **Process** asynchronously at our own pace

This pattern is essential when:
- Write throughput exceeds database capacity
- Latency requirements are strict (< 20ms)
- Traffic has significant spikes
- Durability is required (can't lose events)

---

## 2. Naive Approach (What We Had)

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              NAIVE: SYNCHRONOUS WRITE PATH                                   │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    User Click                                                      Redirect
        │                                                               ▲
        │                                                               │
        ▼                                                               │
    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │  Edge   │────▶│  Load   │────▶│   API   │────▶│Postgres │────▶│ Return  │
    │   CDN   │     │Balancer │     │ Server  │     │ INSERT  │     │  302    │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘     └─────────┘
         │               │               │               │               │
         │               │               │               │               │
         ▼               ▼               ▼               ▼               ▼
      ~10ms           ~5ms           ~20ms          ~80ms           ~5ms
      
                                TOTAL: ~120ms ❌
                                
PROBLEMS:
─────────
1. API server WAITS for PostgreSQL commit
2. PostgreSQL fsync adds ~10-50ms per write
3. Connection pool exhausted under load (max 500 connections)
4. Database failure = user sees error
5. No way to absorb traffic spikes
```

**Naive Code:**
```javascript
// BLOCKING - Bad for performance
app.get('/track/click', async (req, res) => {
    const clickData = parseClickParams(req);
    
    // Validate
    if (!validateSignature(clickData)) {
        return res.status(400).send('Invalid');
    }
    
    // BLOCKING: Wait for database insert
    const result = await db.query(`
        INSERT INTO click_events (...)
        VALUES (...)
        RETURNING id
    `);  // ⏱️ 50-100ms blocking here!
    
    // Only now can we redirect
    res.redirect(302, getLandingUrl(clickData, result.id));
});
```

---

## 3. Optimized Solution: Async Ingestion with Kafka

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                            OPTIMIZED: ASYNC WRITE PATH                                       │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    User Click                                              Redirect
        │                                                      ▲
        │                                                      │
        ▼                                                      │
    ┌─────────┐     ┌─────────┐     ┌─────────┐          ┌─────────┐
    │  Edge   │────▶│  Load   │────▶│  Click  │─────────▶│ Return  │
    │   CDN   │     │Balancer │     │Collector│          │  302    │
    └─────────┘     └─────────┘     └─────────┘          └─────────┘
         │               │               │                    │
         ▼               ▼               │                    ▼
      ~10ms           ~2ms              │                  ~2ms
                                        │
                              Fire & Forget (async)
                                        │
                                        ▼
                              ┌─────────────────┐
                              │     KAFKA       │
                              │  Click Topic    │
                              │                 │
                              │  Partitions: 64 │
                              │  Replicas: 3    │
                              └────────┬────────┘
                                       │
                                       │ Async (independent)
                                       ▼
                              ┌─────────────────────────────────────────────────────────┐
                              │                STREAM PROCESSORS                         │
                              │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐   │
                              │  │Consumer │  │Consumer │  │Consumer │  │Consumer │   │
                              │  │ Group 1 │  │ Group 1 │  │ Group 1 │  │ Group 1 │   │
                              │  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘   │
                              │       │            │            │            │         │
                              │       └────────────┼────────────┼────────────┘         │
                              │                    │            │                      │
                              │                    ▼            ▼                      │
                              │             ┌──────────┐  ┌──────────┐                │
                              │             │ClickHouse│  │  Redis   │                │
                              │             │(Analytics)│  │(Real-time)│               │
                              │             └──────────┘  └──────────┘                │
                              └─────────────────────────────────────────────────────────┘
                              
TOTAL USER-FACING LATENCY: ~14ms ✓
```

---

## 4. Component Design

### 4.1 Click Collector Service

Stateless service that accepts clicks with minimal processing:

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              CLICK COLLECTOR SERVICE                                         │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  RESPONSIBILITIES:                                                                           │
│  ├── Validate request signature (HMAC)                                                      │
│  ├── Extract click metadata (IP, User-Agent, etc.)                                          │
│  ├── Generate click ID                                                                       │
│  ├── Enrich with geo data (IP → Country, fast lookup)                                       │
│  ├── Publish to Kafka (fire-and-forget with acks=1)                                         │
│  └── Return 302 redirect immediately                                                        │
│                                                                                              │
│  DOES NOT:                                                                                   │
│  ├── Wait for downstream processing                                                         │
│  ├── Query databases                                                                         │
│  ├── Perform complex fraud detection                                                        │
│  └── Aggregate or transform data                                                            │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Optimized Code:**
```javascript
// High-performance click collector
const kafka = new Kafka({ 
    brokers: ['kafka1:9092', 'kafka2:9092', 'kafka3:9092'],
    clientId: 'click-collector'
});

const producer = kafka.producer({
    allowAutoTopicCreation: false,
    maxInFlightRequests: 5,  // Pipelining
    acks: 1,                  // Leader ack only (not all replicas)
    compression: CompressionTypes.LZ4,
    batchSize: 16384,        // Batch messages
    linger: 5                 // Wait 5ms to batch
});

// Pre-compute and cache
const geoDb = new MaxMind('/var/lib/GeoLite2-City.mmdb');
const deviceParser = new DeviceDetector();

app.get('/track/click', async (req, res) => {
    const startTime = Date.now();
    
    // 1. Parse and validate (sync, ~1ms)
    const { ad_id, imp_id, pub_id, sig, ts } = req.query;
    
    if (!validateHMAC(ad_id, imp_id, ts, sig)) {
        return res.status(400).end();
    }
    
    // 2. Generate click ID (sync, ~0.1ms)
    const clickId = generateULID();  // Time-sorted unique ID
    
    // 3. Extract metadata (sync, ~2ms)
    const ip = getClientIP(req);
    const userAgent = req.headers['user-agent'];
    const geo = geoDb.lookup(ip);  // In-memory lookup
    const device = deviceParser.parse(userAgent);
    
    // 4. Build click event
    const clickEvent = {
        id: clickId,
        impression_id: imp_id,
        ad_id: ad_id,
        publisher_id: pub_id,
        timestamp: Date.now(),
        ip: ip,
        user_agent: userAgent,
        geo: {
            country: geo?.country?.isoCode,
            region: geo?.subdivisions?.[0]?.isoCode,
            city: geo?.city?.names?.en
        },
        device: {
            type: device.device?.type || 'unknown',
            os: device.os?.name,
            browser: device.client?.name
        },
        referrer: req.headers.referer,
        request_latency_ms: Date.now() - startTime
    };
    
    // 5. Send to Kafka (non-blocking with callback)
    producer.send({
        topic: 'clicks-raw',
        messages: [{
            key: ad_id,  // Partition by ad_id for ordering
            value: JSON.stringify(clickEvent),
            timestamp: Date.now().toString()
        }]
    }).catch(err => {
        // Log but don't block - this is fire-and-forget
        metrics.increment('kafka_send_errors');
        console.error('Kafka send failed:', err);
    });
    
    // 6. Redirect immediately (don't wait for Kafka ack)
    const landingUrl = getLandingUrl(ad_id, clickId);
    res.redirect(302, landingUrl);
    
    // Track latency
    metrics.histogram('click_latency', Date.now() - startTime);
});
```

---

### 4.2 Kafka Topic Design

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              KAFKA TOPIC ARCHITECTURE                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                   clicks-raw                                                 │
│                                                                                              │
│  Purpose: Raw click events from collectors                                                  │
│  Partitions: 64                                                                             │
│  Replication Factor: 3                                                                      │
│  Retention: 7 days                                                                          │
│  Partition Key: ad_id (ensures same ad's clicks go to same partition)                       │
│                                                                                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐           ┌──────────┐              │
│  │Partition │ │Partition │ │Partition │ │Partition │    ...    │Partition │              │
│  │    0     │ │    1     │ │    2     │ │    3     │           │   63     │              │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘           └────┬─────┘              │
│       │            │            │            │                      │                     │
│       ▼            ▼            ▼            ▼                      ▼                     │
│   ad_id hash   ad_id hash   ad_id hash   ad_id hash             ad_id hash               │
│      % 64         % 64         % 64         % 64                   % 64                   │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
                                           │
                                           ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              CONSUMER GROUPS                                                 │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ Consumer Group: fraud-detection                                                      │   │
│  │ Consumers: 16                                                                        │   │
│  │ Each consumer handles 4 partitions                                                   │   │
│  │ Purpose: Real-time fraud scoring                                                     │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ Consumer Group: aggregation-realtime                                                 │   │
│  │ Consumers: 32 (Flink tasks)                                                          │   │
│  │ Each consumer handles 2 partitions                                                   │   │
│  │ Purpose: Real-time aggregation to Redis                                              │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ Consumer Group: storage-clickhouse                                                   │   │
│  │ Consumers: 16                                                                        │   │
│  │ Each consumer handles 4 partitions                                                   │   │
│  │ Purpose: Batch writes to ClickHouse                                                  │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Topic Configuration:**
```yaml
# Kafka topic configuration
topics:
  clicks-raw:
    partitions: 64
    replication_factor: 3
    configs:
      retention.ms: 604800000           # 7 days
      retention.bytes: 107374182400     # 100 GB per partition
      segment.bytes: 1073741824         # 1 GB segments
      cleanup.policy: delete
      compression.type: lz4
      min.insync.replicas: 2            # Durability guarantee
      
  clicks-validated:
    partitions: 64
    replication_factor: 3
    configs:
      retention.ms: 259200000           # 3 days
      compression.type: lz4
      
  clicks-aggregated:
    partitions: 16
    replication_factor: 3
    configs:
      retention.ms: 86400000            # 1 day
      compression.type: lz4
```

---

### 4.3 Backpressure Handling

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              BACKPRESSURE HANDLING                                           │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Normal Flow:
────────────
    ┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
    │Collectors│────▶│  Kafka   │────▶│Processors│────▶│ Storage  │
    │ 50K/sec  │     │(Buffer)  │     │ 50K/sec  │     │ 50K/sec  │
    └──────────┘     └──────────┘     └──────────┘     └──────────┘
                          │
                     Lag: ~0

Traffic Spike (3x):
───────────────────
    ┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
    │Collectors│────▶│  Kafka   │────▶│Processors│────▶│ Storage  │
    │ 150K/sec │     │(Buffer)  │     │ 50K/sec  │     │ 50K/sec  │
    └──────────┘     └──────────┘     └──────────┘     └──────────┘
                          │
                     Lag: Growing (but OK!)
                     
    Kafka absorbs the spike:
    - 150K/sec in, 50K/sec out
    - 100K/sec accumulating in buffer
    - With 100GB retention, can buffer ~3 hours of spike
    
Recovery:
─────────
    After spike ends, processors catch up:
    - Traffic returns to 50K/sec
    - Processors still at 50K/sec (processing lag)
    - Gradually catches up to real-time
    
    ┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
    │Collectors│────▶│  Kafka   │────▶│Processors│────▶│ Storage  │
    │ 50K/sec  │     │(Draining)│     │ 50K/sec  │     │ 50K/sec  │
    └──────────┘     └──────────┘     └──────────┘     └──────────┘
                          │
                     Lag: Decreasing
```

**Backpressure Metrics & Alerts:**
```python
# Monitoring backpressure
class BackpressureMonitor:
    def __init__(self):
        self.thresholds = {
            'warning_lag_seconds': 60,      # 1 minute lag
            'critical_lag_seconds': 300,    # 5 minute lag
            'emergency_lag_seconds': 900    # 15 minute lag
        }
    
    def check_consumer_lag(self, consumer_group: str) -> dict:
        lag = self.get_lag_from_kafka(consumer_group)
        
        metrics = {
            'consumer_group': consumer_group,
            'total_lag_messages': lag['total_lag'],
            'lag_seconds': lag['lag_seconds'],
            'partitions_behind': lag['partitions_behind']
        }
        
        # Auto-scaling trigger
        if lag['lag_seconds'] > self.thresholds['warning_lag_seconds']:
            self.trigger_scale_up(consumer_group)
        
        # Alert on critical lag
        if lag['lag_seconds'] > self.thresholds['critical_lag_seconds']:
            self.send_alert(f"Critical lag in {consumer_group}: {lag['lag_seconds']}s")
        
        # Emergency: Start dropping non-essential processing
        if lag['lag_seconds'] > self.thresholds['emergency_lag_seconds']:
            self.enable_degraded_mode(consumer_group)
        
        return metrics
```

---

## 5. Performance Analysis

### Latency Breakdown

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              LATENCY COMPARISON                                              │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  NAIVE APPROACH (Synchronous)                                                               │
│  ───────────────────────────                                                                │
│  ┌────────────────────────────────────────────────────────────────────────────────────┐    │
│  │ Request │ Validation │ DB Query │ DB Insert │ DB Commit │ Response │ TOTAL        │    │
│  │  Parse  │   (HMAC)   │(Campaign)│  (Click)  │  (fsync)  │  Build   │              │    │
│  ├─────────┼────────────┼──────────┼───────────┼───────────┼──────────┼──────────────┤    │
│  │   2ms   │    1ms     │   20ms   │   15ms    │   50ms    │   2ms    │  ~90-120ms   │    │
│  └────────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                              │
│  OPTIMIZED APPROACH (Async)                                                                 │
│  ─────────────────────────                                                                  │
│  ┌────────────────────────────────────────────────────────────────────────────────────┐    │
│  │ Request │ Validation │ Geo/Device│ Kafka    │ Response │ TOTAL                    │    │
│  │  Parse  │   (HMAC)   │  Lookup   │ Send*    │  Build   │                          │    │
│  ├─────────┼────────────┼───────────┼──────────┼──────────┼──────────────────────────┤    │
│  │   1ms   │    1ms     │    2ms    │   0ms*   │   1ms    │  ~5-8ms                  │    │
│  └────────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                              │
│  * Kafka send is fire-and-forget, doesn't block response                                   │
│                                                                                              │
│  IMPROVEMENT: 15x faster! (120ms → 8ms)                                                    │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Throughput Analysis

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              THROUGHPUT COMPARISON                                           │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  NAIVE: PostgreSQL Direct Write                                                             │
│  ──────────────────────────────                                                             │
│  Single PostgreSQL instance:                                                                │
│  - Max connections: 500                                                                     │
│  - Write latency: ~50ms                                                                     │
│  - Max throughput: 500 / 0.05 = 10,000 writes/sec                                          │
│                                                                                              │
│  OPTIMIZED: Kafka + Async Processing                                                        │
│  ────────────────────────────────────                                                       │
│  Click Collectors (10 instances):                                                           │
│  - Each handles: 10,000 req/sec                                                            │
│  - Total: 100,000 req/sec                                                                  │
│                                                                                              │
│  Kafka Cluster (6 brokers):                                                                 │
│  - Write throughput: 500,000 msg/sec                                                       │
│  - With batching: 1,000,000 msg/sec                                                        │
│                                                                                              │
│  Consumer Processors (32 instances):                                                        │
│  - Each processes: 5,000 msg/sec                                                           │
│  - Total: 160,000 msg/sec                                                                  │
│                                                                                              │
│  IMPROVEMENT: 16x higher throughput!                                                        │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Durability Guarantees

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              DURABILITY GUARANTEES                                           │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Producer Settings:
──────────────────
    acks=1 (leader acknowledgement)
    └── Message confirmed when leader writes to log
    └── ~99.9% durability (rare leader failure before replication)
    
    For billing-critical events, use:
    acks=all + min.insync.replicas=2
    └── Message confirmed when 2 replicas acknowledge
    └── ~99.9999% durability

Consumer Settings:
──────────────────
    enable.auto.commit=false
    └── Manual offset commit after processing
    
    Processing Flow:
    1. Read batch from Kafka
    2. Process batch
    3. Write to storage (with retry)
    4. Commit offset to Kafka
    5. If step 3 or 4 fails, restart from last committed offset
    
    Result: At-least-once delivery (may have duplicates, handled by dedup)

Storage Layer:
──────────────
    ClickHouse:
    └── ReplicatedMergeTree engine
    └── 3 replicas per shard
    └── Quorum writes (wait for 2 replicas)
    
    Redis (real-time cache):
    └── RDB + AOF persistence
    └── Redis Cluster with replicas
    └── Cache is rebuilt from ClickHouse on failure
```

---

## 7. Architecture Improvement

### Before vs After

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              ARCHITECTURE EVOLUTION                                          │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

BEFORE (V1):
────────────
    ┌────────┐     ┌────────┐     ┌────────┐
    │  User  │────▶│  API   │────▶│Postgres│
    │        │◀────│ Server │◀────│        │
    └────────┘     └────────┘     └────────┘
                       │
                  Blocking I/O
                  
AFTER (V2):
───────────
    ┌────────┐     ┌────────┐     ┌────────┐     ┌────────────────────────────────────────┐
    │  User  │────▶│ Click  │────▶│ Kafka  │────▶│         Stream Processors              │
    │        │◀────│Collector     │ Cluster│     │  ┌─────────┐  ┌─────────┐  ┌─────────┐│
    └────────┘     └────────┘     └────────┘     │  │ Fraud   │  │  Agg    │  │ Storage ││
         │                                        │  │Detection│  │ Engine  │  │ Writer  ││
         │ Immediate                              │  └─────────┘  └─────────┘  └─────────┘│
         │ Redirect                               └────────────────────────────────────────┘
                                                               │
                                                  Non-blocking │
                                                               ▼
                                                  ┌────────────────────────────┐
                                                  │   ClickHouse  │   Redis    │
                                                  │  (Analytics)  │ (Real-time)│
                                                  └────────────────────────────┘
```

### Metrics Improvement

| Metric | Before (V1) | After (V2) | Improvement |
|--------|-------------|------------|-------------|
| Click Latency (P99) | 120ms | 8ms | **15x faster** |
| Max Throughput | 10K/sec | 160K/sec | **16x higher** |
| Peak Handling | Crashes | Buffers gracefully | **∞ improvement** |
| Data Durability | 95% (on failures) | 99.99% | **Much safer** |
| Horizontal Scaling | Limited | Linear | **Unlimited** |

---

## 8. Production Considerations

### Monitoring Dashboard

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              INGESTION METRICS DASHBOARD                                     │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  REAL-TIME METRICS                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │                                                                                      │   │
│  │   Clicks/sec: ████████████████████████████░░░░░ 48,234   (target: 50K)             │   │
│  │                                                                                      │   │
│  │   Kafka Lag:  ███░░░░░░░░░░░░░░░░░░░░░░░░░░░░░ 12,345 msgs (3 seconds)             │   │
│  │                                                                                      │   │
│  │   P99 Latency: 8ms ✓                                                                │   │
│  │   Error Rate:  0.01% ✓                                                              │   │
│  │                                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                              │
│  COLLECTOR INSTANCES                                                                        │
│  ┌────────────┬───────────┬───────────┬───────────┬───────────┐                           │
│  │  Instance  │  RPS      │  P99 (ms) │  CPU %    │  Mem %    │                           │
│  ├────────────┼───────────┼───────────┼───────────┼───────────┤                           │
│  │  coll-1    │  5,234    │  7        │  45%      │  32%      │                           │
│  │  coll-2    │  4,891    │  8        │  42%      │  31%      │                           │
│  │  coll-3    │  5,102    │  6        │  44%      │  33%      │                           │
│  │  ...       │  ...      │  ...      │  ...      │  ...      │                           │
│  └────────────┴───────────┴───────────┴───────────┴───────────┘                           │
│                                                                                              │
│  KAFKA HEALTH                                                                               │
│  ┌────────────┬───────────┬───────────┬───────────┐                                       │
│  │  Broker    │  Status   │  Disk %   │  Network  │                                       │
│  ├────────────┼───────────┼───────────┼───────────┤                                       │
│  │  broker-1  │  ✓ UP     │  34%      │  450 MB/s │                                       │
│  │  broker-2  │  ✓ UP     │  33%      │  445 MB/s │                                       │
│  │  broker-3  │  ✓ UP     │  35%      │  460 MB/s │                                       │
│  └────────────┴───────────┴───────────┴───────────┘                                       │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Alerts Configuration

```yaml
# Alert rules for ingestion pipeline
alerts:
  - name: HighClickLatency
    condition: percentile(click_latency_ms, 99) > 20
    for: 5m
    severity: warning
    action: page_on_call
    
  - name: KafkaLagCritical
    condition: kafka_consumer_lag_seconds > 300
    for: 2m
    severity: critical
    action: auto_scale_consumers
    
  - name: ClickCollectorDown
    condition: count(healthy_collectors) < 5
    for: 1m
    severity: critical
    action: page_on_call
    
  - name: KafkaBrokerDown
    condition: count(healthy_brokers) < 5
    for: 1m
    severity: critical
    action: page_on_call
```

---

## What's Next

The next deep dive covers **Lambda Architecture** for real-time aggregation, addressing:
- 5-minute aggregation lag
- Slow analytical queries
- Real-time dashboard requirements

[Next: Lambda Architecture →](./05-deep-dive-aggregation.md)

---

[← Previous: Basic HLD](./03-basic-hld.md) | [Next: Lambda Architecture →](./05-deep-dive-aggregation.md)

