# 🎯 Final High-Level Design

[← Previous: Storage & Counting](./07-deep-dive-storage.md) | [Back to README →](../README.md)

---

## Overview

This document presents the complete, production-ready architecture for the Ad Click Aggregator system, incorporating all optimizations from the deep dives.

---

## 1. Complete Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                                                      │
│                                    AD CLICK AGGREGATOR - FINAL ARCHITECTURE                                          │
│                                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

                                    ┌─────────────────────────────────────┐
                                    │           GLOBAL USERS              │
                                    │        (500M DAU, Global)           │
                                    └───────────────────┬─────────────────┘
                                                        │
                                                        ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                              EDGE LAYER                                                              │
│                                                                                                                      │
│    ┌─────────────┐      ┌─────────────┐      ┌─────────────┐      ┌─────────────┐      ┌─────────────┐             │
│    │    CDN      │      │    CDN      │      │    CDN      │      │    CDN      │      │    CDN      │             │
│    │  (US-East)  │      │  (US-West)  │      │  (EU-West)  │      │  (AP-Tokyo) │      │ (AP-Sydney) │             │
│    └──────┬──────┘      └──────┬──────┘      └──────┬──────┘      └──────┬──────┘      └──────┬──────┘             │
│           │                    │                    │                    │                    │                     │
│           └────────────────────┴────────────────────┴────────────────────┴────────────────────┘                     │
│                                                     │                                                                │
│                                              Global Load Balancer                                                   │
│                                               (Geo-routing)                                                         │
│                                                     │                                                                │
└─────────────────────────────────────────────────────┼────────────────────────────────────────────────────────────────┘
                                                      │
                ┌─────────────────────────────────────┼─────────────────────────────────────┐
                │                                     │                                     │
                ▼                                     ▼                                     ▼
┌───────────────────────────────┐   ┌───────────────────────────────┐   ┌───────────────────────────────┐
│        REGION: US-EAST        │   │        REGION: EU-WEST        │   │       REGION: AP-TOKYO        │
│                               │   │                               │   │                               │
│  ┌─────────────────────────┐  │   │  ┌─────────────────────────┐  │   │  ┌─────────────────────────┐  │
│  │   CLICK COLLECTORS      │  │   │  │   CLICK COLLECTORS      │  │   │  │   CLICK COLLECTORS      │  │
│  │   (10 instances)        │  │   │  │   (8 instances)         │  │   │  │   (6 instances)         │  │
│  │   Stateless, K8s        │  │   │  │   Stateless, K8s        │  │   │  │   Stateless, K8s        │  │
│  └───────────┬─────────────┘  │   │  └───────────┬─────────────┘  │   │  └───────────┬─────────────┘  │
│              │                │   │              │                │   │              │                │
│              ▼                │   │              ▼                │   │              ▼                │
│  ┌─────────────────────────┐  │   │  ┌─────────────────────────┐  │   │  ┌─────────────────────────┐  │
│  │      KAFKA CLUSTER      │  │   │  │      KAFKA CLUSTER      │  │   │  │      KAFKA CLUSTER      │  │
│  │   (6 brokers, 64 parts) │  │   │  │   (6 brokers, 64 parts) │  │   │  │   (6 brokers, 64 parts) │  │
│  │                         │  │   │  │                         │  │   │  │                         │  │
│  │   Topics:               │  │   │  │   Topics:               │  │   │  │   Topics:               │  │
│  │   • clicks-raw          │  │   │  │   • clicks-raw          │  │   │  │   • clicks-raw          │  │
│  │   • clicks-validated    │  │   │  │   • clicks-validated    │  │   │  │   • clicks-validated    │  │
│  │   • clicks-aggregated   │  │   │  │   • clicks-aggregated   │  │   │  │   • clicks-aggregated   │  │
│  └───────────┬─────────────┘  │   │  └───────────┬─────────────┘  │   │  └───────────┬─────────────┘  │
│              │                │   │              │                │   │              │                │
└──────────────┼────────────────┘   └──────────────┼────────────────┘   └──────────────┼────────────────┘
               │                                   │                                   │
               └───────────────────────────────────┼───────────────────────────────────┘
                                                   │
                                        Cross-region replication
                                        (MirrorMaker 2)
                                                   │
                                                   ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                        STREAM PROCESSING LAYER                                                       │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                    APACHE FLINK CLUSTER                                                      │   │
