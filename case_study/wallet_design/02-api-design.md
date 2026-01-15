# API Design

## 🎯 Design Principles

Before diving into the API, let's establish our design principles:

1. **RESTful conventions** - Predictable, standard HTTP semantics
2. **Idempotency** - Safe to retry failed requests
3. **Precision** - No floating-point errors with money
4. **Security** - Authentication, authorization, rate limiting

---

## 📡 Balance Transfer API

### Endpoint Definition

```
┌────────────────────────────────────────────────────────────────┐
│                    BALANCE TRANSFER API                         │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   POST /v1/wallet/balance_transfer                             │
│                                                                 │
│   Purpose: Transfer money from one wallet to another           │
│   Auth:    Bearer token (OAuth 2.0)                            │
│   Rate:    1000 requests/minute per user                       │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### Request Schema

```json
{
  "from_account": "acc_A1B2C3D4E5",
  "to_account": "acc_F6G7H8I9J0",
  "amount": "100.00",
  "currency": "USD",
  "transaction_id": "81589988-2664-11ec-9621-8242ac138882"
}
```

### Field Specifications

| Field | Type | Description | Example | Required |
|-------|------|-------------|---------|----------|
| `from_account` | string | Source wallet ID (debit) | `acc_A1B2C3D4` | ✅ |
| `to_account` | string | Destination wallet ID (credit) | `acc_F6G7H8I9` | ✅ |
| `amount` | string | Transfer amount | `"100.00"` | ✅ |
| `currency` | string | ISO 4217 currency code | `"USD"` | ✅ |
| `transaction_id` | uuid | Client-generated deduplication ID | `uuid-v4` | ✅ |

---

## ⚠️ Critical: Why `amount` is a String, Not a Number

### The Floating-Point Problem

```
┌────────────────────────────────────────────────────────────────┐
│            THE FLOATING-POINT PRECISION PROBLEM                 │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   In most programming languages:                               │
│                                                                 │
│   0.1 + 0.2 = 0.30000000000000004  ❌ Not 0.3!                 │
│                                                                 │
│   WHY? Floating-point (IEEE 754) can't represent               │
│   some decimal numbers exactly in binary.                      │
│                                                                 │
│   For money, this is CATASTROPHIC:                             │
│                                                                 │
│   ┌─────────────────────────────────────────────────────┐      │
│   │  Account A: $1000.00                                 │      │
│   │  Transfer: $0.10 × 1 million times                   │      │
│   │                                                      │      │
│   │  Expected: $1000.00 - $100,000.00 = -$99,000.00     │      │
│   │  Actual:   $1000.00 - $99,999.9999847 = ???         │      │
│   │                                                      │      │
│   │  Rounding errors accumulate!                         │      │
│   └─────────────────────────────────────────────────────┘      │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### The Solution: String + Backend Parsing

```python
# ❌ BAD: Using float
amount = 0.1 + 0.2  # 0.30000000000000004

# ✅ GOOD: Using Decimal (parsed from string)
from decimal import Decimal, ROUND_HALF_UP

amount = Decimal("0.1") + Decimal("0.2")  # Decimal('0.3')

# For storage: Use integer cents (avoid decimals entirely)
amount_cents = int(Decimal("100.00") * 100)  # 10000 cents
```

```
┌────────────────────────────────────────────────────────────────┐
│                  MONEY HANDLING BEST PRACTICES                  │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   API Layer:     Accept as STRING      "100.00"                │
│        │                                                        │
│        ▼                                                        │
│   Service Layer: Parse to Decimal      Decimal("100.00")       │
│        │                                                        │
│        ▼                                                        │
│   Storage Layer: Store as INTEGER      10000 (cents)           │
│        │         or DECIMAL(19,4)      100.0000                │
│        ▼                                                        │
│   Response:      Return as STRING      "100.00"                │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Idempotency via `transaction_id`

### The Problem: Network Failures

```
┌────────────────────────────────────────────────────────────────┐
│                    NETWORK FAILURE SCENARIO                     │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Client                           Server                       │
│     │                                │                          │
│     │──── POST /transfer ────────────►                          │
│     │     (txn_id: abc-123)          │                          │
│     │                                │ ✓ Process transfer       │
│     │                                │ ✓ Debit A                │
│     │                                │ ✓ Credit B               │
│     │◄────── 200 OK ─────────────────│                          │
│     │                                │                          │
│     ╳ ← Network timeout!             │                          │
│     │                                │                          │
│     │    Client thinks it failed     │                          │
│     │    Client retries...           │                          │
│     │                                │                          │
│     │──── POST /transfer ────────────►                          │
│     │     (txn_id: abc-123)          │                          │
│     │                                │                          │
│     │    WITHOUT IDEMPOTENCY:        │                          │
│     │    Money transferred TWICE! 💥  │                          │
│     │                                │                          │
│     │    WITH IDEMPOTENCY:           │                          │
│     │    Server recognizes duplicate │                          │
│     │    Returns cached response ✓   │                          │
│     │                                │                          │
└────────────────────────────────────────────────────────────────┘
```

### Implementation Strategy

```python
class TransferService:
    def __init__(self, db, cache):
        self.db = db
        self.cache = cache  # Redis for idempotency keys
    
    def transfer(self, request: TransferRequest) -> TransferResponse:
        # 1. Check idempotency cache
        cached = self.cache.get(f"txn:{request.transaction_id}")
        if cached:
            return TransferResponse.from_cache(cached)
        
        # 2. Check database for completed transaction
        existing = self.db.get_transaction(request.transaction_id)
        if existing:
            return TransferResponse.from_db(existing)
        
        # 3. Process new transaction
        try:
            result = self._execute_transfer(request)
            
            # 4. Cache result (with TTL)
            self.cache.setex(
                f"txn:{request.transaction_id}",
                ttl=86400,  # 24 hours
                value=result.to_json()
            )
            
            return result
        except Exception as e:
            # Don't cache errors - allow retry
            raise
