# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: Provider Integration & Scraping Pipeline

### The Problem

V1's single crawler:
- 200 providers × ~5 min/provider = 17 hours to complete one cycle
- Prices are stale by the time the cycle finishes
- One provider API failure blocks the entire pipeline
- No respect for per-provider rate limits → risk of getting banned
- Crawl writes compete with search reads on the same DB

### Naive Approach

```python
# Single process, sequential
while True:
    for provider in all_providers:
        hotels = provider.api.get_all_hotels()     # Blocks for minutes
        for hotel in hotels:
            prices = provider.api.get_prices(hotel) # Blocks for seconds
            db.upsert(hotel, prices)                # Contends with reads
    sleep(1800)
```

### Optimized: Distributed Provider Crawlers with Priority Scheduling

```
┌────────────────────────────────────────────────────────────────────────────┐
│               DISTRIBUTED PROVIDER INTEGRATION PIPELINE                     │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────┐                                                      │
│  │  Crawl Scheduler │  Decides WHEN and WHAT to crawl:                     │
│  │                  │  • Hot hotels (NYC, Paris) → every 15 min            │
│  │  (Scheduler DB   │  • Warm hotels → every 2 hours                      │
│  │   + ZooKeeper)   │  • Cold hotels (low demand) → every 12 hours        │
│  │                  │  • Respects per-provider rate limits                 │
│  └────────┬─────────┘                                                      │
│           │                                                                 │
│           ▼                                                                 │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Kafka Topic: crawl-tasks                         │                      │
│  │                                                   │                      │
│  │  {provider_id, hotel_ids[], priority, rate_limit} │                      │
│  │  Partitioned by provider_id (rate limit isolation)│                      │
│  └────────────────────┬─────────────────────────────┘                      │
│                       │                                                     │
│       ┌───────────────┼───────────────┬───────────────┐                    │
│       ▼               ▼               ▼               ▼                    │
│  ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐                 │
│  │Booking  │    │Expedia  │    │Hotels   │    │Agoda    │                  │
│  │Crawler  │    │Crawler  │    │.com     │    │Crawler  │                  │
│  │Worker   │    │Worker   │    │Crawler  │    │Worker   │                  │
│  │         │    │         │    │Worker   │    │         │                  │
│  │Rate:    │    │Rate:    │    │Rate:    │    │Rate:    │                  │
│  │100/min  │    │60/min   │    │200/min  │    │80/min   │                  │
│  └────┬────┘    └────┬────┘    └────┬────┘    └────┬────┘                  │
│       │              │              │              │                        │
│       └──────────────┼──────────────┼──────────────┘                       │
│                      │              │                                       │
│                      ▼              ▼                                       │
│  ┌──────────────────────────────────────────────────┐                      │
│  │  Kafka Topic: raw-listings                        │                      │
│  │                                                   │                      │
│  │  {provider_id, provider_hotel_id, name, address, │                      │
│  │   lat, lng, prices[], photos[], fetched_at}       │                      │
│  └────────────────────┬─────────────────────────────┘                      │
│                       │                                                     │
│            ┌──────────┼──────────┐                                         │
│            ▼          ▼          ▼                                          │
│  ┌──────────────┐ ┌──────────┐ ┌──────────────┐                           │
│  │  Dedup &     │ │  Price   │ │  Hotel       │                            │
│  │  Identity    │ │  Updater │ │  Metadata    │                            │
│  │  Resolver    │ │  Service │ │  Updater     │                            │
│  └──────────────┘ └──────────┘ └──────────────┘                            │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Provider Adapter Pattern

Each provider has a different API. We normalize them via an adapter:

```python
class ProviderAdapter(ABC):
    """Each provider implements this interface."""

    @abstractmethod
    def fetch_hotels(self, region: str) -> List[RawHotelListing]:
        """Fetch hotel listings for a region."""
        pass

    @abstractmethod
    def fetch_prices(self, hotel_id: str, check_in: date, check_out: date) -> List[RawPrice]:
        """Fetch prices for specific dates."""
        pass

    @abstractmethod
    def get_deep_link(self, hotel_id: str, check_in: date, check_out: date) -> str:
        """Generate booking redirect URL."""
        pass


class BookingComAdapter(ProviderAdapter):
    """Booking.com uses REST API with OAuth2."""

    def __init__(self):
        self.rate_limiter = TokenBucket(rate=100, per=60)  # 100 req/min
        self.base_url = "https://api.booking.com/v2"

    def fetch_prices(self, hotel_id, check_in, check_out):
        self.rate_limiter.acquire()
        resp = requests.get(f"{self.base_url}/hotels/{hotel_id}/availability", params={
            "checkin": check_in.isoformat(),
            "checkout": check_out.isoformat(),
        }, headers={"Authorization": f"Bearer {self.token}"})
        return self._normalize_prices(resp.json())


class ExpediaAdapter(ProviderAdapter):
    """Expedia uses SOAP/XML API (legacy)."""

    def fetch_prices(self, hotel_id, check_in, check_out):
        self.rate_limiter.acquire()
        xml_body = self._build_xml_request(hotel_id, check_in, check_out)
        resp = requests.post(self.endpoint, data=xml_body,
                           headers={"Content-Type": "application/xml"})
        return self._parse_xml_prices(resp.text)
