# 🔬 Deep Dive #5: Caching Strategy

*[← Previous: Large Object Handling](./04d-deep-dive-large-objects.md) | [Next: Consistency Model →](./04f-deep-dive-consistency.md)*

---

## 📑 Table of Contents

1. [Problem Statement](#-problem-statement)
2. [Naive Approach: No Caching](#-naive-approach-no-caching)
3. [Optimized Solution: Multi-Tier Caching](#-optimized-solution-multi-tier-caching)
4. [Cache Invalidation](#-cache-invalidation)
5. [Implementation Details](#-implementation-details)
6. [Performance Analysis](#-performance-analysis)
7. [Architecture Improvement](#-architecture-improvement)

---

## 🎯 Problem Statement

### The Challenge

How do we achieve **sub-20ms read latency** for frequently accessed objects while:

1. **Handling hot objects** - Some objects get millions of requests/sec
2. **Global distribution** - Users worldwide need fast access
3. **Cost efficiency** - Don't cache everything, only what matters
4. **Consistency** - Cache reflects actual object state
5. **Origin protection** - Prevent thundering herd on cache miss

### Scale Context

| Metric | Value | Impact |
|--------|-------|--------|
| Read requests/sec | 10 million | Can't all hit storage |
| Hot objects | 0.1% of total | 80% of traffic |
| Geographic regions | 20+ | Need global presence |
| Average object size | 100 KB | ~1 TB/sec traffic |
| Cache budget | $50M/year | Must be efficient |

---

## ❌ Naive Approach: No Caching

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     NO CACHING - THE PROBLEMS                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Every Read:                                                            │
│   ═══════════                                                            │
│                                                                          │
│   User (Tokyo) ──► API Server (Virginia) ──► Storage (Virginia)         │
│                                                                          │
│   Latency Breakdown:                                                     │
│   • Network (Tokyo → Virginia): 150ms                                   │
│   • Metadata lookup: 5ms                                                │
│   • Storage read: 20ms                                                  │
│   • Network (Virginia → Tokyo): 150ms                                   │
│   • Total: 325ms!                                                       │
│                                                                          │
│                                                                          │
│   Hot Object Scenario:                                                   │
│   ════════════════════                                                   │
│                                                                          │
│   Popular image: 1,000,000 requests/sec                                 │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                      STORAGE NODE                                │   │
│   │                                                                  │   │
│   │   Disk IOPS: 10,000                                              │   │
│   │   Required IOPS: 1,000,000                                       │   │
│   │   Gap: 100x                                                      │   │
│   │                                                                  │   │
│   │   Network bandwidth: 10 Gbps                                     │   │
│   │   Required: 1M × 100KB = 100 TB/s = 800 Tbps                    │   │
│   │   Gap: 80,000x                                                   │   │
│   │                                                                  │   │
│   │   Result: 💥 COMPLETE SATURATION                                 │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## ✅ Optimized Solution: Multi-Tier Caching

### Cache Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    MULTI-TIER CACHE ARCHITECTURE                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   USER REQUEST FLOW:                                                     │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                         USER (Tokyo)                             │   │
│   └────────────────────────────┬────────────────────────────────────┘   │
│                                │                                         │
│                                ▼                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  L1: CDN EDGE (Tokyo POP)                                        │   │
│   │  ═══════════════════════════                                     │   │
│   │  • Latency: 5-10ms                                               │   │
│   │  • Hit rate: 60-70%                                              │   │
│   │  • Cache: Immutable objects, public content                      │   │
│   │  • TTL: Hours to days                                            │   │
│   └────────────────────────────┬────────────────────────────────────┘   │
│                                │ (Cache Miss)                            │
│                                ▼                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  L2: REGIONAL CACHE (Asia Region)                                │   │
│   │  ══════════════════════════════════                              │   │
│   │  • Latency: 20-30ms                                              │   │
│   │  • Hit rate: 80-85% of L1 misses                                │   │
│   │  • Cache: Hot objects, metadata                                  │   │
│   │  • TTL: Minutes to hours                                         │   │
│   └────────────────────────────┬────────────────────────────────────┘   │
│                                │ (Cache Miss)                            │
│                                ▼                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  L3: ORIGIN CACHE (Data Center)                                  │   │
│   │  ══════════════════════════════                                  │   │
│   │  • Latency: 50-100ms                                             │   │
│   │  • Hit rate: 90%+ of L2 misses                                  │   │
│   │  • Cache: Recently accessed objects                             │   │
│   │  • Memory + SSD hybrid                                           │   │
│   └────────────────────────────┬────────────────────────────────────┘   │
│                                │ (Cache Miss)                            │
│                                ▼                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  L4: ORIGIN STORAGE                                              │   │
│   │  ══════════════════════                                          │   │
│   │  • Latency: 100-200ms                                            │   │
│   │  • Always available                                              │   │
│   │  • Erasure coded storage                                         │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   EFFECTIVE LATENCY (Weighted Average):                                  │
│   ══════════════════════════════════════                                 │
│                                                                          │
│   L1 Hit (70%):      70% × 10ms  = 7ms                                  │
│   L2 Hit (24%):      24% × 30ms  = 7.2ms                                │
│   L3 Hit (5%):       5%  × 75ms  = 3.75ms                               │
│   Origin (1%):       1%  × 150ms = 1.5ms                                │
│   ─────────────────────────────────────                                  │
│   Total P50:                     ≈ 15-20ms                              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Cache Tiers Comparison

| Tier | Location | Capacity | Latency | Hit Rate | TTL |
|------|----------|----------|---------|----------|-----|
| L1 CDN | Edge POP | 100 GB | 5-10ms | 60-70% | Hours-Days |
| L2 Regional | Regional DC | 10 TB | 20-30ms | 80-85% | Minutes-Hours |
| L3 Origin | Origin DC | 100 TB | 50-100ms | 90%+ | Minutes |
| L4 Storage | Origin DC | Unlimited | 100-200ms | 100% | Permanent |

---

## 🔄 Cache Invalidation

### Invalidation Strategies

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    CACHE INVALIDATION STRATEGIES                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   STRATEGY 1: TTL-BASED EXPIRATION                                      │
│   ═════════════════════════════════                                      │
│                                                                          │
│   Cache-Control: max-age=3600   (1 hour TTL)                            │
│                                                                          │
│   Pros: Simple, no coordination needed                                  │
│   Cons: Stale data until TTL expires                                    │
│   Use: Static content, immutable objects                                │
│                                                                          │
│                                                                          │
│   STRATEGY 2: VERSION-BASED KEYS                                        │
│   ════════════════════════════════                                       │
│                                                                          │
│   Object with versioning enabled:                                        │
│   • v1: bucket/image.jpg?versionId=abc                                  │
│   • v2: bucket/image.jpg?versionId=def                                  │
│                                                                          │
│   Each version = new cache key = no invalidation needed!                │
│                                                                          │
│   Pros: Perfect consistency, no stale data                              │
│   Cons: Must include versionId in requests                              │
│   Use: Frequently updated content                                        │
│                                                                          │
│                                                                          │
│   STRATEGY 3: ACTIVE INVALIDATION                                        │
│   ═══════════════════════════════                                        │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                    INVALIDATION FLOW                             │   │
│   │                                                                  │   │
│   │   PUT/DELETE object                                              │   │
│   │         │                                                        │   │
│   │         ▼                                                        │   │
│   │   ┌─────────────┐                                               │   │
│   │   │   Origin    │──► Publish invalidation event                 │   │
│   │   └─────────────┘                                               │   │
│   │                          │                                       │   │
│   │         ┌────────────────┴────────────────┐                     │   │
│   │         ▼                                 ▼                     │   │
│   │   ┌─────────────┐                 ┌─────────────┐               │   │
│   │   │ Regional    │                 │    CDN      │               │   │
│   │   │ Caches      │                 │   Edges     │               │   │
│   │   │ Invalidate  │                 │ Invalidate  │               │   │
│   │   └─────────────┘                 └─────────────┘               │   │
│   │                                                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Pros: Fast consistency (seconds)                                      │
│   Cons: Complex, requires pub/sub infrastructure                        │
│   Use: High-value mutable content                                       │
│                                                                          │
│                                                                          │
│   STRATEGY 4: STALE-WHILE-REVALIDATE                                    │
│   ════════════════════════════════════                                   │
│                                                                          │
│   Cache-Control: max-age=60, stale-while-revalidate=3600               │
│                                                                          │
│   • Serve stale content immediately                                     │
│   • Revalidate in background                                            │
│   • Best of both worlds: Speed + Freshness                              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### ETag-Based Validation

```python
class CacheValidator:
    """
    Handles cache validation using ETags.
    """
    
    async def validate_cached_object(
        self,
        cached_object: CachedObject,
        origin: OriginStorage
    ) -> ValidationResult:
        """
        Check if cached object is still valid.
        """
        # Conditional GET to origin
        response = await origin.head_object(
            bucket=cached_object.bucket,
            key=cached_object.key,
            if_none_match=cached_object.etag
        )
        
        if response.status == 304:  # Not Modified
            return ValidationResult(
                valid=True,
                extend_ttl=True
            )
        elif response.status == 200:  # Modified
            return ValidationResult(
                valid=False,
                new_etag=response.etag,
                new_metadata=response.metadata
            )
        else:
            return ValidationResult(
                valid=False,
                deleted=True
            )
```

---

## 💻 Implementation Details

### CDN Configuration

```python
class CDNConfig:
    """
    CDN configuration for S3 bucket.
    """
    
    @staticmethod
    def get_cache_behavior(object_type: str) -> CacheBehavior:
        """
        Define caching rules based on object type.
        """
        behaviors = {
            "static_assets": CacheBehavior(
                path_pattern="*.{jpg,png,gif,css,js}",
                ttl_default=86400,      # 1 day
                ttl_max=31536000,       # 1 year
                ttl_min=3600,           # 1 hour
                compress=True,
                query_string=False,     # Ignore query params
                headers_forward=["Origin", "Access-Control-Request-Method"],
                cookies_forward="none"
            ),
            "api_responses": CacheBehavior(
                path_pattern="/api/*",
                ttl_default=60,         # 1 minute
                ttl_max=300,            # 5 minutes
                ttl_min=0,
                compress=True,
                query_string=True,      # Include query params in cache key
                headers_forward=["Authorization"],
                cookies_forward="none"
            ),
            "dynamic_content": CacheBehavior(
                path_pattern="*",
                ttl_default=0,          # No caching by default
                ttl_max=86400,
                ttl_min=0,
                compress=True,
                query_string=True,
                headers_forward=["*"],  # Forward all headers
                cookies_forward="all"
            )
        }
        return behaviors.get(object_type, behaviors["dynamic_content"])
```

### Regional Cache Implementation

```python
class RegionalCache:
    """
    L2 regional cache using Redis cluster.
    """
    
    def __init__(self, region: str):
        self.region = region
        self.redis = RedisCluster(
            nodes=self._get_cache_nodes(region),
            max_memory="10TB",
            eviction_policy="allkeys-lfu"  # Least Frequently Used
        )
        self.hot_object_tracker = HotObjectTracker()
    
    async def get_object(
        self,
        bucket: str,
        key: str,
        range_bytes: Optional[Tuple[int, int]] = None
    ) -> Optional[CachedObject]:
        """
        Get object from regional cache.
        """
        cache_key = self._make_cache_key(bucket, key, range_bytes)
        
        # Check if object is in cache
        cached = await self.redis.get(cache_key)
        if cached:
            self.hot_object_tracker.record_hit(bucket, key)
            return CachedObject.deserialize(cached)
        
        return None
    
    async def put_object(
        self,
        bucket: str,
        key: str,
        data: bytes,
        metadata: ObjectMetadata,
        ttl: int = 3600
    ) -> None:
        """
        Cache object with adaptive TTL.
        """
        cache_key = self._make_cache_key(bucket, key)
        
        # Adjust TTL based on object popularity
        if self.hot_object_tracker.is_hot(bucket, key):
            ttl = min(ttl * 4, 86400)  # Extend TTL for hot objects
        
        cached = CachedObject(
            data=data,
            metadata=metadata,
            cached_at=time.time(),
            hits=0
        )
        
        await self.redis.setex(
            cache_key,
            ttl,
            cached.serialize()
        )
    
    def _make_cache_key(
        self,
        bucket: str,
        key: str,
        range_bytes: Optional[Tuple[int, int]] = None
    ) -> str:
        """
        Generate cache key with optional range.
        """
        base_key = f"obj:{bucket}:{key}"
        if range_bytes:
            return f"{base_key}:range:{range_bytes[0]}-{range_bytes[1]}"
        return base_key
```

### Origin Cache (Block Cache)

```python
class OriginBlockCache:
    """
    L3 origin cache - hybrid memory/SSD cache for object blocks.
    Caches at block level (1MB) for efficient partial reads.
    """
    
    def __init__(self):
        # L3a: Hot blocks in memory (1TB)
        self.memory_cache = LRUCache(max_size_bytes=1_000_000_000_000)
        
        # L3b: Warm blocks on SSD (100TB)
        self.ssd_cache = SSDCache(
            path="/cache/ssd",
            max_size_bytes=100_000_000_000_000
        )
        
        self.block_size = 1_048_576  # 1 MB blocks
    
    async def read_blocks(
        self,
        object_id: str,
        start_block: int,
        end_block: int
    ) -> List[bytes]:
        """
        Read blocks from cache, fetch missing from origin.
        """
        blocks = []
        missing_blocks = []
        
        for block_num in range(start_block, end_block + 1):
            block_key = f"{object_id}:block:{block_num}"
            
            # Try memory cache
            block = self.memory_cache.get(block_key)
            if block:
                blocks.append((block_num, block))
                continue
            
            # Try SSD cache
            block = await self.ssd_cache.get(block_key)
            if block:
                # Promote to memory cache
                self.memory_cache.set(block_key, block)
                blocks.append((block_num, block))
                continue
            
            missing_blocks.append(block_num)
        
        # Fetch missing blocks from origin
        if missing_blocks:
            fetched = await self._fetch_from_origin(object_id, missing_blocks)
            for block_num, block_data in fetched:
                # Cache the fetched block
                await self._cache_block(object_id, block_num, block_data)
                blocks.append((block_num, block_data))
        
        # Sort by block number and return data only
        blocks.sort(key=lambda x: x[0])
        return [b[1] for b in blocks]
```

### Thundering Herd Protection

```python
class RequestCoalescer:
    """
    Prevents thundering herd on cache miss.
    Multiple requests for same object share a single origin fetch.
    """
    
    def __init__(self):
        self.pending_requests: Dict[str, asyncio.Future] = {}
        self.lock = asyncio.Lock()
    
    async def get_or_fetch(
        self,
        cache_key: str,
        fetch_fn: Callable[[], Awaitable[bytes]]
    ) -> bytes:
        """
        Get from pending request or initiate new fetch.
        """
        async with self.lock:
            if cache_key in self.pending_requests:
                # Wait for existing request
                return await self.pending_requests[cache_key]
            
            # Create new pending request
            future = asyncio.get_event_loop().create_future()
            self.pending_requests[cache_key] = future
        
        try:
            # Fetch from origin
            result = await fetch_fn()
            future.set_result(result)
            return result
        except Exception as e:
            future.set_exception(e)
            raise
        finally:
            async with self.lock:
                del self.pending_requests[cache_key]
```

---

## 📊 Performance Analysis

### Cache Hit Rates by Tier

```
┌─────────────────────────────────────────────────────────────────────────┐
│                       CACHE HIT RATE ANALYSIS                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   10 Million requests/sec                                                │
│                                                                          │
│   ┌────────────────────────────────────────────────────────────────┐    │
│   │                                                                 │    │
│   │   L1 CDN Hit: 7,000,000 req/s (70%)                            │    │
│   │   █████████████████████████████████████████████████████████    │    │
│   │                                                                 │    │
│   │   L2 Regional Hit: 2,400,000 req/s (24%)                       │    │
│   │   ██████████████████████                                        │    │
│   │                                                                 │    │
│   │   L3 Origin Cache Hit: 540,000 req/s (5.4%)                    │    │
│   │   █████                                                         │    │
│   │                                                                 │    │
│   │   L4 Origin Storage: 60,000 req/s (0.6%)                       │    │
│   │   █                                                             │    │
│   │                                                                 │    │
│   └────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│   Storage Node Load Reduction: 99.4%                                    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Latency Distribution

| Percentile | No Caching | With Caching | Improvement |
|------------|-----------|--------------|-------------|
| P50 | 150ms | 12ms | 12.5x |
| P75 | 200ms | 25ms | 8x |
| P90 | 300ms | 50ms | 6x |
| P99 | 500ms | 100ms | 5x |
| P99.9 | 1000ms | 200ms | 5x |

### Cost Analysis

| Component | Without Caching | With Caching | Savings |
|-----------|----------------|--------------|---------|
| Storage IOPS | 10M | 60K | 99.4% |
| Egress bandwidth | 1 PB/day | 100 TB/day | 90% |
| Storage node count | 10,000 | 1,000 | 90% |
| Monthly cost | $100M | $30M | $70M |

---

## 🏗️ Architecture Improvement

### Before vs After

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    ARCHITECTURE COMPARISON                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   BEFORE:                                                                │
│   ═══════                                                                │
│                                                                          │
│   User ──────────────────────────────────────────► Storage              │
│   (Tokyo)         325ms RTT                        (Virginia)            │
│                                                                          │
│   • All requests hit origin                                             │
│   • 325ms latency                                                       │
│   • Storage overwhelmed by hot objects                                  │
│                                                                          │
│                                                                          │
│   AFTER:                                                                 │
│   ══════                                                                 │
│                                                                          │
│   User ──► CDN Edge ──► Regional ──► Origin ──► Storage                │
│   (Tokyo)  (Tokyo)      (Singapore)  Cache       (Virginia)             │
│            10ms         30ms         75ms        150ms                  │
│                                                                          │
│   70% hit │ 24% hit  │ 5.4% hit │ 0.6% hit                             │
│                                                                          │
│   • 99.4% requests never reach storage                                  │
│   • P50 latency: 12ms                                                   │
│   • Hot objects served from edge                                        │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Updated System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                 CACHING LAYER IN ARCHITECTURE                            │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│                              USERS                                       │
│                                │                                         │
│                    ┌───────────┼───────────┐                            │
│                    ▼           ▼           ▼                            │
│              ┌──────────┐ ┌──────────┐ ┌──────────┐                     │
│              │CDN Edge  │ │CDN Edge  │ │CDN Edge  │  L1: CDN           │
│              │ Tokyo    │ │ London   │ │ NYC      │  (200+ POPs)       │
│              └────┬─────┘ └────┬─────┘ └────┬─────┘                     │
│                   │            │            │                            │
│              ┌────┴────────────┴────────────┴────┐                      │
│              │         CDN ORIGIN SHIELD          │                      │
│              │    (Reduces origin requests)       │                      │
│              └────────────────┬───────────────────┘                      │
│                               │                                          │
│              ┌────────────────┼────────────────┐                        │
│              ▼                ▼                ▼                        │
│        ┌──────────┐    ┌──────────┐    ┌──────────┐                    │
│        │Regional  │    │Regional  │    │Regional  │  L2: Regional      │
│        │Cache     │    │Cache     │    │Cache     │  (Per region)      │
│        │Asia      │    │Europe    │    │Americas  │                    │
│        └────┬─────┘    └────┬─────┘    └────┬─────┘                    │
│             │               │               │                           │
│             └───────────────┼───────────────┘                           │
│                             │                                            │
│              ┌──────────────┼──────────────┐                            │
│              ▼              ▼              ▼                            │
│        ┌───────────────────────────────────────┐                        │
│        │           ORIGIN DATA CENTER           │                        │
│        │                                        │                        │
│        │  ┌────────────────────────────────┐   │                        │
│        │  │      L3: ORIGIN CACHE          │   │                        │
│        │  │                                │   │                        │
│        │  │  ┌──────────┐  ┌──────────┐   │   │                        │
│        │  │  │ Memory   │  │  SSD     │   │   │                        │
│        │  │  │  1 TB    │  │  100 TB  │   │   │                        │
│        │  │  │ (Hot)    │  │ (Warm)   │   │   │                        │
│        │  │  └──────────┘  └──────────┘   │   │                        │
│        │  │                                │   │                        │
│        │  └─────────────┬──────────────────┘   │                        │
│        │                │                       │                        │
│        │                ▼                       │                        │
│        │  ┌────────────────────────────────┐   │                        │
│        │  │       STORAGE CLUSTER           │   │                        │
│        │  │   (Erasure coded, 11 nines)     │   │                        │
│        │  └────────────────────────────────┘   │                        │
│        │                                        │                        │
│        └────────────────────────────────────────┘                        │
│                                                                          │
│   NEW COMPONENTS:                                                        │
│   • CDN Integration with 200+ edge POPs                                 │
│   • Regional cache clusters (Redis)                                     │
│   • Origin block cache (Memory + SSD)                                   │
│   • Cache invalidation pub/sub                                          │
│   • Request coalescing                                                  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Comparison: Before vs After

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| **P50 Latency** | 150ms | 12ms | 12.5x faster |
| **P99 Latency** | 500ms | 100ms | 5x faster |
| **Origin load** | 10M req/s | 60K req/s | 99.4% reduction |
| **Bandwidth cost** | $50M/month | $10M/month | 80% savings |
| **Global coverage** | 1 region | 200+ POPs | Global |
| **Hot object handling** | Fails | 1M+ req/s | ✅ |

---

## 🔜 What's Next

The next deep dive covers **Consistency Model**:

- Strong vs eventual consistency trade-offs
- Quorum-based consistency
- Read-after-write guarantees
- List consistency

*[← Previous: Large Object Handling](./04d-deep-dive-large-objects.md) | [Next: Consistency Model →](./04f-deep-dive-consistency.md)*












