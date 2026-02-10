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
│  │   🏦 ACCOUNTS   │    │   💰 OPERATIONS │    │   📊 INQUIRY    │         │
│  │                 │    │                 │    │                 │         │
│  │ • Open Account  │    │ • Deposit       │    │ • Get Balance   │         │
│  │ • Close Account │    │ • Withdraw      │    │ • Get Statement │         │
│  │ • Get Account   │    │ • Transfer      │    │ • Txn History   │         │
│  │ • Freeze/Unfreeze│   │ • Hold/Release  │    │                 │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Account APIs

### POST /api/v1/accounts — Open Account

**Request:**

```json
{
  "customer_id": "cust_x1y2z3",
  "account_type": "CHECKING",
  "currency": "USD",
  "initial_deposit": 1000.00,
  "overdraft_limit": 500.00,
  "idempotency_key": "open_cust_x1y2z3_checking_20240620"
}
```

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "account_id": "acc_a1b2c3d4",
    "account_number": "1234567890",
    "account_type": "CHECKING",
    "currency": "USD",
    "balance": 1000.00,
    "status": "ACTIVE",
    "opened_at": "2024-06-20T10:00:00Z"
  }
}
```

### DELETE /api/v1/accounts/{account_id} — Close Account

Only allowed when balance is zero.

### GET /api/v1/accounts/{account_id} — Get Account Details

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "account_id": "acc_a1b2c3d4",
    "customer_id": "cust_x1y2z3",
    "account_type": "CHECKING",
    "account_number": "1234567890",
    "currency": "USD",
    "balance": 5432.10,
    "available_balance": 5232.10,
    "hold_amount": 200.00,
    "overdraft_limit": 500.00,
    "status": "ACTIVE",
    "opened_at": "2020-03-15T10:00:00Z"
  }
}
```

---

## 3. Operation APIs

### POST /api/v1/accounts/{account_id}/deposit — Deposit

**Request:**

```json
{
  "amount": 500.00,
  "currency": "USD",
  "description": "Direct deposit - salary",
  "idempotency_key": "dep_cust_x1y2z3_20240620_001"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "transaction_id": "txn_dep_001",
    "transaction_type": "DEPOSIT",
    "amount": 500.00,
    "balance_before": 5432.10,
    "balance_after": 5932.10,
    "status": "COMPLETED",
    "created_at": "2024-06-20T14:30:00Z"
  }
}
```

### POST /api/v1/accounts/{account_id}/withdraw — Withdraw

**Request:**

```json
{
  "amount": 200.00,
  "currency": "USD",
  "description": "ATM withdrawal",
  "idempotency_key": "wd_cust_x1y2z3_20240620_001"
}
```

**Response (400 - Insufficient Funds):**

```json
{
  "success": false,
  "error": {
    "code": "INSUFFICIENT_FUNDS",
    "message": "Available balance $150.00 is less than withdrawal $200.00",
    "available_balance": 150.00
  }
}
```

### POST /api/v1/transfers — Fund Transfer

**Request:**

```json
{
  "from_account_id": "acc_a1b2c3d4",
  "to_account_id": "acc_e5f6g7h8",
  "amount": 100.00,
  "currency": "USD",
  "description": "Transfer to savings",
  "idempotency_key": "xfer_cust_x1y2z3_20240620_001"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "transfer_id": "ref_transfer_p4q5r6",
    "from_transaction": {
      "transaction_id": "txn_out_001",
      "type": "TRANSFER_OUT",
      "amount": 100.00,
      "balance_after": 5332.10
    },
    "to_transaction": {
      "transaction_id": "txn_in_001",
      "type": "TRANSFER_IN",
      "amount": 100.00,
      "balance_after": 2100.00
    },
    "status": "COMPLETED",
    "created_at": "2024-06-20T14:30:00Z"
  }
}
```

---

## 4. Inquiry APIs

### GET /api/v1/accounts/{account_id}/balance — Get Balance

**Response:**

```json
{
  "success": true,
  "data": {
    "account_id": "acc_a1b2c3d4",
    "balance": 5432.10,
    "available_balance": 5232.10,
    "hold_amount": 200.00,
    "currency": "USD",
    "as_of": "2024-06-20T14:30:00Z"
  }
}
```

### GET /api/v1/accounts/{account_id}/transactions — Transaction History

```
GET /api/v1/accounts/{account_id}/transactions?from=2024-06-01&to=2024-06-20&cursor={cursor}&limit=20
```

**Response:**

```json
{
  "success": true,
  "data": [
    {
      "transaction_id": "txn_001",
      "type": "DEPOSIT",
      "amount": 3000.00,
      "balance_after": 5432.10,
      "description": "Direct deposit - Employer",
      "created_at": "2024-06-19T09:00:00Z"
    },
    {
      "transaction_id": "txn_002",
      "type": "WITHDRAWAL",
      "amount": 200.00,
      "balance_after": 5232.10,
      "description": "ATM withdrawal",
      "created_at": "2024-06-20T14:30:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "eyJ0cyI6MTcxODg3MDkwMH0=",
    "has_more": true,
    "count": 20
  }
}
```

---

## 5. Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | INSUFFICIENT_FUNDS | Not enough balance for operation |
| 400 | INVALID_AMOUNT | Amount must be positive |
| 400 | ACCOUNT_CLOSED | Cannot operate on closed account |
| 400 | ACCOUNT_FROZEN | Account is frozen |
| 400 | SAME_ACCOUNT | Cannot transfer to same account |
| 404 | ACCOUNT_NOT_FOUND | Account does not exist |
| 409 | DUPLICATE_REQUEST | Idempotency key already processed |
| 409 | CONCURRENT_MODIFICATION | Retry due to version conflict |
| 500 | INTERNAL_ERROR | Server error |

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
