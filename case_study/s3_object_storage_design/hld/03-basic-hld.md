# 🏗️ Basic HLD (V1 - Naive Approach)

*[← Previous: API Design](./02-api-design.md) | [Next: Deep Dives →](./04-deep-dives.md)*

---

## 📑 Table of Contents

1. [Overview](#-overview)
2. [Initial Architecture Diagram](#-initial-architecture-diagram)
3. [Component Responsibilities](#-component-responsibilities)
4. [Data Storage Design](#-data-storage-design)
5. [Request Flows](#-request-flows)
6. [Problems with Naive Approach](#-problems-with-naive-approach)
7. [Why We Need to Improve](#-why-we-need-to-improve)

---

## 🎯 Overview

In this section, we design a **simple, straightforward** object storage system that fulfills the basic functional requirements. This naive approach helps us:

1. Understand the core problem clearly
2. Identify bottlenecks and limitations
3. Set up the foundation for optimizations

### Design Goals for V1

| Goal | Target | Approach |
|------|--------|----------|
| Store objects | Up to 5TB per object | Single file storage |
| Retrieve objects | Any size, any time | Direct file read |
| List objects | Prefix-based | Database query |
| Basic durability | Survive disk failure | Simple replication |
| Access control | Bucket-level | Policy evaluation |

---

## 📐 Initial Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           S3 OBJECT STORAGE - V1 (NAIVE)                             │
└─────────────────────────────────────────────────────────────────────────────────────┘

                                        CLIENTS
                                           │
                    ┌──────────────────────┼──────────────────────┐
                    │                      │                      │
                    ▼                      ▼                      ▼
              ┌──────────┐          ┌──────────┐          ┌──────────┐
              │  SDK     │          │   CLI    │          │  Browser │
              │ (Python) │          │  (aws)   │          │  (Web)   │
              └────┬─────┘          └────┬─────┘          └────┬─────┘
                   │                     │                     │
                   └─────────────────────┼─────────────────────┘
                                         │
                                         ▼
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                   LOAD BALANCER                                      │
│                              (Round-Robin / L7 LB)                                   │
└─────────────────────────────────────────────────────────────────────────────────────┘
                                         │
                    ┌────────────────────┼────────────────────┐
                    │                    │                    │
                    ▼                    ▼                    ▼
           ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
           │   API Server │      │   API Server │      │   API Server │
           │      #1      │      │      #2      │      │      #3      │
           │              │      │              │      │              │
           │ • Auth       │      │ • Auth       │      │ • Auth       │
           │ • Routing    │      │ • Routing    │      │ • Routing    │
           │ • Validation │      │ • Validation │      │ • Validation │
           └──────┬───────┘      └──────┬───────┘      └──────┬───────┘
                  │                     │                     │
                  └─────────────────────┼─────────────────────┘
                                        │
              ┌─────────────────────────┼─────────────────────────┐
              │                         │                         │
              ▼                         ▼                         ▼
     ┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
     │  Metadata Store  │     │  Storage Service │     │  Auth Service    │
     │                  │     │                  │     │                  │
     │  ┌────────────┐  │     │  • Put Object    │     │  • Validate Sig  │
     │  │   MySQL    │  │     │  • Get Object    │     │  • Check Policy  │
     │  │  (Single)  │  │     │  • Delete Object │     │  • Evaluate ACL  │
     │  └────────────┘  │     │                  │     │                  │
     │                  │     └────────┬─────────┘     └──────────────────┘
     │  Tables:         │              │
     │  • buckets       │              │
     │  • objects       │              │
     │  • policies      │              │
     │  • acls          │              │
     └──────────────────┘              │
                                       │
              ┌────────────────────────┼────────────────────────┐
              │                        │                        │
              ▼                        ▼                        ▼
     ┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
     │  Storage Node 1  │     │  Storage Node 2  │     │  Storage Node 3  │
     │                  │     │                  │     │                  │
     │  ┌────────────┐  │     │  ┌────────────┐  │     │  ┌────────────┐  │
     │  │   Disk 1   │  │     │  │   Disk 1   │  │     │  │   Disk 1   │  │
     │  ├────────────┤  │     │  ├────────────┤  │     │  ├────────────┤  │
     │  │   Disk 2   │  │     │  │   Disk 2   │  │     │  │   Disk 2   │  │
     │  ├────────────┤  │     │  ├────────────┤  │     │  ├────────────┤  │
     │  │   Disk 3   │  │     │  │   Disk 3   │  │     │  │   Disk 3   │  │
     │  └────────────┘  │     │  └────────────┘  │     │  └────────────┘  │
     │                  │     │                  │     │                  │
     │  Objects stored  │     │  Objects stored  │     │  Objects stored  │
     │  as files        │     │  as files        │     │  as files        │
     └──────────────────┘     └──────────────────┘     └──────────────────┘

                              REPLICATION: 3x copies
                              (Each object stored on 3 nodes)
```

---

## 📋 Component Responsibilities

### 1. Load Balancer

| Responsibility | Implementation | Notes |
|----------------|----------------|-------|
| Distribute requests | Round-robin | No session affinity needed |
| Health checks | HTTP /health | Remove unhealthy API servers |
| SSL termination | TLS 1.2+ | Offload encryption from API servers |
| Rate limiting | Token bucket | Prevent abuse |

### 2. API Server (Stateless)

```
┌─────────────────────────────────────────────────────────────────┐
│                        API SERVER                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  Request    │  │   Auth      │  │  Request    │              │
│  │  Parser     │──►  Handler    │──►  Router     │              │
│  └─────────────┘  └─────────────┘  └──────┬──────┘              │
│                                           │                      │
│                    ┌──────────────────────┼─────────────────┐   │
│                    │                      │                 │   │
│                    ▼                      ▼                 ▼   │
│           ┌──────────────┐      ┌──────────────┐    ┌──────────┐│
│           │   Bucket     │      │   Object     │    │  Access  ││
│           │   Handler    │      │   Handler    │    │ Control  ││
│           │              │      │              │    │ Handler  ││
│           │ • Create     │      │ • Put        │    │          ││
│           │ • Delete     │      │ • Get        │    │ • Policy ││
│           │ • List       │      │ • Delete     │    │ • ACL    ││
│           │ • Head       │      │ • Copy       │    │          ││
│           └──────────────┘      └──────────────┘    └──────────┘│
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

| Responsibility | Description |
|----------------|-------------|
| Parse request | Extract bucket, key, operation from URL |
| Authenticate | Validate SigV4 signature |
| Authorize | Check bucket policy, ACL, IAM |
| Route | Direct to appropriate handler |
| Validate | Check request parameters |
| Coordinate | Orchestrate metadata + storage operations |

### 3. Metadata Store (MySQL)

**Schema Design:**

```sql
-- Buckets table
CREATE TABLE buckets (
    bucket_name VARCHAR(63) PRIMARY KEY,
    account_id VARCHAR(12) NOT NULL,
    region VARCHAR(20) NOT NULL,
    versioning_status ENUM('DISABLED', 'ENABLED', 'SUSPENDED') DEFAULT 'DISABLED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_account (account_id)
);

-- Objects table
CREATE TABLE objects (
    bucket_name VARCHAR(63) NOT NULL,
    object_key VARCHAR(1024) NOT NULL,
    version_id VARCHAR(64) NOT NULL DEFAULT 'null',
    
    size BIGINT NOT NULL,
    etag VARCHAR(64) NOT NULL,
    content_type VARCHAR(255),
    storage_class VARCHAR(32) DEFAULT 'STANDARD',
    
    -- Physical location
    storage_node VARCHAR(64) NOT NULL,
    file_path VARCHAR(1024) NOT NULL,
    
    is_latest BOOLEAN DEFAULT TRUE,
    is_delete_marker BOOLEAN DEFAULT FALSE,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_modified TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    PRIMARY KEY (bucket_name, object_key, version_id),
    INDEX idx_prefix (bucket_name, object_key),
    INDEX idx_storage (storage_node, file_path)
);

-- Object metadata (user-defined)
CREATE TABLE object_metadata (
    bucket_name VARCHAR(63) NOT NULL,
    object_key VARCHAR(1024) NOT NULL,
    version_id VARCHAR(64) NOT NULL,
    meta_key VARCHAR(128) NOT NULL,
    meta_value VARCHAR(2048) NOT NULL,
    
    PRIMARY KEY (bucket_name, object_key, version_id, meta_key)
);

-- Bucket policies
CREATE TABLE bucket_policies (
    bucket_name VARCHAR(63) PRIMARY KEY,
    policy_json TEXT NOT NULL,
    version VARCHAR(32),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Object ACLs
CREATE TABLE object_acls (
    bucket_name VARCHAR(63) NOT NULL,
    object_key VARCHAR(1024) NOT NULL,
    version_id VARCHAR(64) NOT NULL,
    grantee_type VARCHAR(32) NOT NULL,  -- CanonicalUser, Group
    grantee_id VARCHAR(256) NOT NULL,
    permission VARCHAR(32) NOT NULL,    -- FULL_CONTROL, READ, WRITE, etc.
    
    PRIMARY KEY (bucket_name, object_key, version_id, grantee_id)
);

-- Multipart uploads
CREATE TABLE multipart_uploads (
    upload_id VARCHAR(64) PRIMARY KEY,
    bucket_name VARCHAR(63) NOT NULL,
    object_key VARCHAR(1024) NOT NULL,
    storage_class VARCHAR(32) DEFAULT 'STANDARD',
    initiated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_bucket_key (bucket_name, object_key)
);

-- Parts
CREATE TABLE parts (
    upload_id VARCHAR(64) NOT NULL,
    part_number INT NOT NULL,
    size BIGINT NOT NULL,
    etag VARCHAR(64) NOT NULL,
    storage_node VARCHAR(64) NOT NULL,
    file_path VARCHAR(1024) NOT NULL,
    
    PRIMARY KEY (upload_id, part_number)
);
```

### 4. Storage Service

| Responsibility | Implementation |
|----------------|----------------|
| Store object data | Write to local filesystem |
| Retrieve object data | Read from filesystem |
| Replicate data | Synchronous copy to replicas |
| Calculate checksum | MD5/SHA-256 for ETag |
| Manage disk space | Monitor usage, alert on low space |

### 5. Storage Node

```
┌─────────────────────────────────────────────────────────────────┐
│                       STORAGE NODE                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  File Organization:                                              │
│  ══════════════════                                              │
│                                                                  │
│  /data/                                                          │
│    └── s3/                                                       │
│        └── {bucket_name}/                                        │
│            └── {object_key}                                      │
│                                                                  │
│  Example:                                                        │
│  /data/s3/my-bucket/images/photo.jpg                            │
│  /data/s3/my-bucket/videos/movie.mp4                            │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                      DISK LAYOUT                         │    │
│  ├─────────────────────────────────────────────────────────┤    │
│  │  /dev/sda1  [OS]     50GB                               │    │
│  │  /dev/sdb   [DATA]   8TB   ──► /data/s3/                │    │
│  │  /dev/sdc   [DATA]   8TB   ──► /data/s3/                │    │
│  │  /dev/sdd   [DATA]   8TB   ──► /data/s3/                │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  Storage Daemon:                                                 │
│  ═══════════════                                                 │
│  • HTTP server for data transfer                                 │
│  • Health reporting                                              │
│  • Disk space monitoring                                         │
│  • Local file operations                                         │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 6. Auth Service

| Responsibility | Implementation |
|----------------|----------------|
| Validate signature | Recompute SigV4, compare |
| Lookup credentials | Query access key → user |
| Evaluate policies | Parse JSON, match statements |
| Check ACLs | Look up grants for principal |
| Return decision | Allow / Deny with reason |

---

## 💾 Data Storage Design

### Object Storage Strategy

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    NAIVE REPLICATION STRATEGY                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Client uploads: images/photo.jpg (2.5MB)                              │
│                                                                          │
│   1. API Server receives object                                          │
│   2. Calculate MD5 hash → ETag                                          │
│   3. Choose 3 storage nodes (round-robin)                               │
│   4. Write object to ALL 3 nodes synchronously                          │
│   5. Update metadata in MySQL                                           │
│   6. Return success to client                                           │
│                                                                          │
│                                                                          │
│          ┌───────────────────────────────────────────────────┐          │
│          │                 WRITE PATH                         │          │
│          └───────────────────────────────────────────────────┘          │
│                                                                          │
│   Client ──► API Server ──┬──► Storage Node 1 ──► /data/s3/.../photo.jpg│
│                           │                                              │
│                           ├──► Storage Node 2 ──► /data/s3/.../photo.jpg│
│                           │                                              │
│                           └──► Storage Node 3 ──► /data/s3/.../photo.jpg│
│                                                                          │
│                               (All 3 writes must succeed)               │
│                                                                          │
│                                                                          │
│          ┌───────────────────────────────────────────────────┐          │
│          │                 READ PATH                          │          │
│          └───────────────────────────────────────────────────┘          │
│                                                                          │
│   Client ──► API Server ──► Metadata Lookup ──► Storage Node 1          │
│                                                     │                    │
│                                                     ▼                    │
│                                              Read file, stream           │
│                                              back to client              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Storage Overhead Analysis

| Metric | Value | Calculation |
|--------|-------|-------------|
| Original Object | 1 GB | - |
| Replication Factor | 3x | Industry standard |
| Raw Storage Needed | 3 GB | 1GB × 3 |
| Storage Efficiency | 33% | 1/3 |

---

## 🔄 Request Flows

### 1. PUT Object Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         PUT OBJECT FLOW                                  │
└─────────────────────────────────────────────────────────────────────────┘

Client                API Server          Auth           Metadata         Storage
  │                       │                │                │               │
  │  PUT /bucket/key      │                │                │               │
  │  + Headers + Body     │                │                │               │
  │──────────────────────►│                │                │               │
  │                       │                │                │               │
  │                       │ Validate Sig   │                │               │
  │                       │───────────────►│                │               │
  │                       │                │                │               │
  │                       │◄───────────────│                │               │
  │                       │   User Info    │                │               │
  │                       │                │                │               │
  │                       │ Check bucket exists             │               │
  │                       │───────────────────────────────►│               │
  │                       │                │                │               │
  │                       │◄───────────────────────────────│               │
  │                       │   Bucket info  │                │               │
  │                       │                │                │               │
  │                       │ Evaluate policy │               │               │
  │                       │───────────────►│                │               │
  │                       │                │                │               │
  │                       │◄───────────────│                │               │
  │                       │   ALLOW        │                │               │
  │                       │                │                │               │
  │                       │                │                │               │
  │                       │ Write to storage nodes          │               │
  │                       │─────────────────────────────────────────────────►│
  │                       │                │                │               │
  │                       │◄─────────────────────────────────────────────────│
  │                       │   ACK (ETag)   │                │               │
  │                       │                │                │               │
  │                       │ Save metadata  │                │               │
  │                       │───────────────────────────────►│               │
  │                       │                │                │               │
  │                       │◄───────────────────────────────│               │
  │                       │   Success      │                │               │
  │                       │                │                │               │
  │   200 OK + ETag       │                │                │               │
  │◄──────────────────────│                │                │               │
  │                       │                │                │               │

Latency Breakdown (2.5MB object):
════════════════════════════════
• Network (client → server):    20ms
• Signature validation:          2ms
• Metadata lookup:              10ms
• Policy evaluation:             5ms
• Write to 3 nodes:            150ms  ◄── BOTTLENECK (synchronous)
• Metadata save:                10ms
• Network (server → client):    20ms
─────────────────────────────────────
• Total:                       ~217ms
```

### 2. GET Object Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         GET OBJECT FLOW                                  │
└─────────────────────────────────────────────────────────────────────────┘

Client                API Server          Auth           Metadata         Storage
  │                       │                │                │               │
  │  GET /bucket/key      │                │                │               │
  │──────────────────────►│                │                │               │
  │                       │                │                │               │
  │                       │ Validate Sig   │                │               │
  │                       │───────────────►│                │               │
  │                       │◄───────────────│                │               │
  │                       │                │                │               │
  │                       │ Get object metadata             │               │
  │                       │───────────────────────────────►│               │
  │                       │                │                │               │
  │                       │◄───────────────────────────────│               │
  │                       │   Object info + storage location│               │
  │                       │                │                │               │
  │                       │ Evaluate policy │               │               │
  │                       │───────────────►│                │               │
  │                       │◄───────────────│                │               │
  │                       │                │                │               │
  │                       │ Read from storage node          │               │
  │                       │─────────────────────────────────────────────────►│
  │                       │                │                │               │
  │   200 OK + Headers    │                │                │               │
  │◄──────────────────────│◄─────────────────────────────────────────────────│
  │   + Streaming Body    │   (Data streamed through API server)            │
  │◄══════════════════════│◄═════════════════════════════════════════════════│
  │                       │                │                │               │

Latency Breakdown (2.5MB object):
════════════════════════════════
• Network (client → server):    20ms
• Signature validation:          2ms
• Metadata lookup:              10ms
• Policy evaluation:             5ms
• Read from storage:            30ms  (Time to first byte)
• Stream 2.5MB @ 100MB/s:       25ms
• Network (server → client):    50ms  (depends on client bandwidth)
─────────────────────────────────────
• Total TTFB:                  ~67ms
• Total completion:           ~142ms
```

### 3. LIST Objects Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        LIST OBJECTS FLOW                                 │
└─────────────────────────────────────────────────────────────────────────┘

Client                API Server          Auth           Metadata (MySQL)
  │                       │                │                │
  │  GET /?list-type=2    │                │                │
  │  &prefix=images/      │                │                │
  │  &max-keys=1000       │                │                │
  │──────────────────────►│                │                │
  │                       │                │                │
  │                       │ Validate Sig   │                │
  │                       │───────────────►│                │
  │                       │◄───────────────│                │
  │                       │                │                │
  │                       │ Query objects with prefix       │
  │                       │───────────────────────────────►│
  │                       │                │                │
  │                       │   SELECT * FROM objects         │
  │                       │   WHERE bucket_name = ?         │
  │                       │   AND object_key LIKE 'images/%'│
  │                       │   ORDER BY object_key           │
  │                       │   LIMIT 1000                    │
  │                       │                │                │
  │                       │◄───────────────────────────────│
  │                       │   Result set   │                │
  │                       │                │                │
  │   200 OK              │                │                │
  │   + XML response      │                │                │
  │◄──────────────────────│                │                │
  │                       │                │                │

Query Performance:
═════════════════
• With proper index: O(log n + k) where k = returned rows
• Bucket with 10M objects: ~50-100ms
• Bucket with 100M objects: ~500ms-1s  ◄── PROBLEM!
```

### 4. Multipart Upload Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     MULTIPART UPLOAD FLOW                                │
└─────────────────────────────────────────────────────────────────────────┘

          INITIATE              UPLOAD PARTS           COMPLETE
             │                       │                     │
             ▼                       ▼                     ▼

Client ─► POST ?uploads   Client ─► PUT ?partNumber=1  Client ─► POST ?uploadId=
             │                       │                     │
             ▼                       ▼                     ▼
       Generate UploadId       Store part on       Combine parts into
       Save to metadata        storage nodes       final object
             │                       │                     │
             ▼                       ▼                     ▼
       Return UploadId         Return ETag          Return final ETag


Detailed Complete Flow:
═══════════════════════

1. Read all parts from `parts` table
2. Verify all part numbers are sequential
3. Verify all ETags match
4. Concatenate parts into single object:
   
   ┌─────────────────────────────────────────────────────────────────┐
   │  Part 1 (100MB)  │  Part 2 (100MB)  │  Part 3 (50MB)  │        │
   │  ETag: abc123    │  ETag: def456    │  ETag: ghi789   │        │
   └─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
   ┌─────────────────────────────────────────────────────────────────┐
   │                    Final Object (250MB)                         │
   │                    ETag: "xyz789-3" (multipart format)          │
   └─────────────────────────────────────────────────────────────────┘

5. Delete temporary parts
6. Update metadata with final object
7. Return success

PROBLEM: Complete operation blocks while concatenating!
        For 5TB object = several minutes of blocking!
```

---

## ⚠️ Problems with Naive Approach

### Problem Matrix

| # | Problem | Impact | Severity |
|---|---------|--------|----------|
| P1 | Single metadata database | SPOF, limited scale | 🔴 Critical |
| P2 | Synchronous replication | High write latency | 🔴 Critical |
| P3 | 3x storage overhead | High costs | 🟡 High |
| P4 | Large object handling | Timeout, memory issues | 🔴 Critical |
| P5 | No caching | High read latency | 🟡 High |
| P6 | LIST operation performance | Slow for large buckets | 🟡 High |
| P7 | No data locality | Cross-DC traffic | 🟡 High |
| P8 | Garbage collection | Storage leaks | 🟠 Medium |
| P9 | Hot partition | Single prefix bottleneck | 🟡 High |
| P10 | Consistency issues | Stale reads possible | 🟠 Medium |

---

### P1: Single Metadata Database (SPOF)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM: SINGLE POINT OF FAILURE                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Current State:                                                         │
│   ══════════════                                                         │
│                                                                          │
│   ┌─────────────┐         ┌─────────────┐                               │
│   │ API Server  │────────►│   MySQL     │◄──── All metadata here!       │
│   └─────────────┘         │  (Single)   │                               │
│                           └─────────────┘                               │
│                                  │                                       │
│                                  │  If MySQL dies:                       │
│                                  ▼  • No bucket lookups                  │
│                              💥 DEAD  • No object metadata                │
│                                       • Complete service outage          │
│                                                                          │
│   Scale Limits:                                                          │
│   ═════════════                                                          │
│                                                                          │
│   • 100 trillion objects × 1KB metadata = 100TB metadata                │
│   • Single MySQL can't handle 100TB                                     │
│   • Single MySQL can't handle 1M+ QPS                                   │
│   • Connection limits: ~10,000 connections max                          │
│                                                                          │
│   Failure Scenarios:                                                     │
│   ══════════════════                                                     │
│                                                                          │
│   1. MySQL crash → Complete outage                                      │
│   2. Disk full → All writes fail                                        │
│   3. Slow queries → Service degradation                                 │
│   4. Replication lag → Stale reads                                      │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

**Impact Analysis:**

| Metric | Current | Required | Gap |
|--------|---------|----------|-----|
| Storage | 16 TB max | 100 TB | 6x |
| QPS | 50,000 | 1,000,000 | 20x |
| Connections | 10,000 | 100,000 | 10x |
| Availability | 99.9% | 99.99% | 10x |

---

### P2: Synchronous Replication Latency

```
┌─────────────────────────────────────────────────────────────────────────┐
│                PROBLEM: SYNCHRONOUS WRITE TO 3 NODES                     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Timeline for 10MB object:                                             │
│   ═══════════════════════                                               │
│                                                                          │
│   0ms        100ms       200ms       300ms       400ms                  │
│   │           │           │           │           │                      │
│   ├───────────┼───────────┼───────────┼───────────┤                      │
│   │           │           │           │           │                      │
│   │◄─────────►│           │           │           │                      │
│   │  Node 1   │           │           │           │                      │
│   │  100ms    │           │           │           │                      │
│   │           │◄─────────►│           │           │                      │
│   │           │  Node 2   │           │           │                      │
│   │           │  100ms    │           │           │                      │
│   │           │           │◄─────────►│           │                      │
│   │           │           │  Node 3   │           │                      │
│   │           │           │  100ms    │           │                      │
│   │                                               │                      │
│   │◄──────────────────────────────────────────────►│                     │
│   │           TOTAL: 300ms (sequential!)          │                      │
│                                                                          │
│                                                                          │
│   With parallel writes:                                                  │
│   ═════════════════════                                                  │
│                                                                          │
│   0ms        100ms                                                       │
│   │           │                                                          │
│   ├───────────┤  Node 1 ─┐                                              │
│   │           │          │                                               │
│   ├───────────┤  Node 2 ─┼──► Wait for ALL (slowest wins)               │
│   │           │          │                                               │
│   ├───────────┤  Node 3 ─┘                                              │
│   │           │                                                          │
│   │◄─────────►│                                                          │
│   │  ~100ms   │  But if one node is slow (200ms), we wait 200ms!       │
│                                                                          │
│                                                                          │
│   Problem: Tail Latency                                                  │
│   ═════════════════════                                                  │
│                                                                          │
│   P50: 100ms  (all nodes responsive)                                    │
│   P99: 500ms  (one node slow)                                           │
│   P99.9: 2s   (network issue to one node)                               │
│                                                                          │
│   At 100K writes/sec, P99.9 = 100 requests/sec experiencing 2s delay!  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### P3: Storage Overhead (3x Replication)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM: 3x STORAGE OVERHEAD                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Cost Analysis at Exabyte Scale:                                        │
│   ═══════════════════════════════                                        │
│                                                                          │
│   User Data:           10 EB (Exabytes)                                 │
│   With 3x Replication: 30 EB                                            │
│                                                                          │
│   Storage Cost:        $0.02/GB/month                                   │
│                                                                          │
│   Monthly Cost:                                                          │
│   • User data only:    10 EB × $0.02 = $200 Million/month              │
│   • With replication:  30 EB × $0.02 = $600 Million/month              │
│   • Overhead cost:     $400 Million/month                               │
│                                                                          │
│                                                                          │
│   Comparison: Replication vs Erasure Coding                             │
│   ═══════════════════════════════════════                               │
│                                                                          │
│   ┌───────────────────┬─────────────┬────────────────┬─────────────┐    │
│   │ Scheme            │ Overhead    │ Fault Tolerance │ Cost/EB/mo │    │
│   ├───────────────────┼─────────────┼────────────────┼─────────────┤    │
│   │ 3x Replication    │ 3.0x (200%) │ 2 failures     │ $60M       │    │
│   │ Reed-Solomon 6+3  │ 1.5x (50%)  │ 3 failures     │ $30M       │    │
│   │ Reed-Solomon 12+4 │ 1.33x (33%) │ 4 failures     │ $26.6M     │    │
│   └───────────────────┴─────────────┴────────────────┴─────────────┘    │
│                                                                          │
│   Potential savings: $33.4M per EB per month!                           │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### P4: Large Object Handling

```
┌─────────────────────────────────────────────────────────────────────────┐
│                  PROBLEM: LARGE OBJECT HANDLING                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Scenario: Upload 5TB video file                                        │
│   ═══════════════════════════════                                        │
│                                                                          │
│   Current Approach Problems:                                             │
│                                                                          │
│   1. MEMORY: Must buffer entire object                                   │
│      ┌──────────────────────────────────────────────────────────┐       │
│      │  API Server Memory: 32GB                                  │       │
│      │  Object Size: 5TB                                         │       │
│      │  Result: 💥 OUT OF MEMORY                                 │       │
│      └──────────────────────────────────────────────────────────┘       │
│                                                                          │
│   2. TIMEOUT: Upload takes too long                                      │
│      ┌──────────────────────────────────────────────────────────┐       │
│      │  Upload Speed: 100 MB/s                                   │       │
│      │  Time for 5TB: 5,000,000 MB ÷ 100 MB/s = 50,000 seconds │       │
│      │              = 13.8 hours                                 │       │
│      │  HTTP Timeout: 30 seconds                                 │       │
│      │  Result: 💥 TIMEOUT                                       │       │
│      └──────────────────────────────────────────────────────────┘       │
│                                                                          │
│   3. NETWORK FAILURE: Must restart from beginning                        │
│      ┌──────────────────────────────────────────────────────────┐       │
│      │  Uploaded: 4.5TB (after 12 hours)                         │       │
│      │  Network glitch at 90%                                    │       │
│      │  Result: Start over from 0%                               │       │
│      │  Wasted: 12 hours of upload time                          │       │
│      └──────────────────────────────────────────────────────────┘       │
│                                                                          │
│   4. COMPLETE MULTIPART: Concatenation blocks                            │
│      ┌──────────────────────────────────────────────────────────┐       │
│      │  Parts: 50,000 × 100MB = 5TB                              │       │
│      │  Concatenation time: ~30 minutes                          │       │
│      │  Client waiting: 💥 TIMEOUT                               │       │
│      └──────────────────────────────────────────────────────────┘       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### P5: No Caching

```
┌─────────────────────────────────────────────────────────────────────────┐
│                       PROBLEM: NO CACHING                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Current: Every read goes to storage                                    │
│   ═════════════════════════════════════                                  │
│                                                                          │
│   Client ──► API Server ──► Storage Node ──► Disk                       │
│                                                                          │
│   Latency: 50-100ms per read                                            │
│                                                                          │
│                                                                          │
│   Hot Object Scenario:                                                   │
│   ═══════════════════                                                    │
│                                                                          │
│   Popular image accessed 100,000 times/sec                              │
│                                                                          │
│   ┌──────────────────────────────────────────────────────────────┐      │
│   │  100,000 requests × 50ms = 5,000,000 ms of disk I/O          │      │
│   │                                                               │      │
│   │  Disk throughput: 200 MB/s                                    │      │
│   │  Object size: 100KB                                           │      │
│   │  Max reads/sec: 200,000 KB/s ÷ 100 KB = 2,000 reads/sec      │      │
│   │                                                               │      │
│   │  Required: 100,000 reads/sec                                  │      │
│   │  Available: 2,000 reads/sec                                   │      │
│   │  Gap: 50x                                                     │      │
│   │                                                               │      │
│   │  Result: 💥 DISK SATURATION                                   │      │
│   └──────────────────────────────────────────────────────────────┘      │
│                                                                          │
│   Geographic Latency:                                                    │
│   ═══════════════════                                                    │
│                                                                          │
│   User in Tokyo, Storage in Virginia:                                    │
│   • Network latency: 150ms RTT                                          │
│   • Every request: 150ms minimum                                         │
│   • No caching = No way to reduce this                                   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### P6: LIST Performance Degradation

```
┌─────────────────────────────────────────────────────────────────────────┐
│                 PROBLEM: LIST OPERATION PERFORMANCE                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Bucket with 1 Billion Objects:                                         │
│   ═══════════════════════════════                                        │
│                                                                          │
│   SELECT * FROM objects                                                  │
│   WHERE bucket_name = 'my-bucket'                                        │
│   AND object_key LIKE 'logs/2024/%'                                     │
│   ORDER BY object_key                                                    │
│   LIMIT 1000;                                                            │
│                                                                          │
│   Index Structure:                                                       │
│   ═══════════════                                                        │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │  B-Tree Index on (bucket_name, object_key)                      │    │
│   │                                                                  │    │
│   │  Depth: log₂(1B) ≈ 30 levels                                    │    │
│   │  Each level: 1 disk seek                                        │    │
│   │  Seek time: 10ms                                                 │    │
│   │                                                                  │    │
│   │  Best case: 30 × 10ms = 300ms just for index traversal         │    │
│   │  Plus: Scanning matching rows                                    │    │
│   │  Plus: Sorting (if not indexed properly)                        │    │
│   │  Plus: Network transfer                                          │    │
│   │                                                                  │    │
│   │  Result: 1-5 seconds for LIST operations!                       │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Comparison:                                                            │
│   ═══════════                                                            │
│                                                                          │
│   │ Objects in Bucket │ LIST Latency │ User Experience       │          │
│   │─────────────────────────────────────────────────────────│          │
│   │ 1,000             │ 10ms         │ Instant               │          │
│   │ 100,000           │ 100ms        │ Acceptable            │          │
│   │ 10,000,000        │ 1s           │ Slow                  │          │
│   │ 1,000,000,000     │ 5-10s        │ Unacceptable 💥       │          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### P7: No Data Locality

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM: NO DATA LOCALITY                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Current: All data in one region                                        │
│   ═════════════════════════════════                                      │
│                                                                          │
│                       US-EAST-1                                          │
│                    ┌────────────┐                                        │
│                    │  Storage   │                                        │
│                    │   Nodes    │                                        │
│                    └────────────┘                                        │
│                          ▲                                               │
│                          │                                               │
│       ┌──────────────────┼──────────────────┐                           │
│       │                  │                  │                            │
│       │    150ms         │    5ms           │    200ms                   │
│       │                  │                  │                            │
│   ┌───────┐          ┌───────┐          ┌───────┐                       │
│   │ Tokyo │          │ NYC   │          │Sydney │                       │
│   │ User  │          │ User  │          │ User  │                       │
│   └───────┘          └───────┘          └───────┘                       │
│                                                                          │
│                                                                          │
│   Impact:                                                                │
│   ═══════                                                                │
│                                                                          │
│   • Tokyo users: 300ms RTT + storage latency = 350ms reads              │
│   • Sydney users: 400ms RTT + storage latency = 450ms reads             │
│   • Cross-region bandwidth costs: $0.02/GB egress                       │
│                                                                          │
│   For 1PB/month egress to other regions:                                │
│   Cost = 1,000,000 GB × $0.02 = $20,000/month in bandwidth alone       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### P8: Garbage Collection / Storage Leaks

```
┌─────────────────────────────────────────────────────────────────────────┐
│                  PROBLEM: STORAGE LEAKS                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Orphaned Data Scenarios:                                               │
│   ════════════════════════                                               │
│                                                                          │
│   1. Failed Multipart Upload:                                            │
│      ┌──────────────────────────────────────────────────────────┐       │
│      │  • Parts uploaded: 50 parts × 100MB = 5GB                 │       │
│      │  • Client crashes before Complete                         │       │
│      │  • Parts remain on storage nodes                          │       │
│      │  • Metadata references exist                               │       │
│      │  • Never cleaned up = 5GB leaked                          │       │
│      └──────────────────────────────────────────────────────────┘       │
│                                                                          │
│   2. Delete Object (Metadata only):                                      │
│      ┌──────────────────────────────────────────────────────────┐       │
│      │  • DELETE request processed                               │       │
│      │  • Metadata deleted successfully                          │       │
│      │  • Storage node delete fails (network issue)              │       │
│      │  • Retry queue full/lost                                  │       │
│      │  • Data remains on storage = leaked                       │       │
│      └──────────────────────────────────────────────────────────┘       │
│                                                                          │
│   3. Failed Replication:                                                 │
│      ┌──────────────────────────────────────────────────────────┐       │
│      │  • Object written to Node 1 ✓                             │       │
│      │  • Object written to Node 2 ✓                             │       │
│      │  • Object written to Node 3 ✗ (timeout)                   │       │
│      │  • Transaction rolled back                                 │       │
│      │  • Nodes 1 & 2 not cleaned up = 2 copies leaked          │       │
│      └──────────────────────────────────────────────────────────┘       │
│                                                                          │
│   Accumulated Waste (Estimated):                                         │
│   ══════════════════════════════                                         │
│                                                                          │
│   • 0.1% of uploads fail partially                                       │
│   • 10B uploads/day × 0.1% = 10M failed/day                             │
│   • Average waste: 50MB per failure                                      │
│   • Daily waste: 500TB                                                   │
│   • Monthly waste: 15PB of orphaned data!                               │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### P9: Hot Partition Problem

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    PROBLEM: HOT PARTITION                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Scenario: All objects under same prefix                                │
│   ═══════════════════════════════════════                                │
│                                                                          │
│   Bucket: logs-bucket                                                    │
│   Prefix: 2024/03/15/                                                   │
│                                                                          │
│   All 1M log ingestion jobs write to:                                   │
│   logs-bucket/2024/03/15/server-001.log                                 │
│   logs-bucket/2024/03/15/server-002.log                                 │
│   logs-bucket/2024/03/15/server-003.log                                 │
│   ... (all with same prefix)                                            │
│                                                                          │
│                                                                          │
│   Partition Distribution:                                                │
│   ═══════════════════════                                                │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                     HASH("2024/03/15/")                          │   │
│   │                            │                                      │   │
│   │                            ▼                                      │   │
│   │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │   │
│   │  │ Node A   │  │ Node B   │  │ Node C   │  │ Node D   │        │   │
│   │  │          │  │ ████████ │  │          │  │          │        │   │
│   │  │  1%      │  │ 97% !!!  │  │  1%      │  │  1%      │        │   │
│   │  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │   │
│   │                     ▲                                            │   │
│   │                     │                                            │   │
│   │                HOT PARTITION!                                    │   │
│   │                • CPU: 100%                                       │   │
│   │                • Disk: Saturated                                 │   │
│   │                • Network: Maxed out                              │   │
│   │                • Request queue: Overflowing                      │   │
│   │                                                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Result: Requests to this prefix experience 10x latency!               │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### P10: Consistency Issues

```
┌─────────────────────────────────────────────────────────────────────────┐
│                   PROBLEM: CONSISTENCY ISSUES                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Race Condition: Concurrent Updates                                     │
│   ══════════════════════════════════                                     │
│                                                                          │
│   Time    Client A              Client B              Storage            │
│   ─────────────────────────────────────────────────────────────         │
│   T1      PUT config.json       -                     v1                 │
│           (value: "A")                                                   │
│   T2      -                     PUT config.json       ?                  │
│                                 (value: "B")                             │
│   T3      -                     GET config.json       Returns "A" !!    │
│           (expected "B")                                                 │
│                                                                          │
│                                                                          │
│   Problem: Read-after-write inconsistency                               │
│   ═══════════════════════════════════════                               │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │  With MySQL replication:                                        │    │
│   │                                                                  │    │
│   │  Primary ────► Replica 1 (lag: 100ms)                           │    │
│   │          ────► Replica 2 (lag: 50ms)                            │    │
│   │                                                                  │    │
│   │  Write goes to Primary                                          │    │
│   │  Read goes to Replica                                           │    │
│   │  If read arrives before replication: STALE DATA                 │    │
│   │                                                                  │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   LIST After PUT:                                                        │
│   ═══════════════                                                        │
│                                                                          │
│   T1: PUT object → Success                                              │
│   T2: LIST bucket → Object NOT in list!  (Index not yet updated)        │
│                                                                          │
│   This breaks applications that:                                         │
│   • Check if file exists before reading                                 │
│   • List files to process newly uploaded batch                          │
│   • Verify upload by listing                                            │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Why We Need to Improve

### Summary of Critical Issues

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    NAIVE APPROACH LIMITATIONS                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   DURABILITY                     SCALE                                   │
│   ══════════                     ═════                                   │
│   Target: 11 9s                  Target: 100 trillion objects           │
│   Current: ~4 9s (3x rep)        Current: ~100 million (single DB)      │
│   Gap: 7 orders of magnitude     Gap: 1 million x                       │
│                                                                          │
│   LATENCY                        COST                                    │
│   ═══════                        ════                                    │
│   Target: 50ms P50               Target: $0.023/GB/month                │
│   Current: 200ms+ P50            Current: $0.06/GB (3x overhead)        │
│   Gap: 4x slower                 Gap: 2.6x more expensive               │
│                                                                          │
│   AVAILABILITY                   THROUGHPUT                              │
│   ════════════                   ══════════                              │
│   Target: 99.99%                 Target: 100K writes/sec                │
│   Current: 99.9% (single DB)     Current: 10K (single DB bottleneck)    │
│   Gap: 10x more downtime         Gap: 10x lower throughput              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Deep Dives Needed

| Deep Dive | Problem Addressed | Key Technique |
|-----------|-------------------|---------------|
| [Data Partitioning](./04-deep-dives.md#1-data-partitioning) | P1, P9 | Consistent hashing |
| [Durability & Erasure Coding](./04-deep-dives.md#2-durability) | P2, P3 | Reed-Solomon coding |
| [Metadata at Scale](./04-deep-dives.md#3-metadata) | P1, P6, P10 | Distributed KV store |
| [Large Object Handling](./04-deep-dives.md#4-large-objects) | P4 | Streaming, chunking |
| [Caching Strategy](./04-deep-dives.md#5-caching) | P5, P7 | Multi-tier caching |
| [Consistency Model](./04-deep-dives.md#6-consistency) | P10 | Strong consistency |
| [Garbage Collection](./04-deep-dives.md#7-garbage-collection) | P8 | Background GC |

---

### Roadmap to Production-Ready System

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     IMPROVEMENT ROADMAP                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   V1 (Naive)           V2 (Optimized)           V3 (Production)         │
│   ══════════           ══════════════           ════════════════         │
│                                                                          │
│   ┌─────────┐          ┌─────────┐              ┌─────────┐             │
│   │ Single  │    ►     │Sharded  │     ►        │ Global  │             │
│   │ MySQL   │          │ KV Store│              │ Distrib │             │
│   └─────────┘          └─────────┘              └─────────┘             │
│                                                                          │
│   ┌─────────┐          ┌─────────┐              ┌─────────┐             │
│   │ 3x Rep  │    ►     │ Erasure │     ►        │ Tiered  │             │
│   │         │          │ Coding  │              │ Storage │             │
│   └─────────┘          └─────────┘              └─────────┘             │
│                                                                          │
│   ┌─────────┐          ┌─────────┐              ┌─────────┐             │
│   │ No      │    ►     │ Local   │     ►        │ Multi-  │             │
│   │ Cache   │          │ Cache   │              │ tier CDN│             │
│   └─────────┘          └─────────┘              └─────────┘             │
│                                                                          │
│   ┌─────────┐          ┌─────────┐              ┌─────────┐             │
│   │ Single  │    ►     │ Multi-  │     ►        │ Global  │             │
│   │ Region  │          │ Region  │              │ Active  │             │
│   └─────────┘          └─────────┘              └─────────┘             │
│                                                                          │
│                                                                          │
│   Metrics Improvement:                                                   │
│   ════════════════════                                                   │
│                                                                          │
│   │ Metric        │ V1        │ V2         │ V3           │             │
│   │───────────────────────────────────────────────────────│             │
│   │ Durability    │ 99.99%    │ 99.9999%   │ 99.999999999%│             │
│   │ Availability  │ 99.9%     │ 99.95%     │ 99.99%       │             │
│   │ Read Latency  │ 200ms     │ 50ms       │ 20ms         │             │
│   │ Write Latency │ 300ms     │ 100ms      │ 50ms         │             │
│   │ Storage Cost  │ 3x        │ 1.33x      │ 1.33x        │             │
│   │ Scale         │ 100M obj  │ 10B obj    │ 100T obj     │             │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

*[← Previous: API Design](./02-api-design.md) | [Next: Deep Dives →](./04-deep-dives.md)*












