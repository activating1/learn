# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive architecture for our news aggregation system. We start simple to expose the bottlenecks that will guide our deep-dive optimizations.

**Philosophy**: Start simple, identify problems, then optimize with clear justification.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────┐
  │  News Sources    │
  │  (50K+ RSS/APIs) │
  └────────┬────────┘
           │  Polled every N minutes
           ▼
  ┌─────────────────┐
  │  Single Crawler  │
  │  Process (Cron)  │
  │                  │
  │  For each source:│
  │  1. Fetch feed   │
  │  2. Parse content│
  │  3. Dedup (exact)│
  │  4. Insert to DB │
  └────────┬────────┘
           │
           ▼
  ┌──────────────────────────────┐
  │     Primary PostgreSQL DB    │
  │                              │
  │  ┌─────────┐  ┌──────────┐  │
  │  │ articles│  │ sources  │  │
  │  └─────────┘  └──────────┘  │
  │  ┌─────────┐  ┌──────────┐  │
  │  │ topics  │  │  users   │  │
  │  └─────────┘  └──────────┘  │
  └──────────────┬───────────────┘
                 │
                 │ Reads
                 ▼
  ┌──────────────────────────────┐
  │        API Servers           │
  │                              │
  │  • Feed: SQL query with JOIN │
  │  • Search: LIKE '%query%'    │
  │  • Trending: COUNT + GROUP BY│
  └──────────────┬───────────────┘
                 │
                 ▼
  ┌──────────────────────────────┐
  │         Clients              │
  └──────────────────────────────┘
```

---

## 3. Component Responsibilities

| Component | Responsibility | Technology |
|-----------|---------------|------------|
| **Crawler (Cron)** | Poll RSS feeds, parse content, insert articles | Single Python process |
| **Primary DB** | Store all data, serve all queries | PostgreSQL |
| **API Servers** | Handle HTTP requests, query DB | Node.js |

---

## 4. Request Flows

### 4.1 Crawl & Ingest (Naive)

```
Cron Job (every 5 min):
  for source in all_sources:
    feed = fetch(source.feed_url)        # Sequential!
    for article in feed:
      if not exists_exact_url(article):  # URL-based dedup only
        insert_article(article)           # No clustering, no NLP
```

### 4.2 Get Personalized Feed (Naive)

```sql
-- Step 1: Get user's interests
SELECT topic FROM user_interests WHERE user_id = :user_id;

-- Step 2: Get articles matching interests, sorted by time
SELECT a.*, s.name as source_name
FROM articles a
JOIN sources s ON a.source_id = s.source_id
JOIN article_topics at ON a.article_id = at.article_id
WHERE at.topic IN (:user_topics)
  AND a.published_at > NOW() - INTERVAL '24 hours'
ORDER BY a.published_at DESC
LIMIT 20;

-- Problem: No clustering, duplicates shown, no ranking, full table scan
```

### 4.3 Search (Naive)

```sql
SELECT * FROM articles
WHERE title LIKE '%AI breakthrough%'
   OR content LIKE '%AI breakthrough%'
ORDER BY published_at DESC
LIMIT 20;

-- Problem: Full table scan, no relevance ranking, no fuzzy matching
```

---

## 5. Problems with V1 Architecture

```
┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: Sequential      │  50K sources ×       │  Single process fetching      │
│  Crawling            │  2s/source = 28hrs   │  sources one at a time.       │
│                      │  to crawl all (!)    │  Can't meet 5-min freshness   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: URL-Only Dedup  │  Same story from 50  │  URL dedup misses articles    │
│                      │  sources = 50 items  │  about same event from        │
│                      │  in feed             │  different sources             │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: No Clustering   │  User overwhelmed by │  Same news story shown 10+    │
│                      │  duplicate stories   │  times from different sources  │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: SQL LIKE Search │  Full table scan on  │  150M articles × LIKE query   │
│                      │  150M rows = 10s+    │  = unusable search            │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: No Caching      │  DB gets all 50K QPS │  Same trending feed served    │
│                      │                      │  identically to millions of   │
│                      │                      │  users, computed each time    │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: Naive Ranking   │  Feed sorted by time │  Important stories buried,    │
│                      │  only, no relevance  │  tabloid clickbait ranked     │
│                      │                      │  equal to Reuters             │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: No Real-time    │  5-min cron cycle    │  Breaking news delayed by     │
│                      │  minimum delay       │  entire crawl cycle + process │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P8: Single DB       │  Can't handle 50K    │  Reads + writes on same DB    │
│                      │  QPS at peak         │  = contention, slow queries   │
│                      │                      │                               │
└──────────────────────┴──────────────────────┴───────────────────────────────┘
```

### Problem Impact Summary

| Problem | Current State | Target State | Gap |
|---------|-------------|-------------|-----|
| P1: Crawl time | 28 hours | < 5 min | 336x too slow |
| P2: Dedup accuracy | URL-only (~20%) | > 95% | 4.75x improvement needed |
| P3: Story clustering | None | Group related articles | New capability |
| P4: Search latency | 10+ seconds | < 300ms | 33x too slow |
| P5: DB load | 50K QPS direct | < 5K (95% cached) | 10x reduction needed |
| P6: Feed relevance | Chronological only | Personalized + ranked | New capability |
| P7: Content freshness | 30+ minutes | < 5 minutes | 6x too slow |

---

## 6. Optimization Roadmap

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          OPTIMIZATION ROADMAP                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Deep Dive 1: Distributed Crawling & Ingestion Pipeline                     │
│  Solve: P1 (Sequential crawl), P7 (No real-time)                           │
│                                                                              │
│  Deep Dive 2: Deduplication & Article Clustering                            │
│  Solve: P2 (URL-only dedup), P3 (No clustering)                            │
│                                                                              │
│  Deep Dive 3: Search Architecture                                           │
│  Solve: P4 (SQL LIKE search)                                                │
│                                                                              │
│  Deep Dive 4: Personalization & Feed Ranking                                │
│  Solve: P6 (Naive ranking)                                                  │
│                                                                              │
│  Deep Dive 5: Caching & Real-time Freshness                                │
│  Solve: P5 (No caching), P7 (Content freshness), P8 (Single DB)           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
