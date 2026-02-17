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
│  │   🔐 AUTH       │    │   🍽️ RESTAURANT  │    │   🛒 ORDER      │         │
│  │                 │    │                 │    │                 │         │
│  │ • Send OTP      │    │ • Search Nearby │    │ • Place Order   │         │
│  │ • Verify OTP    │    │ • Get Details   │    │ • Cancel Order  │         │
│  │ • Refresh Token │    │ • Get Menu      │    │ • Get Order     │         │
│  │                 │    │ • Filter/Sort   │    │ • Order History │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   📍 TRACKING   │    │   ⭐ RATINGS    │    │   🏍️ RIDER      │         │
│  │                 │    │                 │    │  (Internal)     │         │
│  │ • Live Location │    │ • Rate Order    │    │ • Update Loc    │         │
│  │ • Get ETA       │    │ • Rate Rider    │    │ • Accept Order  │         │
│  │ • WebSocket     │    │                 │    │ • Update Status │         │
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
    "timestamp": "2024-06-20T19:15:00Z"
  }
}
```

### Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | INVALID_REQUEST | Malformed request |
| 401 | UNAUTHORIZED | Invalid or expired token |
| 403 | FORBIDDEN | Action not allowed (e.g., cancel after preparation started) |
| 404 | NOT_FOUND | Restaurant, order, or item not found |
| 409 | CONFLICT | Order already cancelled, or duplicate order |
| 422 | INVALID_OTP | OTP expired or incorrect |
| 429 | RATE_LIMITED | Too many OTP requests |
| 500 | INTERNAL_ERROR | Server error |

---

## 3. Authentication APIs

### POST /api/v1/auth/otp/send — Request OTP

**Request:**

```json
{
  "phone": "+919876543210"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "otp_token": "otk_xyz789",
    "expires_in_seconds": 300,
    "retry_after_seconds": 30,
    "message": "OTP sent to +91****3210"
  }
}
```

### POST /api/v1/auth/otp/verify — Verify OTP & Login

**Request:**

```json
{
  "phone": "+919876543210",
  "otp": "482916",
  "otp_token": "otk_xyz789"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJSUzI1NiIs...",
    "refresh_token": "rft_abc123...",
    "expires_in": 86400,
    "user": {
      "user_id": "usr_ravi_001",
      "phone": "+919876543210",
      "name": "Ravi Kumar",
      "is_new_user": false
    }
  }
}
```

### POST /api/v1/auth/token/refresh — Refresh Access Token

---

## 4. Restaurant APIs

### GET /api/v1/restaurants — Search Nearby Restaurants

```
GET /api/v1/restaurants?lat=12.9716&lng=77.5946&radius_km=5
    &cuisine=biryani&min_rating=4.0&sort=delivery_time
    &is_veg=false&cursor={cursor}&limit=20
```

**Parameters:**

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| lat | decimal | required | User latitude |
| lng | decimal | required | User longitude |
| radius_km | int | 5 | Search radius |
| q | string | - | Search query (restaurant or dish name) |
| cuisine | string | - | Filter by cuisine |
| min_rating | decimal | - | Minimum rating |
| sort | enum | relevance | relevance, delivery_time, rating, cost_low, cost_high |
| is_veg | bool | - | Vegetarian filter |
| cursor | string | - | Pagination cursor |
| limit | int | 20 | Results per page |

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "restaurant_id": "rst_meghana_001",
      "name": "Meghana Foods",
      "cuisines": ["Biryani", "South Indian", "Chinese"],
      "rating": 4.3,
      "rating_count": 15200,
      "avg_delivery_time_min": 35,
      "avg_cost_for_two": 400.00,
      "distance_km": 1.2,
      "is_open": true,
      "image_url": "https://cdn.foodapp.com/restaurants/meghana_001.jpg",
      "offers": [
        { "text": "50% off up to ₹100", "code": "WELCOME50" }
      ],
      "delivery_fee": 30.00
    }
  ],
  "pagination": {
    "next_cursor": "eyJ0cyI6MTcxOH0=",
    "has_more": true,
    "count": 20
  }
}
```

### GET /api/v1/restaurants/{restaurant_id} — Restaurant Detail

