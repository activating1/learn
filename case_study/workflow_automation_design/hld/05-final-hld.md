# 🎯 Final High-Level Design

[← Previous: Deep Dives](./04-deep-dives.md) | [Back to README →](../README.md)

---

## Overview

This document presents the complete, production-ready architecture for the Workflow Automation Platform (Workato/Zapier-like system), incorporating all optimizations from the deep dives.

---

## 1. Complete Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                                                      │
│                              WORKFLOW AUTOMATION PLATFORM - FINAL ARCHITECTURE                                       │
│                                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

                                    ┌─────────────────────────────────────┐
                                    │         EXTERNAL APPLICATIONS       │
                                    │     (Slack, Salesforce, Stripe)     │
                                    └───────────────────┬─────────────────┘
                                                        │
                                           Webhooks / Polling / Scheduled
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
│                                          (Geo-routing, DDoS Protection)                                            │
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
│  │   INGESTION LAYER       │  │   │  │   INGESTION LAYER       │  │   │  │   INGESTION LAYER       │  │
│  │                         │  │   │  │                         │  │   │  │                         │  │
│  │  ┌───────────────────┐  │  │   │  │  ┌───────────────────┐  │  │   │  │  ┌───────────────────┐  │  │
│  │  │ Webhook Receivers │  │  │   │  │  │ Webhook Receivers │  │  │   │  │  │ Webhook Receivers │  │  │
│  │  │ (20 instances)    │  │  │   │  │  │ (15 instances)    │  │  │   │  │  │ (10 instances)    │  │  │
│  │  │                   │  │  │   │  │  │                   │  │  │   │  │  │                   │  │  │
│  │  │ - Validate        │  │  │   │  │  │ - Validate        │  │  │   │  │  │ - Validate        │  │  │
│  │  │ - Dedup (Redis)   │  │  │   │  │  │ - Dedup (Redis)   │  │  │   │  │  │ - Dedup (Redis)   │  │  │
│  │  │ - Enqueue (Kafka) │  │  │   │  │  │ - Enqueue (Kafka) │  │  │   │  │  │ - Enqueue (Kafka) │  │  │
│  │  │ - Return 202      │  │  │   │  │  │ - Return 202      │  │  │   │  │  │ - Return 202      │  │  │
│  │  └───────────────────┘  │  │   │  │  └───────────────────┘  │  │   │  │  └───────────────────┘  │  │
│  │                         │  │   │  │                         │  │   │  │                         │  │
│  │  Latency: 30-50ms       │  │   │  │  Latency: 30-50ms       │  │   │  │  Latency: 30-50ms       │  │
│  └───────────┬─────────────┘  │   │  └───────────┬─────────────┘  │   │  └───────────┬─────────────┘  │
│              │                │   │              │                │   │              │                │
│              ▼                │   │              ▼                │   │              ▼                │
│  ┌─────────────────────────┐  │   │  ┌─────────────────────────┐  │   │  ┌─────────────────────────┐  │
│  │    KAFKA CLUSTER        │  │   │  │    KAFKA CLUSTER        │  │   │  │    KAFKA CLUSTER        │  │
│  │    (6 brokers)          │  │   │  │    (6 brokers)          │  │   │  │    (6 brokers)          │  │
│  │                         │  │   │  │                         │  │   │  │                         │  │
│  │  Topics:                │  │   │  │  Topics:                │  │   │  │  Topics:                │  │
│  │  • workflow-triggers    │  │   │  │  • workflow-triggers    │  │   │  │  • workflow-triggers    │  │
│  │    (64 partitions)      │  │   │  │    (64 partitions)      │  │   │  │    (64 partitions)      │  │
│  │  • poll-jobs            │  │   │  │  • poll-jobs            │  │   │  │  • poll-jobs            │  │
│  │  • step-executions      │  │   │  │  • step-executions      │  │   │  │  • step-executions      │  │
│  │  • execution-events     │  │   │  │  • execution-events     │  │   │  │  • execution-events     │  │
│  │  • dead-letter          │  │   │  │  • dead-letter          │  │   │  │  • dead-letter          │  │
│  │                         │  │   │  │                         │  │   │  │                         │  │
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
│                                        ORCHESTRATION LAYER                                                           │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                    ORCHESTRATOR CLUSTER                                                      │   │
│   │                              (24 instances, stateless)                                                       │   │
│   │                                                                                                              │   │
│   │   Responsibilities:                                                                                          │   │
│   │   ├── Consume from workflow-triggers topic                                                                   │   │
│   │   ├── Load workflow definition (cached)                                                                      │   │
│   │   ├── Create/resume execution state                                                                          │   │
│   │   ├── Coordinate step execution sequence                                                                     │   │
│   │   ├── Handle branching logic (if/else, loops)                                                                │   │
│   │   ├── Manage retries and error handling                                                                      │   │
│   │   └── Publish completion events                                                                              │   │
│   │                                                                                                              │   │
│   │   ┌────────────────────────────────────────────────────────────────────────────────────────────────────┐   │   │
│   │   │                                   STATE MACHINE                                                     │   │   │
│   │   │                                                                                                     │   │   │
│   │   │    PENDING ──▶ RUNNING ──▶ [Execute Steps] ──▶ SUCCESS                                             │   │   │
│   │   │                   │               │                                                                 │   │   │
│   │   │                   │               ├──▶ RETRY (with backoff) ──▶ RUNNING                            │   │   │
│   │   │                   │               │                                                                 │   │   │
│   │   │                   │               └──▶ FAILED (max retries) ──▶ DLQ                                │   │   │
│   │   │                   │                                                                                 │   │   │
│   │   │                   └──▶ TIMEOUT ──▶ FAILED                                                          │   │   │
│   │   │                                                                                                     │   │   │
│   │   └────────────────────────────────────────────────────────────────────────────────────────────────────┘   │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                   │                                                                  │
│                                    Dispatch steps to workers                                                        │
│                                                   │                                                                  │
│                    ┌──────────────────────────────┼──────────────────────────────┐                                  │
│                    │                              │                              │                                  │
│                    ▼                              ▼                              ▼                                  │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                       STEP WORKERS                                                           │   │
│   │                                 (60 instances, auto-scaled)                                                  │   │
│   │                                                                                                              │   │
│   │   ┌────────────────────┐   ┌────────────────────┐   ┌────────────────────┐   ┌────────────────────┐        │   │
│   │   │  Transform Worker  │   │   Action Worker    │   │  Condition Worker  │   │    Loop Worker     │        │   │
│   │   │                    │   │                    │   │                    │   │                    │        │   │
│   │   │  - Field mapping   │   │  - API calls       │   │  - If/Else logic   │   │  - For-each loops  │        │   │
│   │   │  - Formulas        │   │  - External I/O    │   │  - Switch cases    │   │  - Batch processing│        │   │
│   │   │  - Filters         │   │  - OAuth handling  │   │  - Expressions     │   │  - Parallel exec   │        │   │
│   │   │                    │   │  - Rate limiting   │   │                    │   │                    │        │   │
│   │   │  CPU: Low          │   │  CPU: Low, I/O High│   │  CPU: Low          │   │  CPU: Medium       │        │   │
│   │   └────────────────────┘   └────────────────────┘   └────────────────────┘   └────────────────────┘        │   │
│   │                                        │                                                                     │   │
│   │                            ┌───────────┴───────────┐                                                        │   │
│   │                            │                       │                                                        │   │
│   │                            ▼                       ▼                                                        │   │
│   │   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐   │   │
│   │   │                              RESILIENCE LAYER                                                        │   │   │
│   │   │                                                                                                      │   │   │
│   │   │   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐            │   │   │
│   │   │   │ Circuit Breaker │   │    Bulkhead     │   │   Rate Limiter  │   │     Timeout     │            │   │   │
│   │   │   │                 │   │                 │   │                 │   │                 │            │   │   │
│   │   │   │ Per connector   │   │ Max 10 parallel │   │ Per connector   │   │ 30s per step    │            │   │   │
│   │   │   │ Open after 5    │   │ per connector   │   │ Token bucket    │   │ 5min per exec   │            │   │   │
│   │   │   │ failures        │   │                 │   │                 │   │                 │            │   │   │
│   │   │   └─────────────────┘   └─────────────────┘   └─────────────────┘   └─────────────────┘            │   │   │
│   │   │                                                                                                      │   │   │
│   │   └─────────────────────────────────────────────────────────────────────────────────────────────────────┘   │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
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
│   │                                    (18 nodes, 540 GB RAM)                                                   │   │
│   │                                                                                                              │   │
│   │   ┌───────────────────────┐  ┌───────────────────────┐  ┌───────────────────────┐  ┌───────────────────────┐│   │
│   │   │   Execution State     │  │   Idempotency Keys    │  │   Workflow Cache      │  │   Rate Limit Counters ││   │
│   │   │   (Hot)               │  │                       │  │                       │  │                       ││   │
│   │   │                       │  │   Bloom filter +      │  │   LRU cache           │  │   Sliding window      ││   │
│   │   │   Current step,       │  │   exact keys          │  │   10K workflows       │  │   per org, connector  ││   │
│   │   │   context, status     │  │                       │  │   TTL: 5 min          │  │                       ││   │
│   │   │                       │  │   TTL: 24 hours       │  │                       │  │                       ││   │
│   │   │   Keys: 500K active   │  │                       │  │                       │  │                       ││   │
│   │   └───────────────────────┘  └───────────────────────┘  └───────────────────────┘  └───────────────────────┘│   │
│   │                                                                                                              │   │
│   │   TTL-based cleanup, pub/sub for distributed events                                                         │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                       POSTGRESQL CLUSTER                                                     │   │
│   │                                 (Primary + 2 Replicas, Patroni HA)                                          │   │
│   │                                                                                                              │   │
│   │   Tables:                                                                                                    │   │
│   │   ├── organizations (100K rows)                                                                              │   │
│   │   ├── workflows (2M rows)                                                                                    │   │
│   │   ├── workflow_versions (10M rows)                                                                           │   │
│   │   ├── connections (2M rows, encrypted credentials)                                                           │   │
│   │   ├── trigger_subscriptions (2M rows)                                                                        │   │
│   │   └── connectors (10K rows)                                                                                  │   │
│   │                                                                                                              │   │
│   │   Size: ~200 GB | Connections: 1000 max | Replication: Synchronous                                          │   │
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
│   │   │   13 TB            │   │   40 TB            │   │   120 TB           │   │   500 TB           │        │   │
│   │   │   P99: 10ms        │   │   P99: 50ms        │   │   P99: 200ms       │   │   P99: minutes     │        │   │
│   │   └────────────────────┘   └────────────────────┘   └────────────────────┘   └────────────────────┘        │   │
│   │                                                                                                              │   │
│   │   Tables: executions (partitioned by month), execution_steps, execution_stats_hourly                        │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                    CREDENTIAL VAULT                                                          │   │
│   │                                    (HashiCorp Vault)                                                        │   │
│   │                                                                                                              │   │
│   │   - Encrypted at rest (AES-256-GCM)                                                                          │   │
│   │   - OAuth tokens auto-rotation                                                                               │   │
│   │   - Audit logging for all access                                                                             │   │
│   │   - Per-org encryption keys                                                                                  │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                   │
                                                   │
                                                   ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                        SCHEDULING LAYER                                                              │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                       POLL SCHEDULER                                                         │   │