```

### Tiered Crawl Priority

```python
class CrawlScheduler:
    """
    Priority-based scheduling. Hot destinations crawled more frequently.
    """
    TIERS = {
        'HOT':  {'interval_min': 15,  'criteria': 'top 1000 searched hotels'},
        'WARM': {'interval_min': 120, 'criteria': 'searched in last 7 days'},
        'COLD': {'interval_min': 720, 'criteria': 'not searched recently'},
    }

    def schedule_next_batch(self):
        # Get hotels due for refresh, ordered by priority
        due_hotels = db.query("""
            SELECT h.hotel_id, h.tier, pl.provider_id, pl.listing_id
            FROM canonical_hotels h
            JOIN provider_listings pl ON h.hotel_id = pl.hotel_id
            WHERE pl.last_crawled_at < NOW() - INTERVAL '{tier_interval} minutes'
            ORDER BY
                CASE h.tier WHEN 'HOT' THEN 1 WHEN 'WARM' THEN 2 ELSE 3 END,
                pl.last_crawled_at ASC
            LIMIT 10000
        """)

        # Group by provider (rate limit isolation)
        by_provider = group_by(due_hotels, key=lambda h: h.provider_id)
        for provider_id, hotels in by_provider.items():
            kafka.produce("crawl-tasks", {
                "provider_id": provider_id,
                "hotel_ids": [h.listing_id for h in hotels],
                "priority": hotels[0].tier,
            })
```

### Performance Comparison

| Metric | V1 (Single Crawler) | Distributed Pipeline |
|--------|---------------------|---------------------|
| Full crawl cycle | ~17 hours | Continuous (priority-based) |
| Hot hotel price freshness | 17+ hours | 15 minutes |
| Provider failure impact | Blocks entire pipeline | Only affects that provider |
| Rate limit compliance | None (risk of ban) | Per-provider token bucket |
| Write-read contention | High (same DB) | None (write path separate from read) |
| Provider API diversity | Hard-coded for each | Adapter pattern, plug-and-play |

### Architecture Improvement

```
V1:  [Cron] → [Single DB] ← [API Servers]
                  ↑↓ contention

V2:  [Scheduler] → [Kafka] → [Provider Crawlers] → [Kafka] → [Consumers]
                                                                    │
                                                           Write to separate
                                                           stores (no contention)
```

---

## Deep Dive 2: Hotel Deduplication & Identity Resolution

### The Problem

The same hotel appears differently across providers:

```
Provider         Hotel Name                        Address
─────────────────────────────────────────────────────────────────────────
Booking.com      "Marriott Marquis"                "1535 Broadway, NYC"
Expedia          "New York Marriott Marquis Hotel"  "1535 Broadway, New York 10036"
Hotels.com       "Marriott Marquis Times Square"   "1535 Broadway"
Agoda            "NY Marriott Marquis"             "1535 Broadway, New York, NY"
Direct           "The Marriott Marquis New York"   "1535 B'way, New York"
```

V1's exact-match dedup catches **none of these** — user sees 5 duplicate hotels.

### Why This Is Hard

1. **Name variations**: Abbreviations, word order, added descriptors ("Hotel", "Resort")
2. **Address formatting**: "St" vs "Street", "NYC" vs "New York", zip code presence/absence
3. **Coordinate drift**: Providers report slightly different GPS coordinates (±50 meters)
4. **Chain vs property**: "Hilton Garden Inn JFK Airport" — is it the one on 148th or 155th St?
5. **False positives are worse than false negatives**: Merging two different hotels = showing wrong prices = terrible UX

### Naive Approach

```python
# Exact string match — catches ~20% of duplicates
def deduplicate(name, city):
    return db.query("SELECT * FROM hotels WHERE LOWER(name) = LOWER(%s) AND city = %s",
                    name.lower(), city)
```

### Optimized: Multi-Signal Identity Resolution Pipeline

```
┌────────────────────────────────────────────────────────────────────────────┐
│              HOTEL IDENTITY RESOLUTION PIPELINE                             │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Input: Raw listing from provider                                          │
│  ┌─────────────────────────────────────────────────────┐                   │
│  │ {name: "Marriott Marquis Times Square",              │                   │
│  │  address: "1535 Broadway", lat: 40.7589, lng: -73.98}│                   │
│  └───────────────────────┬─────────────────────────────┘                   │
│                          │                                                  │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────┐                  │
│  │  Stage 1: BLOCKING (Reduce candidate pairs)          │                  │
│  │                                                      │                  │
│  │  Instead of comparing against ALL 1M hotels:         │                  │
│  │  • Geo-block: Only hotels within 500m radius         │                  │
│  │  • City-block: Same city/region                      │                  │
│  │                                                      │                  │
│  │  1M hotels → ~50 candidates (99.995% eliminated)     │                  │
│  └───────────────────────┬──────────────────────────────┘                  │
│                          │                                                  │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────┐                  │
│  │  Stage 2: PAIRWISE COMPARISON (Multi-signal scoring) │                  │
│  │                                                      │                  │
│  │  For each candidate pair, compute:                   │                  │
│  │                                                      │                  │
│  │  ┌─────────────────────────────────────────────────┐ │                  │
│  │  │ Signal              │ Weight │ Method            │ │                  │
│  │  ├─────────────────────┼────────┼───────────────────┤ │                  │
│  │  │ Name similarity     │  0.30  │ Jaro-Winkler +   │ │                  │
│  │  │                     │        │ Token sort ratio  │ │                  │
│  │  │ Address similarity  │  0.25  │ Normalized addr + │ │                  │
│  │  │                     │        │ Levenshtein       │ │                  │
│  │  │ Geo proximity       │  0.25  │ Haversine distance│ │                  │
│  │  │                     │        │ (< 100m = 1.0)    │ │                  │
│  │  │ Phone/Website match │  0.10  │ Exact match       │ │                  │
│  │  │ Star rating match   │  0.05  │ Same ± 0.5       │ │                  │
│  │  │ Chain + brand match │  0.05  │ Known chain DB    │ │                  │
│  │  └─────────────────────┴────────┴───────────────────┘ │                  │
│  │                                                      │                  │
│  │  Composite score = weighted sum of all signals       │                  │
│  └───────────────────────┬──────────────────────────────┘                  │
│                          │                                                  │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────┐                  │
│  │  Stage 3: DECISION                                   │                  │
│  │                                                      │                  │
│  │  Score ≥ 0.90  →  AUTO-MERGE (high confidence)      │                  │
│  │  Score 0.70-0.89 → QUEUE FOR HUMAN REVIEW            │                  │
│  │  Score < 0.70  →  CREATE NEW CANONICAL HOTEL         │                  │
│  │                                                      │                  │
│  └───────────────────────┬──────────────────────────────┘                  │
│                          │                                                  │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────┐                  │
│  │  Stage 4: MERGE INTO CANONICAL HOTEL                 │                  │
│  │                                                      │                  │
│  │  • Pick best name (longest, most complete)           │                  │
│  │  • Pick best address (most structured)               │                  │
│  │  • Average GPS coordinates                           │                  │
│  │  • Union of amenities                                │                  │
│  │  • Best photos (highest resolution)                  │                  │
│  │  • Update provider_listings mapping table            │                  │
│  └──────────────────────────────────────────────────────┘                  │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Name Similarity Implementation

