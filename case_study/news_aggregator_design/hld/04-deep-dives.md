# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: Distributed Crawling & Ingestion Pipeline

### The Problem

Single crawler process:
- 50K sources × 2 seconds/source = 28 hours to crawl all
- Sequential fetching → can't meet 5-minute freshness target
- Single point of failure → one crash stops all crawling
- No rate limiting per domain → risk of getting blocked

### Naive Approach

```python
# Single process, sequential
while True:
    for source in get_all_sources():
        articles = fetch_and_parse(source.feed_url)  # 2 seconds
        for article in articles:
            save_to_db(article)
    sleep(300)  # Wait 5 minutes

# Total time: 50,000 × 2s = 100,000s = ~28 hours per cycle!
```

### Optimized: Distributed Crawler with Priority Scheduling

```
┌────────────────────────────────────────────────────────────────────────────┐
│                  DISTRIBUTED CRAWLING PIPELINE                              │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────┐                                                      │
│  │  Crawl Scheduler │   Assigns sources to workers based on:               │
│  │  (ZooKeeper      │   • Priority (breaking news sources more frequent)   │
│  │   coordinated)   │   • Last crawl time                                  │
│  │                  │   • Domain rate limits                                │
│  └────────┬─────────┘                                                      │
│           │                                                                 │
│           ▼                                                                 │
│  ┌──────────────────┐                                                      │
│  │  Kafka Topic:    │                                                      │
│  │  crawl-tasks     │                                                      │
│  │                  │                                                      │
│  │  {source_id,     │                                                      │
│  │   feed_url,      │                                                      │
│  │   priority}      │                                                      │
│  └────────┬─────────┘                                                      │
│           │                                                                 │
│    ┌──────┼──────┬──────┬──────┐                                           │
│    ▼      ▼      ▼      ▼      ▼                                           │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐                                       │
│  │ W1 │ │ W2 │ │ W3 │ │... │ │W100│   100 crawler workers                 │
│  └──┬─┘ └──┬─┘ └──┬─┘ └──┬─┘ └──┬─┘                                       │
│     │      │      │      │      │                                          │
│     │  Each worker:                                                        │
│     │  1. Fetch feed (HTTP GET with timeout)                               │
│     │  2. Parse articles (RSS/HTML)                                        │
│     │  3. Check robots.txt compliance                                      │
│     │  4. Respect per-domain rate limits                                   │
│     │                                                                      │
│     └────────────────────┐                                                 │
│                          ▼                                                  │
│  ┌──────────────────────────────────────┐                                  │
│  │  Kafka Topic: raw-articles            │                                  │
│  │                                       │                                  │
│  │  {article_id, source_id, title,      │                                  │
│  │   content, url, published_at, ...}   │                                  │
│  └──────────────────┬───────────────────┘                                  │
│                     │                                                       │
│          ┌──────────┼──────────┐                                           │
│          ▼          ▼          ▼                                            │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐                                   │
│  │ Dedup    │ │ NLP      │ │ Content  │                                   │
│  │ Service  │ │ Pipeline │ │ Store    │                                   │
│  └──────────┘ └──────────┘ └──────────┘                                   │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Priority Scheduling

```python
class CrawlScheduler:
    """
    Priority-based crawl scheduling.
    High-priority sources (CNN, Reuters) crawled every 2 min.
    Low-priority sources (blogs) crawled every 30 min.
    """
    PRIORITY_INTERVALS = {
        'BREAKING': 120,    # 2 min - major news orgs
        'HIGH': 300,        # 5 min - national news
        'MEDIUM': 900,      # 15 min - regional news
        'LOW': 1800,        # 30 min - blogs, niche
    }

    def get_sources_to_crawl(self) -> list:
        now = time.time()
        ready = []
        for source in self.all_sources:
            interval = self.PRIORITY_INTERVALS[source.priority]
            if now - source.last_crawled_at >= interval:
                ready.append(source)
        return sorted(ready, key=lambda s: s.priority)