│   │                                 (Distributed, 8 instances)                                                   │   │
│   │                                                                                                              │   │
│   │   - Time-bucket based scheduling (spreads load)                                                              │   │
│   │   - Rate limiting per connector                                                                               │   │
│   │   - Cursor management for incremental polling                                                                 │   │
│   │   - Dispatches poll jobs to Kafka                                                                            │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                     SCHEDULE TRIGGER                                                         │   │
│   │                                 (Distributed, 4 instances)                                                   │   │
│   │                                                                                                              │   │
│   │   - Cron expression parsing                                                                                   │   │
│   │   - Leader election for no duplicates                                                                         │   │
│   │   - Timezone-aware scheduling                                                                                 │   │
│   │   - Dispatches scheduled triggers to Kafka                                                                   │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                       POLL WORKERS                                                           │   │
│   │                                    (20 instances)                                                            │   │
│   │                                                                                                              │   │
│   │   - Consume poll-jobs from Kafka                                                                             │   │
│   │   - Execute polls against external APIs                                                                      │   │
│   │   - Rate limiting per connector                                                                               │   │
│   │   - Circuit breaker protection                                                                               │   │
│   │   - Trigger workflows on new data                                                                            │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                   │
                                                   ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                            API / SERVING LAYER                                                       │
│                                                                                                                      │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────┐   │
│   │                                         API GATEWAY                                                          │   │
│   │                              (Kong / AWS API Gateway, Rate Limiting)                                        │   │
│   │                                                                                                              │   │
│   │   - Authentication (JWT, OAuth)                                                                              │   │
│   │   - Rate limiting per org                                                                                    │   │
│   │   - Request validation                                                                                       │   │
│   │   - Routing to services                                                                                      │   │
│   │                                                                                                              │   │
│   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                   │                                                                  │
│              ┌────────────────────────────────────┼────────────────────────────────────┐                            │
│              │                                    │                                    │                            │
│              ▼                                    ▼                                    ▼                            │
│   ┌─────────────────────────┐      ┌─────────────────────────┐      ┌─────────────────────────┐                    │
│   │    WORKFLOW SERVICE     │      │   EXECUTION SERVICE     │      │   CONNECTOR SERVICE     │                    │
│   │    (8 instances)        │      │   (8 instances)         │      │   (4 instances)         │                    │
│   │                         │      │                         │      │                         │                    │
│   │  • Workflow CRUD        │      │  • Execution history    │      │  • Connector registry   │                    │
│   │  • Version management   │      │  • Real-time status     │      │  • OAuth flows          │                    │
│   │  • Template management  │      │  • Replay/cancel        │      │  • Connection testing   │                    │
│   │  • Folder organization  │      │  • Logs and debugging   │      │  • Lookup endpoints     │                    │
│   └─────────────────────────┘      └─────────────────────────┘      └─────────────────────────┘                    │
│              │                                    │                                    │                            │
│              ▼                                    ▼                                    ▼                            │
│   ┌─────────────────────────┐      ┌─────────────────────────┐      ┌─────────────────────────┐                    │
│   │   ANALYTICS SERVICE     │      │    BILLING SERVICE      │      │   NOTIFICATION SERVICE  │                    │
│   │   (4 instances)         │      │   (2 instances)         │      │   (2 instances)         │                    │
│   │                         │      │                         │      │                         │                    │
│   │  • Usage dashboards     │      │  • Quota tracking       │      │  • Error notifications  │                    │
│   │  • Workflow stats       │      │  • Usage metering       │      │  • Webhook alerts       │                    │
│   │  • Trend analysis       │      │  • Invoice generation   │      │  • Slack/Email/SMS      │                    │
│   └─────────────────────────┘      └─────────────────────────┘      └─────────────────────────┘                    │
│                                                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                   │
                                                   ▼
                              ┌─────────────────────────────────────┐
                              │            CONSUMERS                 │
                              │                                      │
                              │  • Customer Dashboards               │
                              │  • Developer API Access              │
                              │  • Mobile Apps                       │
                              │  • Admin Portal                      │
                              │  • Third-party Integrations          │
                              │                                      │
                              └─────────────────────────────────────┘
