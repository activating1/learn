# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Hotel Search | Search hotels by city/area/coordinates, check-in/check-out dates, number of guests, and rooms |
| FR-02 | Filtering & Sorting | Filter by price range, star rating, amenities, meal plan, free cancellation; sort by price, rating, popularity |
| FR-03 | Hotel Detail Page | Show hotel info, photos, amenities, room types with live availability and pricing |
| FR-04 | Room Selection | User selects room type, quantity, and meal plan; system shows total price breakdown |
| FR-05 | Inventory Hold | Temporarily hold selected rooms during checkout (e.g., 10-15 minutes) to prevent others from booking |
| FR-06 | Guest Details | Capture guest names, contact info, special requests before payment |
| FR-07 | Payment Processing | Support multiple payment methods: UPI, credit/debit cards, net banking, wallets, EMI, pay-at-hotel |
| FR-08 | Booking Confirmation | Generate booking ID, send confirmation via email/SMS/push with voucher |
| FR-09 | Booking Management | View, modify (date change, room upgrade), or cancel bookings |
| FR-10 | Cancellation & Refund | Apply cancellation policy (free/partial/non-refundable), process refund to original payment method |
| FR-11 | Reviews & Ratings | Users rate and review hotels post-stay |
| FR-12 | Coupons & Offers | Apply promo codes, loyalty discounts, bank offers at checkout |
| FR-13 | Autocomplete | Location/hotel name autocomplete with type-ahead suggestions |
| FR-14 | Multi-Currency | Display prices in user's preferred currency |
| FR-15 | Hotel Onboarding | Hotels/chains register, upload inventory, set rate plans and policies |

### Priority Matrix

```
                        IMPACT
                    Low         High
                ┌───────────┬───────────┐
           High │  FR-11    │  FR-01    │
                │  FR-14    │  FR-02    │
     FREQUENCY  │  FR-13    │  FR-03    │
                │           │  FR-04    │
                │           │  FR-05    │
                ├───────────┼───────────┤
           Low  │  FR-15    │  FR-06    │
                │           │  FR-07    │
                │           │  FR-08    │
                │           │  FR-09    │
                │           │  FR-10    │
                │           │  FR-12    │
                └───────────┴───────────┘
```

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.99% | Downtime = lost revenue; users won't wait and go to competitors |
| **Search Latency** | P99 < 500ms | Users expect instant search results; 1s delay = 7% conversion drop |
| **Booking Latency** | P99 < 5s (end-to-end) | Slow checkout = cart abandonment (~70% industry avg already) |
| **Inventory Consistency** | Strong consistency | Double booking is unacceptable — guest arrives, no room available |
| **Payment Reliability** | > 95% success rate | Failed payments = lost bookings; must handle retries gracefully |
| **Throughput - Search** | 5K queries/sec (peak) | Holiday season spikes (Diwali, New Year, summer) |
| **Throughput - Bookings** | 500 bookings/sec (peak) | Flash sale / holiday rush |
| **Scalability** | Horizontal | 5x peak during holidays; must auto-scale |
| **Data Durability** | Zero booking data loss | Bookings = financial transactions; must survive any failure |
| **Idempotency** | All write operations | Network retries must not create duplicate bookings or charges |

### CAP Theorem Trade-offs

```
    Inventory & Bookings: CP (Consistency + Partition Tolerance)
    - MUST be strongly consistent — double booking is unacceptable
    - Brief unavailability is better than overselling
    - PostgreSQL with row-level locking

    Hotel Metadata & Search Index: AP (Availability + Partition Tolerance)
    - Search must always return results
    - Slightly stale hotel info is acceptable
    - Elasticsearch with eventual consistency

    Pricing & Availability Cache: AP
    - Cached prices can be slightly stale (seconds, not minutes)
    - Search page shows approximate availability
    - Exact check happens at booking time
```

---

## 3. Scale Estimation

