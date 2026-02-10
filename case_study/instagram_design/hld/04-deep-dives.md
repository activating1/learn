# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: Feed Generation Strategy

### The Problem

In V1, generating a feed requires querying all posts from all followed users at read time:

```sql
SELECT * FROM posts
WHERE user_id IN (SELECT followee_id FROM follows WHERE follower_id = :me)
ORDER BY created_at DESC LIMIT 20;
```

- User follows 500 people → scan posts from 500 users → **2-5 second latency**
- Celebrity posts → every follower triggers the same expensive query → **thundering herd**

### Approach 1: Fan-Out on Write (Push Model)

When a user creates a post, push it to all followers' pre-computed feed lists.

```
┌────────────────────────────────────────────────────────────────┐
│                    FAN-OUT ON WRITE                              │
└────────────────────────────────────────────────────────────────┘

  User A posts a photo
          │
          ▼
  ┌──────────────┐     ┌──────────────┐     ┌──────────────────┐
  │  Post Service│────►│  Fan-out     │────►│  Feed Cache      │
  │              │     │  Workers     │     │  (Redis)         │
  └──────────────┘     └──────────────┘     │                  │
                              │              │  user_B: [A:post]│
                              │              │  user_C: [A:post]│
                              │              │  user_D: [A:post]│
                              │              │  ...             │
                              ▼              └──────────────────┘
                       Write to N follower
                       feed lists

  Feed Read (FAST):
  ┌────────┐     ┌──────────┐
  │ User B │────►│ Redis    │ ─── O(1) lookup ─── Return pre-computed feed
  └────────┘     └──────────┘

  ✅ Pros: Feed reads are O(1), instant
  ❌ Cons: Celebrity with 10M followers → 10M writes per post
```

### Approach 2: Fan-Out on Read (Pull Model)

Compute the feed at read time by pulling recent posts from followed users.

```
  Feed Read (SLOW):
  ┌────────┐     ┌──────────┐     ┌──────────┐
  │ User B │────►│ Feed Svc │────►│    DB    │
  └────────┘     └──────────┘     └──────────┘
                      │
                      ├── Get followed users
                      ├── Get recent post from each
                      ├── Merge and sort
                      └── Return top 20

  ✅ Pros: No write amplification, celebrities are cheap
  ❌ Cons: Slow reads, repeated computation
```

### Optimal: Hybrid Fan-Out

```
┌────────────────────────────────────────────────────────────────────────────┐
│                       HYBRID FAN-OUT STRATEGY                               │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  User posts a photo                                                        │
│          │                                                                  │
│          ▼                                                                  │
│  ┌──────────────┐                                                          │
│  │ Post Service │                                                          │
│  └──────┬───────┘                                                          │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────┐         Is user a celebrity                              │
│  │   Kafka      │         (>10K followers)?                                │
│  │   Queue      │───────────────┐                                          │
│  └──────┬───────┘               │                                          │
│         │                       │                                          │
│    ┌────┴────┐            ┌─────┴─────┐                                    │
│    │   NO    │            │    YES    │                                    │
│    ▼         │            ▼           │                                    │
│  ┌──────────────┐    ┌──────────────┐│                                    │
│  │  Fan-out     │    │  Store in    ││                                    │
│  │  Workers     │    │  Celebrity   ││                                    │
│  │              │    │  Posts Cache ││                                    │
│  │  Push to all │    │              ││                                    │
│  │  followers'  │    │  (pull at    ││                                    │
│  │  feed cache  │    │   read time) ││                                    │
│  └──────────────┘    └──────────────┘│                                    │
│                                       │                                    │
│  At Read Time:                                                             │
│  ┌──────────────┐                                                          │
│  │  Feed Svc    │                                                          │
│  │              │                                                          │
│  │  1. Get pre-computed feed from Redis (regular users' posts)             │
│  │  2. Get celebrity posts for this user (pull model)                      │
│  │  3. Merge + rank                                                        │
│  │  4. Return top N                                                        │
│  └──────────────┘                                                          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Redis Feed Cache Structure

```
Key: feed:{user_id}
Type: Sorted Set
Score: timestamp (epoch ms)
Member: post_id

