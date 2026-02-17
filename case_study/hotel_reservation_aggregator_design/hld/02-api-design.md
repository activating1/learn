# 🔄 API Design

[← Previous: Requirements & Entities](01-requirements-and-entities.md) | [Next: Basic HLD →](03-basic-hld.md)

---

## 1. API Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              API DOMAINS                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   🔍 SEARCH     │    │   🏨 HOTEL      │    │   💰 PRICE      │         │
│  │                 │    │                 │    │                 │         │
│  │ • Search Hotels │    │ • Hotel Detail  │    │ • Live Prices   │         │
│  │ • Autocomplete  │    │ • Hotel Photos  │    │ • Price History │         │
│  │ • Map Search    │    │ • Amenities     │    │ • Price Alerts  │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   🔗 REDIRECT   │    │   👤 USER       │    │   📍 LOCATION   │         │
│  │                 │    │                 │    │                 │         │
│  │ • Provider Link │    │ • Recently Viewed│   │ • Popular Dest  │         │
│  │ • Click Track   │    │ • Preferences   │    │ • Nearby Hotels │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Common Response Format

### Success Response

```json
{
  "success": true,
  "data": { },
  "meta": {
    "request_id": "req_abc123",
    "timestamp": "2024-06-20T16:45:00Z",
    "currency": "USD"
  }
}
```

### Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | INVALID_REQUEST | Malformed request or invalid dates |
| 401 | UNAUTHORIZED | Invalid or missing auth token |
| 404 | NOT_FOUND | Hotel or resource not found |
| 422 | INVALID_DATES | Check-out before check-in, past dates, etc. |
| 429 | RATE_LIMITED | Too many requests |
| 500 | INTERNAL_ERROR | Server error |
| 503 | PROVIDER_UNAVAILABLE | Upstream provider temporarily unavailable |

---

## 3. Search APIs

### GET /api/v1/search — Search Hotels

```
GET /api/v1/search?destination=new+york&check_in=2024-07-15&check_out=2024-07-18
    &guests=2&rooms=1&currency=USD&sort=price_asc
    &min_price=100&max_price=500&star_rating=4,5&amenities=wifi,pool
    &free_cancellation=true&cursor={cursor}&limit=20
```

**Required Parameters:**

| Param | Type | Description |
|-------|------|-------------|
| destination | string | City name, region, or hotel name |
| check_in | date | Check-in date (YYYY-MM-DD) |
| check_out | date | Check-out date (YYYY-MM-DD) |

