# 🏗️ Basic HLD (V1 - Naive Approach)

> Initial architecture design and identification of problems to solve

[← Previous: API Design](./02-api-design.md) | [Next: Deep Dive - Video Ingestion →](./04-deep-dive-video-ingestion.md)

---

## 🎯 Goals of V1

Before optimizing, we must understand:
1. What a simple system looks like
2. Where the bottlenecks are
3. Why we need specific optimizations

This naive approach helps us identify problems systematically.

---

## 📐 V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              NAIVE VIDEO PROCESSING ARCHITECTURE (V1)                        │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐    │
│  │                                   CAMERA LAYER                                       │    │
│  │                                                                                      │    │
│  │    ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐         ┌──────────┐     │    │
│  │    │ Camera 1 │  │ Camera 2 │  │ Camera 3 │  │ Camera 4 │  ...    │Camera 50K│     │    │
│  │    │  RTSP    │  │  RTSP    │  │  RTMP    │  │  RTSP    │         │  RTSP    │     │    │
│  │    └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘         └────┬─────┘     │    │
│  │         │             │             │             │                    │           │    │
│  └─────────┼─────────────┼─────────────┼─────────────┼────────────────────┼───────────┘    │
│            │             │             │             │                    │                 │
│            └─────────────┴─────────────┴──────┬──────┴────────────────────┘                 │
│                                               │                                             │
│                                               ▼                                             │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │                              INGESTION LAYER (Single Server)                         │   │
│  │                                                                                      │   │
│  │    ┌────────────────────────────────────────────────────────────────────────────┐   │   │
│  │    │                        VIDEO INGESTION SERVER                               │   │   │
│  │    │                                                                             │   │   │
│  │    │   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                    │   │   │
│  │    │   │   RTSP      │    │   Frame     │    │   Frame     │                    │   │   │
│  │    │   │  Connector  │───▶│  Decoder    │───▶│   Queue     │                    │   │   │
│  │    │   │             │    │  (FFmpeg)   │    │ (In-Memory) │                    │   │   │
│  │    │   └─────────────┘    └─────────────┘    └──────┬──────┘                    │   │   │
│  │    │                                                │                            │   │   │
│  │    └────────────────────────────────────────────────┼────────────────────────────┘   │   │
│  │                                                     │                                │   │
│  └─────────────────────────────────────────────────────┼────────────────────────────────┘   │
│                                                        │                                    │
│                                                        ▼                                    │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │                              PROCESSING LAYER (Single GPU)                           │   │
│  │                                                                                      │   │
│  │    ┌────────────────────────────────────────────────────────────────────────────┐   │   │
│  │    │                         ML PROCESSING SERVER                                │   │   │
│  │    │                                                                             │   │   │
│  │    │   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                    │   │   │
│  │    │   │   Object    │    │   Object    │    │   Event     │                    │   │   │
│  │    │   │  Detection  │───▶│  Tracking   │───▶│  Detection  │                    │   │   │
│  │    │   │  (YOLOv8)   │    │ (DeepSORT)  │    │   Rules     │                    │   │   │
│  │    │   └─────────────┘    └─────────────┘    └──────┬──────┘                    │   │   │
│  │    │                                                │                            │   │   │
│  │    └────────────────────────────────────────────────┼────────────────────────────┘   │   │
│  │                                                     │                                │   │
│  └─────────────────────────────────────────────────────┼────────────────────────────────┘   │
│                                                        │                                    │
│                     ┌──────────────────────────────────┼────────────────────┐               │
│                     │                                  │                    │               │
│                     ▼                                  ▼                    ▼               │
│  ┌──────────────────────────┐  ┌──────────────────────────────┐  ┌────────────────────┐    │
│  │     STORAGE LAYER        │  │      EVENT PROCESSOR         │  │   ALERT SERVICE    │    │
│  │                          │  │                               │  │                    │    │
│  │  ┌────────────────────┐  │  │  ┌─────────────────────────┐ │  │  ┌──────────────┐  │    │
│  │  │   Single NFS       │  │  │  │   PostgreSQL            │ │  │  │ Email/SMS    │  │    │
│  │  │   File Server      │  │  │  │   (All detections)      │ │  │  │ Gateway      │  │    │
│  │  │                    │  │  │  │                         │ │  │  │              │  │    │
│  │  │   /videos/         │  │  │  └─────────────────────────┘ │  │  └──────────────┘  │    │
│  │  │   cam_1/           │  │  │                               │  │                    │    │
│  │  │   cam_2/           │  │  │  ┌─────────────────────────┐ │  │  ┌──────────────┐  │    │
│  │  │   ...              │  │  │  │   Events Table          │ │  │  │ Push         │  │    │
│  │  │                    │  │  │  │   (Write-heavy)         │ │  │  │ Notification │  │    │
│  │  └────────────────────┘  │  │  └─────────────────────────┘ │  │  └──────────────┘  │    │
│  │                          │  │                               │  │                    │    │
│  └──────────────────────────┘  └──────────────────────────────┘  └────────────────────┘    │
│                                                                                             │
│                                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │                                    API LAYER                                         │   │
│  │                                                                                      │   │
│  │    ┌────────────────────────────────────────────────────────────────────────────┐   │   │
│  │    │                         MONOLITHIC API SERVER                               │   │   │
│  │    │                                                                             │   │   │
│  │    │   ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │   │   │
│  │    │   │ Camera  │  │  Video  │  │  Event  │  │  Alert  │  │ Search  │         │   │   │
│  │    │   │  APIs   │  │  APIs   │  │  APIs   │  │  APIs   │  │  APIs   │         │   │   │
│  │    │   └─────────┘  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │   │   │
│  │    │                                                                             │   │   │
│  │    └────────────────────────────────────────────────────────────────────────────┘   │   │
│  │                                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                             │
│                                               ▲                                             │
│                                               │                                             │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │                                   CLIENT LAYER                                       │   │
│  │                                                                                      │   │
│  │    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                         │   │
│  │    │  Web App     │    │ Mobile App   │    │   Webhooks   │                         │   │
│  │    │              │    │              │    │  (External)  │                         │   │
│  │    └──────────────┘    └──────────────┘    └──────────────┘                         │   │
│  │                                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                             │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📋 Component Responsibilities