│   │                              (32 Task Managers, 128 slots)                                                   │   │
│   │                                                                                                              │   │
│   │   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐   │   │
│   │   │  JOB 1: Fraud Detection                                                                              │   │   │
│   │   │  ─────────────────────                                                                               │   │   │
│   │   │  clicks-raw → Feature Extraction → Rule Engine → ML Scoring → clicks-validated / clicks-fraud       │   │   │
│   │   │                                                                                                      │   │   │
│   │   │  Parallelism: 32 | Checkpointing: 60s | State Backend: RocksDB                                      │   │   │
│   │   └─────────────────────────────────────────────────────────────────────────────────────────────────────┘   │   │
│   │                                                                                                              │   │
│   │   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐   │   │
│   │   │  JOB 2: Real-time Aggregation                                                                        │   │   │
│   │   │  ────────────────────────────                                                                        │   │   │
│   │   │  clicks-validated → Dedup → KeyBy(campaign) → Window(1min) → Aggregate → Redis + ClickHouse         │   │   │
│   │   │                                                                                                      │   │   │
│   │   │  Parallelism: 64 | Exactly-Once | Allowed Lateness: 5min                                            │   │   │
│   │   └─────────────────────────────────────────────────────────────────────────────────────────────────────┘   │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                    ML SERVING CLUSTER                                                        │   │
│   │                              (NVIDIA Triton, 4 GPU instances)                                               │   │
│   │                                                                                                              │   │
│   │   Models: XGBoost (v2.3) + LightGBM (v1.8) + Neural Network (v3.1)                                         │   │
│   │   Latency: P99 < 8ms | Throughput: 40,000 inferences/sec                                                    │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                   │
                                                   │
                    ┌──────────────────────────────┼──────────────────────────────┐
                    │                              │                              │
                    ▼                              ▼                              ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                              DATA LAYER                                                              │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                         REDIS CLUSTER                                                        │   │
│   │                                    (12 nodes, 384 GB RAM)                                                   │   │
│   │                                                                                                              │   │
│   │   ┌───────────────────────┐  ┌───────────────────────┐  ┌───────────────────────┐                          │   │
│   │   │   Real-time Aggs      │  │   Bloom Filters       │  │   Session Cache       │                          │   │
│   │   │   (last 24 hours)     │  │   (Deduplication)     │  │   (Rate Limiting)     │                          │   │
│   │   │                       │  │                       │  │                       │                          │   │
│   │   │   Keys: 50M           │  │   Keys: 100K          │  │   Keys: 100M          │                          │   │
│   │   │   Memory: 64 GB       │  │   Memory: 12 GB       │  │   Memory: 32 GB       │                          │   │
│   │   └───────────────────────┘  └───────────────────────┘  └───────────────────────┘                          │   │
│   │                                                                                                              │   │
│   │   TTL: Minute aggs (24h) | Hour aggs (7d) | Day aggs (30d)                                                  │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                       CLICKHOUSE CLUSTER                                                     │   │
│   │                               (3 shards × 3 replicas = 9 nodes)                                              │   │
│   │                                                                                                              │   │
│   │   ┌────────────────────┐   ┌────────────────────┐   ┌────────────────────┐   ┌────────────────────┐        │   │
│   │   │    HOT TIER        │   │    WARM TIER       │   │    COLD TIER       │   │   ARCHIVE TIER     │        │   │
│   │   │    (0-7 days)      │   │   (7-30 days)      │   │   (30-90 days)     │   │    (90+ days)      │        │   │
│   │   │                    │   │                    │   │                    │   │                    │        │   │
│   │   │   NVMe SSD         │   │   SSD              │   │   HDD              │   │   S3               │        │   │
│   │   │   7 TB             │   │   23 TB            │   │   60 TB            │   │   300 TB           │        │   │
│   │   │   P99: 5ms         │   │   P99: 20ms        │   │   P99: 100ms       │   │   P99: minutes     │        │   │
│   │   └────────────────────┘   └────────────────────┘   └────────────────────┘   └────────────────────┘        │   │
│   │                                                                                                              │   │
│   │   Tables: click_events (raw) | click_aggregations (minute/hour/day) | with HyperLogLog                     │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                       POSTGRESQL CLUSTER                                                     │   │
│   │                                 (Primary + 2 Replicas, Patroni HA)                                          │   │
│   │                                                                                                              │   │
│   │   Tables: advertisers | campaigns | ads | publishers (OLTP metadata)                                        │   │
│   │   Size: ~100 GB | Connections: 1000 max | Replication: Synchronous                                          │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                   │
                                                   │
                                                   ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                            API / SERVING LAYER                                                       │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                         API GATEWAY                                                          │   │