**Optional Parameters:**

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| guests | int | 2 | Number of guests |
| rooms | int | 1 | Number of rooms |
| currency | string | USD | ISO 4217 currency code |
| sort | enum | best_match | price_asc, price_desc, rating, distance, popularity |
| min_price | decimal | - | Minimum price per night |
| max_price | decimal | - | Maximum price per night |
| star_rating | string | - | Comma-separated: 3,4,5 |
| amenities | string | - | Comma-separated amenity tags |
| free_cancellation | bool | false | Filter for free cancellation |
| hotel_type | string | - | HOTEL, RESORT, HOSTEL, APARTMENT |
| latitude | decimal | - | For map/geo search |
| longitude | decimal | - | For map/geo search |
| radius_km | int | 10 | Search radius from coordinates |
| cursor | string | - | Pagination cursor |
| limit | int | 20 | Results per page (max 50) |

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "hotels": [
      {
        "hotel_id": "htl_marriott_nyc_001",
        "name": "New York Marriott Marquis",
        "star_rating": 4.0,
        "user_rating": 8.4,
        "review_count": 24500,
        "address": "1535 Broadway, New York, NY 10036",
        "latitude": 40.7589,
        "longitude": -73.9860,
        "distance_km": 0.5,
        "hotel_type": "HOTEL",
        "amenities": ["wifi", "pool", "gym", "restaurant"],
        "thumbnail_url": "https://cdn.hotelagg.com/photos/htl_marriott_nyc_001/thumb.jpg",
        "prices": [
          {
            "provider": "Booking.com",
            "provider_id": "prv_booking_001",
            "price_per_night": 299.00,
            "total_price": 897.00,
            "currency": "USD",
            "free_cancellation": true,
            "breakfast_included": false,
            "room_type": "Deluxe King Room",
            "taxes_included": false,
            "freshness": "15 min ago"
          },
          {
            "provider": "Expedia",
            "provider_id": "prv_expedia_001",
            "price_per_night": 285.00,
            "total_price": 855.00,
            "currency": "USD",
            "free_cancellation": false,
            "breakfast_included": true,
            "room_type": "King Room",
            "taxes_included": true,
            "freshness": "8 min ago"
          }
        ],
        "lowest_price": 285.00,
        "provider_count": 7,
        "price_trend": "stable"
      }
    ],
    "search_metadata": {
      "destination_resolved": "New York, NY, United States",
      "check_in": "2024-07-15",
      "check_out": "2024-07-18",
      "nights": 3,
      "total_results": 847,
      "price_range": { "min": 89.00, "max": 1250.00 },
      "filters_applied": ["star_rating:4,5", "free_cancellation"]
    }
  },
  "pagination": {
    "next_cursor": "eyJ0cyI6MTcxODg3MDkwMH0=",
    "has_more": true,
    "count": 20
  }
}
```

### GET /api/v1/search/map — Map-Based Search

```
GET /api/v1/search/map?ne_lat=40.80&ne_lng=-73.93&sw_lat=40.71&sw_lng=-74.02
    &check_in=2024-07-15&check_out=2024-07-18&guests=2&limit=100
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "pins": [
      {
        "hotel_id": "htl_marriott_nyc_001",
        "name": "New York Marriott Marquis",
        "latitude": 40.7589,
        "longitude": -73.9860,
        "lowest_price": 285.00,
        "star_rating": 4.0,
        "user_rating": 8.4
      }
    ],
    "cluster_count": 847
  }
}
```

### GET /api/v1/search/autocomplete — Location/Hotel Autocomplete

```
GET /api/v1/search/autocomplete?q=new+yor&limit=8
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "type": "city",
      "text": "New York, NY, United States",
      "hotel_count": 847,
      "latitude": 40.7128,
      "longitude": -74.0060
    },
    {
      "type": "hotel",
      "text": "New York Marriott Marquis",
      "hotel_id": "htl_marriott_nyc_001",
      "city": "New York",
      "star_rating": 4.0
    },
    {
      "type": "region",
      "text": "New York State, United States",
      "hotel_count": 3200
    }
  ]
}
```

---

## 4. Hotel Detail APIs

### GET /api/v1/hotels/{hotel_id} — Hotel Detail

```
GET /api/v1/hotels/htl_marriott_nyc_001?check_in=2024-07-15&check_out=2024-07-18
    &guests=2&rooms=1&currency=USD
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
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
    "hotel_type": "HOTEL",
    "amenities": [
      { "key": "wifi", "label": "Free WiFi", "category": "internet" },
      { "key": "pool", "label": "Indoor Pool", "category": "recreation" },
      { "key": "gym", "label": "Fitness Center", "category": "recreation" },
      { "key": "restaurant", "label": "On-site Restaurant", "category": "dining" },
      { "key": "parking", "label": "Valet Parking ($55/day)", "category": "transport" }
    ],
    "photos": [
      { "url": "https://cdn.hotelagg.com/photos/htl_marriott_nyc_001/exterior.jpg", "caption": "Hotel Exterior" },
      { "url": "https://cdn.hotelagg.com/photos/htl_marriott_nyc_001/lobby.jpg", "caption": "Grand Lobby" },
      { "url": "https://cdn.hotelagg.com/photos/htl_marriott_nyc_001/room-king.jpg", "caption": "Deluxe King Room" }
    ],
    "prices": [
      {
        "provider": "Booking.com",
        "provider_id": "prv_booking_001",
        "rooms": [
          {
            "room_type": "Standard King",
            "price_per_night": 279.00,
            "total_price": 837.00,
            "free_cancellation": true,
            "breakfast_included": false
          },
          {
            "room_type": "Deluxe King",
            "price_per_night": 299.00,
            "total_price": 897.00,
            "free_cancellation": true,
            "breakfast_included": false
          }
        ],
        "deep_link": "https://redirect.hotelagg.com/r/prv_booking_001/htl_marriott_nyc_001?ci=2024-07-15&co=2024-07-18"
      },
      {
        "provider": "Expedia",
        "provider_id": "prv_expedia_001",
        "rooms": [
          {
            "room_type": "King Room",
            "price_per_night": 285.00,
            "total_price": 855.00,
            "free_cancellation": false,
            "breakfast_included": true
          }
        ],
        "deep_link": "https://redirect.hotelagg.com/r/prv_expedia_001/htl_marriott_nyc_001?ci=2024-07-15&co=2024-07-18"
      }
    ],
    "nearby_landmarks": [
      { "name": "Times Square", "distance_km": 0.1 },
      { "name": "Central Park", "distance_km": 0.8 }
    ]
  }
}
```

### GET /api/v1/hotels/{hotel_id}/prices/live — Live Price Refresh

Triggers a real-time price fetch from all providers (used when user lands on hotel detail page).

```
GET /api/v1/hotels/htl_marriott_nyc_001/prices/live?check_in=2024-07-15&check_out=2024-07-18&guests=2
```

**Response (200 OK — streamed or long-poll):**

```json
{
  "success": true,
  "data": {
    "hotel_id": "htl_marriott_nyc_001",
    "prices_updated": 5,
    "prices_failed": 1,
    "prices": [
      {
        "provider": "Booking.com",
        "status": "updated",
        "fetched_at": "2024-06-20T16:50:00Z",
        "rooms": [ ]
      },
      {
        "provider": "Agoda",
        "status": "timeout",
        "error": "Provider did not respond within 3s"
      }
    ]
  }
}
```

---

## 5. Redirect API

### GET /api/v1/redirect/{provider_id}/{hotel_id} — Provider Redirect

Tracks the click and redirects user to the provider's booking page.

```
GET /api/v1/redirect/prv_booking_001/htl_marriott_nyc_001?check_in=2024-07-15&check_out=2024-07-18
    &room_type=deluxe_king&guests=2
