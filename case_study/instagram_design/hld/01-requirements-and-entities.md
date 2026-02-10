# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Post Photo/Video | Users can upload photos and short videos with captions and hashtags |
| FR-02 | News Feed | Users see posts from followed accounts in a personalized feed |
| FR-03 | Follow/Unfollow | Users can follow and unfollow other users |
| FR-04 | Like Post | Users can like/unlike posts |
| FR-05 | Comment on Post | Users can comment on posts and reply to comments |
| FR-06 | Search Users | Search for users by username or display name |
| FR-07 | Search Hashtags | Search for posts by hashtags |
| FR-08 | User Profile | View user's profile with their posts grid, follower/following counts |
| FR-09 | Explore/Discover | Explore trending and recommended content |
| FR-10 | Notifications | Notify users of likes, comments, follows, and mentions |
| FR-11 | Stories | Ephemeral content that disappears after 24 hours (out of scope for deep dive) |
| FR-12 | Direct Messages | Private messaging between users (out of scope for this HLD) |

### Priority Matrix

```
                        IMPACT
                    Low         High
                ┌───────────┬───────────┐
           High │  FR-10    │  FR-01    │
                │  FR-11    │  FR-02    │
     FREQUENCY  │           │  FR-03    │
                ├───────────┼───────────┤
           Low  │  FR-12    │  FR-04    │
                │  FR-09    │  FR-05    │
                │           │  FR-06    │
                └───────────┴───────────┘
```

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.99% (52 min downtime/year) | Social platforms must be always accessible; downtime = user churn |
| **Latency - Feed** | P99 < 200ms | Feed is the most frequent operation; slow feeds drive users away |
| **Latency - Upload** | P99 < 500ms (ack) | Users expect quick upload acknowledgment; processing can be async |
| **Throughput - Read** | 200K+ requests/sec | Read-heavy workload (500:1 read-to-write ratio for feed) |
| **Throughput - Write** | 5K+ posts/sec | Peak during events, holidays |
| **Consistency** | Eventual (feed), Strong (writes) | Feed can be slightly stale; post creation must be durable |
| **Scalability** | Horizontal scaling to 500M DAU | Must handle 10x traffic spikes during viral events |
| **Data Durability** | 99.999999999% (11 nines) | No media or post should ever be lost once acknowledged |
| **Media Storage** | Petabytes of images/videos | Must handle ~200 TB/day of new media uploads |
| **Global Reach** | < 300ms globally | CDN required; users are worldwide |

### CAP Theorem Trade-offs

```
                         Consistency
                              ▲
                             /│\
                            / │ \
                           /  │  \
                          /   │   \
                         /    │    \
                        / Post│     \
                       / Upload│     \
                      /        │       \
                     ◄─────────┼────────►
              Availability     │    Partition
                              │    Tolerance
                         Feed Reads
                         + Likes

    Post Uploads: CP (Consistent + Partition Tolerant)
    - Strong consistency for media writes
    - Sacrifice some availability during partitions

    Feed Reads / Likes: AP (Available + Partition Tolerant)
    - High availability is critical for engagement
    - Accept eventual consistency (stale feed, like count lag OK)
```

---

## 3. Scale Estimation

### User Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Total Users | 1 billion | Given |
| DAU | 500 million | 50% of total |
| Concurrent Users (peak) | 50 million | 10% of DAU |
| Avg session duration | 25 minutes | Industry average |

### Post Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| New posts/day | 100 million | Mix of photos and videos |
| Photos/day | 80 million | 80% of posts are photos |
| Videos/day | 20 million | 20% of posts are short videos |
| Avg image size (original) | 5 MB | High-res smartphone photos |
| Avg image size (stored, multi-res) | 8 MB | Original + 4 resolutions |
| Avg video size | 50 MB | 15-60 second clips |
| Likes/day | 5 billion | ~10 likes per active user per day |
| Comments/day | 500 million | ~1 comment per active user per day |

### Storage Estimation

| Data Type | Daily Growth | Annual Growth |
|-----------|-------------|---------------|
| Photo storage | 80M × 8 MB = 640 TB | ~230 PB |
| Video storage | 20M × 50 MB = 1 PB | ~365 PB |
| Post metadata | 100M × 1 KB = 100 GB | ~36 TB |
| User data | Negligible growth | ~500 GB total |
| Social graph | ~100 GB/day | ~36 TB |
| **Total daily** | **~1.6 PB** | **~595 PB** |

### Throughput Estimation

