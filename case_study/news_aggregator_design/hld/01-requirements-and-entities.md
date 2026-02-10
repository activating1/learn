# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Aggregate News | Collect articles from 50K+ sources (RSS, APIs, web scraping) |
| FR-02 | Personalized Feed | Show a personalized news feed based on user interests and reading history |
| FR-03 | Topic Clustering | Group related articles about the same event/story together |
| FR-04 | Real-time Updates | Deliver breaking news within minutes of publication |
| FR-05 | Search | Full-text search across all articles with relevance ranking |
| FR-06 | Trending Topics | Show currently trending news topics and stories |
| FR-07 | Category Browsing | Browse by categories (Tech, Sports, Business, etc.) |
| FR-08 | Source Management | Add/remove/rank news sources by credibility |
| FR-09 | Deduplication | Detect and merge duplicate/near-duplicate articles |
| FR-10 | User Interests | Allow users to follow topics, sources, and save articles |
| FR-11 | Notifications | Push notifications for breaking news in followed topics |
| FR-12 | Multi-language | Support articles in multiple languages |

### Priority Matrix

```
                        IMPACT
                    Low         High
                ┌───────────┬───────────┐
           High │  FR-11    │  FR-01    │
                │  FR-12    │  FR-02    │
     FREQUENCY  │           │  FR-05    │
                ├───────────┼───────────┤
           Low  │  FR-08    │  FR-03    │
                │  FR-10    │  FR-04    │
                │           │  FR-06    │
                └───────────┴───────────┘
```

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.99% | News must be always accessible; users switch to competitors instantly |
| **Content Freshness** | < 5 minutes | Breaking news must appear quickly; stale news = irrelevant product |
| **Latency - Feed** | P99 < 200ms | Feed is the primary interaction; slow feeds lose users |
| **Latency - Search** | P99 < 300ms | Users expect near-instant search results |
| **Throughput - Read** | 50K+ requests/sec | Read-heavy workload (1000:1 read-to-write) |
| **Throughput - Ingestion** | 60 articles/sec | ~5M articles/day = steady ingestion rate |
| **Deduplication Accuracy** | > 95% precision, > 90% recall | False positives worse than false negatives |
| **Scalability** | Horizontal | Must handle news spikes (elections, disasters = 10x traffic) |
| **Data Retention** | 30 days active, 1 year archive | Balance storage cost with historical access |

### CAP Theorem Trade-offs

```
    Content Ingestion: CP (Consistent + Partition Tolerant)
    - Articles must be durably stored before confirmation
    - No duplicate articles should slip through

    Feed Reads: AP (Available + Partition Tolerant)
    - Feed must always be available
    - Slightly stale feed acceptable during partitions
    - Trending topics can lag by minutes
```

---

## 3. Scale Estimation

### Content Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| News sources | 50,000 | RSS feeds + APIs + scraped sites |
| New articles/day | 5 million | ~100 articles/source avg |
| Avg article size (text) | 5 KB | ~1000 words |
| Avg article size (with metadata) | 10 KB | + title, author, images, tags |
| Unique stories/day | 500K | ~10 articles per unique story (clustering) |
| Articles retained (30 days) | 150 million | 5M × 30 |

### Storage Estimation

| Data Type | Daily Growth | 30-Day Total |
|-----------|-------------|-------------|
| Article text + metadata | 5M × 10 KB = 50 GB | 1.5 TB |
| Article embeddings | 5M × 1 KB = 5 GB | 150 GB |
| User profiles + preferences | Negligible | ~100 GB total |
| Reading history | 100M × 5 reads × 100B = 50 GB | 1.5 TB |
| Search index | ~2x article text = 100 GB | 3 TB |
| **Total (30-day)** | | **~6.3 TB** |

### Throughput Estimation

| Operation | QPS (avg) | QPS (peak) |
|-----------|-----------|------------|
| Feed reads | 23,000 | 80,000 |
| Search queries | 5,800 | 20,000 |
| Article ingestion | 58 | 200 (breaking news) |
| Trending topics | 2,000 | 10,000 |
| User interest updates | 500 | 2,000 |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
    │              │ 1     N │              │ N     1 │              │
    │    Source    │────────►│   Article    │────────►│   Cluster    │
    │              │publishes│              │belongs  │  (Story)     │
    └──────────────┘         └──────┬───────┘         └──────┬───────┘
                                    │                        │
                                    │ N                      │ N
                                    │     ┌──────────────┐   │
                                    │  M  │              │   │  M
                                    ├────►│    Topic     │◄──┘
                                    │     │              │
                                    │     └──────────────┘
                                    │
    ┌──────────────┐                │
    │              │ N     M        │
    │     User     │────────────────┘
    │              │ reads/saves
    └──────┬───────┘
           │
           │ N     M
           │     ┌──────────────┐
           └────►│  UserInterest│
                 │  (Topic/Src) │
                 └──────────────┘
