# 🛡️ Deep Dive: Fraud Detection Pipeline

[← Previous: Lambda Architecture](./05-deep-dive-aggregation.md) | [Next: Storage & Counting →](./07-deep-dive-storage.md)

---

## Problem Addressed

| Problem ID | Description | Current Impact |
|------------|-------------|----------------|
| P3 | No real fraud detection | 20-30% fraudulent clicks billed |

---

## 1. The Ad Fraud Landscape

Ad fraud costs the industry **$100B+ annually**. Types of fraud we must detect:

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              TYPES OF AD FRAUD                                               │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                              │
│  1. BOT TRAFFIC (40% of fraud)                                                              │
│  ───────────────────────────                                                                │
│  • Automated scripts clicking ads                                                           │
│  • Headless browsers                                                                        │
│  • Malware on infected devices                                                              │
│                                                                                              │
│  Detection: User-agent analysis, behavior patterns, device fingerprinting                   │
│                                                                                              │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  2. CLICK FARMS (25% of fraud)                                                              │
│  ─────────────────────────────                                                              │
│  • Low-wage workers clicking ads                                                            │
│  • Concentrated in specific geographies                                                     │
│  • Often use VPNs/proxies                                                                   │
│                                                                                              │
│  Detection: Geographic clustering, IP reputation, click velocity                            │
│                                                                                              │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  3. CLICK INJECTION (15% of fraud)                                                          │
│  ─────────────────────────────────                                                          │
│  • Mobile apps detect installs                                                              │
│  • Inject fake clicks before attribution                                                    │
│  • Steal credit for organic installs                                                        │
│                                                                                              │
│  Detection: Time-to-install analysis, click-to-install ratio                               │
│                                                                                              │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  4. DUPLICATE CLICKS (10% of fraud)                                                         │
│  ──────────────────────────────────                                                         │
│  • Same user clicking multiple times                                                        │
│  • Accidental double-clicks                                                                 │
│  • Intentional click bombing                                                                │
│                                                                                              │
│  Detection: Deduplication, session analysis                                                 │
│                                                                                              │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  5. AD STACKING (10% of fraud)                                                              │
│  ─────────────────────────────                                                              │
│  • Multiple ads stacked on top of each other                                                │
│  • Only top ad visible, all charge impressions                                              │
│  • User sees one ad, multiple charged                                                       │
│                                                                                              │
│  Detection: Viewability tracking, impression-to-click ratio                                 │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Naive Approach (What We Had)

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              NAIVE: SIMPLE RULE-BASED DETECTION                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    Click Event
        │
        ▼
    ┌─────────────────────────────────────────────────────────────────────────────────────┐
    │                                BASIC RULES                                           │
    │                                                                                      │
    │  Rule 1: Is IP in blacklist?        ───▶  if yes: fraud_score += 1.0              │
    │  Rule 2: User-agent contains "bot"? ───▶  if yes: fraud_score += 0.9              │
    │  Rule 3: Is country sanctioned?     ───▶  if yes: fraud_score += 0.5              │
    │                                                                                      │
    │  if fraud_score > 0.5: mark as fraud                                               │
    │                                                                                      │
    └─────────────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
    is_fraud = fraud_score > 0.5


PROBLEMS:
─────────
1. Static blacklists outdated within hours
2. Sophisticated bots don't say "bot" in user-agent
3. No behavioral analysis
4. No pattern detection across clicks
5. No machine learning
6. Easy for fraudsters to bypass