│   │                              (Kong / AWS API Gateway, Rate Limiting)                                        │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                   │                                                                  │
│              ┌────────────────────────────────────┼────────────────────────────────────┐                            │
│              │                                    │                                    │                            │
│              ▼                                    ▼                                    ▼                            │
│   ┌─────────────────────────┐      ┌─────────────────────────┐      ┌─────────────────────────┐                    │
│   │    QUERY SERVICE        │      │   CAMPAIGN SERVICE      │      │   REPORTING SERVICE     │                    │
│   │    (8 instances)        │      │   (4 instances)         │      │   (4 instances)         │                    │
│   │                         │      │                         │      │                         │                    │
│   │  • Aggregation queries  │      │  • CRUD operations      │      │  • Async report gen     │                    │
│   │  • Real-time metrics    │      │  • Targeting rules      │      │  • Billing reports      │                    │
│   │  • Query routing        │      │  • Budget management    │      │  • Fraud reports        │                    │
│   │    (Redis/ClickHouse)   │      │                         │      │  • Export to S3         │                    │
│   └─────────────────────────┘      └─────────────────────────┘      └─────────────────────────┘                    │
│                                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                   │
                                                   ▼
                              ┌─────────────────────────────────────┐
                              │            CONSUMERS                 │
                              │                                      │
                              │  • Advertiser Dashboards             │
                              │  • Publisher Portals                 │
                              │  • Internal Analytics                │
                              │  • Billing Systems                   │
                              │  • Third-party Integrations          │
                              │                                      │
                              └─────────────────────────────────────┘
```

---

## 2. Request Flows

### 2.1 Click Tracking Flow (Optimized)

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                          CLICK TRACKING FLOW                                                         │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

    User                CDN           Collector        Kafka           Flink          ML          Storage
      │                  │               │              │               │             │             │
      │  Click Ad        │               │              │               │             │             │
      │─────────────────▶│               │              │               │             │             │
      │                  │               │              │               │             │             │
      │    (10ms)        │  Route to     │              │               │             │             │
      │                  │  nearest      │              │               │             │             │
      │                  │─────────────▶│              │               │             │             │
      │                  │    (2ms)      │              │               │             │             │
      │                  │               │  Validate    │               │             │             │
      │                  │               │  + Enrich    │               │             │             │
      │                  │               │   (5ms)      │               │             │             │
      │                  │               │              │               │             │             │
      │                  │               │  Send async  │               │             │             │
      │                  │               │─────────────▶│               │             │             │
      │                  │               │    (1ms)     │               │             │             │
      │                  │               │              │               │             │             │
      │  302 Redirect    │◀──────────────│              │               │             │             │
      │◀─────────────────│               │              │               │             │             │
      │     (2ms)        │               │              │               │             │             │
      │                  │               │              │               │             │             │
      │                  │               │              │               │             │             │
      │  TOTAL: ~20ms ✓  │               │              │               │             │             │
      │                  │               │              │               │             │             │
      │                  │               │              │  Consume      │             │             │
      │                  │               │              │──────────────▶│             │             │
      │                  │               │              │    (async)    │             │             │
      │                  │               │              │               │  ML Score   │             │
      │                  │               │              │               │────────────▶│             │
      │                  │               │              │               │   (8ms)     │             │
      │                  │               │              │               │◀────────────│             │
      │                  │               │              │               │             │             │
      │                  │               │              │               │  Aggregate  │             │
      │                  │               │              │               │  + Dedup    │             │
      │                  │               │              │               │   (5ms)     │             │
      │                  │               │              │               │             │             │
      │                  │               │              │               │────────────────────────────▶│
      │                  │               │              │               │  Write to Redis + CH       │
      │                  │               │              │               │       (10ms)               │
      │                  │               │              │               │             │             │
      │                  │               │              │               │             │             │

LATENCY BREAKDOWN:
──────────────────

User-facing (blocking):
  CDN edge:          10ms
  Collector:          5ms (validate, enrich, Kafka send)
  Return redirect:    5ms
  ─────────────────────────
  TOTAL:            ~20ms  ✓ (Target: <50ms)

Background (async):
  Kafka → Flink:     50ms (batch + process)
  ML scoring:         8ms
  Aggregation:        5ms
  Storage write:     10ms
  ─────────────────────────
  TOTAL E2E:        ~100ms to storage
```

