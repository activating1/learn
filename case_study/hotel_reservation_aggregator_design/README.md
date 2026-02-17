# 🏨 Hotel Reservation Aggregator - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable hotel search aggregator similar to Trivago, Kayak, or Google Hotels. The system aggregates hotel listings from hundreds of providers (Booking.com, Expedia, Hotels.com, etc.), deduplicates listings across providers, compares prices in real-time, and powers fast geo-based search with rich filtering.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Daily Active Users (DAU) | 20 million | Global hotel searchers |
| Monthly Active Users (MAU) | 80 million | |
| Hotel providers | 200+ | OTAs, direct hotel chains, meta-search partners |
| Unique hotels globally | ~1 million | After deduplication across providers |
| Raw listings (pre-dedup) | ~5 million | Same hotel listed on avg 5 providers |
| Search queries/day | 200 million | ~10 searches/active user |
| Price checks/day | 2 billion | Each search fans out to multiple providers |
| Avg price change frequency | Every 15-30 min | Hotel prices are highly dynamic |
| Booking redirect clicks/day | 10 million | ~5% CTR on search results |

## Document Structure

```
hotel_reservation_aggregator_design/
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
   - Provider Integration & Scraping Pipeline
   - Hotel Deduplication & Identity Resolution
   - Search & Geo-Filtering Architecture
   - Real-Time Price Freshness & Caching
   - Ranking & Results Assembly
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Provider Ingestion | Async crawlers + webhook listeners | Handle diverse provider APIs & rate limits |
| Hotel Deduplication | Name/Address fuzzy match + Geo-proximity + ML classifier | Same hotel appears differently across providers |
| Search | Elasticsearch with geo_point + nested pricing | Complex geo + filter + sort queries at scale |
| Price Freshness | Tiered refresh (hot/warm/cold) + on-demand live pricing | Balance API cost vs freshness |
| Caching | Redis (hot prices) + CDN (static hotel data) | Sub-200ms search response |
| Ranking | Multi-signal scoring (price, rating, relevance, provider trust) | Best user experience |

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| Hotel Search | < 500ms | 350ms |
| Autocomplete | < 100ms | 60ms |
| Hotel Detail + Prices | < 300ms | 200ms |
| Live Price Refresh | < 3s | 2s |
| Price Freshness | < 30 min | 15 min (hot), 6hr (cold) |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
