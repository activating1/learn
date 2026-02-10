# 🕷️ Web Crawler - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable web crawler capable of indexing billions of web pages. The system handles URL discovery, polite crawling, content extraction, deduplication, and re-crawling for freshness — the backbone of any search engine or data collection platform.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Target pages to crawl | 5 billion | Subset of the full web |
| Pages crawled per day | 100 million | Steady-state throughput |
| Avg page size | 100 KB | HTML + text content |
| Avg links per page | 50 | Outgoing hyperlinks |
| New URLs discovered/day | 5 billion | Most already seen |
| Re-crawl cycle | 7-30 days | Depends on page importance |
| Bandwidth | ~100 Gbps | 100M pages × 100 KB = 10 TB/day |
| Storage (raw HTML) | ~500 TB | 5B pages × 100 KB |

## Document Structure

```
web_crawler_design/
├── README.md                           # This file
└── hld/
    ├── 01-requirements-and-entities.md # Functional & Non-Functional Requirements
    ├── 02-api-design.md                # Internal API Specifications
    ├── 03-basic-hld.md                 # Naive V1 Architecture
    ├── 04-deep-dives.md                # All Deep Dives
    └── 05-final-hld.md                 # Complete Optimized Architecture
```

## Reading Order

1. **Start Here** → [Requirements & Entities](hld/01-requirements-and-entities.md)
2. **APIs** → [API Design](hld/02-api-design.md)
3. **Naive Design** → [Basic HLD V1](hld/03-basic-hld.md)
4. **Deep Dives** → [All Optimizations](hld/04-deep-dives.md)
   - URL Frontier & Priority Scheduling
   - Politeness & Rate Limiting
   - Content Deduplication
   - Distributed Architecture & Coordination
   - Freshness & Re-crawling Strategy
   - DNS Resolution & Performance
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| URL Frontier | Priority queue with per-domain sub-queues | Balances politeness with importance |
| Deduplication | URL normalization + content fingerprinting (SimHash) | Catch both URL and content duplicates |
| Politeness | Per-domain delay with robots.txt compliance | Avoid overloading servers, respect policies |
| Coordination | Consistent hashing (domain-based) | Each worker owns a set of domains |
| Storage | S3 for raw pages, RocksDB for URL state | Cost-effective bulk storage, fast local lookups |
| Re-crawl | Adaptive scheduling based on change frequency | Focus resources on frequently changing pages |

## Quick Reference: Performance Targets

| Operation | Target | Actual |
|-----------|--------|--------|
| Pages crawled/second | 1,200 | 1,500 |
| Avg fetch latency | < 2s | 1.2s |
| URL dedup lookup | < 1ms | 0.5ms |
| DNS resolution | < 50ms | 30ms (cached) |
| End-to-end per page | < 5s | 3s |
| Politeness delay | 1-10s per domain | Configurable |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