Example:
feed:usr_a1b2c3d4 = {
    "post_xyz789": 1718913900000,  // most recent
    "post_abc456": 1718913600000,
    "post_def123": 1718913300000,
    ...
}

Max entries per feed: 800 (oldest auto-evicted)
TTL: 7 days (re-computed on miss)
```

### Performance Comparison

| Metric | V1 (Naive) | Fan-Out Write | Fan-Out Read | Hybrid |
|--------|-----------|---------------|-------------|--------|
| Feed read latency | 2-5s | 5ms | 500ms | 50ms |
| Post write latency | 50ms | 10M writes for celeb | 50ms | 50ms |
| Storage per user | 0 | ~6.4 KB | 0 | ~6.4 KB |
| Celebrity post | Works | 10M fan-out writes | Works | Pulled at read |
| Total Redis memory | 0 | ~3.2 TB | 0 | ~2 TB |

### Architecture Improvement

```
  Before (V1):                          After (Hybrid Fan-out):
  ┌────────┐    ┌────┐                  ┌────────┐    ┌───────┐    ┌────┐
  │ Client │───►│ DB │                  │ Client │───►│ Redis │───►│ DB │
  └────────┘    └────┘                  └────────┘    └───────┘    └────┘
                                                      (cache hit     (cache
  Feed: 2-5 seconds                     Feed: 50ms    = 50ms)       miss only)
  DB load: 200K QPS                     DB load: ~5K QPS (95% cache hit)
```

---

## Deep Dive 2: Media Storage & CDN Pipeline

### The Problem

In V1, media is stored on local filesystem:
- No geographic distribution → high latency for global users
- Synchronous processing → upload takes 2-5s while resizing
- Single server storage → no durability, no scalability
- Serving media from API servers → wastes compute resources

### Naive Approach

```
Client uploads 5MB image → API server receives → saves to /uploads/ → resizes synchronously → responds

