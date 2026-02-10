# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Open Account | Create checking, savings, or other account types |
| FR-02 | Close Account | Close account (must have zero balance) |
| FR-03 | Deposit | Add funds to an account |
| FR-04 | Withdraw | Remove funds from an account (if sufficient balance) |
| FR-05 | Transfer | Transfer funds between two accounts atomically |
| FR-06 | Balance Inquiry | Get current account balance |
| FR-07 | Transaction History | View paginated transaction history with filters |
| FR-08 | Account Statement | Generate monthly/periodic statement |
| FR-09 | Hold/Freeze | Place/release holds on account funds |
| FR-10 | Interest Calculation | Compute and apply interest for savings accounts |
| FR-11 | Overdraft Protection | Optional overdraft with configurable limits |
| FR-12 | Multi-Currency | Support multiple currencies with conversion |

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.999% (5.3 min downtime/year) | Financial system; unavailability = regulatory risk |
| **Consistency** | Strong (ACID, Serializable) | Money must NEVER be created or lost |
| **Latency** | P99 < 500ms for transfers | Users expect quick transactions |
| **Throughput** | 10,000 TPS peak | Payroll days, end of month |
| **Durability** | Zero data loss (RPO=0) | Not a single transaction can be lost |
| **Auditability** | Complete trail for 7+ years | Regulatory compliance (SOX, PCI) |
| **Idempotency** | Exactly-once semantics | Retries must not create duplicates |
| **Scalability** | Horizontal to 200M+ accounts | Must handle growth without downtime |
| **Security** | Encryption at rest + transit | Protect financial data |

### The Fundamental Invariant

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                  │
│   ∑ all_credits = ∑ all_debits   (ALWAYS, at every moment)      │
│                                                                  │
│   This is the GOLDEN RULE of banking systems.                    │
│   Double-entry bookkeeping ensures this invariant.               │
│   Any violation = bug that must halt the system.                 │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Scale Estimation

### Transaction Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Total accounts | 200 million | Mix of checking/savings |
| Transactions/day | 500 million | Deposits + withdrawals + transfers |
| Transactions/sec (avg) | ~5,800 | 500M / 86,400 |
| Transactions/sec (peak) | ~10,000 | Payroll days |
| Avg transaction size | ~200 bytes | Metadata |
| Avg balance check/day | 1 billion | 5 per active account |

### Storage Estimation

| Data Type | Size Per Record | Daily Growth | 7-Year Total |
|-----------|----------------|-------------|-------------|
| Accounts | ~500 bytes | Negligible | ~100 GB |
| Transactions | ~200 bytes | 100 GB | ~256 TB |
| Ledger entries (double-entry) | ~300 bytes | 300 GB | ~767 TB |
| Audit events | ~500 bytes | 250 GB | ~640 TB |
| **Total** | | ~650 GB/day | **~1.7 PB** |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
    │              │ 1     N │              │ 1     N │              │
    │   Customer   │────────►│   Account    │────────►│ Transaction  │
    │              │ owns    │              │ has     │              │
    └──────────────┘         └──────┬───────┘         └──────────────┘
                                    │
                                    │ 1
                                    │     ┌──────────────┐
                                    │  N  │              │
                                    ├────►│ LedgerEntry  │
                                    │     │ (double-entry)│
                                    │     └──────────────┘
                                    │
                                    │ 1
                                    │     ┌──────────────┐
                                    │  N  │              │
                                    └────►│  AuditEvent  │
                                          │              │
                                          └──────────────┘
