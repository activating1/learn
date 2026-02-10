# 🔬 Deep Dive #3: Metadata at Scale

*[← Previous: Durability & Replication](./04b-deep-dive-durability.md) | [Next: Large Object Handling →](./04d-deep-dive-large-objects.md)*

---

## 📑 Table of Contents

1. [Problem Statement](#-problem-statement)
2. [Naive Approach: Single Database](#-naive-approach-single-database)
3. [Optimized Solution: Distributed KV Store](#-optimized-solution-distributed-kv-store)
4. [Metadata Sharding Strategy](#-metadata-sharding-strategy)
5. [Efficient LIST Operations](#-efficient-list-operations)
6. [Implementation Details](#-implementation-details)
7. [Performance Analysis](#-performance-analysis)
8. [Architecture Improvement](#-architecture-improvement)

---

## 🎯 Problem Statement

### The Challenge

How do we store and query metadata for **100 trillion objects** with:

1. **Low latency lookups** - O(1) key access in < 10ms
2. **Efficient prefix queries** - LIST operations in < 100ms
3. **Strong consistency** - Read-after-write guarantee
4. **High availability** - 99.99% uptime
5. **Horizontal scalability** - Add capacity as data grows

### Metadata Scale

| Metric | Value | Storage |
|--------|-------|---------|
| Total objects | 100 trillion | - |
| Metadata per object | 1 KB | 100 PB |
| Index entries | 3 per object | 300 trillion |
| Operations/sec | 10 million | - |
| New objects/day | 10 billion | 10 TB/day |

---

## ❌ Naive Approach: Single Database

### The Problem

```
┌─────────────────────────────────────────────────────────────────────────┐
│                   SINGLE DATABASE LIMITATIONS                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌─────────────┐         ┌─────────────────────────────────┐           │
│   │ All API     │────────►│         MySQL / PostgreSQL       │           │
│   │ Servers     │         │                                  │           │
│   └─────────────┘         │  • objects table: 100T rows     │           │
│                           │  • Size: 100 PB                  │           │
│                           │  • Connections: Maxed out        │           │
│                           └─────────────────────────────────┘           │
│                                         │                                │
│                                         │                                │
│   PROBLEMS:                             │                                │
│   ═════════                             ▼                                │
│                                                                          │
│   1. STORAGE LIMIT                                                       │
│      Max practical size: 10-50 TB                                       │
│      Required: 100 PB                                                    │
│      Gap: 2000x                                                         │
│                                                                          │
│   2. WRITE THROUGHPUT                                                    │
│      MySQL max writes: 50K/sec                                          │
│      Required: 500K/sec                                                  │
│      Gap: 10x                                                           │
│                                                                          │
│   3. READ THROUGHPUT                                                     │
│      MySQL max reads: 100K/sec                                          │
│      Required: 10M/sec                                                   │
│      Gap: 100x                                                          │
│                                                                          │
│   4. CONNECTION LIMIT                                                    │
│      Max connections: ~10,000                                           │
│      API servers × threads: 100,000+                                    │
│      Gap: 10x                                                           │
│                                                                          │
│   5. SINGLE POINT OF FAILURE                                            │
│      Primary fails → Total outage                                       │
│      Replication lag → Stale reads                                      │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Why Traditional Sharding Falls Short

```sql
-- Attempt: Shard by bucket
-- Problem: Single hot bucket with billions of objects

SELECT * FROM objects_shard_42  -- Contains popular bucket
WHERE bucket_name = 'viral-images'
AND object_key LIKE 'trending/%'
LIMIT 1000;

-- This shard is overloaded while others are idle!
```

---

## ✅ Optimized Solution: Distributed KV Store

### Architecture: DynamoDB-Style Distributed Store

```
┌─────────────────────────────────────────────────────────────────────────┐
│                DISTRIBUTED METADATA STORE                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│                         ┌─────────────────┐                             │
│                         │  Metadata API   │                             │
│                         │   (Stateless)   │                             │
│                         └────────┬────────┘                             │
│                                  │                                       │
│                    ┌─────────────┼─────────────┐                        │
│                    ▼             ▼             ▼                        │
│              ┌──────────┐ ┌──────────┐ ┌──────────┐                     │
│              │  Router  │ │  Router  │ │  Router  │                     │
│              └────┬─────┘ └────┬─────┘ └────┬─────┘                     │
│                   │            │            │                            │
│      ┌────────────┴────────────┴────────────┴────────────┐              │
│      │                 PARTITION MAP                      │              │
│      │  ┌─────────────────────────────────────────────┐  │              │
│      │  │ Partition 0-1000    → Shard A (3 replicas)  │  │              │
│      │  │ Partition 1001-2000 → Shard B (3 replicas)  │  │              │
│      │  │ Partition 2001-3000 → Shard C (3 replicas)  │  │              │
│      │  │ ...                                          │  │              │
│      │  │ Partition 9001-10000→ Shard J (3 replicas)  │  │              │
│      │  └─────────────────────────────────────────────┘  │              │
│      └───────────────────────────────────────────────────┘              │
│                                  │                                       │
│    ┌─────────────────────────────┼─────────────────────────┐            │
│    ▼                             ▼                         ▼            │
│ ┌────────────────┐        ┌────────────────┐        ┌────────────────┐  │
│ │    Shard A     │        │    Shard B     │        │    Shard C     │  │
│ │ ┌────────────┐ │        │ ┌────────────┐ │        │ ┌────────────┐ │  │
│ │ │  Leader    │ │        │ │  Leader    │ │        │ │  Leader    │ │  │
│ │ └────────────┘ │        │ └────────────┘ │        │ └────────────┘ │  │
│ │ ┌────────────┐ │        │ ┌────────────┐ │        │ ┌────────────┐ │  │
│ │ │ Follower 1 │ │        │ │ Follower 1 │ │        │ │ Follower 1 │ │  │
│ │ └────────────┘ │        │ └────────────┘ │        │ └────────────┘ │  │
│ │ ┌────────────┐ │        │ ┌────────────┐ │        │ ┌────────────┐ │  │
│ │ │ Follower 2 │ │        │ │ Follower 2 │ │        │ │ Follower 2 │ │  │
│ │ └────────────┘ │        │ └────────────┘ │        │ └────────────┘ │  │
│ └────────────────┘        └────────────────┘        └────────────────┘  │
│                                                                          │
│   Storage Engine: LSM Tree (LevelDB/RocksDB)                            │
│   Replication: Paxos/Raft for leader election                           │
│   Consistency: Strong (quorum reads/writes)                             │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Key Design Principles

| Principle | Implementation | Benefit |
|-----------|----------------|---------|
| **Partition by key hash** | SHA-256(bucket+key) % partitions | Even distribution |
| **Replicate partitions** | 3 replicas per partition | Durability, availability |
| **LSM-tree storage** | RocksDB for each shard | Fast writes, good compression |
| **Paxos/Raft consensus** | Leader-based replication | Strong consistency |
| **Separate hot/cold** | In-memory caching layer | Low latency for hot keys |

---

## 🔑 Metadata Sharding Strategy

### Partition Key Design

The partition key determines which shard stores the metadata:

```python
def get_partition_key(bucket: str, object_key: str) -> int:
    """
    Generate partition number for an object.
    
    Strategy: Hash full path for even distribution.
    Total partitions: 10,000 (allows fine-grained sharding)
    """
    full_key = f"{bucket}/{object_key}"
    hash_value = hashlib.sha256(full_key.encode()).digest()
    partition = int.from_bytes(hash_value[:4], 'big') % 10000
    return partition


def get_shard(partition: int, partition_map: Dict) -> ShardInfo:
    """
    Get shard responsible for partition.
    Partition map is cached and updated on topology changes.
    """
    return partition_map[partition]
```

### Worked Example: Partitioning in Action

Let's trace exactly how 5 objects from the same bucket get distributed across partitions:

```
┌─────────────────────────────────────────────────────────────────────────┐
│           WORKED EXAMPLE: PARTITION KEY CALCULATION                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Bucket: "my-photos"                                                    │
│   Objects: 5 image files                                                │
│   Total Partitions: 10,000                                              │
│   Shards: 100 (each shard handles 100 partitions)                       │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   Object 1: "my-photos/vacation/beach.jpg"                              │
│   ─────────────────────────────────────────                             │
│   full_key = "my-photos/vacation/beach.jpg"                             │
│   SHA256(full_key) = "a3f2b1c4d5e6..." (hex)                           │
│   First 4 bytes as int = 2,748,391,236                                  │
│   partition = 2,748,391,236 % 10,000 = 1,236                           │
│   shard = partition // 100 = Shard 12                                   │
│                                                                          │
│   Object 2: "my-photos/vacation/sunset.jpg"                             │
│   ─────────────────────────────────────────                             │
│   full_key = "my-photos/vacation/sunset.jpg"                            │
│   SHA256(full_key) = "7e8f9a0b1c2d..." (hex)                           │
│   First 4 bytes as int = 2,123,456,789                                  │
│   partition = 2,123,456,789 % 10,000 = 6,789                           │
│   shard = partition // 100 = Shard 67                                   │
│                                                                          │
│   Object 3: "my-photos/vacation/hotel.jpg"                              │
│   ─────────────────────────────────────────                             │
│   partition = 4,521  →  Shard 45                                        │
│                                                                          │
│   Object 4: "my-photos/family/birthday.jpg"                             │
│   ─────────────────────────────────────────                             │
│   partition = 892  →  Shard 8                                           │
│                                                                          │
│   Object 5: "my-photos/family/dinner.jpg"                               │
│   ─────────────────────────────────────────                             │
│   partition = 3,217  →  Shard 32                                        │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   RESULT: Even distribution!                                             │
│   ══════════════════════════                                             │
│                                                                          │
│   Objects from SAME folder ("vacation/") end up on DIFFERENT shards:   │
│   • beach.jpg   → Shard 12                                              │
│   • sunset.jpg  → Shard 67                                              │
│   • hotel.jpg   → Shard 45                                              │
│                                                                          │
│   This is BY DESIGN for the primary index!                              │
│   Prevents hot spots even if one folder has millions of objects.        │
│                                                                          │
│   ⚠️ PROBLEM: What about LIST prefix="vacation/"?                       │
│      We'd need to query ALL 100 shards! → See Dual Index below          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Sort Key for Efficient Queries

Within each partition, data is sorted by a compound key:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      SORT KEY STRUCTURE                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Sort Key Format:                                                       │
│   ════════════════                                                       │
│                                                                          │
│   {bucket_name}#{object_key}#{version_id}                               │
│                                                                          │
│   Examples:                                                              │
│   my-bucket#images/photo.jpg#v1                                         │
│   my-bucket#images/photo.jpg#v2                                         │
│   my-bucket#images/thumbnail.jpg#v1                                     │
│   my-bucket#videos/movie.mp4#v1                                         │
│                                                                          │
│                                                                          │
│   Enables Efficient Queries:                                             │
│   ══════════════════════════                                             │
│                                                                          │
│   1. Exact lookup: O(log n)                                             │
│      GET "my-bucket#images/photo.jpg#v1"                                │
│                                                                          │
│   2. Prefix scan: O(log n + k)                                          │
│      SCAN prefix="my-bucket#images/" limit=1000                         │
│      → Returns all objects under images/ prefix                         │
│                                                                          │
│   3. Version listing: O(log n + v)                                      │
│      SCAN prefix="my-bucket#images/photo.jpg#"                          │
│      → Returns all versions of photo.jpg                                │
│                                                                          │
│                                                                          │
│   LSM-Tree Structure:                                                    │
│   ═══════════════════                                                    │
│                                                                          │
│   Level 0 (MemTable):  [Recent writes, in memory]                       │
│        │                                                                 │
│        ▼ (Flush when full)                                              │
│   Level 1: [SSTable 1] [SSTable 2] [SSTable 3]                          │
│        │                                                                 │
│        ▼ (Compaction)                                                   │
│   Level 2: [SSTable 1] [SSTable 2] ... [SSTable N]                      │
│        │                                                                 │
│        ▼ (Compaction)                                                   │
│   Level 3: [Larger SSTables, sorted, indexed]                           │
│                                                                          │
│   Benefits:                                                              │
│   • Writes: O(1) to MemTable                                            │
│   • Reads: O(log n) with bloom filters                                  │
│   • Range scans: Sequential disk reads                                  │
│   • Compression: 5-10x for sorted data                                  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 📋 Efficient LIST Operations

### The Challenge

LIST operations must:
1. Support prefix filtering (`images/`, `logs/2024/`)
2. Return results in lexicographic order
3. Handle pagination (continuation tokens)
4. Work across shards (if prefix spans partitions)

### Solution: Prefix-Aware Partitioning

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    PREFIX-AWARE LISTING                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Problem: Keys with same prefix hash to different partitions           │
│   ═══════════════════════════════════════════════════════════           │
│                                                                          │
│   hash("bucket/images/a.jpg") = Partition 42                            │
│   hash("bucket/images/b.jpg") = Partition 1337                          │
│   hash("bucket/images/c.jpg") = Partition 7                             │
│                                                                          │
│   LIST prefix="images/" → Must query ALL partitions!                    │
│   This is O(P) where P = number of partitions = BAD!                    │
│                                                                          │
│                                                                          │
│   Solution: Secondary Index by Prefix                                    │
│   ════════════════════════════════════                                   │
│                                                                          │
│   Maintain a separate index partitioned by (bucket, prefix):            │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                     PREFIX INDEX                                 │   │
│   │                                                                  │   │
│   │  Partition Key: hash(bucket)                                     │   │
│   │  Sort Key: object_key                                            │   │
│   │                                                                  │   │
│   │  All objects in same bucket → Same partition                    │   │
│   │  Sorted by key → Prefix scan is sequential                      │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   Dual Index Strategy:                                                   │
│   ════════════════════                                                   │
│                                                                          │
│   INDEX 1: Object Store (partition by full key hash)                    │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ Partition: hash(bucket/key)                                      │   │
│   │ Value: Full object metadata (1KB)                                │   │
│   │ Use: GET, PUT, DELETE operations                                 │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   INDEX 2: Listing Index (partition by bucket hash)                     │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ Partition: hash(bucket)                                          │   │
│   │ Sort Key: object_key                                             │   │
│   │ Value: Minimal data (key, size, etag, modified)                  │   │
│   │ Use: LIST operations                                             │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   Hot Bucket Solution: Sub-Partition                                     │
│   ═══════════════════════════════════                                    │
│                                                                          │
│   Bucket with 100B objects → Single partition overwhelmed               │
│                                                                          │
│   Solution: Partition by bucket + key prefix                            │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ Partition: hash(bucket + key_prefix[:2])                         │   │
│   │                                                                  │   │
│   │ Example:                                                         │   │
│   │ • bucket/aa* → Partition X                                      │   │
│   │ • bucket/ab* → Partition Y                                      │   │
│   │ • bucket/ac* → Partition Z                                      │   │
│   │ ... 256 sub-partitions per bucket                               │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   LIST with prefix="images/" now queries ~256 partitions maximum        │
│   (vs 10,000 partitions without sub-partitioning)                       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 🔑 The Sort Key: The Core Concept That Makes Everything Work

Before diving into storage mechanics, let's **really understand the sort key** - it's the single most important concept.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                   WHAT IS A SORT KEY?                                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Think of a DICTIONARY or PHONE BOOK:                                  │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │                                                                │    │
│   │   Aaron      → Page 1                                          │    │
│   │   Adams      → Page 2                                          │    │
│   │   Anderson   → Page 5                                          │    │
│   │   ...                                                          │    │
│   │   Smith      → Page 892                                        │    │
│   │   Smithson   → Page 893                                        │    │
│   │   ...                                                          │    │
│   │   Zack       → Page 1247                                       │    │
│   │                                                                │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   The NAME is the SORT KEY. Because it's sorted:                        │
│   • You can JUMP to "S" section instantly (binary search)              │
│   • All "Smith*" names are NEXT TO EACH OTHER                          │
│   • You don't scan the whole book to find "Smithson"                   │
│                                                                          │
│   Same concept for S3 object keys!                                      │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         SORT KEY IN S3: THE OBJECT KEY IS THE SORT KEY                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   In our listing index:                                                  │
│   • PARTITION KEY = which shard (bucket hash)                           │
│   • SORT KEY = the object key string                                    │
│                                                                          │
│   The MAGIC: Data is stored in SORT KEY ORDER on disk!                  │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   EXAMPLE: Bucket "my-photos" has these files:                          │
│                                                                          │
│   User uploads in this order:          Stored in THIS order:            │
│   ─────────────────────────           ────────────────────              │
│   1. vacation/hotel.jpg                family/birthday.jpg     (f < p)  │
│   2. profile.jpg                       family/wedding.jpg      (f < p)  │
│   3. vacation/beach.jpg                profile.jpg             (p < v)  │
│   4. family/birthday.jpg               vacation/beach.jpg      (v...)   │
│   5. family/wedding.jpg                vacation/day1/a.jpg              │
│   6. vacation/day1/b.jpg               vacation/day1/b.jpg              │
│   7. vacation/day1/a.jpg               vacation/hotel.jpg               │
│                                                                          │
│   UPLOAD ORDER DOESN'T MATTER!                                          │
│   Data is ALWAYS sorted by key (lexicographic/alphabetical order)       │
│                                                                          │
│   String comparison: "f" < "p" < "v" (by ASCII/Unicode value)          │
│   So "family/*" comes before "profile*" comes before "vacation/*"       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         HOW SORTED STORAGE WORKS: THE ACTUAL DATA STRUCTURE              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   DATA STRUCTURE: Sorted String Table (SSTable) backed by B+ Tree       │
│                                                                          │
│   Think of it as a SORTED ARRAY with an INDEX:                          │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   CONCEPTUAL VIEW (Simplified):                                         │
│                                                                          │
│        Index                              Data (sorted by key)          │
│   ┌─────────────┐                    ┌─────────────────────────┐        │
│   │ "f" → pos 0 │ ─────────────────► │ 0: family/birthday.jpg  │        │
│   │ "p" → pos 2 │ ──────────┐        │ 1: family/wedding.jpg   │        │
│   │ "v" → pos 3 │ ────┐     │        │ 2: profile.jpg          │ ◄──────│
│   └─────────────┘     │     └──────► │ 3: vacation/beach.jpg   │ ◄──────│
│                       │              │ 4: vacation/day1/a.jpg  │        │
│                       │              │ 5: vacation/day1/b.jpg  │        │
│                       └────────────► │ 6: vacation/hotel.jpg   │        │
│                                      └─────────────────────────┘        │
│                                                                          │
│   The INDEX tells you: "Keys starting with 'v' begin at position 3"    │
│   Then you read SEQUENTIALLY from position 3                            │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   ACTUAL IMPLEMENTATION (B+ Tree / LSM Tree):                           │
│                                                                          │
│   Level 0 (Sparse Index - in memory):                                   │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │    "family/"         "profile"         "vacation/"              │   │
│   │        │                 │                  │                   │   │
│   │        ▼                 ▼                  ▼                   │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│            │                 │                  │                       │
│            ▼                 ▼                  ▼                       │
│   Level 1 (Leaf Nodes - on disk, SORTED):                              │
│   ┌──────────────┐   ┌──────────────┐   ┌──────────────────────────┐   │
│   │family/       │   │profile.jpg   │   │vacation/beach.jpg        │   │
│   │birthday.jpg  │   │ size: 500KB  │   │vacation/day1/a.jpg       │   │
│   │ size: 2MB    │   │ etag: "ghi"  │   │vacation/day1/b.jpg       │   │
│   │ etag: "abc"  │   │ mod: 170674..│   │vacation/hotel.jpg        │   │
│   │ mod: 170674..│   │              │   │ (all sorted!)            │   │
│   │              │   │              │   │                          │   │
│   │family/       │   │              │   │                          │   │
│   │wedding.jpg   │   │              │   │                          │   │
│   │ size: 3MB    │   │              │   │                          │   │
│   └──────────────┘   └──────────────┘   └──────────────────────────┘   │
│   ▲                                                                     │
│   └── Leaf nodes are stored SEQUENTIALLY on disk                       │
│       Reading "family/*" = sequential disk read (FAST!)                │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         THE SEEK OPERATION: Finding Your Starting Point                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   GOAL: Find all objects starting with "vacation/"                      │
│                                                                          │
│   OPERATION: Seek("vacation/")                                          │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   STEP-BY-STEP BINARY SEARCH:                                           │
│                                                                          │
│   Our sorted data (7 items):                                            │
│   ┌─────┬───────────────────────────────────────────────────────────┐   │
│   │ idx │ sort_key                                                  │   │
│   ├─────┼───────────────────────────────────────────────────────────┤   │
│   │  0  │ family/birthday.jpg                                       │   │
│   │  1  │ family/wedding.jpg                                        │   │
│   │  2  │ profile.jpg                                               │   │
│   │  3  │ vacation/beach.jpg       ◄── TARGET: first "vacation/*"  │   │
│   │  4  │ vacation/day1/a.jpg                                       │   │
│   │  5  │ vacation/day1/b.jpg                                       │   │
│   │  6  │ vacation/hotel.jpg                                        │   │
│   └─────┴───────────────────────────────────────────────────────────┘   │
│                                                                          │
│   BINARY SEARCH for "vacation/":                                        │
│   ─────────────────────────────                                         │
│                                                                          │
│   Round 1: Check middle (idx 3)                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  0    1    2    3    4    5    6                                │   │
│   │  ─    ─    ─    ▲    ─    ─    ─                                │   │
│   │                 │                                                │   │
│   │    Compare: "vacation/beach.jpg" vs "vacation/"                 │   │
│   │    Result: "vacation/beach.jpg" >= "vacation/" ✓                │   │
│   │    Action: Found a match! But is this the FIRST one?            │   │
│   │            Search left half to find earlier matches             │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Round 2: Check left half middle (idx 1)                               │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  0    1    2                                                    │   │
│   │  ─    ▲    ─                                                    │   │
│   │       │                                                         │   │
│   │    Compare: "family/wedding.jpg" vs "vacation/"                 │   │
│   │    Result: "family/wedding.jpg" < "vacation/"                   │   │
│   │    Action: Target is to the RIGHT                               │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Round 3: Check idx 2                                                  │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │       2                                                         │   │
│   │       ▲                                                         │   │
│   │       │                                                         │   │
│   │    Compare: "profile.jpg" vs "vacation/"                        │   │
│   │    Result: "profile.jpg" < "vacation/"                          │   │
│   │    Action: Target is to the RIGHT → idx 3 is the answer!        │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   RESULT: First "vacation/*" key is at index 3                          │
│   COMPARISONS: Only 3! (log₂(7) ≈ 3)                                   │
│                                                                          │
│   For 1 MILLION objects: log₂(1,000,000) ≈ 20 comparisons!             │
│   For 1 BILLION objects: log₂(1,000,000,000) ≈ 30 comparisons!         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         THE SCAN OPERATION: Reading Sequential Data                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   After Seek("vacation/"), we're at index 3.                            │
│   Now SCAN forward until keys no longer match prefix.                   │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   SCAN ALGORITHM:                                                        │
│                                                                          │
│   position = 3  (from seek)                                             │
│   results = []                                                           │
│   prefix = "vacation/"                                                   │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                                                                 │   │
│   │  while position < total_keys:                                   │   │
│   │      key = data[position]                                       │   │
│   │                                                                 │   │
│   │      if NOT key.startswith(prefix):                             │   │
│   │          break  # No more matches, stop scanning               │   │
│   │                                                                 │   │
│   │      results.append(key)                                        │   │
│   │      position += 1                                              │   │
│   │                                                                 │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   EXECUTION TRACE:                                                       │
│                                                                          │
│   ┌─────┬───────────────────────────┬──────────────────────────────┐    │
│   │ pos │ key                       │ action                       │    │
│   ├─────┼───────────────────────────┼──────────────────────────────┤    │
│   │  3  │ vacation/beach.jpg        │ starts with "vacation/" ✓   │    │
│   │     │                           │ → add to results             │    │
│   ├─────┼───────────────────────────┼──────────────────────────────┤    │
│   │  4  │ vacation/day1/a.jpg       │ starts with "vacation/" ✓   │    │
│   │     │                           │ → add to results             │    │
│   ├─────┼───────────────────────────┼──────────────────────────────┤    │
│   │  5  │ vacation/day1/b.jpg       │ starts with "vacation/" ✓   │    │
│   │     │                           │ → add to results             │    │
│   ├─────┼───────────────────────────┼──────────────────────────────┤    │
│   │  6  │ vacation/hotel.jpg        │ starts with "vacation/" ✓   │    │
│   │     │                           │ → add to results             │    │
│   ├─────┼───────────────────────────┼──────────────────────────────┤    │
│   │  7  │ (end of data)             │ STOP                         │    │
│   └─────┴───────────────────────────┴──────────────────────────────┘    │
│                                                                          │
│   RESULT: 4 keys found, read sequentially                               │
│                                                                          │
│   WHY SEQUENTIAL IS FAST:                                                │
│   ════════════════════════                                               │
│   • Data stored contiguously on disk                                    │
│   • One disk seek to position 3                                         │
│   • Then read bytes 3→4→5→6 without seeking                            │
│   • SSD sequential read: ~500 MB/s                                      │
│   • Reading 4 entries (~400 bytes): < 0.001ms                          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         COMPLETE EXAMPLE: User Browses "vacation/" Folder                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   USER: Clicks on "vacation/" folder in S3 Console                      │
│   API:  LIST bucket="my-photos" prefix="vacation/" delimiter="/"        │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   DISK STORAGE (sorted by sort_key):                                    │
│                                                                          │
│   Byte offset on disk:                                                   │
│   0         100       200       300       400       500       600       │
│   │─────────│─────────│─────────│─────────│─────────│─────────│         │
│   │ family/ │ family/ │ profile │vacation/│vacation/│vacation/│vacation/│
│   │birthday │ wedding │  .jpg   │beach.jpg│day1/a   │day1/b   │hotel.jpg│
│   │─────────│─────────│─────────│─────────│─────────│─────────│─────────│
│   ▲                             ▲                               ▲        │
│   │                             │                               │        │
│   start                     SEEK here                       STOP here   │
│                            (offset 300)                    (scan ends)  │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   STEP 1: SEEK("vacation/")                                             │
│   ─────────────────────────                                             │
│   • Binary search index to find "vacation/"                             │
│   • Result: data starts at byte offset 300                              │
│   • Disk operation: 1 seek (move disk head to position 300)             │
│   • Time: ~0.1ms (SSD)                                                  │
│                                                                          │
│   STEP 2: SCAN with delimiter="/"                                       │
│   ────────────────────────────────                                      │
│   • Read bytes sequentially from offset 300                             │
│   • For each key, check: is there a "/" AFTER "vacation/"?             │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │                                                                │    │
│   │ Key: "vacation/beach.jpg"                                      │    │
│   │      Remove prefix: "beach.jpg"                                │    │
│   │      Contains "/"? NO → It's a FILE                           │    │
│   │      Action: Add to Contents                                   │    │
│   │                                                                │    │
│   │ Key: "vacation/day1/a.jpg"                                     │    │
│   │      Remove prefix: "day1/a.jpg"                               │    │
│   │      Contains "/"? YES at position 4 → It's in a FOLDER       │    │
│   │      Extract folder: "day1/"                                   │    │
│   │      Action: Add "vacation/day1/" to CommonPrefixes            │    │
│   │              SKIP all remaining "vacation/day1/*" keys         │    │
│   │                                                                │    │
│   │ Key: "vacation/day1/b.jpg"                                     │    │
│   │      SKIP (already counted day1/ folder)                       │    │
│   │                                                                │    │
│   │ Key: "vacation/hotel.jpg"                                      │    │
│   │      Remove prefix: "hotel.jpg"                                │    │
│   │      Contains "/"? NO → It's a FILE                           │    │
│   │      Action: Add to Contents                                   │    │
│   │                                                                │    │
│   │ Next key: (end or doesn't start with "vacation/")              │    │
│   │      STOP scanning                                              │    │
│   │                                                                │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   STEP 3: RETURN RESULTS                                                │
│   ──────────────────────                                                │
│   {                                                                      │
│     "CommonPrefixes": [{"Prefix": "vacation/day1/"}],                   │
│     "Contents": [                                                        │
│       {"Key": "vacation/beach.jpg", "Size": 2621440},                   │
│       {"Key": "vacation/hotel.jpg", "Size": 2306867}                    │
│     ]                                                                    │
│   }                                                                      │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   PERFORMANCE SUMMARY:                                                   │
│   ════════════════════                                                   │
│   • Index lookup: O(log n) = 3 comparisons for 7 items                  │
│   • Disk seeks: 1                                                        │
│   • Bytes read: ~400 (4 entries × 100 bytes each)                       │
│   • Total time: ~1-2ms                                                  │
│                                                                          │
│   Even with 1 MILLION objects in bucket:                                │
│   • Index lookup: O(log n) = 20 comparisons                             │
│   • Still just 1 disk seek!                                             │
│   • Only read keys matching "vacation/*"                                │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         WHY SORT KEY IS MAGICAL: THE KEY INSIGHTS                        │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   INSIGHT 1: LEXICOGRAPHIC ORDERING GROUPS RELATED KEYS                 │
│   ══════════════════════════════════════════════════════                │
│                                                                          │
│   Because strings are sorted alphabetically:                             │
│                                                                          │
│   "vacation/a" < "vacation/b" < "vacation/z" < "vacation/zz"           │
│                                                                          │
│   ALL keys with same prefix are CONTIGUOUS on disk!                     │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ ...                                                             │   │
│   │ vacation/aardvark.jpg                                           │   │
│   │ vacation/apple.jpg         ─┐                                   │   │
│   │ vacation/banana.jpg         │                                   │   │
│   │ vacation/beach.jpg          │ All "vacation/*" keys             │   │
│   │ vacation/cat.jpg            │ are stored TOGETHER               │   │
│   │ vacation/day1/morning.jpg   │ on disk!                          │   │
│   │ vacation/day1/night.jpg     │                                   │   │
│   │ vacation/zebra.jpg         ─┘                                   │   │
│   │ work/document.pdf                                               │   │
│   │ ...                                                             │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   INSIGHT 2: BINARY SEARCH = O(log n) SEEK                              │
│   ══════════════════════════════════════════                            │
│                                                                          │
│   Objects in bucket │ Comparisons to find any prefix                    │
│   ──────────────────│────────────────────────────────                   │
│   100               │ 7                                                 │
│   1,000             │ 10                                                │
│   1,000,000         │ 20                                                │
│   1,000,000,000     │ 30                                                │
│                                                                          │
│   A billion objects? Still just 30 comparisons to start!               │
│                                                                          │
│                                                                          │
│   INSIGHT 3: SEQUENTIAL SCAN = FAST DISK I/O                            │
│   ═══════════════════════════════════════════                           │
│                                                                          │
│   After finding start position, reading next keys is FAST:              │
│                                                                          │
│   Random disk read:    0.1ms per read (seek + read)                     │
│   Sequential read:     0.00001ms per read (just read, no seek)          │
│                                                                          │
│   That's 10,000x faster for sequential reads!                           │
│                                                                          │
│                                                                          │
│   INSIGHT 4: PREFIX SCAN = AUTOMATIC "FOLDER" GROUPING                  │
│   ════════════════════════════════════════════════════                  │
│                                                                          │
│   Because "vacation/day1/a" and "vacation/day1/b" are adjacent:         │
│   • Finding "vacation/day1/" folder = read 1 key, skip the rest        │
│   • Don't need separate "folder" storage                                │
│   • Folders are VIRTUAL - just common prefixes                          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         SORT KEY vs PRIMARY KEY: Why We Need Both                        │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   QUESTION: Why not just use sort key for everything?                   │
│                                                                          │
│   ANSWER: Different operations need different orderings!                │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   OPERATION: GET "my-photos/vacation/beach.jpg"                         │
│   ──────────────────────────────────────────────                        │
│   Need: Find this EXACT key quickly                                     │
│   Best: Hash the full key → O(1) lookup                                │
│   Storage: Primary Index (partitioned by hash)                          │
│                                                                          │
│   OPERATION: LIST prefix="vacation/"                                    │
│   ────────────────────────────────────                                  │
│   Need: Find ALL keys with prefix                                       │
│   Best: Keys sorted so "vacation/*" are together                        │
│   Storage: Listing Index (sorted by key string)                         │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   DUAL INDEX SUMMARY:                                                    │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                                                                 │   │
│   │   PRIMARY INDEX              LISTING INDEX                      │   │
│   │   ══════════════            ══════════════                      │   │
│   │                                                                 │   │
│   │   Partition by:             Partition by:                       │   │
│   │   hash(bucket/key)          hash(bucket)                        │   │
│   │                                                                 │   │
│   │   Good for:                 Good for:                           │   │
│   │   • GET (exact key)         • LIST (prefix scan)               │   │
│   │   • PUT                     • "Folder" browsing                 │   │
│   │   • DELETE                                                      │   │
│   │                                                                 │   │
│   │   Sort key:                 Sort key:                           │   │
│   │   N/A (hash lookup)         object_key (sorted!)               │   │
│   │                                                                 │   │
│   │   Lookup: O(1)              Lookup: O(log n) + O(results)      │   │
│   │                                                                 │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   TRADE-OFF:                                                             │
│   • Extra storage: ~10% overhead for listing index                      │
│   • Extra write: 2 writes instead of 1                                  │
│   • Benefit: 100x faster LIST operations!                              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Deep Dive: Listing Index Storage & Query Mechanics

Let's understand exactly how the listing index stores data and enables efficient "folder browsing":

```
┌─────────────────────────────────────────────────────────────────────────┐
│         LISTING INDEX: PHYSICAL STORAGE LAYOUT (LSM-Tree)               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   IMPORTANT: S3 has NO real folders! Just keys with "/" in them.        │
│   "Folders" are virtual - created by finding common prefixes.           │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   BUCKET: "my-photos" with these objects:                               │
│                                                                          │
│   vacation/beach.jpg                                                     │
│   vacation/hotel.jpg                                                     │
│   vacation/day1/breakfast.jpg                                            │
│   vacation/day1/lunch.jpg                                                │
│   vacation/day2/dinner.jpg                                               │
│   family/birthday.jpg                                                    │
│   family/wedding/ceremony.jpg                                            │
│   profile.jpg                                                            │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   HOW DATA IS STORED IN LISTING SHARD:                                  │
│   ════════════════════════════════════                                   │
│                                                                          │
│   The listing index uses RocksDB (LSM-Tree). Data is stored as          │
│   sorted key-value pairs. The SORT KEY determines physical order!       │
│                                                                          │
│   Physical Storage (sorted by sort_key lexicographically):              │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ PARTITION: "my-photos#42"                                      │    │
│   │                                                                │    │
│   │ Row 0: sort_key="family/birthday.jpg"                          │    │
│   │        value={size:2MB, etag:"abc", modified:1706745600}       │    │
│   │                                                                │    │
│   │ Row 1: sort_key="family/wedding/ceremony.jpg"                  │    │
│   │        value={size:3MB, etag:"def", modified:1706745700}       │    │
│   │                                                                │    │
│   │ Row 2: sort_key="profile.jpg"                                  │    │
│   │        value={size:500KB, etag:"ghi", modified:1706745800}     │    │
│   │                                                                │    │
│   │ Row 3: sort_key="vacation/beach.jpg"                           │    │
│   │        value={size:2.5MB, etag:"jkl", modified:1706745900}     │    │
│   │                                                                │    │
│   │ Row 4: sort_key="vacation/day1/breakfast.jpg"                  │    │
│   │        value={size:1.8MB, etag:"mno", modified:1706746000}     │    │
│   │                                                                │    │
│   │ Row 5: sort_key="vacation/day1/lunch.jpg"                      │    │
│   │        value={size:2.1MB, etag:"pqr", modified:1706746100}     │    │
│   │                                                                │    │
│   │ Row 6: sort_key="vacation/day2/dinner.jpg"                     │    │
│   │        value={size:1.9MB, etag:"stu", modified:1706746200}     │    │
│   │                                                                │    │
│   │ Row 7: sort_key="vacation/hotel.jpg"                           │    │
│   │        value={size:2.2MB, etag:"vwx", modified:1706746300}     │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   KEY INSIGHT: Data is PHYSICALLY sorted by key string!                 │
│   "family/" comes before "profile" comes before "vacation/"             │
│   This enables O(log n) seek + sequential scan!                         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         QUERY 1: LIST ROOT OF BUCKET (show "folders")                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   USER ACTION: Open bucket "my-photos" in console (like S3 console)     │
│   EXPECTED: See "folders" family/, vacation/ and file profile.jpg       │
│                                                                          │
│   API CALL: LIST bucket="my-photos" prefix="" delimiter="/"             │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   STEP 1: Seek to start of partition                                    │
│   ─────────────────────────────────                                     │
│   RocksDB operation: Seek(partition="my-photos#42", sort_key="")        │
│   Position: Row 0 (first row in sorted order)                           │
│                                                                          │
│   STEP 2: Scan and group by delimiter "/"                               │
│   ──────────────────────────────────────                                │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ SCAN ITERATION:                                                │    │
│   │                                                                │    │
│   │ Row 0: "family/birthday.jpg"                                   │    │
│   │        └── Has "/" → Extract prefix "family/"                  │    │
│   │        └── Add "family/" to CommonPrefixes (it's a "folder")  │    │
│   │        └── SKIP all keys starting with "family/"               │    │
│   │                                                                │    │
│   │ Row 1: "family/wedding/ceremony.jpg"                           │    │
│   │        └── Starts with "family/" → SKIP (already counted)     │    │
│   │                                                                │    │
│   │ Row 2: "profile.jpg"                                           │    │
│   │        └── No "/" before end → It's a FILE, add to Contents   │    │
│   │                                                                │    │
│   │ Row 3: "vacation/beach.jpg"                                    │    │
│   │        └── Has "/" → Extract prefix "vacation/"                │    │
│   │        └── Add "vacation/" to CommonPrefixes                   │    │
│   │        └── SKIP all keys starting with "vacation/"             │    │
│   │                                                                │    │
│   │ Row 4-7: Start with "vacation/" → SKIP                         │    │
│   │                                                                │    │
│   │ End of partition reached.                                       │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   RESULT:                                                                │
│   {                                                                      │
│     "CommonPrefixes": [                                                 │
│       {"Prefix": "family/"},      ← Shown as 📁 folder                  │
│       {"Prefix": "vacation/"}     ← Shown as 📁 folder                  │
│     ],                                                                   │
│     "Contents": [                                                        │
│       {"Key": "profile.jpg", "Size": 512000, ...}  ← Shown as 📄 file  │
│     ]                                                                    │
│   }                                                                      │
│                                                                          │
│   UI DISPLAY:                                                            │
│   ┌────────────────────────────┐                                        │
│   │ 📁 my-photos/              │                                        │
│   │ ├── 📁 family/             │                                        │
│   │ ├── 📁 vacation/           │                                        │
│   │ └── 📄 profile.jpg         │                                        │
│   └────────────────────────────┘                                        │
│                                                                          │
│   EFFICIENCY: Only needed to READ 8 rows, not scan entire bucket!       │
│   Even with 1 million objects, we read minimal rows.                    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         QUERY 2: CLICK INTO "vacation/" FOLDER                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   USER ACTION: Click on "vacation/" folder                              │
│   EXPECTED: See day1/, day2/ subfolders and beach.jpg, hotel.jpg files │
│                                                                          │
│   API CALL: LIST bucket="my-photos" prefix="vacation/" delimiter="/"   │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   STEP 1: Binary search to find start position                         │
│   ─────────────────────────────────────────────                         │
│                                                                          │
│   RocksDB: Seek(partition="my-photos#42", sort_key="vacation/")         │
│                                                                          │
│   Binary search in sorted data:                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │                                                                │    │
│   │  Row 0: "family/birthday.jpg"          < "vacation/" ❌        │    │
│   │  Row 1: "family/wedding/ceremony.jpg"  < "vacation/" ❌        │    │
│   │  Row 2: "profile.jpg"                  < "vacation/" ❌        │    │
│   │  Row 3: "vacation/beach.jpg"           >= "vacation/" ✓ FOUND! │    │
│   │         ▲                                                      │    │
│   │         └── Start scanning from here                           │    │
│   │                                                                │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Time complexity: O(log n) to find position = ~20 comparisons          │
│   for 1 million objects!                                                 │
│                                                                          │
│                                                                          │
│   STEP 2: Sequential scan from Row 3                                    │
│   ────────────────────────────────                                      │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ SCAN ITERATION (only vacation/* keys):                        │    │
│   │                                                                │    │
│   │ Row 3: "vacation/beach.jpg"                                    │    │
│   │        └── After "vacation/", remaining = "beach.jpg"         │    │
│   │        └── No "/" in remaining → It's a FILE                  │    │
│   │        └── Add to Contents                                     │    │
│   │                                                                │    │
│   │ Row 4: "vacation/day1/breakfast.jpg"                           │    │
│   │        └── After "vacation/", remaining = "day1/breakfast.jpg"│    │
│   │        └── Has "/" → Extract prefix "vacation/day1/"          │    │
│   │        └── Add "day1/" to CommonPrefixes                       │    │
│   │        └── Remember to skip "vacation/day1/*" prefix           │    │
│   │                                                                │    │
│   │ Row 5: "vacation/day1/lunch.jpg"                               │    │
│   │        └── Starts with "vacation/day1/" → SKIP                │    │
│   │                                                                │    │
│   │ Row 6: "vacation/day2/dinner.jpg"                              │    │
│   │        └── After "vacation/", remaining = "day2/dinner.jpg"   │    │
│   │        └── Has "/" → Extract prefix "vacation/day2/"          │    │
│   │        └── Add "day2/" to CommonPrefixes                       │    │
│   │                                                                │    │
│   │ Row 7: "vacation/hotel.jpg"                                    │    │
│   │        └── After "vacation/", remaining = "hotel.jpg"         │    │
│   │        └── No "/" in remaining → It's a FILE                  │    │
│   │        └── Add to Contents                                     │    │
│   │                                                                │    │
│   │ End: No more "vacation/*" keys                                 │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   RESULT:                                                                │
│   {                                                                      │
│     "Prefix": "vacation/",                                              │
│     "CommonPrefixes": [                                                 │
│       {"Prefix": "vacation/day1/"},   ← Shown as 📁 subfolder          │
│       {"Prefix": "vacation/day2/"}    ← Shown as 📁 subfolder          │
│     ],                                                                   │
│     "Contents": [                                                        │
│       {"Key": "vacation/beach.jpg", ...},  ← 📄 file                   │
│       {"Key": "vacation/hotel.jpg", ...}   ← 📄 file                   │
│     ]                                                                    │
│   }                                                                      │
│                                                                          │
│   UI DISPLAY:                                                            │
│   ┌────────────────────────────┐                                        │
│   │ 📁 my-photos/vacation/     │                                        │
│   │ ├── 📁 day1/               │                                        │
│   │ ├── 📁 day2/               │                                        │
│   │ ├── 📄 beach.jpg           │                                        │
│   │ └── 📄 hotel.jpg           │                                        │
│   └────────────────────────────┘                                        │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         WHY THIS IS SO FAST: LSM-TREE INTERNALS                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   LSM-TREE STRUCTURE (RocksDB):                                         │
│   ═════════════════════════════                                          │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                         MEMORY                                   │   │
│   │  ┌────────────────────────────────────────────────────────────┐ │   │
│   │  │  MemTable (sorted in-memory, ~64MB)                        │ │   │
│   │  │  • Recent writes go here first                             │ │   │
│   │  │  • Red-black tree or skip list (sorted!)                   │ │   │
│   │  │  • Seek("vacation/") = O(log n) in memory                  │ │   │
│   │  └────────────────────────────────────────────────────────────┘ │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                               │                                          │
│                               ▼ (Flush when full)                       │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                          DISK                                    │   │
│   │                                                                  │   │
│   │  Level 0: [SSTable 1] [SSTable 2] [SSTable 3]                   │   │
│   │           │                                                      │   │
│   │           │ Each SSTable is SORTED and has:                     │   │
│   │           │ • Index block (key → offset mapping)                │   │
│   │           │ • Data blocks (actual key-value pairs)              │   │
│   │           │ • Bloom filter (quick "key exists?" check)         │   │
│   │           │                                                      │   │
│   │           ▼ (Compaction merges overlapping SSTables)            │   │
│   │                                                                  │   │
│   │  Level 1: [SSTable A ───────────] [SSTable B ───────────]       │   │
│   │           (non-overlapping key ranges, larger)                  │   │
│   │                                                                  │   │
│   │           ▼                                                      │   │
│   │                                                                  │   │
│   │  Level 2: [SSTable X ─────────────────────────────────────]     │   │
│   │           (even larger, very efficient for range scans)         │   │
│   │                                                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   SEEK OPERATION: Seek("vacation/")                                     │
│   ═════════════════════════════════                                      │
│                                                                          │
│   1. Check MemTable (in-memory)                                         │
│      └── Binary search: O(log m) where m = memtable entries            │
│                                                                          │
│   2. Check each SSTable level:                                          │
│      ┌────────────────────────────────────────────────────────────┐    │
│      │ SSTable internal structure:                                 │    │
│      │                                                             │    │
│      │ ┌─────────────┐                                             │    │
│      │ │ Footer      │ → Points to index block                    │    │
│      │ └─────────────┘                                             │    │
│      │        ▼                                                    │    │
│      │ ┌─────────────┐                                             │    │
│      │ │ Index Block │ → Sparse index: every Nth key              │    │
│      │ │             │   "family/*"     → Block 0                 │    │
│      │ │             │   "profile*"     → Block 1                 │    │
│      │ │             │   "vacation/*"   → Block 2  ◄── FOUND!     │    │
│      │ └─────────────┘                                             │    │
│      │        ▼                                                    │    │
│      │ ┌─────────────┐                                             │    │
│      │ │ Data Block 2│ → Load only this block from disk!          │    │
│      │ │ vacation/be │   (4KB - 64KB typically)                   │    │
│      │ │ vacation/da │                                             │    │
│      │ │ vacation/ho │                                             │    │
│      │ └─────────────┘                                             │    │
│      └────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   3. Merge results from all levels (already sorted, easy merge)        │
│                                                                          │
│                                                                          │
│   TOTAL DISK I/O:                                                        │
│   ═══════════════                                                        │
│   • Read index blocks: ~1 per SSTable level (cached in memory)         │
│   • Read data blocks: Only blocks containing "vacation/*" keys         │
│   • For 1 million objects: ~3-5 disk reads total!                      │
│                                                                          │
│                                                                          │
│   SEQUENTIAL SCAN AFTER SEEK:                                            │
│   ════════════════════════════                                           │
│   • Data is SORTED on disk                                              │
│   • Read next key = read next bytes (no seeking!)                       │
│   • SSDs: ~500MB/s sequential read                                      │
│   • Read 1000 entries (~100KB): 0.2ms!                                 │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         SKIP OPTIMIZATION: CommonPrefixes Handling                       │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   When we find a CommonPrefix (folder), we can SKIP many keys:          │
│                                                                          │
│   SCENARIO: vacation/day1/ has 10,000 photos                            │
│                                                                          │
│   Without skip optimization:                                             │
│   ──────────────────────────                                            │
│   • Read all 10,000 "vacation/day1/*" keys                              │
│   • Just to output: CommonPrefix: "vacation/day1/"                      │
│   • Wasteful!                                                            │
│                                                                          │
│   With skip optimization:                                                │
│   ───────────────────────                                               │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │                                                                │    │
│   │ Current: "vacation/day1/breakfast.jpg"                         │    │
│   │          └── Found CommonPrefix: "vacation/day1/"              │    │
│   │                                                                │    │
│   │ OPTIMIZATION: Seek to first key AFTER "vacation/day1/"        │    │
│   │                                                                │    │
│   │ How? Seek to "vacation/day1/" + "\xFF" (highest byte)         │    │
│   │ Or:  Seek to "vacation/day2" (next possible prefix)           │    │
│   │                                                                │    │
│   │ RocksDB.Seek("vacation/day2")                                  │    │
│   │          ▼                                                     │    │
│   │ Jumps directly to: "vacation/day2/dinner.jpg"                  │    │
│   │                                                                │    │
│   │ SKIPPED 9,999 keys with ONE seek operation!                    │    │
│   │                                                                │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   RESULT: Listing "vacation/" with 10,000 files in day1/:              │
│   • Without skip: Read 10,000+ entries                                  │
│   • With skip: Read ~10 entries (just boundary keys)                    │
│                                                                          │
│   This is why S3 LIST with delimiter="/" is FAST even for huge folders!│
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│         COMPLETE EXAMPLE: Navigating Deep into Folders                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   USER JOURNEY: Browsing my-photos bucket in S3 Console                 │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   CLICK 1: Open bucket "my-photos"                                      │
│   ────────────────────────────────                                      │
│   API: LIST prefix="" delimiter="/"                                     │
│   Query: Seek("") → Scan all → Group by first "/"                      │
│   Result: [📁 family/, 📁 vacation/, 📄 profile.jpg]                    │
│   Rows read: 8 (one per object)                                         │
│   Time: 2ms                                                              │
│                                                                          │
│   CLICK 2: Open folder "vacation/"                                      │
│   ─────────────────────────────────                                     │
│   API: LIST prefix="vacation/" delimiter="/"                            │
│   Query: Seek("vacation/") → Scan vacation/* → Group by "/"            │
│   Result: [📁 day1/, 📁 day2/, 📄 beach.jpg, 📄 hotel.jpg]             │
│   Rows read: 5 (skipped day1/* and day2/* internals)                    │
│   Time: 1.5ms                                                            │
│                                                                          │
│   CLICK 3: Open folder "vacation/day1/"                                 │
│   ──────────────────────────────────────                                │
│   API: LIST prefix="vacation/day1/" delimiter="/"                       │
│   Query: Seek("vacation/day1/") → Scan → Return files                  │
│   Result: [📄 breakfast.jpg, 📄 lunch.jpg]                              │
│   Rows read: 2                                                           │
│   Time: 1ms                                                              │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   VISUAL: What the index looks like during navigation                   │
│                                                                          │
│   Sorted Listing Index:                                                  │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ family/birthday.jpg              ─┐                            │    │
│   │ family/wedding/ceremony.jpg       │ CLICK 1: Scan all         │    │
│   │ profile.jpg                       │ (prefix="")               │    │
│   │ vacation/beach.jpg               ─┼─┐                          │    │
│   │ vacation/day1/breakfast.jpg       │ │ CLICK 2: Seek here      │    │
│   │ vacation/day1/lunch.jpg           │ │ (prefix="vacation/")    │    │
│   │ vacation/day2/dinner.jpg          │ │                          │    │
│   │ vacation/hotel.jpg               ─┘ │                          │    │
│   │                                     │                          │    │
│   │ vacation/day1/breakfast.jpg      ───┼─┐ CLICK 3: Seek here    │    │
│   │ vacation/day1/lunch.jpg          ───┘ │ (prefix="vacation/day1/")│  │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Each click = O(log n) seek + O(results) scan                          │
│   NOT O(n) full bucket scan!                                             │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Worked Example: Dual Index in Action

Let's trace a complete write + read + list flow for one object:

```
┌─────────────────────────────────────────────────────────────────────────┐
│           WORKED EXAMPLE: DUAL INDEX WRITE FLOW                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ACTION: PUT "my-photos/vacation/beach.jpg" (2.5 MB image)             │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   STEP 1: Calculate partition keys for BOTH indexes                     │
│   ─────────────────────────────────────────────────                     │
│                                                                          │
│   PRIMARY INDEX (for GET/PUT/DELETE):                                   │
│   • full_key = "my-photos/vacation/beach.jpg"                           │
│   • partition = hash(full_key) % 10000 = 1,236                          │
│   • shard = Shard 12                                                    │
│                                                                          │
│   LISTING INDEX (for LIST operations):                                  │
│   • bucket = "my-photos"                                                │
│   • key_prefix[:2] = "va"                                               │
│   • partition = hash("my-photos" + "va") % 256 = 42                     │
│   • shard = Listing Shard 42                                            │
│                                                                          │
│                                                                          │
│   STEP 2: Write to PRIMARY INDEX                                        │
│   ──────────────────────────────                                        │
│                                                                          │
│   Shard 12 stores full metadata:                                        │
│   ┌──────────────────────────────────────────────────────────────────┐  │
│   │ KEY: "my-photos/vacation/beach.jpg#v1"                           │  │
│   │                                                                  │  │
│   │ VALUE (1 KB):                                                    │  │
│   │ {                                                                │  │
│   │   "bucket": "my-photos",                                         │  │
│   │   "key": "vacation/beach.jpg",                                   │  │
│   │   "version_id": "v1",                                            │  │
│   │   "size": 2621440,                                               │  │
│   │   "etag": "d41d8cd98f00b204e9800998ecf8427e",                    │  │
│   │   "content_type": "image/jpeg",                                  │  │
│   │   "created_at": 1706745600,                                      │  │
│   │   "encoding": "RS_12_4",                                         │  │
│   │   "fragments": [                                                 │  │
│   │     {"node": "node-42", "path": "/data/frag_0"},                │  │
│   │     {"node": "node-87", "path": "/data/frag_1"},                │  │
│   │     ... 14 more fragments                                        │  │
│   │   ],                                                             │  │
│   │   "is_latest": true                                              │  │
│   │ }                                                                │  │
│   └──────────────────────────────────────────────────────────────────┘  │
│                                                                          │
│                                                                          │
│   STEP 3: Write to LISTING INDEX                                        │
│   ──────────────────────────────                                        │
│                                                                          │
│   Listing Shard 42 stores minimal entry:                                │
│   ┌──────────────────────────────────────────────────────────────────┐  │
│   │ PARTITION KEY: "my-photos#42"                                    │  │
│   │ SORT KEY: "vacation/beach.jpg"                                   │  │
│   │                                                                  │  │
│   │ VALUE (100 bytes):                                               │  │
│   │ {                                                                │  │
│   │   "key": "vacation/beach.jpg",                                   │  │
│   │   "size": 2621440,                                               │  │
│   │   "etag": "d41d8cd98f00b204e9800998ecf8427e",                    │  │
│   │   "last_modified": 1706745600,                                   │  │
│   │   "is_latest": true                                              │  │
│   │ }                                                                │  │
│   └──────────────────────────────────────────────────────────────────┘  │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   BOTH writes happen in a SINGLE TRANSACTION (2-phase commit)          │
│   If either fails → rollback both → strong consistency                 │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│           WORKED EXAMPLE: READ (GET) FLOW                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   REQUEST: GET "my-photos/vacation/beach.jpg"                           │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   STEP 1: Check L1 Cache (In-Process LRU)                               │
│   ───────────────────────────────────────                               │
│   cache_key = "my-photos/vacation/beach.jpg#latest"                     │
│   Result: MISS (first request)                                          │
│                                                                          │
│   STEP 2: Check L2 Cache (Redis Cluster)                                │
│   ──────────────────────────────────────                                │
│   redis.get("my-photos/vacation/beach.jpg#latest")                      │
│   Result: MISS                                                          │
│                                                                          │
│   STEP 3: Query Primary Index                                           │
│   ─────────────────────────────                                         │
│   • partition = hash("my-photos/vacation/beach.jpg") % 10000 = 1,236    │
│   • Route to Shard 12                                                   │
│   • Query: GET "my-photos/vacation/beach.jpg#*" WHERE is_latest=true   │
│   • Result: Full metadata (1 KB)                                        │
│                                                                          │
│   STEP 4: Populate Caches                                               │
│   ───────────────────────                                               │
│   • Redis.set(key, metadata, TTL=300s)                                  │
│   • LocalCache.set(key, metadata)                                       │
│                                                                          │
│   STEP 5: Return to Client                                              │
│   ────────────────────────                                              │
│   Return metadata → API server uses fragment locations to fetch data   │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   LATENCY BREAKDOWN:                                                     │
│   ══════════════════                                                     │
│   • L1 hit: 0.1 ms                                                      │
│   • L2 hit: 1 ms                                                        │
│   • Primary store: 3-5 ms                                               │
│                                                                          │
│   NEXT REQUEST (within 5 minutes):                                      │
│   • L1 hit → 0.1 ms response!                                           │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│           WORKED EXAMPLE: LIST FLOW                                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   REQUEST: LIST bucket="my-photos" prefix="vacation/" max_keys=3        │
│                                                                          │
│   Bucket "my-photos" contains these objects:                            │
│   • vacation/beach.jpg     (Listing Shard 42, sort: "vacation/beach")  │
│   • vacation/hotel.jpg     (Listing Shard 42, sort: "vacation/hotel")  │
│   • vacation/sunset.jpg    (Listing Shard 42, sort: "vacation/sunset") │
│   • family/birthday.jpg    (Listing Shard 18, sort: "family/birthday") │
│   • family/dinner.jpg      (Listing Shard 18, sort: "family/dinner")   │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   STEP 1: Calculate which listing partitions to query                   │
│   ────────────────────────────────────────────────────                  │
│   prefix = "vacation/"                                                   │
│   prefix[:2] = "va"                                                      │
│   listing_partition = hash("my-photos" + "va") = 42                      │
│                                                                          │
│   Only need to query Listing Shard 42! (not all shards)                 │
│                                                                          │
│   STEP 2: Query Listing Index                                           │
│   ───────────────────────────                                           │
│   Query Shard 42:                                                        │
│   SCAN partition_key="my-photos#42"                                     │
│        WHERE sort_key STARTS WITH "vacation/"                           │
│        ORDER BY sort_key ASC                                            │
│        LIMIT 3                                                           │
│                                                                          │
│   STEP 3: Results from Shard 42 (already sorted!)                       │
│   ───────────────────────────────────────────────                       │
│   ┌──────────────────────────────────────────────────────────────────┐  │
│   │ 1. { key: "vacation/beach.jpg",  size: 2621440, etag: "d41..." } │  │
│   │ 2. { key: "vacation/hotel.jpg",  size: 1843200, etag: "f82..." } │  │
│   │ 3. { key: "vacation/sunset.jpg", size: 3145728, etag: "a73..." } │  │
│   └──────────────────────────────────────────────────────────────────┘  │
│                                                                          │
│   STEP 4: Check if more results exist                                   │
│   ───────────────────────────────────                                   │
│   Shard 42 has more objects matching prefix? YES (maybe)               │
│   → Generate continuation token                                         │
│                                                                          │
│   STEP 5: Return Response                                               │
│   ───────────────────────                                               │
│   {                                                                      │
│     "objects": [                                                         │
│       {"key": "vacation/beach.jpg",  "size": 2621440, ...},            │
│       {"key": "vacation/hotel.jpg",  "size": 1843200, ...},            │
│       {"key": "vacation/sunset.jpg", "size": 3145728, ...}             │
│     ],                                                                   │
│     "is_truncated": true,                                                │
│     "next_continuation_token": "eyJsYXN0X2tleSI6InZhY2F0aW9uL3..."      │
│   }                                                                      │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   WHY THIS IS FAST:                                                      │
│   ═════════════════                                                      │
│   • Only queried 1 shard (not 100!)                                     │
│   • Data already sorted by key → no post-sort needed                    │
│   • Sequential disk read (LSM-tree optimized for scans)                 │
│   • Latency: 10-20ms even for millions of objects in bucket            │
│                                                                          │
│   COMPARE TO PRIMARY INDEX:                                              │
│   ═════════════════════════                                              │
│   If we used primary index for LIST:                                     │
│   • beach.jpg on Shard 12                                               │
│   • hotel.jpg on Shard 45                                               │
│   • sunset.jpg on Shard 67                                              │
│   → Would need to query ALL 100 shards, merge-sort results!            │
│   → 100x slower!                                                        │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Worked Example: Continuation Token Deep Dive

```
┌─────────────────────────────────────────────────────────────────────────┐
│           WORKED EXAMPLE: PAGINATION WITH CONTINUATION TOKENS            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   SCENARIO: Bucket has 10,000 objects, client requests max_keys=1000   │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   PAGE 1 REQUEST:                                                        │
│   ────────────────                                                       │
│   LIST bucket="logs" prefix="2024/01/" max_keys=1000                    │
│                                                                          │
│   Server generates continuation token:                                   │
│   {                                                                      │
│     "bucket": "logs",                                                   │
│     "last_key": "2024/01/15/server-042.log",  ← Last returned key      │
│     "last_version": "v1",                                               │
│     "partitions_remaining": [42, 43, 44],      ← Still have data       │
│     "timestamp": 1706745600                     ← For expiration        │
│   }                                                                      │
│   Base64 encoded: "eyJidWNrZXQiOiJsb2dzIiwibGFzdF9rZXkiOiIy..."        │
│                                                                          │
│   Response:                                                              │
│   {                                                                      │
│     "objects": [...1000 objects...],                                    │
│     "is_truncated": true,                                                │
│     "next_continuation_token": "eyJidWNrZXQiOiJsb2dzIi..."              │
│   }                                                                      │
│                                                                          │
│                                                                          │
│   PAGE 2 REQUEST:                                                        │
│   ────────────────                                                       │
│   LIST bucket="logs"                                                    │
│        prefix="2024/01/"                                                │
│        max_keys=1000                                                    │
│        continuation_token="eyJidWNrZXQiOiJsb2dzIi..."                   │
│                                                                          │
│   Server decodes token:                                                  │
│   • Resume from key AFTER "2024/01/15/server-042.log"                  │
│   • Only query partitions [42, 43, 44] (not all)                        │
│   • Check timestamp (reject if > 24 hours old)                          │
│                                                                          │
│   Query:                                                                 │
│   SCAN partition_key="logs#42"                                          │
│        WHERE sort_key > "2024/01/15/server-042.log"                     │
│        AND sort_key STARTS WITH "2024/01/"                              │
│        LIMIT 1000                                                        │
│                                                                          │
│                                                                          │
│   VISUAL: How pagination walks through sorted data                      │
│   ═════════════════════════════════════════════════                     │
│                                                                          │
│   Listing Shard 42 (sorted by key):                                     │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ 2024/01/01/server-001.log                                      │    │
│   │ 2024/01/01/server-002.log                                      │    │
│   │ ...                                                            │    │
│   │ 2024/01/15/server-041.log                                      │    │
│   │ 2024/01/15/server-042.log  ◄── PAGE 1 ended here               │    │
│   ├────────────────────────────────────────────────────────────────┤    │
│   │ 2024/01/15/server-043.log  ◄── PAGE 2 starts here              │    │
│   │ 2024/01/15/server-044.log                                      │    │
│   │ ...                                                            │    │
│   │ 2024/01/31/server-999.log                                      │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Benefits of this approach:                                             │
│   • Stateless server (token contains all state)                         │
│   • Consistent pagination (won't skip/duplicate if data changes)        │
│   • Efficient (resume exactly where we left off)                        │
│   • Secure (token is opaque, server validates it)                       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Pagination with Continuation Tokens

```python
@dataclass
class ContinuationToken:
    """
    Opaque token for pagination.
    Encoded as base64 for transmission to client.
    """
    bucket: str
    last_key: str
    last_version: str
    partitions_remaining: List[int]
    timestamp: int  # For expiration


def list_objects(
    bucket: str,
    prefix: str = "",
    max_keys: int = 1000,
    continuation_token: str = None
) -> ListResult:
    """
    List objects in bucket with prefix filtering and pagination.
    """
    
    if continuation_token:
        token = decode_token(continuation_token)
        start_key = token.last_key
        partitions = token.partitions_remaining
    else:
        start_key = prefix
        partitions = get_partitions_for_bucket(bucket, prefix)
    
    results = []
    keys_remaining = max_keys
    next_partitions = []
    
    for partition_id in partitions:
        shard = get_shard(partition_id)
        
        # Query this partition's listing index
        partition_results = shard.scan(
            partition_key=f"{bucket}#{partition_id}",
            start_key=start_key,
            prefix=prefix,
            limit=keys_remaining
        )
        
        results.extend(partition_results)
        keys_remaining -= len(partition_results)
        
        if keys_remaining <= 0:
            # Save remaining partitions for next page
            next_partitions = partitions[partitions.index(partition_id):]
            break
    
    # Sort results by key (merge sort across partitions)
    results.sort(key=lambda x: x.object_key)
    results = results[:max_keys]
    
    # Generate continuation token if more results
    next_token = None
    if len(results) == max_keys:
        next_token = encode_token(ContinuationToken(
            bucket=bucket,
            last_key=results[-1].object_key,
            last_version=results[-1].version_id,
            partitions_remaining=next_partitions,
            timestamp=int(time.time())
        ))
    
    return ListResult(
        objects=results,
        is_truncated=next_token is not None,
        next_continuation_token=next_token
    )
```

---

## 💻 Implementation Details

### Metadata Record Schema

```python
@dataclass
class ObjectMetadata:
    """
    Full metadata record for an object.
    Stored in primary index, partitioned by hash(bucket/key).
    """
    # Primary key
    bucket_name: str
    object_key: str
    version_id: str
    
    # Object properties
    size: int
    etag: str
    content_type: str
    storage_class: str
    
    # Timestamps
    created_at: int  # Unix timestamp
    last_modified: int
    
    # Storage location (for data retrieval)
    encoding_type: str  # "RS_12_4" or "REPLICATED_3"
    fragment_locations: List[FragmentLocation]
    
    # Encryption
    encryption: Optional[EncryptionInfo]
    
    # Status
    is_latest: bool
    is_delete_marker: bool
    
    # Custom metadata
    user_metadata: Dict[str, str]
    
    # For consistency/versioning
    version_clock: int  # Logical clock for ordering


@dataclass
class ListingIndexEntry:
    """
    Minimal record for listing index.
    Stored separately, partitioned by hash(bucket + prefix[:2]).
    """
    bucket_name: str
    object_key: str
    version_id: str
    size: int
    etag: str
    last_modified: int
    storage_class: str
    is_latest: bool
```

### Write Path

```python
class MetadataService:
    """
    Service for metadata operations.
    Handles both primary store and listing index.
    """
    
    def __init__(self):
        self.primary_store = DistributedKVStore("primary")
        self.listing_index = DistributedKVStore("listing")
    
    async def put_object_metadata(self, metadata: ObjectMetadata) -> None:
        """
        Write object metadata atomically.
        Uses transaction to ensure primary and listing index are consistent.
        """
        
        # Generate keys
        primary_key = f"{metadata.bucket_name}/{metadata.object_key}#{metadata.version_id}"
        listing_key = f"{metadata.bucket_name}#{metadata.object_key}"
        
        # Create listing entry
        listing_entry = ListingIndexEntry(
            bucket_name=metadata.bucket_name,
            object_key=metadata.object_key,
            version_id=metadata.version_id,
            size=metadata.size,
            etag=metadata.etag,
            last_modified=metadata.last_modified,
            storage_class=metadata.storage_class,
            is_latest=metadata.is_latest
        )
        
        # Transaction: Write both atomically
        async with self.begin_transaction() as txn:
            # If versioning enabled, mark old version as not latest
            if metadata.is_latest:
                old_latest = await txn.get(
                    self.listing_index,
                    prefix=listing_key,
                    filter=lambda e: e.is_latest
                )
                if old_latest:
                    old_latest.is_latest = False
                    await txn.put(self.listing_index, listing_key, old_latest)
            
            # Write primary metadata
            await txn.put(self.primary_store, primary_key, metadata)
            
            # Write listing index
            await txn.put(self.listing_index, listing_key, listing_entry)
            
            await txn.commit()
    
    async def get_object_metadata(
        self,
        bucket: str,
        key: str,
        version_id: str = None
    ) -> Optional[ObjectMetadata]:
        """
        Get object metadata by key.
        O(1) lookup via primary index.
        """
        if version_id:
            primary_key = f"{bucket}/{key}#{version_id}"
        else:
            # Get latest version
            primary_key = f"{bucket}/{key}"
            # Query for is_latest=True
        
        partition = self.get_partition(primary_key)
        shard = self.get_shard(partition)
        
        return await shard.get(primary_key)
```

### Read Path with Caching

```python
class CachedMetadataService:
    """
    Metadata service with multi-tier caching.
    """
    
    def __init__(self):
        self.base_service = MetadataService()
        
        # L1: In-process cache (100K entries, LRU)
        self.local_cache = LRUCache(max_size=100_000)
        
        # L2: Distributed cache (Redis cluster)
        self.redis_cache = RedisCluster(
            ttl=300,  # 5 minute TTL
            max_memory="100GB"
        )
    
    async def get_object_metadata(
        self,
        bucket: str,
        key: str,
        version_id: str = None
    ) -> Optional[ObjectMetadata]:
        
        cache_key = f"{bucket}/{key}#{version_id or 'latest'}"
        
        # L1: Check local cache
        result = self.local_cache.get(cache_key)
        if result:
            return result
        
        # L2: Check Redis
        result = await self.redis_cache.get(cache_key)
        if result:
            self.local_cache.set(cache_key, result)
            return result
        
        # L3: Query primary store
        result = await self.base_service.get_object_metadata(
            bucket, key, version_id
        )
        
        if result:
            # Populate caches
            await self.redis_cache.set(cache_key, result)
            self.local_cache.set(cache_key, result)
        
        return result
```

---

## 📊 Performance Analysis

### Time Complexity

| Operation | Complexity | Latency (P50) |
|-----------|------------|---------------|
| GET metadata | O(1) hash + O(log n) tree | 2-5 ms |
| PUT metadata | O(1) hash + O(1) write | 5-10 ms |
| DELETE metadata | O(1) hash + O(log n) | 2-5 ms |
| LIST (single bucket) | O(log n + k) | 10-50 ms |
| LIST (with prefix) | O(p × (log n + k/p)) | 20-100 ms |

Where: n = objects in partition, k = returned results, p = partitions queried

### Throughput per Shard

| Metric | Value | Notes |
|--------|-------|-------|
| Read ops/sec | 50,000 | With SSD, RocksDB |
| Write ops/sec | 10,000 | With WAL, 3x replication |
| Storage capacity | 5 TB | Per shard |
| Memory (cache) | 32 GB | For hot data |

### Total System Throughput

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    SYSTEM THROUGHPUT CALCULATION                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Configuration:                                                         │
│   ══════════════                                                         │
│   • Partitions: 10,000                                                  │
│   • Shards: 1,000 (10 partitions per shard)                             │
│   • Replicas: 3 per shard                                               │
│   • Nodes: 3,000 (metadata cluster)                                     │
│                                                                          │
│   Read Throughput:                                                       │
│   ════════════════                                                       │
│   • Per shard: 50,000 ops/sec                                           │
│   • Total: 1,000 shards × 50,000 = 50,000,000 ops/sec                  │
│   • With read replicas: 50M × 3 = 150,000,000 ops/sec                  │
│                                                                          │
│   Write Throughput:                                                      │
│   ═════════════════                                                      │
│   • Per shard (leader): 10,000 ops/sec                                  │
│   • Total: 1,000 shards × 10,000 = 10,000,000 ops/sec                  │
│                                                                          │
│   Storage Capacity:                                                      │
│   ═════════════════                                                      │
│   • Per shard: 5 TB                                                     │
│   • Total: 1,000 shards × 5 TB = 5 PB                                  │
│   • Objects supported: 5 PB ÷ 1 KB = 5 trillion objects                │
│   • For 100 trillion: Scale to 20,000 shards                           │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Architecture Improvement

### Before: Single MySQL Database

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           BEFORE                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌───────────┐     ┌───────────┐     ┌───────────┐                     │
│   │API Server │     │API Server │     │API Server │                     │
│   └─────┬─────┘     └─────┬─────┘     └─────┬─────┘                     │
│         │                 │                 │                            │
│         └─────────────────┼─────────────────┘                            │
│                           │                                              │
│                           ▼                                              │
│                   ┌───────────────┐                                      │
│                   │    MySQL      │                                      │
│                   │   (Primary)   │                                      │
│                   │               │                                      │
│                   │ Max: 100K QPS │                                      │
│                   │ Size: 50TB    │                                      │
│                   └───────────────┘                                      │
│                           │                                              │
│                           ▼                                              │
│                   ┌───────────────┐                                      │
│                   │    Replica    │ (Read-only, may lag)                │
│                   └───────────────┘                                      │
│                                                                          │
│   Problems:                                                              │
│   • Single point of failure                                             │
│   • Cannot scale beyond 100K QPS                                        │
│   • Size limited to 50TB                                                │
│   • Replication lag causes stale reads                                  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### After: Distributed Metadata Store

```
┌─────────────────────────────────────────────────────────────────────────┐
│                            AFTER                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌───────────┐     ┌───────────┐     ┌───────────┐                     │
│   │API Server │     │API Server │     │API Server │                     │
│   └─────┬─────┘     └─────┬─────┘     └─────┬─────┘                     │
│         │                 │                 │                            │
│         └─────────────────┼─────────────────┘                            │
│                           │                                              │
│              ┌────────────┼────────────┐                                │
│              ▼            ▼            ▼                                │
│        ┌──────────┐ ┌──────────┐ ┌──────────┐                           │
│        │  Local   │ │  Local   │ │  Local   │  (L1 Cache)              │
│        │  Cache   │ │  Cache   │ │  Cache   │                           │
│        └────┬─────┘ └────┬─────┘ └────┬─────┘                           │
│             │            │            │                                  │
│             └────────────┼────────────┘                                  │
│                          │                                               │
│                          ▼                                               │
│              ┌───────────────────────┐                                  │
│              │    Redis Cluster      │  (L2 Cache)                      │
│              │    100GB, 5min TTL    │                                  │
│              └───────────┬───────────┘                                  │
│                          │                                               │
│              ┌───────────┼───────────┐                                  │
│              ▼           ▼           ▼                                  │
│        ┌──────────────────────────────────┐                             │
│        │         METADATA ROUTER          │                             │
│        │   ┌──────────────────────────┐   │                             │
│        │   │     Partition Map        │   │                             │
│        │   │ Part 0-1K → Shard A      │   │                             │
│        │   │ Part 1-2K → Shard B      │   │                             │
│        │   │ ...                      │   │                             │
│        │   └──────────────────────────┘   │                             │
│        └──────────────┬───────────────────┘                             │
│                       │                                                  │
│    ┌──────────────────┼──────────────────┐                              │
│    ▼                  ▼                  ▼                              │
│ ┌────────────┐   ┌────────────┐   ┌────────────┐                        │
│ │ Shard A    │   │ Shard B    │   │ Shard C    │  ... × 1000           │
│ │ ┌────────┐ │   │ ┌────────┐ │   │ ┌────────┐ │                        │
│ │ │ Leader │ │   │ │ Leader │ │   │ │ Leader │ │                        │
│ │ └────────┘ │   │ └────────┘ │   │ └────────┘ │                        │
│ │ ┌────────┐ │   │ ┌────────┐ │   │ ┌────────┐ │                        │
│ │ │Follower│ │   │ │Follower│ │   │ │Follower│ │                        │
│ │ └────────┘ │   │ └────────┘ │   │ └────────┘ │                        │
│ │ ┌────────┐ │   │ ┌────────┐ │   │ ┌────────┐ │                        │
│ │ │Follower│ │   │ │Follower│ │   │ │Follower│ │                        │
│ │ └────────┘ │   │ └────────┘ │   │ └────────┘ │                        │
│ │            │   │            │   │            │                        │
│ │ RocksDB    │   │ RocksDB    │   │ RocksDB    │                        │
│ │ 5TB/shard  │   │ 5TB/shard  │   │ 5TB/shard  │                        │
│ └────────────┘   └────────────┘   └────────────┘                        │
│                                                                          │
│   Capabilities:                                                          │
│   • 50M+ reads/sec (distributed)                                        │
│   • 10M writes/sec                                                      │
│   • 5PB+ storage (horizontal scale)                                    │
│   • Strong consistency (Raft)                                           │
│   • No single point of failure                                          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Comparison: Before vs After

| Metric | Before (MySQL) | After (Distributed KV) | Improvement |
|--------|---------------|----------------------|-------------|
| **Read throughput** | 100K/sec | 50M/sec | 500x |
| **Write throughput** | 50K/sec | 10M/sec | 200x |
| **Storage capacity** | 50 TB | 5 PB+ | 100x |
| **Objects supported** | 50 billion | 5 trillion+ | 100x |
| **Availability** | 99.9% | 99.99% | 10x better |
| **Read latency (P50)** | 5ms | 2ms | 2.5x faster |
| **LIST performance** | O(n) scan | O(log n + k) | Huge |
| **Consistency** | Eventual (replicas) | Strong | Guaranteed |

### Complete Journey: Uploading "vacation/beach.jpg" End-to-End

```
┌─────────────────────────────────────────────────────────────────────────┐
│           COMPLETE METADATA JOURNEY: PUT → GET → LIST                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   USER ACTION: Upload "vacation/beach.jpg" (2.5 MB) to "my-photos"      │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   PHASE 1: DATA STORAGE (handled by Data Plane)                         │
│   ─────────────────────────────────────────────                         │
│   • Image split into 12 data chunks (214 KB each)                       │
│   • RS(12,4) encoding → 16 fragments                                    │
│   • Fragments distributed to 16 storage nodes                           │
│   • Returns: fragment_locations = [{node: "n42", path: "..."}, ...]    │
│                                                                          │
│                                                                          │
│   PHASE 2: METADATA STORAGE (this deep dive)                            │
│   ──────────────────────────────────────────                            │
│                                                                          │
│   Step 2.1: Generate Version ID                                         │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ version_id = "v_" + UUID() = "v_a1b2c3d4-e5f6-7890-..."        │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Step 2.2: Calculate Partitions                                        │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ PRIMARY INDEX:                                                  │    │
│   │ • full_key = "my-photos/vacation/beach.jpg"                    │    │
│   │ • partition = SHA256(full_key) % 10000 = 1,236                 │    │
│   │ • shard = Shard 12                                              │    │
│   │                                                                 │    │
│   │ LISTING INDEX:                                                  │    │
│   │ • bucket = "my-photos", prefix[:2] = "va"                      │    │
│   │ • partition = hash("my-photos" + "va") % 256 = 42              │    │
│   │ • shard = Listing Shard 42                                      │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Step 2.3: Prepare Metadata Records                                    │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ PRIMARY RECORD (1 KB):                                          │    │
│   │ {                                                               │    │
│   │   key: "my-photos/vacation/beach.jpg#v_a1b2c3d4...",           │    │
│   │   bucket: "my-photos",                                          │    │
│   │   object_key: "vacation/beach.jpg",                             │    │
│   │   version_id: "v_a1b2c3d4-e5f6-7890-...",                      │    │
│   │   size: 2621440,                                                │    │
│   │   etag: "d41d8cd98f00b204e9800998ecf8427e",                    │    │
│   │   content_type: "image/jpeg",                                   │    │
│   │   encoding: "RS_12_4",                                          │    │
│   │   fragments: [                                                  │    │
│   │     {node: "node-42", rack: "A", path: "/data/obj/f0"},        │    │
│   │     {node: "node-87", rack: "B", path: "/data/obj/f1"},        │    │
│   │     ... 14 more                                                 │    │
│   │   ],                                                            │    │
│   │   created_at: 1706745600,                                       │    │
│   │   is_latest: true                                               │    │
│   │ }                                                               │    │
│   │                                                                 │    │
│   │ LISTING RECORD (100 bytes):                                     │    │
│   │ {                                                               │    │
│   │   partition_key: "my-photos#42",                                │    │
│   │   sort_key: "vacation/beach.jpg",                               │    │
│   │   size: 2621440,                                                │    │
│   │   etag: "d41d8cd98f00b204e9800998ecf8427e",                    │    │
│   │   last_modified: 1706745600,                                    │    │
│   │   is_latest: true                                               │    │
│   │ }                                                               │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Step 2.4: Atomic Transaction Write                                    │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │                                                                 │    │
│   │   BEGIN TRANSACTION                                             │    │
│   │   │                                                             │    │
│   │   ├──► Shard 12: Write primary record                          │    │
│   │   │    └── Raft consensus: Leader + 2 followers agree          │    │
│   │   │                                                             │    │
│   │   ├──► Listing Shard 42: Write listing record                   │    │
│   │   │    └── Raft consensus: Leader + 2 followers agree          │    │
│   │   │                                                             │    │
│   │   └──► COMMIT (both shards confirm)                            │    │
│   │                                                                 │    │
│   │   If ANY fails → ROLLBACK both → Client gets error             │    │
│   │                                                                 │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Step 2.5: Invalidate Caches                                           │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ Redis.delete("my-photos/vacation/beach.jpg#latest")            │    │
│   │ (Old cached version now stale)                                  │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   PUT COMPLETE! Total metadata write time: ~10ms                        │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   PHASE 3: GET REQUEST (1 hour later)                                   │
│   ─────────────────────────────────────                                 │
│                                                                          │
│   User requests: GET "my-photos/vacation/beach.jpg"                     │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ 1. L1 Cache (local LRU)     → MISS                             │    │
│   │ 2. L2 Cache (Redis)         → MISS (TTL expired)              │    │
│   │ 3. Primary Store (Shard 12) → HIT! Return metadata             │    │
│   │ 4. Populate L1 + L2 caches                                     │    │
│   │ 5. Use fragment_locations to fetch actual image data           │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   GET COMPLETE! Total time: 5ms (next request: 0.1ms from L1)          │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   PHASE 4: LIST REQUEST                                                 │
│   ─────────────────────                                                 │
│                                                                          │
│   User requests: LIST bucket="my-photos" prefix="vacation/"            │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │ 1. Calculate listing partition: hash("my-photos"+"va") = 42    │    │
│   │ 2. Query ONLY Listing Shard 42 (not all shards!)               │    │
│   │ 3. SCAN where sort_key STARTS WITH "vacation/"                 │    │
│   │ 4. Results already sorted! Return directly.                    │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   LIST COMPLETE! Total time: 15ms for any number of objects            │
│                                                                          │
│   ════════════════════════════════════════════════════════════════════  │
│                                                                          │
│   SUMMARY: Why This Architecture Works                                   │
│   ═══════════════════════════════════                                   │
│                                                                          │
│   │ Operation │ Shards Queried │ Time    │ Key Optimization     │       │
│   │───────────────────────────────────────────────────────────────│       │
│   │ PUT       │ 2 (atomic)     │ 10ms    │ Parallel Raft writes │       │
│   │ GET       │ 1              │ 0.1-5ms │ Multi-tier caching   │       │
│   │ LIST      │ 1              │ 15ms    │ Prefix-partitioned   │       │
│   │ DELETE    │ 2 (atomic)     │ 8ms     │ Soft delete first    │       │
│                                                                          │
│   This scales to 100 TRILLION objects!                                  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🔜 What's Next

The next deep dive covers **Large Object Handling**:

- How to upload 5TB files without timeouts
- Multipart upload implementation
- Streaming and chunking strategies
- Resumable uploads

*[← Previous: Durability & Replication](./04b-deep-dive-durability.md) | [Next: Large Object Handling →](./04d-deep-dive-large-objects.md)*