Problems:
- API thread blocked for 2-5 seconds during resize
- Images served from same server as API → resource contention
- No redundancy → disk failure = data loss
- No CDN → users in Asia get 300ms+ latency
```

### Optimized: Async Media Pipeline with CDN

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    MEDIA UPLOAD & PROCESSING PIPELINE                        │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Step 1: Client requests presigned upload URL                              │
│  ┌────────┐     ┌──────────┐     ┌──────────┐                              │
│  │ Client │────►│ API Svc  │────►│ S3       │                              │
│  │        │◄────│          │     │ (generate│                              │
│  │        │     │          │     │ presigned│                              │
│  │ Gets   │     └──────────┘     │ URL)     │                              │
│  │ upload │                      └──────────┘                              │
│  │ URL    │                                                                │
│  └───┬────┘                                                                │
│      │                                                                      │
│  Step 2: Client uploads directly to S3 (bypasses API servers!)             │
│      │                                                                      │
│      │     ┌──────────────────────────────────────┐                        │
│      └────►│              S3 Bucket                │                        │
│            │         /raw/med_abc123.jpg           │                        │
│            └──────────────────┬───────────────────┘                        │
│                               │                                             │
│  Step 3: S3 event triggers processing pipeline                             │
│                               │                                             │
│                               ▼                                             │
│            ┌──────────────────────────────────────┐                        │
│            │           Kafka / SQS                 │                        │
│            │      (media.uploaded event)           │                        │
│            └──────────────────┬───────────────────┘                        │
│                               │                                             │
│                               ▼                                             │
│            ┌──────────────────────────────────────┐                        │
│            │       Media Processing Workers        │                        │
│            │                                       │                        │
│            │  ┌─────────────┐  ┌──────────────┐   │                        │
│            │  │ Resize      │  │ Content      │   │                        │
│            │  │ • 150x150   │  │ Moderation   │   │                        │
│            │  │ • 320x320   │  │ (NSFW check) │   │                        │
│            │  │ • 640x640   │  │              │   │                        │
│            │  │ • 1080x1080 │  │              │   │                        │
│            │  └─────────────┘  └──────────────┘   │                        │
│            │                                       │                        │
│            │  ┌─────────────┐  ┌──────────────┐   │                        │
│            │  │ Compress    │  │ Extract      │   │                        │
│            │  │ (WebP/AVIF) │  │ EXIF/GPS     │   │                        │
│            │  └─────────────┘  └──────────────┘   │                        │
│            └──────────────────┬───────────────────┘                        │
│                               │                                             │
│  Step 4: Processed images stored in S3, metadata updated                   │
│                               │                                             │
│                    ┌──────────┴──────────┐                                  │
│                    ▼                     ▼                                  │
│   ┌─────────────────────────┐  ┌─────────────────┐                        │
│   │  S3 Processed Bucket    │  │   Metadata DB    │                        │
│   │  /thumb/med_abc123.webp │  │   status: READY  │                        │
│   │  /std/med_abc123.webp   │  │   urls: {...}    │                        │
│   │  /hires/med_abc123.webp │  │                  │                        │
│   └──────────┬──────────────┘  └─────────────────┘                        │
│              │                                                              │
│  Step 5: CDN serves images globally                                        │
│              │                                                              │
│              ▼                                                              │
│   ┌──────────────────────────────────────┐                                 │
│   │            CloudFront CDN            │                                 │
│   │                                       │                                 │
│   │  Edge Location US ◄──┐                │                                 │
│   │  Edge Location EU ◄──┤── Origin: S3   │                                 │
│   │  Edge Location Asia◄─┘                │                                 │
│   │                                       │                                 │
│   └──────────────────────────────────────┘                                 │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Performance Analysis

| Metric | V1 (Local FS) | Optimized (S3 + CDN) |
|--------|---------------|---------------------|
| Upload latency (user-perceived) | 3-5s | 200ms (presigned URL) |
| Image serve latency (US) | 50ms | 10ms (CDN edge) |
| Image serve latency (Asia) | 300ms | 20ms (CDN edge) |
| Storage durability | Single disk | 99.999999999% (S3) |
| Max concurrent uploads | ~100 (API limited) | ~100K (S3 handles it) |
| API server CPU usage for media | 40% | 0% (offloaded) |
| Cost per GB stored | $0.10 (EBS) | $0.023 (S3) |

---

## Deep Dive 3: Caching Architecture

### The Problem

In V1, every request hits the database:
- 200K+ feed reads/sec → DB cannot handle
- Same user profile fetched thousands of times per second
- Same post metadata fetched by every viewer
- DB connections exhausted at peak load

### Naive Caching (Wrong Approach)

```
Simple key-value cache for everything:
- cache.set("post:123", post_data, ttl=300)