DETECTION RATE: ~40% (60% of fraud MISSED!)
FALSE POSITIVE RATE: ~5% (legitimate clicks rejected)
```

**Naive Code:**

```python
# Naive fraud detection (INADEQUATE)
class NaiveFraudDetector:
    def __init__(self):
        self.blacklisted_ips = self.load_blacklist()  # Static, updated weekly
        self.bot_keywords = ['bot', 'crawler', 'spider', 'scraper']
    
    def check_fraud(self, click: ClickEvent) -> tuple[bool, float]:
        score = 0.0
        
        # Rule 1: IP blacklist
        if click.ip in self.blacklisted_ips:
            score += 1.0
        
        # Rule 2: User-agent keywords
        ua_lower = click.user_agent.lower()
        for keyword in self.bot_keywords:
            if keyword in ua_lower:
                score += 0.9
                break
        
        # Rule 3: Suspicious countries
        if click.country in ['XX', 'A1', 'A2']:  # Anonymous proxies
            score += 0.5
        
        is_fraud = score > 0.5
        return is_fraud, min(score, 1.0)
```

---

## 3. Optimized Solution: ML-Powered Streaming Detection

### 3.1 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                        FRAUD DETECTION PIPELINE                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                              │
│                              ┌───────────────┐                                              │
│                              │  clicks-raw   │                                              │
│                              │   (Kafka)     │                                              │
│                              └───────┬───────┘                                              │
│                                      │                                                      │
│                                      ▼                                                      │
│  ┌───────────────────────────────────────────────────────────────────────────────────────┐ │
│  │                         FEATURE EXTRACTION (Flink)                                     │ │
│  │                                                                                        │ │
│  │   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐          │ │
│  │   │ Device      │    │ Behavioral  │    │ Velocity    │    │ Geo         │          │ │
│  │   │ Features    │    │ Features    │    │ Features    │    │ Features    │          │ │
│  │   │             │    │             │    │             │    │             │          │ │
│  │   │ - UA parsing│    │ - Session   │    │ - Clicks/   │    │ - IP rep    │          │ │
│  │   │ - Screen    │    │   history   │    │   minute    │    │ - ASN       │          │ │
│  │   │ - Timezone  │    │ - Click     │    │ - Unique    │    │ - Country   │          │ │
│  │   │ - Language  │    │   patterns  │    │   IPs/user  │    │ - VPN/Proxy │          │ │
│  │   └──────┬──────┘    └──────┬──────┘    └──────┬──────┘    └──────┬──────┘          │ │
│  │          │                  │                  │                  │                  │ │
│  │          └──────────────────┴──────────────────┴──────────────────┘                  │ │
│  │                                      │                                                │ │
│  │                                      ▼                                                │ │
│  │                            ┌─────────────────┐                                       │ │
│  │                            │ Feature Vector  │                                       │ │
│  │                            │   (50+ dims)    │                                       │ │
│  │                            └────────┬────────┘                                       │ │
│  │                                     │                                                │ │
│  └─────────────────────────────────────┼────────────────────────────────────────────────┘ │
│                                        │                                                  │
│                                        ▼                                                  │
│  ┌───────────────────────────────────────────────────────────────────────────────────────┐ │
│  │                         ML SCORING ENGINE                                              │ │
│  │                                                                                        │ │
│  │   ┌────────────────────────────────────────────────────────────────────────────────┐ │ │
│  │   │                                                                                 │ │ │
│  │   │  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                        │ │ │
│  │   │  │  Real-time  │    │   Gradient  │    │   Neural    │                        │ │ │
│  │   │  │   Rules     │    │  Boosting   │    │   Network   │                        │ │ │
│  │   │  │  (Fast)     │    │  (XGBoost)  │    │ (Embeddings)│                        │ │ │
│  │   │  │             │    │             │    │             │                        │ │ │
│  │   │  │ Latency:    │    │ Latency:    │    │ Latency:    │                        │ │ │
│  │   │  │  <1ms       │    │  <5ms       │    │  <10ms      │                        │ │ │
│  │   │  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘                        │ │ │
│  │   │         │                  │                  │                               │ │ │
│  │   │         └──────────────────┼──────────────────┘                               │ │ │
│  │   │                            │                                                  │ │ │
│  │   │                            ▼                                                  │ │ │
│  │   │                   ┌─────────────────┐                                        │ │ │
│  │   │                   │   Ensemble      │                                        │ │ │
│  │   │                   │   Combiner      │                                        │ │ │
│  │   │                   │   (Weighted Avg)│                                        │ │ │
│  │   │                   └─────────────────┘                                        │ │ │
│  │   │                                                                               │ │ │
│  │   └────────────────────────────────────────────────────────────────────────────────┘ │ │
│  │                                        │                                              │ │
│  └────────────────────────────────────────┼──────────────────────────────────────────────┘ │
│                                           │                                                │
│                                           ▼                                                │
│                                  ┌─────────────────┐                                      │
│                                  │  Fraud Score    │                                      │
│                                  │    (0.0-1.0)    │                                      │
│                                  └────────┬────────┘                                      │
│                                           │                                                │
│                    ┌──────────────────────┼──────────────────────┐                        │
│                    │                      │                      │                        │
│                    ▼                      ▼                      ▼                        │
│             ┌───────────┐          ┌───────────┐          ┌───────────┐                  │
│             │ Score<0.3 │          │0.3≤Score≤0.7         │ Score>0.7 │                  │
│             │           │          │           │          │           │                  │
│             │   VALID   │          │  REVIEW   │          │   FRAUD   │                  │
│             │  (Charge) │          │  (Queue)  │          │  (Block)  │                  │
│             └───────────┘          └───────────┘          └───────────┘                  │
│                                                                                           │
└───────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### 3.2 Feature Engineering

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              FRAUD DETECTION FEATURES                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────────────────────────┐
│                              DEVICE FEATURES                                                │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  Feature                    │ Type    │ Source          │ Fraud Signal                    │
│  ───────────────────────────┼─────────┼─────────────────┼────────────────────────────────│
│  device_type                │ Enum    │ User-Agent      │ Desktop from mobile IP          │
│  os_name                    │ String  │ User-Agent      │ Rare/old OS versions            │
│  browser_name               │ String  │ User-Agent      │ Headless browsers               │
│  browser_version            │ Float   │ User-Agent      │ Very old versions               │
│  is_webdriver               │ Bool    │ JS Detection    │ Automation detected             │
│  screen_resolution          │ String  │ JS Detection    │ Standard bot resolutions        │
│  timezone_offset            │ Int     │ JS Detection    │ Mismatch with geo               │
│  language_mismatch          │ Bool    │ Headers vs Geo  │ Accept-Language ≠ country       │
│  touch_support              │ Bool    │ JS Detection    │ Touch on desktop UA             │
│  webgl_renderer             │ String  │ JS Detection    │ VM/headless signatures          │
│                                                                                             │
└────────────────────────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────────────────────────┐
│                              BEHAVIORAL FEATURES                                            │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  Feature                    │ Type    │ Window          │ Fraud Signal                    │
│  ───────────────────────────┼─────────┼─────────────────┼────────────────────────────────│
│  clicks_last_1min           │ Int     │ 1 minute        │ > 10 clicks = suspicious        │
│  clicks_last_5min           │ Int     │ 5 minutes       │ > 30 clicks = suspicious        │
│  clicks_last_hour           │ Int     │ 1 hour          │ > 100 clicks = suspicious       │
│  unique_ads_clicked         │ Int     │ Session         │ All ads clicked = bot           │
│  avg_time_between_clicks    │ Float   │ Session         │ < 500ms = automated             │
│  click_variance             │ Float   │ Session         │ Low variance = bot              │
│  session_duration           │ Float   │ Session         │ Very short = suspicious         │
│  pages_before_click         │ Int     │ Session         │ 0 pages = direct fraud          │
│  scroll_depth               │ Float   │ Page            │ 0 scroll = didn't see ad        │
│  mouse_movement_entropy     │ Float   │ Page            │ Linear movement = bot           │
│                                                                                             │
└────────────────────────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────────────────────────┐
│                              VELOCITY FEATURES (Windowed Aggregates)                        │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  Feature                    │ Window  │ Key             │ Fraud Signal                    │
│  ───────────────────────────┼─────────┼─────────────────┼────────────────────────────────│
│  ip_clicks_1min             │ 1 min   │ IP address      │ > 5 = suspicious                │
│  ip_clicks_1hour            │ 1 hour  │ IP address      │ > 50 = click farm               │
│  user_clicks_1min           │ 1 min   │ User ID         │ > 3 = suspicious                │
│  user_unique_campaigns      │ 1 hour  │ User ID         │ > 20 = fraud                    │
│  publisher_fraud_rate       │ 24 hour │ Publisher ID    │ > 5% = suspicious publisher     │
│  campaign_click_surge       │ 5 min   │ Campaign ID     │ 10x normal = attack             │
│  geo_concentration          │ 1 hour  │ Campaign+Geo    │ 80% one city = farm             │
│  device_id_velocity         │ 1 hour  │ Device FP       │ > 100 clicks = fraud            │
│                                                                                             │
└────────────────────────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────────────────────────┐
│                              GEO/NETWORK FEATURES                                           │
├────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  Feature                    │ Type    │ Source          │ Fraud Signal                    │
│  ───────────────────────────┼─────────┼─────────────────┼────────────────────────────────│
│  is_vpn                     │ Bool    │ IP Database     │ High risk if VPN                │
│  is_proxy                   │ Bool    │ IP Database     │ High risk if proxy              │
│  is_tor                     │ Bool    │ IP Database     │ Very high risk                  │
│  is_datacenter              │ Bool    │ ASN Database    │ AWS/GCP IPs = bots              │
│  ip_reputation_score        │ Float   │ Threat Intel    │ Known bad actors                │
│  asn_fraud_history          │ Float   │ Historical      │ High-fraud networks             │
│  geo_impossible_travel      │ Bool    │ User History    │ NYC→Tokyo in 1 min              │
│  country_risk_score         │ Float   │ Config          │ High-fraud regions              │
│  ip_user_count              │ Int     │ Windowed        │ Many users per IP = proxy       │
│                                                                                             │
└────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### 3.3 Real-time Feature Computation (Flink)

```java
// Flink job for fraud feature computation
public class FraudFeatureJob {
    
    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();
        