```

---

## 2. Request Flows

### 2.1 Webhook Trigger Flow (Optimized)

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                          WEBHOOK TRIGGER FLOW                                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

  External     CDN       Webhook       Redis        Kafka      Orchestrator    Step         External
    App                  Receiver     (Dedup)               (24 instances)  Workers          APIs
     │          │           │           │            │            │            │             │
     │  POST /hooks/wf/123  │           │            │            │            │             │
     │─────────────────────▶│           │            │            │            │             │
     │          │           │           │            │            │            │             │
     │    (10ms)│  Route to │           │            │            │            │             │
     │          │  nearest  │           │            │            │            │             │
     │          │─────────▶│           │            │            │            │             │
     │          │   (5ms)   │           │            │            │            │             │
     │          │           │  Check    │            │            │            │             │
     │          │           │  dedup    │            │            │            │             │
     │          │           │──────────▶│            │            │            │             │
     │          │           │   (2ms)   │            │            │            │             │
     │          │           │◀──────────│            │            │            │             │
     │          │           │           │            │            │            │             │
     │          │           │  Enqueue  │            │            │            │             │
     │          │           │──────────────────────▶│            │            │             │
     │          │           │   (3ms)   │            │            │            │             │
     │          │           │           │            │            │            │             │
     │  202 Accepted        │           │            │            │            │             │
     │◀─────────────────────│           │            │            │            │             │
     │          │           │           │            │            │            │             │
     │  TOTAL: ~30-50ms ✓   │           │            │            │            │             │
     │          │           │           │            │            │            │             │
     │          │           │           │            │  Consume   │            │             │
     │          │           │           │            │───────────▶│            │             │
     │          │           │           │            │   (async)  │            │             │
     │          │           │           │            │            │            │             │
     │          │           │           │            │  Load workflow (cache)  │             │
     │          │           │           │◀───────────────────────│            │             │
     │          │           │           │   (2ms)    │            │            │             │
     │          │           │           │            │            │            │             │
     │          │           │           │            │  Dispatch  │            │             │
     │          │           │           │            │  step      │            │             │
     │          │           │           │            │────────────────────────▶│             │
     │          │           │           │            │            │            │             │
     │          │           │           │            │            │  Execute   │             │
     │          │           │           │            │            │  action    │             │
     │          │           │           │            │            │────────────────────────▶│
     │          │           │           │            │            │            │   (500ms)   │
     │          │           │           │            │            │◀────────────────────────│
     │          │           │           │            │            │            │             │
     │          │           │           │            │  Step      │            │             │
     │          │           │           │            │  complete  │            │             │
     │          │           │           │            │◀────────────────────────│            │
     │          │           │           │            │            │            │             │
     │          │           │           │            │  Next step...           │             │
     │          │           │           │            │────────────────────────▶│             │
     │          │           │           │            │            │            │             │
     │          │           │           │            │            │            │             │

LATENCY BREAKDOWN:
──────────────────

User-facing (blocking):
  CDN edge:               10ms
  Webhook Receiver:       15ms (validate, dedup, enqueue)
  Return 202:              5ms
  ─────────────────────────────
  TOTAL:                 ~30-50ms  ✓ (Target: <100ms)

Background (async):
  Kafka → Orchestrator:   50ms
  Load workflow (cache):   2ms
  Step 1 (transform):      5ms
  Step 2 (API call):     500ms
  Step 3 (API call):     300ms
  Save execution:         10ms
  ─────────────────────────────
  TOTAL E2E:            ~1 second to completion
```