Problems:
- No strategy for invalidation → stale data
- No hierarchy → cache stampede on popular items
- No consideration of data access patterns
- Like counts always stale
```

### Optimized: Multi-Layer Caching Strategy

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    MULTI-LAYER CACHING ARCHITECTURE                         │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 1: Client-Side Cache                                                │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Mobile App / Browser                             │                      │
│  │  • LRU cache for viewed posts (50 MB limit)      │                      │
│  │  • Profile pics cached locally                    │                      │
│  │  • HTTP Cache-Control headers (ETag, max-age)     │                      │
│  │  • Hit rate: ~30%                                 │                      │
│  └──────────────────────────────────────────────────┘                      │
│                          │ Cache Miss                                       │
│                          ▼                                                  │
│  Layer 2: CDN Cache                                                        │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  CloudFront / Akamai                              │                      │
│  │  • Media files (images, videos): TTL 30 days     │                      │
│  │  • Profile pictures: TTL 1 hour                  │                      │
│  │  • Static assets: TTL 1 year                     │                      │
│  │  • Hit rate: ~95% for media                      │                      │
│  └──────────────────────────────────────────────────┘                      │
│                          │ Cache Miss                                       │
│                          ▼                                                  │
│  Layer 3: Application Cache (Redis Cluster)                                │
│  ┌──────────────────────────────────────────────────┐                      │
│  │                                                   │                      │
│  │  Feed Cache (Redis Sorted Sets)                  │                      │
│  │  ┌────────────────────────────────────────────┐  │                      │
│  │  │ feed:{user_id} → sorted set of post_ids   │  │                      │
│  │  │ TTL: 7 days, Max: 800 entries              │  │                      │
│  │  │ Memory: ~3.2 TB for 500M users             │  │                      │
│  │  └────────────────────────────────────────────┘  │                      │
│  │                                                   │                      │
│  │  Post Cache (Redis Hash)                         │                      │
│  │  ┌────────────────────────────────────────────┐  │                      │
│  │  │ post:{post_id} → hash of post metadata     │  │                      │
│  │  │ TTL: 24 hours (hot posts) / 1 hour (rest)  │  │                      │
│  │  │ Includes: caption, media_urls, user_info   │  │                      │
│  │  └────────────────────────────────────────────┘  │                      │
│  │                                                   │                      │
│  │  User Cache (Redis Hash)                         │                      │
│  │  ┌────────────────────────────────────────────┐  │                      │
│  │  │ user:{user_id} → hash of user profile      │  │                      │
│  │  │ TTL: 1 hour                                │  │                      │
│  │  │ Invalidate on profile update               │  │                      │
│  │  └────────────────────────────────────────────┘  │                      │
│  │                                                   │                      │
│  │  Counters Cache (Redis)                          │                      │
│  │  ┌────────────────────────────────────────────┐  │                      │
│  │  │ likes:{post_id} → integer counter          │  │                      │
│  │  │ comments:{post_id} → integer counter       │  │                      │
│  │  │ Async flush to DB every 30 seconds         │  │                      │
│  │  └────────────────────────────────────────────┘  │                      │
│  │                                                   │                      │
│  │  Overall hit rate: ~95%                          │                      │
│  └──────────────────────────────────────────────────┘                      │
│                          │ Cache Miss                                       │
│                          ▼                                                  │
│  Layer 4: Database (PostgreSQL + Read Replicas)                            │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Primary: Writes only (~5K QPS)                  │                      │
│  │  Read Replicas: Cache miss reads (~10K QPS)      │                      │
│  │  Connection pooling: PgBouncer                   │                      │
│  └──────────────────────────────────────────────────┘                      │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Cache Invalidation Strategy

```
Pattern: Write-Through for critical data, Write-Behind for counters

Post Created:
  1. Write to DB
  2. Write to post cache
  3. Fan-out adds post_id to followers' feed caches

Post Deleted:
  1. Delete from DB
  2. Delete from post cache
  3. Remove from affected feed caches (async via Kafka)

Like/Unlike:
  1. INCR/DECR Redis counter (immediate, visible to user)
  2. Async batch flush to DB every 30 seconds (write-behind)
  3. Acceptable to show slightly stale count to other users

Profile Updated:
  1. Write to DB
  2. Invalidate user cache
  3. CDN purge for profile picture (if changed)
```

### Performance Comparison

| Metric | V1 (No Cache) | With Caching |
|--------|--------------|-------------|
| Feed read latency | 2-5s | 50ms (Redis hit) |
| DB read QPS | 200K+ | ~10K (95% cache hit) |
| Post detail latency | 100ms | 5ms (Redis hit) |
| Like action latency | 50ms (DB write) | 2ms (Redis INCR) |
| Infrastructure cost | High (many DB replicas) | Lower (Redis cheaper than DB replicas) |

---

## Deep Dive 4: Database Sharding Strategy

### The Problem

Single PostgreSQL instance:
- Max ~50K QPS with connection pooling
- Storage limited to a few TB
- We have 1 billion+ posts growing at 100M/day
- Single point of failure despite replicas

### Naive Sharding (Wrong Approach)

```
Shard by post_id (hash-based):
- post_id % N = shard number

Problem: To get a user's feed, you need posts from many users
         → Query EVERY shard to find posts by different users
         → Scatter-gather across all shards = high latency
