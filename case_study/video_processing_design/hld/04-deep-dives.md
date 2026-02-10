# 🔬 Deep Dives: Solving Scale Challenges

> Comprehensive solutions for video processing at scale

[← Previous: Basic HLD](./03-basic-hld-v1.md) | [Next: Final HLD →](./05-final-hld.md)

---

## 📑 Table of Contents

1. [Video Ingestion at Scale](#1-video-ingestion-at-scale)
2. [Real-time ML Processing](#2-real-time-ml-processing)
3. [Storage Strategy](#3-storage-strategy)
4. [Event Detection & Alerting](#4-event-detection--alerting)
5. [Search & Retrieval](#5-search--retrieval)

---

# 1. Video Ingestion at Scale

## 🎯 Problem Statement

| Metric | Current (V1) | Required | Gap |
|--------|--------------|----------|-----|
| Concurrent cameras | 100 | 50,000 | 500x |
| Ingestion bandwidth | 400 Mbps | 200 Gbps | 500x |
| CPU for decoding | 32 cores | 15,000 cores | 470x |

## 🚫 Naive Approach

**Thread-per-Camera Model:**
```
50,000 threads × 8 MB stack = 400 GB memory just for stacks!
Context switch overhead: 5-50 seconds CPU wasted per second
```
❌ Memory explosion, context switch overhead kills performance

## ✅ Solution: Distributed Ingestion Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         DISTRIBUTED INGESTION ARCHITECTURE                       │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │  EDGE LAYER (On-Premise)                                                 │   │
│   │                                                                          │   │
│   │  ┌──────────┐ ┌──────────┐ ┌──────────┐         ┌──────────┐           │   │
│   │  │ Cameras  │ │ Cameras  │ │ Cameras  │  ...    │ Cameras  │           │   │
│   │  │ Site A   │ │ Site B   │ │ Site C   │         │ Site N   │           │   │
│   │  └────┬─────┘ └────┬─────┘ └────┬─────┘         └────┬─────┘           │   │
│   │       │            │            │                    │                  │   │
│   │       ▼            ▼            ▼                    ▼                  │   │
│   │  ┌──────────┐ ┌──────────┐ ┌──────────┐         ┌──────────┐           │   │
│   │  │  Edge    │ │  Edge    │ │  Edge    │  ...    │  Edge    │           │   │
│   │  │ Gateway  │ │ Gateway  │ │ Gateway  │         │ Gateway  │           │   │
│   │  │ (filter) │ │ (filter) │ │ (filter) │         │ (filter) │           │   │
│   │  └────┬─────┘ └────┬─────┘ └────┬─────┘         └────┬─────┘           │   │
│   │       │            │            │                    │                  │   │
│   └───────┼────────────┼────────────┼────────────────────┼──────────────────┘   │
│           │            │            │                    │                       │
│           └────────────┴──────┬─────┴────────────────────┘                       │
│                               │  WAN (70% bandwidth saved via motion filter)    │
│                               ▼                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │  CLOUD INGESTION TIER                                                    │   │
│   │                                                                          │   │
│   │  ┌──────────┐ ┌──────────┐ ┌──────────┐         ┌──────────┐           │   │
│   │  │Ingestion │ │Ingestion │ │Ingestion │  ...    │Ingestion │           │   │
│   │  │ Pod 1    │ │ Pod 2    │ │ Pod 3    │         │ Pod 100  │           │   │
│   │  │(500 cams)│ │(500 cams)│ │(500 cams)│         │(500 cams)│           │   │
│   │  └────┬─────┘ └────┬─────┘ └────┬─────┘         └────┬─────┘           │   │
│   │       │            │            │                    │                  │   │
│   │       └────────────┴──────┬─────┴────────────────────┘                  │   │
│   │                           │                                              │   │
│   │                           ▼                                              │   │
│   │  ┌───────────────────────────────────────────────────────────────────┐  │   │
│   │  │                     KAFKA CLUSTER                                  │  │   │
│   │  │  Topic: video-frames (1000 partitions, 3x replication)            │  │   │
│   │  │  Partitioning: hash(camera_id) - maintains frame ordering         │  │   │
│   │  └───────────────────────────────────────────────────────────────────┘  │   │
│   │                                                                          │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Key Components

**1. Edge Gateway (On-Premise)**
- Motion detection: Skip frames with no motion → 70% bandwidth savings
- Local buffering: 30-minute buffer for WAN resilience
- RTSP multiplexing: Reduces TCP connection overhead

**2. Async Ingestion Pods (Go)**
- Goroutines: 2 KB stack per connection (vs 8 MB threads)
- 500 cameras per pod with hardware decoding (NVDEC)
- Non-blocking I/O via channels

**3. Hardware Decoding**
| Method | Streams/Unit | Cost/Stream |
|--------|--------------|-------------|
| CPU (FFmpeg) | 2-3/core | $0.50/hr |
| NVIDIA NVDEC (T4) | 60 | $0.05/hr |
| Intel QSV | 30 | $0.02/hr |

### Performance Results

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Max Cameras | 100 | 50,000+ | 500x |
| Ingestion Latency P99 | 500ms | 148ms | 3.4x |
| Bandwidth Efficiency | 0% | 70% | ∞ |
| Cost per Camera | N/A | $5.30/mo | - |

---

# 2. Real-time ML Processing

## 🎯 Problem Statement

| Metric | Current | Required | Gap |
|--------|---------|----------|-----|
| Frames/sec | 178 (1 GPU) | 750,000 | 4,213x |
| Processing latency | 50ms | <100ms | ✓ OK |
| GPU utilization | 30% | >80% | 2.7x |

## 🚫 Naive Approach

**Single GPU, No Batching:**
```
Process each frame individually:
• YOLOv8 on 1080p: 45ms/frame = 22 FPS
• For 750K frames: Need 34,000 GPUs!
```
❌ Extremely inefficient, cost-prohibitive

## ✅ Solution: Distributed GPU Cluster with Smart Batching

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                      ML PROCESSING ARCHITECTURE                                  │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────┐     │
│   │                         KAFKA (video-frames)                           │     │
│   └───────────────────────────────────┬───────────────────────────────────┘     │
│                                       │                                          │
│                                       ▼                                          │
│   ┌───────────────────────────────────────────────────────────────────────┐     │
│   │                    FRAME ROUTER (Flink)                                │     │
│   │                                                                        │     │
│   │  • Groups frames by camera for temporal consistency                   │     │
│   │  • Prioritizes cameras with recent events                             │     │
│   │  • Implements frame skipping under load                               │     │
│   └───────────────────────────────────┬───────────────────────────────────┘     │
│                                       │                                          │
│           ┌───────────────────────────┼───────────────────────────┐             │
│           ▼                           ▼                           ▼             │
│   ┌───────────────┐          ┌───────────────┐          ┌───────────────┐       │
│   │  GPU Worker   │          │  GPU Worker   │          │  GPU Worker   │       │
│   │  Pool 1       │          │  Pool 2       │          │  Pool N       │       │
│   │  (8× A10G)    │          │  (8× A10G)    │          │  (8× A10G)    │       │
│   │               │          │               │          │               │       │
│   │ ┌───────────┐ │          │ ┌───────────┐ │          │ ┌───────────┐ │       │
│   │ │  Triton   │ │          │ │  Triton   │ │          │ │  Triton   │ │       │
│   │ │ Inference │ │          │ │ Inference │ │          │ │ Inference │ │       │
│   │ │  Server   │ │          │ │  Server   │ │          │ │  Server   │ │       │
│   │ └───────────┘ │          │ └───────────┘ │          │ └───────────┘ │       │
│   │               │          │               │          │               │       │
│   │ Models:       │          │ Models:       │          │ Models:       │       │
│   │ • YOLOv8 Det  │          │ • YOLOv8 Det  │          │ • YOLOv8 Det  │       │
│   │ • DeepSORT    │          │ • DeepSORT    │          │ • DeepSORT    │       │
│   │ • ReID        │          │ • ReID        │          │ • ReID        │       │
│   └───────┬───────┘          └───────┬───────┘          └───────┬───────┘       │
│           │                          │                          │               │
│           └──────────────────────────┴──────────────────────────┘               │
│                                      │                                          │
│                                      ▼                                          │
│   ┌───────────────────────────────────────────────────────────────────────┐     │
│   │                    KAFKA (detections)                                  │     │
│   └───────────────────────────────────────────────────────────────────────┘     │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Key Optimizations

**1. Dynamic Batching**
```
┌────────────────────────────────────────────────────────────────────┐
│  Batch Size    Latency      Throughput     GPU Utilization        │
│  ──────────────────────────────────────────────────────────────── │
│  1             45ms         22 FPS         15%                    │
│  8             80ms         100 FPS        45%                    │
│  32            150ms        213 FPS        82%   ← OPTIMAL        │
│  64            280ms        228 FPS        85%                    │
└────────────────────────────────────────────────────────────────────┘
```

**2. Model Optimization Pipeline**
```
Original YOLOv8 → TensorRT Optimization → INT8 Quantization

Performance improvement:
• FP32: 22 FPS → FP16: 45 FPS → INT8: 90 FPS (4x improvement)
• Accuracy loss: <1% mAP
```

**3. Hierarchical Processing**
```
┌─────────────────────────────────────────────────────────────────┐
│                  PROCESSING HIERARCHY                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  All Frames (750K/s)                                            │
│       │                                                          │
│       ▼                                                          │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  TIER 1: Motion Detection (CPU)                         │    │
│  │  Filter: 70% frames have no motion                       │    │
│  │  Output: 225K frames/s                                   │    │
│  └────────────────────────┬────────────────────────────────┘    │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  TIER 2: Object Detection (GPU - YOLOv8)                │    │
│  │  Process: All motion frames                              │    │
│  │  Output: 225K frames/s with detections                   │    │
│  └────────────────────────┬────────────────────────────────┘    │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  TIER 3: Tracking & ReID (GPU)                          │    │
│  │  Process: Only frames with detections (~50%)             │    │
│  │  Output: 112K tracked objects/s                          │    │
│  └────────────────────────┬────────────────────────────────┘    │
│                           │                                      │
│                           ▼                                      │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  TIER 4: Specialized Models (on-demand)                 │    │
│  │  • Face recognition: Only when face detected (~5%)       │    │
│  │  • License plate: Only vehicles (~10%)                   │    │
│  │  • Pose estimation: Only for safety events (~1%)         │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### GPU Cluster Sizing

| Component | Per GPU | GPUs Needed | Cost/Month |
|-----------|---------|-------------|------------|
| Object Detection | 213 FPS | 1,056 | $316,800 |
| Tracking | 500 FPS | 450 | $135,000 |
| Face (5%) | 100 FPS | 113 | $33,900 |
| **Total** | - | **1,619** | **$485,700** |

### Performance Results

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Throughput | 178 FPS | 750K FPS | 4,213x |
| GPU Utilization | 30% | 82% | 2.7x |
| Cost per Frame | $0.001 | $0.00002 | 50x |
| Processing Latency P99 | 200ms | 85ms | 2.4x |

---

# 3. Storage Strategy

## 🎯 Problem Statement

| Metric | Current | Required | Gap |
|--------|---------|----------|-----|
| Write throughput | 200 MB/s | 25 GB/s | 125x |
| Storage cost/month | $6.5M | <$1M | 6.5x |
| Playback latency | 5-10s | <3s | 3x |

## 🚫 Naive Approach

**All Hot Storage (SSD):**
```
65 PB × $0.10/GB = $6,500,000/month
Single NFS server = 200 MB/s max throughput
```
❌ Cost-prohibitive, throughput bottleneck

## ✅ Solution: Tiered Object Storage

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        TIERED STORAGE ARCHITECTURE                               │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   VIDEO WRITE PATH:                                                             │
│   ┌──────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                           │  │
│   │  Ingestion ──▶ Segment Writer ──▶ S3 (Hot Tier)                          │  │
│   │                    │                                                      │  │
│   │                    └──▶ Metadata ──▶ PostgreSQL + Redis Cache            │  │
│   │                                                                           │  │
│   └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   STORAGE TIERS:                                                                │
│   ┌──────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                           │  │
│   │   ┌─────────────────┐  Lifecycle  ┌─────────────────┐  Lifecycle        │  │
│   │   │   HOT TIER      │ ─────────▶  │   WARM TIER     │ ─────────▶        │  │
│   │   │   (0-7 days)    │   7 days    │   (7-30 days)   │   30 days         │  │
│   │   │                 │             │                 │                    │  │
│   │   │ • S3 Standard   │             │ • S3 IA         │                    │  │
│   │   │ • $0.023/GB     │             │ • $0.0125/GB    │                    │  │
│   │   │ • <10ms access  │             │ • <50ms access  │                    │  │
│   │   │ • 15 PB         │             │ • 50 PB         │                    │  │
│   │   └─────────────────┘             └────────┬────────┘                    │  │
│   │                                            │                             │  │
│   │                                            ▼                             │  │
│   │                               ┌─────────────────────┐                    │  │
│   │                               │   COLD TIER         │  (Archive)        │  │
│   │                               │   (30+ days)        │                    │  │
│   │                               │                     │                    │  │
│   │                               │ • S3 Glacier        │                    │  │
│   │                               │ • $0.004/GB         │                    │  │
│   │                               │ • Hours to restore  │                    │  │
│   │                               └─────────────────────┘                    │  │
│   │                                                                           │  │
│   └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   COST COMPARISON:                                                              │
│   ┌──────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                           │  │
│   │   Strategy              Hot        Warm        Cold       Total/Month    │  │
│   │   ────────────────────────────────────────────────────────────────────   │  │
│   │   All Hot               65 PB      -           -          $6,500,000     │  │
│   │   Tiered (7/30 split)   15 PB      50 PB       Archive    $875,000       │  │
│   │                                                                           │  │
│   │   SAVINGS: 86%!                                                          │  │
│   │                                                                           │  │
│   └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Video Segment Design

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         VIDEO SEGMENT STRUCTURE                                  │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   Segment Duration: 5 minutes                                                   │
│   Why 5 minutes?                                                                │
│   • Small enough for quick uploads (~150 MB)                                    │
│   • Large enough to reduce metadata overhead                                    │
│   • Aligns with typical event investigation windows                            │
│                                                                                  │
│   S3 Key Structure:                                                             │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                          │  │
│   │   s3://video-{tier}/{org_id}/{year}/{month}/{day}/{camera_id}/          │  │
│   │                                           {timestamp}_{segment_id}.mp4   │  │
│   │                                                                          │  │
│   │   Example:                                                               │  │
│   │   s3://video-hot/org_abc/2024/06/20/cam_123/1718895600_seg001.mp4       │  │
│   │                                                                          │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   Parallel Upload Strategy:                                                     │
│   • 50K cameras × 1 upload/5min = 167 uploads/sec                              │
│   • Each upload: 150 MB in ~5 seconds                                          │
│   • Total: 167 × 150 MB = 25 GB/s ✓                                            │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Smart Retention Policies

```python
class RetentionPolicy:
    """Different retention based on content importance"""
    
    POLICIES = {
        "default": {
            "hot_days": 7,
            "warm_days": 30,
            "cold_days": 90
        },
        "has_events": {
            "hot_days": 14,      # Keep events accessible longer
            "warm_days": 90,
            "cold_days": 365
        },
        "critical_events": {
            "hot_days": 30,      # Critical: always hot for 30 days
            "warm_days": 365,
            "cold_days": None    # Never delete
        }
    }
```

### Performance Results

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Write Throughput | 200 MB/s | 25 GB/s | 125x |
| Storage Cost | $6.5M/mo | $875K/mo | 7.4x |
| Playback Start (Hot) | 5s | <500ms | 10x |
| Playback Start (Warm) | 10s | 2s | 5x |

---

# 4. Event Detection & Alerting

## 🎯 Problem Statement

| Metric | Current | Required | Gap |
|--------|---------|----------|-----|
| Detection writes/sec | 200K | 2.25M | 11x |
| Alert latency | 5-10s | <2s | 5x |
| Event correlation | None | Required | ∞ |

## 🚫 Naive Approach

**Direct PostgreSQL Writes:**
```
2.25M detections/sec × 500 bytes = 1.125 GB/s writes
PostgreSQL limit: ~200K writes/sec
Query performance degrades as table grows
```
❌ Database overload, query timeouts

## ✅ Solution: Stream Processing + Time-Series DB

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    EVENT PROCESSING ARCHITECTURE                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────┐     │
│   │                    KAFKA (detections)                                  │     │
│   │                    2.25M messages/sec                                  │     │
│   └───────────────────────────────────┬───────────────────────────────────┘     │
│                                       │                                          │
│                                       ▼                                          │
│   ┌───────────────────────────────────────────────────────────────────────┐     │
│   │                  APACHE FLINK CLUSTER                                  │     │
│   │                                                                        │     │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │     │
│   │  │   Zone      │  │  Temporal   │  │   Event     │  │   Alert     │  │     │
│   │  │  Matching   │  │  Windowing  │  │ Correlation │  │  Trigger    │  │     │
│   │  │             │  │  (tumbling/ │  │             │  │             │  │     │
│   │  │ • Point-in- │  │   sliding)  │  │ • Group by  │  │ • Match     │  │     │
│   │  │   polygon   │  │             │  │   track_id  │  │   rules     │  │     │
│   │  │ • Line cross│  │ • 10s/30s/  │  │ • Aggregate │  │ • Send      │  │     │
│   │  │             │  │   5min      │  │   behavior  │  │   alerts    │  │     │
│   │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  │     │
│   │         │                │                │                │         │     │
│   └─────────┼────────────────┼────────────────┼────────────────┼─────────┘     │
│             │                │                │                │                │
│             ▼                ▼                ▼                ▼                │
│   ┌───────────────┐  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐   │
│   │  TimescaleDB  │  │  TimescaleDB  │  │  PostgreSQL   │  │ Alert Service │   │
│   │  (detections) │  │   (metrics)   │  │   (events)    │  │               │   │
│   │               │  │               │  │               │  │ • Email       │   │
│   │ Partitioned   │  │ Aggregated    │  │ Enriched      │  │ • SMS         │   │
│   │ by time       │  │ per minute    │  │ events only   │  │ • Push        │   │
│   │               │  │               │  │ (~5K/sec)     │  │ • Webhook     │   │
│   └───────────────┘  └───────────────┘  └───────────────┘  └───────────────┘   │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Event Detection Rules (Flink SQL)

```sql
-- Loitering Detection: Person in zone > 30 seconds
CREATE TABLE loitering_events AS
SELECT 
    camera_id,
    zone_id,
    track_id,
    MIN(event_time) as start_time,
    MAX(event_time) as end_time,
    COUNT(*) as detection_count
FROM detections
WHERE object_type = 'PERSON'
GROUP BY 
    camera_id, zone_id, track_id,
    TUMBLE(event_time, INTERVAL '10' SECOND)
HAVING COUNT(*) > 3  -- More than 3 detections in 10s = loitering
    AND TIMESTAMPDIFF(SECOND, MIN(event_time), MAX(event_time)) > 30;

-- Intrusion Detection: Any person in restricted zone
CREATE TABLE intrusion_events AS
SELECT 
    d.camera_id,
    z.zone_id,
    z.zone_name,
    d.track_id,
    d.event_time,
    d.confidence
FROM detections d
JOIN zones z ON d.camera_id = z.camera_id
WHERE d.object_type = 'PERSON'
  AND z.zone_type = 'RESTRICTED'
  AND ST_Contains(z.polygon, ST_Point(d.bbox_center_x, d.bbox_center_y));
```

### Alert Delivery Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                       ASYNC ALERT DELIVERY                                       │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                         │    │
│   │   Event ──▶ Alert Queue ──▶ Alert Workers (10 pods) ──┬──▶ Email       │    │
│   │             (Redis)         (async, concurrent)       ├──▶ SMS         │    │
│   │                                                       ├──▶ Push        │    │
│   │                                                       └──▶ Webhook     │    │
│   │                                                                         │    │
│   │   Delivery Guarantees:                                                 │    │
│   │   • At-least-once delivery                                             │    │
│   │   • Retry with exponential backoff                                     │    │
│   │   • Dead-letter queue for failures                                     │    │
│   │                                                                         │    │
│   │   Performance:                                                         │    │
│   │   • 10 workers × 50 concurrent requests = 500 alerts/sec              │    │
│   │   • P99 delivery: < 1.5 seconds                                        │    │
│   │                                                                         │    │
│   └────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Performance Results

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Detection Writes | 200K/s | 2.25M/s | 11x |
| Event Processing | N/A | Real-time | ∞ |
| Alert Latency P99 | 10s | 1.5s | 6.7x |
| Query Latency (time-range) | 5s | 50ms | 100x |

---

# 5. Search & Retrieval

## 🎯 Problem Statement

| Metric | Current | Required | Gap |
|--------|---------|----------|-----|
| Search latency | 5-10s | <5s | 2x |
| Visual similarity | None | Required | ∞ |
| Full-text events | Table scan | Instant | ∞ |

## 🚫 Naive Approach

**PostgreSQL LIKE queries:**
```sql
SELECT * FROM events 
WHERE description LIKE '%person near entrance%'
ORDER BY created_at DESC;
-- Full table scan on billions of rows!
```
❌ Minutes to return results

## ✅ Solution: Hybrid Search Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        SEARCH ARCHITECTURE                                       │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────┐     │
│   │                    SEARCH API                                          │     │
│   │                                                                        │     │
│   │   Query Types:                                                         │     │
│   │   • Text search: "person near entrance"                               │     │
│   │   • Visual similarity: "find this person across cameras"              │     │
│   │   • Temporal: "events between 2pm and 3pm"                            │     │
│   │   • Faceted: filter by camera, type, severity                         │     │
│   └───────────────────────────────────────────┬───────────────────────────┘     │
│                                               │                                  │
│               ┌───────────────────────────────┼───────────────────────────┐     │
│               │                               │                           │     │
│               ▼                               ▼                           ▼     │
│   ┌───────────────────┐         ┌───────────────────┐       ┌───────────────┐   │
│   │  ELASTICSEARCH    │         │   VECTOR DB       │       │  TIMESCALE    │   │
│   │  (Text Search)    │         │   (Milvus)        │       │  (Time-range) │   │
│   │                   │         │                   │       │               │   │
│   │ • Event metadata  │         │ • Detection       │       │ • Detections  │   │
│   │ • Camera names    │         │   embeddings      │       │ • Aggregated  │   │
│   │ • Zone names      │         │   (512-dim)       │       │   metrics     │   │
│   │ • Full-text       │         │ • 100M vectors    │       │               │   │
│   │                   │         │ • HNSW index      │       │               │   │
│   └───────────────────┘         └───────────────────┘       └───────────────┘   │
│                                                                                  │
│   VISUAL SIMILARITY SEARCH:                                                     │
│   ┌───────────────────────────────────────────────────────────────────────┐     │
│   │                                                                        │     │
│   │   Reference Image ──▶ ReID Model ──▶ 512-dim Embedding                │     │
│   │                                            │                           │     │
│   │                                            ▼                           │     │
│   │                                      Vector Search                     │     │
│   │                                      (Milvus ANN)                      │     │
│   │                                            │                           │     │
│   │                                            ▼                           │     │
│   │                                      Top-K Similar                     │     │
│   │                                      (threshold: 0.75)                 │     │
│   │                                                                        │     │
│   │   Performance:                                                         │     │
│   │   • 100M vectors, HNSW index                                          │     │
│   │   • P99 latency: 50ms                                                 │     │
│   │   • Recall@10: 98%                                                    │     │
│   │                                                                        │     │
│   └───────────────────────────────────────────────────────────────────────┘     │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Caching Strategy

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         CACHING LAYERS                                           │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────┐     │
│   │  Cache Layer          TTL         Hit Rate    Data                    │     │
│   │  ─────────────────────────────────────────────────────────────────── │     │
│   │  CDN (CloudFront)     1 hour      95%         Thumbnails, clips       │     │
│   │  Redis (Hot)          5 min       80%         Recent events, streams  │     │
│   │  Redis (Session)      30 min      90%         User preferences        │     │
│   │  Local (Pod)          1 min       70%         Camera metadata         │     │
│   └───────────────────────────────────────────────────────────────────────┘     │
│                                                                                  │
│   CACHE INVALIDATION:                                                           │
│   • Event creation: Invalidate related camera/site caches                      │
│   • Camera status change: Invalidate camera list caches                        │
│   • Alert acknowledgment: Invalidate alert list caches                         │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Performance Results

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Text Search Latency | 5-10s | 200ms | 25-50x |
| Visual Search | N/A | 50ms | ∞ |
| Time-range Query | 3s | 30ms | 100x |
| Cache Hit Rate | 0% | 85% | ∞ |

---

## 📊 Summary: All Deep Dives Impact

| Deep Dive | Key Metric | Before | After | Factor |
|-----------|------------|--------|-------|--------|
| Ingestion | Cameras | 100 | 50,000 | 500x |
| ML Processing | FPS | 178 | 750,000 | 4,213x |
| Storage | Cost/mo | $6.5M | $875K | 7.4x |
| Events | Writes/sec | 200K | 2.25M | 11x |
| Search | Latency | 5-10s | 50-200ms | 50x |

---

## 📍 Navigation

| Previous | Up | Next |
|----------|-----|------|
| [← Basic HLD](./03-basic-hld-v1.md) | [README](../README.md) | [Final HLD →](./05-final-hld.md) |












