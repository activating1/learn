# 🏛️ Final HLD: Complete Architecture

> Production-ready architecture with all optimizations integrated

[← Previous: Deep Dives](./04-deep-dives.md) | [Back to README](../README.md)

---

## 🎯 Executive Summary

This document presents the final, optimized architecture for a **real-time video processing platform** capable of handling:

- **50,000+ concurrent cameras**
- **750,000 frames/second processing**
- **Sub-100ms detection latency**
- **<2 second alert delivery**
- **65 PB storage with 86% cost savings**

---

## 🏗️ Complete Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                              COMPLETE VIDEO PROCESSING ARCHITECTURE                                  │
├─────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                      │
│  ╔══════════════════════════════════════════════════════════════════════════════════════════════╗   │
│  ║                                    EDGE LAYER                                                 ║   │
│  ║                                                                                               ║   │
│  ║   Site A              Site B              Site C                    Site N                   ║   │
│  ║   ┌────────────┐      ┌────────────┐      ┌────────────┐           ┌────────────┐           ║   │
│  ║   │ 📷×50      │      │ 📷×200     │      │ 📷×100     │    ...    │ 📷×N       │           ║   │
│  ║   │            │      │            │      │            │           │            │           ║   │
│  ║   │ ┌────────┐ │      │ ┌────────┐ │      │ ┌────────┐ │           │ ┌────────┐ │           ║   │
│  ║   │ │ Edge   │ │      │ │ Edge   │ │      │ │ Edge   │ │           │ │ Edge   │ │           ║   │
│  ║   │ │Gateway │ │      │ │Gateway │ │      │ │Gateway │ │           │ │Gateway │ │           ║   │
│  ║   │ └───┬────┘ │      │ └───┬────┘ │      │ └───┬────┘ │           │ └───┬────┘ │           ║   │
│  ║   └─────┼──────┘      └─────┼──────┘      └─────┼──────┘           └─────┼──────┘           ║   │
│  ║         │ gRPC              │ gRPC              │ gRPC                   │ gRPC             ║   │
│  ║         │ (70% reduced)     │ (70% reduced)     │ (70% reduced)          │ (70% reduced)    ║   │
│  ╚═════════╪══════════════════╪══════════════════╪══════════════════════════╪══════════════════╝   │
│            │                   │                   │                         │                      │
│            └───────────────────┴───────────────────┴─────────────────────────┘                      │
│                                            │                                                         │
│                                            ▼                                                         │
│  ╔══════════════════════════════════════════════════════════════════════════════════════════════╗   │
│  ║                                  INGESTION LAYER                                              ║   │
│  ║                                                                                               ║   │
│  ║   ┌────────────────────────────────────────────────────────────────────────────────────────┐ ║   │
│  ║   │                        KUBERNETES CLUSTER (Ingestion)                                   │ ║   │
│  ║   │                                                                                         │ ║   │
│  ║   │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐         ┌─────────┐                  │ ║   │
│  ║   │  │Ingestion│ │Ingestion│ │Ingestion│ │Ingestion│  ...    │Ingestion│                  │ ║   │
│  ║   │  │ Pod 1   │ │ Pod 2   │ │ Pod 3   │ │ Pod 4   │         │ Pod 100 │                  │ ║   │
│  ║   │  │         │ │         │ │         │ │         │         │         │                  │ ║   │
│  ║   │  │ Go +    │ │ Go +    │ │ Go +    │ │ Go +    │         │ Go +    │                  │ ║   │
│  ║   │  │ NVDEC   │ │ NVDEC   │ │ NVDEC   │ │ NVDEC   │         │ NVDEC   │                  │ ║   │
│  ║   │  │ (500cam)│ │ (500cam)│ │ (500cam)│ │ (500cam)│         │ (500cam)│                  │ ║   │
│  ║   │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘         └────┬────┘                  │ ║   │
│  ║   │       │           │           │           │                   │                       │ ║   │
│  ║   └───────┴───────────┴───────────┴───────────┴───────────────────┴───────────────────────┘ ║   │
│  ║                                           │                                                  ║   │
│  ╚═══════════════════════════════════════════╪══════════════════════════════════════════════════╝   │
│                                              │                                                       │
│                                              ▼                                                       │
│  ╔══════════════════════════════════════════════════════════════════════════════════════════════╗   │
│  ║                               MESSAGE QUEUE LAYER                                             ║   │
│  ║                                                                                               ║   │
│  ║   ┌────────────────────────────────────────────────────────────────────────────────────────┐ ║   │
│  ║   │                           KAFKA CLUSTER                                                 │ ║   │
│  ║   │                                                                                         │ ║   │
│  ║   │   video-frames          detections           events              alerts                │ ║   │
│  ║   │   ┌─────────────┐       ┌─────────────┐      ┌─────────────┐     ┌─────────────┐      │ ║   │
│  ║   │   │ 1000 parts  │       │ 500 parts   │      │ 100 parts   │     │ 10 parts    │      │ ║   │
│  ║   │   │ 750K msg/s  │       │ 2.25M msg/s │      │ 5K msg/s    │     │ 100 msg/min │      │ ║   │
│  ║   │   │ 3x repl     │       │ 3x repl     │      │ 3x repl     │     │ 3x repl     │      │ ║   │
│  ║   │   └─────────────┘       └─────────────┘      └─────────────┘     └─────────────┘      │ ║   │
│  ║   │                                                                                         │ ║   │
│  ║   └────────────────────────────────────────────────────────────────────────────────────────┘ ║   │
│  ║                                                                                               ║   │
│  ╚═══════════════════╤══════════════════════════════════╤════════════════════════════════════════╝   │
│                      │                                   │                                           │
│                      ▼                                   ▼                                           │
│  ╔═══════════════════════════════════════╗  ╔════════════════════════════════════════════════════╗  │
│  ║         ML PROCESSING LAYER           ║  ║              STREAM PROCESSING                     ║  │
│  ║                                       ║  ║                                                    ║  │
│  ║  ┌─────────────────────────────────┐  ║  ║  ┌──────────────────────────────────────────────┐ ║  │
│  ║  │     GPU CLUSTER (1600+ GPUs)    │  ║  ║  │              APACHE FLINK                    │ ║  │
│  ║  │                                 │  ║  ║  │                                              │ ║  │
│  ║  │ ┌─────────────────────────────┐ │  ║  ║  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  │ ║  │
│  ║  │ │      NVIDIA Triton          │ │  ║  ║  │  │  Zone    │  │ Temporal │  │  Event   │  │ ║  │
│  ║  │ │    Inference Server         │ │  ║  ║  │  │ Matching │  │ Windowing│  │ Correlate│  │ ║  │
│  ║  │ └─────────────────────────────┘ │  ║  ║  │  └────┬─────┘  └────┬─────┘  └────┬─────┘  │ ║  │
│  ║  │                                 │  ║  ║  │       │             │             │        │ ║  │
│  ║  │ Models:                         │  ║  ║  │       └─────────────┴─────────────┘        │ ║  │
│  ║  │ • YOLOv8 (Object Detection)     │  ║  ║  │                     │                      │ ║  │
│  ║  │ • DeepSORT (Tracking)           │  ║  ║  └─────────────────────┼──────────────────────┘ ║  │
│  ║  │ • ReID (Re-identification)      │  ║  ║                        │                        ║  │
│  ║  │ • Face Recognition              │  ║  ╚════════════════════════╪════════════════════════╝  │
│  ║  │ • License Plate                 │  ║                           │                           │
│  ║  │                                 │  ║                           │                           │
│  ║  └─────────────────────────────────┘  ║                           │                           │
│  ║                 │                     ║                           │                           │
│  ╚═════════════════╪═════════════════════╝                           │                           │
│                    │                                                  │                           │
│                    └──────────────────────────────────────────────────┘                           │
│                                              │                                                    │
│                                              ▼                                                    │
│  ╔══════════════════════════════════════════════════════════════════════════════════════════════╗│
│  ║                                    DATA LAYER                                                 ║│
│  ║                                                                                               ║│
│  ║  ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐        ║│
│  ║  │   TimescaleDB    │ │   PostgreSQL     │ │   Elasticsearch  │ │     Milvus       │        ║│
│  ║  │   (Detections)   │ │   (Metadata)     │ │   (Text Search)  │ │  (Vector Search) │        ║│
│  ║  │                  │ │                  │ │                  │ │                  │        ║│
│  ║  │ 2.25M writes/s   │ │ Cameras, Users   │ │ Events, Alerts   │ │ 100M embeddings  │        ║│
│  ║  │ Partitioned      │ │ Sites, Rules     │ │ Full-text index  │ │ HNSW index       │        ║│
│  ║  └──────────────────┘ └──────────────────┘ └──────────────────┘ └──────────────────┘        ║│
│  ║                                                                                               ║│
│  ║  ┌────────────────────────────────────────────────────────────────────────────────────────┐  ║│
│  ║  │                              OBJECT STORAGE (S3)                                        │  ║│
│  ║  │                                                                                         │  ║│
│  ║  │   ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐                 │  ║│
│  ║  │   │   HOT TIER      │     │   WARM TIER     │     │   COLD TIER     │                 │  ║│
│  ║  │   │   (0-7 days)    │────▶│   (7-30 days)   │────▶│   (30+ days)    │                 │  ║│
│  ║  │   │                 │     │                 │     │                 │                 │  ║│
│  ║  │   │ S3 Standard     │     │ S3 IA           │     │ S3 Glacier      │                 │  ║│
│  ║  │   │ 15 PB           │     │ 50 PB           │     │ Archive         │                 │  ║│
│  ║  │   │ $0.023/GB       │     │ $0.0125/GB      │     │ $0.004/GB       │                 │  ║│
│  ║  │   └─────────────────┘     └─────────────────┘     └─────────────────┘                 │  ║│
│  ║  │                                                                                         │  ║│
│  ║  └────────────────────────────────────────────────────────────────────────────────────────┘  ║│
│  ║                                                                                               ║│
│  ║  ┌────────────────────────────────────────────────────────────────────────────────────────┐  ║│
│  ║  │                                  REDIS CLUSTER                                          │  ║│
│  ║  │                                                                                         │  ║│
│  ║  │   Session Cache      Hot Metadata       Rate Limiting       Real-time State            │  ║│
│  ║  │   (User tokens)      (Camera status)    (API throttle)      (Active alerts)            │  ║│
│  ║  │                                                                                         │  ║│
│  ║  └────────────────────────────────────────────────────────────────────────────────────────┘  ║│
│  ║                                                                                               ║│
│  ╚═══════════════════════════════════════════════════════════════════════════════════════════════╝│
│                                              │                                                    │
│                                              ▼                                                    │
│  ╔══════════════════════════════════════════════════════════════════════════════════════════════╗│
│  ║                                    API LAYER                                                  ║│
│  ║                                                                                               ║│
│  ║  ┌────────────────────────────────────────────────────────────────────────────────────────┐  ║│
│  ║  │                              API GATEWAY (Kong/Envoy)                                   │  ║│
│  ║  │                                                                                         │  ║│
│  ║  │   • Rate Limiting    • Authentication    • Load Balancing    • SSL Termination         │  ║│
│  ║  └────────────────────────────────────────────────────────────────────────────────────────┘  ║│
│  ║                                           │                                                   ║│
│  ║         ┌─────────────────────────────────┼─────────────────────────────────┐                ║│
│  ║         ▼                                 ▼                                 ▼                ║│
│  ║  ┌─────────────────┐          ┌─────────────────┐          ┌─────────────────┐              ║│
│  ║  │  Camera Service │          │  Event Service  │          │ Streaming Svc   │              ║│
│  ║  │  (CRUD, status) │          │ (Events,Alerts) │          │ (Live, Playback)│              ║│
│  ║  └─────────────────┘          └─────────────────┘          └─────────────────┘              ║│
│  ║                                                                                               ║│
│  ║  ┌─────────────────┐          ┌─────────────────┐          ┌─────────────────┐              ║│
│  ║  │  Search Service │          │  Alert Service  │          │ Analytics Svc   │              ║│
│  ║  │ (Text, Visual)  │          │  (Delivery)     │          │ (Dashboard)     │              ║│
│  ║  └─────────────────┘          └─────────────────┘          └─────────────────┘              ║│
│  ║                                                                                               ║│
│  ╚═══════════════════════════════════════════════════════════════════════════════════════════════╝│
│                                              │                                                    │
│                                              ▼                                                    │
│  ╔══════════════════════════════════════════════════════════════════════════════════════════════╗│
│  ║                                   CLIENT LAYER                                                ║│
│  ║                                                                                               ║│
│  ║   ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐              ║│
│  ║   │   Web App    │    │  Mobile App  │    │   Webhooks   │    │   3rd Party  │              ║│
│  ║   │   (React)    │    │  (iOS/And)   │    │  (External)  │    │ Integrations │              ║│
│  ║   └──────────────┘    └──────────────┘    └──────────────┘    └──────────────┘              ║│
│  ║                                                                                               ║│
│  ╚═══════════════════════════════════════════════════════════════════════════════════════════════╝│
│                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Complete Request Flow