```

### Optimized: User-Based Sharding

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    USER-BASED SHARDING STRATEGY                             │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Shard Key: user_id (hash-based consistent hashing)                        │
│                                                                             │
│  Rationale:                                                                │
│  • A user's posts are on the SAME shard → efficient profile queries        │
│  • Follow lists stored with the user → single shard lookup                 │
│  • Feed is pre-computed in Redis → no cross-shard feed queries             │
│                                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │
│  │   Shard 0   │  │   Shard 1   │  │   Shard 2   │  │   Shard N   │      │
│  │             │  │             │  │             │  │             │      │
│  │ Users A-F   │  │ Users G-L   │  │ Users M-R   │  │ Users S-Z   │      │
│  │ + posts     │  │ + posts     │  │ + posts     │  │ + posts     │      │
│  │ + follows   │  │ + follows   │  │ + follows   │  │ + follows   │      │
│  │ + likes     │  │ + likes     │  │ + likes     │  │ + likes     │      │
│  │ + comments  │  │ + comments  │  │ + comments  │  │ + comments  │      │
│  │             │  │             │  │             │  │             │      │
│  │ Primary     │  │ Primary     │  │ Primary     │  │ Primary     │      │
│  │ + 2 Replica │  │ + 2 Replica │  │ + 2 Replica │  │ + 2 Replica │      │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘      │
│                                                                             │
│  Shard Count: 256 shards (expandable via consistent hashing)               │
│  Each shard: ~4M users, ~4B posts                                          │
│  QPS per shard: ~800 (well within PostgreSQL limits)                       │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Shard Routing

```python
import hashlib

class ShardRouter:
    def __init__(self, num_shards: int = 256):
        self.num_shards = num_shards

    def get_shard(self, user_id: str) -> int:
        """Consistent hash to determine shard for a user."""
        hash_val = int(hashlib.md5(user_id.encode()).hexdigest(), 16)
        return hash_val % self.num_shards

    def get_connection(self, user_id: str):
        shard_id = self.get_shard(user_id)
        return connection_pool.get(f"shard_{shard_id}")
```

### Cross-Shard Operations

| Operation | Shard Strategy | Complexity |
|-----------|---------------|------------|
| Get user profile + posts | Single shard (user_id) | O(1) routing |
| Get feed | Redis (pre-computed) → no DB needed | O(1) |
| Like a post | Route to post author's shard | O(1) routing |
| Comment on post | Route to post author's shard | O(1) routing |
| Follow user | Write to both follower & followee shards | 2 shard writes |
| Global search | Fan-out to Elasticsearch (not sharded DB) | Separate system |

---

## Deep Dive 5: Search & Discovery

### The Problem

V1 uses SQL `LIKE` queries:
- `SELECT * FROM users WHERE username LIKE '%john%'` → full table scan
- No fuzzy matching (typos not handled)
- No relevance ranking
- Hashtag search requires scanning all posts
- No explore/discover functionality

### Optimized: Elasticsearch + ML Recommendations

```
┌────────────────────────────────────────────────────────────────────────────┐
│                     SEARCH & DISCOVERY ARCHITECTURE                         │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────────────┐        │
│  │   DB (CDC)   │────►│    Kafka     │────►│   Elasticsearch      │        │
│  │              │     │              │     │                      │        │
│  │  Posts table │     │ post.created │     │  Index: users        │        │
│  │  Users table │     │ user.updated │     │  Index: posts        │        │
│  └──────────────┘     └──────────────┘     │  Index: hashtags     │        │
│                                             │                      │        │
│                                             │  Features:           │        │
│                                             │  • Full-text search  │        │
│                                             │  • Fuzzy matching    │        │
│                                             │  • Auto-complete     │        │
│                                             │  • Relevance scoring │        │
│                                             └──────────┬───────────┘        │
│                                                        │                    │
│  ┌──────────────┐                                      │                    │
│  │  Search API  │◄─────────────────────────────────────┘                    │
│  │              │                                                           │
│  │  GET /search/users?q=john                                               │
│  │  → ES query with boost: verified > follower_count > match_score         │
│  │                                                                          │
│  │  GET /search/hashtags?q=sunset                                          │
│  │  → ES query sorted by post_count                                        │
│  └──────────────┘                                                           │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────┐               │
│  │                  EXPLORE / DISCOVER                        │               │
│  │                                                           │               │
│  │  ML Recommendation Engine                                │               │
│  │  ┌────────────────────────────────────────────────────┐  │               │
│  │  │                                                     │  │               │
│  │  │  Input signals:                                    │  │               │
│  │  │  • User's liked posts (content embedding)          │  │               │
│  │  │  • User's followed accounts (interest graph)       │  │               │
│  │  │  • Post engagement metrics (likes, comments, saves)│  │               │
│  │  │  • Geographic location                             │  │               │
│  │  │  • Time decay (freshness)                          │  │               │
│  │  │                                                     │  │               │
│  │  │  Output: Ranked list of recommended posts          │  │               │
│  │  │                                                     │  │               │
│  │  └────────────────────────────────────────────────────┘  │               │
│  └──────────────────────────────────────────────────────────┘               │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Performance Comparison