```

### Performance Comparison

| Metric | V1 (Single Crawler) | Distributed (100 workers) |
|--------|-------------------|--------------------------|
| Crawl cycle time | 28 hours | ~3 minutes |
| Sources/second | 0.5 | 50 |
| Freshness for breaking news | 30+ min | < 2 min |
| Failure handling | Full stop | Single source retry |
| Rate limiting | None | Per-domain queues |

### Why Kafka over SQS for the Crawl-Tasks Queue?

A natural question is: why use Kafka here instead of SQS? SQS gives you automatic retries, exponential backoff, and DLQ out of the box. The answer comes down to **per-domain politeness and rate limiting**.

#### The Problem with SQS for Crawling

`robots.txt` specifies a `crawl-delay` per domain — e.g., "only 1 request per 2 seconds to cnn.com." With SQS, workers pull messages blindly — you have no control over **which** message arrives next:

```
SQS Queue: [cnn.com/p1, bbc.com/p5, cnn.com/p2, cnn.com/p3, reuters.com/p1]

Worker-1 pulls: cnn.com/p1  → processes it, hits cnn.com
Worker-2 pulls: bbc.com/p5  → processes it, hits bbc.com
Worker-3 pulls: cnn.com/p2  → Rate limit! cnn.com allows 1 req/2s
                               Worker already pulled it. Now what?
```

Worker-3 has only bad options:
1. **Re-enqueue with delay** — wasted a worker cycle (pull → check → push back)
2. **Change visibility timeout** — message reappears later, but worker did work for nothing
3. **Hold and wait** — worker blocks, becomes idle, can't process other domains

All three waste compute. At scale (50K+ sources), this becomes significant.

#### Why Kafka Solves This

Kafka's key-based partitioning maps directly to the crawling problem:

```
Kafka Topic: crawl-tasks (partitioned by domain)

Partition 0 (hash of "cnn.com"):     [cnn.com/p1, cnn.com/p2, cnn.com/p3]
Partition 1 (hash of "bbc.com"):     [bbc.com/p5, bbc.com/p8]
Partition 2 (hash of "reuters.com"): [reuters.com/p1, reuters.com/p4]
```

Each consumer in the consumer group owns a set of partitions (= set of domains):
- Consumer for Partition 0 knows it handles `cnn.com`
- Reads `robots.txt` once, caches `crawl-delay: 2s`
- Processes `cnn.com/p1`, sleeps 2s, processes `cnn.com/p2`, etc.
- Rate limiting is **local** — no distributed coordination needed
- **Zero wasted pulls** — every message it reads, it will process

#### If You Must Use SQS: The Scheduler Pattern

If the org is AWS-heavy and SQS is preferred, the standard approach adds a **scheduler layer**:

```
┌──────────────────────┐
│  URL Discovery        │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Raw URL Store        │    Bucketed by domain
│  (DynamoDB / Redis)   │    Not a queue — a persistent store
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Scheduler Service    │    For each domain:
│                       │    • Check crawl-delay / rate limit
│                       │    • If allowed → push URL to "ready" SQS queue
│                       │    • If not → skip, revisit later
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  SQS "Ready" Queue    │    Only rate-limit-safe URLs land here
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Workers (just fetch) │    Every message is safe to process
└──────────────────────┘
```

The scheduler acts as a **leaky bucket per domain**. Workers never see a URL they can't process, so there's no wasted bandwidth. The tradeoff is an extra service to build and operate.

#### Comparison

| Concern | SQS (raw) | SQS + Scheduler | Kafka (partitioned by domain) |
|---------|-----------|-----------------|-------------------------------|
| Per-domain rate limiting | Worker-side validation (wasteful) | Scheduler enforces (clean) | Consumer paces itself (natural) |
| Retries / DLQ | Built-in | Built-in | Manual (retry topics) |
| Operational overhead | Zero | Medium (scheduler service) | Significant (Kafka cluster) |
| Wasted worker cycles | High | None | None |
| Throughput | ~3K msg/s per queue | ~3K msg/s per queue | Millions/s per topic |
| Message replay | No | No | Yes (re-read from any offset) |

For a news aggregator with 50K sources, Kafka is the right default — it naturally maps domain-based politeness to partition-based consumption with zero wasted work.

---

## Deep Dive 2: Deduplication & Article Clustering

### The Problem

- Same story from CNN, BBC, Reuters = 3 separate items in feed
- URL-based dedup catches exact copies but not rewritten articles
- Users overwhelmed by 10+ versions of the same story
- No way to show "47 sources reporting this story"

### Naive Approach

```python
# URL-based dedup only
if article.url not in seen_urls:
    save_article(article)