| Component | Responsibility | Technology |
|-----------|----------------|------------|
| **Video Ingestion Server** | Connect to cameras, decode frames | FFmpeg, Python |
| **ML Processing Server** | Object detection, tracking | YOLOv8, DeepSORT, PyTorch |
| **NFS Storage** | Store video files | NFS v4 |
| **PostgreSQL** | Store detections, events, metadata | PostgreSQL 15 |
| **Alert Service** | Send notifications | SMTP, Twilio |
| **API Server** | Handle all client requests | Flask/Django |

---

## 🔄 Request Flow Walkthrough

### Flow 1: Camera Registration & Video Ingestion

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│                         CAMERA REGISTRATION FLOW                                    │
├────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌────────┐        ┌────────┐        ┌────────┐        ┌────────┐                 │
│  │ Admin  │        │  API   │        │  DB    │        │Ingestion│                 │
│  │        │        │ Server │        │        │        │ Server  │                 │
│  └───┬────┘        └───┬────┘        └───┬────┘        └───┬────┘                 │
│      │                 │                 │                  │                      │
│      │  POST /cameras  │                 │                  │                      │
│      │────────────────▶│                 │                  │                      │
│      │                 │                 │                  │                      │
│      │                 │  INSERT camera  │                  │                      │
│      │                 │────────────────▶│                  │                      │
│      │                 │                 │                  │                      │
│      │                 │     OK          │                  │                      │
│      │                 │◀────────────────│                  │                      │
│      │                 │                 │                  │                      │
│      │                 │  Start stream   │                  │                      │
│      │                 │────────────────────────────────────▶                      │
│      │                 │                 │                  │                      │
│      │  Camera created │                 │      Connect to RTSP                   │
│      │◀────────────────│                 │                  │─────┐               │
│      │                 │                 │                  │     │               │
│      │                 │                 │                  │◀────┘               │
│      │                 │                 │                  │                      │
└──────┴─────────────────┴─────────────────┴──────────────────┴──────────────────────┘
```

### Flow 2: Frame Processing & Event Detection

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│                        FRAME PROCESSING FLOW (Per Frame)                           │
├────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌────────┐     ┌────────┐     ┌────────┐     ┌────────┐     ┌────────┐          │
│  │Camera  │     │Ingestion│    │  ML    │     │  DB    │     │ Alert  │          │
│  │        │     │ Server │     │ Server │     │        │     │Service │          │
│  └───┬────┘     └───┬────┘     └───┬────┘     └───┬────┘     └───┬────┘          │
│      │              │              │              │              │                 │
│      │  RTSP Frame  │              │              │              │                 │
│      │─────────────▶│              │              │              │                 │
│      │              │              │              │              │                 │
│      │              │  Decode      │              │              │                 │
│      │              │──────┐       │              │              │                 │
│      │              │      │       │              │              │                 │
│      │              │◀─────┘       │              │              │                 │
│      │              │              │              │              │                 │
│      │              │  Send frame  │              │              │                 │
│      │              │─────────────▶│              │              │                 │
│      │              │              │              │              │                 │
│      │              │              │  YOLO detect │              │                 │
│      │              │              │──────┐       │              │                 │
│      │              │              │      │       │              │                 │
│      │              │              │◀─────┘       │              │                 │
│      │              │              │              │              │                 │
│      │              │              │  Track       │              │                 │
│      │              │              │──────┐       │              │                 │
│      │              │              │      │       │              │                 │
│      │              │              │◀─────┘       │              │                 │
│      │              │              │              │              │                 │
│      │              │              │INSERT detections            │                 │
│      │              │              │─────────────▶│              │                 │
│      │              │              │              │              │                 │
│      │              │              │  Check rules │              │                 │
│      │              │              │──────┐       │              │                 │
│      │              │              │      │       │              │                 │
│      │              │              │◀─────┘       │              │                 │
│      │              │              │              │              │                 │
│      │              │              │  If event:   │              │                 │
│      │              │              │  INSERT event│              │                 │
│      │              │              │─────────────▶│              │                 │
│      │              │              │              │              │                 │
│      │              │              │  Send alert  │              │                 │
│      │              │              │─────────────────────────────▶                 │
│      │              │              │              │              │                 │
│      │              │              │              │              │  Email/SMS      │
│      │              │              │              │              │─────────┐       │
│      │              │              │              │              │         │       │
│      │              │              │              │              │◀────────┘       │
│      │              │              │              │              │                 │
└──────┴──────────────┴──────────────┴──────────────┴──────────────┴─────────────────┘

⏱️ TIMING ANALYSIS (per frame):
├─ RTSP receive:     ~20ms
├─ Frame decode:     ~10ms
├─ Send to ML:       ~5ms
├─ YOLO detection:   ~50ms (GPU)
├─ Object tracking:  ~10ms
├─ DB insert:        ~5ms
├─ Rule evaluation:  ~2ms
├─ Alert send:       ~100ms (if triggered)
└─ TOTAL:            ~102ms (without alert) / ~202ms (with alert)
```