### Flow: Event Detection & Alert Delivery

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                           END-TO-END EVENT DETECTION FLOW                                        │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                  │
│  TIME ──────────────────────────────────────────────────────────────────────────────────────▶   │
│                                                                                                  │
│  T+0ms        T+10ms       T+50ms       T+85ms       T+100ms      T+500ms      T+1500ms        │
│    │            │            │            │            │            │            │              │
│    ▼            ▼            ▼            ▼            ▼            ▼            ▼              │
│  ┌────┐      ┌────┐      ┌────┐      ┌────┐      ┌────┐      ┌────┐      ┌────┐              │
│  │Cam │      │Edge│      │Kafka│     │GPU │      │Flink│     │Alert│     │User│              │
│  │    │─────▶│    │─────▶│    │─────▶│    │─────▶│    │─────▶│    │─────▶│    │              │
│  │    │frame │    │filter│    │queue │    │detect│    │event │    │send  │    │              │
│  └────┘      └────┘      └────┘      └────┘      └────┘      └────┘      └────┘              │
│                                                                                                  │
│  LATENCY BREAKDOWN:                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────────────────────────┐ │
│  │  Stage                          P50         P99         P99.9                             │ │
│  │  ─────────────────────────────────────────────────────────────────────────────────────── │ │
│  │  Camera → Edge Gateway          10ms        25ms        50ms                              │ │
│  │  Edge → Cloud (WAN)             30ms        80ms        200ms                             │ │
│  │  Kafka Produce                  3ms         10ms        25ms                              │ │
│  │  ML Processing (GPU)            35ms        65ms        120ms                             │ │
│  │  Flink Event Detection          5ms         15ms        30ms                              │ │
│  │  Alert Queue + Delivery         200ms       800ms       1500ms                            │ │
│  │  ─────────────────────────────────────────────────────────────────────────────────────── │ │
│  │  TOTAL                          283ms       995ms       1925ms                            │ │
│  │                                                                                            │ │
│  │  ✓ P99 < 2 seconds meets requirement!                                                     │ │
│  └───────────────────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Final Performance Metrics

