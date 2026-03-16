# 🔄 API Design

[← Requirements & Entities](01-requirements-and-entities.md) | [Next: Basic HLD →](03-basic-hld.md)

---

## API Response Format

All APIs follow a consistent response envelope:

```json
{
  "status": "success",
  "data": { },
  "meta": {
    "request_id": "req_abc123",
    "timestamp": "2024-06-20T14:30:00Z"
  }
}
```

Error response:

```json
{
  "status": "error",
  "error": {
    "code": "ROOM_UNAVAILABLE",
    "message": "Selected room is no longer available for the requested dates",
    "details": {}
  },
  "meta": {
    "request_id": "req_abc123",
    "timestamp": "2024-06-20T14:30:00Z"
  }
}
```

### Common Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| VALIDATION_ERROR | 400 | Invalid request parameters |
| UNAUTHORIZED | 401 | Missing or invalid auth token |
| FORBIDDEN | 403 | Insufficient permissions |
| NOT_FOUND | 404 | Resource not found |
| ROOM_UNAVAILABLE | 409 | Room no longer available |
| HOLD_EXPIRED | 409 | Booking hold has expired |
| DUPLICATE_BOOKING | 409 | Idempotency key already used |
| PAYMENT_FAILED | 402 | Payment processing failed |
| RATE_LIMITED | 429 | Too many requests |
| INTERNAL_ERROR | 500 | Server error |

---

## 1. Search APIs

### 1.1 Search Hotels

```
GET /api/v1/hotels/search
```

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| city | string | Yes* | City name or city ID |
| lat | decimal | No* | Latitude (for geo search) |
| lng | decimal | No* | Longitude (for geo search) |
| radius_km | int | No | Search radius (default 25km) |
| check_in | date | Yes | Check-in date (YYYY-MM-DD) |
| check_out | date | Yes | Check-out date (YYYY-MM-DD) |
| rooms | int | Yes | Number of rooms (1-10) |
| guests | int | Yes | Total guests |
| min_price | int | No | Min price per night |
| max_price | int | No | Max price per night |
| star_rating | string | No | Comma-separated: "3,4,5" |
| amenities | string | No | Comma-separated: "wifi,pool,gym" |
| hotel_type | string | No | HOTEL, RESORT, HOMESTAY, etc. |
| meal_plan | string | No | BREAKFAST, HALF_BOARD, etc. |
| free_cancel | boolean | No | Only free cancellation |
| sort_by | string | No | price, rating, popularity, distance |
| sort_order | string | No | asc, desc (default asc for price) |
| page | int | No | Page number (default 1) |
| page_size | int | No | Results per page (default 20, max 50) |
| currency | string | No | Display currency (default INR) |

*Either `city` or `lat`+`lng` required.

**Response:**

```json
{
  "status": "success",
  "data": {
    "hotels": [
      {
        "hotel_id": "htl_taj_mum_001",
        "name": "Taj Mahal Palace",
        "star_rating": 5.0,
        "user_rating": 4.8,
        "review_count": 15200,
        "address": "Apollo Bunder, Colaba",
        "city": "Mumbai",
        "latitude": 18.9217,
        "longitude": 72.8332,
        "distance_km": 2.5,
        "hotel_type": "HOTEL",
        "amenities": ["wifi", "pool", "gym", "spa"],
        "thumbnail_url": "https://cdn.mmt.com/photos/htl_taj_mum_001/thumb.jpg",
        "starting_price": {
          "amount": 12500.00,
          "currency": "INR",
          "meal_plan": "BREAKFAST",
          "is_free_cancel": true
        },
        "rooms_available": 6,
        "tags": ["luxury", "beachfront", "top_rated"]
      }
    ],
    "filters_applied": {
      "city": "Mumbai",
      "check_in": "2024-07-15",
      "check_out": "2024-07-18",
      "rooms": 1,
      "guests": 2
    },
    "available_filters": {
      "price_range": {"min": 1200, "max": 85000},
      "star_ratings": [{"value": 3, "count": 45}, {"value": 4, "count": 78}, {"value": 5, "count": 23}],
      "amenities": [{"value": "wifi", "count": 140}, {"value": "pool", "count": 56}],
      "hotel_types": [{"value": "HOTEL", "count": 120}, {"value": "RESORT", "count": 15}]
    }
  },
  "meta": {
    "total_results": 146,
    "page": 1,
    "page_size": 20,
    "total_pages": 8,
    "request_id": "req_search_001"
  }
}
```

