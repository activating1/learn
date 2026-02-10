# 📸 Instagram Clone - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable photo/video sharing social network platform similar to Instagram. The system supports posting photos/videos, following users, generating personalized news feeds, likes, comments, and searching users/hashtags at massive scale.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Daily Active Users (DAU) | 500 million | ~50% of total users |
| Monthly Active Users (MAU) | 1 billion | |
| Posts per day | 100 million | ~0.2 posts/active user (not everyone posts daily) |
| Feed reads per day | 5 billion | ~10 reads/active user |
| Average followers | 150 | Median ~80 |
| Celebrity users (>1M followers) | 100,000 | Critical for fan-out strategy |
| Average post size (image) | 2 MB | After compression |
| Average post size (video) | 50 MB | Short-form videos |

## Document Structure

```
instagram_design/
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
   - Feed Generation (Push vs Pull vs Hybrid Fan-out)
   - Media Storage & CDN Pipeline
   - Feed Ranking & Personalization
   - Database Sharding Strategy
   - Caching Architecture
   - Search & Discovery
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Feed Generation | Hybrid Fan-out | Push for normal users, pull for celebrities (>10K followers) |
| Media Storage | S3 + CDN + Multi-resolution | Cost-effective with global low-latency delivery |
| Post Metadata | Sharded PostgreSQL | Strong consistency for writes, horizontal scaling |
| Feed Cache | Redis Sorted Sets | O(1) prepend, O(log n) range queries, TTL support |
| Social Graph | Cassandra + Redis | High-throughput reads/writes, denormalized for performance |
| Search | Elasticsearch | Full-text search on usernames, captions, hashtags |
| Message Queue | Kafka | Async fan-out, media processing, notifications |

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
│                       │   DB    │              │ Sharded │                  │
│                       └─────────┘              │   DB    │                  │
│                                                └────┬────┘                  │
│                                                     │                        │
│                                                     ▼                        │
│                                                ┌─────────┐                  │
│                                                │  Kafka  │                  │
│                                                └────┬────┘                  │
│                                                     │                        │
│                                                     ▼                        │
│                                                ┌─────────┐                  │
│                                                │ Workers │                  │
│                                                └─────────┘                  │
│                                                                              │
│  Problems:             Improvements:           Full Features:               │
│  • High latency        • Feed caching          • Hybrid fan-out            │
│  • No caching          • Async media proc      • Media CDN pipeline        │
│  • Celebrity storm     • Read replicas         • ML-based ranking          │
│  • Media bottleneck    • CDN integration       • Full observability        │
│  • Single DB           • Sharding              • Search & discovery        │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| Get Feed | < 200ms | 150ms |
| Post Photo | < 500ms | 400ms |
| Like/Comment | < 100ms | 80ms |
| Follow User | < 150ms | 100ms |
| Search | < 300ms | 250ms |
| Upload Media | < 3s | 2s |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
