# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | OTP Authentication | User logs in via mobile number + OTP; no password required |
| FR-02 | Restaurant Discovery | Search nearby restaurants by location (GPS or manual), filter by cuisine, rating, price, delivery time |
| FR-03 | Restaurant Menu | Browse restaurant menu with categories, item details, customizations, and prices |
| FR-04 | Cart & Checkout | Add items to cart, apply coupons, choose payment method, place order |
| FR-05 | Order Placement | Place an order → restaurant receives it → confirms/rejects |
| FR-06 | Order Cancellation | Customer can cancel before restaurant starts preparing; refund policy |
| FR-07 | Rider Assignment | System assigns nearest available delivery partner to accepted orders |
| FR-08 | Real-Time Tracking | Customer tracks delivery partner's live location on a map |
| FR-09 | Delivery OTP | Customer receives OTP; rider verifies before handing over food |
| FR-10 | Notifications | SMS + Push for: signup OTP, order accepted, rider assigned, picked up, delivery OTP, delivered |
| FR-11 | Order History | View past orders, reorder, rate restaurant + rider |
| FR-12 | Ratings & Reviews | Rate restaurant (1-5 stars), rate delivery experience |

### Priority Matrix

```
                        IMPACT
                    Low         High
                ┌───────────┬───────────┐
           High │  FR-11    │  FR-01    │
                │  FR-12    │  FR-02    │
     FREQUENCY  │           │  FR-04    │
                │           │  FR-05    │
                │           │  FR-08    │
                ├───────────┼───────────┤
           Low  │           │  FR-06    │
                │           │  FR-07    │
                │           │  FR-09    │
                │           │  FR-10    │
                └───────────┴───────────┘
```

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.99% | Food ordering is time-sensitive; downtime during dinner = huge revenue loss |
| **OTP Delivery** | < 10 seconds | Users abandon if OTP doesn't arrive quickly |
| **Search Latency** | P99 < 300ms | Users scroll restaurants; slow search = app feels broken |
| **Order Placement** | P99 < 500ms | Must confirm order quickly; payment + restaurant notification |
| **Tracking Update** | < 2 second push | Customer expects live map; stale location = anxiety |
| **Location Ingestion** | 300K writes/sec | 300K active riders × 1 update every 4 seconds |
| **Throughput - Orders** | 200 orders/sec (peak) | Dinner rush: 7-9 PM in a single metro |
| **Scalability** | Horizontal | IPL finals, New Year's Eve = 5-10x spike |
| **Data Durability** | 99.999% | Order and payment data cannot be lost |
| **Security** | PCI DSS for payments | Credit card data handling compliance |

### CAP Theorem Trade-offs

```
    User Authentication (OTP): CP
    - OTP must be consistent (can't validate wrong OTP)
    - Rate limiting must be accurate (prevent brute force)

    Restaurant Search: AP
    - Always show results (even slightly stale menu/ratings)
    - Better to show a restaurant that just closed than show nothing

    Order Placement: CP
    - Order must be durably saved before confirmation
    - Payment must be consistent (no double charge, no lost order)

    Rider Location Tracking: AP
    - Always show some location (last known if current unavailable)
    - Slightly stale (2-4 second) location is acceptable
```

---

## 3. Scale Estimation

### Volume Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| DAU | 15 million | Active food orderers |
| Orders/day | 5 million | ~0.33 orders per active user |
| Restaurants | 500,000 | Across 500+ cities |
| Menu items total | 25 million | Avg 50 items per restaurant |
| Active riders (peak) | 300,000 | Dinner rush |
| Location updates/sec (peak) | 300,000 | 300K riders × 1 per 4 seconds = 75K avg, peaks at 300K |
| OTP sends/day | 10 million | Login (5M) + delivery OTP (5M) |
| Search queries/day | 50 million | ~3.3 per active user |
| Notifications/day | 30 million | ~6 per order × 5M orders |