### 1.2 Autocomplete

```
GET /api/v1/autocomplete
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| q | string | Yes | Query string (min 2 chars) |
| type | string | No | city, hotel, area (default: all) |
| limit | int | No | Max suggestions (default 10) |

**Response:**

```json
{
  "status": "success",
  "data": {
    "suggestions": [
      {"type": "city", "id": "city_mumbai", "label": "Mumbai, Maharashtra, India", "sub_label": "8,500+ hotels"},
      {"type": "area", "id": "area_colaba", "label": "Colaba, Mumbai", "sub_label": "320 hotels"},
      {"type": "hotel", "id": "htl_taj_mum_001", "label": "Taj Mahal Palace", "sub_label": "5★ · Colaba, Mumbai"}
    ]
  }
}
```

---

## 2. Hotel Detail APIs

### 2.1 Get Hotel Details with Available Rooms

```
GET /api/v1/hotels/{hotel_id}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| check_in | date | Yes | Check-in date |
| check_out | date | Yes | Check-out date |
| rooms | int | Yes | Number of rooms |
| guests | int | Yes | Total guests |
| currency | string | No | Display currency |

**Response:**

```json
{
  "status": "success",
  "data": {
    "hotel": {
      "hotel_id": "htl_taj_mum_001",
      "name": "Taj Mahal Palace",
      "description": "Iconic luxury hotel overlooking the Gateway of India...",
      "address": "Apollo Bunder, Colaba, Mumbai 400001",
      "star_rating": 5.0,
      "user_rating": 4.8,
      "review_count": 15200,
      "amenities": ["wifi", "pool", "gym", "spa", "restaurant"],
      "photo_urls": ["https://cdn.mmt.com/photos/htl_taj_mum_001/1.jpg"],
      "check_in_time": "15:00",
      "check_out_time": "12:00",
      "policies": {
        "cancellation": "Free cancellation up to 48 hours before check-in",
        "children": "Children under 5 stay free",
        "pets": "No pets allowed"
      }
    },
    "room_types": [
      {
        "room_type_id": "rt_taj_dlx_sea_001",
        "name": "Deluxe Sea View Room",
        "description": "Spacious room with panoramic sea views...",
        "max_occupancy": 3,
        "bed_type": "KING",
        "room_size_sqft": 450,
        "amenities": ["minibar", "safe", "bathtub", "balcony"],
        "photo_urls": ["https://cdn.mmt.com/photos/rt_taj_dlx_sea_001/1.jpg"],
        "available_rooms": 6,
        "rate_plans": [
          {
            "rate_plan_id": "rp_taj_dlx_ro_001",
            "name": "Room Only",
            "meal_plan": "ROOM_ONLY",
            "price_per_night": 12500.00,
            "total_price": 37500.00,
            "tax_amount": 6750.00,
            "grand_total": 44250.00,
            "currency": "INR",
            "cancellation_type": "FREE_CANCEL",
            "free_cancel_before": "2024-07-13T15:00:00Z"
          },
          {
            "rate_plan_id": "rp_taj_dlx_bf_001",
            "name": "With Breakfast",
            "meal_plan": "BREAKFAST",
            "price_per_night": 15000.00,
            "total_price": 45000.00,
            "tax_amount": 8100.00,
            "grand_total": 53100.00,
            "currency": "INR",
            "cancellation_type": "FREE_CANCEL",
            "free_cancel_before": "2024-07-13T15:00:00Z"
          }
        ]
      }
    ],
    "reviews_summary": {
      "overall": 4.8,
      "cleanliness": 4.9,
      "service": 4.7,
      "location": 5.0,
      "value_for_money": 4.2,
      "total_reviews": 15200
    }
  }
}
```

