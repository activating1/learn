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

---

## 🔜 What's Next

The next deep dive covers **Large Object Handling**:

- How to upload 5TB files without timeouts
- Multipart upload implementation
- Streaming and chunking strategies
- Resumable uploads

*[← Previous: Durability & Replication](./04b-deep-dive-durability.md) | [Next: Large Object Handling →](./04d-deep-dive-large-objects.md)*