        // Configure for low latency
        env.setBufferTimeout(10);  // 10ms buffer timeout
        env.setMaxParallelism(128);
        
        // Kafka source
        KafkaSource<ClickEvent> source = KafkaSource.<ClickEvent>builder()
            .setBootstrapServers("kafka:9092")
            .setTopics("clicks-raw")
            .setGroupId("fraud-detector")
            .setValueOnlyDeserializer(new ClickEventDeserializer())
            .build();
        
        DataStream<ClickEvent> clicks = env.fromSource(source, 
            WatermarkStrategy.forBoundedOutOfOrderness(Duration.ofSeconds(5)),
            "Clicks");
        
        // Enrich with device features (stateless)
        DataStream<ClickWithFeatures> enrichedClicks = clicks
            .map(new DeviceFeatureMapper())
            .name("Device Features");
        
        // Compute velocity features (stateful, windowed)
        DataStream<ClickWithFeatures> withVelocity = enrichedClicks
            .keyBy(click -> click.getIp())
            .process(new VelocityFeatureFunction())
            .name("IP Velocity");
        
        // Compute user behavior features
        DataStream<ClickWithFeatures> withBehavior = withVelocity
            .keyBy(click -> click.getUserId())
            .process(new UserBehaviorFeatureFunction())
            .name("User Behavior");
        
