# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Post Tweet | Users can post text tweets (max 280 chars) with optional media attachments |
| FR-02 | Delete Tweet | Users can delete their own tweets |
| FR-03 | Like Tweet | Users can like/unlike tweets |
| FR-04 | Retweet | Users can retweet (share) other users' tweets |
| FR-05 | Reply to Tweet | Users can reply to tweets, creating threaded conversations |
| FR-06 | Follow User | Users can follow/unfollow other users |
| FR-07 | Home Timeline | Users see tweets from accounts they follow, in reverse chronological order |
| FR-08 | User Profile | View user's profile with their tweets, followers, following count |
| FR-09 | Search Tweets | Full-text search across all public tweets |
| FR-10 | Trending Topics | Show trending hashtags and topics |
| FR-11 | Notifications | Notify users of likes, retweets, follows, and mentions |
| FR-12 | Direct Messages | Private messaging between users (out of scope for this HLD) |

### Priority Matrix

```
                        IMPACT
                    Low         High
                ┌───────────┬───────────┐
           High │  FR-11    │  FR-01    │
                │  FR-10    │  FR-07    │
     FREQUENCY  │           │  FR-06    │
                ├───────────┼───────────┤
           Low  │  FR-12    │  FR-02    │
                │  FR-08    │  FR-03    │
                │           │  FR-04    │
                └───────────┴───────────┘
```

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.99% (52 min downtime/year) | Social networks must be always accessible; users expect instant access |
| **Latency - Timeline** | P99 < 100ms | Timeline is the most frequent operation; slow timelines = user churn |
| **Latency - Post Tweet** | P99 < 200ms | Users expect immediate feedback when posting |
| **Throughput - Read** | 100K+ requests/sec | Read-heavy workload (100:1 read-to-write ratio) |
| **Throughput - Write** | 10K+ tweets/sec | Peak during major events (elections, sports finals) |
| **Consistency** | Eventual (timeline), Strong (writes) | Timeline can be slightly stale; tweet must be durably stored |
| **Scalability** | Horizontal scaling | Must handle 10x traffic spikes during viral events |
| **Data Durability** | 99.999999999% (11 nines) | No tweet should ever be lost once acknowledged |
| **Partition Tolerance** | Required | System must work despite network partitions |

### CAP Theorem Trade-offs

```
                         Consistency
                              ▲
                             /│\
                            / │ \
                           /  │  \
                          /   │   \
                         /    │    \
                        / Tweet│     \
                       /  Posts│      \
                      /        │       \
                     ◄─────────┼────────►
              Availability     │    Partition
                              │    Tolerance
                         Timeline
                          Reads

    Tweet Posts: CP (Consistent + Partition Tolerant)
    - Strong consistency for writes
    - Sacrifice some availability during partitions

    Timeline Reads: AP (Available + Partition Tolerant)  
    - High availability is critical
    - Accept eventual consistency (stale data OK)
```

---

## 3. Scale Estimation

### User Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Total Users | 500 million | Given |
| DAU | 200 million | 40% of total |
| Concurrent Users (peak) | 20 million | 10% of DAU |
| Avg session duration | 30 minutes | Industry average |

### Tweet Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Tweets/day | 500 million | 2.5 tweets per active user |
| Tweets/second (avg) | 5,800 | 500M / 86,400 |
| Tweets/second (peak) | 150,000 | 25x average during events |
| Tweet size (avg) | 500 bytes | 280 chars + metadata |
| Tweet storage/day | 250 GB | 500M × 500 bytes |
| Tweet storage/year | 90 TB | 250 GB × 365 |

### Timeline Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Timeline reads/day | 10 billion | 50 reads per active user |
| Timeline reads/second (avg) | 115,000 | 10B / 86,400 |
| Timeline reads/second (peak) | 500,000 | During viral events |
| Tweets per timeline | 200 | Last 200 tweets shown |
| Timeline size (cached) | 8 KB | 200 × 40 bytes (tweet IDs) |

