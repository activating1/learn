# 🔄 API Design

[← Previous: Requirements & Entities](01-requirements-and-entities.md) | [Next: Basic HLD →](03-basic-hld.md)

---

## 1. API Overview

ATM APIs are internal service-to-service calls between the ATM terminal and the bank's core processing system. Communication uses TLS-encrypted channels.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              API DOMAINS                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   🔐 AUTH       │    │   💰 TRANSACTION│    │   📊 INQUIRY    │         │
│  │                 │    │                 │    │                 │         │
│  │ • Verify Card   │    │ • Withdraw      │    │ • Balance Check │         │
│  │ • Verify PIN    │    │ • Deposit       │    │ • Mini Statement│         │
│  │ • Start Session │    │ • Transfer      │    │ • Daily Limit   │         │
│  │ • End Session   │    │ • Confirm       │    │                 │         │
│  └─────────────────┘    │ • Reverse       │    └─────────────────┘         │
│                          └─────────────────┘                                │
│  ┌─────────────────┐    ┌─────────────────┐                                │
│  │   🏧 ATM MGMT  │    │   📋 AUDIT      │                                │
│  │                 │    │                 │                                │
│  │ • Heartbeat     │    │ • Log Event     │                                │
│  │ • Cash Level    │    │ • Get History   │                                │
│  │ • Status Update │    │                 │                                │
│  └─────────────────┘    └─────────────────┘                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Authentication APIs

### POST /api/v1/auth/verify-card — Verify Card

**Request:**

```json
{
  "card_number_encrypted": "ENC{AES-256:a1b2c3d4e5f6...}",
  "atm_id": "ATM_NYC_001"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "session_token": "sess_tk_abc123xyz",
    "card_status": "ACTIVE",
    "card_type": "DEBIT",
    "bank_name": "National Bank",
    "masked_card": "****-****-****-1234",
    "requires_pin": true
  }
}
```

### POST /api/v1/auth/verify-pin — Verify PIN

**Request:**

```json
{
  "session_token": "sess_tk_abc123xyz",
  "pin_encrypted": "ENC{RSA:x1y2z3...}",
  "atm_id": "ATM_NYC_001"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "authenticated": true,
    "accounts": [
      {
        "account_id": "acc_a1b2c3d4",
        "account_type": "CHECKING",
        "masked_account": "****7890"
      },
      {
        "account_id": "acc_e5f6g7h8",
        "account_type": "SAVINGS",
        "masked_account": "****4567"
      }
    ],
    "session_expires_at": "2024-06-20T14:35:00Z"
  }
}
```

**Response (401 - Wrong PIN):**

```json
{
  "success": false,
  "error": {
    "code": "INVALID_PIN",
    "message": "Incorrect PIN entered",
    "remaining_attempts": 2
  }
}
```

---

## 3. Transaction APIs

### POST /api/v1/transactions/withdraw — Cash Withdrawal

**Request:**

```json
{
  "session_token": "sess_tk_abc123xyz",
  "account_id": "acc_a1b2c3d4",
  "amount": 200.00,
  "currency": "USD",
  "atm_id": "ATM_NYC_001",
  "idempotency_key": "ATM_NYC_001_20240620_143000_001"
}
```

**Response (200 OK - Approved):**

```json
{
  "success": true,
  "data": {
    "transaction_id": "txn_x1y2z3",
    "status": "APPROVED",
    "amount": 200.00,
    "balance_after": 5232.10,
    "daily_remaining": 800.00,
    "dispense_instruction": {
      "denominations": {
        "20": 10
      },
      "total": 200.00
    },
    "receipt": {
      "transaction_id": "txn_x1y2z3",
      "date": "2024-06-20T14:30:00Z",
      "amount": 200.00,
      "balance": 5232.10,
      "atm_id": "ATM_NYC_001"
    }
  }
}
```

**Response (400 - Insufficient Funds):**