        // ML scoring (async I/O to model server)
        DataStream<ScoredClick> scored = AsyncDataStream.orderedWait(
            withBehavior,
            new MLScoringAsyncFunction(),
            100,  // timeout ms
            TimeUnit.MILLISECONDS,
            1000  // max concurrent requests
        ).name("ML Scoring");
        
        // Route based on score
        scored.process(new FraudRouterFunction())
            .name("Fraud Router");
        
        env.execute("Fraud Detection Pipeline");
    }
}

// Velocity feature computation
public class VelocityFeatureFunction 
    extends KeyedProcessFunction<String, ClickWithFeatures, ClickWithFeatures> {
    
    // State: clicks in the last N minutes per IP
    private MapState<Long, Integer> minuteClickCounts;
    
    @Override
    public void open(Configuration parameters) {
        MapStateDescriptor<Long, Integer> descriptor = new MapStateDescriptor<>(
            "minuteClicks",
            Long.class,
            Integer.class
        );
        // State TTL: auto-clean after 1 hour
        StateTtlConfig ttlConfig = StateTtlConfig
            .newBuilder(Time.hours(1))
            .setUpdateType(StateTtlConfig.UpdateType.OnCreateAndWrite)
            .build();
        descriptor.enableTimeToLive(ttlConfig);
        minuteClickCounts = getRuntimeContext().getMapState(descriptor);
    }
    
    @Override
    public void processElement(ClickWithFeatures click, Context ctx, 
            Collector<ClickWithFeatures> out) throws Exception {
        
        long currentMinute = click.getTimestamp() / 60000;
        
        // Increment count for current minute
        Integer count = minuteClickCounts.get(currentMinute);
        count = (count == null) ? 1 : count + 1;
        minuteClickCounts.put(currentMinute, count);
        
        // Compute velocity features
        int clicks1min = getClicksInWindow(currentMinute, 1);
        int clicks5min = getClicksInWindow(currentMinute, 5);
        int clicks60min = getClicksInWindow(currentMinute, 60);
        
        click.setFeature("ip_clicks_1min", clicks1min);
        click.setFeature("ip_clicks_5min", clicks5min);
        click.setFeature("ip_clicks_60min", clicks60min);
        
        // Compute click velocity (clicks per minute average)
        double velocity = (double) clicks5min / 5.0;
        click.setFeature("ip_click_velocity", velocity);
        
        out.collect(click);
    }
    
    private int getClicksInWindow(long currentMinute, int windowMinutes) throws Exception {
        int total = 0;
        for (long minute = currentMinute - windowMinutes + 1; minute <= currentMinute; minute++) {
            Integer count = minuteClickCounts.get(minute);
            if (count != null) {
                total += count;
            }
        }
        return total;
    }
}
```

---

### 3.4 ML Model Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              ML MODEL ARCHITECTURE                                           │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

                         ┌───────────────────────────────────────┐
                         │           Feature Vector              │
                         │            (50+ features)             │
                         └───────────────────┬───────────────────┘
                                             │
              ┌──────────────────────────────┼──────────────────────────────┐
              │                              │                              │
              ▼                              ▼                              ▼
    ┌─────────────────────┐      ┌─────────────────────┐      ┌─────────────────────┐
    │     XGBoost         │      │    LightGBM         │      │   Neural Network    │
    │                     │      │                     │      │                     │
    │  - 100 trees        │      │  - 200 trees        │      │  - 3 hidden layers  │
    │  - Max depth: 6     │      │  - Max depth: 8     │      │  - Embeddings for   │
    │  - Fast inference   │      │  - Handles nulls    │      │    categorical vars │
    │                     │      │                     │      │                     │
    │  Latency: ~2ms      │      │  Latency: ~3ms      │      │  Latency: ~5ms      │
    │  AUC: 0.92          │      │  AUC: 0.93          │      │  AUC: 0.91          │
    └──────────┬──────────┘      └──────────┬──────────┘      └──────────┬──────────┘
               │                            │                            │
               │ Score: 0.85                │ Score: 0.87                │ Score: 0.82
               │                            │                            │
               └────────────────────────────┼────────────────────────────┘
                                            │
                                            ▼
                              ┌─────────────────────────┐
                              │    Ensemble Combiner    │
                              │                         │
                              │  Weighted Average:      │
                              │  XGB: 0.35             │
                              │  LGBM: 0.40            │
                              │  NN: 0.25              │
                              │                         │
                              │  Final Score: 0.853    │
                              └─────────────────────────┘


MODEL TRAINING PIPELINE:
────────────────────────

    ┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
    │  Historical │────▶│  Label      │────▶│   Feature   │────▶│   Model     │
    │   Clicks    │     │  Generation │     │ Engineering │     │  Training   │
    │  (90 days)  │     │             │     │             │     │             │
    └─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
          │                   │                   │                   │
          │                   │                   │                   │
          │             Fraud Labels:             │             Retrain weekly
          │             - Chargebacks              │
          │             - Manual reviews           │
          │             - Advertiser reports      │
          │             - Known bot patterns      │

PRODUCTION SERVING:
──────────────────

    ┌─────────────────────────────────────────────────────────────────────────────────┐
    │                           MODEL SERVING CLUSTER                                  │
    │                                                                                  │
    │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐           │
    │   │ Model Server│  │ Model Server│  │ Model Server│  │ Model Server│           │
    │   │   (Triton)  │  │   (Triton)  │  │   (Triton)  │  │   (Triton)  │           │
    │   │             │  │             │  │             │  │             │           │
    │   │  GPU-backed │  │  GPU-backed │  │  GPU-backed │  │  GPU-backed │           │
    │   │  10K inf/sec│  │  10K inf/sec│  │  10K inf/sec│  │  10K inf/sec│           │
    │   └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘           │
    │                                                                                  │
    │   Total Capacity: 40K inferences/second                                         │
    │   Latency P99: 8ms                                                              │
    │                                                                                  │
    └─────────────────────────────────────────────────────────────────────────────────┘
```