```python
from rapidfuzz import fuzz
import re

class HotelNameMatcher:
    """Multi-strategy name comparison."""

    # Common hotel suffixes to strip before comparison
    STRIP_WORDS = {'hotel', 'resort', 'suites', 'inn', 'motel', 'lodge',
                   'boutique', 'the', 'a', '&', 'and'}

    def normalize_name(self, name: str) -> str:
        """Strip common words, lowercase, remove punctuation."""
        name = name.lower()
        name = re.sub(r'[^\w\s]', '', name)
        tokens = [t for t in name.split() if t not in self.STRIP_WORDS]
        return ' '.join(sorted(tokens))  # Sort tokens for order-invariance

    def similarity(self, name_a: str, name_b: str) -> float:
        """Combine multiple string similarity methods."""
        norm_a = self.normalize_name(name_a)
        norm_b = self.normalize_name(name_b)

        # Strategy 1: Jaro-Winkler (good for prefix-heavy matches)
        jaro = fuzz.jaro_winkler_similarity(norm_a, norm_b) / 100

        # Strategy 2: Token sort ratio (order-invariant)
        token_sort = fuzz.token_sort_ratio(name_a.lower(), name_b.lower()) / 100

        # Strategy 3: Token set ratio (handles subset names)
        token_set = fuzz.token_set_ratio(name_a.lower(), name_b.lower()) / 100

        return max(jaro, token_sort, token_set)

    # Examples:
    # "Marriott Marquis" vs "New York Marriott Marquis Hotel"
    # → normalize: "marquis marriott" vs "marquis marriott new york"
    # → token_set_ratio = 100% (subset match)
    # → Score: 1.0 ✓
```

### Geo-Based Blocking

```python
from math import radians, cos, sin, asin, sqrt

def haversine_meters(lat1, lon1, lat2, lon2):
    """Distance in meters between two GPS points."""
    R = 6371000  # Earth radius in meters
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return 2 * R * asin(sqrt(a))

def find_candidates(lat, lng, radius_m=500):
    """Use PostGIS or geohash index to find nearby hotels."""
    # PostGIS spatial query — uses R-tree index, O(log n)
    return db.query("""
        SELECT hotel_id, name, address, latitude, longitude
        FROM canonical_hotels
        WHERE ST_DWithin(
            ST_MakePoint(longitude, latitude)::geography,
            ST_MakePoint(%s, %s)::geography,
            %s  -- radius in meters
        )
    """, lng, lat, radius_m)
    # Returns ~50 candidates from 1M hotels (99.995% pruned)
```

### Performance Comparison

| Metric | V1 (Exact Match) | Multi-Signal Dedup |
|--------|------------------|-------------------|
| Dedup accuracy (precision) | ~20% | > 95% |
| Dedup recall | ~15% | > 90% |
| Duplicate listings shown to user | 3-5 per hotel | ~1 (merged) |
| Comparison cost per listing | O(N) scan | O(1) geo-block + O(50) compare |
| False merge rate | 0% (too conservative) | < 1% (human review for ambiguous) |
| Time per listing | 500ms (full scan) | 20ms (geo-block + 50 comparisons) |

### Architecture Improvement

```
V1:  Raw Listing → Exact Name Match → Insert (duplicates everywhere)

V2:  Raw Listing → Geo-Block (50 candidates) → Multi-Signal Score
                                                      │
                                          ┌───────────┼───────────┐
                                          ▼           ▼           ▼
                                     Auto-Merge   Human Queue  New Hotel
                                     (≥0.90)      (0.70-0.89)  (<0.70)
```

---

## Deep Dive 3: Search & Geo-Filtering Architecture

### The Problem