---

## 3. Booking APIs

### 3.1 Initiate Booking (Create Hold)

```
POST /api/v1/bookings
```

**Request:**

```json
{
  "idempotency_key": "idem_xyz789",
  "hotel_id": "htl_taj_mum_001",
  "check_in": "2024-07-15",
  "check_out": "2024-07-18",
  "rooms": [
    {
      "room_type_id": "rt_taj_dlx_sea_001",
      "rate_plan_id": "rp_taj_dlx_bf_001",
      "quantity": 1,
      "guest_names": ["Nikhil Gupta", "Priya Gupta"]
    }
  ],
  "guest_details": {
    "name": "Nikhil Gupta",
    "email": "nikhil@example.com",
    "phone": "+91-9876543210"
  },
  "special_requests": "High floor with sea view please",
  "coupon_code": "MMTDEAL20",
  "currency": "INR"
}
```

**Response (201 Created):**

```json
{
  "status": "success",
  "data": {
    "booking_id": "bkg_abc123def456",
    "booking_code": "MMT8A3F2K",
    "status": "HOLD",
    "hold_expires_at": "2024-06-20T14:45:00Z",
    "price_breakdown": {
      "room_charges": 45000.00,
      "tax_amount": 8100.00,
      "discount": -2000.00,
      "coupon_applied": "MMTDEAL20",
      "total_amount": 51100.00,
      "currency": "INR"
    },
    "rooms_held": [
      {
        "room_type": "Deluxe Sea View Room",
        "rate_plan": "With Breakfast",
        "quantity": 1,
        "price_per_night": 15000.00
      }
    ],
    "cancellation_policy": {
      "type": "FREE_CANCEL",
      "free_cancel_before": "2024-07-13T15:00:00Z",
      "after_deadline_charge_pct": 100
    }
  }
}
```

### 3.2 Submit Payment

```
POST /api/v1/bookings/{booking_id}/pay
```

**Request:**

```json
{
  "idempotency_key": "idem_pay_xyz789",
  "payment_method": "UPI",
  "payment_details": {
    "upi_id": "nikhil@upi"
  }
}
```

**Response:**

```json
{
  "status": "success",
  "data": {
    "payment_id": "pay_xyz789",
    "payment_status": "PROCESSING",
    "gateway_redirect_url": null,
    "poll_url": "/api/v1/payments/pay_xyz789/status"
  }
}
```

### 3.3 Get Booking Details

```
GET /api/v1/bookings/{booking_id}
```

**Response:**

```json
{
  "status": "success",
  "data": {
    "booking_id": "bkg_abc123def456",
    "booking_code": "MMT8A3F2K",
    "status": "CONFIRMED",
    "hotel": {
      "hotel_id": "htl_taj_mum_001",
      "name": "Taj Mahal Palace",
      "address": "Apollo Bunder, Colaba, Mumbai 400001",
      "phone": "+91-22-66653366",
      "check_in_time": "15:00",
      "check_out_time": "12:00"
    },
    "check_in": "2024-07-15",
    "check_out": "2024-07-18",
    "num_nights": 3,
    "rooms": [
      {
        "room_type": "Deluxe Sea View Room",
        "rate_plan": "With Breakfast",
        "quantity": 1,
        "guests": ["Nikhil Gupta", "Priya Gupta"]
      }
    ],
    "price_breakdown": {
      "room_charges": 45000.00,
      "tax_amount": 8100.00,
      "discount": -2000.00,
      "total_amount": 51100.00,
      "currency": "INR"
    },
    "payment": {
      "payment_id": "pay_xyz789",
      "method": "UPI",
      "status": "SUCCESS",
      "paid_at": "2024-06-20T14:33:45Z"
    },
    "cancellation_policy": {
      "type": "FREE_CANCEL",
      "free_cancel_before": "2024-07-13T15:00:00Z",
      "refund_amount_if_cancelled_now": 51100.00
    },
    "guest_details": {
      "name": "Nikhil Gupta",
      "email": "nikhil@example.com",
      "phone": "+91-9876543210"
    },
    "created_at": "2024-06-20T14:30:00Z"
  }
}
```