---

### 3.5 Rule Engine for Fast Decisions

Some fraud patterns don't need ML - they're obvious enough for rules:

```python
# Fast rule engine (runs before ML)
class RuleEngine:
    """
    Rule-based fraud detection for obvious patterns.
    Runs in <1ms, catches ~30% of fraud before ML.
    """
    
    def __init__(self, config: RuleConfig):
        self.rules = [
            DatacenterIPRule(),
            TorExitNodeRule(),
            KnownBotUserAgentRule(),
            ExtremeVelocityRule(),
            ImpossibleTravelRule(),
            DeviceSignatureRule(),
        ]
        self.config = config
    
    def evaluate(self, click: ClickWithFeatures) -> RuleResult:
        """
        Evaluate all rules in order.
        Short-circuit on definitive fraud/valid.
        """
        for rule in self.rules:
            result = rule.evaluate(click)
            
            if result.is_definitive_fraud:
                return RuleResult(
                    decision='fraud',
                    score=1.0,
                    reason=rule.name,
                    skip_ml=True
                )
            
            if result.is_definitive_valid:
                return RuleResult(
                    decision='valid',
                    score=0.0,
                    reason=rule.name,
                    skip_ml=True
                )
        
        # No definitive decision - proceed to ML
        return RuleResult(decision='unknown', skip_ml=False)


class DatacenterIPRule:
    """Block clicks from known cloud provider IPs"""
    
    def __init__(self):
        self.datacenter_ranges = self.load_cloud_ip_ranges()
    
    def evaluate(self, click: ClickWithFeatures) -> RuleResult:
        if self.is_datacenter_ip(click.ip):
            return RuleResult(
                is_definitive_fraud=True,
                reason=f"Datacenter IP: {click.ip}"
            )
        return RuleResult()


class ExtremeVelocityRule:
    """Block IPs with extreme click velocity"""
    
    THRESHOLD_1MIN = 20  # >20 clicks/min from single IP
    THRESHOLD_5MIN = 50  # >50 clicks/5min from single IP
    
    def evaluate(self, click: ClickWithFeatures) -> RuleResult:
        if click.features['ip_clicks_1min'] > self.THRESHOLD_1MIN:
            return RuleResult(
                is_definitive_fraud=True,
                reason=f"Extreme velocity: {click.features['ip_clicks_1min']} clicks/min"
            )
        return RuleResult()


class ImpossibleTravelRule:
    """Detect physically impossible location changes"""
    
    MAX_SPEED_KMH = 1000  # Faster than commercial aircraft
    
    def evaluate(self, click: ClickWithFeatures) -> RuleResult:
        if 'previous_click' not in click.features:
            return RuleResult()
        
        prev = click.features['previous_click']
        distance_km = self.haversine_distance(
            prev.geo.lat, prev.geo.lon,
            click.geo.lat, click.geo.lon
        )
        time_hours = (click.timestamp - prev.timestamp) / 3600000
        
        if time_hours > 0:
            speed = distance_km / time_hours
            if speed > self.MAX_SPEED_KMH:
                return RuleResult(
                    is_definitive_fraud=True,
                    reason=f"Impossible travel: {speed:.0f} km/h"
                )
        
        return RuleResult()
```