### 2.2 Query Flow (Optimized)

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                          QUERY FLOW (AGGREGATIONS)                                                   │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

    Dashboard        API Gateway      Query Service        Redis          ClickHouse
        │                │                 │                 │                │
        │  GET /metrics  │                 │                 │                │
        │  ?range=24h    │                 │                 │                │
        │───────────────▶│                 │                 │                │
        │                │                 │                 │                │
        │                │  Route + Auth   │                 │                │
        │                │────────────────▶│                 │                │
        │                │     (5ms)       │                 │                │
        │                │                 │                 │                │
        │                │                 │  Query Router   │                │
        │                │                 │  decides:       │                │
        │                │                 │  range < 24h    │                │
        │                │                 │  → Redis        │                │
        │                │                 │                 │                │
        │                │                 │  MGET keys      │                │
        │                │                 │────────────────▶│                │
        │                │                 │     (5ms)       │                │
        │                │                 │                 │                │
        │                │                 │◀────────────────│                │
        │                │                 │   Aggregations  │                │
        │                │                 │                 │                │
        │◀───────────────────────────────────                │                │
        │  Response: 15ms total ✓         │                 │                │
        │                │                 │                 │                │


    For range > 24 hours:
    ─────────────────────
        │                │                 │                 │                │
        │  GET /metrics  │                 │                 │                │
        │  ?range=7d     │                 │                 │                │
        │───────────────▶│────────────────▶│                 │                │
        │                │                 │                 │                │
        │                │                 │  Query Router:  │                │
        │                │                 │  range > 24h    │                │
        │                │                 │  → ClickHouse   │                │
        │                │                 │                 │                │
        │                │                 │  SELECT with    │                │
        │                │                 │  HLL merge      │                │
        │                │                 │─────────────────────────────────▶│
        │                │                 │     (45ms)      │                │
        │                │                 │                 │                │
        │                │                 │◀─────────────────────────────────│
        │                │                 │   Pre-aggregated result         │
        │                │                 │                 │                │
        │◀───────────────────────────────────                │                │
        │  Response: 55ms total ✓         │                 │                │
        │                │                 │                 │                │