# Problem: CNN and BBC articles about same event have different URLs
# User sees 10+ versions of the same story in their feed
```

### Optimized: SimHash + NLP Clustering Pipeline

```
┌────────────────────────────────────────────────────────────────────────────┐
│                  DEDUP & CLUSTERING PIPELINE                                │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Stage 1: Near-Duplicate Detection (SimHash)                               │
│  ┌──────────────────────────────────────────────────┐                      │
│  │                                                   │                      │
│  │  Input: Raw article text                          │                      │
│  │                                                   │                      │
│  │  1. Tokenize and extract n-grams (3-grams)       │                      │
│  │  2. Hash each n-gram                             │                      │
│  │  3. Compute SimHash fingerprint (64-bit)          │                      │
│  │  4. Compare with existing articles:               │                      │
│  │     Hamming distance < 3 → DUPLICATE              │                      │
│  │     Hamming distance 3-10 → NEAR-DUPLICATE        │                      │
│  │     Hamming distance > 10 → UNIQUE                │                      │
│  │                                                   │                      │
│  │  Storage: simhash_index in Redis                  │                      │
│  │  Lookup: O(1) using bit-partitioning              │                      │
│  │                                                   │                      │
│  └──────────────────────┬───────────────────────────┘                      │
│                          │                                                  │
│  Stage 2: Semantic Embedding                                               │
│  ┌──────────────────────┴───────────────────────────┐                      │
│  │                                                   │                      │
│  │  1. Generate BERT/sentence-transformer embedding  │                      │
│  │     Input: title + first 500 chars of content     │                      │
│  │     Output: 768-dimensional vector                │                      │
│  │                                                   │                      │
│  │  2. Store embedding in vector database            │                      │
│  │     (Milvus / Pinecone / pgvector)               │                      │
│  │                                                   │                      │
│  └──────────────────────┬───────────────────────────┘                      │
│                          │                                                  │
│  Stage 3: Story Clustering                                                 │
│  ┌──────────────────────┴───────────────────────────┐                      │
│  │                                                   │                      │
│  │  Algorithm: Online incremental clustering         │                      │
│  │                                                   │                      │
│  │  For each new article:                           │                      │
│  │  1. Find nearest cluster (cosine similarity      │                      │
│  │     with cluster centroid)                        │                      │
│  │  2. If similarity > 0.85 → add to cluster        │                      │
│  │  3. If similarity < 0.85 → create new cluster    │                      │
│  │  4. Update cluster centroid                       │                      │
│  │  5. Select representative article (highest        │                      │
│  │     credibility source)                           │                      │
│  │                                                   │                      │
│  │  Cluster expiry: merge/archive after 72 hours    │                      │
│  │  of no new articles                              │                      │
│  │                                                   │                      │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### SimHash Implementation

```python
import hashlib
from collections import Counter

class SimHash:
    def __init__(self, num_bits: int = 64):
        self.num_bits = num_bits

    def compute(self, text: str) -> int:
        tokens = self._get_ngrams(text, n=3)
        vector = [0] * self.num_bits

        for token in tokens:
            token_hash = self._hash_token(token)
            for i in range(self.num_bits):
                if token_hash & (1 << i):
                    vector[i] += 1
                else:
                    vector[i] -= 1

        fingerprint = 0
        for i in range(self.num_bits):
            if vector[i] > 0:
                fingerprint |= (1 << i)
        return fingerprint

    def hamming_distance(self, hash1: int, hash2: int) -> int:
        return bin(hash1 ^ hash2).count('1')

    def is_near_duplicate(self, hash1: int, hash2: int, threshold: int = 3) -> bool:
        return self.hamming_distance(hash1, hash2) <= threshold
```

### Performance Comparison

| Metric | V1 (URL Dedup) | SimHash + Clustering |
|--------|---------------|---------------------|
| Dedup precision | ~20% | > 95% |
| Dedup recall | 100% (exact only) | > 90% |
| Clustering | None | 500K stories/day from 5M articles |
| User experience | 10+ duplicate stories | 1 story card with N sources |
| Dedup latency | ~1ms (DB lookup) | ~5ms (SimHash + vector search) |
| Storage overhead | None | ~1 KB/article (embedding) |

