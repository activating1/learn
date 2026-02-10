# ⚡ Deep Dives - All Optimizations

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Table of Contents

1. [Deep Dive 1: Fan-out Strategies](#deep-dive-1-fan-out-strategies)
2. [Deep Dive 2: Timeline Caching](#deep-dive-2-timeline-caching)
3. [Deep Dive 3: Social Graph Storage](#deep-dive-3-social-graph-storage)
4. [Deep Dive 4: Media Storage & CDN](#deep-dive-4-media-storage--cdn)
5. [Deep Dive 5: Search & Trending](#deep-dive-5-search--trending)
6. [Deep Dive 6: Database Sharding](#deep-dive-6-database-sharding)

---

# Deep Dive 1: Fan-out Strategies

## The Core Problem

When a user opens their timeline, we need to show tweets from everyone they follow, sorted by time. The naive approach computes this on every read - which doesn't scale.

### Two Fundamental Approaches

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    FAN-OUT ON READ vs FAN-OUT ON WRITE                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  FAN-OUT ON READ (Pull Model)          FAN-OUT ON WRITE (Push Model)        │
│  ─────────────────────────             ──────────────────────────           │
│                                                                              │
│  User requests timeline                 User posts a tweet                   │
│         │                                      │                             │
│         ▼                                      ▼                             │
│  ┌─────────────┐                        ┌─────────────┐                     │
│  │ Get my      │                        │ Store tweet │                     │
│  │ following   │                        │ in DB       │                     │
│  │ list        │                        └──────┬──────┘                     │
│  └──────┬──────┘                               │                             │
│         │                                      ▼                             │
│         ▼                               ┌─────────────┐                     │
│  ┌─────────────┐                        │ Get all     │                     │
│  │ Query tweets│                        │ followers   │                     │
│  │ from ALL    │                        │ (fan-out)   │                     │
│  │ followees   │                        └──────┬──────┘                     │
│  └──────┬──────┘                               │                             │
│         │                                      ▼                             │
│         ▼                               ┌─────────────┐                     │
│  ┌─────────────┐                        │ Push tweet  │                     │
│  │ Sort &      │                        │ to EACH     │                     │
│  │ return      │                        │ follower's  │                     │
│  └─────────────┘                        │ timeline    │                     │
│                                         └─────────────┘                     │
│                                                                              │
│  Work done: ON READ                     Work done: ON WRITE                 │
│  Latency: HIGH (100s of ms)            Latency: LOW (read from cache)      │
│  Write cost: LOW                        Write cost: HIGH (N followers)      │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Approach Comparison

| Aspect | Fan-out on Read | Fan-out on Write |
|--------|-----------------|------------------|
| Read Latency | High (500ms+) | Low (<10ms) |
| Write Latency | Low (50ms) | Variable (depends on followers) |
| Storage | Low | High (duplicate tweet IDs) |
| Consistency | Always fresh | Eventual (few seconds delay) |
| Celebrity Problem | Still exists | SEVERE (50M writes per tweet) |
| Best For | Users with many following | Users with few followers |

## The Celebrity Problem

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         THE CELEBRITY PROBLEM                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Celebrity: @taylorswift (50 million followers)                             │
│                                                                              │
│  Fan-out on Write for celebrity tweet:                                      │
│  ─────────────────────────────────────                                      │
│                                                                              │
│    1 tweet → 50,000,000 timeline updates                                    │
│                                                                              │
│    At 10,000 writes/sec = 5,000 seconds = 83 minutes!                       │
│                                                                              │
│    ┌──────────────────────────────────────────────────────────────────┐    │
│    │  Timeline: 83 min             │                                  │    │
│    │  ████████████████████████████████████████████████████████████    │    │
│    │  ^                            ^                              ^   │    │
│    │  Tweet posted            Still pushing...             Done!      │    │
│    └──────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│    Problems:                                                                 │
│    • 83 minutes to reach all followers (unacceptable)                       │
│    • Redis memory spike during fan-out                                      │
│    • If celebrity tweets 5x/day = 250M writes/day just for them            │
│    • System capacity exhausted by top 100 celebrities                       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## The Solution: Hybrid Fan-out

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         HYBRID FAN-OUT STRATEGY                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Decision: Based on follower count threshold                                │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                                                                       │   │
│  │  if (author.follower_count < 10,000):                                │   │
│  │      # Fan-out on Write (Push)                                       │   │
│  │      push_to_all_follower_timelines(tweet)                           │   │
│  │  else:                                                                │   │
│  │      # Celebrity: Fan-out on Read (Pull)                             │   │
│  │      store_tweet_only(tweet)                                         │   │
│  │      # Followers pull celebrity tweets at read time                  │   │
│  │                                                                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│                                                                              │
│  Timeline Read Logic:                                                        │
│  ────────────────────                                                       │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                                                                       │   │
│  │  def get_timeline(user_id):                                          │   │
│  │      # 1. Get pre-computed timeline (from normal users)              │   │
│  │      timeline = redis.zrevrange(f"timeline:{user_id}", 0, 200)       │   │
│  │                                                                       │   │
│  │      # 2. Get celebrities this user follows                          │   │
│  │      celebrities = get_celebrity_followees(user_id)  # ~5-20 users   │   │
│  │                                                                       │   │
│  │      # 3. Fetch recent tweets from each celebrity                    │   │
│  │      for celeb_id in celebrities:                                    │   │
│  │          celeb_tweets = get_recent_tweets(celeb_id, limit=10)        │   │
│  │          timeline.extend(celeb_tweets)                               │   │
│  │                                                                       │   │
│  │      # 4. Merge and sort                                             │   │
│  │      return sorted(timeline, key=lambda t: t.created_at)[:20]        │   │
│  │                                                                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Architecture with Hybrid Fan-out

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    HYBRID FAN-OUT ARCHITECTURE                               │
└─────────────────────────────────────────────────────────────────────────────┘

                              POST TWEET
                                  │
                                  ▼
                         ┌───────────────┐
                         │  Tweet Service │
                         └───────┬───────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
                    ▼                         ▼
           ┌───────────────┐         ┌───────────────┐
           │  Tweets DB    │         │    Kafka      │
           │  (source of   │         │   (events)    │
           │   truth)      │         └───────┬───────┘
           └───────────────┘                 │
                                             ▼
                                    ┌───────────────┐
                                    │ Fan-out       │
                                    │ Worker Pool   │
                                    └───────┬───────┘
                                             │
                         ┌───────────────────┼───────────────────┐
                         │                   │                   │
                         ▼                   ▼                   ▼
              ┌─────────────────┐  Is author a celebrity?  ┌─────────────────┐
              │                 │        (>10K followers)  │                 │
              │   YES: Skip     │◄────────────────────────►│   NO: Fan-out   │
              │   fan-out       │                          │   to followers  │
              │                 │                          │                 │
              └─────────────────┘                          └────────┬────────┘
                                                                    │
                                                                    ▼
                                                           ┌───────────────┐
                                                           │ Redis Timeline│
                                                           │ Cache         │
                                                           │               │
                                                           │ timeline:u1   │
                                                           │ timeline:u2   │
                                                           │ timeline:u3   │
                                                           │ ...           │
                                                           └───────────────┘

                              GET TIMELINE
                                  │
                                  ▼
                         ┌───────────────┐
                         │Timeline Service│
                         └───────┬───────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
                    ▼                         ▼
           ┌───────────────┐         ┌───────────────┐
           │ Redis Cache   │         │ Celebrity     │
           │ (pre-computed)│         │ Tweets Cache  │
           └───────┬───────┘         └───────┬───────┘
                   │                         │
                   └────────────┬────────────┘
                                │
                                ▼
                       ┌───────────────┐
                       │ Merge & Sort  │
                       │ (in-memory)   │
                       └───────┬───────┘
                                │
                                ▼
                          Timeline Response
```

## Performance Analysis

| Scenario | Before (Naive) | After (Hybrid) | Improvement |
|----------|---------------|----------------|-------------|
| Normal user reads timeline | 800ms | 15ms | 53x faster |
| Celebrity tweet delivery | 83 minutes | Instant (on-read) | ∞ |
| Storage per user | 0 bytes | 8KB (800 tweet IDs) | Trade-off |
| Write throughput | 10K/sec | 100K/sec | 10x |

---

# Deep Dive 2: Timeline Caching

## Why Redis for Timelines?

Timelines need:
- Fast prepend (new tweets at top)
- Range queries (get tweets 0-20, 20-40)
- Automatic expiration (don't keep old data)
- Memory efficiency

**Redis Sorted Sets** are perfect:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    REDIS SORTED SET FOR TIMELINES                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Key: timeline:{user_id}                                                    │
│  Type: Sorted Set                                                            │
│  Score: Tweet creation timestamp (Unix epoch)                               │
│  Member: Tweet ID                                                            │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  timeline:12345                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Score (timestamp)    │ Member (tweet_id)                       │ │   │
│  │  ├────────────────────────────────────────────────────────────────┤ │   │
│  │  │ 1718901900          │ "1456789012345678901"                   │ │   │
│  │  │ 1718901800          │ "1456789012345678900"                   │ │   │
│  │  │ 1718901700          │ "1456789012345678899"                   │ │   │
│  │  │ 1718901600          │ "1456789012345678898"                   │ │   │
│  │  │ ...                 │ ...                                      │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  Operations:                                                                 │
│  ─────────────                                                              │
│  ZADD timeline:12345 1718901900 "1456789012345678901"    # Add tweet        │
│  ZREVRANGE timeline:12345 0 19                           # Get top 20       │
│  ZREMRANGEBYRANK timeline:12345 0 -801                   # Trim to 800      │
│  EXPIRE timeline:12345 604800                            # 7-day TTL        │
│                                                                              │
│  Performance:                                                                │
│  ─────────────                                                              │
│  ZADD: O(log N)        ~0.1ms                                               │
│  ZREVRANGE: O(log N + M)  ~0.5ms for 20 items                              │
│  ZREMRANGEBYRANK: O(log N + M)  ~0.1ms                                     │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Cache Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         CACHING ARCHITECTURE                                 │
└─────────────────────────────────────────────────────────────────────────────┘

                                  ┌─────────────────┐
                                  │    Clients      │
                                  └────────┬────────┘
                                           │
                                           ▼
                                  ┌─────────────────┐
                                  │   API Gateway   │
                                  └────────┬────────┘
                                           │
                     ┌─────────────────────┼─────────────────────┐
                     │                     │                     │
                     ▼                     ▼                     ▼
           ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
           │ Timeline Cache  │   │  Tweet Cache    │   │  User Cache     │
           │ (Redis Cluster) │   │ (Redis Cluster) │   │ (Redis Cluster) │
           └────────┬────────┘   └────────┬────────┘   └────────┬────────┘
                    │                     │                     │
                    │     Cache Miss?     │                     │
                    └─────────────────────┼─────────────────────┘
                                          │
                                          ▼
                                  ┌─────────────────┐
                                  │   MySQL Cluster │
                                  │   (Source of    │
                                  │    Truth)       │
                                  └─────────────────┘

  Cache Types:
  ─────────────
  
  1. Timeline Cache (Redis Sorted Sets)
     ├── Key: timeline:{user_id}
     ├── Value: Sorted set of tweet IDs
     ├── TTL: 7 days
     └── Size: 800 tweet IDs × 200M users = 1.2 TB
  
  2. Tweet Cache (Redis Strings/Hash)
     ├── Key: tweet:{tweet_id}
     ├── Value: Serialized tweet JSON
     ├── TTL: 24 hours (hot tweets), 1 hour (normal)
     └── Size: ~500 bytes per tweet
  
  3. User Cache (Redis Hash)
     ├── Key: user:{user_id}
     ├── Value: User profile fields
     ├── TTL: 1 hour
     └── Size: ~2 KB per user
```

## Timeline Read Flow with Caching

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    TIMELINE READ FLOW (OPTIMIZED)                            │
└─────────────────────────────────────────────────────────────────────────────┘

  Client              API             Timeline Cache      Tweet Cache      DB
    │                  │                    │                  │            │
    │ GET /timeline    │                    │                  │            │
    ├─────────────────►│                    │                  │            │
    │                  │                    │                  │            │
    │                  │ ZREVRANGE          │                  │            │
    │                  │ timeline:123       │                  │            │
    │                  │ 0 19               │                  │            │
    │                  ├───────────────────►│                  │            │
    │                  │                    │                  │            │
    │                  │ [tweet_ids...]     │                  │            │
    │                  │◄───────────────────┤                  │            │
    │                  │                    │                  │            │
    │                  │ MGET tweet:id1     │                  │            │
    │                  │ tweet:id2 ...      │                  │            │
    │                  ├──────────────────────────────────────►│            │
    │                  │                    │                  │            │
    │                  │ [tweet objects]    │                  │            │
    │                  │ (some may be null) │                  │            │
    │                  │◄──────────────────────────────────────┤            │
    │                  │                    │                  │            │
    │                  │ For cache misses:  │                  │            │
    │                  │ SELECT * FROM      │                  │            │
    │                  │ tweets WHERE id IN │                  │            │
    │                  ├────────────────────────────────────────────────────►│
    │                  │                    │                  │            │
    │                  │ [missing tweets]   │                  │            │
    │                  │◄────────────────────────────────────────────────────┤
    │                  │                    │                  │            │
    │                  │ SET tweet:id       │                  │            │
    │                  │ (backfill cache)   │                  │            │
    │                  ├──────────────────────────────────────►│            │
    │                  │                    │                  │            │
    │ Timeline Response│                    │                  │            │
    │◄─────────────────┤                    │                  │            │
    │                  │                    │                  │            │

  Latency Breakdown:
  ───────────────────
  Timeline cache lookup: 2ms
  Tweet cache multi-get: 5ms
  DB fallback (if any):  20ms
  Total (cache hit):     ~10ms ✓
  Total (partial miss):  ~30ms ✓
```

## Cache Invalidation Strategy

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      CACHE INVALIDATION STRATEGIES                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. TWEET DELETED                                                            │
│  ─────────────────                                                          │
│     Problem: Tweet ID still in timelines, but tweet is deleted              │
│                                                                              │
│     Solution: Lazy deletion                                                  │
│     ┌───────────────────────────────────────────────────────────────────┐  │
│     │  # When fetching timeline                                          │  │
│     │  tweet_ids = redis.zrevrange(f"timeline:{user_id}", 0, 19)        │  │
│     │  tweets = fetch_tweets(tweet_ids)                                  │  │
│     │                                                                     │  │
│     │  # Filter out deleted tweets (is_deleted=True or not found)       │  │
│     │  valid_tweets = [t for t in tweets if t and not t.is_deleted]     │  │
│     │                                                                     │  │
│     │  # Async: Remove deleted IDs from timeline cache                  │  │
│     │  deleted_ids = [id for id in tweet_ids if id not in valid_tweets] │  │
│     │  redis.zrem(f"timeline:{user_id}", *deleted_ids)                  │  │
│     └───────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  2. USER UNFOLLOWED                                                          │
│  ──────────────────                                                         │
│     Problem: Timeline still has tweets from unfollowed user                 │
│                                                                              │
│     Solution: Don't actively remove (expensive), use TTL + lazy cleanup     │
│     - Timeline entries expire after 7 days anyway                           │
│     - User won't see new tweets from unfollowed user                        │
│     - Old tweets gradually disappear                                        │
│                                                                              │
│  3. TWEET UPDATED (like count, retweet count)                               │
│  ────────────────────────────────────────────                               │
│     Problem: Cached tweet has stale counters                                │
│                                                                              │
│     Solution: Short TTL + Write-through                                     │
│     ┌───────────────────────────────────────────────────────────────────┐  │
│     │  # On like                                                         │  │
│     │  db.execute("UPDATE tweets SET like_count = like_count + 1")      │  │
│     │  redis.hincrby(f"tweet:{tweet_id}", "like_count", 1)              │  │
│     │                                                                     │  │
│     │  # TTL ensures eventual consistency even if write-through fails   │  │
│     │  redis.expire(f"tweet:{tweet_id}", 3600)  # 1 hour                │  │
│     └───────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Cache Sizing

| Cache Type | Items | Size per Item | Total Size | Nodes (64GB each) |
|------------|-------|---------------|------------|-------------------|
| Timeline | 200M users | 8 KB | 1.6 TB | 25 nodes |
| Tweets (hot) | 100M tweets | 500 bytes | 50 GB | 1 node |
| Users (hot) | 50M users | 2 KB | 100 GB | 2 nodes |
| **Total** | | | **~1.8 TB** | **28 nodes** |

---

# Deep Dive 3: Social Graph Storage

## The Challenge

- 500M users
- 100B follow relationships
- Need fast: "Who do I follow?", "Who follows me?", "Do I follow X?"
- Graph traversal for suggestions: "Friends of friends"

## Storage Options Compared

| Storage | Pros | Cons | Best For |
|---------|------|------|----------|
| MySQL | ACID, familiar | Slow for graph traversal | Simple queries |
| Redis | Fast lookups | Memory expensive | Hot path caching |
| Neo4j | Native graph queries | Expensive at scale | Complex traversals |
| **Hybrid** | Best of all | Complexity | Production systems |

## Hybrid Approach

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      SOCIAL GRAPH STORAGE ARCHITECTURE                       │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌─────────────────┐
                              │   API Server    │
                              └────────┬────────┘
                                       │
              ┌────────────────────────┼────────────────────────┐
              │                        │                        │
              ▼                        ▼                        ▼
    ┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
    │   Redis Cache   │      │  MySQL Sharded  │      │     Neo4j       │
    │   (Hot Path)    │      │  (Source Truth) │      │  (Suggestions)  │
    └─────────────────┘      └─────────────────┘      └─────────────────┘
              │                        │                        │
              │                        │                        │
    ┌─────────┴─────────┐    ┌────────┴────────┐     ┌─────────┴─────────┐
    │                   │    │                 │     │                   │
    │ • follows:{uid}   │    │ • follows table │     │ • 2-hop queries   │
    │   (set of IDs)    │    │   (sharded by   │     │ • Path finding    │
    │ • followers:{uid} │    │    follower_id) │     │ • Clusters        │
    │   (set of IDs)    │    │                 │     │                   │
    │ • follow_count    │    │ • Consistency   │     │ • "Who to follow" │
    │                   │    │ • Durability    │     │   recommendations │
    │ Queries:          │    │                 │     │                   │
    │ • SISMEMBER O(1)  │    │                 │     │                   │
    │ • SMEMBERS O(n)   │    │                 │     │                   │
    └───────────────────┘    └─────────────────┘     └───────────────────┘

    Query Routing:
    ──────────────
    
    "Do I follow user X?" → Redis SISMEMBER (O(1), <1ms)
    "Get my following list" → Redis SMEMBERS or MySQL (depending on size)
    "Get followers of celebrity" → MySQL with pagination
    "Who should I follow?" → Neo4j graph traversal
```

## Redis Social Graph Structure

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    REDIS SOCIAL GRAPH STRUCTURE                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  For each user, we store TWO sets:                                          │
│                                                                              │
│  1. following:{user_id} - Users this person follows                         │
│     SADD following:12345 "67890" "11111" "22222"                           │
│                                                                              │
│  2. followers:{user_id} - Users who follow this person                      │
│     SADD followers:12345 "33333" "44444" "55555"                           │
│                                                                              │
│  Operations:                                                                 │
│  ───────────                                                                │
│  # Follow user                                                               │
│  SADD following:123 "456"    # I now follow user 456                        │
│  SADD followers:456 "123"    # User 456 has me as follower                  │
│                                                                              │
│  # Unfollow                                                                  │
│  SREM following:123 "456"                                                   │
│  SREM followers:456 "123"                                                   │
│                                                                              │
│  # Check if following                                                        │
│  SISMEMBER following:123 "456"  → 1 (yes) or 0 (no)                        │
│                                                                              │
│  # Get all following (for small accounts)                                   │
│  SMEMBERS following:123                                                     │
│                                                                              │
│  # Get following count                                                       │
│  SCARD following:123                                                        │
│                                                                              │
│  Memory per user:                                                            │
│  ─────────────────                                                          │
│  Average: 200 following + 200 followers = 400 IDs                           │
│  Size: 400 × 8 bytes = 3.2 KB per user                                     │
│  Total: 500M users × 3.2 KB = 1.6 TB                                       │
│                                                                              │
│  Celebrity optimization:                                                     │
│  ───────────────────────                                                    │
│  Don't cache followers set for users with >100K followers                  │
│  Query MySQL directly with pagination for celebrity followers              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

# Deep Dive 4: Media Storage & CDN

## Media Challenge at Scale

- 30% of tweets have media
- 150M media uploads/day
- Average image: 500KB, Average video: 5MB
- Need global low-latency delivery

## Media Pipeline

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MEDIA UPLOAD PIPELINE                                │
└─────────────────────────────────────────────────────────────────────────────┘

  Client                API              Media Service           S3 / CDN
    │                    │                    │                      │
    │ 1. Init Upload     │                    │                      │
    ├───────────────────►│                    │                      │
    │                    │ Generate media_id  │                      │
    │                    │ Get presigned URL  │                      │
    │                    ├───────────────────►│                      │
    │                    │                    │ Create presigned URL │
    │                    │                    ├─────────────────────►│
    │                    │                    │◄─────────────────────┤
    │                    │◄───────────────────┤                      │
    │◄───────────────────┤                    │                      │
    │                    │                    │                      │
    │ 2. Upload to S3    │                    │                      │
    │    (Direct)        │                    │                      │
    ├─────────────────────────────────────────────────────────────►│
    │                    │                    │                      │
    │ 3. Finalize        │                    │                      │
    ├───────────────────►│                    │                      │
    │                    │ Trigger processing │                      │
    │                    ├───────────────────►│                      │
    │                    │                    │                      │
    │                    │                    │ ┌──────────────────┐ │
    │                    │                    │ │ Async Processing │ │
    │                    │                    │ │ • Resize images  │ │
    │                    │                    │ │ • Generate thumbs│ │
    │                    │                    │ │ • Transcode video│ │
    │                    │                    │ │ • Create variants│ │
    │                    │                    │ └────────┬─────────┘ │
    │                    │                    │          │           │
    │                    │                    │          ▼           │
    │                    │                    │    Store variants   │
    │                    │                    │    in S3             │
    │                    │                    │          │           │
    │                    │                    │          ▼           │
    │                    │                    │    Invalidate CDN   │
    │                    │                    │                      │
    │◄───────────────────┤                    │                      │
    │ media_id returned  │                    │                      │
```

## CDN Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           CDN ARCHITECTURE                                   │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌─────────────────┐
                              │     Client      │
                              │  (San Francisco)│
                              └────────┬────────┘
                                       │
                                       │ Request: cdn.twitter.com/media/abc.jpg
                                       ▼
                              ┌─────────────────┐
                              │   CDN Edge      │
                              │   (SF PoP)      │
                              └────────┬────────┘
                                       │
                          ┌────────────┴────────────┐
                          │                         │
                    Cache HIT?                 Cache MISS
                          │                         │
                          ▼                         ▼
                    Return cached            ┌─────────────────┐
                    (< 10ms)                │   Origin Shield  │
                                            │   (US-West)      │
                                            └────────┬─────────┘
                                                     │
                                         ┌───────────┴───────────┐
                                         │                       │
                                   Cache HIT?               Cache MISS
                                         │                       │
                                         ▼                       ▼
                                   Return cached          ┌─────────────┐
                                   (< 50ms)              │     S3      │
                                                         │  (Origin)   │
                                                         └─────────────┘

  CDN Configuration:
  ──────────────────
  • Edge locations: 200+ globally
  • Cache TTL: 1 year (immutable content)
  • Origin Shield: Reduce origin load
  • Signed URLs: Prevent hotlinking
  
  URL Structure:
  ──────────────
  https://cdn.twitter.com/media/{media_id}/{variant}.{ext}
  
  Variants:
  • thumb_150x150.jpg   (profile pics, previews)
  • small_680x.jpg      (mobile timeline)
  • medium_1200x.jpg    (desktop timeline)
  • large_2048x.jpg     (full view)
  • orig.jpg            (original upload)
```

## Performance Impact

| Metric | Before CDN | After CDN | Improvement |
|--------|------------|-----------|-------------|
| Image load (same region) | 200ms | 20ms | 10x |
| Image load (cross-region) | 800ms | 50ms | 16x |
| Video start time | 3s | 500ms | 6x |
| Origin bandwidth | 100 Gbps | 5 Gbps | 20x |
| Monthly CDN cost | N/A | ~$50K | Worth it |

---

# Deep Dive 5: Search & Trending

## Search Requirements

- Full-text search on tweet content
- Real-time indexing (< 10 second delay)
- Relevance ranking (engagement, recency)
- Hashtag and mention search
- User search

## Elasticsearch Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ELASTICSEARCH ARCHITECTURE                              │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌─────────────────┐
                              │   Tweet Posted  │
                              └────────┬────────┘
                                       │
                    ┌──────────────────┴──────────────────┐
                    │                                      │
                    ▼                                      ▼
           ┌─────────────────┐                   ┌─────────────────┐
           │   MySQL (SoT)   │                   │     Kafka       │
           └─────────────────┘                   └────────┬────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │  Search Indexer │
                                                 │    (Consumer)   │
                                                 └────────┬────────┘
                                                          │
                                                          ▼
           ┌──────────────────────────────────────────────────────────┐
           │                  Elasticsearch Cluster                    │
           │  ┌─────────────────────────────────────────────────────┐ │
           │  │                    tweets index                      │ │
           │  │  • 10 shards (by tweet_id hash)                     │ │
           │  │  • 2 replicas per shard                             │ │
           │  │  • 30-day retention (older → cold storage)          │ │
           │  └─────────────────────────────────────────────────────┘ │
           │  ┌─────────────────────────────────────────────────────┐ │
           │  │                    users index                       │ │
           │  │  • 3 shards                                         │ │
           │  │  • 2 replicas                                       │ │
           │  └─────────────────────────────────────────────────────┘ │
           └──────────────────────────────────────────────────────────┘

  Tweet Document Schema:
  ───────────────────────
  {
    "tweet_id": "1456789012345678901",
    "author_id": "1234567890123456789",
    "author_username": "johndoe",
    "author_verified": false,
    "content": "Learning #programming is so rewarding!",
    "hashtags": ["programming"],
    "mentions": [],
    "like_count": 245,
    "retweet_count": 56,
    "created_at": "2024-06-20T15:00:00Z",
    "lang": "en"
  }

  Scoring Function:
  ─────────────────
  score = text_relevance * 0.4
        + recency_decay(created_at) * 0.3
        + log(like_count + 1) * 0.2
        + log(retweet_count + 1) * 0.1
        + (author_verified ? 0.1 : 0)
```

## Trending Topics Algorithm

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      TRENDING TOPICS ALGORITHM                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Goal: Find topics with unusual velocity (rate of increase)                 │
│  NOT just most popular (would always show #music, #sports)                  │
│                                                                              │
│  Algorithm: Velocity-based trending                                          │
│                                                                              │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                                                                        │  │
│  │  For each hashtag/topic:                                              │  │
│  │                                                                        │  │
│  │  current_count = tweets with hashtag in last 10 minutes               │  │
│  │  baseline_count = average tweets per 10 min over last 7 days          │  │
│  │                                                                        │  │
│  │  velocity = current_count / max(baseline_count, 1)                    │  │
│  │                                                                        │  │
│  │  # A velocity of 5 means 5x more tweets than normal                   │  │
│  │  # Even a small topic with 100 tweets can trend if baseline is 10     │  │
│  │                                                                        │  │
│  │  trending_score = velocity * log(current_count + 1)                   │  │
│  │                                                                        │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  Example:                                                                    │
│  ─────────                                                                  │
│  #WorldCup                                                                   │
│    current: 50,000 tweets/10min                                             │
│    baseline: 10,000 tweets/10min                                            │
│    velocity: 5x                                                              │
│    score: 5 * log(50001) = 5 * 4.7 = 23.5                                  │
│                                                                              │
│  #NewStartup                                                                 │
│    current: 500 tweets/10min                                                │
│    baseline: 10 tweets/10min                                                │
│    velocity: 50x                                                             │
│    score: 50 * log(501) = 50 * 2.7 = 135  ← HIGHER (more unusual spike)    │
│                                                                              │
│  Storage: Redis Sorted Sets with TTL                                        │
│  ───────────────────────────────────                                        │
│  ZADD trending:global {score} "#NewStartup"                                 │
│  ZREVRANGE trending:global 0 9  # Top 10 trending                          │
│  EXPIRE trending:global 600     # Recalculate every 10 min                 │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

# Deep Dive 6: Database Sharding

## Sharding Strategy

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         DATABASE SHARDING STRATEGY                           │
└─────────────────────────────────────────────────────────────────────────────┘

  Table          │ Shard Key      │ Strategy       │ Reasoning
  ───────────────┼────────────────┼────────────────┼─────────────────────────
  tweets         │ tweet_id       │ Range-based    │ Time-sorted IDs, easy
                 │                │ (by time)      │ archival of old data
  ───────────────┼────────────────┼────────────────┼─────────────────────────
  users          │ user_id        │ Hash-based     │ Even distribution,
                 │                │ (consistent)   │ no hot spots
  ───────────────┼────────────────┼────────────────┼─────────────────────────
  follows        │ follower_id    │ Hash-based     │ "Who do I follow" is
                 │                │                │ most common query
  ───────────────┼────────────────┼────────────────┼─────────────────────────
  likes          │ user_id        │ Hash-based     │ "My likes" is common
  ───────────────┼────────────────┼────────────────┼─────────────────────────
  timelines      │ user_id        │ Hash-based     │ One timeline per user
                 │ (Redis)        │                │

  Sharding Architecture:
  ──────────────────────

                              ┌─────────────────┐
                              │   Application   │
                              └────────┬────────┘
                                       │
                                       ▼
                              ┌─────────────────┐
                              │  Shard Router   │
                              │   (Vitess)      │
                              └────────┬────────┘
                                       │
           ┌───────────────────────────┼───────────────────────────┐
           │               │           │           │               │
           ▼               ▼           ▼           ▼               ▼
    ┌───────────┐   ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐
    │  Shard 0  │   │  Shard 1  │ │  Shard 2  │ │  Shard 3  │ │  Shard N  │
    │  Primary  │   │  Primary  │ │  Primary  │ │  Primary  │ │  Primary  │
    └─────┬─────┘   └─────┬─────┘ └─────┬─────┘ └─────┬─────┘ └─────┬─────┘
          │               │             │             │             │
          ▼               ▼             ▼             ▼             ▼
    ┌───────────┐   ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐
    │  Replica  │   │  Replica  │ │  Replica  │ │  Replica  │ │  Replica  │
    │  Replica  │   │  Replica  │ │  Replica  │ │  Replica  │ │  Replica  │
    └───────────┘   └───────────┘ └───────────┘ └───────────┘ └───────────┘

  Shard Selection:
  ─────────────────
  shard_id = hash(shard_key) % num_shards
  
  # For tweets (range-based by time in snowflake ID):
  shard_id = extract_timestamp(tweet_id) / time_range_per_shard
```

## Cross-Shard Query Handling

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    HANDLING CROSS-SHARD QUERIES                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Problem: "Get all tweets liked by user X"                                  │
│  • Likes sharded by user_id ✓                                               │
│  • But tweets are on different shards based on tweet_id                     │
│                                                                              │
│  Solution: Scatter-Gather Pattern                                            │
│                                                                              │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                                                                        │  │
│  │  1. Get tweet IDs from likes shard (single shard, fast)               │  │
│  │     SELECT tweet_id FROM likes                                        │  │
│  │     WHERE user_id = 12345                                             │  │
│  │     ORDER BY created_at DESC LIMIT 20                                 │  │
│  │                                                                        │  │
│  │  2. Group tweet IDs by their shard                                    │  │
│  │     shard_0_ids = [id1, id5, id9]                                     │  │
│  │     shard_1_ids = [id2, id6]                                          │  │
│  │     shard_2_ids = [id3, id7, id8]                                     │  │
│  │     ...                                                                │  │
│  │                                                                        │  │
│  │  3. Parallel fetch from each shard                                    │  │
│  │     results = await asyncio.gather(                                   │  │
│  │         fetch_tweets(shard_0, shard_0_ids),                          │  │
│  │         fetch_tweets(shard_1, shard_1_ids),                          │  │
│  │         fetch_tweets(shard_2, shard_2_ids),                          │  │
│  │     )                                                                  │  │
│  │                                                                        │  │
│  │  4. Merge and return                                                  │  │
│  │     return sorted(flatten(results), key=lambda t: t.created_at)      │  │
│  │                                                                        │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  Latency: max(shard_latencies) + merge_time ≈ 20ms (parallel)              │
│  vs sequential: sum(shard_latencies) ≈ 100ms                               │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

# Summary: Architecture Improvements

## Before vs After Comparison

| Component | V1 (Naive) | Optimized | Improvement |
|-----------|------------|-----------|-------------|
| Timeline Generation | Pull on read | Hybrid fan-out | 50x faster reads |
| Timeline Storage | Computed each time | Redis Sorted Sets | <10ms reads |
| Tweet Storage | Single MySQL | Sharded MySQL + Cache | 10x capacity |
| Social Graph | MySQL only | MySQL + Redis + Neo4j | O(1) lookups |
| Media Delivery | Direct from storage | S3 + CDN | Global <50ms |
| Search | MySQL LIKE | Elasticsearch | Full-text, relevance |
| Async Processing | None | Kafka + Workers | Non-blocking writes |

## Final Performance Metrics

| Metric | V1 | Optimized | Target | Status |
|--------|----|-----------|----|--------|
| Timeline P50 | 800ms | 15ms | 30ms | ✅ |
| Timeline P99 | 5000ms | 80ms | 100ms | ✅ |
| Post Tweet P99 | 200ms | 150ms | 200ms | ✅ |
| Search P99 | 2000ms | 250ms | 300ms | ✅ |
| Concurrent Users | 50K | 2M | 1M | ✅ |
| Availability | 99% | 99.99% | 99.99% | ✅ |

---

**[Next: Final HLD →](05-final-hld.md)**












