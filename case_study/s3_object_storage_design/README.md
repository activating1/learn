# 🗄️ S3 Object Storage System - High-Level Design

## 📋 Overview

This case study presents a comprehensive High-Level Design (HLD) for building an **S3-compatible Object Storage System** - a distributed storage service that provides industry-leading durability, availability, and scalability for storing and retrieving any amount of data.

### What is Object Storage?

Object storage is a data storage architecture that manages data as objects, unlike file systems (hierarchical) or block storage (fixed-size blocks). Each object contains:
- **Data**: The actual file content
- **Metadata**: Descriptive information about the object
- **Unique Identifier**: A globally unique key to access the object

### Why S3 Matters

Amazon S3 has become the de-facto standard for cloud object storage, serving trillions of objects and handling millions of requests per second. Understanding its architecture teaches fundamental distributed systems concepts:

- **11 9s Durability** (99.999999999%) - Losing 1 object per 10 million years
- **4 9s Availability** (99.99%) - ~52 minutes downtime per year
- **Infinite Scale** - No practical limits on objects or storage
- **Strong Consistency** - Read-after-write consistency for all operations

---

## 📚 Document Navigation

| # | Document | Description |
|---|----------|-------------|
| 1 | [Requirements & Entities](./hld/01-requirements-and-entities.md) | Functional/Non-functional requirements, core entities, ER diagrams |
| 2 | [API Design](./hld/02-api-design.md) | RESTful API specifications, request/response formats |
| 3 | [Basic HLD (V1)](./hld/03-basic-hld.md) | Naive architecture, component responsibilities, identified problems |
| 4 | [Deep Dives](./hld/04-deep-dives.md) | Detailed exploration of key technical challenges |
| 5 | [Final HLD](./hld/05-final-hld.md) | Production-ready architecture with all optimizations |

---

## 🎯 Scope

This design covers all major S3 use cases:

### Core Operations
- ✅ Bucket management (create, delete, list)
- ✅ Object CRUD operations
- ✅ Multipart uploads for large objects
- ✅ Object versioning
- ✅ Object metadata and tagging

### Access Control
- ✅ Bucket policies
- ✅ Access Control Lists (ACLs)
- ✅ Pre-signed URLs for temporary access
- ✅ Cross-account access

### Advanced Features
- ✅ Object lifecycle management
- ✅ Cross-region replication
- ✅ Storage classes (Standard, Infrequent Access, Archive)
- ✅ Server-side encryption

### Operational Features
- ✅ Event notifications
- ✅ Access logging
- ✅ Metrics and monitoring

---

## 📊 Scale Estimation

Before diving into design, let's establish our scale targets:

### Traffic Estimates

| Metric | Value | Calculation |
|--------|-------|-------------|
| Total Objects | 100 trillion | Industry-scale deployment |
| Daily New Objects | 10 billion | ~115K writes/sec |
| Daily Reads | 100 billion | ~1.15M reads/sec |
| Read:Write Ratio | 10:1 | Read-heavy workload |
| Average Object Size | 100 KB | Mix of small and large |
| Daily Data Ingested | 1 PB | 10B × 100KB |

### Storage Estimates

| Metric | Value | Calculation |
|--------|-------|-------------|
| Total Storage | 10 EB (Exabytes) | 100T × 100KB |
| Metadata per Object | 1 KB | Key, attributes, checksums |
| Total Metadata | 100 TB | 100T × 1KB |
| Replication Factor | 3x | For durability |
| Raw Storage Needed | 30 EB | 10EB × 3 |

### Performance Requirements

| Metric | Target | Justification |
|--------|--------|---------------|
| Read Latency (p50) | < 50ms | User experience |
| Read Latency (p99) | < 200ms | Tail latency control |
| Write Latency (p50) | < 100ms | Application responsiveness |
| Upload Throughput | 100 MB/s per stream | Large file performance |
| Time to First Byte | < 100ms | Streaming start |

---

## 🏗️ Architecture Evolution

This case study follows a progressive architecture evolution:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        ARCHITECTURE EVOLUTION                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  V1: NAIVE                    V2: OPTIMIZED                PRODUCTION   │
│  ═══════════                  ═════════════                ══════════   │
│                                                                          │
│  ┌─────────┐                  ┌─────────┐                  ┌─────────┐  │
│  │ Single  │   ─────────►     │ Sharded │   ─────────►     │ Global  │  │
│  │ Server  │                  │ Cluster │                  │ Distrib │  │
│  └─────────┘                  └─────────┘                  └─────────┘  │
│                                                                          │
│  Problems:                    Solutions:                    Features:   │
│  • No redundancy              • Consistent hashing          • Multi-DC  │
│  • Single point               • Erasure coding              • CDN       │
│  • No scale                   • Metadata sharding           • Tiering   │
│  • Data loss                  • Multipart upload            • Lifecycle │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🔑 Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Data Distribution | Consistent Hashing | Even distribution, minimal reshuffling |
| Durability | Erasure Coding (RS 12+4) | 11 9s with 1.33x overhead vs 3x |
| Metadata Store | Distributed KV (like DynamoDB) | Horizontal scale, strong consistency |
| Large Objects | Multipart Upload | Parallel upload, resumability |
| Consistency | Strongly Consistent | Simplifies application logic |
| Caching | Multi-tier (CDN + Local) | Reduce latency and backend load |

---

## 🚀 Getting Started

Begin with [Requirements & Entities](./hld/01-requirements-and-entities.md) to understand:
- What the system must do (Functional Requirements)
- How well it must perform (Non-Functional Requirements)
- Core data models and relationships

---

## 📖 Reading Guide

**Estimated Time**: 2-3 hours for complete study

**Recommended Order**:
1. 📋 Requirements & Entities (20 min)
2. 🔌 API Design (15 min)
3. 🏗️ Basic HLD (20 min)
4. 🔬 Deep Dives (60 min)
5. 🎯 Final HLD (25 min)

**Prerequisites**:
- Basic understanding of distributed systems
- Familiarity with RESTful APIs
- Understanding of eventual vs strong consistency

---

*Next: [Requirements & Entities →](./hld/01-requirements-and-entities.md)*