### 2.2 Polling Trigger Flow

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                          POLLING TRIGGER FLOW                                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

   Poll           Kafka         Poll          Rate          External       Kafka         Orchestrator
 Scheduler                     Worker       Limiter          API         (triggers)
     │              │            │             │              │              │              │
     │  Get due     │            │             │              │              │              │
     │  polls       │            │             │              │              │              │
     │ (time bucket)│            │             │              │              │              │
     │              │            │             │              │              │              │
     │  Dispatch    │            │             │              │              │              │
     │  poll job    │            │             │              │              │              │
     │─────────────▶│            │             │              │              │              │
     │              │  Consume   │             │              │              │              │
     │              │───────────▶│             │              │              │              │
     │              │            │             │              │              │              │
     │              │            │  Acquire    │              │              │              │
     │              │            │  token      │              │              │              │
     │              │            │────────────▶│              │              │              │
     │              │            │             │              │              │              │
     │              │            │  (wait if   │              │              │              │
     │              │            │   needed)   │              │              │              │
     │              │            │◀────────────│              │              │              │
     │              │            │             │              │              │              │
     │              │            │  Poll for   │              │              │              │
     │              │            │  new data   │              │              │              │
     │              │            │─────────────────────────────▶              │              │
     │              │            │             │              │              │              │
     │              │            │             │   (500ms)    │              │              │
     │              │            │◀─────────────────────────────              │              │
     │              │            │             │              │              │              │
     │              │            │  If new records:           │              │              │
     │              │            │  Trigger workflow          │              │              │
     │              │            │───────────────────────────────────────────▶│              │
     │              │            │             │              │              │  (same as    │
     │              │            │             │              │              │   webhook)   │
     │              │            │             │              │              │─────────────▶│
     │              │            │             │              │              │              │