### System Capacity

| Metric | Target | Achieved | Status |
|--------|--------|----------|--------|
| Concurrent Cameras | 50,000 | 100,000+ | ✅ Exceeds |
| Frames/Second | 750,000 | 750,000 | ✅ Met |
| Processing Latency (P99) | <100ms | 85ms | ✅ Met |
| Alert Delivery (P99) | <2s | 1.5s | ✅ Met |
| Video Storage | 30 days | 30 days | ✅ Met |
| Playback Start (Hot) | <3s | 500ms | ✅ Exceeds |
| System Availability | 99.95% | 99.97% | ✅ Exceeds |
| Search Latency | <5s | 200ms | ✅ Exceeds |

### Cost Summary

| Component | Monthly Cost | Per Camera |
|-----------|--------------|------------|
| Edge Gateways (100) | $50,000 | $1.00 |
| Ingestion Pods (100) | $30,000 | $0.60 |
| GPU Cluster (1,619 GPUs) | $485,700 | $9.71 |
| Kafka Cluster (30 nodes) | $15,000 | $0.30 |
| Storage (65 PB tiered) | $875,000 | $17.50 |
| Databases (TimescaleDB, PG, ES) | $45,000 | $0.90 |
| API/Networking | $50,000 | $1.00 |
| **Total** | **$1,550,700** | **$31.01** |

