# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Hotel Search | Search hotels by destination (city/region/coordinates), check-in/check-out dates, guests, and rooms |
| FR-02 | Price Comparison | Show prices for the same hotel across multiple providers side-by-side |
| FR-03 | Hotel Deduplication | Identify and merge the same hotel listed under different names/IDs across providers |
| FR-04 | Filtering | Filter by price range, star rating, amenities, hotel type, free cancellation, etc. |
| FR-05 | Sorting | Sort by price, rating, distance, popularity, or "best match" |
| FR-06 | Hotel Detail | Show hotel info, photos, amenities, reviews summary, and all provider prices |
| FR-07 | Provider Redirect | Redirect user to provider's booking page with deep-link (affiliate model) |
| FR-08 | Autocomplete | Location/hotel name autocomplete with type-ahead suggestions |
| FR-09 | Map View | Show hotel results on a map with price pins |
| FR-10 | Price Alerts | Notify users when price drops for a tracked hotel/destination |
| FR-11 | Recently Viewed | Show user's recently viewed hotels |
| FR-12 | Multi-Currency | Display prices in user's preferred currency |

### Priority Matrix

```
                        IMPACT
                    Low         High
                ┌───────────┬───────────┐
           High │  FR-11    │  FR-01    │
                │  FR-12    │  FR-02    │
     FREQUENCY  │           │  FR-03    │
                │           │  FR-04    │
                ├───────────┼───────────┤
           Low  │  FR-10    │  FR-05    │
                │  FR-09    │  FR-06    │
                │           │  FR-07    │
                │           │  FR-08    │
                └───────────┴───────────┘
```

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.99% | Users leave immediately if search is down; direct revenue loss |
| **Search Latency** | P99 < 500ms | Users expect instant results; 1s delay = 7% conversion drop |
| **Price Freshness** | < 30 minutes | Stale prices = user frustration on redirect; provider trust issues |
| **Throughput - Search** | 10K+ queries/sec | Peak travel booking season (holidays, summer) |
| **Throughput - Ingestion** | 100K price updates/sec | 200+ providers pushing price changes continuously |
| **Deduplication Accuracy** | > 95% precision, > 90% recall | False merges worse than showing duplicates |
| **Scalability** | Horizontal | Must handle 3-5x spikes (holiday season, flash sales) |
| **Data Retention** | 30 days pricing history, indefinite hotel metadata | Historical pricing for alerts; hotel data is evergreen |
| **Geo Coverage** | Global | Hotels in 200+ countries, search in local language |

### CAP Theorem Trade-offs

```
    Hotel Metadata (name, address, photos): CP
    - Must be consistent — wrong hotel info = terrible UX
    - Dedup decisions must be durable

    Price Data: AP
    - Prices can be slightly stale (15-30 min acceptable)
    - Search must always return results, even with some stale prices
    - Eventual consistency is fine for pricing

    Search Index: AP
    - Always available for search queries
    - Slightly stale index acceptable (new hotel takes minutes to appear)
```

---

## 3. Scale Estimation

### Data Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Unique hotels globally | ~1 million | After dedup across providers |
| Hotel providers | 200+ | OTAs + chains + meta-search |
| Raw listings (pre-dedup) | ~5 million | Avg hotel on 5 providers |
| Room types per hotel | ~10 | Standard, Deluxe, Suite, etc. |
| Price entries (hotel × room × provider) | 50 million | 1M × 10 × 5 |
| Price updates/day | ~500 million | Each entry updates ~10 times/day |
| Photos per hotel | ~30 | Avg across providers |
| Reviews per hotel (aggregated score) | Summary only | We aggregate, not store full reviews |

### Storage Estimation

| Data Type | Size | Total |
|-----------|------|-------|
| Hotel metadata (1M hotels × 5 KB) | 5 GB | Relatively small |
| Photo URLs + CDN references | 2 GB | URLs only, photos on CDN |
| Price entries (50M × 200 bytes) | 10 GB | Current prices |
| Price history (30 days) | 300 GB | For alerts and trend analysis |
| Search index (Elasticsearch) | ~30 GB | Hotel metadata + pricing + geo |
| Dedup mapping tables | 1 GB | Cross-provider identity map |
| **Total** | | **~350 GB active** |

### Throughput Estimation

