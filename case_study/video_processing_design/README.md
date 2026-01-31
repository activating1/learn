# 📹 Real-time Video Processing Pipeline - System Design

> A comprehensive High-Level Design for a scalable, real-time video processing and analytics platform similar to Ambient.ai

## 🎯 What is This System?

This system design covers a **real-time video intelligence platform** that:
- Ingests video streams from thousands of cameras
- Processes video in real-time using computer vision and AI models
- Detects events, anomalies, and objects of interest
- Stores video efficiently with intelligent retention policies
- Enables fast search and retrieval of video clips
- Alerts users in real-time when critical events occur

### Use Cases
- 🏢 **Enterprise Security**: Monitor office buildings, detect unauthorized access
- 🏭 **Industrial Safety**: Detect safety violations, equipment malfunctions
- 🏪 **Retail Analytics**: Customer behavior, theft detection
- 🚗 **Traffic Management**: Vehicle counting, incident detection
- 🏥 **Healthcare**: Patient monitoring, fall detection

---

## 📚 Document Index

| # | Document | Description |
|---|----------|-------------|
| 1 | [Requirements & Entities](./hld/01-requirements-and-entities.md) | Functional/Non-functional requirements, core entities, data models |
| 2 | [API Design](./hld/02-api-design.md) | RESTful & streaming APIs, request/response formats |
| 3 | [Basic HLD (V1)](./hld/03-basic-hld-v1.md) | Naive architecture, problems identified, improvement areas |
| 4 | [Deep Dives](./hld/04-deep-dives.md) | All optimizations: Ingestion, ML Processing, Storage, Events, Search |
| 5 | [Final HLD](./hld/05-final-hld.md) | Complete production-ready architecture |

### 📑 Deep Dives Contents (in `04-deep-dives.md`)

| Topic | Key Problem Solved |
|-------|-------------------|
| Video Ingestion at Scale | Handling 50K+ concurrent camera streams |
| Real-time ML Processing | Sub-100ms inference at 750K FPS |
| Storage Strategy | Cost-effective tiered storage (86% savings) |
| Event Detection & Alerting | Low-latency event detection and delivery |
| Search & Retrieval | Fast video search with vector similarity |

---

## 📊 Scale Estimation

### Traffic Assumptions

| Metric | Value | Calculation |
|--------|-------|-------------|
| Total cameras | 100,000 | Target scale |
| Active cameras (concurrent) | 50,000 | 50% active at any time |
| Video bitrate | 4 Mbps | 1080p @ 15fps H.264 |
| Frames per second | 15 fps | Standard security camera |
| ML inference per frame | 1 | Object detection |

### Throughput Requirements

| Metric | Value | Calculation |
|--------|-------|-------------|
| Video ingestion bandwidth | 200 Gbps | 50K × 4 Mbps |
| Frames to process/sec | 750,000 | 50K cameras × 15 fps |
| Events generated/sec | 5,000 | ~10% frames have events |
| Alerts/minute | 100 | ~0.2% events are alerts |

### Storage Requirements (30-day retention)

| Storage Tier | Size | Cost/Month |
|--------------|------|------------|
| Hot (7 days) | 15.1 PB | $377,500 |
| Warm (23 days) | 49.7 PB | $496,800 |
| Cold (archive) | Variable | Variable |
| **Total** | **~65 PB** | **~$875K** |

---

## 🛠 Technology Stack Overview

| Component | Technology | Rationale |
|-----------|------------|-----------|
| Video Ingestion | RTSP/RTMP + Go | Low latency, efficient concurrency |
| Message Queue | Kafka | High throughput, exactly-once semantics |
| Stream Processing | Apache Flink | Real-time windowing, state management |
| ML Inference | NVIDIA Triton | GPU optimization, model versioning |
| Object Storage | S3 + MinIO | Cost-effective, tiered storage |
| Time-series DB | TimescaleDB | Event storage, fast range queries |
| Vector Search | Pinecone/Milvus | Similarity search for video clips |
| Cache | Redis Cluster | Hot metadata, session state |
| Orchestration | Kubernetes | Auto-scaling, GPU scheduling |

---

## 🚀 Quick Navigation

```
┌─────────────────────────────────────────────────────────────────┐
│                       READING ORDER                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐        │
│  │     01       │   │     02       │   │     03       │        │
│  │ Requirements │──▶│  API Design  │──▶│  Basic HLD   │        │
│  │  & Entities  │   │              │   │    (V1)      │        │
│  └──────────────┘   └──────────────┘   └──────┬───────┘        │
│                                               │                 │
│                                               ▼                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                      04 - DEEP DIVES                      │  │
│  │                                                           │  │
│  │  • Video Ingestion at Scale      • Storage Strategy      │  │
│  │  • Real-time ML Processing       • Event Detection       │  │
│  │  • Search & Retrieval                                     │  │
│  │                                                           │  │
│  └────────────────────────────┬─────────────────────────────┘  │
│                               │                                 │
│                               ▼                                 │
│                     ┌──────────────┐                           │
│                     │     05       │                           │
│                     │  Final HLD   │                           │
│                     │ (Production) │                           │
│                     └──────────────┘                           │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🎨 Key Design Principles

1. **Edge-first Processing**: Push computation close to cameras
2. **Hierarchical Processing**: Filter early, enrich later
3. **Event-driven Architecture**: React to changes, not poll
4. **Cost-aware Storage**: Right data in right tier at right time
5. **Graceful Degradation**: System works even when components fail

---

## 📖 Start Here

👉 **[Begin with Requirements & Entities →](./hld/01-requirements-and-entities.md)**