### Flow 3: Video Playback

```
┌────────────────────────────────────────────────────────────────────────────────────┐
│                           VIDEO PLAYBACK FLOW                                       │
├────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌────────┐        ┌────────┐        ┌────────┐        ┌────────┐                 │
│  │ User   │        │  API   │        │  DB    │        │  NFS   │                 │
│  │        │        │ Server │        │        │        │Storage │                 │
│  └───┬────┘        └───┬────┘        └───┬────┘        └───┬────┘                 │
│      │                 │                 │                  │                      │
│      │  GET playback   │                 │                  │                      │
│      │  ?start=T1      │                 │                  │                      │
│      │  &end=T2        │                 │                  │                      │
│      │────────────────▶│                 │                  │                      │
│      │                 │                 │                  │                      │
│      │                 │  Query segments │                  │                      │
│      │                 │  for time range │                  │                      │
│      │                 │────────────────▶│                  │                      │
│      │                 │                 │                  │                      │
│      │                 │  Segment paths  │                  │                      │
│      │                 │◀────────────────│                  │                      │
│      │                 │                 │                  │                      │
│      │                 │  Read video files                  │                      │
│      │                 │────────────────────────────────────▶                      │
│      │                 │                 │                  │                      │
│      │                 │                 │    Video data    │                      │
│      │                 │◀────────────────────────────────────                      │
│      │                 │                 │                  │                      │
│      │  Stream video   │                 │                  │                      │
│      │◀────────────────│                 │                  │                      │
│      │                 │                 │                  │                      │
└──────┴─────────────────┴─────────────────┴──────────────────┴──────────────────────┘

⏱️ TIMING ANALYSIS:
├─ Query DB:         ~50ms
├─ NFS file read:    ~500ms - 2s (depending on file size)
├─ Transcode:        ~200ms - 5s (if needed)
└─ TOTAL:            750ms - 7s (UNACCEPTABLE!)
```