### Follow Graph Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Average followers | 200 | Median is ~50 |
| Celebrity users (>1M) | 50,000 | Power law distribution |
| Max followers | 100 million | Top celebrities |
| Follow relationships | 100 billion | 500M users × 200 avg |
| Follow graph size | 800 GB | 100B × 8 bytes per edge |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        ENTITY RELATIONSHIP DIAGRAM                           │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
    │              │         │              │         │              │
    │    USER      │────────►│   FOLLOW     │◄────────│    USER      │
    │              │ follower│              │ followee│  (same table)│
    │   user_id    │         │ follower_id  │         │              │
    │   username   │         │ followee_id  │         │              │
    │   email      │         │ created_at   │         │              │
    │   ...        │         │              │         │              │
    └──────┬───────┘         └──────────────┘         └──────────────┘
           │
           │ 1:N (author)
           ▼
    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
    │              │         │              │         │              │
    │    TWEET     │◄────────│    LIKE      │────────►│    USER      │
    │              │ tweet   │              │ user    │              │
    │   tweet_id   │         │  tweet_id    │         │              │
    │   author_id  │         │  user_id     │         │              │
    │   content    │         │  created_at  │         │              │
    │   media_ids  │         │              │         │              │
    │   reply_to   │         └──────────────┘         └──────────────┘
    │   retweet_of │
    │   ...        │         ┌──────────────┐
    └──────┬───────┘         │              │
           │                 │   RETWEET    │
           │                 │              │
           │ 1:N             │  tweet_id    │
           ▼                 │  user_id     │
    ┌──────────────┐         │  created_at  │
    │              │         │              │
    │    MEDIA     │         └──────────────┘
    │              │
    │   media_id   │         ┌──────────────┐
    │   tweet_id   │         │              │
    │   type       │         │   TIMELINE   │
    │   url        │         │   (Cache)    │
    │   ...        │         │              │
    └──────────────┘         │  user_id     │
                             │  tweet_ids[] │
                             │  updated_at  │
                             │              │
                             └──────────────┘

    ┌──────────────┐         ┌──────────────┐
    │              │         │              │
    │   HASHTAG    │◄────────│ TWEET_HASHTAG│────────►┌──────────────┐
    │              │         │              │         │    TWEET     │
    │  hashtag_id  │         │ hashtag_id   │         │              │
    │  tag         │         │ tweet_id     │         └──────────────┘
    │  tweet_count │         │              │
    │              │         └──────────────┘
    └──────────────┘