| Operation | QPS (avg) | QPS (peak) |
|-----------|-----------|------------|
| Hotel search | 2,300 | 10,000 |
| Autocomplete | 5,000 | 20,000 |
| Hotel detail (with prices) | 1,500 | 6,000 |
| Price ingestion (from providers) | 6,000 | 25,000 |
| Provider redirect clicks | 120 | 500 |
| Price alert checks | 500 | 2,000 |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────────┐        ┌──────────────┐
    │              │ 1     N │                  │ N    1 │              │
    │   Provider   │────────►│  ProviderListing │───────►│CanonicalHotel│
    │              │  has    │  (raw listing)   │maps to │  (deduped)   │
    └──────────────┘         └────────┬─────────┘        └──────┬───────┘
                                      │                         │
                                      │ 1                       │ 1
                                      │                         │
                                      ▼                         ▼
                             ┌──────────────────┐      ┌──────────────────┐
                             │                  │      │                  │
                             │   PriceEntry     │      │    RoomType      │
                             │  (per room type, │      │                  │
                             │   per provider)  │      └──────────────────┘
                             └──────────────────┘
                                                        ┌──────────────┐
    ┌──────────────┐                                    │              │
    │              │ N     M                            │   Location   │
    │     User     │─────────────────────────────────►  │  (city/area) │
    │              │ searches                            └──────────────┘
    └──────┬───────┘
           │
           │ 1     N
           ▼
    ┌──────────────────┐
    │   PriceAlert     │
    │  (user watches   │
    │   hotel+dates)   │
    └──────────────────┘