---

## 🚨 PROBLEMS WITH V1 ARCHITECTURE

### Problem Matrix

| # | Problem | Impact | Affected Scale | Severity |
|---|---------|--------|----------------|----------|
| P1 | Single ingestion server | Can handle ~100 cameras max | 100 cameras | 🔴 Critical |
| P2 | Single GPU bottleneck | ~20 fps processing max | 1-2 cameras | 🔴 Critical |
| P3 | NFS storage bottleneck | ~100 MB/s write limit | 25 cameras | 🔴 Critical |
| P4 | PostgreSQL write overload | 750K writes/sec impossible | All | 🔴 Critical |
| P5 | No horizontal scaling | Can't add capacity | All | 🔴 Critical |
| P6 | Synchronous processing | High latency, blocking | All | 🟠 High |
| P7 | No tiered storage | High storage cost | All | 🟠 High |
| P8 | Alert delivery bottleneck | Slow notification | Alerts | 🟠 High |
| P9 | No caching | Repeated DB queries | API | 🟡 Medium |
| P10 | No search optimization | Full table scans | Search | 🟡 Medium |

---

### 🔴 P1: Single Ingestion Server Cannot Scale

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM: INGESTION BOTTLENECK                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   CURRENT STATE:                                                                 │
│   ┌──────────────────────────────────────────────────────────────────────────┐  │
│   │                    SINGLE INGESTION SERVER                                │  │
│   │                                                                           │  │
│   │   Resources:           Capacity:                                          │  │
│   │   • 32 CPU cores       • ~100 RTSP connections (TCP limit)               │  │
│   │   • 128 GB RAM         • ~400 Mbps decode bandwidth                      │  │
│   │   • 10 Gbps NIC        • Network becomes bottleneck at ~2500 cameras     │  │
│   │                                                                           │  │
│   │   ┌─────────────────────────────────────────────────────────────────┐    │  │
│   │   │  RTSP Connections:  [████████████████████████████░░░] 94/100    │    │  │
│   │   │  CPU Usage:         [██████████████████████████████] 98%        │    │  │
│   │   │  Memory:            [████████████████████░░░░░░░░░░] 68%        │    │  │
│   │   │  Network In:        [██████████████░░░░░░░░░░░░░░░░] 45%        │    │  │
│   │   └─────────────────────────────────────────────────────────────────┘    │  │
│   │                                                                           │  │
│   └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   REQUIREMENT: 50,000 concurrent cameras                                         │
│   CURRENT CAPACITY: 100 cameras                                                  │
│   GAP: 500x scaling needed!                                                      │
│                                                                                  │
│   WHY THIS HAPPENS:                                                             │
│   • Each RTSP connection = 1 thread (blocking I/O model)                        │
│   • FFmpeg decode is CPU-bound (~0.3 core per 1080p stream)                    │
│   • Memory: ~50 MB per stream for buffers                                       │
│   • File descriptor limits: 1024 default, 65535 max per process                │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

**Math:**
- 50,000 cameras × 4 Mbps = 200 Gbps ingestion
- 50,000 cameras × 0.3 cores = 15,000 CPU cores needed for decode
- 50,000 cameras × 50 MB = 2.5 TB RAM for buffers