```

---

## 3. Final Performance Metrics

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                       PERFORMANCE METRICS SUMMARY                                                    │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│  METRIC                          │  V1 (NAIVE)          │  FINAL (OPTIMIZED)   │  IMPROVEMENT       │  TARGET       │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                                      │
│  LATENCY                                                                                                             │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Click Tracking (P99)            │  120 ms              │  20 ms               │  6x faster          │  < 50 ms     │
│  Query - Real-time (P99)         │  30 sec              │  15 ms               │  2,000x faster      │  < 100 ms    │
│  Query - 7 day (P99)             │  5 min               │  55 ms               │  5,400x faster      │  < 200 ms    │
│  Data Freshness                  │  5-10 min            │  1-2 sec             │  300x fresher       │  < 1 min     │
│                                                                                                                      │
│  THROUGHPUT                                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Max Clicks/sec                  │  10,000              │  200,000             │  20x higher         │  > 50,000    │
│  Query QPS                       │  10                  │  10,000              │  1,000x higher      │  > 1,000     │
│  Peak Handling                   │  Crash               │  Buffer + Scale      │  ∞                  │  3x baseline │
│                                                                                                                      │
│  ACCURACY                                                                                                            │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Fraud Detection Rate            │  40%                 │  95%                 │  2.4x better        │  > 90%       │
│  False Positive Rate             │  5%                  │  0.1%                │  50x better         │  < 0.5%      │
│  Duplicate Rate                  │  5%                  │  0.01%               │  500x better        │  < 0.1%      │
│  Data Accuracy (billing)         │  95%                 │  99.99%              │  Billing-ready      │  > 99.9%     │
│                                                                                                                      │
│  COST                                                                                                                │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Storage (monthly)               │  $39,000             │  $5,900              │  85% savings        │  < $10,000   │
│  Fraud Blocked (daily)           │  $50M                │  $118.75M            │  2.4x more          │  > $100M     │
│  Infrastructure (monthly)        │  $25,000             │  $45,000             │  (more robust)      │  < $50,000   │
│                                                                                                                      │
│  RELIABILITY                                                                                                         │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Availability                    │  99%                 │  99.99%              │  52 min/yr downtime │  > 99.9%     │
│  Data Durability                 │  95%                 │  99.9999%            │  Enterprise-grade   │  > 99.99%    │
│  Recovery Time (RTO)             │  1 hour              │  5 minutes           │  12x faster         │  < 15 min    │
│  Recovery Point (RPO)            │  5 minutes           │  0 (exactly-once)    │  Zero data loss     │  < 1 min     │
│                                                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Technology Stack

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                          TECHNOLOGY STACK                                                            │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│  LAYER                │  TECHNOLOGY                    │  WHY THIS CHOICE                                           │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                                      │
│  EDGE / CDN           │  Cloudflare / Fastly          │  Global presence, DDoS protection, edge compute            │
│                                                                                                                      │
│  Load Balancer        │  AWS ALB / NGINX              │  Layer 7 routing, health checks, SSL termination           │
│                                                                                                                      │
│  Click Collectors     │  Go / Rust                    │  Minimal latency, high concurrency, small memory footprint │
│                                                                                                                      │
│  Message Queue        │  Apache Kafka                 │  Durability, exactly-once semantics, high throughput        │
│                                                                                                                      │
│  Stream Processing    │  Apache Flink                 │  Exactly-once, stateful processing, low latency windows    │
│                                                                                                                      │
│  ML Serving           │  NVIDIA Triton                │  GPU acceleration, multi-model, low latency inference      │
│                                                                                                                      │
│  ML Models            │  XGBoost + LightGBM + PyTorch │  Ensemble for accuracy, fast inference                      │
│                                                                                                                      │
│  Real-time Cache      │  Redis Cluster                │  Sub-millisecond reads, Bloom filters, HyperLogLog         │
│                                                                                                                      │
│  Analytics DB         │  ClickHouse                   │  Column-oriented, 100x faster than PostgreSQL for OLAP     │
│                                                                                                                      │
│  Metadata DB          │  PostgreSQL + Patroni         │  ACID, mature tooling, HA with Patroni                     │
│                                                                                                                      │
│  Object Storage       │  AWS S3 / MinIO               │  Archive tier, cost-effective, 11 9's durability           │
│                                                                                                                      │
│  API Services         │  Go / Python FastAPI          │  Go for hot path, Python for complex logic                 │
│                                                                                                                      │
│  Orchestration        │  Kubernetes                   │  Auto-scaling, self-healing, declarative                    │
│                                                                                                                      │
│  Monitoring           │  Prometheus + Grafana         │  Metrics collection, alerting, dashboards                   │
│                                                                                                                      │
│  Logging              │  ELK Stack / Loki             │  Centralized logs, search, correlation                      │
│                                                                                                                      │
│  Tracing              │  Jaeger / Zipkin              │  Distributed tracing, latency analysis                      │
│                                                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Key Design Decisions

| Decision | Choice | Alternatives Considered | Rationale |
|----------|--------|------------------------|-----------|
| **Ingestion Pattern** | Async with Kafka | Sync DB writes, AWS Kinesis | Kafka provides exactly-once, high durability, and ecosystem |
| **Stream Processor** | Apache Flink | Spark Streaming, Kafka Streams | Flink has true streaming (not micro-batch), better exactly-once |
| **Analytics DB** | ClickHouse | Druid, Pinot, BigQuery | ClickHouse has best single-node performance, SQL support |
| **Fraud Detection** | ML Ensemble | Rules only, Single model | Ensemble catches more fraud with lower false positives |
| **Unique Counting** | HyperLogLog | Exact counting | 300,000x memory reduction with <1% error |
| **Deduplication** | Multi-level (local→Flink→Redis→CH) | Single-level | Each level catches different duplicate types |
| **Data Tiering** | Hot/Warm/Cold/Archive | Single tier | 85% cost reduction while maintaining performance |
| **Global Architecture** | Multi-region with local processing | Single region | <20ms latency globally, regional compliance |

---

## 6. Production Considerations

### 6.1 Monitoring & Alerting

```yaml
# Key metrics to monitor
monitoring:
  # Ingestion Health
  click_ingestion_rate:
    description: "Clicks per second being ingested"
    alert_if: < 10000 for 5m  # Sudden drop
    
  kafka_consumer_lag:
    description: "Messages behind real-time"
    alert_if: > 100000 for 2m  # Processing falling behind
    
  click_latency_p99:
    description: "End-to-end click tracking latency"
    alert_if: > 50ms for 5m
    
  # Fraud Detection
  fraud_detection_rate:
    description: "Percentage of clicks flagged as fraud"
    alert_if: < 0.15 or > 0.35  # Anomaly in either direction
    
  ml_inference_latency_p99:
    description: "ML model inference time"
    alert_if: > 15ms for 5m
    
  # Query Performance
  query_latency_p99:
    description: "Dashboard query latency"
    alert_if: > 200ms for 5m
    
  redis_hit_rate:
    description: "Cache hit ratio"
    alert_if: < 0.80 for 15m  # Cache not warming properly
    
  # Storage Health
  clickhouse_query_time:
    description: "ClickHouse query execution time"
    alert_if: > 5s for 10m
    
  disk_usage_percent:
    description: "Storage utilization"
    alert_if: > 80%