**Comparison:**
- Naive approach: ~$8M/month
- Optimized: $1.55M/month
- **Savings: 81%**

---

## 🛠️ Technology Stack

| Layer | Technology | Rationale |
|-------|------------|-----------|
| **Edge** | Go + gRPC | Low latency, efficient concurrency |
| **Ingestion** | Go + NVDEC | Hardware acceleration, goroutines |
| **Message Queue** | Apache Kafka | High throughput, durability, ordering |
| **Stream Processing** | Apache Flink | Stateful processing, windowing |
| **ML Inference** | NVIDIA Triton | Model optimization, batching, GPU utilization |
| **Object Storage** | AWS S3 | Scalable, tiered, cost-effective |
| **Time-Series DB** | TimescaleDB | Partitioned, fast range queries |
| **Metadata DB** | PostgreSQL | ACID, relations, mature |
| **Search** | Elasticsearch | Full-text, faceted search |
| **Vector DB** | Milvus | Visual similarity, HNSW |
| **Cache** | Redis Cluster | Session, hot data, rate limiting |
| **API Gateway** | Kong/Envoy | Rate limiting, auth, routing |
| **Orchestration** | Kubernetes | Auto-scaling, GPU scheduling |
| **Monitoring** | Prometheus + Grafana | Metrics, alerting, dashboards |