| Operation | QPS (avg) | QPS (peak) |
|-----------|-----------|------------|
| Feed reads | 60,000 | 200,000 |
| Post uploads | 1,200 | 5,000 |
| Likes | 58,000 | 150,000 |
| Comments | 5,800 | 20,000 |
| Follow actions | 2,300 | 10,000 |
| Search queries | 12,000 | 50,000 |

### Bandwidth Estimation

| Direction | Calculation | Bandwidth |
|-----------|-------------|-----------|
| Ingress (uploads) | 1,200 posts/sec × 5 MB avg | ~6 GB/s |
| Egress (feed reads) | 200K req/sec × 10 images × 200 KB | ~400 GB/s |
| **CDN offload** | 95% of egress | ~380 GB/s via CDN |
| **Origin egress** | 5% of egress | ~20 GB/s |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
    │              │ 1     N │              │ 1     N │              │
    │     User     │────────►│     Post     │────────►│    Media     │
    │              │ creates │              │ has     │              │
    └──────┬───────┘         └──────┬───────┘         └──────────────┘
           │                        │
           │ N                      │ 1
           │     ┌──────────────┐   │         ┌──────────────┐
           │  M  │              │   │  N      │              │
           ├────►│    Follow    │   ├────────►│     Like     │
           │     │  (junction)  │   │         │              │
           │     └──────────────┘   │         └──────────────┘
           │                        │
           │                        │ 1
           │     ┌──────────────┐   │         ┌──────────────┐
           │  N  │              │   │  N      │              │
           ├────►│  Notification│   ├────────►│   Comment    │
           │     │              │   │         │              │
           │     └──────────────┘   │         └──────┬───────┘
           │                        │                 │
           │     ┌──────────────┐   │         ┌──────┴───────┐
           │  N  │              │   │         │              │
           └────►│    Feed      │   │         │    Reply     │
                 │   (cache)    │   │         │  (self-ref)  │
                 └──────────────┘   │         └──────────────┘
                                    │
                                    │ N     M
                                    │         ┌──────────────┐
                                    └────────►│   Hashtag    │
                                              │              │
                                              └──────────────┘
