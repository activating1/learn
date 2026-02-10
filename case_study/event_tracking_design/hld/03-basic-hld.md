# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive architecture for the event tracking system.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────┐
  │   Mobile/Web    │
  │   Clients       │
  │                 │
  │   SDK: fire &   │
  │   forget (no    │
  │   batching,     │
  │   no retry)     │
  └────────┬────────┘
           │  HTTP POST per event
           ▼
  ┌──────────────────────────────┐
  │      Load Balancer           │
  └──────────────┬───────────────┘
                 │
       ┌─────────┼─────────┐
       ▼         ▼         ▼
  ┌─────────┐ ┌─────────┐ ┌─────────┐
  │ API 1   │ │ API 2   │ │ API N   │
  │         │ │         │ │         │
  │ 1. Parse│ │         │ │         │
  │ 2. Write│ │         │ │         │
  │    to DB│ │         │ │         │
  │ 3. 200  │ │         │ │         │
  └────┬────┘ └────┬────┘ └────┬────┘
       │           │           │
       └───────────┼───────────┘
                   │
                   ▼
  ┌──────────────────────────────┐
  │     Primary PostgreSQL DB    │
  │                              │
  │  events table:               │
  │  event_id | event_type |     │
  │  device_id | user_id |       │
  │  timestamp | properties |    │
  │                              │
  │  (All events in one table)   │
  └──────────────────────────────┘

  Query: "Clicks per hour for last 24 hours"

  SELECT date_trunc('hour', timestamp) as hour,
         COUNT(*) as click_count
  FROM events
  WHERE event_type = 'click'
    AND timestamp > NOW() - INTERVAL '24 hours'
  GROUP BY hour
  ORDER BY hour;

  → Full table scan on billions of rows!
```

---

## 3. Problems with V1

```
┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: Fire & Forget   │  ~5-15% event loss   │  Network errors, app crashes, │
│  SDK                 │  on mobile           │  server unreachable = events  │
│                      │                      │  silently dropped             │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: Per-Event HTTP  │  300K HTTP calls/sec │  Each event = 1 HTTP request  │
│  Requests            │  at peak             │  = massive overhead (headers, │
│                      │                      │  TLS handshake, connections)  │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: Sync DB Write   │  DB write bottleneck │  300K writes/sec exceeds     │
│                      │  API blocked waiting │  PostgreSQL capacity (~50K)   │
│                      │  for DB              │  API latency spikes to 1s+   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: COUNT(*) Query  │  Query takes 30-60s  │  GROUP BY on 5B rows per day │
│  on Raw Events       │  (target: 200ms)     │  = full table scan           │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: No Spike        │  System crashes      │  Flash sale = 5x traffic     │
│  Handling            │  during spikes       │  DB connection pool exhausted │
│                      │                      │  All events lost              │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: Single DB       │  Storage + query     │  5B events/day × 90 days     │
│                      │  bottleneck          │  = 450B rows in one table     │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: No Idempotency  │  Duplicate counting  │  Client retries create        │
│                      │                      │  duplicate events             │
│                      │                      │                               │
└──────────────────────┴──────────────────────┴───────────────────────────────┘
```

---

## 4. Optimization Roadmap

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          OPTIMIZATION ROADMAP                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Deep Dive 1: Client SDK (Reliability)                                      │
│  Solve: P1 (Fire & forget), P2 (Per-event HTTP), P7 (No idempotency)      │
│                                                                              │
│  Deep Dive 2: Ingestion Pipeline & Buffering                               │
│  Solve: P3 (Sync DB write), P5 (No spike handling)                         │
│                                                                              │
│  Deep Dive 3: Stream Processing (Real-time Aggregation)                    │
│  Solve: P4 (COUNT(*) on raw events)                                        │
│                                                                              │
│  Deep Dive 4: Storage Strategy (Hot/Warm/Cold)                             │
│  Solve: P6 (Single DB)                                                     │
│                                                                              │
│  Deep Dive 5: Traffic Spike Handling                                       │
│  Solve: P5 (System crashes during spikes)                                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