| Metric | V1 (SQL LIKE) | Elasticsearch |
|--------|-------------|---------------|
| Search latency | 500ms-2s | 20-50ms |
| Fuzzy matching | Not supported | Built-in |
| Auto-complete | Not supported | Edge n-grams |
| Relevance ranking | None | TF-IDF + custom scoring |
| Indexing delay | Real-time (same DB) | ~1-2 seconds (via CDC + Kafka) |

---

## Deep Dive 6: Feed Ranking & Personalization

### The Problem

V1 shows posts in reverse chronological order:
- Users miss important posts if they don't check often
- Low engagement because irrelevant posts shown first
- No personalization → same experience for every user

### Optimized: ML-Based Feed Ranking

```
┌────────────────────────────────────────────────────────────────────────────┐
│                       FEED RANKING PIPELINE                                 │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Step 1: Candidate Generation (from hybrid fan-out)                        │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Redis feed cache: ~500 candidate posts          │                       │
│  │  + Celebrity posts pulled at read time            │                       │
│  │  Total candidates: ~600 posts                    │                       │
│  └──────────────────────┬──────────────────────────┘                       │
│                          │                                                  │
│  Step 2: Feature Extraction                                                │
│  ┌──────────────────────┴──────────────────────────┐                       │
│  │                                                  │                       │
│  │  Post Features:                                  │                       │
│  │  • Age (time since posted)                       │                       │
│  │  • Engagement rate (likes/impressions)            │                       │
│  │  • Comment count                                 │                       │
│  │  • Media type (image vs video)                   │                       │
│  │                                                  │                       │
│  │  User-Post Features:                             │                       │
│  │  • Interaction history with author               │                       │
│  │  • Content similarity to past likes              │                       │
│  │  • Author relationship strength                  │                       │
│  │                                                  │                       │
│  │  User Features:                                  │                       │
│  │  • Time of day preferences                       │                       │
│  │  • Content type preferences                      │                       │
│  │  • Session depth                                 │                       │
│  │                                                  │                       │
│  └──────────────────────┬──────────────────────────┘                       │
│                          │                                                  │
│  Step 3: Scoring & Ranking                                                 │
│  ┌──────────────────────┴──────────────────────────┐                       │
│  │                                                  │                       │
│  │  Score = w1 * P(like) + w2 * P(comment)         │                       │
│  │        + w3 * P(share) + w4 * P(save)           │                       │
│  │        + w5 * freshness_decay                   │                       │
│  │                                                  │                       │
│  │  Freshness: score *= exp(-λ * hours_since_post)  │                       │
│  │  Diversity: penalize consecutive posts from same  │                       │
│  │             author                               │                       │
│  │                                                  │                       │
│  └──────────────────────┬──────────────────────────┘                       │
│                          │                                                  │
│  Step 4: Return top 20 ranked posts                                        │
│  ┌──────────────────────┴──────────────────────────┐                       │
│  │  Ranked feed returned to client                  │                       │
│  │  Latency budget: 50ms total                     │                       │
│  │  • Redis fetch: 5ms                             │                       │
│  │  • Feature extraction: 15ms                     │                       │
│  │  • ML scoring: 20ms                             │                       │
│  │  • Sorting + response: 10ms                     │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Before vs After Summary

| Metric | V1 (Chrono) | ML Ranked |
|--------|-----------|-----------|
| User engagement (likes/session) | 15 | 35 (+133%) |
| Time spent per session | 8 min | 18 min (+125%) |
| Feed relevance (user surveys) | 3.2/5 | 4.1/5 (+28%) |
| Post discovery | Only from followed | + Suggested posts |

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