```

### Entity: User

| Field | Type | Description |
|-------|------|-------------|
| user_id | UUID (PK) | Unique identifier |
| username | VARCHAR(30) | Unique handle (@username) |
| display_name | VARCHAR(100) | Display name |
| email | VARCHAR(255) | Email address (unique) |
| password_hash | VARCHAR(255) | Bcrypt hashed password |
| bio | VARCHAR(500) | User biography |
| profile_pic_url | VARCHAR(500) | URL to profile picture on CDN |
| follower_count | BIGINT | Denormalized follower count |
| following_count | BIGINT | Denormalized following count |
| post_count | BIGINT | Denormalized post count |
| is_verified | BOOLEAN | Blue checkmark status |
| is_private | BOOLEAN | Private account flag |
| created_at | TIMESTAMP | Account creation time |
| updated_at | TIMESTAMP | Last update time |

```json
{
  "user_id": "usr_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "username": "john_doe",
  "display_name": "John Doe",
  "email": "john@example.com",
  "bio": "Photography enthusiast 📸",
  "profile_pic_url": "https://cdn.example.com/profiles/usr_a1b2c3d4.jpg",
  "follower_count": 1250,
  "following_count": 340,
  "post_count": 87,
  "is_verified": false,
  "is_private": false,
  "created_at": "2023-06-15T10:30:00Z"
}
```

### Entity: Post

| Field | Type | Description |
|-------|------|-------------|
| post_id | UUID (PK) | Unique identifier |
| user_id | UUID (FK) | Author of the post |
| caption | VARCHAR(2200) | Post caption text |
| location | VARCHAR(255) | Optional location tag |
| like_count | BIGINT | Denormalized like count |
| comment_count | BIGINT | Denormalized comment count |
| is_archived | BOOLEAN | Archived by user |
| created_at | TIMESTAMP | Post creation time |

```json
{
  "post_id": "post_x1y2z3-a4b5-c6d7-e8f9-012345678901",
  "user_id": "usr_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "caption": "Beautiful sunset at the beach! 🌅 #sunset #beach #photography",
  "location": "Santa Monica, CA",
  "like_count": 342,
  "comment_count": 28,
  "is_archived": false,
  "created_at": "2024-06-20T18:45:00Z"
}
```

### Entity: Media

| Field | Type | Description |
|-------|------|-------------|
| media_id | UUID (PK) | Unique identifier |
| post_id | UUID (FK) | Associated post |
| media_type | ENUM | 'IMAGE', 'VIDEO' |
| original_url | VARCHAR(500) | Original resolution URL |
| thumbnail_url | VARCHAR(500) | Thumbnail URL (150x150) |
| standard_url | VARCHAR(500) | Standard resolution URL (640x640) |
| high_res_url | VARCHAR(500) | High resolution URL (1080x1080) |
| width | INT | Original width in pixels |
| height | INT | Original height in pixels |
| file_size_bytes | BIGINT | Original file size |
| duration_ms | INT | Video duration (null for images) |
| order_index | SMALLINT | Order in carousel (0-indexed) |
| created_at | TIMESTAMP | Upload time |

```json
{
  "media_id": "med_p1q2r3-s4t5-u6v7-w8x9-yz0123456789",
  "post_id": "post_x1y2z3-a4b5-c6d7-e8f9-012345678901",
  "media_type": "IMAGE",
  "original_url": "https://cdn.example.com/media/orig/med_p1q2r3.jpg",
  "thumbnail_url": "https://cdn.example.com/media/thumb/med_p1q2r3.jpg",
  "standard_url": "https://cdn.example.com/media/std/med_p1q2r3.jpg",
  "high_res_url": "https://cdn.example.com/media/hires/med_p1q2r3.jpg",
  "width": 4032,
  "height": 3024,
  "file_size_bytes": 4521984,
  "duration_ms": null,
  "order_index": 0,
  "created_at": "2024-06-20T18:45:00Z"
}
```

### Entity: Follow

| Field | Type | Description |
|-------|------|-------------|
| follower_id | UUID (FK) | User who follows |
| followee_id | UUID (FK) | User being followed |
| created_at | TIMESTAMP | Follow time |
| PRIMARY KEY | (follower_id, followee_id) | Composite key |

```json
{
  "follower_id": "usr_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "followee_id": "usr_f9e8d7c6-b5a4-3210-9876-fedcba654321",
  "created_at": "2024-01-10T14:22:00Z"
}
```

### Entity: Like

| Field | Type | Description |
|-------|------|-------------|
| user_id | UUID (FK) | User who liked |
| post_id | UUID (FK) | Post that was liked |
| created_at | TIMESTAMP | Like time |
| PRIMARY KEY | (user_id, post_id) | Composite key |

```json
{
  "user_id": "usr_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "post_id": "post_x1y2z3-a4b5-c6d7-e8f9-012345678901",
  "created_at": "2024-06-20T19:00:00Z"
}
```

### Entity: Comment

| Field | Type | Description |
|-------|------|-------------|
| comment_id | UUID (PK) | Unique identifier |
| post_id | UUID (FK) | Post being commented on |
| user_id | UUID (FK) | Author of comment |
| parent_comment_id | UUID (FK, nullable) | For threaded replies |
| text | VARCHAR(1000) | Comment text |
| like_count | BIGINT | Denormalized like count |
| created_at | TIMESTAMP | Comment time |

```json
{
  "comment_id": "cmt_m1n2o3-p4q5-r6s7-t8u9-vw0123456789",
  "post_id": "post_x1y2z3-a4b5-c6d7-e8f9-012345678901",
  "user_id": "usr_f9e8d7c6-b5a4-3210-9876-fedcba654321",
  "parent_comment_id": null,
  "text": "Stunning photo! 😍",
  "like_count": 5,
  "created_at": "2024-06-20T19:15:00Z"
}
```

### Entity: Hashtag

| Field | Type | Description |
|-------|------|-------------|
| hashtag_id | UUID (PK) | Unique identifier |
| tag | VARCHAR(100) | Hashtag text (lowercase, no #) |
| post_count | BIGINT | Denormalized count of posts using this tag |

```json
{
  "hashtag_id": "tag_h1i2j3-k4l5-m6n7-o8p9-qr0123456789",
  "tag": "sunset",
  "post_count": 15420000
}
```

### Entity: PostHashtag (Junction)

| Field | Type | Description |
|-------|------|-------------|
| post_id | UUID (FK) | Post ID |
| hashtag_id | UUID (FK) | Hashtag ID |
| PRIMARY KEY | (post_id, hashtag_id) | Composite key |

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| User → Post | One-to-Many | A user creates many posts |
| Post → Media | One-to-Many | A post can have up to 10 media items (carousel) |
| User → Follow → User | Many-to-Many | Users follow each other via junction table |
| User → Like → Post | Many-to-Many | Users like posts via junction table |
| Post → Comment | One-to-Many | A post has many comments |
| Comment → Comment | Self-referential | Threaded replies via parent_comment_id |
| Post → Hashtag | Many-to-Many | Posts tagged with hashtags via junction table |
| User → Notification | One-to-Many | A user receives many notifications |

---

**Next** → [🔄 API Design](02-api-design.md)