# Dashboard panels
dashboards:
  operations:
    - Ingestion rate (clicks/sec)
    - Kafka lag by partition
    - Flink checkpoint duration
    - Redis memory usage
    - ClickHouse query time distribution
    
  business:
    - Real-time click volume
    - Fraud rate trending
    - Top campaigns by spend
    - Publisher performance
    - Conversion rate
```

### 6.2 Capacity Planning

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                         CAPACITY PLANNING                                                            │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

Current Scale:
──────────────
    Daily clicks: 1 billion
    Peak rate: 50,000/sec
    Storage growth: 1 TB/day raw, 100 GB/day aggregated
    
Scaling Triggers:
─────────────────

Component           │ Current Capacity │ Scale Trigger        │ Scaling Action
────────────────────┼──────────────────┼──────────────────────┼────────────────────────────
Click Collectors    │ 100K/sec         │ CPU > 70%            │ Add pods (HPA)
Kafka              │ 500K/sec          │ Lag > 100K msgs      │ Add partitions + brokers
Flink              │ 200K/sec          │ Checkpoint time > 2m │ Add task slots
Redis              │ 1M ops/sec        │ Memory > 80%         │ Add shards
ClickHouse         │ 10K queries/sec   │ Query P99 > 1s       │ Add replicas/shards
ML Serving         │ 40K inf/sec       │ Latency P99 > 15ms   │ Add GPU instances

Growth Projection (12 months):
──────────────────────────────
    Expected growth: 3x
    Peak target: 150,000 clicks/sec
    Storage target: 3 TB/day raw
    
    Infrastructure additions needed:
    - 2x Kafka brokers
    - 2x Flink task managers
    - 50% more ClickHouse storage
    - 2x ML GPU instances
```

### 6.3 Disaster Recovery

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                         DISASTER RECOVERY                                                            │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

RTO (Recovery Time Objective): 5 minutes
RPO (Recovery Point Objective): 0 (no data loss)