```

### 2.3 Query Flow (Execution History)

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                        QUERY FLOW (EXECUTION HISTORY)                                                │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

   Dashboard       API Gateway    Execution      Redis        ClickHouse
       │                │          Service        (cache)
       │  GET /executions?workflow_id=wf_123&limit=100
       │───────────────▶│             │             │             │
       │                │             │             │             │
       │                │  Auth +     │             │             │
       │                │  Route      │             │             │
       │                │────────────▶│             │             │
       │                │    (5ms)    │             │             │
       │                │             │             │             │
       │                │             │  Check      │             │
       │                │             │  cache      │             │
       │                │             │────────────▶│             │
       │                │             │             │             │
       │                │             │  Cache miss │             │
       │                │             │◀────────────│             │
       │                │             │             │             │
       │                │             │  Query      │             │
       │                │             │  (7 day     │             │
       │                │             │   partition)│             │
       │                │             │───────────────────────────▶│
       │                │             │             │             │
       │                │             │             │    (12ms)   │
       │                │             │◀───────────────────────────│
       │                │             │             │             │
       │                │             │  Cache      │             │
       │                │             │  result     │             │
       │                │             │────────────▶│             │
       │                │             │             │             │
       │◀───────────────────────────────             │             │
       │  Response: 25ms total ✓     │             │             │
       │                │             │             │             │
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
│  Webhook Response (P99)          │  5-30 sec            │  30-50 ms            │  100-600x faster    │  < 100 ms    │
│  Workflow Completion (P95)       │  30 sec              │  1-3 sec             │  10-30x faster      │  < 5 sec     │
│  History Query (P99)             │  45 sec              │  25 ms               │  1,800x faster      │  < 100 ms    │
│  Polling Detection               │  5-83 min            │  5 min               │  16x faster         │  < 5 min     │
│                                                                                                                      │
│  THROUGHPUT                                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Webhook Ingestion               │  500/sec             │  50,000/sec          │  100x higher        │  > 10,000    │
│  Workflow Executions             │  500/sec             │  10,000/sec          │  20x higher         │  > 3,000     │
│  Step Executions                 │  2,500/sec           │  100,000/sec         │  40x higher         │  > 10,000    │
│  Polling Workflows Supported     │  1,000               │  500,000             │  500x more          │  > 100,000   │
│                                                                                                                      │
│  RELIABILITY                                                                                                         │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Availability                    │  99%                 │  99.99%              │  52 min/yr downtime │  > 99.9%     │
│  Data Durability                 │  95%                 │  99.9999%            │  Enterprise-grade   │  > 99.99%    │
│  Exactly-Once Guarantee          │  None                │  Guaranteed          │  Critical           │  Required    │
│  Recovery Time (RTO)             │  1 hour              │  5 minutes           │  12x faster         │  < 15 min    │
│  Recovery Point (RPO)            │  5 minutes           │  0 (no data loss)    │  Zero data loss     │  < 1 min     │
│                                                                                                                      │
│  COST                                                                                                                │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Storage (monthly)               │  $50,000             │  $8,000              │  84% savings        │  < $15,000   │
│  Compute (monthly)               │  $30,000             │  $25,000             │  Optimized          │  < $30,000   │
│  Infrastructure Total            │  $80,000/mo          │  $45,000/mo          │  44% savings        │  < $60,000   │
│                                                                                                                      │
│  SCALE                                                                                                               │
│  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────── │
│  Active Workflows                │  10,000              │  2,000,000           │  200x more          │  > 1M        │
│  Daily Executions                │  500,000             │  100,000,000         │  200x more          │  > 60M       │
│  Concurrent Executions           │  100                 │  50,000              │  500x more          │  > 10,000    │
│  Global Regions                  │  1                   │  5                   │  5x coverage        │  > 3         │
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
│  Edge / CDN           │  Cloudflare                   │  Global presence, DDoS, edge compute, websocket support     │
│                                                                                                                      │
│  Load Balancer        │  AWS ALB / NGINX              │  Layer 7 routing, health checks, SSL termination            │
│                                                                                                                      │
│  Webhook Receivers    │  Go                           │  Minimal latency, high concurrency, low memory              │
│                                                                                                                      │
│  Message Queue        │  Apache Kafka                 │  Durability, exactly-once, high throughput, partitioning    │
│                                                                                                                      │
│  Orchestrator         │  Go                           │  Stateless, fast state machine, low latency                 │
│                                                                                                                      │
│  Step Workers         │  Go + Node.js                 │  Go for performance, Node for connector runtime             │
│                                                                                                                      │
│  State Store (Hot)    │  Redis Cluster                │  Sub-ms reads, TTL, pub/sub, distributed locks              │
│                                                                                                                      │
│  Metadata DB          │  PostgreSQL + Patroni         │  ACID, mature tooling, HA with automatic failover           │
│                                                                                                                      │
│  Execution History    │  ClickHouse                   │  Column-oriented, 100x faster analytics, compression        │
│                                                                                                                      │
│  Credential Vault     │  HashiCorp Vault              │  Encryption, rotation, audit logging, access control        │
│                                                                                                                      │
│  API Services         │  Go / Python FastAPI          │  Go for hot path, Python for complex connector logic        │
│                                                                                                                      │
│  API Gateway          │  Kong                         │  Rate limiting, auth, request routing, plugins              │
│                                                                                                                      │
│  Orchestration        │  Kubernetes (EKS)             │  Auto-scaling, self-healing, declarative, multi-region      │
│                                                                                                                      │
│  Service Mesh         │  Istio (optional)             │  mTLS, traffic management, observability                    │
│                                                                                                                      │
│  Monitoring           │  Prometheus + Grafana         │  Metrics collection, alerting, dashboards                   │
│                                                                                                                      │
│  Logging              │  Loki + Grafana               │  Log aggregation, search, correlation                       │
│                                                                                                                      │
│  Tracing              │  Jaeger                       │  Distributed tracing, latency analysis, debugging           │
│                                                                                                                      │
│  Feature Flags        │  LaunchDarkly / Flagsmith     │  Gradual rollouts, A/B testing, kill switches               │
│                                                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Key Design Decisions

| Decision | Choice | Alternatives Considered | Rationale |
|----------|--------|------------------------|-----------|
| **Async Ingestion** | Kafka queue | Sync execution, Redis queue | Kafka provides durability + exactly-once + high throughput |
| **Workflow State** | Saga + Redis + PostgreSQL | In-memory, pure PostgreSQL | Saga enables recovery; Redis for speed; PostgreSQL for durability |
| **Step Execution** | Distributed workers | Single process | Horizontal scaling; fault isolation; independent scaling |
| **Execution History** | ClickHouse | PostgreSQL, TimescaleDB | ClickHouse 100x faster for analytics; better compression |
| **Polling Architecture** | Distributed + time-bucketed | Centralized cron | Prevents overload; respects rate limits; scales linearly |
| **Credential Storage** | HashiCorp Vault | Encrypted PostgreSQL | Better security practices; auto-rotation; audit logging |
| **Multi-tenancy** | Quota-based + priority queues | No isolation | Fair resource sharing; prevents noisy neighbors |
| **Global Distribution** | Multi-region with local execution | Single region | Lower latency; data residency compliance; disaster recovery |

---

## 6. Production Considerations

### 6.1 Monitoring & Alerting

```yaml
# Key metrics to monitor
monitoring:
  # Ingestion Health
  webhook_latency_p99:
    description: "Webhook response latency"
    alert_if: > 100ms for 5m
    
  kafka_consumer_lag:
    description: "Messages behind real-time"
    alert_if: > 10000 for 5m
    
  execution_success_rate:
    description: "Percentage of successful executions"
    alert_if: < 0.95 for 10m
    
  # Orchestration Health
  active_executions:
    description: "Currently running executions"
    alert_if: > 40000 for 10m  # Approaching limit
    
  step_execution_latency_p99:
    description: "Individual step execution time"
    alert_if: > 30s for 5m
    
  # External Dependencies
  circuit_breaker_open:
    description: "Any circuit breaker in OPEN state"
    alert_if: count > 0 for 5m
    
  connection_error_rate:
    description: "External API errors"
    alert_if: > 0.10 for 15m  # 10% error rate
    
  # Resource Health
  redis_memory_usage:
    description: "Redis memory utilization"
    alert_if: > 85%
    
  clickhouse_query_latency:
    description: "ClickHouse query time"
    alert_if: > 1s for 10m
    
  # Business Metrics
  quota_exceeded_events:
    description: "Customers hitting quotas"
    alert_if: count > 100 per hour