---

### 🔴 P2: Single GPU Cannot Process All Frames

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM: GPU PROCESSING BOTTLENECK                            │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   CURRENT STATE (Single NVIDIA A100):                                           │
│                                                                                  │
│   ┌──────────────────────────────────────────────────────────────────────────┐  │
│   │   YOLOv8 Object Detection Performance:                                    │  │
│   │                                                                           │  │
│   │   Resolution    Batch Size    Latency      Throughput                     │  │
│   │   ────────────────────────────────────────────────────────                │  │
│   │   1080p         1             45ms         22 fps                         │  │
│   │   1080p         8             120ms        67 fps                         │  │
│   │   1080p         32            350ms        91 fps                         │  │
│   │   720p          32            180ms        178 fps                        │  │
│   │                                                                           │  │
│   │   BEST CASE: 178 fps on single GPU                                        │  │
│   │                                                                           │  │
│   └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   REQUIREMENT:                                                                   │
│   • 50,000 cameras × 15 fps = 750,000 frames/second                            │
│                                                                                  │
│   CURRENT CAPACITY:                                                             │
│   • 178 fps (best case)                                                         │
│                                                                                  │
│   GAP:                                                                           │
│   • Need 750,000 / 178 = 4,213 GPUs (theoretical minimum!)                     │
│   • With batching inefficiency: ~5,000+ GPUs                                    │
│                                                                                  │
│   ADDITIONAL MODELS NEEDED:                                                     │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │  Model               FPS/GPU    GPUs Needed                              │  │
│   │  ───────────────────────────────────────────                             │  │
│   │  Object Detection    178        4,213                                    │  │
│   │  Object Tracking     500        1,500                                    │  │
│   │  Face Recognition    100        7,500 (if all frames)                    │  │
│   │  Pose Estimation     80         9,375 (if all frames)                    │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

### 🔴 P3: NFS Storage Cannot Handle Write Load

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM: STORAGE BOTTLENECK                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   CURRENT STATE (Single NFS Server):                                            │
│                                                                                  │
│   ┌──────────────────────────────────────────────────────────────────────────┐  │
│   │                      NFS FILE SERVER                                      │  │
│   │                                                                           │  │
│   │   Hardware:                     Limits:                                   │  │
│   │   • 10 Gbps Network             • 1.25 GB/s theoretical max              │  │
│   │   • 24 HDDs (RAID-6)            • ~300 MB/s sustained write (HDD)        │  │
│   │   • 100 TB capacity             • ~50 MB/s random write                  │  │
│   │                                                                           │  │
│   │   NFS Overhead:                                                           │  │
│   │   • Protocol overhead: 10-15%                                            │  │
│   │   • Lock contention: High with many writers                              │  │
│   │   • Practical limit: ~100-200 MB/s                                       │  │
│   │                                                                           │  │
│   └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   REQUIREMENT:                                                                   │
│   • 50,000 cameras × 4 Mbps = 200 Gbps = 25 GB/s                               │
│                                                                                  │
│   CURRENT CAPACITY:                                                             │
│   • 100-200 MB/s = 0.1-0.2 GB/s                                                │
│                                                                                  │
│   GAP:                                                                           │
│   • Need 125-250x more storage throughput!                                      │
│                                                                                  │
│   ADDITIONAL PROBLEMS:                                                          │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │  Problem                Impact                                           │  │
│   │  ────────────────────────────────────────────────────────────            │  │
│   │  Single point of failure    Complete data loss if server fails          │  │
│   │  No geographic distribution All cameras write to one location           │  │
│   │  Uniform access pattern     Hot data mixed with cold data               │  │
│   │  Manual capacity planning   Can't auto-scale                            │  │
│   │  30-day retention × 25 GB/s = 64.8 PB needed!                           │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