```

---

## 📤 Response Schema

### Success Response (HTTP 200)

```json
{
  "status": "success",
  "transaction_id": "81589988-2664-11ec-9621-8242ac138882",
  "from_account": {
    "account_id": "acc_A1B2C3D4E5",
    "new_balance": "900.00"
  },
  "to_account": {
    "account_id": "acc_F6G7H8I9J0",
    "new_balance": "600.00"
  },
  "transferred_amount": "100.00",
  "currency": "USD",
  "timestamp": "2024-01-15T10:30:00.000Z"
}
```

### Error Responses

```json
// HTTP 400 - Insufficient Funds
{
  "status": "error",
  "error_code": "INSUFFICIENT_FUNDS",
  "message": "Account acc_A1B2C3D4E5 has insufficient balance",
  "transaction_id": "81589988-2664-11ec-9621-8242ac138882",
  "available_balance": "50.00",
  "requested_amount": "100.00"
}

// HTTP 404 - Account Not Found
{
  "status": "error",
  "error_code": "ACCOUNT_NOT_FOUND",
  "message": "Account acc_INVALID does not exist",
  "transaction_id": "81589988-2664-11ec-9621-8242ac138882"
}

// HTTP 409 - Duplicate Transaction
{
  "status": "duplicate",
  "error_code": "DUPLICATE_TRANSACTION",
  "message": "Transaction already processed",
  "original_result": { /* original success response */ }
}

// HTTP 500 - Internal Error
{
  "status": "error",
  "error_code": "INTERNAL_ERROR",
  "message": "An unexpected error occurred",
  "transaction_id": "81589988-2664-11ec-9621-8242ac138882",
  "trace_id": "trace-xyz-789"
}
```

---

## 🔐 Security Considerations

### Authentication & Authorization Flow

```
┌────────────────────────────────────────────────────────────────┐
│                    SECURITY FLOW                                │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Client                    API Gateway            Wallet Svc   │
│     │                          │                       │        │
│     │── POST /transfer ────────►                       │        │
│     │   Authorization: Bearer  │                       │        │
│     │   eyJhbGciOiJS...        │                       │        │
│     │                          │                       │        │
│     │                          │ 1. Validate JWT       │        │
│     │                          │ 2. Extract user_id    │        │
│     │                          │ 3. Check rate limit   │        │
│     │                          │ 4. Verify ownership   │        │
│     │                          │    (user owns from_   │        │
│     │                          │     account)          │        │
│     │                          │                       │        │
│     │                          │──── Authorized ───────►        │
│     │                          │     Request           │        │
│     │                          │                       │        │
│     │◄───────────────────────────────── Response ──────│        │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

### Validation Checklist

```python
def validate_transfer_request(request: TransferRequest, user: User) -> None:
    """Validate transfer request before processing."""
    
    # 1. Authorization: User must own source account
    if request.from_account not in user.owned_accounts:
        raise AuthorizationError("Cannot transfer from account you don't own")
    
    # 2. Self-transfer prevention
    if request.from_account == request.to_account:
        raise ValidationError("Cannot transfer to same account")
    
    # 3. Amount validation
    amount = Decimal(request.amount)
    if amount <= 0:
        raise ValidationError("Amount must be positive")
    if amount.as_tuple().exponent < -2:  # More than 2 decimal places
        raise ValidationError("Amount cannot have more than 2 decimal places")
    
    # 4. Currency validation
    if request.currency not in SUPPORTED_CURRENCIES:
        raise ValidationError(f"Currency {request.currency} not supported")
    
    # 5. Transaction ID format
    try:
        uuid.UUID(request.transaction_id)
    except ValueError:
        raise ValidationError("Invalid transaction_id format")
    
    # 6. Account existence
    if not account_exists(request.from_account):
        raise NotFoundError(f"Account {request.from_account} not found")
    if not account_exists(request.to_account):
        raise NotFoundError(f"Account {request.to_account} not found")
```

---

## 📊 API Summary

```
┌────────────────────────────────────────────────────────────────┐
│                      API SPECIFICATION                          │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│   Endpoint:    POST /v1/wallet/balance_transfer                │
│                                                                 │
│   Headers:                                                      │
│   ├── Authorization: Bearer <token>                            │
│   ├── Content-Type: application/json                           │
│   ├── X-Request-ID: <uuid>  (for tracing)                     │
│   └── X-Idempotency-Key: <transaction_id>  (optional alias)   │
│                                                                 │
│   Request:                                                      │
│   ├── from_account: string (required)                          │
│   ├── to_account: string (required)                            │
│   ├── amount: string (required, decimal format)                │
│   ├── currency: string (required, ISO 4217)                    │
│   └── transaction_id: uuid (required)                          │
│                                                                 │
│   Responses:                                                    │
│   ├── 200: Success                                             │
│   ├── 400: Bad Request (validation error)                      │
│   ├── 401: Unauthorized                                        │
│   ├── 403: Forbidden (not account owner)                       │
│   ├── 404: Account not found                                   │
│   ├── 409: Duplicate transaction                               │
│   ├── 422: Insufficient funds                                  │
│   ├── 429: Rate limited                                        │
│   └── 500: Internal server error                               │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

---

## 📚 Next Steps

Now that we have our API defined, let's explore different architectural approaches:

→ **[HLD: In-Memory Solution](./hld/01-in-memory-solution.md)** - Start with the simplest approach