### 3.4 Cancel Booking

```
POST /api/v1/bookings/{booking_id}/cancel
```

**Request:**

```json
{
  "reason": "Change of plans"
}
```

**Response:**

```json
{
  "status": "success",
  "data": {
    "booking_id": "bkg_abc123def456",
    "status": "CANCELLED",
    "cancellation": {
      "cancelled_at": "2024-06-25T10:00:00Z",
      "reason": "Change of plans",
      "refund_amount": 51100.00,
      "refund_status": "INITIATED",
      "refund_eta": "5-7 business days",
      "refund_to": "Original payment method (UPI)"
    }
  }
}
```

### 3.5 List User Bookings

```
GET /api/v1/users/me/bookings
```

| Parameter | Type | Description |
|-----------|------|-------------|
| status | string | Filter: CONFIRMED, COMPLETED, CANCELLED |
| page | int | Page number |
| page_size | int | Results per page |

---

## 4. Payment APIs

### 4.1 Check Payment Status

```
GET /api/v1/payments/{payment_id}/status
```

**Response:**

```json
{
  "status": "success",
  "data": {
    "payment_id": "pay_xyz789",
    "booking_id": "bkg_abc123def456",
    "amount": 51100.00,
    "currency": "INR",
    "payment_status": "SUCCESS",
    "method": "UPI",
    "gateway_transaction_id": "rpay_tx_abc123",
    "completed_at": "2024-06-20T14:33:45Z"
  }
}
```

---

## 5. Review APIs

### 5.1 Submit Review

```
POST /api/v1/hotels/{hotel_id}/reviews
```

**Request:**

```json
{
  "booking_id": "bkg_abc123def456",
  "overall_rating": 4.5,
  "cleanliness": 5.0,
  "service": 4.5,
  "location": 5.0,
  "value_for_money": 3.5,
  "title": "Amazing sea view, excellent service",
  "body": "The room was spacious with a stunning view..."
}
```

### 5.2 Get Hotel Reviews

```
GET /api/v1/hotels/{hotel_id}/reviews
```

| Parameter | Type | Description |
|-----------|------|-------------|
| sort_by | string | recent, rating_high, rating_low, helpful |
| page | int | Page number |
| page_size | int | Results per page (default 10) |

---

## 6. Hotel Partner APIs (B2B)

### 6.1 Update Inventory

```
PUT /api/v1/partner/inventory
```

**Request:**

```json
{
  "hotel_id": "htl_taj_mum_001",
  "updates": [
    {
      "room_type_id": "rt_taj_dlx_sea_001",
      "date": "2024-07-15",
      "total_rooms": 40,
      "price_override": 15000.00,
      "is_closed": false
    },
    {
      "room_type_id": "rt_taj_dlx_sea_001",
      "date": "2024-07-16",
      "total_rooms": 40,
      "price_override": 16000.00,
      "is_closed": false
    }
  ]
}
```

### 6.2 Update Rate Plans

```
PUT /api/v1/partner/rate-plans/{rate_plan_id}
```

**Request:**

```json
{
  "base_price": 13000.00,
  "cancellation_type": "FREE_CANCEL",
  "free_cancel_before_hours": 48,
  "is_active": true
}
```

---

## API Summary

| API | Method | Auth | Rate Limit |
|-----|--------|------|------------|
| Hotel Search | GET | Optional | 100/min |
| Autocomplete | GET | Optional | 200/min |
| Hotel Detail | GET | Optional | 100/min |
| Initiate Booking | POST | Required | 20/min |
| Submit Payment | POST | Required | 10/min |
| Get Booking | GET | Required | 50/min |
| Cancel Booking | POST | Required | 10/min |
| List Bookings | GET | Required | 30/min |
| Payment Status | GET | Required | 60/min |
| Submit Review | POST | Required | 5/min |
| Get Reviews | GET | Optional | 50/min |
| Update Inventory (B2B) | PUT | API Key | 500/min |
| Update Rate Plans (B2B) | PUT | API Key | 100/min |

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