### 🔴 P4: PostgreSQL Cannot Handle Detection Volume

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM: DATABASE WRITE OVERLOAD                              │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   DETECTION WRITE VOLUME:                                                        │
│                                                                                  │
│   ┌──────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                           │  │
│   │   Frames per second:     750,000                                          │  │
│   │   Detections per frame:  ~3 (average)                                     │  │
│   │   ─────────────────────────────                                           │  │
│   │   Detections per second: 2,250,000                                        │  │
│   │                                                                           │  │
│   │   Each detection record: ~500 bytes                                       │  │
│   │   Write throughput:      1.125 GB/s                                       │  │
│   │                                                                           │  │
│   └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   POSTGRESQL CAPACITY (Single Instance):                                        │
│                                                                                  │
│   ┌──────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                           │  │
│   │   Configuration:                                                          │  │
│   │   • 64 cores, 256 GB RAM, NVMe SSDs                                      │  │
│   │   • max_connections: 500                                                  │  │
│   │   • shared_buffers: 64 GB                                                │  │
│   │                                                                           │  │
│   │   Realistic Performance:                                                  │  │
│   │   • Simple INSERTs: ~50,000/sec                                          │  │
│   │   • Bulk INSERTs (COPY): ~200,000/sec                                    │  │
│   │   • With indexes: ~20,000-30,000/sec                                     │  │
│   │                                                                           │  │
│   │   BEST CASE: 200,000 writes/sec                                          │  │
│   │                                                                           │  │
│   └──────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   GAP ANALYSIS:                                                                  │
│   • Required: 2,250,000 writes/sec                                              │
│   • Available: 200,000 writes/sec                                               │
│   • Gap: 11.25x (need 12+ PostgreSQL instances)                                │
│                                                                                  │
│   BUT WAIT - THERE'S MORE PROBLEMS:                                             │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │  Issue                    Impact                                         │  │
│   │  ─────────────────────────────────────────────────────────               │  │
│   │  Index maintenance        Slows writes by 50%+ as table grows            │  │
│   │  VACUUM overhead          Table bloat, performance degradation           │  │
│   │  Query contention         Reads blocked by writes                        │  │
│   │  Replication lag          Replicas fall behind                           │  │
│   │  No time-series optimize  Bad for range queries                          │  │
│   │  30-day data:             5.8 trillion rows = impossible to query!       │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