### Data Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Hotels on platform | 200,000 | Budget to luxury, pan-India + international |
| Room types per hotel | ~10 | Standard, Deluxe, Suite, etc. |
| Total room-type entries | 2 million | 200K × 10 |
| Physical rooms per hotel | ~50 avg | Varies: 10 for boutique, 500 for chains |
| Total physical rooms | 10 million | 200K × 50 |
| Inventory records (room × date) | 3.65 billion/year | 10M rooms × 365 days |
| Active inventory window | 180 days | Bookable up to 6 months ahead |
| Active inventory records | ~1.8 billion | 10M × 180 |
| Bookings/day | 500,000 | ~1% of 50M searches |
| Active bookings at any time | ~5 million | Avg stay 2 days + future bookings |
| Payment transactions/day | 600,000 | Bookings + partial payments + refunds |

### Storage Estimation

| Data Type | Size | Total |
|-----------|------|-------|
| Hotel metadata (200K × 5 KB) | 1 GB | Small |
| Room type definitions (2M × 1 KB) | 2 GB | Small |
| Inventory records (1.8B × 50 bytes) | 90 GB | Active window only |
| Booking records (5M active × 2 KB) | 10 GB | Active bookings |
| Booking history (all time) | ~500 GB | Growing, archived to cold storage |
| Payment records | 200 GB | All transactions, never deleted |
| Search index (Elasticsearch) | ~20 GB | Hotel + room + pricing data |
| User data (30M users × 1 KB) | 30 GB | Profiles, preferences |
| Reviews (50M × 500 bytes) | 25 GB | All reviews |
| Photo URLs + CDN refs | 5 GB | URLs only; images on CDN |
| **Total active** | | **~900 GB** |

### Throughput Estimation

| Operation | QPS (avg) | QPS (peak) |
|-----------|-----------|------------|
| Hotel search | 600 | 5,000 |
| Autocomplete | 1,200 | 8,000 |
| Hotel detail (rooms + availability) | 400 | 3,000 |
| Initiate booking (hold) | 60 | 500 |
| Payment processing | 50 | 400 |
| Booking confirmation | 50 | 400 |
| Cancellation | 10 | 100 |
| Inventory updates (from hotels) | 500 | 2,000 |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                         │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────────┐        ┌──────────────┐
    │              │ 1     N │                  │ N    1 │              │
    │    Hotel     │────────►│    RoomType      │◄───────│   RatePlan   │
    │              │  has    │                  │ priced │              │
    └──────┬───────┘         └────────┬─────────┘  by    └──────────────┘
           │                          │
           │ 1                        │ 1
           │                          │
           ▼                          ▼
    ┌──────────────┐         ┌──────────────────┐
    │              │         │                  │
    │   Location   │         │   Inventory      │
    │  (city/area) │         │ (room_type ×     │
    │              │         │  date → count)   │
    └──────────────┘         └────────┬─────────┘
                                      │
                                      │ checked by
                                      ▼
    ┌──────────────┐         ┌──────────────────┐        ┌──────────────┐
    │              │ 1     N │                  │ 1    1 │              │
    │     User     │────────►│    Booking       │───────►│   Payment    │
    │              │ makes   │                  │ paid   │              │
    └──────┬───────┘         └────────┬─────────┘  via   └──────────────┘
           │                          │
           │ 1     N                  │ 1     N
           ▼                          ▼
    ┌──────────────┐         ┌──────────────────┐
    │              │         │                  │
    │    Review    │         │  BookingRoom     │
    │              │         │ (rooms in this   │
    │              │         │  booking)        │
    └──────────────┘         └──────────────────┘
