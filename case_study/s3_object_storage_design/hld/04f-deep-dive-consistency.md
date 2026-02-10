# 🔬 Deep Dive #6: Consistency Model

*[← Previous: Caching Strategy](./04e-deep-dive-caching.md) | [Next: Garbage Collection →](./04g-deep-dive-garbage-collection.md)*

---

## 📑 Table of Contents

1. [Problem Statement](#-problem-statement)
2. [Consistency Models Overview](#-consistency-models-overview)
3. [S3's Strong Consistency](#-s3s-strong-consistency)
4. [Implementation: Quorum-Based Consistency](#-implementation-quorum-based-consistency)
5. [Handling Edge Cases](#-handling-edge-cases)
6. [Performance Analysis](#-performance-analysis)
7. [Architecture Improvement](#-architecture-improvement)

---

## 🎯 Problem Statement

### The Challenge

How do we provide **strong consistency** guarantees while:

1. **Maintaining low latency** - Don't sacrifice performance for consistency
2. **Handling concurrent writes** - Multiple clients updating same object
3. **Ensuring list consistency** - New objects appear immediately in LIST
4. **Working with caching** - Invalidate stale cached data
5. **Surviving failures** - Consistency even when nodes fail

### Why Consistency Matters

```
┌─────────────────────────────────────────────────────────────────────────┐
│               WHY STRONG CONSISTENCY MATTERS                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   SCENARIO 1: Configuration File                                         │
│   ═══════════════════════════════                                        │
│                                                                          │
│   Time    Client A                 Client B                              │
│   ─────   ────────                 ────────                              │
│   T1      PUT config.json          -                                     │
│           (new settings)                                                 │
│   T2      -                        GET config.json                       │
│                                    → Gets OLD settings!                  │
│   T3      -                        Deploys with wrong config             │
│           💥 PRODUCTION OUTAGE                                          │
│                                                                          │
│                                                                          │
│   SCENARIO 2: Data Pipeline                                              │
│   ═════════════════════════                                              │
│                                                                          │
│   Time    Writer                   Processor                             │
│   ─────   ──────                   ─────────                             │
│   T1      PUT data/batch-001.csv   -                                     │
│   T2      -                        LIST data/                            │
│                                    → batch-001.csv NOT in list!          │
│   T3      -                        Skips batch-001                       │
│           💥 DATA LOSS                                                   │
│                                                                          │
│                                                                          │
│   SCENARIO 3: Overwrite Race                                             │
│   ══════════════════════════                                             │
│                                                                          │
│   Time    Client A                 Client B                              │
│   ─────   ────────                 ────────                              │
│   T1      PUT obj (version 1)      PUT obj (version 2)                   │
│   T2      GET obj                  GET obj                               │
│           → Gets version 2         → Gets version 1                      │
│           💥 INCONSISTENT VIEWS                                         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Consistency Models Overview

### Consistency Spectrum

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    CONSISTENCY SPECTRUM                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   WEAK                                                          STRONG  │
│   ─────────────────────────────────────────────────────────────────────  │
│                                                                          │
│   Eventual    │   Read-Your-  │   Causal      │   Sequential │  Linear- │
│   Consistency │   Writes      │   Consistency │   Consistency│  izable  │
│               │               │               │              │          │
│   ────────────┼───────────────┼───────────────┼──────────────┼──────────│
│   Fastest     │               │               │              │  Slowest │
│   Least safe  │               │               │              │  Safest  │
│               │               │               │              │          │
│   DynamoDB    │   Session     │   Cassandra   │   Spanner    │  ZooKeeper
│   (default)   │   tokens      │   (LWT)       │              │          │
│               │               │               │              │          │
│   ────────────┴───────────────┴───────────────┴──────────────┴──────────│
│                                                                          │
│   S3 (2020+): Strong Read-After-Write Consistency                       │
│   ═══════════════════════════════════════════════                        │
│   • All GET/HEAD requests return latest version                         │
│   • LIST includes all objects that were PUT                             │
│   • No stale reads after successful write                               │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### S3's Consistency Guarantees

| Operation | Guarantee | Meaning |
|-----------|-----------|---------|
| PUT + GET | Strong | Read returns latest write |
| PUT + LIST | Strong | Object appears in list immediately |
| DELETE + GET | Strong | Read returns 404 immediately |
| DELETE + LIST | Strong | Object removed from list immediately |
| Overwrites | Last-writer-wins | Concurrent PUTs resolve deterministically |

---

## ✅ S3's Strong Consistency

### How It Works

```
┌─────────────────────────────────────────────────────────────────────────┐
│                 STRONG CONSISTENCY IMPLEMENTATION                        │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   KEY INSIGHT: Metadata store provides consistency, not data store      │
│   ══════════════════════════════════════════════════════════════        │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                    WRITE PATH                                    │   │
│   │                                                                  │   │
│   │   Client ──► API Server                                          │   │
│   │                  │                                               │   │
│   │                  ├──► 1. Write data to storage nodes            │   │
│   │                  │    (Quorum: W replicas)                      │   │
│   │                  │                                               │   │
│   │                  ├──► 2. Update metadata (synchronous)          │   │
│   │                  │    • Uses distributed transaction            │   │
│   │                  │    • Paxos/Raft consensus                    │   │
│   │                  │                                               │   │
│   │                  └──► 3. Return success only after both         │   │
│   │                                                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                    READ PATH                                     │   │
│   │                                                                  │   │
│   │   Client ──► API Server                                          │   │
│   │                  │                                               │   │
│   │                  ├──► 1. Read metadata (always consistent)       │   │
│   │                  │    • Single source of truth                   │   │
│   │                  │    • Returns version, location                │   │
│   │                  │                                               │   │
│   │                  └──► 2. Read data from storage                  │   │
│   │                       • Use version from metadata                │   │
│   │                       • Guaranteed to be correct version        │   │
│   │                                                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   WHY THIS WORKS:                                                        │
│   ════════════════                                                       │
│   • Metadata update is atomic (Paxos/Raft)                              │
│   • Write only succeeds after metadata committed                        │
│   • Read always gets latest committed metadata                          │
│   • Data read uses metadata version → always correct                    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🔧 Implementation: Quorum-Based Consistency

### Quorum Configuration

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      QUORUM CONFIGURATION                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   N = Total replicas                                                     │
│   W = Write quorum (replicas that must acknowledge write)               │
│   R = Read quorum (replicas to read from)                               │
│                                                                          │
│   For strong consistency: W + R > N                                     │
│                                                                          │
│                                                                          │
│   S3 Metadata Configuration:                                             │
│   ══════════════════════════                                             │
│   N = 5 (replicas per shard)                                            │
│   W = 3 (majority must acknowledge)                                     │
│   R = 3 (read from majority)                                            │
│                                                                          │
│   W + R = 6 > 5 = N  ✓ Guarantees seeing latest write                  │
│                                                                          │
│                                                                          │
│   Visual:                                                                │
│   ═══════                                                                │
│                                                                          │
│   ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐                              │
│   │  R1 │ │  R2 │ │  R3 │ │  R4 │ │  R5 │                              │
│   └─────┘ └─────┘ └─────┘ └─────┘ └─────┘                              │
│                                                                          │
│   Write (W=3):  [ACK]   [ACK]   [ACK]   [ - ]   [ - ]                   │
│                  ▲        ▲       ▲                                      │
│                  └────────┴───────┘                                      │
│                    Write succeeds after 3 ACKs                          │
│                                                                          │
│   Read (R=3):    [read]  [ - ]  [read]  [read]  [ - ]                   │
│                    ▲              ▲        ▲                             │
│                    └──────────────┴────────┘                             │
│                      At least 1 has latest value                        │
│                                                                          │
│   Overlap: R1 and R3 were in both Write and Read                        │
│            → Read will definitely see the write                         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Version Ordering

```python
@dataclass
class VersionedValue:
    """
    Value with version information for consistency.
    """
    value: bytes
    version: int           # Monotonically increasing
    timestamp: int         # Wall clock (tie-breaker)
    writer_id: str         # For conflict resolution
    checksum: str


class ConsistentStore:
    """
    Consistent key-value store with quorum reads/writes.
    """
    
    def __init__(self, replicas: List[ReplicaNode], n: int = 5, w: int = 3, r: int = 3):
        self.replicas = replicas
        self.n = n
        self.w = w
        self.r = r
    
    async def write(self, key: str, value: bytes) -> WriteResult:
        """
        Write with quorum.
        """
        # Get current version (read before write)
        current = await self.read(key)
        new_version = (current.version + 1) if current else 1
        
        versioned = VersionedValue(
            value=value,
            version=new_version,
            timestamp=int(time.time() * 1000),
            writer_id=get_writer_id(),
            checksum=compute_checksum(value)
        )
        
        # Write to all replicas, wait for W acknowledgments
        futures = [
            replica.write(key, versioned)
            for replica in self.replicas
        ]
        
        acks = 0
        for future in asyncio.as_completed(futures):
            try:
                await future
                acks += 1
                if acks >= self.w:
                    return WriteResult(success=True, version=new_version)
            except Exception as e:
                logging.warning(f"Replica write failed: {e}")
        
        raise WriteFailedException(f"Only {acks} acks, needed {self.w}")
    
    async def read(self, key: str) -> Optional[VersionedValue]:
        """
        Read with quorum, return latest version.
        """
        # Read from R replicas
        futures = [
            replica.read(key)
            for replica in random.sample(self.replicas, self.r)
        ]
        
        responses = []
        for future in asyncio.as_completed(futures):
            try:
                response = await future
                if response:
                    responses.append(response)
            except Exception as e:
                logging.warning(f"Replica read failed: {e}")
        
        if not responses:
            return None
        
        # Return highest version
        latest = max(responses, key=lambda r: (r.version, r.timestamp))
        
        # Read repair: update stale replicas
        await self._read_repair(key, latest, responses)
        
        return latest
    
    async def _read_repair(
        self,
        key: str,
        latest: VersionedValue,
        responses: List[VersionedValue]
    ) -> None:
        """
        Update replicas with stale data (background).
        """
        for response in responses:
            if response.version < latest.version:
                # This replica is stale, update it
                asyncio.create_task(
                    self._repair_replica(key, latest, response.replica_id)
                )
```

### Conflict Resolution

```python
class ConflictResolver:
    """
    Resolves conflicts for concurrent writes.
    Uses Last-Writer-Wins with vector clocks for ordering.
    """
    
    def resolve(self, values: List[VersionedValue]) -> VersionedValue:
        """
        Resolve conflicting values to single winner.
        """
        if len(values) == 1:
            return values[0]
        
        # Sort by version (primary), then timestamp (secondary)
        sorted_values = sorted(
            values,
            key=lambda v: (v.version, v.timestamp, v.writer_id),
            reverse=True
        )
        
        # Last writer wins
        return sorted_values[0]
```

---

## ⚡ Handling Edge Cases

### 1. Concurrent Overwrites

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    CONCURRENT OVERWRITES                                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Client A and B both PUT same key at same time:                        │
│                                                                          │
│   Client A: PUT obj value="A" at T1                                     │
│   Client B: PUT obj value="B" at T1                                     │
│                                                                          │
│                                                                          │
│   SOLUTION: Serialization in Metadata Store                             │
│   ═════════════════════════════════════════                             │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                METADATA LEADER                                   │   │
│   │                                                                  │   │
│   │   T1.001: Client A arrives                                       │   │
│   │   T1.002: Acquire lock for key "obj"                            │   │
│   │   T1.003: Assign version 1 to A                                  │   │
│   │   T1.004: Commit A's metadata                                    │   │
│   │   T1.005: Release lock                                           │   │
│   │                                                                  │   │
│   │   T1.006: Client B arrives                                       │   │
│   │   T1.007: Acquire lock for key "obj"                            │   │
│   │   T1.008: See version 1 exists                                   │   │
│   │   T1.009: Assign version 2 to B                                  │   │
│   │   T1.010: Commit B's metadata (B wins, higher version)          │   │
│   │   T1.011: Release lock                                           │   │
│   │                                                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Result: Deterministic - whichever request processed last wins         │
│           All readers see consistent final state (B)                    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2. Network Partitions

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    NETWORK PARTITION HANDLING                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Partition: Replicas 1-2 can't reach 3-5                               │
│                                                                          │
│   ┌───────────────────┐     ┃     ┌───────────────────┐                │
│   │  Partition A      │     ┃     │  Partition B      │                │
│   │                   │     ┃     │                   │                │
│   │  ┌─────┐ ┌─────┐ │     ┃     │ ┌─────┐ ┌─────┐ ┌─────┐           │
│   │  │ R1  │ │ R2  │ │     ┃     │ │ R3  │ │ R4  │ │ R5  │           │
│   │  └─────┘ └─────┘ │     ┃     │ └─────┘ └─────┘ └─────┘           │
│   │                   │     ┃     │                   │                │
│   │  Has 2 replicas   │     ┃     │  Has 3 replicas   │                │
│   │  Cannot reach     │     ┃     │  CAN reach quorum │                │
│   │  quorum (need 3)  │     ┃     │  (W=3, R=3)       │                │
│   │                   │     ┃     │                   │                │
│   └───────────────────┘     ┃     └───────────────────┘                │
│                             ┃                                           │
│                                                                          │
│   Behavior:                                                              │
│   ═════════                                                              │
│   • Partition A: Writes FAIL (can't get 3 acks)                        │
│   • Partition B: Writes SUCCEED (has 3 replicas)                       │
│   • Reads in A: May succeed if R=2 allowed, or fail                    │
│   • After heal: A catches up from B                                    │
│                                                                          │
│   CONSISTENCY PRESERVED: Better to fail than be inconsistent           │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3. Cache Consistency

```python
class ConsistentCacheManager:
    """
    Ensures cache consistency with strong read-after-write guarantees.
    """
    
    def __init__(self):
        self.cache = DistributedCache()
        self.invalidation_bus = MessageBus()
    
    async def on_write(self, bucket: str, key: str, version: int) -> None:
        """
        Called after successful write to ensure cache consistency.
        """
        cache_key = f"{bucket}/{key}"
        
        # Option 1: Invalidate cache
        await self.cache.delete(cache_key)
        
        # Option 2: Update cache with new value
        # await self.cache.set(cache_key, new_value, version=version)
        
        # Propagate invalidation to all cache tiers
        await self.invalidation_bus.publish(
            topic="cache_invalidation",
            message={
                "bucket": bucket,
                "key": key,
                "version": version,
                "timestamp": time.time()
            }
        )
    
    async def read_through(
        self,
        bucket: str,
        key: str
    ) -> Tuple[bytes, int]:
        """
        Read with cache, ensuring consistency.
        """
        cache_key = f"{bucket}/{key}"
        
        # Check cache
        cached = await self.cache.get(cache_key)
        
        if cached:
            # Verify cached version is current
            current_version = await self.metadata_store.get_version(bucket, key)
            if cached.version == current_version:
                return cached.data, cached.version
            
            # Stale, invalidate and fetch fresh
            await self.cache.delete(cache_key)
        
        # Cache miss or stale - fetch from origin
        data, version = await self.origin.read(bucket, key)
        
        # Populate cache
        await self.cache.set(cache_key, data, version=version)
        
        return data, version
```

---

## 📊 Performance Analysis

### Latency Impact

| Configuration | Write Latency | Read Latency | Consistency |
|---------------|---------------|--------------|-------------|
| W=1, R=1 | 2ms | 2ms | Eventual |
| W=2, R=2 (N=3) | 5ms | 5ms | Strong |
| W=3, R=3 (N=5) | 8ms | 8ms | Strong |
| W=3, R=1 (N=5) | 8ms | 2ms | Write-strong only |

### Availability Trade-offs

```
┌─────────────────────────────────────────────────────────────────────────┐
│                 CONSISTENCY VS AVAILABILITY                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   N=5 replicas, different quorum settings:                              │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ Config    │ Consistency │ Write Avail │ Read Avail │ Latency   │   │
│   │───────────────────────────────────────────────────────────────────│ │
│   │ W=1, R=1  │ Eventual    │ 99.999%     │ 99.999%    │ 2ms       │   │
│   │ W=2, R=2  │ Strong      │ 99.99%      │ 99.99%     │ 5ms       │   │
│   │ W=3, R=3  │ Strong      │ 99.95%      │ 99.95%     │ 8ms       │   │
│   │ W=4, R=4  │ Strong      │ 99.9%       │ 99.9%      │ 12ms      │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   S3 Choice: W=3, R=3 with N=5                                          │
│   • Strong consistency ✓                                                │
│   • Tolerates 2 replica failures                                        │
│   • 99.95% availability (acceptable)                                    │
│   • 8ms latency (acceptable for metadata)                               │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Architecture Improvement

### Before: Eventual Consistency

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    BEFORE: EVENTUAL CONSISTENCY                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Write Path:                                                            │
│   Client ──► Primary DB ──► Async replication ──► Read Replicas         │
│                    │                                     │               │
│                    │ Success returned                    │ Lag: 100ms   │
│                    ▼                                     ▼               │
│              Client done                           Stale data!          │
│                                                                          │
│   Problems:                                                              │
│   • Reads may return stale data                                         │
│   • LIST may not include recent PUT                                     │
│   • No ordering guarantee for concurrent writes                         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### After: Strong Consistency

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    AFTER: STRONG CONSISTENCY                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│                         ┌───────────────────────────────┐               │
│                         │     CONSISTENCY LAYER         │               │
│                         │                               │               │
│                         │  ┌─────────────────────────┐  │               │
│                         │  │    RAFT CONSENSUS       │  │               │
│                         │  │                         │  │               │
│                         │  │  Leader ──► Followers   │  │               │
│                         │  │     │        (4 nodes)  │  │               │
│                         │  │     │                   │  │               │
│                         │  │     ▼                   │  │               │
│                         │  │  Wait for majority      │  │               │
│                         │  │  (3 of 5 = quorum)      │  │               │
│                         │  │                         │  │               │
│                         │  └─────────────────────────┘  │               │
│                         │                               │               │
│                         └───────────────┬───────────────┘               │
│                                         │                                │
│   Write Path:                           │                                │
│   ═══════════                           ▼                                │
│   Client ──► API ──► Raft Leader ──► Commit to 3+ nodes ──► Success    │
│                            │                                             │
│                            └── All reads see this version               │
│                                                                          │
│   Read Path:                                                             │
│   ══════════                                                             │
│   Client ──► API ──► Any Raft node ──► Returns committed data           │
│                            │                                             │
│                            └── Guaranteed latest version                │
│                                                                          │
│                                                                          │
│   Guarantees:                                                            │
│   • Read-after-write: ✓                                                 │
│   • List consistency: ✓                                                 │
│   • Linearizability: ✓                                                  │
│   • No stale reads: ✓                                                   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Comparison: Before vs After

| Metric | Before (Eventual) | After (Strong) | Trade-off |
|--------|-------------------|----------------|-----------|
| **Read-after-write** | May fail | Always works | ✅ |
| **List consistency** | May miss objects | Always complete | ✅ |
| **Write latency** | 2ms | 8ms | +6ms |
| **Read latency** | 2ms | 5ms | +3ms |
| **Availability** | 99.999% | 99.95% | -0.05% |
| **Complexity** | Low | Medium | More moving parts |

---

## 🔜 What's Next

The final deep dive covers **Garbage Collection**:

- Cleaning up orphaned data
- Lifecycle management execution
- Version expiration
- Storage reclamation

*[← Previous: Caching Strategy](./04e-deep-dive-caching.md) | [Next: Garbage Collection →](./04g-deep-dive-garbage-collection.md)*