```

### Relationships Summary

| Relationship | Type | Description |
|--------------|------|-------------|
| User → Tweet | 1:N | A user can author many tweets |
| User → Follow → User | N:M | Users can follow many users, be followed by many |
| User → Like → Tweet | N:M | Users can like many tweets, tweets can have many likes |
| Tweet → Reply → Tweet | N:1 | A tweet can be a reply to one tweet, can have many replies |
| Tweet → Retweet → Tweet | N:1 | A retweet references one original tweet |
| Tweet → Media | 1:N | A tweet can have multiple media attachments (max 4) |
| Tweet → Hashtag | N:M | Tweets can have multiple hashtags, hashtags span tweets |

---

## 5. Entity Schemas

### 5.1 User Entity

```sql
CREATE TABLE users (
    user_id         BIGINT PRIMARY KEY,          -- Snowflake ID
    username        VARCHAR(15) UNIQUE NOT NULL, -- @handle
    display_name    VARCHAR(50) NOT NULL,
    email           VARCHAR(255) UNIQUE NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    bio             VARCHAR(160),
    profile_image   VARCHAR(500),               -- S3 URL
    header_image    VARCHAR(500),               -- S3 URL
    location        VARCHAR(30),
    website         VARCHAR(100),
    birth_date      DATE,
    is_verified     BOOLEAN DEFAULT FALSE,
    is_protected    BOOLEAN DEFAULT FALSE,      -- Private account
    follower_count  INT DEFAULT 0,              -- Denormalized counter
    following_count INT DEFAULT 0,              -- Denormalized counter
    tweet_count     INT DEFAULT 0,              -- Denormalized counter
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    
    INDEX idx_username (username),
    INDEX idx_email (email)
);
```

**Example JSON:**

```json
{
    "user_id": "1234567890123456789",
    "username": "johndoe",
    "display_name": "John Doe",
    "email": "john@example.com",
    "bio": "Software engineer | Coffee enthusiast",
    "profile_image": "https://cdn.twitter.com/profiles/abc123.jpg",
    "header_image": "https://cdn.twitter.com/headers/def456.jpg",
    "location": "San Francisco, CA",
    "website": "https://johndoe.dev",
    "is_verified": false,
    "is_protected": false,
    "follower_count": 1234,
    "following_count": 567,
    "tweet_count": 890,
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-06-20T14:22:00Z"
}
```

### 5.2 Tweet Entity

```sql
CREATE TABLE tweets (
    tweet_id        BIGINT PRIMARY KEY,          -- Snowflake ID (time-sortable)
    author_id       BIGINT NOT NULL,
    content         VARCHAR(280),                -- Can be NULL for retweets
    reply_to_id     BIGINT,                      -- NULL if not a reply
    retweet_of_id   BIGINT,                      -- NULL if not a retweet
    quote_tweet_id  BIGINT,                      -- NULL if not a quote tweet
    like_count      INT DEFAULT 0,               -- Denormalized
    retweet_count   INT DEFAULT 0,               -- Denormalized
    reply_count     INT DEFAULT 0,               -- Denormalized
    view_count      BIGINT DEFAULT 0,            -- Denormalized
    is_deleted      BOOLEAN DEFAULT FALSE,       -- Soft delete
    created_at      TIMESTAMP NOT NULL,
    
    FOREIGN KEY (author_id) REFERENCES users(user_id),
    FOREIGN KEY (reply_to_id) REFERENCES tweets(tweet_id),
    FOREIGN KEY (retweet_of_id) REFERENCES tweets(tweet_id),
    
    INDEX idx_author_created (author_id, created_at DESC),
    INDEX idx_reply_to (reply_to_id),
    INDEX idx_created_at (created_at DESC)
);
```

**Example JSON:**

```json
{
    "tweet_id": "1456789012345678901",
    "author_id": "1234567890123456789",
    "content": "Just shipped a new feature! 🚀 #programming #startup",
    "reply_to_id": null,
    "retweet_of_id": null,
    "quote_tweet_id": null,
    "media": [
        {
            "media_id": "9876543210987654321",
            "type": "image",
            "url": "https://cdn.twitter.com/media/xyz789.jpg",
            "thumbnail_url": "https://cdn.twitter.com/media/xyz789_thumb.jpg",
            "width": 1200,
            "height": 800
        }
    ],
    "hashtags": ["programming", "startup"],
    "mentions": [],
    "like_count": 42,
    "retweet_count": 12,
    "reply_count": 5,
    "view_count": 1500,
    "author": {
        "user_id": "1234567890123456789",
        "username": "johndoe",
        "display_name": "John Doe",
        "profile_image": "https://cdn.twitter.com/profiles/abc123.jpg",
        "is_verified": false
    },
    "created_at": "2024-06-20T16:45:00Z"
}
```

### 5.3 Follow Entity

```sql
CREATE TABLE follows (
    follower_id     BIGINT NOT NULL,
    followee_id     BIGINT NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    
    PRIMARY KEY (follower_id, followee_id),
    FOREIGN KEY (follower_id) REFERENCES users(user_id),
    FOREIGN KEY (followee_id) REFERENCES users(user_id),
    
    INDEX idx_followee (followee_id, created_at DESC),
    INDEX idx_follower (follower_id, created_at DESC)
);
```

**Example JSON:**

```json
{
    "follower_id": "1234567890123456789",
    "followee_id": "9876543210987654321",
    "created_at": "2024-03-10T08:15:00Z"
}
```

### 5.4 Like Entity

```sql
CREATE TABLE likes (
    user_id         BIGINT NOT NULL,
    tweet_id        BIGINT NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    
    PRIMARY KEY (user_id, tweet_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    FOREIGN KEY (tweet_id) REFERENCES tweets(tweet_id),
    
    INDEX idx_tweet (tweet_id, created_at DESC),
    INDEX idx_user (user_id, created_at DESC)
);
```

**Example JSON:**

```json
{
    "user_id": "1234567890123456789",
    "tweet_id": "1456789012345678901",
    "created_at": "2024-06-20T17:00:00Z"
}
```

### 5.5 Media Entity

```sql
CREATE TABLE media (
    media_id        BIGINT PRIMARY KEY,          -- Snowflake ID
    tweet_id        BIGINT NOT NULL,
    uploader_id     BIGINT NOT NULL,
    type            ENUM('image', 'video', 'gif') NOT NULL,
    url             VARCHAR(500) NOT NULL,       -- S3 URL
    thumbnail_url   VARCHAR(500),
    width           INT,
    height          INT,
    duration_ms     INT,                         -- For videos
    file_size       BIGINT,                      -- Bytes
    status          ENUM('processing', 'ready', 'failed') DEFAULT 'processing',
    created_at      TIMESTAMP NOT NULL,
    
    FOREIGN KEY (tweet_id) REFERENCES tweets(tweet_id),
    FOREIGN KEY (uploader_id) REFERENCES users(user_id),
    
    INDEX idx_tweet (tweet_id)
);
```

**Example JSON:**

```json
{
    "media_id": "9876543210987654321",
    "tweet_id": "1456789012345678901",
    "uploader_id": "1234567890123456789",
    "type": "image",
    "url": "https://cdn.twitter.com/media/xyz789.jpg",
    "thumbnail_url": "https://cdn.twitter.com/media/xyz789_thumb.jpg",
    "width": 1200,
    "height": 800,
    "file_size": 245760,
    "status": "ready",
    "created_at": "2024-06-20T16:44:30Z"
}
```

### 5.6 Timeline Cache Structure

```
Timeline is stored in Redis as a Sorted Set per user:

Key: timeline:{user_id}
Score: tweet_created_at (Unix timestamp)
Member: tweet_id

Example:
    ZADD timeline:123456789 1718901900 "tweet_id_1"
    ZADD timeline:123456789 1718901800 "tweet_id_2"
    ZADD timeline:123456789 1718901700 "tweet_id_3"
```

**Example Redis Structure:**

```json
{
    "key": "timeline:1234567890123456789",
    "type": "sorted_set",
    "ttl": 604800,
    "max_size": 800,
    "entries": [
        {"score": 1718901900, "member": "1456789012345678901"},
        {"score": 1718901800, "member": "1456789012345678900"},
        {"score": 1718901700, "member": "1456789012345678899"}
    ]
}
```

### 5.7 Hashtag Entity

```sql
CREATE TABLE hashtags (
    hashtag_id      BIGINT PRIMARY KEY,
    tag             VARCHAR(100) UNIQUE NOT NULL,
    tweet_count     BIGINT DEFAULT 0,            -- Approximate count
    created_at      TIMESTAMP NOT NULL,
    
    INDEX idx_tag (tag),
    INDEX idx_count (tweet_count DESC)
);

CREATE TABLE tweet_hashtags (
    tweet_id        BIGINT NOT NULL,
    hashtag_id      BIGINT NOT NULL,
    
    PRIMARY KEY (tweet_id, hashtag_id),
    FOREIGN KEY (tweet_id) REFERENCES tweets(tweet_id),
    FOREIGN KEY (hashtag_id) REFERENCES hashtags(hashtag_id),
    
    INDEX idx_hashtag (hashtag_id)
);
```

---

## 6. ID Generation Strategy

We use **Snowflake IDs** for all entities. This provides:

1. **Time-sortable**: IDs encode creation time
2. **Globally unique**: No coordination needed
3. **Compact**: 64-bit integer fits in BIGINT

```
┌──────────────────────────────────────────────────────────────────────────┐
│                        SNOWFLAKE ID STRUCTURE (64 bits)                   │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ 0 │        41 bits          │  5 bits  │  5 bits  │   12 bits      │ │
│  │   │     Timestamp (ms)       │ DC ID   │ Worker ID│   Sequence     │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
│                                                                           │
│  Capacity:                                                                │
│  • 41 bits timestamp = 69 years from epoch                               │
│  • 5 bits DC ID = 32 data centers                                        │
│  • 5 bits worker = 32 workers per DC                                     │
│  • 12 bits sequence = 4096 IDs per millisecond per worker               │
│                                                                           │
│  Total: 4096 × 32 × 32 = 4.2 million IDs/ms                             │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Data Partitioning Strategy

### Sharding Key Selection

| Entity | Shard Key | Reasoning |
|--------|-----------|-----------|
| Users | user_id | Even distribution, lookup by ID common |
| Tweets | tweet_id | Time-sorted ID prevents hot shards |
| Follows | follower_id | Queries by follower are most common |
| Likes | user_id | "My likes" queries are common |
| Timeline | user_id | Timeline is always per-user |

### Shard Count Estimation

```
Tweets:
  - 90 TB/year of tweets
  - 16 shards × 2 TB SSD = 32 TB usable
  - Can hold 4 months of data
  - Older data moved to cold storage

Users:
  - 500M users × 2 KB = 1 TB
  - 4 shards sufficient
  - Hot users cached in Redis

Follows:
  - 100B relationships × 16 bytes = 1.6 TB
  - 8 shards
  - Heavy caching for celebrity followers
```

---

## 8. Summary

### Key Design Considerations

| Aspect | Decision | Trade-off |
|--------|----------|-----------|
| Consistency Model | Eventual for timelines, Strong for tweets | Freshness vs Performance |
| ID Generation | Snowflake | Requires time synchronization |
| Denormalization | Counter columns in entities | Storage vs Query speed |
| Soft Delete | is_deleted flag | Query complexity vs Data recovery |
| Timeline Storage | Redis Sorted Sets | Memory cost vs Speed |

### Storage Requirements (Annual)

| Data Type | Size | Notes |
|-----------|------|-------|
| Tweets | 90 TB | Text only, 500M/day |
| Media | 3 PB | 30% tweets have media |
| User Profiles | 1 TB | 500M users |
| Social Graph | 800 GB | Follow relationships |
| Timeline Cache | 1.6 TB | 200M users × 8 KB |
| Indexes | 500 TB | Various secondary indexes |

---

## What's Next?

Now that we understand the requirements and data model, let's design the APIs that will operate on these entities.

**[Next: API Design →](02-api-design.md)**