---

## 4. Performance Analysis

### Detection Rate Comparison

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              FRAUD DETECTION PERFORMANCE                                     │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

                        NAIVE (Rules Only)              OPTIMIZED (Rules + ML)
                        ─────────────────              ──────────────────────
Detection Rate:               40%                            95%
                              ████░░░░░░                      █████████░
                              
False Positive Rate:          5%                              0.1%
                              █░░░░░░░░░                      ░░░░░░░░░░

Latency (P99):               5ms                              10ms
                              █░░░░░░░░░                      ██░░░░░░░░

Fraud $ Blocked/Day:         $40,000                         $95,000
                              ████░░░░░░                      █████████░

CONFUSION MATRIX COMPARISON:
────────────────────────────

NAIVE:
                    Predicted
                    Valid    Fraud
Actual Valid     │  95,000  │  5,000  │  (5% FP - losing good clicks!)
Actual Fraud     │  60,000  │ 40,000  │  (60% FN - fraud gets through!)

OPTIMIZED:
                    Predicted
                    Valid    Fraud
Actual Valid     │  99,900  │    100  │  (0.1% FP - minimal impact)
Actual Fraud     │   5,000  │ 95,000  │  (5% FN - catch 95% of fraud)
```

### ROI Analysis

```
Daily Click Volume:               1,000,000,000 clicks
Average Fraud Rate:                        25%
Fraudulent Clicks:                  250,000,000 clicks
Average CPC:                              $0.50

