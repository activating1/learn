# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](./02-api-design.md) | [Next: Deep Dives →](./04-deep-dives.md)

---

## Overview

This document presents the **initial, straightforward architecture** for the Ad Click Aggregator. We intentionally start with a simple design to clearly identify its limitations and set up the "why we need to improve" narrative for the deep dives.

---

## V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                          AD CLICK AGGREGATOR - V1 (NAIVE) ARCHITECTURE                       │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

                                    ┌─────────────────────┐
                                    │     ADVERTISERS     │
                                    │    & PUBLISHERS     │
                                    └──────────┬──────────┘
                                               │
                                               ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                      LOAD BALANCER                                           │
│                                     (Single Region)                                          │
└──────────────────────────────────────────┬──────────────────────────────────────────────────┘
                                           │
                    ┌──────────────────────┼──────────────────────┐
                    ▼                      ▼                      ▼
          ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
          │   API Server    │    │   API Server    │    │   API Server    │
          │   (Node.js)     │    │   (Node.js)     │    │   (Node.js)     │
          │                 │    │                 │    │                 │
          │ - Click Handler │    │ - Click Handler │    │ - Click Handler │
          │ - Query Handler │    │ - Query Handler │    │ - Query Handler │
          │ - CRUD Ops      │    │ - CRUD Ops      │    │ - CRUD Ops      │
          └────────┬────────┘    └────────┬────────┘    └────────┬────────┘
                   │                      │                      │
                   └──────────────────────┼──────────────────────┘
                                          │
          ┌───────────────────────────────┼───────────────────────────────┐
          │                               │                               │
          ▼                               ▼                               ▼
┌─────────────────┐             ┌─────────────────┐             ┌─────────────────┐
│                 │             │                 │             │                 │
│   PostgreSQL    │             │   PostgreSQL    │             │     Redis       │
│    (Primary)    │◀───────────▶│    (Replica)    │             │    (Cache)      │
│                 │  Sync Rep   │                 │             │                 │
│ - Click Events  │             │   (Read Only)   │             │ - Session Data  │
│ - Campaigns     │             │                 │             │ - Rate Limits   │
│ - Aggregations  │             │                 │             │                 │
└─────────────────┘             └─────────────────┘             └─────────────────┘
          │
          │ Scheduled Job (Every 5 min)
          ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                   AGGREGATION CRON JOB                                       │
│                                                                                              │
│    SELECT campaign_id, COUNT(*) as clicks, SUM(cost) as total_cost                          │
│    FROM click_events                                                                         │
│    WHERE timestamp > NOW() - INTERVAL '5 minutes'                                            │
│    GROUP BY campaign_id                                                                      │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘


TRAFFIC FLOW:
─────────────

1. Click Tracking:
   User Click ──▶ LB ──▶ API Server ──▶ PostgreSQL (INSERT) ──▶ 302 Redirect

2. Query Aggregations:
   Dashboard ──▶ LB ──▶ API Server ──▶ PostgreSQL (SELECT with GROUP BY) ──▶ Response

3. Fraud Check:
   Click ──▶ API Server ──▶ Simple Rules Check (same request) ──▶ Accept/Reject
```

---

## Component Responsibilities

| Component | Responsibility | Technology | Instance Count |
|-----------|----------------|------------|----------------|
| **Load Balancer** | Distribute traffic, SSL termination | Nginx/HAProxy | 2 (HA) |
| **API Server** | Handle all API requests synchronously | Node.js/Express | 5 |
| **PostgreSQL Primary** | Store all data, handle writes | PostgreSQL 15 | 1 |
| **PostgreSQL Replica** | Handle read queries | PostgreSQL 15 | 1 |
| **Redis** | Session cache, rate limiting | Redis 7 | 1 |
| **Cron Job** | Periodic aggregation | Python script | 1 |

---

## Database Schema (V1)

```sql
-- Click Events Table (main table for all clicks)
CREATE TABLE click_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    impression_id UUID NOT NULL,
    ad_id UUID NOT NULL,
    campaign_id UUID NOT NULL,
    advertiser_id UUID NOT NULL,
    publisher_id UUID NOT NULL,
    user_id VARCHAR(64),
    session_id VARCHAR(64),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ip_address INET,
    user_agent TEXT,
    country VARCHAR(2),
    device_type VARCHAR(20),
    cost DECIMAL(10,6),
    is_valid BOOLEAN DEFAULT true,
    fraud_score DECIMAL(5,4) DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Index for time-based queries