### Storage Estimation

| Data Type | Size | Notes |
|-----------|------|-------|
| User profiles | 5 GB | 50M users × 100 bytes |
| Restaurant profiles | 500 MB | 500K × 1 KB |
| Menu items | 2.5 GB | 25M items × 100 bytes |
| Orders (1 year) | 200 GB | 5M/day × 365 × 110 bytes |
| Order items (1 year) | 150 GB | 15M items/day × 365 × 30 bytes |
| Rider locations (hot) | 50 MB | 300K riders × 160 bytes (in Redis) |
| Rider location history (1 day) | 100 GB | 300K × 4s interval × 24h × 50 bytes |
| Ratings/reviews | 20 GB | |
| **Total (1 year)** | | **~500 GB (excluding images)** |

### Throughput Estimation

| Operation | QPS (avg) | QPS (peak) |
|-----------|-----------|------------|
| OTP generation | 60 | 300 |
| OTP verification | 60 | 300 |
| Restaurant search | 580 | 3,000 |
| Menu fetch | 400 | 2,000 |
| Place order | 58 | 200 |
| Cancel order | 5 | 20 |
| Rider location update | 75,000 | 300,000 |
| Tracking WebSocket push | 30,000 | 150,000 |
| Notifications (SMS + Push) | 350 | 1,500 |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
    │              │ 1     N │              │ 1     N │              │
    │     User     │────────►│    Order     │◄────────│  Restaurant  │
    │  (customer)  │ places  │              │receives │              │
    └──────────────┘         └──────┬───────┘         └──────┬───────┘
                                    │                        │
                                    │ 1                      │ 1
                                    │                        │
                              ┌─────┴──────┐          ┌─────┴──────┐
                              │            │          │            │
                              │ OrderItem  │          │  MenuItem  │
                              │  (line)    │          │            │
                              └────────────┘          └────────────┘
                                    │
                                    │ N    1
    ┌──────────────┐                │
    │              │────────────────┘
    │    Rider     │  delivers
    │  (delivery   │
    │   partner)   │
    └──────┬───────┘
           │
           │ has
           ▼
    ┌──────────────┐
    │ RiderLocation│
    │  (real-time) │
    └──────────────┘