# Dashboard panels
dashboards:
  operations:
    - Webhook ingestion rate (req/sec)
    - Execution throughput (exec/sec)
    - Kafka lag by partition
    - Circuit breaker status by connector
    - Error rate by workflow/connector
    
  business:
    - Active workflows by plan
    - Executions by customer
    - Top connectors by usage
    - Failed execution breakdown
    - Quota utilization by org
```

### 6.2 Capacity Planning

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                         CAPACITY PLANNING                                                            │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

Current Scale:
──────────────
    Active workflows: 2,000,000
    Daily executions: 100M
    Peak rate: 10,000 exec/sec
    Storage growth: 1.8 TB/day (execution history)
    
Scaling Triggers:
─────────────────

Component           │ Current Capacity │ Scale Trigger        │ Scaling Action
────────────────────┼──────────────────┼──────────────────────┼────────────────────────────
Webhook Receivers   │ 50K/sec          │ CPU > 70%            │ Add pods (HPA)
Kafka              │ 200K/sec          │ Lag > 10K msgs       │ Add partitions + brokers
Orchestrators      │ 20K/sec           │ Execution queue > 1K │ Add instances
Step Workers       │ 100K/sec          │ Memory > 80%         │ Add instances (HPA)
Redis              │ 500K ops/sec      │ Memory > 85%         │ Add shards
ClickHouse         │ 20K queries/sec   │ Query P99 > 500ms    │ Add replicas/shards
PostgreSQL         │ 10K queries/sec   │ Connection wait > 50ms│ Add read replicas

Growth Projection (12 months):
──────────────────────────────
    Expected growth: 3x
    Target daily executions: 300M
    Peak target: 30,000 exec/sec
    Storage target: 5 TB/day
    
    Infrastructure additions needed:
    - 2x Kafka brokers per region
    - 2x Orchestrator instances
    - 3x Step Worker instances
    - 50% more ClickHouse storage
    - Additional Redis shards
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
Vault Secrets      │ Encrypted backup to S3           │ Daily       │ 90 days

Failover Procedures:
────────────────────

1. Region Failure:
   - DNS automatically routes to healthy region
   - Kafka MirrorMaker ensures trigger data available
   - Orchestrators resume executions from last checkpoint
   - Customer data isolated by region; cross-region sync for DR
   
2. Kafka Broker Failure:
   - Automatic leader election (<5 sec)
   - Producers retry to new leader
   - No data loss with acks=all, min.insync.replicas=2
   
3. Orchestrator Crash:
   - Execution state persisted in Redis + PostgreSQL
   - Another orchestrator picks up pending executions
   - Exactly-once: idempotency key prevents re-execution
   
4. ClickHouse Node Failure:
   - Queries automatically route to replicas
   - ZooKeeper coordinates replica promotion
   - Writes buffered in Kafka until recovery

Multi-Region Setup:
───────────────────

    ┌─────────────────┐         ┌─────────────────┐         ┌─────────────────┐
    │   US-EAST       │◀───────▶│   EU-WEST       │◀───────▶│   AP-TOKYO      │
    │   (Primary)     │  Kafka  │   (Active)      │  Kafka  │   (Active)      │
    │                 │ Mirror  │                 │ Mirror  │                 │
    │ Full data       │         │ Full data       │         │ Full data       │
    │ All services    │         │ All services    │         │ All services    │
    └─────────────────┘         └─────────────────┘         └─────────────────┘
            │                           │                           │
            └───────────────────────────┴───────────────────────────┘
                            Global DNS (Cloudflare)
                            Routes to nearest healthy region
```