CREATE INDEX idx_click_events_timestamp ON click_events(timestamp);
CREATE INDEX idx_click_events_campaign ON click_events(campaign_id, timestamp);

-- Campaigns Table
CREATE TABLE campaigns (
    id UUID PRIMARY KEY,
    advertiser_id UUID NOT NULL,
    name VARCHAR(255) NOT NULL,
    status VARCHAR(20) DEFAULT 'draft',
    budget_total DECIMAL(15,4),
    budget_daily DECIMAL(15,4),
    budget_spent DECIMAL(15,4) DEFAULT 0,
    bid_type VARCHAR(10),
    bid_amount DECIMAL(10,4),
    targeting JSONB,
    start_date DATE,
    end_date DATE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Aggregations Table (populated by cron)
CREATE TABLE click_aggregations (
    id SERIAL PRIMARY KEY,
    time_bucket TIMESTAMPTZ NOT NULL,
    granularity VARCHAR(10) NOT NULL,
    campaign_id UUID NOT NULL,
    publisher_id UUID,
    country VARCHAR(2),
    device_type VARCHAR(20),
    impression_count BIGINT DEFAULT 0,
    click_count BIGINT DEFAULT 0,
    valid_click_count BIGINT DEFAULT 0,
    total_cost DECIMAL(15,4) DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    
    UNIQUE(time_bucket, granularity, campaign_id, publisher_id, country, device_type)
);
```

---

## Request Flow Walkthrough

### Flow 1: Click Tracking

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              CLICK TRACKING FLOW (V1)                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    ┌────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐
    │  User  │     │    Load    │     │    API     │     │  Fraud     │     │ PostgreSQL │
    │        │     │  Balancer  │     │   Server   │     │  Check     │     │            │
    └───┬────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
        │                │                  │                  │                  │
        │  GET /track/click?ad_id=...       │                  │                  │
        │───────────────▶│                  │                  │                  │
        │                │                  │                  │                  │
        │                │  Forward Request │                  │                  │
        │                │─────────────────▶│                  │                  │
        │                │                  │                  │                  │
        │                │                  │  Validate Params │                  │
        │                │                  │──────────────────│                  │
        │                │                  │                  │                  │
        │                │                  │  Check IP/UA     │                  │
        │                │                  │─────────────────▶│                  │
        │                │                  │                  │                  │
        │                │                  │   is_valid=true  │                  │
        │                │                  │◀─────────────────│                  │
        │                │                  │                  │                  │
        │                │                  │   INSERT INTO click_events         │
        │                │                  │────────────────────────────────────▶│
        │                │                  │                  │                  │
        │                │                  │                  │   ⏱️ ~50-100ms   │
        │                │                  │◀────────────────────────────────────│
        │                │                  │                  │                  │
        │  302 Redirect to Landing Page     │                  │                  │
        │◀──────────────────────────────────│                  │                  │
        │                │                  │                  │                  │
    
    Total Latency: ~100-200ms (⚠️ TOO SLOW for ad tracking!)
```

**Code Example (V1 Click Handler):**

```javascript
// V1 - Naive Click Handler (PROBLEMATIC)
app.get('/track/click', async (req, res) => {
    const { ad_id, imp_id, pub_id, sig, ts } = req.query;
    
    try {
        // 1. Validate signature
        if (!validateSignature(ad_id, imp_id, sig)) {
            return res.status(400).send('Invalid signature');
        }
        
        // 2. Fraud check (synchronous)
        const fraudScore = await checkFraud(req.ip, req.headers['user-agent']);
        const isValid = fraudScore < 0.5;
        
        // 3. Get campaign details (synchronous DB query)
        const campaign = await db.query(
            'SELECT * FROM campaigns WHERE id = (SELECT campaign_id FROM ads WHERE id = $1)',
            [ad_id]
        );
        
        // 4. Insert click event (synchronous, waits for commit)
        const click = await db.query(`
            INSERT INTO click_events 
            (impression_id, ad_id, campaign_id, advertiser_id, publisher_id, 
             ip_address, user_agent, cost, is_valid, fraud_score)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            RETURNING id
        `, [imp_id, ad_id, campaign.campaign_id, campaign.advertiser_id, 
            pub_id, req.ip, req.headers['user-agent'], 
            campaign.bid_amount, isValid, fraudScore]);
        
        // 5. Update campaign spent (another DB write)
        if (isValid) {
            await db.query(
                'UPDATE campaigns SET budget_spent = budget_spent + $1 WHERE id = $2',
                [campaign.bid_amount, campaign.campaign_id]
            );
        }
        
        // 6. Return redirect
        res.redirect(302, campaign.landing_url + `?click_id=${click.id}`);
        
    } catch (error) {
        console.error('Click tracking error:', error);
        res.status(500).send('Error');
    }
});
```

---

### Flow 2: Query Aggregations

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              AGGREGATION QUERY FLOW (V1)                                     │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    ┌────────────┐     ┌────────────┐     ┌────────────┐
    │  Dashboard │     │    API     │     │ PostgreSQL │
    │            │     │   Server   │     │  (Replica) │
    └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
          │                  │                  │
          │  GET /v1/aggregations?campaign_id=...
          │─────────────────▶│                  │
          │                  │                  │
          │                  │  SELECT with GROUP BY
          │                  │  (Full table scan!)
          │                  │─────────────────▶│
          │                  │                  │
          │                  │                  │ ⏱️ Scanning millions
          │                  │                  │    of rows...
          │                  │                  │    5-30 seconds!
          │                  │                  │
          │                  │◀─────────────────│
          │                  │                  │
          │  Response (after long wait)        │
          │◀─────────────────│                  │


PROBLEM: Every query scans the entire click_events table!

Example Query:
SELECT 
    date_trunc('hour', timestamp) as time_bucket,
    campaign_id,
    country,
    COUNT(*) as clicks,
    SUM(cost) as total_cost
FROM click_events
WHERE timestamp BETWEEN '2024-07-01' AND '2024-07-15'
  AND campaign_id = 'cmp_123'
GROUP BY 1, 2, 3
ORDER BY 1;

-- Execution Plan:
-- Seq Scan on click_events  (cost=0.00..2847234.00 rows=50000000)
--   Filter: (timestamp >= '2024-07-01' AND timestamp <= '2024-07-15')
--   Rows Removed by Filter: 950000000
-- Planning Time: 0.5 ms
-- Execution Time: 28,456.789 ms  ⚠️ 28 SECONDS!
```

---

### Flow 3: Aggregation Cron Job

```python
# V1 - Cron Job for Aggregations (Runs every 5 minutes)

import psycopg2
from datetime import datetime, timedelta

def run_aggregation():
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    
    # Calculate time window
    end_time = datetime.now()
    start_time = end_time - timedelta(minutes=5)
    
    # Aggregate clicks for the last 5 minutes
    cursor.execute("""
        INSERT INTO click_aggregations 
        (time_bucket, granularity, campaign_id, publisher_id, country, device_type,
         click_count, valid_click_count, total_cost)
        SELECT 
            date_trunc('minute', timestamp) as time_bucket,
            'minute' as granularity,
            campaign_id,
            publisher_id,
            country,
            device_type,
            COUNT(*) as click_count,
            COUNT(*) FILTER (WHERE is_valid = true) as valid_click_count,
            SUM(cost) as total_cost
        FROM click_events
        WHERE timestamp >= %s AND timestamp < %s
        GROUP BY 1, 2, 3, 4, 5, 6
        ON CONFLICT (time_bucket, granularity, campaign_id, publisher_id, country, device_type)
        DO UPDATE SET
            click_count = EXCLUDED.click_count,
            valid_click_count = EXCLUDED.valid_click_count,
            total_cost = EXCLUDED.total_cost;
    """, (start_time, end_time))
    
    conn.commit()
    print(f"Aggregated {cursor.rowcount} rows")

if __name__ == "__main__":
    run_aggregation()
```

---

## 🚨 Problems with V1 Architecture

### Problem Summary Table

| # | Problem | Impact | Severity |
|---|---------|--------|----------|
| P1 | **Synchronous DB writes** | Click latency 100-200ms (should be <20ms) | 🔴 Critical |
| P2 | **Single database bottleneck** | Cannot scale beyond 5K writes/sec | 🔴 Critical |
| P3 | **No fraud detection pipeline** | Basic rules miss sophisticated fraud | 🔴 Critical |
| P4 | **Aggregation lag** | 5-minute delay in dashboard updates | 🟠 High |
| P5 | **Query performance** | Full table scans for analytics | 🟠 High |
| P6 | **No deduplication** | Double-counting clicks | 🟠 High |
| P7 | **Single region** | High latency for global users | 🟠 High |
| P8 | **No data tiering** | Storage costs grow linearly | 🟡 Medium |
| P9 | **Counting accuracy** | Lost clicks on failures | 🟠 High |
| P10 | **No backpressure** | System crashes under load | 🔴 Critical |

---

### P1: Synchronous Database Writes (🔴 Critical)

**The Problem:**
```
Click Request ──▶ API Server ──▶ PostgreSQL INSERT ──▶ WAIT for commit ──▶ Response
                                         │
                                    ⏱️ 50-100ms
                                         │
                        User WAITS for this before redirect!
```

**Why It's Bad:**
- Ad tracking should complete in <20ms
- User experience degraded waiting for DB commit
- PostgreSQL commit requires disk fsync
- Under load, connection pool exhausted

**Numbers:**
```
PostgreSQL single-row INSERT with fsync: ~10ms
PostgreSQL under load (connection waiting): ~50-100ms
Network round-trip to DB: ~5ms
Total click latency: 100-200ms ❌

Target: <20ms ✓
```

---

### P2: Single Database Bottleneck (🔴 Critical)

**The Problem:**
```
                    ┌───────────────────────────────────────┐
                    │         50,000 clicks/sec             │
                    └───────────────────┬───────────────────┘
                                        │
                                        ▼
                    ┌───────────────────────────────────────┐
                    │       PostgreSQL (Single Node)         │
                    │                                        │
                    │  Max Writes: 5,000-10,000 TPS         │
                    │  Max Connections: 500                  │
                    │                                        │
                    │  ⚠️ BOTTLENECK!                        │
                    └───────────────────────────────────────┘
```

**Why It's Bad:**
- PostgreSQL single node: ~10K writes/sec max
- We need: 50K+ clicks/sec
- Read replicas don't help with writes
- Vertical scaling has limits

**Capacity Gap:**
```
Required: 50,000 writes/sec
Available: 10,000 writes/sec (optimistic)
Gap: 5x under-provisioned!

Peak traffic (150K/sec) = 15x under-provisioned!
```

---

### P3: No Real Fraud Detection Pipeline (🔴 Critical)

**The Problem:**
```javascript
// V1 Fraud Check - Simple Rules Only
async function checkFraud(ip, userAgent) {
    // Check if IP is in blacklist
    const isBlacklisted = await redis.sismember('blacklist_ips', ip);
    if (isBlacklisted) return 1.0;
    
    // Check if user agent looks like a bot
    if (userAgent.includes('bot') || userAgent.includes('crawler')) {
        return 0.9;
    }
    
    // That's it! No ML, no pattern detection
    return 0.0;
}
```

**What's Missing:**
```
┌────────────────────────────────────────────────────────────────────┐
│                    FRAUD DETECTION GAPS                             │
├────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ❌ Click velocity detection (many clicks in short time)           │
│  ❌ Session behavior analysis                                       │
│  ❌ Geographic impossibility (clicks from different countries)     │
│  ❌ Device fingerprint analysis                                     │
│  ❌ Click pattern anomalies                                         │
│  ❌ Bot detection (sophisticated bots don't say "bot")             │
│  ❌ Click farm detection                                            │
│  ❌ ML-based scoring                                                │
│                                                                     │
│  Result: 20-30% fraud clicks get billed to advertisers!            │
│                                                                     │
└────────────────────────────────────────────────────────────────────┘
```

---

### P4: 5-Minute Aggregation Lag (🟠 High)

**The Problem:**
```
Time ─────────────────────────────────────────────────────────────────▶

     │ Clicks happen │      │ Clicks happen │      │ Clicks happen │
     │ continuously  │      │ continuously  │      │ continuously  │
     ├───────────────┤      ├───────────────┤      ├───────────────┤
     │               │      │               │      │               │
     ▼               ▼      ▼               ▼      ▼               ▼
t=0            t=5min          t=10min          t=15min
                  │               │                │
                  │               │                │
                  ▼               ▼                ▼
              Cron runs       Cron runs        Cron runs
              
Dashboard sees: 5-minute-old data AT BEST
               10-minutes-old data in worst case (cron just ran)
```

**Why It's Bad:**
- Advertisers want real-time visibility
- Can't detect fraud patterns quickly
- Budget pacing is delayed
- Campaign adjustments are slow

---

### P5: Query Performance (🟠 High)

**The Problem:**
```sql
-- Simple query for last 24 hours
SELECT campaign_id, COUNT(*) as clicks
FROM click_events
WHERE timestamp > NOW() - INTERVAL '24 hours'
GROUP BY campaign_id;

-- With 1B clicks/day = 1B rows to scan!
-- Even with index, this is SLOW

EXPLAIN ANALYZE:
┌────────────────────────────────────────────────────────────────────┐
│ Aggregate  (cost=5847234.00..5847234.01 rows=1)                   │
│   ->  Index Scan using idx_timestamp on click_events              │
│         Index Cond: (timestamp > '2024-07-14 16:00:00')           │
│         Rows Removed by Index Cond: 0                              │
│         Actual Rows: 986,234,567                                   │
│         Actual Time: 45,234.567 ms                                 │
└────────────────────────────────────────────────────────────────────┘

45 seconds for a simple count! ❌
```

**Why It's Bad:**
- PostgreSQL not designed for OLAP workloads
- Row-oriented storage inefficient for aggregations
- No columnar compression
- No vectorized execution

---

### P6: No Deduplication (🟠 High)

**The Problem:**
```
User double-clicks ad:

    Click 1 ──▶ API Server ──▶ DB INSERT ──▶ ✓ Recorded
    Click 2 ──▶ API Server ──▶ DB INSERT ──▶ ✓ Also Recorded! (DUPLICATE)
    
    Advertiser charged TWICE for same user!
```

**Missing Deduplication Logic:**
```
┌─────────────────────────────────────────────────────────────────────┐
│                   DEDUP STRATEGIES MISSING                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ❌ Same user + same ad within 30 seconds                           │
│  ❌ Same IP + same ad within 60 seconds                             │
│  ❌ Same session + same ad (any time)                               │
│  ❌ Click ID already processed (network retries)                    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

### P7: Single Region Architecture (🟠 High)

**The Problem:**
```
                              US-EAST-1
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        │                         │                         │
    ┌───┴───┐                 ┌───┴───┐                 ┌───┴───┐
    │ User  │                 │ User  │                 │ User  │
    │(Tokyo)│                 │ (NYC) │                 │(London)│
    └───────┘                 └───────┘                 └───────┘
        │                         │                         │
    RTT: 200ms               RTT: 20ms               RTT: 100ms
        │                         │                         │
        └─────────────────────────┼─────────────────────────┘
                                  │
                                  ▼
                    ┌─────────────────────────────┐
                    │      Load Balancer          │
                    │      (US-EAST-1)            │
                    └─────────────────────────────┘
```

**Why It's Bad:**
- Tokyo users: 200ms network latency BEFORE any processing
- Total click latency for Tokyo: 200 + 100 = 300ms
- Ad networks require <100ms globally
- Lost revenue from slow tracking

---

### P8: No Data Tiering (🟡 Medium)

**The Problem:**
```
Storage Growth Over Time:

Month 1:  ████████████░░░░░░░░░░░░░░░░░░░░  30 TB
Month 6:  ████████████████████████████████  180 TB
Month 12: ████████████████████████████████████████████████████████████ 360 TB

ALL data kept in expensive PostgreSQL storage!

Cost at $0.10/GB/month:
- Month 1:  $3,000/month
- Month 12: $36,000/month
- Year 2:   $72,000/month

Most queries only need last 7 days!
```

---

### P9: Lost Clicks on Failures (🟠 High)

**The Problem:**
```
┌───────────────────────────────────────────────────────────────────────────┐
│                        FAILURE SCENARIOS                                   │
├───────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│  Scenario 1: API Server Crash                                             │
│  ─────────────────────────────                                            │
│  Click ──▶ API Server ──X (crash before DB write)                         │
│  Result: Click LOST, never recorded                                        │
│                                                                            │
│  Scenario 2: DB Connection Timeout                                        │
│  ───────────────────────────────                                          │
│  Click ──▶ API Server ──▶ DB ──X (timeout)                                │
│  Result: Click LOST, user redirected with error                           │
│                                                                            │
│  Scenario 3: DB Failover                                                  │
│  ────────────────────────                                                 │
│  Click ──▶ API Server ──▶ DB (failover in progress, 30 sec)              │
│  Result: All clicks during failover LOST                                   │
│                                                                            │
│  With 50K clicks/sec, 30 sec downtime = 1.5M lost clicks!                 │
│  At $0.50 CPC = $750,000 untracked revenue!                               │
│                                                                            │
└───────────────────────────────────────────────────────────────────────────┘
```

---

### P10: No Backpressure Handling (🔴 Critical)

**The Problem:**
```
Normal Traffic:
    ▁▁▁▂▂▂▃▃▄▄▅▅▅▅▄▄▃▃▂▂▁▁  (10K-30K clicks/sec)
    
Black Friday / Super Bowl:
    ▁▁▁▂▂▂▃▃▄▄▅▅██████████████████████  (150K+ clicks/sec)
                     │
                     │ System overwhelmed!
                     ▼
    ┌───────────────────────────────────────────────────────────────────┐
    │                       CASCADE FAILURE                              │
    ├───────────────────────────────────────────────────────────────────┤
    │                                                                    │
    │  1. API servers queue up requests                                 │
    │  2. DB connection pool exhausted                                  │
    │  3. Requests timeout                                              │
    │  4. Memory grows, OOM kills                                       │
    │  5. Health checks fail                                            │
    │  6. Load balancer removes servers                                 │
    │  7. Remaining servers MORE overloaded                             │
    │  8. COMPLETE SYSTEM OUTAGE                                        │
    │                                                                    │
    └───────────────────────────────────────────────────────────────────┘
```

---

## Why We Need to Improve

| Problem | Naive Solution | Why It Won't Work |
|---------|----------------|-------------------|
| Slow writes | Add more DB replicas | Replicas don't help writes |
| Scale limit | Bigger DB server | Vertical scaling maxes out |
| No real-time | Run cron more often | More DB load, still not real-time |
| Slow queries | Add more indexes | Can't index everything, bloats DB |
| Fraud | More rules | Rules can't catch sophisticated fraud |
| Global latency | CDN | CDN can't process clicks, only cache |

---

## Architecture Limitations Summary

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                            V1 ARCHITECTURE LIMITATIONS                                       │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  SCALABILITY                                                                                │
│  ├── Max throughput: ~10K clicks/sec (need 50K+)                                           │
│  ├── Single-region deployment                                                               │
│  └── No horizontal scaling for writes                                                       │
│                                                                                              │
│  LATENCY                                                                                    │
│  ├── Click tracking: 100-200ms (need <20ms)                                                │
│  ├── Query latency: 5-30 seconds (need <100ms)                                             │
│  └── Data freshness: 5 minutes (need <1 minute)                                            │
│                                                                                              │
│  RELIABILITY                                                                                │
│  ├── Single point of failure (PostgreSQL)                                                  │
│  ├── No durability guarantees                                                              │
│  └── No graceful degradation                                                               │
│                                                                                              │
│  ACCURACY                                                                                   │
│  ├── No deduplication                                                                       │
│  ├── Basic fraud detection only                                                            │
│  └── Lost clicks on failures                                                               │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## What We Need: Deep Dives

The following deep dives will address each problem:

| Deep Dive | Problems Addressed | Key Improvement |
|-----------|-------------------|-----------------|
| **High-Throughput Ingestion** | P1, P2, P10 | Async processing with Kafka |
| **Lambda Architecture** | P4, P5 | Real-time + batch processing |
| **Fraud Detection Pipeline** | P3 | ML-based streaming fraud detection |
| **Time-Series Storage** | P5, P8 | ClickHouse for analytics |
| **Distributed Counting** | P6, P9 | Exactly-once processing |
| **Global Distribution** | P7 | Edge computing + geo-routing |

---

## What's Next

The next document contains **all deep dives** that transform this naive architecture into a production-ready system:

1. High-Throughput Click Ingestion
2. Real-time Aggregation with Lambda Architecture  
3. Fraud Detection Pipeline
4. Time-Series Data Storage
5. Distributed Counting at Scale
6. Query Optimization for Analytics

Each deep dive will:
- Explain the concept
- Show the naive approach first
- Present the optimized solution
- Include performance analysis
- Show architecture improvements

[Next: Deep Dives →](./04-deep-dives.md)

---

[← Previous: API Design](./02-api-design.md) | [Next: Deep Dives →](./04-deep-dives.md)