---

## Deep Dive 3: Search Architecture

### The Problem

SQL `LIKE '%query%'` on 150M articles:
- Full table scan → 10+ seconds
- No relevance ranking → newest result first regardless of relevance
- No fuzzy matching → typos return zero results
- No autocomplete

### Optimized: Elasticsearch with Custom Ranking

```
┌────────────────────────────────────────────────────────────────────────────┐
│                       SEARCH ARCHITECTURE                                   │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────┐    ┌──────────┐    ┌─────────────────────────┐              │
│  │   DB     │───►│  Kafka   │───►│   Elasticsearch Cluster  │              │
│  │  (CDC)   │    │          │    │                          │              │
│  └──────────┘    └──────────┘    │   Index: articles        │              │
│                                   │   • title (boost: 3x)   │              │
│                                   │   • content (boost: 1x)  │              │
│                                   │   • author               │              │
│                                   │   • topics               │              │
│                                   │   • source_name          │              │
│                                   │                          │              │
│                                   │   Index: autocomplete    │              │
│                                   │   • title (edge_ngram)   │              │
│                                   │   • topics               │              │
│                                   └────────────┬─────────────┘              │
│                                                │                            │
│                                                ▼                            │
│                                   ┌─────────────────────────┐              │
│                                   │   Search API Server      │              │
│                                   │                          │              │
│                                   │   Custom ranking:        │              │
│                                   │   score = text_relevance │              │
│                                   │        × source_credibility │           │
│                                   │        × freshness_decay │              │
│                                   │        × user_interest_match │          │
│                                   └─────────────────────────┘              │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Custom Ranking Formula

```
final_score = BM25_score                          # Text relevance (ES default)
            × source_credibility_score^0.5        # Boost credible sources
            × exp(-λ × hours_since_published)     # Freshness decay (λ = 0.1)
            × (1 + 0.3 × user_topic_match)        # Personalization boost
```

### Performance Comparison

| Metric | V1 (SQL LIKE) | Elasticsearch |
|--------|-------------|---------------|
| Search latency | 10+ seconds | 20-50ms |
| Relevance ranking | None (time-based) | BM25 + custom scoring |
| Fuzzy matching | Not supported | Built-in (Levenshtein distance) |
| Autocomplete | Not supported | Edge n-grams, 10ms |
| Index size | Same as DB | ~3 TB for 150M articles |
| Indexing delay | Real-time | 1-2 seconds (via CDC + Kafka) |

---

## Deep Dive 4: Personalization & Feed Ranking

### The Problem

V1 sorts by publish time only:
- No personalization → sports fan sees political news first
- No quality signals → tabloid clickbait ranked same as Reuters
- No engagement optimization → low user retention

### Optimized: Multi-Signal Ranking Pipeline

```
┌────────────────────────────────────────────────────────────────────────────┐
│                     PERSONALIZATION PIPELINE                                 │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Step 1: Candidate Generation                                              │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Sources:                                        │                       │
│  │  • Recent clusters from user's followed topics  │                       │
│  │  • Breaking news (high trending score)           │                       │
│  │  • Geographic relevance (local news)            │                       │
│  │  • Collaborative filtering suggestions          │                       │
│  │  Total candidates: ~500 clusters                │                       │
│  └──────────────────────┬──────────────────────────┘                       │
│                          │                                                  │
│  Step 2: Feature Extraction                                                │
│  ┌──────────────────────┴──────────────────────────┐                       │
│  │                                                  │                       │
│  │  Cluster Features:                               │                       │
│  │  • Trending score (velocity of new articles)     │                       │
│  │  • Source count (more sources = bigger story)   │                       │
│  │  • Avg source credibility                       │                       │
│  │  • Freshness (hours since first article)         │                       │
│  │  • Topic category                               │                       │
│  │                                                  │                       │
│  │  User Features:                                  │                       │
│  │  • Explicit interests (followed topics)          │                       │
│  │  • Implicit interests (click history topics)     │                       │
│  │  • Reading patterns (time of day, session depth) │                       │
│  │  • Source preferences                           │                       │
│  │                                                  │                       │
│  │  User-Cluster Features:                          │                       │
│  │  • Topic match score                            │                       │
│  │  • Source preference match                      │                       │
│  │  • Already read similar?                        │                       │
│  │                                                  │                       │
│  └──────────────────────┬──────────────────────────┘                       │
│                          │                                                  │
│  Step 3: Scoring                                                           │
│  ┌──────────────────────┴──────────────────────────┐                       │
│  │                                                  │                       │
│  │  rank_score = w1 × topic_relevance              │                       │
│  │             + w2 × source_quality                │                       │
│  │             + w3 × trending_velocity             │                       │
│  │             + w4 × freshness_decay               │                       │
│  │             + w5 × user_interest_match           │                       │
│  │             + w6 × geographic_relevance          │                       │
│  │                                                  │                       │
│  │  Diversity: Penalize consecutive same-topic     │                       │
│  │  stories to ensure variety                      │                       │
│  │                                                  │                       │
│  └──────────────────────┬──────────────────────────┘                       │
│                          │                                                  │
│  Step 4: Return top 20 ranked clusters                                     │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Collaborative Filtering