```

### Entity: Provider

| Field | Type | Description |
|-------|------|-------------|
| provider_id | UUID (PK) | Unique identifier |
| name | VARCHAR(200) | Provider name (e.g., "Booking.com") |
| api_type | ENUM | 'REST_API', 'SCRAPER', 'FEED', 'WEBHOOK' |
| base_url | VARCHAR(500) | API base URL |
| rate_limit_rpm | INT | Max requests per minute allowed |
| avg_response_time_ms | INT | Typical API response time |
| trust_score | FLOAT | 0.0-1.0 reliability/accuracy score |
| is_active | BOOLEAN | Whether provider is enabled |
| supported_currencies | JSONB | Array of supported currency codes |
| last_sync_at | TIMESTAMP | Last successful full sync |

```json
{
  "provider_id": "prv_booking_001",
  "name": "Booking.com",
  "api_type": "REST_API",
  "base_url": "https://api.booking.com/v2",
  "rate_limit_rpm": 6000,
  "avg_response_time_ms": 200,
  "trust_score": 0.95,
  "is_active": true,
  "supported_currencies": ["USD", "EUR", "GBP", "JPY"],
  "last_sync_at": "2024-06-20T16:00:00Z"
}
```

### Entity: CanonicalHotel (Deduplicated)

| Field | Type | Description |
|-------|------|-------------|
| hotel_id | UUID (PK) | Canonical unique identifier |
| name | VARCHAR(500) | Best name across providers |
| description | TEXT | Best description |
| address | VARCHAR(500) | Normalized street address |
| city | VARCHAR(200) | City name |
| country_code | VARCHAR(3) | ISO 3166-1 alpha-2 |
| latitude | DECIMAL(10,7) | GPS latitude |
| longitude | DECIMAL(10,7) | GPS longitude |
| star_rating | DECIMAL(2,1) | 1.0 - 5.0 star rating |
| user_rating | DECIMAL(2,1) | Aggregated user rating 1.0-10.0 |
| review_count | INT | Total reviews across providers |
| amenities | JSONB | Array of amenity tags |
| hotel_type | ENUM | 'HOTEL', 'RESORT', 'HOSTEL', 'APARTMENT', 'BNB', 'VILLA' |
| photo_urls | JSONB | Array of best photo URLs |
| provider_count | INT | Number of providers listing this hotel |
| created_at | TIMESTAMP | When first identified |
| updated_at | TIMESTAMP | Last metadata update |

```json
{
  "hotel_id": "htl_marriott_nyc_001",
  "name": "New York Marriott Marquis",
  "description": "Iconic hotel in the heart of Times Square...",
  "address": "1535 Broadway, New York, NY 10036",
  "city": "New York",
  "country_code": "US",
  "latitude": 40.7589,
  "longitude": -73.9860,
  "star_rating": 4.0,
  "user_rating": 8.4,
  "review_count": 24500,
  "amenities": ["wifi", "pool", "gym", "restaurant", "bar", "spa", "parking", "concierge"],
  "hotel_type": "HOTEL",
  "photo_urls": [
    "https://cdn.hotelagg.com/photos/htl_marriott_nyc_001/exterior.jpg",
    "https://cdn.hotelagg.com/photos/htl_marriott_nyc_001/lobby.jpg"
  ],
  "provider_count": 7,
  "created_at": "2023-01-15T10:00:00Z",
  "updated_at": "2024-06-20T16:30:00Z"
}
```

### Entity: ProviderListing

| Field | Type | Description |
|-------|------|-------------|
| listing_id | UUID (PK) | Unique listing identifier |
| provider_id | UUID (FK) | Which provider |
| hotel_id | UUID (FK, nullable) | Mapped canonical hotel (null if unmatched) |
| provider_hotel_id | VARCHAR(200) | Provider's own hotel ID |
| provider_hotel_name | VARCHAR(500) | Name as listed on provider |
| provider_address | VARCHAR(500) | Address as listed on provider |
| latitude | DECIMAL(10,7) | Provider's GPS coordinates |
| longitude | DECIMAL(10,7) | Provider's GPS coordinates |
| deep_link_template | VARCHAR(2000) | URL template for booking redirect |
| match_confidence | FLOAT | 0.0-1.0 confidence of hotel_id mapping |
| is_verified | BOOLEAN | Human-verified mapping |
| last_crawled_at | TIMESTAMP | Last price fetch |

```json
{
  "listing_id": "lst_bkg_marriott_001",
  "provider_id": "prv_booking_001",
  "hotel_id": "htl_marriott_nyc_001",
  "provider_hotel_id": "BKG-NYC-12345",
  "provider_hotel_name": "Marriott Marquis Times Square",
  "provider_address": "1535 Broadway, New York",
  "latitude": 40.7589,
  "longitude": -73.9861,
  "deep_link_template": "https://www.booking.com/hotel/us/marriott-marquis.html?checkin={checkin}&checkout={checkout}&aid=12345",
  "match_confidence": 0.98,
  "is_verified": true,
  "last_crawled_at": "2024-06-20T16:45:00Z"
}
```

### Entity: PriceEntry

| Field | Type | Description |
|-------|------|-------------|
| price_id | UUID (PK) | Unique identifier |
| listing_id | UUID (FK) | Provider listing |
| hotel_id | UUID (FK) | Canonical hotel (denormalized for fast queries) |
| provider_id | UUID (FK) | Provider (denormalized) |
| room_type | VARCHAR(200) | Room type description |
| check_in | DATE | Check-in date |
| check_out | DATE | Check-out date |
| price_per_night | DECIMAL(10,2) | Price per night |
| total_price | DECIMAL(10,2) | Total stay price |
| currency | VARCHAR(3) | ISO 4217 currency code |
| taxes_included | BOOLEAN | Whether price includes taxes |
| free_cancellation | BOOLEAN | Free cancellation available |
| breakfast_included | BOOLEAN | Breakfast included |
| availability | ENUM | 'AVAILABLE', 'FEW_LEFT', 'SOLD_OUT' |
| fetched_at | TIMESTAMP | When this price was fetched |
| expires_at | TIMESTAMP | When this price is considered stale |

```json
{
  "price_id": "prc_abc123",
  "listing_id": "lst_bkg_marriott_001",
  "hotel_id": "htl_marriott_nyc_001",
  "provider_id": "prv_booking_001",
  "room_type": "Deluxe King Room",
  "check_in": "2024-07-15",
  "check_out": "2024-07-18",
  "price_per_night": 299.00,
  "total_price": 897.00,
  "currency": "USD",
  "taxes_included": false,
  "free_cancellation": true,
  "breakfast_included": false,
  "availability": "AVAILABLE",
  "fetched_at": "2024-06-20T16:45:00Z",
  "expires_at": "2024-06-20T17:15:00Z"
}
```

### Entity: PriceAlert

| Field | Type | Description |
|-------|------|-------------|
| alert_id | UUID (PK) | Unique identifier |
| user_id | UUID (FK) | User who set the alert |
| hotel_id | UUID (FK) | Target hotel |
| check_in | DATE | Desired check-in |
| check_out | DATE | Desired check-out |
| target_price | DECIMAL(10,2) | Notify if price drops below |
| currency | VARCHAR(3) | Price currency |
| current_lowest | DECIMAL(10,2) | Current lowest known price |
| is_active | BOOLEAN | Whether alert is active |
| created_at | TIMESTAMP | When alert was created |
| last_notified_at | TIMESTAMP | Last notification sent |

```json
{
  "alert_id": "alt_user123_htl001",
  "user_id": "usr_john_doe",
  "hotel_id": "htl_marriott_nyc_001",
  "check_in": "2024-07-15",
  "check_out": "2024-07-18",
  "target_price": 250.00,
  "currency": "USD",
  "current_lowest": 299.00,
  "is_active": true,
  "created_at": "2024-06-18T10:00:00Z",
  "last_notified_at": null
}
```

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| Provider → ProviderListing | One-to-Many | A provider has many raw hotel listings |
| CanonicalHotel → ProviderListing | One-to-Many | A canonical hotel maps to listings across providers |
| ProviderListing → PriceEntry | One-to-Many | Each listing has prices for different dates/rooms |
| CanonicalHotel → PriceEntry | One-to-Many | Denormalized: hotel has prices from all providers |
| User → PriceAlert | One-to-Many | User can set multiple price alerts |
| PriceAlert → CanonicalHotel | Many-to-One | Alert targets a specific hotel |

---

**Next** → [🔄 API Design](02-api-design.md)