┌──────────────────────────────────────────────────────────────────────┐
│                       FINANCIAL IMPACT                                │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  Without Fraud Detection:                                            │
│  ─────────────────────────                                           │
│  Fraud cost to advertisers: 250M × $0.50 = $125M/day                │
│                                                                       │
│  With NAIVE Detection (40%):                                         │
│  ────────────────────────────                                        │
│  Fraud blocked: 100M × $0.50 = $50M/day                             │
│  Fraud missed:  150M × $0.50 = $75M/day (LOST)                      │
│  False positives: 50M × $0.50 = $25M/day (lost revenue)             │
│                                                                       │
│  With OPTIMIZED Detection (95%):                                     │
│  ─────────────────────────────────                                   │
│  Fraud blocked: 237.5M × $0.50 = $118.75M/day                       │
│  Fraud missed:  12.5M × $0.50 = $6.25M/day                          │
│  False positives: 1M × $0.50 = $0.5M/day                            │
│                                                                       │
│  DAILY IMPROVEMENT: $68.75M - $6.25M - $0.5M = $62M/day            │
│  ANNUAL SAVINGS: $22.6 BILLION                                      │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 5. Architecture Improvement

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                     ARCHITECTURE WITH FRAUD DETECTION                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    ┌──────────┐         ┌──────────┐                                                         
    │  Click   │────────▶│  Kafka   │                                                         
    │Collectors│         │(clicks-raw)                                                        
    └──────────┘         └────┬─────┘                                                         
                              │                                                               
                              ▼                                                               
    ┌─────────────────────────────────────────────────────────────────────────────────────┐  
    │                         FRAUD DETECTION LAYER (NEW)                                  │  
    │                                                                                      │  
    │  ┌────────────────┐    ┌────────────────┐    ┌────────────────┐                    │  
    │  │ Feature        │───▶│   Rule         │───▶│   ML           │                    │  
    │  │ Extraction     │    │   Engine       │    │   Scoring      │                    │  
    │  │ (Flink)        │    │   (<1ms)       │    │   (<10ms)      │                    │  
    │  └────────────────┘    └───────┬────────┘    └───────┬────────┘                    │  
    │                                │                      │                             │  
    │                                └──────────┬───────────┘                             │  
    │                                           ▼                                         │  
    │                                  ┌────────────────┐                                 │  
    │                                  │   Decision     │                                 │  
    │                                  │   Router       │                                 │  
    │                                  └───────┬────────┘                                 │  
    │                                          │                                          │  
    └──────────────────────────────────────────┼──────────────────────────────────────────┘  
                                               │                                              
                    ┌──────────────────────────┼──────────────────────────┐                   
                    ▼                          ▼                          ▼                   
           ┌─────────────────┐       ┌─────────────────┐       ┌─────────────────┐          
           │ clicks-valid    │       │ clicks-fraud    │       │ clicks-review   │          
           │ (Kafka)         │       │ (Kafka)         │       │ (Kafka)         │          
           │                 │       │                 │       │                 │          
           │ → Aggregation   │       │ → Audit log     │       │ → Manual review │          
           │ → Billing       │       │ → Reporting     │       │ → ML training   │          
           └─────────────────┘       └─────────────────┘       └─────────────────┘          