```

**Response (302 Redirect):**

```
HTTP/1.1 302 Found
Location: https://www.booking.com/hotel/us/marriott-marquis.html?checkin=2024-07-15&checkout=2024-07-18&aid=12345
X-Click-Id: clk_xyz789
```

---

## 6. Price Alert APIs

### POST /api/v1/alerts — Create Price Alert

**Request:**

```json
{
  "hotel_id": "htl_marriott_nyc_001",
  "check_in": "2024-07-15",
  "check_out": "2024-07-18",
  "target_price": 250.00,
  "currency": "USD"
}
```

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "alert_id": "alt_abc123",
    "hotel_id": "htl_marriott_nyc_001",
    "target_price": 250.00,
    "current_lowest": 285.00,
    "is_active": true
  }
}
```

### GET /api/v1/alerts — List User's Alerts

### DELETE /api/v1/alerts/{alert_id} — Delete Alert

---

## 7. User APIs

### GET /api/v1/user/recently-viewed — Recently Viewed Hotels

```
GET /api/v1/user/recently-viewed?limit=10
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "hotel_id": "htl_marriott_nyc_001",
      "name": "New York Marriott Marquis",
      "thumbnail_url": "https://cdn.hotelagg.com/photos/htl_marriott_nyc_001/thumb.jpg",
      "star_rating": 4.0,
      "lowest_price_seen": 285.00,
      "viewed_at": "2024-06-20T16:30:00Z",
      "search_params": {
        "check_in": "2024-07-15",
        "check_out": "2024-07-18",
        "guests": 2
      }
    }
  ]
}
```

---

## 8. Location APIs

### GET /api/v1/destinations/popular — Popular Destinations

```
GET /api/v1/destinations/popular?country=US&limit=10
```

---

## 9. Rate Limiting

| API Category | Rate Limit | Window |
|-------------|------------|--------|
| Search | 30 req | 1 minute |
| Autocomplete | 60 req | 1 minute |
| Hotel detail | 60 req | 1 minute |
| Live price refresh | 10 req | 1 minute |
| Redirect | 30 req | 1 minute |
| Price alerts | 10 req | 1 minute |
| User APIs | 30 req | 1 minute |

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