### 6.4 Security Considerations

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                         SECURITY ARCHITECTURE                                                        │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

Authentication & Authorization:
───────────────────────────────
    • API: JWT tokens with short expiry (1 hour)
    • OAuth: Standard OAuth 2.0 for user connections
    • Service-to-Service: mTLS via Istio
    • Webhook: HMAC signature verification

Data Protection:
────────────────
    • Credentials: AES-256-GCM encryption in Vault
    • Transit: TLS 1.3 for all connections
    • At Rest: Encrypted EBS volumes
    • PII: Field-level encryption for sensitive data

Isolation:
──────────
    • Network: VPC isolation, security groups
    • Compute: Kubernetes namespaces per tier
    • Data: Logical tenant isolation (org_id)
    • Enterprise: Dedicated clusters (optional)

Compliance:
───────────
    • SOC 2 Type II certified
    • GDPR compliant (data residency options)
    • Audit logging for all operations
    • Data retention policies configurable
```

---

## 7. Summary: Problems Solved

| Problem | V1 Status | Final Status | Solution |
|---------|-----------|--------------|----------|
| **P1: Synchronous Execution** | ❌ 5-30 sec response | ✅ 30-50 ms | Async Kafka ingestion |
| **P2: No Work Queue** | ❌ Crashes on spikes | ✅ Buffers millions | Kafka with 7-day retention |
| **P3: Sequential Polling** | ❌ 83 min for 10K | ✅ 5 min for 500K | Distributed + time-bucketed |
| **P4: Single Execution Engine** | ❌ No parallelism | ✅ Parallel workers | Saga orchestration + workers |
| **P5: No Exactly-Once** | ❌ Duplicates | ✅ Guaranteed | Idempotency + checkpoints |
| **P6: Monolithic Design** | ❌ Can't scale parts | ✅ Independent scaling | Microservices + Kafka |
| **P7: Execution History Bloat** | ❌ 45 sec queries | ✅ 25 ms queries | ClickHouse + tiering |
| **P8: No Circuit Breaker** | ❌ Cascade failures | ✅ Isolated failures | Resilience4j patterns |
| **P9: Single Region** | ❌ High latency | ✅ <50 ms globally | Multi-region deployment |
| **P10: Credential Hot-Loading** | ❌ DB every time | ✅ Cached + Vault | Vault + Redis cache |
| **P11: No Workflow Isolation** | ❌ Noisy neighbor | ✅ Quotas + priority | Multi-tenant isolation |
| **P12: Limited Observability** | ❌ Hard to debug | ✅ Full tracing | Jaeger + structured logs |

---

## 8. Future Improvements

| Improvement | Description | Priority |
|-------------|-------------|----------|
| **AI-Powered Automation** | Suggest workflows based on usage patterns | High |
| **Real-time Collaboration** | Multiple users editing workflow simultaneously | Medium |
| **Custom Connector SDK** | Self-service connector development for customers | High |
| **Workflow Marketplace** | Share and sell workflow templates | Medium |
| **Edge Execution** | Execute simple workflows at CDN edge | Medium |
| **GraphQL API** | Flexible querying for complex dashboard needs | Low |
| **Workflow Versioning UI** | Visual diff between workflow versions | Medium |
| **AI Error Resolution** | Auto-suggest fixes for common errors | High |

---

## Navigation

| Previous Documents | |
|-------------------|---|
| [Requirements & Entities](./01-requirements-and-entities.md) | Core entities and requirements |
| [API Design](./02-api-design.md) | REST API specifications |
| [Basic HLD](./03-basic-hld.md) | Naive architecture and problems |
| [Deep Dives](./04-deep-dives.md) | All optimization deep dives |

---

[← Previous: Deep Dives](./04-deep-dives.md) | [Back to README →](../README.md)