### GET /api/v1/restaurants/{restaurant_id}/menu — Get Menu

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "restaurant_id": "rst_meghana_001",
    "categories": [
      {
        "name": "Recommended",
        "items": [
          {
            "item_id": "itm_biryani_001",
            "name": "Chicken Biryani",
            "description": "Aromatic basmati rice with tender chicken...",
            "price": 299.00,
            "is_veg": false,
            "is_available": true,
            "image_url": "https://cdn.foodapp.com/items/biryani_001.jpg",
            "rating": 4.5,
            "order_count": 5000,
            "customizations": [
              {
                "name": "Size",
                "required": true,
                "max_select": 1,
                "options": [
                  { "label": "Regular", "extra_price": 0 },
                  { "label": "Large", "extra_price": 80 }
                ]
              }
            ]
          }
        ]
      },
      {
        "name": "Biryani",
        "items": []
      }
    ]
  }
}
```

---

## 5. Order APIs

### POST /api/v1/orders — Place Order

**Request:**

```json
{
  "restaurant_id": "rst_meghana_001",
  "items": [
    {
      "item_id": "itm_biryani_001",
      "quantity": 2,
      "customizations": { "Size": "Large", "Spice Level": "Medium" }
    },
    {
      "item_id": "itm_raita_001",
      "quantity": 1,
      "customizations": {}
    }
  ],
  "delivery_address": {
    "lat": 12.9716,
    "lng": 77.5946,
    "address_line": "42, MG Road, Indiranagar, Bangalore 560038"
  },
  "payment_method": "UPI",
  "coupon_code": "WELCOME50",
  "instructions": "Don't ring the bell, call instead"
}
```

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "order_id": "ord_abc123",
    "status": "PLACED",
    "restaurant": {
      "name": "Meghana Foods",
      "phone": "+919988776655"
    },
    "items_summary": "2x Chicken Biryani (L), 1x Raita",
    "subtotal": 678.00,
    "delivery_fee": 30.00,
    "discount": 50.00,
    "total": 658.00,
    "payment_method": "UPI",
    "payment_status": "PENDING",
    "estimated_delivery_at": "2024-06-20T19:50:00Z",
    "placed_at": "2024-06-20T19:15:00Z"
  }
}
```

### POST /api/v1/orders/{order_id}/cancel — Cancel Order

**Request:**

```json
{
  "reason": "Changed my mind"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "order_id": "ord_abc123",
    "status": "CANCELLED",
    "refund_status": "INITIATED",
    "refund_amount": 658.00,
    "refund_eta": "3-5 business days"
  }
}
```

**Error (403 — Cannot Cancel):**

```json
{
  "success": false,
  "error": {
    "code": "CANCELLATION_NOT_ALLOWED",
    "message": "Order cannot be cancelled because the restaurant has started preparing your food."
  }
}
```

### GET /api/v1/orders/{order_id} — Get Order Details

### GET /api/v1/orders — Order History

```
GET /api/v1/orders?cursor={cursor}&limit=10
```

---

## 6. Tracking APIs

### GET /api/v1/orders/{order_id}/tracking — Get Live Tracking Data

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "order_id": "ord_abc123",
    "status": "OUT_FOR_DELIVERY",
    "rider": {
      "name": "Suresh M",
      "phone": "+919123456789",
      "vehicle_type": "MOTORCYCLE",
      "rating": 4.7,
      "photo_url": "https://cdn.foodapp.com/riders/suresh.jpg"
    },
    "rider_location": {
      "lat": 12.9750,
      "lng": 77.6100,
      "heading": 180,
      "speed_kmh": 25.5,
      "updated_at": "2024-06-20T19:40:12Z"
    },
    "eta_minutes": 8,
    "delivery_otp": "4827",
    "route_polyline": "encoded_polyline_string..."
  }
}
```

### WebSocket: /ws/tracking/{order_id} — Real-Time Location Stream

```json
// Server pushes every 4 seconds:
{
  "type": "location_update",
  "rider_location": {
    "lat": 12.9735,
    "lng": 77.6050,
    "heading": 210,
    "speed_kmh": 30.2,
    "updated_at": "2024-06-20T19:40:16Z"
  },
  "eta_minutes": 7
}

// Server pushes on status change:
{
  "type": "status_update",
  "status": "DELIVERED",
  "delivered_at": "2024-06-20T19:48:00Z"
}
```

---

## 7. Rider APIs (Internal — Rider App)

### POST /api/v1/rider/location — Update Rider Location

**Request:**

```json
{
  "lat": 12.9750,
  "lng": 77.6100,
  "heading": 180,
  "speed_kmh": 25.5,
  "timestamp": "2024-06-20T19:40:12Z"
}
```

**Response (200 OK):**

```json
{ "success": true }
```

### POST /api/v1/rider/orders/{order_id}/accept — Accept Delivery

### POST /api/v1/rider/orders/{order_id}/status — Update Order Status

**Request:**

```json
{
  "status": "PICKED_UP"
}
```

### POST /api/v1/rider/orders/{order_id}/deliver — Confirm Delivery with OTP

**Request:**

```json
{
  "delivery_otp": "4827"
}
```

---

## 8. Rating APIs

### POST /api/v1/orders/{order_id}/rating — Rate Order

**Request:**

```json
{
  "restaurant_rating": 4,
  "rider_rating": 5,
  "food_rating": 4,
  "review_text": "Great biryani, fast delivery!",
  "tags": ["tasty", "hot_food", "on_time"]
}
```

---

## 9. Rate Limiting

| API Category | Rate Limit | Window |
|-------------|------------|--------|
| OTP send | 3 req per phone | 5 minutes |
| OTP verify | 5 attempts per token | 5 minutes |
| Restaurant search | 60 req | 1 minute |
| Place order | 5 req | 1 minute |
| Cancel order | 3 req | 1 minute |
| Rider location update | 1 req | 3 seconds |
| Tracking WebSocket | 1 connection per order | - |

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