```

### Entity: Hotel

| Field | Type | Description |
|-------|------|-------------|
| hotel_id | UUID (PK) | Unique identifier |
| name | VARCHAR(500) | Hotel name |
| description | TEXT | Detailed description |
| address | VARCHAR(500) | Street address |
| city | VARCHAR(200) | City name |
| state | VARCHAR(200) | State/province |
| country_code | VARCHAR(3) | ISO 3166-1 alpha-2 |
| latitude | DECIMAL(10,7) | GPS latitude |
| longitude | DECIMAL(10,7) | GPS longitude |
| star_rating | DECIMAL(2,1) | 1.0 - 5.0 official star rating |
| user_rating | DECIMAL(2,1) | Aggregated user rating 1.0-5.0 |
| review_count | INT | Total number of reviews |
| amenities | JSONB | Array of amenity tags |
| hotel_type | ENUM | 'HOTEL', 'RESORT', 'HOMESTAY', 'APARTMENT', 'VILLA', 'HOSTEL' |
| photo_urls | JSONB | Array of photo CDN URLs |
| check_in_time | TIME | Standard check-in time (e.g., 14:00) |
| check_out_time | TIME | Standard check-out time (e.g., 11:00) |
| cancellation_policy | ENUM | 'FREE', 'PARTIAL', 'NON_REFUNDABLE' |
| is_active | BOOLEAN | Whether hotel is currently listed |
| onboarded_at | TIMESTAMP | When hotel was onboarded |
| updated_at | TIMESTAMP | Last metadata update |

```json
{
  "hotel_id": "htl_taj_mum_001",
  "name": "Taj Mahal Palace",
  "description": "Iconic luxury hotel overlooking the Gateway of India...",
  "address": "Apollo Bunder, Colaba, Mumbai 400001",
  "city": "Mumbai",
  "state": "Maharashtra",
  "country_code": "IN",
  "latitude": 18.9217,
  "longitude": 72.8332,
  "star_rating": 5.0,
  "user_rating": 4.8,
  "review_count": 15200,
  "amenities": ["wifi", "pool", "gym", "spa", "restaurant", "bar", "valet_parking", "concierge", "room_service"],
  "hotel_type": "HOTEL",
  "photo_urls": [
    "https://cdn.mmt.com/photos/htl_taj_mum_001/exterior.jpg",
    "https://cdn.mmt.com/photos/htl_taj_mum_001/lobby.jpg"
  ],
  "check_in_time": "15:00",
  "check_out_time": "12:00",
  "cancellation_policy": "PARTIAL",
  "is_active": true,
  "onboarded_at": "2020-01-15T10:00:00Z",
  "updated_at": "2024-06-20T16:30:00Z"
}
```

### Entity: RoomType

| Field | Type | Description |
|-------|------|-------------|
| room_type_id | UUID (PK) | Unique identifier |
| hotel_id | UUID (FK) | Parent hotel |
| name | VARCHAR(200) | Room type name (e.g., "Deluxe Sea View") |
| description | TEXT | Room description |
| max_occupancy | INT | Maximum guests allowed |
| bed_type | ENUM | 'SINGLE', 'DOUBLE', 'QUEEN', 'KING', 'TWIN' |
| room_size_sqft | INT | Room size in sq ft |
| amenities | JSONB | Room-specific amenities |
| photo_urls | JSONB | Room photos |
| total_rooms | INT | Total physical rooms of this type |
| is_active | BOOLEAN | Currently available for booking |

```json
{
  "room_type_id": "rt_taj_dlx_sea_001",
  "hotel_id": "htl_taj_mum_001",
  "name": "Deluxe Sea View Room",
  "description": "Spacious room with panoramic views of the Arabian Sea...",
  "max_occupancy": 3,
  "bed_type": "KING",
  "room_size_sqft": 450,
  "amenities": ["minibar", "safe", "bathtub", "balcony", "sea_view"],
  "photo_urls": ["https://cdn.mmt.com/photos/rt_taj_dlx_sea_001/main.jpg"],
  "total_rooms": 40,
  "is_active": true
}
```

### Entity: RatePlan

| Field | Type | Description |
|-------|------|-------------|
| rate_plan_id | UUID (PK) | Unique identifier |
| room_type_id | UUID (FK) | Which room type |
| hotel_id | UUID (FK) | Parent hotel (denormalized) |
| name | VARCHAR(200) | Plan name (e.g., "Room Only", "With Breakfast") |
| meal_plan | ENUM | 'ROOM_ONLY', 'BREAKFAST', 'HALF_BOARD', 'FULL_BOARD' |
| base_price | DECIMAL(10,2) | Base price per night |
| currency | VARCHAR(3) | ISO 4217 currency code |
| cancellation_type | ENUM | 'FREE_CANCEL', 'PARTIAL_REFUND', 'NON_REFUNDABLE' |
| free_cancel_before_hours | INT | Free cancel deadline (hours before check-in) |
| tax_rate_pct | DECIMAL(4,2) | GST/tax percentage |
| is_active | BOOLEAN | Currently offered |

```json
{
  "rate_plan_id": "rp_taj_dlx_bf_001",
  "room_type_id": "rt_taj_dlx_sea_001",
  "hotel_id": "htl_taj_mum_001",
  "name": "Deluxe Sea View - With Breakfast",
  "meal_plan": "BREAKFAST",
  "base_price": 12500.00,
  "currency": "INR",
  "cancellation_type": "FREE_CANCEL",
  "free_cancel_before_hours": 48,
  "tax_rate_pct": 18.00,
  "is_active": true
}
```

### Entity: Inventory

| Field | Type | Description |
|-------|------|-------------|
| inventory_id | UUID (PK) | Unique identifier |
| hotel_id | UUID (FK) | Hotel |
| room_type_id | UUID (FK) | Room type |
| date | DATE | Specific date |
| total_rooms | INT | Total rooms of this type |
| booked_rooms | INT | Currently booked |
| held_rooms | INT | Temporarily held (checkout in progress) |
| available_rooms | INT | Computed: total - booked - held |
| price_override | DECIMAL(10,2) | Date-specific price override (null = use rate plan base) |
| min_stay_nights | INT | Minimum stay requirement for this date |
| is_closed | BOOLEAN | Manually closed by hotel |

```json
{
  "inventory_id": "inv_taj_dlx_20240715",
  "hotel_id": "htl_taj_mum_001",
  "room_type_id": "rt_taj_dlx_sea_001",
  "date": "2024-07-15",
  "total_rooms": 40,
  "booked_rooms": 32,
  "held_rooms": 2,
  "available_rooms": 6,
  "price_override": 15000.00,
  "min_stay_nights": 1,
  "is_closed": false
}
```

### Entity: Booking

| Field | Type | Description |
|-------|------|-------------|
| booking_id | UUID (PK) | Unique booking identifier |
| booking_code | VARCHAR(10) | Human-readable booking code (e.g., "MMT8A3F2K") |
| user_id | UUID (FK) | Who booked |
| hotel_id | UUID (FK) | Which hotel |
| check_in | DATE | Check-in date |
| check_out | DATE | Check-out date |
| num_nights | INT | Number of nights |
| num_rooms | INT | Number of rooms booked |
| num_guests | INT | Total guests |
| status | ENUM | 'HOLD', 'PENDING_PAYMENT', 'CONFIRMED', 'CHECKED_IN', 'COMPLETED', 'CANCELLED', 'NO_SHOW' |
| subtotal | DECIMAL(10,2) | Pre-tax total |
| tax_amount | DECIMAL(10,2) | Tax amount |
| discount_amount | DECIMAL(10,2) | Coupon/offer discount |
| total_amount | DECIMAL(10,2) | Final amount charged |
| currency | VARCHAR(3) | Currency code |
| coupon_code | VARCHAR(50) | Applied coupon (nullable) |
| special_requests | TEXT | Guest special requests |
| guest_name | VARCHAR(200) | Primary guest name |
| guest_email | VARCHAR(200) | Contact email |
| guest_phone | VARCHAR(20) | Contact phone |
| hold_expires_at | TIMESTAMP | When the hold expires (null if confirmed) |
| idempotency_key | UUID | Client-generated key for duplicate prevention |
| created_at | TIMESTAMP | Booking creation time |
| updated_at | TIMESTAMP | Last status change |
| cancelled_at | TIMESTAMP | Cancellation time (nullable) |
| cancellation_reason | VARCHAR(500) | Reason for cancellation |
| refund_amount | DECIMAL(10,2) | Refund amount (if cancelled) |

```json
{
  "booking_id": "bkg_abc123def456",
  "booking_code": "MMT8A3F2K",
  "user_id": "usr_nikhil_001",
  "hotel_id": "htl_taj_mum_001",
  "check_in": "2024-07-15",
  "check_out": "2024-07-18",
  "num_nights": 3,
  "num_rooms": 1,
  "num_guests": 2,
  "status": "CONFIRMED",
  "subtotal": 45000.00,
  "tax_amount": 8100.00,
  "discount_amount": 2000.00,
  "total_amount": 51100.00,
  "currency": "INR",
  "coupon_code": "MMTDEAL20",
  "special_requests": "High floor with sea view please",
  "guest_name": "Nikhil Gupta",
  "guest_email": "nikhil@example.com",
  "guest_phone": "+91-9876543210",
  "hold_expires_at": null,
  "idempotency_key": "idem_xyz789",
  "created_at": "2024-06-20T14:30:00Z",
  "updated_at": "2024-06-20T14:35:00Z",
  "cancelled_at": null,
  "cancellation_reason": null,
  "refund_amount": null
}
```

### Entity: BookingRoom

| Field | Type | Description |
|-------|------|-------------|
| booking_room_id | UUID (PK) | Unique identifier |
| booking_id | UUID (FK) | Parent booking |
| room_type_id | UUID (FK) | Room type booked |
| rate_plan_id | UUID (FK) | Rate plan selected |
| quantity | INT | How many rooms of this type |
| price_per_night | DECIMAL(10,2) | Locked-in price per night |
| guest_names | JSONB | Names of guests for this room |

```json
{
  "booking_room_id": "br_abc123_room1",
  "booking_id": "bkg_abc123def456",
  "room_type_id": "rt_taj_dlx_sea_001",
  "rate_plan_id": "rp_taj_dlx_bf_001",
  "quantity": 1,
  "price_per_night": 15000.00,
  "guest_names": ["Nikhil Gupta", "Priya Gupta"]
}
```

### Entity: Payment

| Field | Type | Description |
|-------|------|-------------|
| payment_id | UUID (PK) | Unique identifier |
| booking_id | UUID (FK) | Which booking |
| user_id | UUID (FK) | Who paid |
| amount | DECIMAL(10,2) | Payment amount |
| currency | VARCHAR(3) | Currency code |
| method | ENUM | 'UPI', 'CREDIT_CARD', 'DEBIT_CARD', 'NET_BANKING', 'WALLET', 'EMI', 'PAY_AT_HOTEL' |
| status | ENUM | 'INITIATED', 'PROCESSING', 'SUCCESS', 'FAILED', 'REFUNDED', 'PARTIAL_REFUND' |
| gateway | VARCHAR(50) | Payment gateway used (Razorpay, PayU, etc.) |
| gateway_transaction_id | VARCHAR(200) | Gateway's reference ID |
| idempotency_key | UUID | Prevent duplicate charges |
| created_at | TIMESTAMP | Payment initiation time |
| completed_at | TIMESTAMP | Payment completion time |
| refund_id | VARCHAR(200) | Refund reference (if refunded) |

```json
{
  "payment_id": "pay_xyz789",
  "booking_id": "bkg_abc123def456",
  "user_id": "usr_nikhil_001",
  "amount": 51100.00,
  "currency": "INR",
  "method": "UPI",
  "status": "SUCCESS",
  "gateway": "razorpay",
  "gateway_transaction_id": "rpay_tx_abc123",
  "idempotency_key": "idem_pay_xyz789",
  "created_at": "2024-06-20T14:33:00Z",
  "completed_at": "2024-06-20T14:33:45Z",
  "refund_id": null
}
```

### Entity: Review

| Field | Type | Description |
|-------|------|-------------|
| review_id | UUID (PK) | Unique identifier |
| booking_id | UUID (FK) | Linked booking (one review per booking) |
| user_id | UUID (FK) | Reviewer |
| hotel_id | UUID (FK) | Reviewed hotel |
| overall_rating | DECIMAL(2,1) | 1.0 - 5.0 |
| cleanliness | DECIMAL(2,1) | Sub-rating |
| service | DECIMAL(2,1) | Sub-rating |
| location | DECIMAL(2,1) | Sub-rating |
| value_for_money | DECIMAL(2,1) | Sub-rating |
| title | VARCHAR(200) | Review title |
| body | TEXT | Review text |
| photos | JSONB | User-uploaded photos |
| is_verified | BOOLEAN | Verified stay (linked to booking) |
| created_at | TIMESTAMP | When review was written |

```json
{
  "review_id": "rev_abc123",
  "booking_id": "bkg_abc123def456",
  "user_id": "usr_nikhil_001",
  "hotel_id": "htl_taj_mum_001",
  "overall_rating": 4.5,
  "cleanliness": 5.0,
  "service": 4.5,
  "location": 5.0,
  "value_for_money": 3.5,
  "title": "Amazing sea view, excellent service",
  "body": "The room was spacious with a stunning view of the Arabian Sea...",
  "photos": ["https://cdn.mmt.com/reviews/rev_abc123/photo1.jpg"],
  "is_verified": true,
  "created_at": "2024-07-20T10:00:00Z"
}
```

---

## 5. Booking State Machine

```
                    ┌──────────┐
                    │  SEARCH  │ (user searches & selects room)
                    └────┬─────┘
                         │ initiate_booking()
                         ▼
                    ┌──────────┐  hold expires    ┌──────────────┐
                    │   HOLD   │─────────────────►│  EXPIRED     │
                    │ (10 min) │                   │ (rooms       │
                    └────┬─────┘                   │  released)   │
                         │ submit_payment()        └──────────────┘
                         ▼
                 ┌────────────────┐
                 │    PENDING     │
                 │   PAYMENT      │
                 └───┬────────┬───┘
                     │        │
          payment    │        │  payment
          success    │        │  failed
                     ▼        ▼
              ┌──────────┐  ┌──────────┐
              │CONFIRMED │  │  FAILED  │ (rooms released)
              └────┬─────┘  └──────────┘
                   │
          ┌────────┼────────┐
          │        │        │
    cancel│  check │  no    │
          │  in    │  show  │
          ▼        ▼        ▼
    ┌──────────┐ ┌────────┐ ┌──────────┐
    │CANCELLED │ │CHECKED │ │ NO_SHOW  │
    │(refund   │ │  IN    │ │(no refund│
    │ applied) │ └───┬────┘ │ charged) │
    └──────────┘     │      └──────────┘
                     │ check out
                     ▼
              ┌──────────┐
              │COMPLETED │
              │(eligible │
              │for review)│
              └──────────┘
```

---

## 6. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| Hotel → RoomType | One-to-Many | A hotel has multiple room types |
| RoomType → RatePlan | One-to-Many | A room type has multiple rate plans (meal combos, refund policies) |
| RoomType → Inventory | One-to-Many | Each room type has daily inventory records |
| User → Booking | One-to-Many | A user can have multiple bookings |
| Booking → BookingRoom | One-to-Many | A booking can include multiple room types |
| Booking → Payment | One-to-One | Each booking has one payment (can have partial refunds) |
| User → Review | One-to-Many | User can review multiple hotels |
| Booking → Review | One-to-One | One review per booking |
| Hotel → Review | One-to-Many | A hotel has many reviews |

---

**Next** → [🔄 API Design](02-api-design.md)