```json
{
  "success": false,
  "error": {
    "code": "INSUFFICIENT_FUNDS",
    "message": "Account balance insufficient for this withdrawal",
    "available_balance": 150.00
  }
}
```

### POST /api/v1/transactions/withdraw/confirm — Confirm Dispensing

Called after ATM successfully dispenses cash.

**Request:**

```json
{
  "transaction_id": "txn_x1y2z3",
  "atm_id": "ATM_NYC_001",
  "dispensed_successfully": true,
  "dispensed_amount": 200.00
}
```

### POST /api/v1/transactions/withdraw/reverse — Reverse Failed Dispensing

Called if ATM fails to dispense cash.

**Request:**

```json
{
  "transaction_id": "txn_x1y2z3",
  "atm_id": "ATM_NYC_001",
  "reason": "DISPENSER_JAM",
  "dispensed_amount": 0.00
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "transaction_id": "txn_x1y2z3",
    "status": "REVERSED",
    "amount_reversed": 200.00,
    "balance_after": 5432.10
  }
}
```

### POST /api/v1/transactions/deposit — Cash Deposit

**Request:**

```json
{
  "session_token": "sess_tk_abc123xyz",
  "account_id": "acc_a1b2c3d4",
  "amount": 500.00,
  "currency": "USD",
  "atm_id": "ATM_NYC_001",
  "idempotency_key": "ATM_NYC_001_20240620_143500_001"
}
```

### POST /api/v1/transactions/transfer — Fund Transfer

**Request:**

```json
{
  "session_token": "sess_tk_abc123xyz",
  "from_account_id": "acc_a1b2c3d4",
  "to_account_id": "acc_e5f6g7h8",
  "amount": 100.00,
  "idempotency_key": "ATM_NYC_001_20240620_144000_001"
}
```

---

## 4. Inquiry APIs

### GET /api/v1/accounts/{account_id}/balance — Balance Inquiry

**Response:**

```json
{
  "success": true,
  "data": {
    "account_id": "acc_a1b2c3d4",
    "balance": 5432.10,
    "available_balance": 5232.10,
    "hold_amount": 200.00,
    "daily_withdrawal_remaining": 800.00,
    "as_of": "2024-06-20T14:30:00Z"
  }
}
```

### GET /api/v1/accounts/{account_id}/statements — Mini Statement

**Response:**

```json
{
  "success": true,
  "data": {
    "transactions": [
      {
        "date": "2024-06-20T14:30:00Z",
        "type": "WITHDRAWAL",
        "amount": -200.00,
        "balance": 5232.10,
        "description": "ATM Withdrawal - ATM_NYC_001"
      },
      {
        "date": "2024-06-19T09:00:00Z",
        "type": "DEPOSIT",
        "amount": 3000.00,
        "balance": 5432.10,
        "description": "Direct Deposit - Employer"
      }
    ]
  }
}
```

---

## 5. ATM Management APIs

### POST /api/v1/atm/{atm_id}/heartbeat — ATM Heartbeat

**Request:**

```json
{
  "atm_id": "ATM_NYC_001",
  "status": "ONLINE",
  "cash_level": 44800.00,
  "cassettes": [
    { "denomination": 20, "count": 1240 },
    { "denomination": 50, "count": 400 },
    { "denomination": 100, "count": 200 }
  ],
  "paper_level_pct": 75,
  "last_error": null
}
```

---

## 6. Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | INSUFFICIENT_FUNDS | Balance too low |
| 400 | DAILY_LIMIT_EXCEEDED | Daily withdrawal limit reached |
| 400 | ATM_OUT_OF_CASH | ATM has insufficient cash |
| 401 | INVALID_PIN | Wrong PIN entered |
| 401 | CARD_BLOCKED | Card blocked after 3 failed PIN attempts |
| 403 | ACCOUNT_FROZEN | Account has been frozen |
| 409 | DUPLICATE_TRANSACTION | Idempotency key already processed |
| 503 | BANK_UNAVAILABLE | Core banking system unreachable |

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