```
Users who read articles about {AI, machine learning, startups}
also tend to read articles about {venture capital, semiconductor industry}

→ Suggest semiconductor articles to AI-interested users
  even if they haven't explicitly followed that topic
```

---

## Deep Dive 5: Caching & Real-Time Freshness

### The Problem

- Every feed request queries DB → 50K QPS overwhelms DB
- Trending topics identical for millions → computed fresh each time
- Breaking news sits in Kafka pipeline → minutes of delay
- No geographic caching → same latency worldwide

### Optimized: Multi-Layer Cache with Streaming Updates

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    CACHING & FRESHNESS ARCHITECTURE                         │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Layer 1: CDN (CloudFront)                       │                       │
│  │  • Trending topics: TTL 60 seconds              │                       │
│  │  • Category feeds: TTL 60 seconds               │                       │
│  │  • Article images: TTL 24 hours                 │                       │
│  │  • Hit rate: ~60% (shared content)              │                       │
│  └──────────────────────┬──────────────────────────┘                       │
│                          │ Cache Miss                                       │
│                          ▼                                                  │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Layer 2: Redis Cluster                          │                       │
│  │                                                  │                       │
│  │  Trending Cache:                                │                       │
│  │  Key: trending:{language}:{location}            │                       │
│  │  TTL: 60 seconds, auto-refreshed by worker      │                       │
│  │                                                  │                       │
│  │  Category Feed Cache:                           │                       │
│  │  Key: feed:category:{cat}:{page}                │                       │
│  │  TTL: 120 seconds                               │                       │
│  │                                                  │                       │
│  │  Cluster Cache:                                 │                       │
│  │  Key: cluster:{cluster_id}                      │                       │
│  │  TTL: 5 minutes, invalidated on new article     │                       │
│  │                                                  │                       │
│  │  Article Cache:                                 │                       │
│  │  Key: article:{article_id}                      │                       │
│  │  TTL: 1 hour                                    │                       │
│  │                                                  │                       │
│  │  Hit rate: ~90%                                 │                       │
│  └──────────────────────┬──────────────────────────┘                       │
│                          │ Cache Miss                                       │
│                          ▼                                                  │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Layer 3: Database                               │                       │
│  │  PostgreSQL + Read Replicas                     │                       │
│  │  ~5K QPS (after 90% cache offload)              │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Real-Time Freshness: Kafka Streams             │                       │
│  │                                                  │                       │
│  │  1. Article ingested → Kafka raw-articles       │                       │
│  │  2. Stream processor dedup+cluster in real-time │                       │
│  │  3. Updated cluster → Kafka cluster-updates     │                       │
│  │  4. Cache updater consumes → invalidate/refresh │                       │
│  │     affected caches                             │                       │
│  │  5. Trending worker → recompute trending scores │                       │
│  │                                                  │                       │
│  │  End-to-end: Source → User's feed < 3 minutes   │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Performance Comparison

| Metric | V1 (No Cache) | With Caching + Streaming |
|--------|--------------|-------------------------|
| Feed latency (P99) | 2-5s | 120ms |
| DB QPS | 50K+ | ~5K (90% offloaded) |
| Trending freshness | Per request compute | Pre-computed, 60s refresh |
| Content freshness | 30+ min | < 3 min |
| Global latency | Same everywhere | CDN edge: < 50ms |

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
