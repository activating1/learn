# 🎯 Final HLD - Production Architecture

*[← Previous: Deep Dives](./04-deep-dives.md) | [Back to Overview →](../README.md)*

---

## 📑 Table of Contents

1. [Complete Architecture Diagram](#-complete-architecture-diagram)
2. [Component Summary](#-component-summary)
3. [Request Flow with All Optimizations](#-request-flow-with-all-optimizations)
4. [Final Performance Metrics](#-final-performance-metrics)
5. [Technology Stack](#-technology-stack)
6. [Key Design Decisions](#-key-design-decisions)
7. [Production Considerations](#-production-considerations)
8. [Summary](#-summary)

---

## 🏛️ Complete Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                           S3 OBJECT STORAGE - PRODUCTION ARCHITECTURE                                │
└─────────────────────────────────────────────────────────────────────────────────────────────────────┘

                                              GLOBAL USERS
                                                   │
                    ┌──────────────────────────────┼──────────────────────────────┐
                    │                              │                              │
                    ▼                              ▼                              ▼
┌──────────────────────────────┐  ┌──────────────────────────────┐  ┌──────────────────────────────┐
│      CDN EDGE (Tokyo)        │  │      CDN EDGE (London)       │  │      CDN EDGE (NYC)          │
│  ┌────────────────────────┐  │  │  ┌────────────────────────┐  │  │  ┌────────────────────────┐  │
│  │  L1 Cache (100GB)      │  │  │  │  L1 Cache (100GB)      │  │  │  │  L1 Cache (100GB)      │  │
│  │  Hit Rate: 70%         │  │  │  │  Hit Rate: 70%         │  │  │  │  Hit Rate: 70%         │  │
│  │  Latency: 5-10ms       │  │  │  │  Latency: 5-10ms       │  │  │  │  Latency: 5-10ms       │  │
│  └────────────────────────┘  │  │  └────────────────────────┘  │  │  └────────────────────────┘  │
└──────────────────┬───────────┘  └──────────────────┬───────────┘  └──────────────────┬───────────┘
                   │                                 │                                 │
                   └─────────────────────────────────┼─────────────────────────────────┘
                                                     │
                                                     ▼
                          ┌────────────────────────────────────────────────┐
                          │              CDN ORIGIN SHIELD                  │
                          │         (Reduces origin requests 10x)           │
                          └────────────────────────────┬───────────────────┘
                                                       │
                    ┌──────────────────────────────────┼──────────────────────────────┐
                    │                                  │                              │
                    ▼                                  ▼                              ▼
┌──────────────────────────────┐  ┌──────────────────────────────┐  ┌──────────────────────────────┐
│    REGIONAL CACHE (Asia)     │  │   REGIONAL CACHE (Europe)    │  │   REGIONAL CACHE (Americas)  │
│  ┌────────────────────────┐  │  │  ┌────────────────────────┐  │  │  ┌────────────────────────┐  │
│  │  L2 Cache (10TB)       │  │  │  │  L2 Cache (10TB)       │  │  │  │  L2 Cache (10TB)       │  │
│  │  Redis Cluster         │  │  │  │  Redis Cluster         │  │  │  │  Redis Cluster         │  │
│  │  Hit Rate: 80%         │  │  │  │  Hit Rate: 80%         │  │  │  │  Hit Rate: 80%         │  │
│  │  Latency: 20-30ms      │  │  │  │  Latency: 20-30ms      │  │  │  │  Latency: 20-30ms      │  │
│  └────────────────────────┘  │  │  └────────────────────────┘  │  │  └────────────────────────┘  │
└──────────────────┬───────────┘  └──────────────────┬───────────┘  └──────────────────┬───────────┘
                   │                                 │                                 │
                   └─────────────────────────────────┼─────────────────────────────────┘
                                                     │
                                                     ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                        ORIGIN DATA CENTER                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                      │
│  ┌────────────────────────────────────────────────────────────────────────────────────────────────┐ │
│  │                                      LOAD BALANCER                                              │ │
│  │                                  (L7, TLS Termination)                                          │ │
│  └────────────────────────────────────────────┬───────────────────────────────────────────────────┘ │
│                                               │                                                      │
│            ┌──────────────────────────────────┼──────────────────────────────────┐                  │
│            │                                  │                                  │                  │
│            ▼                                  ▼                                  ▼                  │
│  ┌──────────────────┐              ┌──────────────────┐              ┌──────────────────┐          │
│  │   API SERVER 1   │              │   API SERVER 2   │              │   API SERVER N   │   ×100  │
│  │                  │              │                  │              │                  │          │
│  │ • Request Parse  │              │ • Request Parse  │              │ • Request Parse  │          │
│  │ • Auth/AuthZ     │              │ • Auth/AuthZ     │              │ • Auth/AuthZ     │          │
│  │ • Rate Limit     │              │ • Rate Limit     │              │ • Rate Limit     │          │
│  │ • Routing        │              │ • Routing        │              │ • Routing        │          │
│  └────────┬─────────┘              └────────┬─────────┘              └────────┬─────────┘          │
│           │                                 │                                 │                     │
│           └─────────────────────────────────┼─────────────────────────────────┘                     │
│                                             │                                                        │
│    ┌────────────────────────────────────────┼────────────────────────────────────────┐              │
│    │                                        │                                        │              │
│    ▼                                        ▼                                        ▼              │
│  ┌────────────────────────┐   ┌────────────────────────┐   ┌────────────────────────┐              │
│  │     AUTH SERVICE       │   │   MULTIPART MANAGER    │   │    ENCODING SERVICE    │              │
│  │                        │   │                        │   │                        │              │
│  │ • SigV4 Validation     │   │ • Upload Sessions      │   │ • RS(12,4) Encode      │              │
│  │ • Policy Evaluation    │   │ • Part Tracking        │   │ • RS(12,4) Decode      │              │
│  │ • ACL Check            │   │ • Zero-Copy Complete   │   │ • Streaming Pipeline   │              │
│  │ • Rate: 500K/s         │   │ • Cleanup Scheduler    │   │ • Rate: 2GB/s/core     │              │
│  └────────────────────────┘   └────────────────────────┘   └────────────────────────┘              │
│                                                                                                      │
│    ┌────────────────────────────────────────────────────────────────────────────────┐              │
│    │                            PARTITION MANAGER                                    │              │
│    │                                                                                 │              │
│    │   ┌─────────────────────────────────────────────────────────────────────────┐  │              │
│    │   │                      CONSISTENT HASH RING                                │  │              │
│    │   │                                                                          │  │              │
│    │   │   ┌────●────●────●────●────●────●────●────●────●────●────●────●────┐   │  │              │
│    │   │   │                    10,000 Virtual Nodes                        │   │  │              │
│    │   │   │                    Maps to 1,000+ Physical Nodes               │   │  │              │
│    │   │   └────────────────────────────────────────────────────────────────┘   │  │              │
│    │   │                                                                          │  │              │
│    │   │   Node Health │ Rack Mapping │ Capacity Weights │ Rebalance Queue       │  │              │
│    │   └─────────────────────────────────────────────────────────────────────────┘  │              │
│    └────────────────────────────────────────────────────────────────────────────────┘              │
│                                                                                                      │
│    ┌────────────────────────────────────────────────────────────────────────────────┐              │
│    │                            METADATA CLUSTER                                     │              │
│    │                                                                                 │              │
│    │   ┌─────────────────────────────────────────────────────────────────────────┐  │              │
│    │   │                    DISTRIBUTED KV STORE                                  │  │              │
│    │   │                                                                          │  │              │
│    │   │   ┌──────────┐   ┌──────────┐   ┌──────────┐        ┌──────────┐       │  │              │
│    │   │   │ Shard A  │   │ Shard B  │   │ Shard C  │  ...   │ Shard N  │ ×1000 │  │              │
│    │   │   │ L│F│F    │   │ L│F│F    │   │ L│F│F    │        │ L│F│F    │       │  │              │
│    │   │   │ (Raft)   │   │ (Raft)   │   │ (Raft)   │        │ (Raft)   │       │  │              │
│    │   │   └──────────┘   └──────────┘   └──────────┘        └──────────┘       │  │              │
│    │   │                                                                          │  │              │
│    │   │   Total Capacity: 5 PB  │  QPS: 50M reads, 10M writes  │  Latency: 5ms  │  │              │
│    │   └─────────────────────────────────────────────────────────────────────────┘  │              │
│    └────────────────────────────────────────────────────────────────────────────────┘              │
│                                                                                                      │
│    ┌────────────────────────────────────────────────────────────────────────────────┐              │
│    │                             ORIGIN CACHE (L3)                                   │              │
│    │                                                                                 │              │
│    │   ┌─────────────────────────┐   ┌─────────────────────────┐                    │              │
│    │   │   Memory Cache          │   │   SSD Cache             │                    │              │
│    │   │   1 TB (Hot blocks)     │   │   100 TB (Warm blocks)  │                    │              │
│    │   │   Hit Rate: 95%         │   │   Hit Rate: 90%         │                    │              │
│    │   └─────────────────────────┘   └─────────────────────────┘                    │              │
│    └────────────────────────────────────────────────────────────────────────────────┘              │
│                                                                                                      │
│    ┌────────────────────────────────────────────────────────────────────────────────┐              │
│    │                            STORAGE CLUSTER                                      │              │
│    │                                                                                 │              │
│    │   ┌─────────────────────────────────────────────────────────────────────────┐  │              │
│    │   │                       STORAGE NODES                                      │  │              │
│    │   │                                                                          │  │              │
│    │   │   ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐        ┌─────────┐   │  │              │
│    │   │   │ Node 1  │ │ Node 2  │ │ Node 3  │ │ Node 4  │  ...   │ Node N  │   │  │              │
│    │   │   │ Rack A  │ │ Rack B  │ │ Rack C  │ │ Rack D  │        │ Rack X  │   │  │              │
│    │   │   │ 100 TB  │ │ 100 TB  │ │ 100 TB  │ │ 100 TB  │        │ 100 TB  │   │  │              │
│    │   │   └─────────┘ └─────────┘ └─────────┘ └─────────┘        └─────────┘   │  │              │
│    │   │                                                                          │  │              │
│    │   │   Nodes: 10,000+  │  Total: 1+ EB  │  Encoding: RS(12,4)  │  11 nines   │  │              │
│    │   └─────────────────────────────────────────────────────────────────────────┘  │              │
│    └────────────────────────────────────────────────────────────────────────────────┘              │
│                                                                                                      │
│    ┌────────────────────────────────────────────────────────────────────────────────┐              │
│    │                          BACKGROUND SERVICES                                    │              │
│    │                                                                                 │              │
│    │   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │              │
│    │   │ GC Service   │  │  Lifecycle   │  │   Repair     │  │ Replication  │       │              │
│    │   │              │  │  Processor   │  │   Service    │  │  Manager     │       │              │
│    │   │ • Orphan GC  │  │ • Transitions│  │ • Scrubbing  │  │ • Cross-DC   │       │              │
│    │   │ • Part Clean │  │ • Expiration │  │ • Rebuilding │  │ • Sync       │       │              │
│    │   └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘       │              │
│    └────────────────────────────────────────────────────────────────────────────────┘              │
│                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📋 Component Summary

| Component | Purpose | Scale | Technology |
|-----------|---------|-------|------------|
| **CDN Edge** | Global content delivery | 200+ POPs | CloudFront/Cloudflare |
| **Regional Cache** | Hot object caching | 3 regions, 10TB each | Redis Cluster |
| **Load Balancer** | Request distribution | 10M req/s | nginx/HAProxy |
| **API Server** | Request handling | 100 instances | Go/Rust |
| **Auth Service** | Authentication/Authorization | 500K/s | Custom |
| **Multipart Manager** | Large upload handling | 1M concurrent | Custom |
| **Encoding Service** | Erasure coding | 2GB/s/core | ISA-L library |
| **Partition Manager** | Data distribution | 10K virtual nodes | Custom |
| **Metadata Cluster** | Object metadata | 1000 shards, 5PB | Custom (like DynamoDB) |
| **Origin Cache** | Block-level caching | 100TB SSD + 1TB RAM | Custom |
| **Storage Cluster** | Durable data storage | 10K+ nodes, 1+ EB | Custom |
| **GC Service** | Storage reclamation | Background | Custom |
| **Lifecycle Processor** | Automation rules | Daily | Custom |
| **Repair Service** | Data integrity | Continuous | Custom |

---

## 🔄 Request Flow with All Optimizations

### PUT Object Flow (100MB)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                         PUT OBJECT - OPTIMIZED FLOW                                  │
└─────────────────────────────────────────────────────────────────────────────────────┘

 Client          CDN      Regional    API        Auth       Encoding    Metadata    Storage
   │              │        Cache      Server     Service    Service     Store       Nodes
   │              │          │          │          │          │           │           │
   │ PUT request  │          │          │          │           │          │           │
   │─────────────►│          │          │          │           │          │           │
   │              │ Forward  │          │          │           │          │           │
   │              │─────────►│          │          │           │          │           │
   │              │          │ Forward  │          │           │          │           │
   │              │          │─────────►│          │           │          │           │
   │              │          │          │          │           │          │           │
   │              │          │          │ Validate │           │          │           │
   │              │          │          │─────────►│           │          │           │
   │              │          │          │◄─────────│           │          │           │
   │              │          │          │ OK       │           │          │           │
   │              │          │          │          │           │          │           │
   │              │          │          │ Stream   │           │          │           │
   │              │          │          │─────────────────────►│          │           │
   │              │          │          │          │  Encode   │          │           │
   │              │          │          │          │  RS(12,4) │          │           │
   │              │          │          │          │           │          │           │
   │              │          │          │          │  16 frags ─────────────────────►│
   │              │          │          │          │  parallel │          │  Write    │
   │              │          │          │          │           │          │  to 16    │
   │              │          │          │          │◄─────────────────────────────────│
   │              │          │          │          │  ACKs     │          │  nodes    │
   │              │          │          │          │           │          │           │
   │              │          │          │          │  Update   │          │           │
   │              │          │          │          │───────────────────────►          │
   │              │          │          │          │           │ Commit   │           │
   │              │          │          │          │           │ (Raft)   │           │
   │              │          │          │          │◄───────────────────────          │
   │              │          │          │          │           │          │           │
   │              │          │          │◄─────────────────────│          │           │
   │              │          │◄─────────│ 200 OK + ETag        │          │           │
   │              │◄─────────│          │          │           │          │           │
   │◄─────────────│          │          │          │           │          │           │
   │ 200 OK       │          │          │          │           │          │           │

Total Latency: 50-100ms
─────────────────────────
• Auth:        5ms
• Encoding:   20ms (parallel with streaming)
• Storage:    30ms (parallel to 16 nodes)
• Metadata:   10ms (Raft commit)
• Network:    20ms
```

### GET Object Flow (Cache Hit)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                        GET OBJECT - CACHE HIT FLOW                                   │
└─────────────────────────────────────────────────────────────────────────────────────┘

 Client          CDN Edge
   │                │
   │ GET request    │
   │───────────────►│
   │                │
   │                │──► Check L1 cache
   │                │    Cache HIT!
   │                │
   │◄───────────────│
   │ 200 OK + Data  │
   │                │

Total Latency: 5-10ms (CDN edge latency only)
```

### GET Object Flow (Cache Miss)

```
 Client      CDN      Regional    Origin      Metadata    Storage
   │          │        Cache      Cache       Store       Nodes
   │ GET      │          │          │           │           │
   │─────────►│          │          │           │           │
   │          │ Miss     │          │           │           │
   │          │─────────►│          │           │           │
   │          │          │ Miss     │           │           │
   │          │          │─────────►│           │           │
   │          │          │          │ Miss      │           │
   │          │          │          │──────────►│           │
   │          │          │          │           │ Get loc   │
   │          │          │          │           │───────────►
   │          │          │          │◄──────────│ Fragments │
   │          │          │          │           │◄───────────
   │          │          │          │ Decode    │           │
   │          │          │◄─────────│ + Cache   │           │
   │          │◄─────────│ + Cache  │           │           │
   │◄─────────│ + Cache  │          │           │           │
   │ 200 OK   │          │          │           │           │

Total Latency: 100-150ms (origin fetch)
After caching: 5-30ms (subsequent requests)
```

---

## 📊 Final Performance Metrics

### Latency

| Operation | P50 | P99 | P99.9 |
|-----------|-----|-----|-------|
| GET (CDN hit) | 10ms | 25ms | 50ms |
| GET (Regional hit) | 25ms | 50ms | 100ms |
| GET (Origin) | 75ms | 150ms | 300ms |
| PUT (small <1MB) | 50ms | 100ms | 200ms |
| PUT (large 100MB) | 100ms | 200ms | 500ms |
| DELETE | 30ms | 75ms | 150ms |
| LIST (1000 keys) | 50ms | 100ms | 250ms |

### Throughput

| Metric | Value |
|--------|-------|
| Read requests/sec | 10,000,000 |
| Write requests/sec | 1,000,000 |
| Data ingested/day | 1 PB |
| Data served/day | 10 PB |
| Concurrent connections | 10,000,000 |

### Durability & Availability

| Metric | Value |
|--------|-------|
| Durability | 99.999999999% (11 nines) |
| Availability | 99.99% (4 nines) |
| RPO (Recovery Point Objective) | 0 (no data loss) |
| RTO (Recovery Time Objective) | < 1 hour |

### Storage Efficiency

| Metric | Value |
|--------|-------|
| Erasure coding overhead | 33% (RS 12+4) |
| Compression ratio | 2-3x (for compressible data) |
| Deduplication (optional) | 20-40% for typical workloads |
| Effective storage efficiency | 60-70% |

---

## 🛠️ Technology Stack

| Layer | Technology | Rationale |
|-------|------------|-----------|
| **CDN** | CloudFront / Cloudflare | Global presence, DDoS protection |
| **Load Balancer** | nginx / HAProxy | High performance, L7 routing |
| **API Server** | Go / Rust | Low latency, high concurrency |
| **Regional Cache** | Redis Cluster | Fast KV operations, clustering |
| **Metadata Store** | Custom (DynamoDB-like) | Strong consistency, horizontal scale |
| **Erasure Coding** | Intel ISA-L | Hardware-accelerated encoding |
| **Storage Engine** | RocksDB (metadata) / ext4 (data) | LSM for metadata, direct I/O for data |
| **Consensus** | Raft (etcd) | Strong consistency for metadata |
| **Message Queue** | Kafka | Event streaming, replication |
| **Monitoring** | Prometheus + Grafana | Metrics collection and visualization |
| **Logging** | Elasticsearch + Fluentd | Log aggregation and search |
| **Container Orchestration** | Kubernetes | Service management |

---

## 🔑 Key Design Decisions

| Decision | Choice | Alternative Considered | Rationale |
|----------|--------|----------------------|-----------|
| Data Distribution | Consistent Hashing | Range partitioning | Minimal data movement on cluster changes |
| Durability | Erasure Coding RS(12,4) | 3x Replication | 11 nines with 33% overhead vs 8 nines with 200% |
| Metadata Store | Distributed KV | Sharded MySQL | Horizontal scale, strong consistency |
| Consistency Model | Strong (Raft) | Eventual | Simpler application logic, no stale reads |
| Large Objects | Multipart + Zero-Copy | Full concatenation | No timeout, resumable, O(1) completion |
| Caching | Multi-tier (CDN→Regional→Origin) | Single tier | 99.4% hit rate, global coverage |
| Storage Format | Objects as files | Packed/Log-structured | Simpler, better for large objects |
| Object Naming | Flat namespace with prefix | Hierarchical | Flexibility, better distribution |

---

## 🏭 Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Action |
|--------|-----------------|--------|
| Request latency P99 | > 500ms | Scale API servers |
| Error rate | > 0.1% | Investigate, possible rollback |
| Storage node failure | Any | Auto-repair initiated |
| Disk utilization | > 80% | Add capacity |
| Metadata shard latency | > 50ms | Investigate hot partition |
| Cache hit rate | < 60% | Increase cache size |
| Replication lag | > 1 minute | Alert, investigate |

### Capacity Planning

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      CAPACITY PLANNING MODEL                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Storage Growth:                                                        │
│   ═══════════════                                                        │
│   • Current: 1 EB                                                       │
│   • Growth rate: 50% YoY                                                │
│   • Year 1: 1.5 EB                                                      │
│   • Year 2: 2.25 EB                                                     │
│   • Year 3: 3.4 EB                                                      │
│                                                                          │
│   Node Planning:                                                         │
│   ══════════════                                                         │
│   • Nodes per EB: 15,000 (at 100TB effective per node)                 │
│   • Add 7,500 nodes/year to maintain growth                            │
│   • Lead time: 3 months for procurement                                 │
│   • Buffer: 20% for failures and rebalancing                           │
│                                                                          │
│   Traffic Growth:                                                        │
│   ═══════════════                                                        │
│   • Current: 10M req/s                                                  │
│   • Growth rate: 30% YoY                                                │
│   • API server scaling: Add 30 servers/year                            │
│   • Cache scaling: Add 3TB regional cache/year                         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Disaster Recovery

| Scenario | Detection | Recovery | RTO | RPO |
|----------|-----------|----------|-----|-----|
| Single node failure | Automatic (health check) | Auto-repair from fragments | 0 | 0 |
| Rack failure | Automatic | Parallel repair | < 1 hour | 0 |
| AZ failure | Automatic | Failover to other AZs | < 5 min | 0 |
| Region failure | Manual | Cross-region replication | < 1 hour | < 15 min |
| Data corruption | Scrubbing detection | Rebuild from parity | < 4 hours | 0 |

### Security Measures

| Layer | Measure | Implementation |
|-------|---------|----------------|
| Network | Encryption in transit | TLS 1.3 |
| Storage | Encryption at rest | AES-256 |
| Access | IAM + Bucket policies | Custom policy engine |
| Audit | Access logging | All operations logged |
| DDoS | Rate limiting + CDN | Per-IP and per-bucket limits |
| Data | Versioning + Object Lock | Ransomware protection |

---

## 📝 Summary

### Architecture Evolution

| Version | Key Features | Limitations |
|---------|--------------|-------------|
| **V1 (Naive)** | Single DB, 3x replication | Can't scale, 8 nines, high cost |
| **V2 (Optimized)** | Distributed metadata, EC, caching | Single region |
| **V3 (Production)** | Multi-region, CDN, full lifecycle | Current design |

### Key Achievements

| Metric | Target | Achieved |
|--------|--------|----------|
| Durability | 11 nines | ✅ 99.999999999% |
| Availability | 4 nines | ✅ 99.99% |
| Read Latency (P50) | < 50ms | ✅ 10-25ms |
| Write Latency (P50) | < 100ms | ✅ 50-100ms |
| Storage Efficiency | < 50% overhead | ✅ 33% |
| Scale | 100T objects | ✅ Designed for |
| Throughput | 10M req/s | ✅ Achieved |

### Trade-offs Made

| Trade-off | Choice | Reason |
|-----------|--------|--------|
| Consistency vs Latency | Strong consistency | Simpler app logic, worth +5ms |
| Cost vs Durability | 11 nines | Data loss is unacceptable |
| Simplicity vs Performance | More complex | Scale requirements demand it |
| Flexibility vs Efficiency | Standard formats | Compatibility with ecosystem |

---

## 🎉 Conclusion

This S3-compatible object storage system achieves:

1. **Exabyte-scale storage** with horizontal scalability
2. **11 nines durability** through erasure coding
3. **Sub-20ms reads** for cached content globally
4. **Strong consistency** for all operations
5. **Cost efficiency** with 33% storage overhead

The architecture handles all major S3 use cases including large file uploads, versioning, lifecycle management, and cross-region replication.

---

*[← Previous: Deep Dives](./04-deep-dives.md) | [Back to Overview →](../README.md)*