```

### Metrics After Fraud Detection

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Detection Rate | 40% | 95% | **2.4x** |
| False Positive Rate | 5% | 0.1% | **50x** |
| Latency Impact | 5ms | 10ms | Acceptable |
| Daily Fraud Blocked | $50M | $118.75M | **2.4x** |
| Advertiser Trust | Low | High | **Qualitative** |

---

## 6. Production Considerations

### Model Monitoring

```yaml
# Model performance monitoring
metrics:
  - name: fraud_detection_latency_p99
    threshold: 15ms
    alert: page_ml_team
    
  - name: fraud_score_distribution
    type: histogram
    alert_on: distribution_shift  # Detects model decay
    
  - name: daily_fraud_rate
    expected_range: [0.20, 0.30]
    alert_on: out_of_range
    
  - name: false_positive_rate
    threshold: 0.5%
    alert: critical
    
  - name: model_feature_drift
    baseline: training_data
    alert_on: significant_drift

# A/B testing for model updates
ab_test:
  control: model_v2.3
  treatment: model_v2.4
  traffic_split: 5%  # 5% traffic to new model
  metrics_to_compare:
    - fraud_detection_rate
    - false_positive_rate
    - user_complaints
  duration: 7_days
  auto_promote: true
  rollback_on:
    - false_positive_rate > 0.5%
    - user_complaints > baseline * 1.5
```

---

## What's Next

The next deep dive covers **Storage & Distributed Counting**, addressing:
- Time-series storage optimization
- Exactly-once counting semantics
- Deduplication at scale
- Data tiering strategy

[Next: Storage & Counting →](./07-deep-dive-storage.md)

---

[← Previous: Lambda Architecture](./05-deep-dive-aggregation.md) | [Next: Storage & Counting →](./07-deep-dive-storage.md)

