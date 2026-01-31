# 📊 Ad Click Aggregator System - High Level Design

## Overview

An Ad Click Aggregator is a critical system in digital advertising that tracks, validates, and aggregates billions of ad impressions and clicks in real-time. It serves as the backbone for advertiser billing, publisher payouts, fraud detection, and analytics.

## Business Context

Digital advertising generates **$500B+ annually** and relies on accurate click tracking. Every click must be:
- Captured with sub-second latency
- Validated for fraud
- Aggregated for billing
- Available for real-time analytics

## Scale Considerations

| Metric | Value | Notes |
|--------|-------|-------|
| Daily Impressions | 100B+ | Peak during prime hours |
| Daily Clicks | 1B+ | ~1% CTR average |
| Click Events/Second | 50,000+ | Peak: 150,000/sec |
| Data Ingestion | 50+ TB/day | Raw event data |
| Query Latency (P99) | < 100ms | Real-time dashboards |
| Data Retention | 90 days hot, 2 years cold | Compliance requirements |

## Document Structure

### 📋 [1. Requirements & Entities](./hld/01-requirements-and-entities.md)
- Functional Requirements
- Non-Functional Requirements
- Core Entities & Relationships
- Data Models with Examples

### 🔌 [2. API Design](./hld/02-api-design.md)
- Click Tracking APIs
- Aggregation Query APIs
- Campaign Management APIs
- Reporting APIs

### 🏗️ [3. Basic HLD (V1 - Naive)](./hld/03-basic-hld.md)
- Initial Architecture
- Component Responsibilities
- Request Flows
- **Problems Identified**

### 🔬 Deep Dives

#### ⚡ [4. High-Throughput Ingestion](./hld/04-deep-dive-ingestion.md)
- Async processing with Kafka
- Fire-and-forget patterns
- Backpressure handling

#### 🔄 [5. Lambda Architecture & Aggregation](./hld/05-deep-dive-aggregation.md)
- Real-time stream processing with Flink
- Pre-aggregation strategies
- Late event handling

#### 🛡️ [6. Fraud Detection Pipeline](./hld/06-deep-dive-fraud.md)
- ML-powered fraud detection
- Feature engineering
- Real-time scoring

#### 💾 [7. Storage, Counting & Deduplication](./hld/07-deep-dive-storage.md)
- ClickHouse for analytics
- HyperLogLog for unique counting
- Multi-level deduplication
- Data tiering strategy

### 🎯 [8. Final HLD](./hld/08-final-hld.md)
- Complete Architecture
- Performance Metrics
- Technology Stack
- Production Considerations

---

## Key Challenges

| Challenge | Why It's Hard | Our Approach |
|-----------|---------------|--------------|
| **Scale** | 50K+ events/sec continuous | Kafka + Flink streaming |
| **Accuracy** | Billing depends on exact counts | Exactly-once processing |
| **Latency** | Real-time dashboards needed | Pre-aggregation + caching |
| **Fraud** | 20-30% of clicks are fraudulent | ML-based detection |
| **Storage** | Petabytes of historical data | Tiered storage strategy |
| **Consistency** | Distributed aggregation | Windowed counting + reconciliation |

---

## Quick Architecture Preview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         AD CLICK AGGREGATOR SYSTEM                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────┐    ┌─────────┐    ┌─────────────┐    ┌──────────────────────┐ │
│  │   Ad    │───▶│  Click  │───▶│   Kafka     │───▶│  Stream Processing   │ │
│  │ Network │    │ Tracker │    │   Cluster   │    │  (Flink/Spark)       │ │
│  └─────────┘    └─────────┘    └─────────────┘    └──────────┬───────────┘ │
│                                                               │             │
│                      ┌────────────────────────────────────────┼─────┐       │
│                      │                                        ▼     │       │
│                      │  ┌─────────────┐    ┌─────────────────────┐ │       │
│                      │  │   Fraud     │    │    Aggregation      │ │       │
│                      │  │  Detection  │    │      Engine         │ │       │
│                      │  └─────────────┘    └──────────┬──────────┘ │       │
│                      │                                │            │       │
│                      └────────────────────────────────┼────────────┘       │
│                                                       ▼                     │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                         DATA LAYER                                    │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │  │
│  │  │   Redis     │  │  ClickHouse │  │    HDFS     │  │ PostgreSQL  │  │  │
│  │  │  (Real-time)│  │ (Analytics) │  │  (Archive)  │  │  (Metadata) │  │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                       QUERY & REPORTING                               │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │  │
│  │  │  Real-time  │  │   Batch     │  │  Dashboard  │  │   Billing   │  │  │
│  │  │   Query     │  │  Reports    │  │     API     │  │   Service   │  │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Navigation

| # | Document | Description |
|---|----------|-------------|
| 1 | [Requirements & Entities](./hld/01-requirements-and-entities.md) | Functional/Non-functional requirements, entities |
| 2 | [API Design](./hld/02-api-design.md) | REST APIs for tracking, querying, management |
| 3 | [Basic HLD (Naive)](./hld/03-basic-hld.md) | Initial architecture and problems identified |
| 4 | [Deep Dive: Ingestion](./hld/04-deep-dive-ingestion.md) | High-throughput async processing |
| 5 | [Deep Dive: Aggregation](./hld/05-deep-dive-aggregation.md) | Lambda architecture with Flink |
| 6 | [Deep Dive: Fraud](./hld/06-deep-dive-fraud.md) | ML-powered fraud detection |
| 7 | [Deep Dive: Storage](./hld/07-deep-dive-storage.md) | ClickHouse, dedup, counting |
| 8 | [Final HLD](./hld/08-final-hld.md) | Complete production architecture |

**Start here:** [Requirements & Entities →](./hld/01-requirements-and-entities.md)

---

*Last Updated: January 2026*