Backup Strategy:
────────────────

Component           │ Backup Method                    │ Frequency   │ Retention
────────────────────┼──────────────────────────────────┼─────────────┼─────────────
Kafka              │ Cross-region replication          │ Real-time   │ 7 days
ClickHouse         │ Incremental to S3                │ Hourly      │ 90 days
PostgreSQL         │ WAL streaming to standby          │ Real-time   │ 30 days
Redis              │ RDB snapshots + AOF              │ Every 5 min │ 24 hours
Flink Checkpoints  │ S3 checkpoint storage            │ Every 60 sec│ 24 hours

Failover Procedures:
────────────────────

1. Region Failure:
   - Traffic automatically routes to healthy region (DNS failover)
   - Kafka MirrorMaker replicates data to DR region
   - Flink jobs resume from last checkpoint in DR
   - ClickHouse replicas in DR region serve queries
   
2. Kafka Broker Failure:
   - Automatic leader election (<5 sec)
   - Producers retry to new leader
   - No data loss with acks=all
   
3. Flink Job Failure:
   - Automatic restart from last checkpoint
   - Exactly-once semantics preserved
   - Temporary lag while catching up
   
4. ClickHouse Node Failure:
   - Queries automatically route to replicas
   - ZooKeeper coordinates replica promotion
   - Manual intervention for permanent loss
```

---

## 7. Summary: Problems Solved

| Problem | V1 Status | Final Status | Solution |
|---------|-----------|--------------|----------|
| **P1: Synchronous DB writes** | ❌ 120ms latency | ✅ 20ms | Async Kafka ingestion |
| **P2: Single DB bottleneck** | ❌ 10K/sec max | ✅ 200K/sec | Kafka + ClickHouse |
| **P3: No fraud detection** | ❌ 40% detection | ✅ 95% detection | ML ensemble pipeline |
| **P4: 5-min aggregation lag** | ❌ Stale data | ✅ 1-2 sec freshness | Flink streaming |
| **P5: Slow queries** | ❌ 30 sec | ✅ 50ms | ClickHouse + pre-aggregation |
| **P6: No deduplication** | ❌ 5% duplicates | ✅ 0.01% | Multi-level dedup |
| **P7: Single region** | ❌ 200ms for Asia | ✅ 20ms globally | Multi-region deployment |
| **P8: No data tiering** | ❌ $39K/mo storage | ✅ $5.9K/mo | Hot/warm/cold/archive |
| **P9: Lost clicks** | ❌ 5% lost on failures | ✅ 0% | Exactly-once processing |
| **P10: No backpressure** | ❌ Crashes under load | ✅ Graceful | Kafka buffering |

---

## 8. Future Improvements

| Improvement | Description | Priority |
|-------------|-------------|----------|
| **Privacy-preserving attribution** | Implement differential privacy for user-level reporting | High |
| **Real-time bidding integration** | Connect to RTB exchanges for programmatic buying | High |
| **Auto-ML pipeline** | Automated model retraining when fraud patterns change | Medium |
| **Edge computing** | Process simple fraud rules at CDN edge | Medium |
| **Multi-touch attribution** | Beyond last-click attribution models | Medium |
| **GraphQL API** | Flexible querying for complex dashboard needs | Low |
| **Federated analytics** | Cross-advertiser privacy-safe analytics | Low |

---

## Navigation

| Previous Documents | |
|-------------------|---|
| [Requirements & Entities](./01-requirements-and-entities.md) | Core entities and requirements |
| [API Design](./02-api-design.md) | REST API specifications |
| [Basic HLD](./03-basic-hld.md) | Naive architecture and problems |
| [Deep Dive: Ingestion](./04-deep-dive-ingestion.md) | High-throughput async processing |
| [Deep Dive: Aggregation](./05-deep-dive-aggregation.md) | Lambda architecture |
| [Deep Dive: Fraud](./06-deep-dive-fraud.md) | ML-powered fraud detection |
| [Deep Dive: Storage](./07-deep-dive-storage.md) | ClickHouse, dedup, counting |

---

[← Previous: Storage & Counting](./07-deep-dive-storage.md) | [Back to README →](../README.md)

