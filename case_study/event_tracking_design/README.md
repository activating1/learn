# 📊 Event Tracking System - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable event tracking and analytics system (similar to Segment, Mixpanel, or Amplitude). The system ingests events from mobile/web clients, stores them reliably, and supports real-time queries such as "clicks per hour for the last 24 hours" — handling millions of events per second with a resilient client SDK.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Daily Active Users (DAU) | 100 million | Across all client apps |
| Events per user per day | 50 | Clicks, page views, custom events |
| Events per day | 5 billion | 100M × 50 |
| Events per second (avg) | ~58,000 | 5B / 86,400 |
| Events per second (peak) | ~300,000 | 5x peak during traffic spikes |
| Avg event size | 500 bytes | JSON with properties |
| Daily data ingestion | ~2.5 TB | 5B × 500 bytes |
| Retention period | 90 days raw, 2 years aggregated | Balance cost with analytics needs |

## Document Structure

```
event_tracking_design/
├── README.md                           # This file
└── hld/
    ├── 01-requirements-and-entities.md # Functional & Non-Functional Requirements
    ├── 02-api-design.md                # API & SDK Specifications
    ├── 03-basic-hld.md                 # Naive V1 Architecture
    ├── 04-deep-dives.md                # All Deep Dives
    └── 05-final-hld.md                 # Complete Optimized Architecture
```

## Reading Order

1. **Start Here** → [Requirements & Entities](hld/01-requirements-and-entities.md)
2. **APIs** → [API Design](hld/02-api-design.md)
3. **Naive Design** → [Basic HLD V1](hld/03-basic-hld.md)
4. **Deep Dives** → [All Optimizations](hld/04-deep-dives.md)
   - Client SDK Design (Reliability, Batching, Offline Support)
   - Ingestion Pipeline & Buffering
   - Real-Time Stream Processing (Hourly Aggregation)
   - Storage Strategy (Hot/Warm/Cold)
   - Handling Traffic Spikes (Back-pressure & Auto-scaling)
   - Query Engine for Analytics
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Client SDK | Batch + local persist + retry | Reliability over low latency |
| Ingestion | Kafka as durable buffer | Handle spikes, decouple producers/consumers |
| Stream Processing | Apache Flink | Exactly-once, tumbling windows, low latency |
| Real-time Metrics | Redis Time Series | Sub-second aggregated query responses |
| Raw Storage | S3 (Parquet) | Cost-effective, columnar for analytics |
| Analytics DB | ClickHouse | Columnar, fast aggregations on billions of rows |
| Spike Handling | Kafka + auto-scaling consumers | Natural back-pressure, elastic processing |

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| Event ingestion (API ack) | < 50ms | 30ms |
| Real-time metric query | < 200ms | 100ms |
| Hourly aggregation delay | < 2 minutes | 1 minute |
| SDK batch flush | < 100ms | 60ms |
| Historical query (90 days) | < 5s | 3s |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