### 🟠 P5-P8: Additional Critical Problems

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    ADDITIONAL ARCHITECTURE PROBLEMS                              │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌───────────────────────────────────────────────────────────────────────────┐  │
│  │ P5: NO HORIZONTAL SCALING                                                  │  │
│  │                                                                            │  │
│  │   Current: Vertical scaling only (bigger machines)                         │  │
│  │   Problem: Physical limits on CPU cores, memory, network                   │  │
│  │   Impact:  Cannot handle 50,000 cameras                                    │  │
│  │                                                                            │  │
│  │   ┌─────────────────────────────────────────────────────────────────┐     │  │
│  │   │  Vertical Scaling:     Horizontal Scaling:                       │     │  │
│  │   │  [████████████████]    [████] [████] [████] [████] [████]       │     │  │
│  │   │  Single big machine    Multiple smaller machines                 │     │  │
│  │   │  Cost: $$$$$           Cost: $$ per machine                     │     │  │
│  │   │  Limit: 128 cores      Limit: ∞ machines                        │     │  │
│  │   └─────────────────────────────────────────────────────────────────┘     │  │
│  └───────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│  ┌───────────────────────────────────────────────────────────────────────────┐  │
│  │ P6: SYNCHRONOUS PROCESSING                                                 │  │
│  │                                                                            │  │
│  │   Current Flow:                                                            │  │
│  │   Camera ─▶ Decode ─▶ Detect ─▶ Track ─▶ DB ─▶ Alert                      │  │
│  │                       ↑                                                    │  │
│  │                       │ BLOCKS entire pipeline!                            │  │
│  │                                                                            │  │
│  │   If ML server slow: frames dropped                                        │  │
│  │   If DB slow: ML server backs up                                          │  │
│  │   If Alert slow: everything waits                                         │  │
│  │                                                                            │  │
│  │   SOLUTION NEEDED: Async processing with message queues                   │  │
│  │                                                                            │  │
│  └───────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│  ┌───────────────────────────────────────────────────────────────────────────┐  │
│  │ P7: NO TIERED STORAGE                                                      │  │
│  │                                                                            │  │
│  │   Current: All video on same expensive storage                            │  │
│  │                                                                            │  │
│  │   Storage Costs (30 days, 50K cameras):                                   │  │
│  │   ┌─────────────────────────────────────────────────────────────────┐     │  │
│  │   │                                                                  │     │  │
│  │   │   All Hot Storage (SSD):                                        │     │  │
│  │   │   65 PB × $0.10/GB/month = $6,500,000/month 💀                 │     │  │
│  │   │                                                                  │     │  │
│  │   │   With Tiered Storage:                                          │     │  │
│  │   │   Hot (7 days):   15 PB × $0.025 = $375,000                    │     │  │
│  │   │   Warm (23 days): 50 PB × $0.01  = $500,000                    │     │  │
│  │   │   Total:                           $875,000/month ✓            │     │  │
│  │   │                                                                  │     │  │
│  │   │   SAVINGS: 86%!                                                 │     │  │
│  │   │                                                                  │     │  │
│  │   └─────────────────────────────────────────────────────────────────┘     │  │
│  │                                                                            │  │
│  └───────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│  ┌───────────────────────────────────────────────────────────────────────────┐  │
│  │ P8: ALERT DELIVERY BOTTLENECK                                              │  │
│  │                                                                            │  │
│  │   Current: Synchronous email/SMS sending                                   │  │
│  │                                                                            │  │
│  │   Alert Volume: 100 alerts/minute = 1.67 alerts/second                    │  │
│  │                                                                            │  │
│  │   Per Alert:                                                               │  │
│  │   • Email via SMTP: 200-500ms                                             │  │
│  │   • SMS via Twilio: 300-800ms                                             │  │
│  │   • Push notification: 100-300ms                                          │  │
│  │                                                                            │  │
│  │   If sending 3 channels per alert: ~1.5 seconds per alert                │  │
│  │   Maximum throughput: 0.67 alerts/second                                  │  │
│  │   Required: 1.67 alerts/second                                            │  │
│  │                                                                            │  │
│  │   GAP: 2.5x (will queue and delay alerts)                                │  │
│  │                                                                            │  │
│  └───────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Summary: V1 vs Requirements

| Metric | Required | V1 Capacity | Gap |
|--------|----------|-------------|-----|
| Concurrent Cameras | 50,000 | 100 | 500x |
| Frames/sec Processing | 750,000 | 178 | 4,213x |
| Video Write Throughput | 25 GB/s | 0.2 GB/s | 125x |
| Detection Writes/sec | 2,250,000 | 200,000 | 11.25x |
| Alert Delivery Latency | < 2 sec | 5-10 sec | 5x |
| Storage Cost/month | < $1M | $6.5M | 6.5x |
| System Availability | 99.95% | ~95% | N/A |

---

## 🎯 Deep Dives Needed

To solve these problems, we need to address:

1. **[Video Ingestion at Scale](./04-deep-dive-video-ingestion.md)** → P1, P5
   - Distributed ingestion workers
   - Edge processing
   - Protocol optimization

2. **[Real-time ML Processing](./05-deep-dive-real-time-processing.md)** → P2, P5, P6
   - GPU cluster management
   - Model optimization
   - Batching strategies

3. **[Storage Strategy](./06-deep-dive-storage-strategy.md)** → P3, P7
   - Tiered storage architecture
   - Object storage (S3)
   - Lifecycle management

4. **[Event Detection & Alerting](./07-deep-dive-event-detection.md)** → P4, P6, P8
   - Stream processing (Flink)
   - Time-series database
   - Async alert delivery

5. **[Search & Retrieval](./08-deep-dive-search-retrieval.md)** → P9, P10
   - Vector search for visual similarity
   - ElasticSearch for text
   - Caching strategies

---

## 📍 Navigation

| Previous | Up | Next |
|----------|-----|------|
| [← API Design](./02-api-design.md) | [README](../README.md) | [Deep Dive: Video Ingestion →](./04-deep-dive-video-ingestion.md) |












