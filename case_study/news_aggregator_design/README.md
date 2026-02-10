# 📰 News Aggregator (Google News) - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable news aggregation platform similar to Google News. The system aggregates news from thousands of sources, clusters related articles, personalizes feeds, provides real-time updates, and supports full-text search at massive scale.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Daily Active Users (DAU) | 100 million | Global news consumers |
| Monthly Active Users (MAU) | 300 million | |
| News sources | 50,000+ | RSS feeds, APIs, web scraping |
| New articles/day | 5 million | Across all sources |
| Feed reads/day | 2 billion | ~20 reads/active user |
| Avg article size | 10 KB | Text + metadata |
| Search queries/day | 500 million | ~5 per active user |
| Content freshness target | < 5 minutes | From source publication to user feed |

## Document Structure

```
news_aggregator_design/
├── README.md                           # This file
└── hld/
    ├── 01-requirements-and-entities.md # Functional & Non-Functional Requirements
    ├── 02-api-design.md                # RESTful API Specifications
    ├── 03-basic-hld.md                 # Naive V1 Architecture
    ├── 04-deep-dives.md                # All Deep Dives
    └── 05-final-hld.md                 # Complete Optimized Architecture
```

## Reading Order

1. **Start Here** → [Requirements & Entities](hld/01-requirements-and-entities.md)
2. **APIs** → [API Design](hld/02-api-design.md)
3. **Naive Design** → [Basic HLD V1](hld/03-basic-hld.md)
4. **Deep Dives** → [All Optimizations](hld/04-deep-dives.md)
   - Web Crawling & Content Ingestion Pipeline
   - Deduplication & Article Clustering (NLP)
   - Personalization & Feed Ranking
   - Real-Time Content Freshness
   - Search Architecture
   - Caching & Global Distribution
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Content Ingestion | Distributed Crawler + RSS + APIs | Multi-source reliability |
| Deduplication | MinHash + SimHash | Near-duplicate detection at scale |
| Topic Clustering | NLP Embeddings + DBSCAN | Group related articles without predefined categories |
| Personalization | Collaborative + Content-based filtering | Blend user interests with content quality |
| Search | Elasticsearch | Full-text with relevance ranking |
| Real-time | Kafka Streams | Sub-minute content freshness |
| Feed Cache | Redis + CDN | Low latency global feed delivery |

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| Get Feed | < 200ms | 120ms |
| Search Articles | < 300ms | 200ms |
| Trending Topics | < 100ms | 50ms |
| Article Detail | < 150ms | 80ms |
| Content Freshness | < 5 min | 3 min |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