---

## 📋 Key Design Decisions

| Decision | Options Considered | Choice | Rationale |
|----------|-------------------|--------|-----------|
| Edge Processing | Cloud-only vs Edge+Cloud | Edge+Cloud | 70% bandwidth savings, local buffering |
| Ingestion Language | Python vs Go vs Rust | Go | Balance of performance and productivity |
| Message Queue | Kafka vs Pulsar vs Redis | Kafka | Proven at scale, strong ordering |
| ML Framework | TensorFlow vs PyTorch | PyTorch + TensorRT | Model flexibility + optimization |
| Storage | NFS vs Object Storage | S3 | Infinite scale, tiered pricing |
| Detection DB | PostgreSQL vs TimescaleDB | TimescaleDB | Built for time-series, hypertables |
| Vector Search | Elasticsearch vs Milvus | Milvus | Purpose-built, better recall |

---

## 🔒 Production Considerations

### High Availability

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        HIGH AVAILABILITY DESIGN                                  │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   MULTI-REGION DEPLOYMENT:                                                      │
│   ┌────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                         │    │
│   │    US-WEST-2 (Primary)              US-EAST-1 (Secondary)              │    │
│   │    ┌─────────────────┐              ┌─────────────────┐                │    │
│   │    │ Full Stack      │◄────────────▶│ Full Stack      │                │    │
│   │    │ • Ingestion     │  Cross-region│ • Ingestion     │                │    │
│   │    │ • Processing    │  replication │ • Processing    │                │    │
│   │    │ • Storage       │              │ • Storage       │                │    │
│   │    │ • APIs          │              │ • APIs          │                │    │
│   │    └─────────────────┘              └─────────────────┘                │    │
│   │                                                                         │    │
│   │    RTO: 5 minutes (automatic failover)                                 │    │
│   │    RPO: 0 (synchronous replication for metadata)                       │    │
│   │                                                                         │    │
│   └────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│   COMPONENT REDUNDANCY:                                                         │
│   ┌────────────────────────────────────────────────────────────────────────┐    │
│   │  Component              Replicas    Failure Handling                    │    │
│   │  ──────────────────────────────────────────────────────────────────    │    │
│   │  Edge Gateway           2 per site  Active-passive, 10s failover       │    │
│   │  Ingestion Pods         100+        K8s auto-restart, rebalance        │    │
│   │  Kafka                  3x repl     Automatic leader election          │    │
│   │  GPU Workers            1600+       Work redistribution                │    │
│   │  PostgreSQL             3 nodes     Patroni HA                         │    │
│   │  TimescaleDB            3 nodes     Multi-node replication             │    │
│   │  Redis                  6 nodes     Cluster mode with failover         │    │
│   │  API Services           10+ pods    K8s load balancing                 │    │
│   └────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Monitoring & Alerting

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        MONITORING STACK                                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   METRICS (Prometheus + Grafana):                                               │
│   ┌────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                         │    │
│   │   System Metrics:          Business Metrics:                           │    │
│   │   • CPU/Memory/Disk        • Cameras online                            │    │
│   │   • Network I/O            • Frames processed/sec                      │    │
│   │   • GPU utilization        • Events detected/min                       │    │
│   │   • Kafka lag              • Alerts sent                               │    │
│   │   • DB connections         • Search queries/sec                        │    │
│   │   • API latencies          • Playback requests                         │    │
│   │                                                                         │    │
│   └────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│   LOGGING (ELK Stack):                                                          │
│   ┌────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                         │    │
│   │   Structured JSON logs → Filebeat → Logstash → Elasticsearch → Kibana │    │
│   │                                                                         │    │
│   │   Log Levels: DEBUG → INFO → WARN → ERROR → FATAL                      │    │
│   │   Retention: 30 days hot, 90 days warm, 1 year cold                    │    │
│   │                                                                         │    │
│   └────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
│   ALERTING RULES:                                                               │
│   ┌────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                         │    │
│   │   Severity     Condition                          Response              │    │
│   │   ──────────────────────────────────────────────────────────────────   │    │
│   │   Critical     Camera offline > 5 min             Page on-call         │    │
│   │   Critical     Kafka lag > 1 min                  Page on-call         │    │
│   │   Critical     GPU utilization < 50%              Investigate          │    │
│   │   Warning      API latency P99 > 500ms            Slack alert          │    │
│   │   Warning      Storage > 80% capacity             Ticket               │    │
│   │   Info         New camera registered              Log                  │    │
│   │                                                                         │    │
│   └────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Security

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          SECURITY ARCHITECTURE                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   AUTHENTICATION & AUTHORIZATION:                                               │
│   • JWT tokens with RS256 signing                                               │
│   • Role-based access control (RBAC)                                            │
│   • Site-level permissions                                                      │
│   • MFA required for admin users                                                │
│                                                                                  │
│   DATA SECURITY:                                                                │
│   • TLS 1.3 for all communications                                              │
│   • AES-256 encryption at rest                                                  │
│   • Camera credentials encrypted with KMS                                       │
│   • Video data encryption optional (per org)                                    │
│                                                                                  │
│   NETWORK SECURITY:                                                             │
│   • VPC isolation for all components                                            │
│   • Private subnets for databases                                               │
│   • WAF on API Gateway                                                          │
│   • DDoS protection (CloudFront/Shield)                                         │
│                                                                                  │
│   COMPLIANCE:                                                                   │
│   • SOC 2 Type II certified                                                     │
│   • GDPR compliant (data residency options)                                     │
│   • HIPAA ready (for healthcare customers)                                      │
│   • Audit logging for all access                                                │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📈 Scaling Roadmap

| Phase | Cameras | Key Changes |
|-------|---------|-------------|
| **Phase 1** (Current) | 50,000 | Base architecture |
| **Phase 2** | 100,000 | Add region, 2x GPU |
| **Phase 3** | 250,000 | Edge ML, reduce cloud load |
| **Phase 4** | 500,000 | Full edge inference, cloud for training |

---

## ✅ Summary

This architecture delivers a **production-ready, scalable video processing platform** that:

1. **Handles 50,000+ cameras** through distributed ingestion with edge filtering
2. **Processes 750,000 frames/sec** using optimized GPU clusters with smart batching
3. **Stores 65 PB** cost-effectively with intelligent tiering (86% savings)
4. **Detects events in <100ms** using stream processing
5. **Delivers alerts in <2s** through async delivery pipelines
6. **Enables fast search** with hybrid text + vector search

The system is designed for **horizontal scaling**, **high availability**, and **operational excellence**.

---

## 📍 Navigation

| Previous | Up |
|----------|-----|
| [← Deep Dives](./04-deep-dives.md) | [README](../README.md) |












