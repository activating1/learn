# 📰 Google News Aggregator — HLD (Interview Scope)

**Doc navigation**

* You are here: **[1] Requirements → [2] APIs → [3] Basic HLD (V1) → [4] Deep Dives → [5] Final HLD**
* Next: **Jump to [2. API Design](#-2-api-design)**

---

## :clipboard: 1. Requirements & Entities

### 1.1 Functional Requirements

| ID   | Requirement             | Description                                                                       |
| ---- | ----------------------- | --------------------------------------------------------------------------------- |
| FR1  | Ingest sources          | Periodically fetch RSS/Atom + partner feeds + sitemaps from configured publishers |
| FR2  | Normalize articles      | Extract canonical URL, title, body/summary, publish time, language, categories    |
| FR3  | Deduplicate             | Detect duplicates/near-duplicates across publishers (same story reprints)         |
| FR4  | Cluster into “stories”  | Group related articles into a Story cluster; maintain top articles per story      |
| FR5  | Rank feeds              | Generate ranked feed per user region/language + personalization knobs             |
| FR6  | Serve feed              | Provide paginated feed APIs with low latency                                      |
| FR7  | Search                  | Keyword search over articles/stories with filters (time, language, source)        |
| FR8  | User preferences        | Topics, blocked sources, preferred regions/languages                              |
| FR9  | Engagement signals      | Track clicks, dwell, hides to improve ranking                                     |
| FR10 | Admin source management | Add/update sources, crawl frequency, trust/quality signals                        |

---

### 1.2 Non-Functional Requirements

| Requirement          |                                        Target | Why it matters                       |
| -------------------- | --------------------------------------------: | ------------------------------------ |
| Feed latency (p95)   |                                  **< 150 ms** | News feed must feel instant          |
| Search latency (p95) |                                  **< 300 ms** | Avoid “slow search” UX drop-off      |
| Freshness            |        **< 2 min** from publish to searchable | Core value = “what’s happening now”  |
| Availability         |                          **99.9%+** read path | Users expect always-on               |
| Throughput           | Read-heavy: **100k rps** peak (feed + search) | Feeds are hot endpoints              |
| Write ingest         |           **10k–50k new articles/min** bursts | Major events spike ingestion         |
| Consistency          |   Eventual for ranking; strong for user prefs | Ranking can lag slightly             |
| Cost                 |                         Cache-first read path | Ranking/search at scale is expensive |
| Abuse resistance     |                 Source spam + malformed feeds | Prevent poisoning and downtime       |
| Observability        |                     End-to-end tracing + SLIs | Debug freshness + ranking issues     |

---

### 1.3 Core Entities

#### 1.3.1 Entity Relationship Diagram (ASCII)

```text
┌────────────────┐        ┌─────────────────┐
│     User       │        │      Source     │
│ user_id (PK)   │        │ source_id (PK)  │
└───────┬────────┘        └───────┬─────────┘
        │                         │ 1
        │ 1                       │
        │                         │ *
        ▼                         ▼
┌────────────────┐        ┌─────────────────┐
│ UserPreference │        │    Article      │
│ user_id (PK/FK)│◄───────┤ article_id (PK) │
│ topics...      │   *    │ source_id (FK)  │
└────────────────┘        └───────┬─────────┘
                                   │ *
                                   │
                                   │ 1
                                   ▼
                           ┌─────────────────┐
                           │      Story      │
                           │ story_id (PK)   │
                           └───────┬─────────┘
                                   │ 1
                                   │
                                   │ *
                                   ▼
                           ┌─────────────────┐
                           │  StoryArticle   │
                           │ story_id (FK)   │
                           │ article_id (FK) │
                           └─────────────────┘

┌─────────────────┐
│   Engagement    │
│ event_id (PK)   │
│ user_id (FK)    │
│ article_id (FK) │
└─────────────────┘
```

---

#### 1.3.2 Schemas (fields + types)

```text
Entity: Source
- source_id: UUID
- name: string
- homepage_url: string
- feed_urls: string[]
- country: string (ISO-3166)
- languages: string[] (BCP-47)
- crawl_interval_sec: int
- trust_score: float
- is_active: bool
- created_at: timestamp

Entity: Article
- article_id: UUID
- canonical_url: string (unique)
- source_id: UUID (FK -> Source)
- title: string
- summary: string
- content_ref: string (pointer to blob/object storage)
- published_at: timestamp
- fetched_at: timestamp
- language: string
- region: string
- topics: string[]   // coarse topics
- hash_fingerprint: bytes  // near-dup fingerprint (simhash/minhash)
- story_id: UUID? (nullable, FK -> Story)
- status: enum{ACTIVE, SPAM, DELETED}

Entity: Story
- story_id: UUID
- title: string
- summary: string
- language: string
- region: string
- created_at: timestamp
- updated_at: timestamp
- story_fingerprint: bytes

Entity: StoryArticle (join)
- story_id: UUID (FK)
- article_id: UUID (FK)
- rank_in_story: int
- added_at: timestamp
PRIMARY KEY (story_id, article_id)

Entity: User
- user_id: UUID
- region: string
- language: string
- created_at: timestamp

Entity: UserPreference
- user_id: UUID (PK/FK)
- followed_topics: string[]
- blocked_sources: UUID[]
- preferred_regions: string[]
- preferred_languages: string[]
- updated_at: timestamp

Entity: Engagement
- event_id: UUID
- user_id: UUID
- article_id: UUID
- story_id: UUID?
- event_type: enum{IMPRESSION, CLICK, HIDE, SAVE}
- dwell_ms: int?
- occurred_at: timestamp
```

---

#### 1.3.3 Example JSON

```json
{
  "source": {
    "source_id": "8c2f...d91",
    "name": "Example Times",
    "homepage_url": "https://example.com",
    "feed_urls": ["https://example.com/rss"],
    "country": "IN",
    "languages": ["en-IN"],
    "crawl_interval_sec": 60,
    "trust_score": 0.82,
    "is_active": true,
    "created_at": "2026-01-19T05:20:00Z"
  }
}
```

```json
{
  "article": {
    "article_id": "a10b...771",
    "canonical_url": "https://example.com/news/123",
    "source_id": "8c2f...d91",
    "title": "Central bank updates policy rate",
    "summary": "Key points from today's announcement...",
    "content_ref": "s3://news-content/a10b...771.html",
    "published_at": "2026-01-19T05:10:00Z",
    "fetched_at": "2026-01-19T05:11:10Z",
    "language": "en-IN",
    "region": "IN",
    "topics": ["Business", "Economy"],
    "hash_fingerprint": "base64:AAECAwQ...",
    "story_id": "f0aa...999",
    "status": "ACTIVE"
  }
}
```

```json
{
  "story": {
    "story_id": "f0aa...999",
    "title": "Central bank rate decision",
    "summary": "Markets react to the updated policy rate...",
    "language": "en-IN",
    "region": "IN",
    "created_at": "2026-01-19T05:12:00Z",
    "updated_at": "2026-01-19T05:18:00Z",
    "story_fingerprint": "base64:zzxx..."
  }
}
```

```json
{
  "userPreference": {
    "user_id": "u123...abc",
    "followed_topics": ["Technology", "Business"],
    "blocked_sources": ["8c2f...d91"],
    "preferred_regions": ["IN", "US"],
    "preferred_languages": ["en-IN"],
    "updated_at": "2026-01-18T10:00:00Z"
  }
}
```

---

#### 1.3.4 Relationships summary

| Relationship          | Cardinality | Notes                                                                                     |
| --------------------- | ----------- | ----------------------------------------------------------------------------------------- |
| Source → Article      | 1 : many    | One publisher produces many articles                                                      |
| Story ↔ Article       | many : many | A story cluster has many articles; article belongs to a story (or unassigned temporarily) |
| User → UserPreference | 1 : 1       | Preferences are strongly consistent                                                       |
| User → Engagement     | 1 : many    | Events are append-only, high write                                                        |

---

**Next:** **[2. API Design](#-2-api-design)**

---

## :arrows_counterclockwise: 2. API Design

### 2.1 Feed APIs

```http
GET /v1/feed
Query:
  region=IN
  lang=en-IN
  topic=Business?          // optional
  cursor=opaque_cursor?    // pagination
  limit=20                 // default 20, max 50

200 OK
{
  "items": [
    {
      "story_id": "f0aa...999",
      "story_title": "Central bank rate decision",
      "top_articles": [
        {"article_id":"a10b...771","title":"...","source":"Example Times","published_at":"..."}
      ],
      "rank_score": 0.981
    }
  ],
  "next_cursor": "eyJvZmZzZXQiOjIwLCJ0cyI6..."
}
```

```http
GET /v1/stories/{story_id}
200 OK
{
  "story": {...},
  "articles": [
    {"article_id":"...","title":"...","source_id":"...","published_at":"...","rank_in_story":1}
  ]
}
```

```http
GET /v1/articles/{article_id}
200 OK
{
  "article": {...},
  "content": "<html>...</html>"   // or signed URL depending on design
}
```

### 2.2 Search APIs

```http
GET /v1/search
Query:
  q=rate hike
  region=IN
  lang=en-IN
  from=2026-01-18T00:00:00Z?
  to=2026-01-19T23:59:59Z?
  source_id=...?
  cursor=...
  limit=20

200 OK
{
  "results": [
    {"type":"story","story_id":"...","title":"...","snippet":"..."},
    {"type":"article","article_id":"...","title":"...","snippet":"..."}
  ],
  "next_cursor": "..."
}
```

### 2.3 User APIs

```http
GET /v1/users/{user_id}/preferences
PUT /v1/users/{user_id}/preferences
Body:
{
  "followed_topics":["Technology"],
  "blocked_sources":["8c2f...d91"],
  "preferred_regions":["IN"],
  "preferred_languages":["en-IN"]
}
```

### 2.4 Engagement APIs

```http
POST /v1/engagement
Body:
{
  "user_id":"u123...abc",
  "article_id":"a10b...771",
  "story_id":"f0aa...999",
  "event_type":"CLICK",
  "dwell_ms": 12000,
  "occurred_at":"2026-01-19T05:15:00Z"
}
202 Accepted
```

**Next:** **[3. Basic HLD (V1 - Naive)](#-3-basic-hld-v1---naive)**

---

## :building_construction: 3. Basic HLD (V1 - Naive)

### 3.1 Naive Architecture (ASCII)

```text
┌──────────────┐      ┌────────────────────┐
│   Sources    │──►──►│  Single Backend    │──►──►┌──────────────┐
│ RSS/Partner  │      │  (Monolith)        │      │   Database   │
└──────────────┘      │ - Crawl            │      │ (Articles,   │
                      │ - Parse            │      │  Stories,    │
┌──────────────┐      │ - Dedup            │      │  Users)      │
│    Users     │──►──►│ - Rank (on read)   │      └──────────────┘
│ Web/Mobile   │      │ - Serve feed/search│
└──────────────┘      └────────────────────┘
```

### 3.2 Component responsibilities

| Component        | Responsibilities                                                           |
| ---------------- | -------------------------------------------------------------------------- |
| Monolith backend | Crawling, parsing, normalization, dedup, clustering, ranking, serving APIs |
| Single DB        | Store all entities; query for feed/search                                  |
| Client           | Calls feed/search/story/article endpoints                                  |

### 3.3 Request flow walkthrough (Naive)

**Ingest path**

1. Cron triggers crawl loop.
2. Backend fetches feed URLs sequentially / limited parallel.
3. Parses articles and inserts into DB.
4. For each new article, runs dedup by scanning recent articles.
5. Clusters by comparing article text to existing stories.

**Read path: `/feed`**

1. Load user preferences from DB.
2. Query DB for recent stories/articles by region/lang.
3. Compute ranking on the fly (recency + source trust + maybe engagement).
4. Return results.

### 3.4 Problems with the naive approach (why improve)

| Problem                        | Why it happens                                  | Impact                            |
| ------------------------------ | ----------------------------------------------- | --------------------------------- |
| Ranking on read is expensive   | Sorting/scoring large candidate set per request | p95 latency explodes at peak      |
| DB becomes bottleneck          | Mixed OLTP + heavy read queries + ingest writes | Hot partitions, slow queries      |
| Dedup/clustering doesn’t scale | O(N) scan against recent corpus                 | Ingest falls behind during spikes |
| Freshness suffers              | Ingest + processing share same compute          | Big events break SLA (<2 min)     |
| No isolation                   | One service handles everything                  | Failures cascade; hard deploys    |
| Search is weak                 | DB LIKE queries don’t scale                     | Poor relevance + slow search      |
| No caching                     | Every feed request hits DB + ranking            | Costly + slow                     |
| No backpressure                | Crawling/processing can overload DB             | Outages during spikes             |

**Narrative:** We need separation of concerns, async pipelines, indexing, caching, and precomputed ranked feeds.

**Next:** **[4. Deep Dives](#zap-4-deep-dives-single-doc)**

---

## :zap: 4. Deep Dives (single doc)

### Deep Dive 1 — Scale Estimation & SLO-driven design

**Concept:** quantify traffic/storage to choose architectures.
**When to use:** always, to justify caches/queues/sharding.

**Naive (wrong):** “We’ll store articles in a DB and query it.”

* No idea of rps, write bursts, index size → wrong DB/index choices.

**Optimized: quick sizing (interview-level)**
Assume:

* DAU: 20M, peak concurrency 1% → 200k concurrent
* Feed requests: avg 5/day/user → 100M/day
* Peak read rps ~ **100k rps**
* New articles: 2M/day avg; bursts 50k/min during major events

Storage:

* Article metadata ~ 2 KB → 2M/day → ~4 GB/day (metadata)
* Full content stored in object store, avg 20 KB compressed → 40 GB/day
* 1 year content ~ 15 TB (object) + ~1.5 TB (metadata + indexes)

**Performance:** This scale demands:

* async ingestion pipeline
* search index (Elastic/OpenSearch)
* cache + precomputed feed candidates

**Architecture Improvement:** forces us to separate read/write paths and build cache/index layers.

**What’s Next:** Deep Dive 2.

---

### Deep Dive 2 — Ingestion pipeline + backpressure

**Concept:** decouple crawling from processing using queues.
**When:** high bursty ingestion, need freshness SLA.

**Naive (wrong):** crawler inserts directly to DB and does dedup/clustering inline.
**Latency:** ingest time grows with DB + compute load; no backpressure.

**Optimized design**

* Crawler publishes raw items to **Kafka/PubSub**
* Processors consume with autoscaling
* Backpressure = consumer lag metrics; crawler throttles per source

```text
┌────────────┐   ┌──────────────┐   ┌───────────────┐
│ Crawlers   │──►│  Kafka Topic │──►│ Normalizer     │
└────────────┘   └──────────────┘   └──────┬────────┘
                                           ▼
                                   ┌───────────────┐
                                   │ Dedup/Cluster │
                                   └──────┬────────┘
                                           ▼
                                   ┌───────────────┐
                                   │ Storage + Index│
                                   └───────────────┘
```

**Perf analysis**

* Producer O(1) per article
* Consumers parallelize; bounded by partitions
* Freshness improves by isolating pipeline

**Architecture Improvement:** prevents ingest spikes from killing DB/read latency; improves freshness.

**What’s Next:** Deep Dive 3.

---

### Deep Dive 3 — Dedup & Near-duplicate detection

**Concept:** detect same/near-same content across sources.
**When:** reprints, syndication, scraped duplicates.

**Naive (wrong):** compare new article against last N articles (O(N*L)).

* At bursts, N huge → pipeline falls behind.

**Optimized**

* Compute fingerprint (SimHash/MinHash) on normalized text
* Use LSH buckets or Hamming-distance index to find candidates quickly

Pseudo:

```text
fingerprint = simhash(tokens(article_text))
bucket_keys = lsh_buckets(fingerprint)
candidates = union(index[bucket_key] for bucket_key in bucket_keys)
compare only candidates via hamming_distance <= k
```

**Complexity**

* Insert: O(1) bucket updates
* Lookup: O(B + C) where B = number buckets (small), C = candidate count (small)
* Practical latency: ~ **1–5 ms** per article for candidate fetch + compare

**Cache/Data model**

* `DedupIndex(bucket_key -> [article_id, fingerprint])` in Redis/Key-Value store

**Architecture Improvement:** keeps ingestion fast even in spikes; reduces duplicate clutter in feed.

**What’s Next:** Deep Dive 4.

---

### Deep Dive 4 — Story clustering (online clustering)

**Concept:** group related articles into a Story entity.
**When:** “one event, many publishers”.

**Naive (wrong):** compare every new article to all stories (O(S)).

* S (stories) grows quickly.

**Optimized**

* Use embeddings / TF-IDF vectors
* Maintain ANN index (approx nearest neighbor) by language+region
* Candidate story set K ~ 20–100, then exact scoring

**Latency**

* ANN query: **5–20 ms**
* Exact compare: **< 10 ms**
* Total: **< 40 ms** per article clustering target

**Architecture Improvement:** stable clustering at scale; enables story-centric feed UX.

**What’s Next:** Deep Dive 5.

---

### Deep Dive 5 — Feed generation: precompute + caching

**Concept:** avoid ranking large candidate sets per request.
**When:** feed is read-heavy and must be low latency.

**Naive (wrong):** per-request DB query + rank sort.

* Complexity: O(M log M) per request (M candidates).
* Latency p95 can exceed seconds at high load.

**Optimized**

* Compute **regional/language base feeds** periodically (every ~30–60s)
* Apply lightweight per-user adjustments at request time
* Cache feed pages (or story-id lists) in Redis

Cache model:

```text
Key: feed:{region}:{lang}:{topic}:{window}:{page}
Value: [story_id...], generated_at, ttl=60s
```

**Perf**

* Read path: Redis GET O(1) **~1–3 ms**
* Personalization rerank on small K (e.g., 200 items): O(K log K) but K small
* End-to-end feed p95: **< 150 ms**

**Architecture Improvement:** transforms expensive compute into periodic batch-ish compute.

**What’s Next:** Deep Dive 6.

---

### Deep Dive 6 — Search indexing (OpenSearch/Elastic)

**Concept:** DB is not a search engine.
**When:** full-text search + relevance ranking.

**Naive (wrong):** SQL LIKE + filters → slow + poor relevance.

**Optimized**

* Index Articles + Stories into OpenSearch
* Use analyzers per language
* Filters on region/lang/time/source
* Results contain IDs → fetch details from cache/DB

**Latency**

* Search query p95: **100–250 ms** depending on complexity

**Architecture Improvement:** fast relevant search without overloading primary DB.

**What’s Next:** Deep Dive 7.

---

### Deep Dive 7 — Storage split: metadata DB + content blob store

**Concept:** store large content in object storage; keep DB lean.
**Naive:** store full HTML/text in DB rows → huge rows, slow scans.
**Optimized:** `content_ref` points to object storage; metadata in DB.

**Latency**

* Feed uses metadata only: fast
* Article open: signed URL fetch; CDN cache

**Architecture Improvement:** reduces DB cost and improves query performance.

**Next:** **[5. Final HLD](#bar_chart-5-final-hld)**

---

## :bar_chart: 5. Final HLD

### 5.1 Complete architecture diagram (ALL components)

```text
                         ┌──────────────────────────────┐
                         │          Admin UI            │
                         └──────────────┬───────────────┘
                                        ▼
                              ┌──────────────────┐
                              │ Source Registry  │
                              │ (configs, trust) │
                              └───────┬──────────┘
                                      │
                                      ▼
┌──────────────┐   ┌────────────────────────┐    ┌──────────────────┐
│ Publishers   │──►│ Crawlers (autoscaled)  │───►│ Kafka / PubSub    │
│ RSS/APIs     │   └────────────────────────┘    └───────┬──────────┘
└──────────────┘                                         │
                                                          ▼
                                              ┌─────────────────────┐
                                              │ Normalizer/Parser   │
                                              └─────────┬───────────┘
                                                        ▼
                                              ┌─────────────────────┐
                                              │ Dedup Service (LSH) │
                                              └─────────┬───────────┘
                                                        ▼
                                              ┌─────────────────────┐
                                              │ Clustering Service  │
                                              │ (ANN/embeddings)    │
                                              └─────────┬───────────┘
                                                        ▼
                   ┌──────────────────────┐    ┌─────────────────────┐
                   │ Object Storage (HTML)│    │ Metadata DB         │
                   │ + CDN                │    │ (Articles/Stories)  │
                   └──────────┬───────────┘    └─────────┬───────────┘
                              │                           │
                              │                           ▼
                              │                 ┌─────────────────────┐
                              │                 │ Search Index        │
                              │                 │ (OpenSearch)        │
                              │                 └─────────────────────┘
                              │
                              ▼
                  ┌──────────────────────────┐
                  │ Feed Builder (periodic)  │
                  │ base feeds per region/lang│
                  └──────────┬───────────────┘
                             ▼
                    ┌─────────────────┐
                    │ Redis Cache     │
                    │ feed pages, hot │
                    │ story/article   │
                    └───────┬─────────┘
                            ▼
┌──────────────┐   ┌────────────────────────┐     ┌──────────────────┐
│ Web/Mobile   │──►│ API Gateway + BFF      │────►│ Feed/Search Svc  │
│ Clients      │   │ Auth, rate limit       │     │ (reads cache+idx)│
└──────────────┘   └────────────────────────┘     └─────────┬────────┘
                                                            ▼
                                                   ┌──────────────────┐
                                                   │ Engagement Topic │
                                                   │ Kafka/PubSub     │
                                                   └─────────┬────────┘
                                                             ▼
                                                   ┌──────────────────┐
                                                   │ Analytics/ML     │
                                                   │ ranking signals  │
                                                   └──────────────────┘
```

---

### 5.2 Request flow (optimizations in action)

**Feed `/v1/feed`**

1. Client → API Gateway (auth, rate-limit)
2. BFF loads user prefs (cached; DB fallback)
3. Fetch base feed page from Redis:

   * key = `feed:{region}:{lang}:{topic}:{page}`
4. Apply lightweight personalization rerank on top K stories (blocked sources, topic boosts)
5. Fetch story/article metadata from Redis hot cache (DB fallback)
6. Return response + next_cursor

**Search `/v1/search`**

1. API Gateway → Search Svc
2. Query OpenSearch with filters
3. Fetch metadata for top results from Redis/DB
4. Return paginated results

**Ingestion**

1. Crawlers publish raw items to Kafka
2. Normalizer parses + stores content in object storage (CDN-backed)
3. Dedup uses LSH index in Redis/kv
4. Clustering assigns story_id
5. Persist metadata in DB + index in OpenSearch
6. Feed Builder updates base feeds every 30–60s

---

### 5.3 Final performance metrics (realistic targets)

| Path                              |        p50 |        p95 | Notes                                        |
| --------------------------------- | ---------: | ---------: | -------------------------------------------- |
| Feed (cached base + light rerank) |   30–60 ms | 120–150 ms | Mostly Redis + small compute                 |
| Story details                     |   40–80 ms | 150–250 ms | More metadata fetch                          |
| Search                            | 120–180 ms | 250–300 ms | OpenSearch dominates                         |
| Ingest per article processing     |  50–150 ms |     300 ms | async pipeline; freshness bound by queue lag |
| Freshness (publish→servable)      |   ~60–120s |    < 2 min | depends on crawl intervals + pipeline lag    |

---

### 5.4 Technology stack (with rationale)

| Layer          | Tech                           | Why                                         |
| -------------- | ------------------------------ | ------------------------------------------- |
| Queue          | Kafka / PubSub                 | Burst handling, replay, consumer scaling    |
| Metadata store | MySQL/Postgres + read replicas | strong consistency where needed; mature ops |
| Cache          | Redis Cluster                  | low-latency feed pages + hot objects        |
| Search         | OpenSearch/Elastic             | relevance + filters + scale                 |
| Object storage | S3/GCS + CDN                   | cheap durable content + fast delivery       |
| Embeddings/ANN | Vector store / FAISS service   | fast story candidate retrieval              |
| Observability  | Prometheus + Grafana + tracing | freshness + SLO enforcement                 |

---

### 5.5 Key design decisions (summary)

| Decision                  | Chosen                | Trade-off                                         |
| ------------------------- | --------------------- | ------------------------------------------------- |
| Precompute base feeds     | Yes (per region/lang) | Slight staleness vs huge latency win              |
| Async ingestion           | Queue-based pipeline  | More moving parts, needs ops maturity             |
| Dedup via LSH/SimHash     | Yes                   | Small false positives/negatives possible          |
| Story clustering with ANN | Yes                   | Approximation; needs tuning                       |
| Content in blob store     | Yes                   | Article open requires extra fetch (CDN mitigates) |
| Search via index          | Yes                   | Index lag; dual-write complexity                  |

---

### 5.6 Production considerations

**Monitoring & Alerting**

* SLIs: feed p95, search p95, ingestion lag (Kafka), freshness (publish→servable)
* Alerts: queue lag > threshold, crawler failures per source, OpenSearch error rate, Redis eviction spikes

**Capacity planning**

* Kafka partitions sized for peak ingest (burst) + retention
* Redis memory for feed pages + hot story/article objects (TTL tuned)
* OpenSearch shard sizing with daily indexes + ILM for retention

**Safety/Abuse**

* Source trust scoring + anomaly detection (spam bursts)
* Rate limit per source + per user
* HTML sanitization + canonical URL enforcement

---

## ✅ What’s Next (Deep Dive Links)

* Re-ranking/personalization model (online features vs batch)
* Cache invalidation strategy (feed TTL, “breaking news” push)
* Multi-region deployment + disaster recovery
* Backfill/replay strategy for pipeline

If you want, I can add **one more deep dive** specifically on **“Breaking News acceleration”** (push-based invalidation + realtime top stories) because that’s usually a hiring-manager favorite follow-up.