V1 search: `WHERE city LIKE '%New York%' AND price BETWEEN 100 AND 500`
- Full table scan on 1M hotels + 50M price rows
- No geo-spatial search (can't search "hotels near Times Square")
- No relevance ranking
- No fuzzy matching ("new yok" returns nothing)
- 2-10 seconds per query

### Naive Approach

```sql
SELECT h.*, MIN(p.price_per_night) as lowest_price
FROM hotels h
JOIN prices p ON h.hotel_id = p.hotel_id
WHERE h.city LIKE '%New York%'
  AND p.price_per_night BETWEEN 100 AND 500
ORDER BY lowest_price
LIMIT 20;

-- Full table scan: O(N × M) where N = hotels, M = prices
-- No spatial index, no text relevance, no autocomplete
```

### Optimized: Elasticsearch with Geo + Nested Pricing

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    SEARCH ARCHITECTURE                                       │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐                                                          │
│  │  API Server  │                                                          │
│  │              │                                                          │
│  │  Search      │                                                          │
│  │  Request     │                                                          │
│  └──────┬───────┘                                                          │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │                    Elasticsearch Cluster                       │          │
│  │                                                               │          │
│  │  Index: hotels                                                │          │
│  │  ┌────────────────────────────────────────────────────────┐  │          │
│  │  │  Document per canonical hotel:                          │  │          │
│  │  │                                                         │  │          │
│  │  │  • hotel_id, name, description      (text, analyzed)   │  │          │
│  │  │  • location                          (geo_point)        │  │          │
│  │  │  • city, country                     (keyword)          │  │          │
│  │  │  • star_rating, user_rating          (float)            │  │          │
│  │  │  • amenities                         (keyword array)    │  │          │
│  │  │  • hotel_type                        (keyword)          │  │          │
│  │  │  • provider_count, review_count      (integer)          │  │          │
│  │  │  • photos                            (nested)           │  │          │
│  │  │                                                         │  │          │
│  │  │  • prices (nested array):                               │  │          │
│  │  │    [{provider_id, room_type, price_per_night,          │  │          │
│  │  │      check_in, check_out, free_cancellation,           │  │          │
│  │  │      breakfast_included, fetched_at}]                   │  │          │
│  │  │                                                         │  │          │
│  │  │  • lowest_price_cache                (float)            │  │          │
│  │  │  • popularity_score                  (float)            │  │          │
│  │  └────────────────────────────────────────────────────────┘  │          │
│  │                                                               │          │
│  │  Shards: 5 primary + 1 replica                               │          │
│  │  Routing: by geo-hash prefix (co-locate nearby hotels)       │          │
│  │                                                               │          │
│  └──────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │                    Autocomplete Index                          │          │
│  │                                                               │          │
│  │  Index: suggestions                                           │          │
│  │  • Cities + regions  (completion suggester)                   │          │
│  │  • Hotel names       (completion suggester)                   │          │
│  │  • Landmarks         (completion suggester)                   │          │
│  │  • Fuzzy matching    (edge_ngram tokenizer)                   │          │
│  │                                                               │          │
│  └──────────────────────────────────────────────────────────────┘          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Elasticsearch Mapping

```json
{
  "mappings": {
    "properties": {
      "hotel_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "hotel_name_analyzer",
        "fields": {
          "exact": { "type": "keyword" },
          "suggest": { "type": "completion", "contexts": [
            { "name": "city", "type": "category" }
          ]}
        }
      },
      "location": { "type": "geo_point" },
      "city": { "type": "keyword" },
      "country_code": { "type": "keyword" },
      "star_rating": { "type": "float" },
      "user_rating": { "type": "float" },
      "review_count": { "type": "integer" },
      "amenities": { "type": "keyword" },
      "hotel_type": { "type": "keyword" },
      "popularity_score": { "type": "float" },
      "lowest_price_cache": { "type": "float" },
      "prices": {
        "type": "nested",
        "properties": {
          "provider_id": { "type": "keyword" },
          "room_type": { "type": "text" },
          "price_per_night": { "type": "float" },
          "check_in": { "type": "date" },
          "check_out": { "type": "date" },
          "free_cancellation": { "type": "boolean" },
          "breakfast_included": { "type": "boolean" },
          "fetched_at": { "type": "date" }
        }
      }
    }
  }
}
```

### Search Query Construction

```python
def build_search_query(params):
    """Build Elasticsearch query from search parameters."""

    must_clauses = []
    filter_clauses = []

    # 1. Destination (text match OR geo)
    if params.latitude and params.longitude:
        # Geo-distance search (map view or "hotels near me")
        filter_clauses.append({
            "geo_distance": {
                "distance": f"{params.radius_km}km",
                "location": {"lat": params.latitude, "lon": params.longitude}
            }
        })
    else:
        # Text-based destination search
        must_clauses.append({
            "multi_match": {
                "query": params.destination,
                "fields": ["city^3", "name^2", "address"],
                "type": "best_fields",
                "fuzziness": "AUTO"  # Handles typos like "new yok"
            }
        })

    # 2. Star rating filter
    if params.star_rating:
        filter_clauses.append({
            "terms": {"star_rating": params.star_rating}
        })

    # 3. Amenities filter
    if params.amenities:
        for amenity in params.amenities:
            filter_clauses.append({"term": {"amenities": amenity}})

    # 4. Hotel type filter
    if params.hotel_type:
        filter_clauses.append({"terms": {"hotel_type": params.hotel_type}})

    # 5. Price range filter (nested query on prices)
    if params.min_price or params.max_price:
        price_range = {}
        if params.min_price:
            price_range["gte"] = params.min_price
        if params.max_price:
            price_range["lte"] = params.max_price

        filter_clauses.append({
            "nested": {
                "path": "prices",
                "query": {
                    "bool": {
                        "must": [
                            {"range": {"prices.price_per_night": price_range}},
                            {"term": {"prices.check_in": params.check_in}},
                            {"term": {"prices.check_out": params.check_out}},
                        ]
                    }
                }
            }
        })

    # 6. Free cancellation filter
    if params.free_cancellation:
        filter_clauses.append({
            "nested": {
                "path": "prices",
                "query": {"term": {"prices.free_cancellation": True}}
            }
        })

    # Build the final query
    query = {
        "bool": {
            "must": must_clauses,
            "filter": filter_clauses
        }
    }

    # 7. Sorting
    sort_map = {
        "price_asc":  [{"lowest_price_cache": "asc"}],
        "price_desc": [{"lowest_price_cache": "desc"}],
        "rating":     [{"user_rating": "desc"}],
        "popularity": [{"popularity_score": "desc"}],
        "distance":   [{"_geo_distance": {
            "location": {"lat": params.latitude, "lon": params.longitude},
            "order": "asc", "unit": "km"
        }}],
        "best_match": ["_score"],  # Default: relevance
    }

    return {
        "query": query,
        "sort": sort_map.get(params.sort, ["_score"]),
        "from": params.offset,
        "size": params.limit,
    }
```

### Autocomplete with Edge N-Grams

```json
{
  "settings": {
    "analysis": {
      "analyzer": {
        "autocomplete_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "edge_ngram_filter"]
        }
      },
      "filter": {
        "edge_ngram_filter": {
          "type": "edge_ngram",
          "min_gram": 2,
          "max_gram": 15
        }
      }
    }
  }
}
```

```
User types: "new yo"

Query: completion suggester on "suggestions" index
Results:
  1. [city]   "New York, NY, United States"  (847 hotels)
  2. [hotel]  "New York Marriott Marquis"     (★★★★)
  3. [hotel]  "New York Hilton Midtown"       (★★★★)
  4. [region] "New York State"                (3200 hotels)

Latency: < 30ms (completion suggesters are in-memory FSTs)
```

### Performance Comparison

| Metric | V1 (SQL LIKE) | Elasticsearch |
|--------|--------------|---------------|
| Search latency | 2-10 seconds | 50-200ms |
| Geo-spatial search | Not supported | Native (geo_point, geo_distance) |
| Fuzzy matching | None | Built-in (Levenshtein, edge_ngram) |
| Autocomplete | Not supported | < 30ms (completion suggester) |
| Price filtering | JOIN + scan | Nested query (indexed) |
| Relevance ranking | None (price sort only) | BM25 + custom scoring |
| Concurrent search QPS | ~500 (DB bottleneck) | 10,000+ (cluster scales horizontally) |

### Architecture Improvement

```
V1:  Client → API → PostgreSQL (LIKE scan on 1M rows)

V2:  Client → API → Elasticsearch (geo_point + nested + fuzzy)
                         │
                         └──── Indexes updated by pipeline consumers
                               (decoupled from search reads)
```

---

## Deep Dive 4: Real-Time Price Freshness & Caching

### The Problem

Hotel prices change every 15-30 minutes. V1 shows prices that are hours stale:
- User sees "$200/night" on our site
- Clicks to Booking.com → actual price is "$350"
- User loses trust, never returns
- Providers penalize us for showing inaccurate prices (lower ranking, API access revoked)

### The Freshness-Cost Trade-off

```
Freshness                          Cost
─────────                          ─────
Real-time (every search hits       $$$$$  (200+ providers × 10K searches/sec
  provider APIs live)                      = millions of API calls/sec — impossible)

15-minute refresh for all          $$$$   (1M hotels × 5 providers × 4/hour
                                          = 20M API calls/hour — expensive)

15-min hot, 6-hr cold (tiered)    $$     (1K hot × 5 × 4 + 999K × 5 × 0.17
                                          = 20K + 850K = 870K calls/hour — feasible)

On-demand (only when user          $      (Only for hotels users actually view
  views hotel detail page)                 — but search results have stale prices)
```

### Optimized: Tiered Refresh + On-Demand Live Pricing

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    PRICE FRESHNESS STRATEGY                                  │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Tier 1: HOT PRICES (Search Results Cache)                           │  │
│  │                                                                      │  │
│  │  What: Top ~1000 most-searched hotels per major destination          │  │
│  │  Where: Redis (hash per hotel, field per provider)                   │  │
│  │  Refresh: Every 15 minutes (proactive crawl)                        │  │
│  │  Latency: < 5ms read from Redis                                     │  │
│  │  Cost: ~20K API calls/hour                                          │  │
│  │                                                                      │  │
│  │  Redis Structure:                                                    │  │
│  │  KEY: price:{hotel_id}:{check_in}:{check_out}                       │  │
│  │  HASH:                                                               │  │
│  │    booking_001 → {"price": 299, "room": "Deluxe King", "ts": ...}  │  │
│  │    expedia_001 → {"price": 285, "room": "King Room", "ts": ...}    │  │
│  │  TTL: 30 minutes                                                     │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Tier 2: WARM PRICES (Elasticsearch Index)                           │  │
│  │                                                                      │  │
│  │  What: All hotels that were searched in the last 7 days             │  │
│  │  Where: Elasticsearch nested pricing field                          │  │
│  │  Refresh: Every 2-6 hours (batch crawl)                             │  │
│  │  Latency: Included in search response (no extra call)               │  │
│  │  Cost: ~850K API calls/hour                                         │  │
│  │                                                                      │  │
│  │  Shown in search results with "Price from 2 hours ago" label       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Tier 3: LIVE PRICES (On-Demand)                                     │  │
│  │                                                                      │  │
│  │  What: Triggered when user opens hotel detail page                  │  │
│  │  Where: Fan-out to all providers in parallel, stream results back   │  │
│  │  Refresh: Real-time (on click)                                      │  │
│  │  Latency: 1-3 seconds (provider API call)                           │  │
│  │  Cost: Only pay for what users actually view (~100K calls/hour)     │  │
│  │                                                                      │  │
│  │  Flow:                                                               │  │
│  │  User clicks hotel → API fans out to all providers in parallel      │  │
│  │  → Stream responses back as they arrive (SSE or WebSocket)          │  │
│  │  → Update Redis + ES with fresh prices (write-through)              │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Tier 4: COLD PRICES (Stale / No Data)                               │  │
│  │                                                                      │  │
│  │  What: Hotels not searched recently                                 │  │
│  │  Where: PostgreSQL (historical table)                               │  │
│  │  Refresh: Every 12-24 hours or never                                │  │
│  │  Shown as: "Check price" button (no price shown)                    │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Live Price Fan-Out (Hotel Detail Page)

```python
import asyncio
import aiohttp

class LivePriceFetcher:
    """Fan out to all providers in parallel, stream results."""

    async def fetch_live_prices(self, hotel_id: str, check_in: date,
                                 check_out: date, guests: int) -> AsyncIterator:
        # Get all provider listings for this hotel
        listings = db.query("""
            SELECT pl.listing_id, pl.provider_id, pl.provider_hotel_id,
                   p.name as provider_name, p.api_type
            FROM provider_listings pl
            JOIN providers p ON pl.provider_id = p.provider_id
            WHERE pl.hotel_id = %s AND p.is_active = true
        """, hotel_id)

        # Fan out to all providers in parallel
        tasks = []
        for listing in listings:
            adapter = get_adapter(listing.provider_id)
            task = asyncio.create_task(
                self._fetch_with_timeout(adapter, listing, check_in, check_out, guests)
            )
            tasks.append(task)

        # Yield results as they complete (fastest provider first)
        for coro in asyncio.as_completed(tasks, timeout=3.0):
            try:
                result = await coro
                if result:
                    # Write-through: update cache with fresh price
                    await self._update_cache(hotel_id, check_in, check_out, result)
                    yield result
            except asyncio.TimeoutError:
                yield {"provider": listing.provider_name, "status": "timeout"}
            except Exception as e:
                yield {"provider": listing.provider_name, "status": "error", "error": str(e)}

    async def _fetch_with_timeout(self, adapter, listing, check_in, check_out, guests):
        """Fetch prices from a single provider with 3s timeout."""
        async with aiohttp.ClientSession() as session:
            prices = await adapter.fetch_prices(
                listing.provider_hotel_id, check_in, check_out
            )
            return {
                "provider_id": listing.provider_id,
                "provider": listing.provider_name,
                "status": "updated",
                "rooms": prices,
                "fetched_at": datetime.utcnow().isoformat()
            }

    async def _update_cache(self, hotel_id, check_in, check_out, result):
        """Write-through: update Redis + queue ES update."""
        cache_key = f"price:{hotel_id}:{check_in}:{check_out}"
        redis.hset(cache_key, result["provider_id"], json.dumps(result))
        redis.expire(cache_key, 1800)  # 30 min TTL

        # Async ES update (don't block the response)
        kafka.produce("price-updates", {
            "hotel_id": hotel_id,
            "check_in": str(check_in),
            "check_out": str(check_out),
            **result
        })
```

### Caching Architecture

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    CACHING LAYERS                                            │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Client Request                                                            │
│      │                                                                      │
│      ▼                                                                      │
│  ┌──────────────────────────────────────────┐                              │
│  │  CDN (CloudFront)                         │                              │
│  │  • Static hotel photos                    │  TTL: 24 hours              │
│  │  • Popular destination pages              │  TTL: 5 minutes             │
│  │  • Autocomplete suggestions               │  TTL: 1 hour               │
│  └────────────────┬─────────────────────────┘                              │
│                   │ MISS                                                     │
│                   ▼                                                          │
│  ┌──────────────────────────────────────────┐                              │
│  │  API Gateway Cache (Local / Nginx)        │                              │
│  │  • Identical search query dedup           │  TTL: 60 seconds            │
│  │    (many users search "NYC July 15-18")  │                              │
│  └────────────────┬─────────────────────────┘                              │
│                   │ MISS                                                     │
│                   ▼                                                          │
│  ┌──────────────────────────────────────────┐                              │
│  │  Redis (Application Cache)                │                              │
│  │  • Hot hotel prices                       │  TTL: 30 minutes            │
│  │  • Search result pages                    │  TTL: 5 minutes             │
│  │  • Hotel metadata                         │  TTL: 1 hour               │
│  │  • Recently viewed (per user)             │  TTL: 7 days               │
│  └────────────────┬─────────────────────────┘                              │
│                   │ MISS                                                     │
│                   ▼                                                          │
│  ┌──────────────────────────────────────────┐                              │
│  │  Elasticsearch                            │                              │
│  │  • Hotel search (primary search engine)   │  Updated by pipeline        │
│  │  • Contains warm pricing data             │                              │
│  └──────────────────────────────────────────┘                              │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Cache Key Design

```
Search results:   search:{hash(destination+dates+guests+filters+sort+page)}
                  TTL: 5 min | Invalidation: price update for any hotel in results

Hotel prices:     price:{hotel_id}:{check_in}:{check_out}
                  Hash fields: provider_id → {price, room_type, fetched_at}
                  TTL: 30 min | Refreshed by crawlers + live fetch write-through

Hotel metadata:   hotel:{hotel_id}
                  TTL: 1 hour | Invalidated on metadata crawl update

Autocomplete:     autocomplete:{prefix}
                  TTL: 1 hour | Rebuilt on hotel index change
```

### Performance Comparison

| Metric | V1 (No Cache, 30-min Crawl) | Tiered Caching |
|--------|---------------------------|----------------|
| Price freshness (hot) | 17+ hours | 15 minutes |
| Price freshness (on detail) | 17+ hours | Real-time (1-3s) |
| Search response time | 2-10 seconds | 50-200ms (ES + Redis) |
| DB load (search) | 10K QPS | < 500 QPS (95% cache hit) |
| Provider API cost | Crawl everything | Smart: hot=frequent, cold=rare |
| User trust (price accuracy) | Low (stale prices) | High (fresh + "price from X min ago") |

### Architecture Improvement

```
V1:  Client → API → PostgreSQL (stale prices, full scan)

V2:  Client → CDN → API Gateway Cache → Redis (hot prices)
                                            │
                                            └→ Elasticsearch (warm prices)
                                                    │
                                                    └→ Live Fan-Out (real-time on detail)
```

---

## Deep Dive 5: Ranking & Results Assembly

### The Problem

V1 sorts by price only:
- Cheap but terrible hotels (1-star, bad reviews) rank first
- No relevance to user's actual search intent
- No consideration of provider trust score
- No consideration of deal quality (is $200 good for NYC in July?)
- Results assembly requires N+1 queries (1 search + N price fetches)

### Optimized: Multi-Signal Ranking + Single-Query Assembly

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    RANKING & ASSEMBLY PIPELINE                               │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Search Query                                                              │
│      │                                                                      │
│      ▼                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Stage 1: RETRIEVAL (Elasticsearch)                          │          │
│  │                                                              │          │
│  │  • Geo-filter + text match + amenity filter                 │          │
│  │  • Returns top 200 candidates (over-fetch for ranking)      │          │
│  │  • Each result includes: hotel metadata + nested prices     │          │
│  │  • Single query — no N+1 problem                            │          │
│  └───────────────────────┬──────────────────────────────────────┘          │
│                          │ 200 candidates                                   │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Stage 2: PRICE ENRICHMENT                                   │          │
│  │                                                              │          │
│  │  For top 200 candidates:                                    │          │
│  │  • Check Redis for fresh prices                             │          │
│  │  • If Redis has fresher data → override ES price            │          │
│  │  • If no data → use ES price (mark as "from X hours ago")  │          │
│  │                                                              │          │
│  │  Single MGET to Redis: O(1) per hotel                       │          │
│  └───────────────────────┬──────────────────────────────────────┘          │
│                          │ 200 candidates + fresh prices                    │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Stage 3: SCORING (Application Layer)                        │          │
│  │                                                              │          │
│  │  final_score = Σ (weight_i × signal_i)                      │          │
│  │                                                              │          │
│  │  ┌─────────────────────────┬────────┬──────────────────────┐ │          │
│  │  │ Signal                  │ Weight │ How                   │ │          │
│  │  ├─────────────────────────┼────────┼──────────────────────┤ │          │
│  │  │ Text relevance          │  0.15  │ ES _score (BM25)     │ │          │
│  │  │ Price competitiveness   │  0.25  │ percentile in dest   │ │          │
│  │  │ User rating             │  0.20  │ rating / 10          │ │          │
│  │  │ Review count (log)      │  0.05  │ log10(reviews)/5     │ │          │
│  │  │ Provider count          │  0.05  │ providers / max      │ │          │
│  │  │ Price freshness         │  0.10  │ decay by age         │ │          │
│  │  │ Deal quality            │  0.10  │ vs historical avg    │ │          │
│  │  │ Geo distance            │  0.10  │ 1 / (1 + km)        │ │          │
│  │  └─────────────────────────┴────────┴──────────────────────┘ │          │
│  │                                                              │          │
│  │  If user selected sort=price_asc: override with price sort  │          │
│  │  "best_match" sort uses the composite score                  │          │
│  └───────────────────────┬──────────────────────────────────────┘          │
│                          │ Sorted + scored                                  │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Stage 4: ASSEMBLY (Top 20 results)                          │          │
│  │                                                              │          │
│  │  For each of top 20 hotels:                                 │          │
│  │  • Attach all provider prices (sorted by price)             │          │
│  │  • Mark lowest price provider                               │          │
│  │  • Add freshness label ("5 min ago", "2 hours ago")         │          │
│  │  • Generate provider deep-links                             │          │
│  │  • Add price_trend (stable / dropping / rising)             │          │
│  │  • Select best thumbnail photo                              │          │
│  └──────────────────────────────────────────────────────────────┘          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Scoring Implementation

```python
class HotelRanker:
    """Multi-signal hotel ranking for "best match" sort."""

    def score(self, hotel, search_context):
        signals = {}

        # 1. Text relevance (from ES _score, normalized 0-1)
        signals['relevance'] = min(hotel.es_score / search_context.max_es_score, 1.0)

        # 2. Price competitiveness (cheaper relative to destination = better)
        # Percentile rank: 0 = most expensive, 1 = cheapest
        signals['price'] = 1.0 - (hotel.lowest_price - search_context.min_price) / \
                           (search_context.max_price - search_context.min_price + 0.01)

        # 3. User rating (normalized 0-1)
        signals['rating'] = hotel.user_rating / 10.0

        # 4. Review volume (log scale, capped)
        signals['reviews'] = min(math.log10(max(hotel.review_count, 1)) / 5.0, 1.0)

        # 5. Provider coverage (more providers = more price competition)
        signals['providers'] = hotel.provider_count / search_context.max_provider_count

        # 6. Price freshness (exponential decay)
        age_minutes = (now() - hotel.price_fetched_at).total_seconds() / 60
        signals['freshness'] = math.exp(-age_minutes / 60)  # Half-life: ~1 hour

        # 7. Deal quality (vs 30-day average price for this hotel)
        if hotel.avg_30d_price:
            discount = (hotel.avg_30d_price - hotel.lowest_price) / hotel.avg_30d_price
            signals['deal'] = max(min(discount, 1.0), 0.0)  # Clamp 0-1
        else:
            signals['deal'] = 0.5  # Unknown = neutral

        # 8. Geo distance (inverse, closer = better)
        if search_context.center_point:
            signals['distance'] = 1.0 / (1.0 + hotel.distance_km)
        else:
            signals['distance'] = 0.5

        # Weighted sum
        weights = {
            'relevance': 0.15, 'price': 0.25, 'rating': 0.20,
            'reviews': 0.05, 'providers': 0.05, 'freshness': 0.10,
            'deal': 0.10, 'distance': 0.10
        }

        return sum(weights[k] * signals[k] for k in weights)
```

### Results Assembly (Zero N+1)

```python
async def search_hotels(params):
    """Full search flow: single ES query + Redis enrichment + ranking."""

    # Step 1: Elasticsearch query (returns hotels + nested prices)
    es_results = await elasticsearch.search(
        index="hotels",
        body=build_search_query(params),
        size=200  # Over-fetch for re-ranking
    )
    # This is ONE query that returns hotels WITH their prices — no N+1

    # Step 2: Batch-enrich with Redis (fresh prices)
    hotel_ids = [h['_source']['hotel_id'] for h in es_results['hits']['hits']]
    cache_key_pattern = f"price:{{}}:{params.check_in}:{params.check_out}"

    # Single MGET: fetch all hotel prices in one round-trip
    pipeline = redis.pipeline()
    for hotel_id in hotel_ids:
        pipeline.hgetall(cache_key_pattern.format(hotel_id))
    cached_prices = await pipeline.execute()

    # Step 3: Merge ES prices with Redis prices (prefer fresher)
    enriched_hotels = []
    for i, hit in enumerate(es_results['hits']['hits']):
        hotel = hit['_source']
        hotel['es_score'] = hit['_score']

        # Override with Redis if fresher
        if cached_prices[i]:
            hotel['prices'] = merge_prices(hotel.get('prices', []), cached_prices[i])

        enriched_hotels.append(hotel)

    # Step 4: Score and rank
    search_context = build_search_context(enriched_hotels, params)
    ranker = HotelRanker()

    if params.sort == 'best_match':
        enriched_hotels.sort(key=lambda h: ranker.score(h, search_context), reverse=True)
    elif params.sort == 'price_asc':
        enriched_hotels.sort(key=lambda h: h.get('lowest_price', float('inf')))
    elif params.sort == 'rating':
        enriched_hotels.sort(key=lambda h: h.get('user_rating', 0), reverse=True)

    # Step 5: Assemble top 20
    results = enriched_hotels[:params.limit]
    for hotel in results:
        hotel['prices'] = sorted(hotel['prices'], key=lambda p: p['price_per_night'])
        hotel['lowest_price'] = hotel['prices'][0]['price_per_night'] if hotel['prices'] else None
        hotel['price_trend'] = compute_trend(hotel['hotel_id'])
        hotel['deep_links'] = generate_deep_links(hotel, params)

    return results
```

### Performance Comparison

| Metric | V1 (Price-Only Sort + N+1) | Multi-Signal Ranking |
|--------|---------------------------|---------------------|
| Ranking quality | Price only (bad hotels first) | Multi-signal (relevant, good, affordable) |
| DB round-trips per search | 21 (1 + 20 hotels) | 2 (1 ES + 1 Redis MGET) |
| Search latency | 2-10 seconds | 100-350ms |
| User engagement (CTR) | Low (irrelevant results) | Higher (best match = better UX) |
| Freshness visibility | None | "Price from X min ago" labels |
| Deal indicators | None | "15% below avg" badges |

### Architecture Improvement

```
V1:  Search → 1 SQL query → 20 price queries → sort by price → return

V2:  Search → 1 ES query (hotels + prices) → 1 Redis MGET (fresh prices)
       → Multi-signal scoring → Assemble top 20 → return

     Total: 2 round-trips (ES + Redis) vs 21 round-trips (PostgreSQL)
```

---

## Summary: All Deep Dives Impact

```
┌─────────────────────────┬──────────────────────┬──────────────────────┐
│      Deep Dive          │    Problem Solved    │    Key Metric        │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 1. Provider Pipeline    │ Sequential crawling  │ 17hr → 15min refresh │
│                         │ Stale prices         │                      │
│                         │ Write-read contention│                      │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 2. Hotel Dedup          │ Duplicate listings   │ 20% → 95%+ accuracy │
│                         │ (5 copies per hotel) │                      │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 3. Search Architecture  │ SQL LIKE scan        │ 2-10s → 50-200ms    │
│                         │ No geo, no fuzzy     │                      │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 4. Price Freshness      │ Stale prices         │ 17hr → 15min (hot)  │
│    & Caching            │ No caching           │ Real-time (on-demand)│
│                         │ High DB load         │ 95% cache hit rate   │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 5. Ranking & Assembly   │ Price-only sort      │ Multi-signal ranking │
│                         │ N+1 queries          │ 21 → 2 round trips  │
└─────────────────────────┴──────────────────────┴──────────────────────┘
```

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