```

### Entity: Account

| Field | Type | Description |
|-------|------|-------------|
| account_id | UUID (PK) | Unique account identifier |
| customer_id | UUID (FK) | Account owner |
| account_type | ENUM | 'CHECKING', 'SAVINGS', 'LOAN' |
| account_number | VARCHAR(20) | Display account number |
| currency | VARCHAR(3) | ISO 4217 currency code |
| balance | DECIMAL(18,2) | Current balance |
| available_balance | DECIMAL(18,2) | Balance minus holds |
| hold_amount | DECIMAL(18,2) | Funds on hold |
| overdraft_limit | DECIMAL(18,2) | Allowed overdraft (0 = none) |
| status | ENUM | 'ACTIVE', 'FROZEN', 'CLOSED', 'DORMANT' |
| interest_rate | DECIMAL(6,4) | Annual interest rate (savings) |
| version | BIGINT | Optimistic concurrency control |
| opened_at | TIMESTAMP | Account creation time |
| closed_at | TIMESTAMP | Account closure time (nullable) |

```json
{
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
  "interest_rate": 0.0000,
  "version": 47,
  "opened_at": "2020-03-15T10:00:00Z"
}
```

### Entity: Transaction

| Field | Type | Description |
|-------|------|-------------|
| transaction_id | UUID (PK) | Unique transaction ID |
| idempotency_key | VARCHAR(100) | Client dedup key |
| transaction_type | ENUM | 'DEPOSIT', 'WITHDRAWAL', 'TRANSFER_IN', 'TRANSFER_OUT' |
| account_id | UUID (FK) | Affected account |
| amount | DECIMAL(18,2) | Transaction amount (always positive) |
| balance_before | DECIMAL(18,2) | Balance before this transaction |
| balance_after | DECIMAL(18,2) | Balance after this transaction |
| currency | VARCHAR(3) | Transaction currency |
| reference_id | UUID | For transfers: links debit and credit |
| description | VARCHAR(500) | Human-readable description |
| status | ENUM | 'PENDING', 'COMPLETED', 'FAILED', 'REVERSED' |
| created_at | TIMESTAMP | Transaction time |

```json
{
  "transaction_id": "txn_m1n2o3",
  "idempotency_key": "client_20240620_143000_001",
  "transaction_type": "TRANSFER_OUT",
  "account_id": "acc_a1b2c3d4",
  "amount": 100.00,
  "balance_before": 5432.10,
  "balance_after": 5332.10,
  "currency": "USD",
  "reference_id": "ref_transfer_p4q5r6",
  "description": "Transfer to Savings Account",
  "status": "COMPLETED",
  "created_at": "2024-06-20T14:30:00Z"
}
```

### Entity: LedgerEntry (Double-Entry Bookkeeping)

| Field | Type | Description |
|-------|------|-------------|
| entry_id | UUID (PK) | Unique entry ID |
| transaction_id | UUID (FK) | Parent transaction |
| account_id | UUID (FK) | Account affected |
| entry_type | ENUM | 'DEBIT', 'CREDIT' |
| amount | DECIMAL(18,2) | Entry amount (always positive) |
| created_at | TIMESTAMP | Entry time |

```json
{
  "entry_id": "led_001",
  "transaction_id": "txn_m1n2o3",
  "account_id": "acc_a1b2c3d4",
  "entry_type": "DEBIT",
  "amount": 100.00,
  "created_at": "2024-06-20T14:30:00Z"
}
```

> For every transfer: one DEBIT entry + one CREDIT entry. Sum of all debits = sum of all credits.

### Entity: AuditEvent

| Field | Type | Description |
|-------|------|-------------|
| event_id | UUID (PK) | Unique event ID |
| entity_type | VARCHAR(50) | 'ACCOUNT', 'TRANSACTION' |
| entity_id | UUID | ID of affected entity |
| event_type | VARCHAR(100) | 'ACCOUNT_OPENED', 'BALANCE_UPDATED', etc. |
| actor | VARCHAR(100) | Who triggered the event |
| old_state | JSONB | State before change |
| new_state | JSONB | State after change |
| metadata | JSONB | Additional context |
| created_at | TIMESTAMP | Event time |

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| Customer → Account | One-to-Many | Customer owns multiple accounts |
| Account → Transaction | One-to-Many | Account has many transactions |
| Transaction → LedgerEntry | One-to-Many | Each transaction has 1+ ledger entries |
| Account → AuditEvent | One-to-Many | Every change is audited |
| Transfer links two Transactions | via reference_id | Debit + credit share reference |

---

**Next** → [🔄 API Design](02-api-design.md)