```

### Entity: User

| Field | Type | Description |
|-------|------|-------------|
| user_id | UUID (PK) | Unique identifier |
| phone | VARCHAR(15) | Mobile number (primary identity) |
| name | VARCHAR(200) | Display name |
| email | VARCHAR(255) | Optional email |
| default_address | JSONB | {lat, lng, address_line, city, pincode} |
| saved_addresses | JSONB | Array of saved addresses |
| created_at | TIMESTAMP | Registration time |
| last_login_at | TIMESTAMP | Last successful OTP verification |

```json
{
  "user_id": "usr_ravi_001",
  "phone": "+919876543210",
  "name": "Ravi Kumar",
  "email": "ravi@example.com",
  "default_address": {
    "lat": 12.9716,
    "lng": 77.5946,
    "address_line": "42, MG Road, Indiranagar",
    "city": "Bangalore",
    "pincode": "560038"
  },
  "saved_addresses": [],
  "created_at": "2024-01-15T10:00:00Z",
  "last_login_at": "2024-06-20T19:00:00Z"
}
```

### Entity: Restaurant

| Field | Type | Description |
|-------|------|-------------|
| restaurant_id | UUID (PK) | Unique identifier |
| name | VARCHAR(300) | Restaurant name |
| phone | VARCHAR(15) | Restaurant contact |
| address | VARCHAR(500) | Street address |
| latitude | DECIMAL(10,7) | GPS latitude |
| longitude | DECIMAL(10,7) | GPS longitude |
| city | VARCHAR(100) | City |
| cuisines | JSONB | Array of cuisine tags |
| rating | DECIMAL(2,1) | Average rating 1.0-5.0 |
| rating_count | INT | Total ratings |
| avg_delivery_time_min | INT | Typical delivery time |
| avg_cost_for_two | DECIMAL(8,2) | Average cost for two people |
| is_open | BOOLEAN | Currently accepting orders |
| opening_hours | JSONB | Per-day open/close times |
| image_url | VARCHAR(500) | Restaurant photo |
| is_active | BOOLEAN | Active on platform |

```json
{
  "restaurant_id": "rst_meghana_001",
  "name": "Meghana Foods",
  "phone": "+919988776655",
  "address": "12th Main, Indiranagar, Bangalore",
  "latitude": 12.9784,
  "longitude": 77.6408,
  "city": "Bangalore",
  "cuisines": ["Biryani", "South Indian", "Chinese"],
  "rating": 4.3,
  "rating_count": 15200,
  "avg_delivery_time_min": 35,
  "avg_cost_for_two": 400.00,
  "is_open": true,
  "opening_hours": {"mon": {"open": "11:00", "close": "23:00"}},
  "image_url": "https://cdn.foodapp.com/restaurants/meghana_001.jpg",
  "is_active": true
}
```

### Entity: MenuItem

| Field | Type | Description |
|-------|------|-------------|
| item_id | UUID (PK) | Unique identifier |
| restaurant_id | UUID (FK) | Parent restaurant |
| name | VARCHAR(300) | Item name |
| description | TEXT | Item description |
| price | DECIMAL(8,2) | Base price |
| category | VARCHAR(100) | E.g., "Starters", "Main Course", "Beverages" |
| is_veg | BOOLEAN | Vegetarian flag |
| is_available | BOOLEAN | Currently available |
| image_url | VARCHAR(500) | Item photo |
| customizations | JSONB | Size, toppings, spice level options |

```json
{
  "item_id": "itm_biryani_001",
  "restaurant_id": "rst_meghana_001",
  "name": "Chicken Biryani",
  "description": "Aromatic basmati rice with tender chicken pieces...",
  "price": 299.00,
  "category": "Biryani",
  "is_veg": false,
  "is_available": true,
  "image_url": "https://cdn.foodapp.com/items/biryani_001.jpg",
  "customizations": [
    {"name": "Size", "options": [{"label": "Regular", "extra_price": 0}, {"label": "Large", "extra_price": 80}]},
    {"name": "Spice Level", "options": [{"label": "Mild", "extra_price": 0}, {"label": "Medium", "extra_price": 0}, {"label": "Hot", "extra_price": 0}]}
  ]
}
```

### Entity: Order

| Field | Type | Description |
|-------|------|-------------|
| order_id | UUID (PK) | Unique identifier |
| user_id | UUID (FK) | Customer |
| restaurant_id | UUID (FK) | Restaurant |
| rider_id | UUID (FK, nullable) | Assigned delivery partner |
| status | ENUM | 'PLACED', 'ACCEPTED', 'PREPARING', 'READY_FOR_PICKUP', 'PICKED_UP', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED' |
| delivery_address | JSONB | {lat, lng, address_line} |
| subtotal | DECIMAL(10,2) | Items total |
| delivery_fee | DECIMAL(8,2) | Delivery charge |
| discount | DECIMAL(8,2) | Coupon/offer discount |
| total | DECIMAL(10,2) | Final amount |
| payment_method | ENUM | 'UPI', 'CARD', 'WALLET', 'COD' |
| payment_status | ENUM | 'PENDING', 'PAID', 'REFUNDED' |
| delivery_otp | VARCHAR(6) | OTP for delivery handover |
| estimated_delivery_at | TIMESTAMP | ETA |
| placed_at | TIMESTAMP | When order was placed |
| accepted_at | TIMESTAMP | When restaurant accepted |
| picked_up_at | TIMESTAMP | When rider picked up |
| delivered_at | TIMESTAMP | When delivered |
| cancelled_at | TIMESTAMP | When cancelled (if applicable) |
| cancellation_reason | TEXT | Reason for cancellation |

```json
{
  "order_id": "ord_abc123",
  "user_id": "usr_ravi_001",
  "restaurant_id": "rst_meghana_001",
  "rider_id": "rdr_suresh_001",
  "status": "OUT_FOR_DELIVERY",
  "delivery_address": {
    "lat": 12.9716,
    "lng": 77.5946,
    "address_line": "42, MG Road, Indiranagar"
  },
  "subtotal": 578.00,
  "delivery_fee": 30.00,
  "discount": 50.00,
  "total": 558.00,
  "payment_method": "UPI",
  "payment_status": "PAID",
  "delivery_otp": "4827",
  "estimated_delivery_at": "2024-06-20T19:50:00Z",
  "placed_at": "2024-06-20T19:15:00Z",
  "accepted_at": "2024-06-20T19:16:30Z",
  "picked_up_at": "2024-06-20T19:35:00Z",
  "delivered_at": null,
  "cancelled_at": null,
  "cancellation_reason": null
}
```

### Entity: OrderItem

| Field | Type | Description |
|-------|------|-------------|
| order_item_id | UUID (PK) | Unique identifier |
| order_id | UUID (FK) | Parent order |
| item_id | UUID (FK) | Menu item |
| item_name | VARCHAR(300) | Denormalized (snapshot at order time) |
| quantity | INT | Number of items |
| unit_price | DECIMAL(8,2) | Price at order time |
| customizations | JSONB | Selected customizations |
| total_price | DECIMAL(8,2) | quantity × unit_price + customization extras |

### Entity: Rider (Delivery Partner)

| Field | Type | Description |
|-------|------|-------------|
| rider_id | UUID (PK) | Unique identifier |
| name | VARCHAR(200) | Rider name |
| phone | VARCHAR(15) | Mobile number |
| vehicle_type | ENUM | 'BICYCLE', 'MOTORCYCLE', 'SCOOTER' |
| is_online | BOOLEAN | Currently accepting orders |
| is_busy | BOOLEAN | Currently on a delivery |
| current_order_id | UUID (FK, nullable) | Active order |
| rating | DECIMAL(2,1) | Average rating |
| city | VARCHAR(100) | Operating city |
| created_at | TIMESTAMP | Registration date |

```json
{
  "rider_id": "rdr_suresh_001",
  "name": "Suresh M",
  "phone": "+919123456789",
  "vehicle_type": "MOTORCYCLE",
  "is_online": true,
  "is_busy": true,
  "current_order_id": "ord_abc123",
  "rating": 4.7,
  "city": "Bangalore",
  "created_at": "2023-06-01T08:00:00Z"
}
```

### Entity: RiderLocation (Hot Data — Redis)

| Field | Type | Description |
|-------|------|-------------|
| rider_id | UUID | Rider |
| latitude | DECIMAL(10,7) | Current latitude |
| longitude | DECIMAL(10,7) | Current longitude |
| heading | INT | Direction in degrees |
| speed_kmh | DECIMAL(5,1) | Current speed |
| updated_at | TIMESTAMP | Last update time |

```json
{
  "rider_id": "rdr_suresh_001",
  "latitude": 12.9750,
  "longitude": 77.6100,
  "heading": 180,
  "speed_kmh": 25.5,
  "updated_at": "2024-06-20T19:40:12Z"
}
```

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| User → Order | One-to-Many | A user places many orders |
| Restaurant → Order | One-to-Many | A restaurant receives many orders |
| Restaurant → MenuItem | One-to-Many | A restaurant has many menu items |
| Order → OrderItem | One-to-Many | An order contains multiple items |
| Rider → Order | One-to-Many | A rider delivers many orders (one at a time) |
| Rider → RiderLocation | One-to-One | A rider has one current location (real-time) |

---

**Next** → [🔄 API Design](02-api-design.md)
