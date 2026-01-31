# 🐦 Twitter-Like Social Network - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable social network platform similar to Twitter. The system supports posting tweets, following users, generating personalized timelines, and handling viral content at scale.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Daily Active Users (DAU) | 200 million | ~50% of total users |
| Monthly Active Users (MAU) | 400 million | |
| Tweets per day | 500 million | ~2.5 tweets/active user |
| Timeline reads per day | 10 billion | ~50 reads/active user |
| Average followers | 200 | Median is much lower (~50) |
| Celebrity users (>1M followers) | 50,000 | Critical for fan-out strategy |
| Media tweets | 30% | Images, videos, GIFs |

## Document Structure

```
twitter_design/
├── README.md                           # This file
└── hld/
    ├── 01-requirements-entities.md     # Functional & Non-Functional Requirements
    ├── 02-api-design.md                # RESTful API Specifications
    ├── 03-basic-hld.md                 # Naive V1 Architecture
    ├── 04-deep-dives.md                # All Deep Dives (Fan-out, Caching, etc.)
    └── 05-final-hld.md                 # Complete Optimized Architecture
```

## Reading Order

1. **Start Here** → [Requirements & Entities](hld/01-requirements-entities.md)
2. **APIs** → [API Design](hld/02-api-design.md)
3. **Naive Design** → [Basic HLD V1](hld/03-basic-hld.md)
4. **Deep Dives** → [All Optimizations](hld/04-deep-dives.md)
   - Fan-out Strategies (Push vs Pull vs Hybrid)
   - Timeline Caching (Redis Sorted Sets)
   - Social Graph Storage (Hybrid approach)
   - Media Storage & CDN
   - Search & Trending Topics
   - Database Sharding
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Timeline Generation | Hybrid Fan-out | Fan-out on write for normal users, fan-out on read for celebrities |
| Timeline Storage | Redis Sorted Sets | O(1) prepend, O(log n) range queries, TTL support |
| Social Graph | Graph DB + Cache | Neo4j for complex queries, Redis for hot paths |
| Tweet Storage | Sharded MySQL + Cache | Strong consistency for writes, cache for reads |
| Media Storage | S3 + CDN | Cost-effective storage with global distribution |
| Search | Elasticsearch | Full-text search, real-time indexing |

## Architecture Evolution

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          ARCHITECTURE EVOLUTION                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  V1 (Naive)           V2 (Optimized)           V3 (Production)              │
│  ────────────         ─────────────            ──────────────               │
│                                                                              │
│  ┌─────────┐          ┌─────────┐              ┌─────────┐                  │
│  │   API   │          │   API   │              │   API   │                  │
│  └────┬────┘          └────┬────┘              └────┬────┘                  │
│       │                    │                        │                        │
│       ▼                    ▼                        ▼                        │
│  ┌─────────┐          ┌─────────┐              ┌─────────┐                  │
│  │   DB    │          │  Cache  │◄────────────►│  Cache  │                  │
│  └─────────┘          └────┬────┘              └────┬────┘                  │
│                            │                        │                        │
│                            ▼                        ▼                        │
│                       ┌─────────┐              ┌─────────┐                  │
│                       │   DB    │              │   DB    │                  │
│                       └─────────┘              └────┬────┘                  │
│                                                     │                        │
│                                                     ▼                        │
│                                                ┌─────────┐                  │
│                                                │   CDC   │                  │
│                                                └────┬────┘                  │
│                                                     │                        │
│                                                     ▼                        │
│                                                ┌─────────┐                  │
│                                                │ Async   │                  │
│                                                │ Workers │                  │
│                                                └─────────┘                  │
│                                                                              │
│  Problems:             Improvements:           Full Features:               │
│  • High latency        • Caching               • Fan-out workers            │
│  • No caching          • Async processing      • Celebrity handling         │
│  • Celebrity storm     • Sharding              • Search & trending          │
│  • Single point        • Replication           • Media CDN                  │
│    of failure                                  • Full observability         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| Post Tweet | < 200ms | 150ms |
| Get Timeline | < 100ms | 80ms |
| Follow User | < 150ms | 100ms |
| Search Tweets | < 300ms | 250ms |
| Upload Media | < 2s | 1.5s |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-entities.md)