```

### Entity: Source

| Field | Type | Description |
|-------|------|-------------|
| source_id | UUID (PK) | Unique identifier |
| name | VARCHAR(200) | Source name (e.g., "CNN") |
| domain | VARCHAR(255) | Website domain |
| feed_url | VARCHAR(500) | RSS/API endpoint |
| source_type | ENUM | 'RSS', 'API', 'SCRAPER' |
| credibility_score | FLOAT | 0.0-1.0 credibility rating |
| language | VARCHAR(10) | Primary language (ISO 639-1) |
| crawl_frequency_min | INT | Minutes between crawl attempts |
| last_crawled_at | TIMESTAMP | Last successful crawl |
| is_active | BOOLEAN | Whether source is enabled |

```json
{
  "source_id": "src_cnn_001",
  "name": "CNN",
  "domain": "cnn.com",
  "feed_url": "https://rss.cnn.com/rss/edition.rss",
  "source_type": "RSS",
  "credibility_score": 0.85,
  "language": "en",
  "crawl_frequency_min": 5,
  "last_crawled_at": "2024-06-20T16:40:00Z",
  "is_active": true
}
```

### Entity: Article

| Field | Type | Description |
|-------|------|-------------|
| article_id | UUID (PK) | Unique identifier |
| source_id | UUID (FK) | Publishing source |
| cluster_id | UUID (FK, nullable) | Story cluster this belongs to |
| url | VARCHAR(2000) | Original article URL |
| title | VARCHAR(500) | Article title |
| summary | TEXT | Auto-generated or extracted summary |
| content | TEXT | Full article text |
| author | VARCHAR(200) | Article author |
| published_at | TIMESTAMP | Original publication time |
| crawled_at | TIMESTAMP | When we fetched it |
| image_url | VARCHAR(500) | Primary article image |
| language | VARCHAR(10) | Article language |
| topics | JSONB | Array of topic tags |
| embedding | VECTOR(768) | NLP embedding for similarity |
| simhash | BIGINT | SimHash fingerprint for dedup |
| engagement_score | FLOAT | Computed engagement metric |
| freshness_score | FLOAT | Time-decayed freshness |

```json
{
  "article_id": "art_a1b2c3d4",
  "source_id": "src_cnn_001",
  "cluster_id": "cls_x1y2z3",
  "url": "https://cnn.com/2024/06/20/tech/ai-breakthrough.html",
  "title": "Major AI Breakthrough Announced by Research Lab",
  "summary": "Scientists at a leading research lab have demonstrated...",
  "author": "John Smith",
  "published_at": "2024-06-20T14:30:00Z",
  "crawled_at": "2024-06-20T14:33:00Z",
  "image_url": "https://cdn.cnn.com/images/ai-breakthrough.jpg",
  "language": "en",
  "topics": ["technology", "artificial-intelligence", "research"],
  "engagement_score": 0.87,
  "freshness_score": 0.95
}
```

### Entity: Cluster (Story)

| Field | Type | Description |
|-------|------|-------------|
| cluster_id | UUID (PK) | Unique identifier |
| title | VARCHAR(500) | Representative title for the story |
| summary | TEXT | Best summary from articles |
| article_count | INT | Number of articles in cluster |
| primary_topic | VARCHAR(100) | Main topic |
| representative_article_id | UUID (FK) | Best article for this story |
| created_at | TIMESTAMP | When cluster was first created |
| updated_at | TIMESTAMP | Last article added |
| trending_score | FLOAT | How much it's trending |

```json
{
  "cluster_id": "cls_x1y2z3",
  "title": "Major AI Breakthrough in Natural Language Processing",
  "summary": "Multiple sources report a significant advancement...",
  "article_count": 47,
  "primary_topic": "technology",
  "representative_article_id": "art_a1b2c3d4",
  "created_at": "2024-06-20T14:30:00Z",
  "updated_at": "2024-06-20T16:45:00Z",
  "trending_score": 0.92
}
```

### Entity: User

| Field | Type | Description |
|-------|------|-------------|
| user_id | UUID (PK) | Unique identifier |
| email | VARCHAR(255) | Email address |
| display_name | VARCHAR(100) | Display name |
| language | VARCHAR(10) | Preferred language |
| location | VARCHAR(100) | User location (for local news) |
| created_at | TIMESTAMP | Account creation time |

### Entity: UserInterest

| Field | Type | Description |
|-------|------|-------------|
| user_id | UUID (FK) | User |
| interest_type | ENUM | 'TOPIC', 'SOURCE' |
| interest_value | VARCHAR(200) | Topic name or source_id |
| weight | FLOAT | Interest strength (0.0-1.0) |
| is_explicit | BOOLEAN | User explicitly followed vs inferred |

```json
{
  "user_id": "usr_john123",
  "interest_type": "TOPIC",
  "interest_value": "technology",
  "weight": 0.9,
  "is_explicit": true
}
```

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| Source → Article | One-to-Many | A source publishes many articles |
| Article → Cluster | Many-to-One | Many articles belong to one story cluster |
| Article → Topic | Many-to-Many | Articles tagged with multiple topics |
| Cluster → Topic | Many-to-Many | Stories span multiple topics |
| User → Article | Many-to-Many | Users read/save articles (reading history) |
| User → UserInterest | One-to-Many | Users have multiple topic/source interests |

---

**Next** → [🔄 API Design](02-api-design.md)
