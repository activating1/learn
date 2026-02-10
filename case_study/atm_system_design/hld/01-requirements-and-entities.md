# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Cash Withdrawal | User can withdraw cash from their account |
| FR-02 | Balance Inquiry | User can check their current account balance |
| FR-03 | Cash Deposit | User can deposit cash into their account |
| FR-04 | Fund Transfer | User can transfer money between own accounts |
| FR-05 | PIN Authentication | User authenticates via card + PIN |
| FR-06 | Receipt Printing | Print transaction receipt |
| FR-07 | Transaction History | View recent transaction mini-statement |
| FR-08 | Multi-Bank Support | Support cards from partner banks via interbank network |
| FR-09 | Offline Mode | Limited operations during network partition |
| FR-10 | Cash Level Monitoring | Track cash levels in ATM for replenishment |
| FR-11 | Fraud Detection | Detect suspicious withdrawal patterns |
| FR-12 | Daily Limits | Enforce daily withdrawal limits per card |

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.99% (52 min downtime/year) | ATMs must be available 24/7; downtime = customer frustration |
| **Consistency** | Strong (ACID for transactions) | No double spending, no phantom money; every cent must balance |
| **Latency - Approval** | < 3 seconds | Users waiting at the machine; slow = perceived as broken |
| **Throughput** | 2,000 TPS peak | Morning/lunch rush across 100K ATMs |
| **Security** | PCI-DSS compliant | PIN encryption, tamper detection, audit trail |
| **Fault Tolerance** | Graceful degradation | Network failure shouldn't brick the ATM |
| **Idempotency** | Exactly-once processing | Retry of failed transaction must not double-charge |
| **Auditability** | 100% transaction logging | Regulatory requirement, dispute resolution |
| **Data Retention** | 7 years transaction history | Financial regulatory compliance |

### Consistency Model

```
    ATM Transactions: STRONG CONSISTENCY (CP)

    Why? Money is involved:
    - Balance check → withdrawal must be atomic
    - Double-spend must be impossible
    - Every transaction must be fully committed or fully rolled back

    Trade-off: Accept brief unavailability during network partitions
    Mitigation: Offline mode with conservative limits
```

---

## 3. Scale Estimation

### Transaction Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Total ATMs | 100,000 | Nationwide |
| Transactions/day | 50 million | ~500/ATM |
| Transactions/sec (avg) | ~580 | 50M / 86,400 |
| Transactions/sec (peak) | ~2,000 | 3.5x average |
| Withdrawal ratio | 60% | Most common operation |
| Balance inquiry ratio | 25% | Second most common |
| Deposit ratio | 10% | |
| Transfer ratio | 5% | |

### Storage Estimation

| Data Type | Size Per Record | Daily Growth | 7-Year Total |
|-----------|----------------|-------------|-------------|
| Transaction log | ~500 bytes | 25 GB | ~64 TB |
| Account data | ~200 bytes | Negligible | ~40 GB |
| Audit log | ~1 KB | 50 GB | ~128 TB |
| ATM status/cash levels | ~100 bytes | 1 GB | ~2.5 TB |
| **Total** | | ~76 GB/day | **~195 TB** |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
    │              │ 1     1 │              │ 1     N │              │
    │     Card     │────────►│   Account    │────────►│ Transaction  │
    │              │ linked  │              │ has     │              │
    └──────┬───────┘         └──────┬───────┘         └──────────────┘
           │                        │
           │ N                      │ 1
           │  1  ┌──────────────┐   │  1  ┌──────────────┐
           └────►│  Customer    │   └────►│     Bank     │
                 │              │         │              │
                 └──────────────┘         └──────────────┘

    ┌──────────────┐         ┌──────────────┐
    │              │ 1     N │              │
    │     ATM      │────────►│  Cash        │
    │  Terminal    │ tracks  │  Cassette    │
    └──────────────┘         └──────────────┘
```

### Entity: Account

| Field | Type | Description |
|-------|------|-------------|
| account_id | UUID (PK) | Unique account identifier |
| bank_id | VARCHAR(20) | Bank routing number |
| account_number | VARCHAR(20) | Account number at bank |
| account_type | ENUM | 'CHECKING', 'SAVINGS' |
| balance | DECIMAL(15,2) | Current balance (cents precision) |
| daily_withdrawal_limit | DECIMAL(10,2) | Max daily withdrawal |
| daily_withdrawn_amount | DECIMAL(10,2) | Amount withdrawn today |
| status | ENUM | 'ACTIVE', 'FROZEN', 'CLOSED' |
| version | BIGINT | Optimistic concurrency version |
| updated_at | TIMESTAMP | Last modification time |

```json
{
  "account_id": "acc_a1b2c3d4",
  "bank_id": "021000021",
  "account_number": "1234567890",
  "account_type": "CHECKING",
  "balance": 5432.10,
  "daily_withdrawal_limit": 1000.00,
  "daily_withdrawn_amount": 200.00,
  "status": "ACTIVE",
  "version": 47
}
```

### Entity: Transaction

| Field | Type | Description |
|-------|------|-------------|
| transaction_id | UUID (PK) | Unique transaction ID |
| idempotency_key | VARCHAR(100) | Client-generated dedup key |
| account_id | UUID (FK) | Source account |
| atm_id | VARCHAR(20) | ATM terminal ID |
| transaction_type | ENUM | 'WITHDRAWAL', 'DEPOSIT', 'BALANCE_INQUIRY', 'TRANSFER' |
| amount | DECIMAL(15,2) | Transaction amount |
| balance_before | DECIMAL(15,2) | Balance before transaction |
| balance_after | DECIMAL(15,2) | Balance after transaction |
| status | ENUM | 'PENDING', 'APPROVED', 'COMPLETED', 'FAILED', 'REVERSED' |
| failure_reason | VARCHAR(200) | Reason for failure (if any) |
| created_at | TIMESTAMP | Transaction initiation time |
| completed_at | TIMESTAMP | Transaction completion time |

```json
{
  "transaction_id": "txn_x1y2z3",
  "idempotency_key": "atm_001_20240620_143000_001",
  "account_id": "acc_a1b2c3d4",
  "atm_id": "ATM_NYC_001",
  "transaction_type": "WITHDRAWAL",
  "amount": 200.00,
  "balance_before": 5432.10,
  "balance_after": 5232.10,
  "status": "COMPLETED",
  "created_at": "2024-06-20T14:30:00Z",
  "completed_at": "2024-06-20T14:30:08Z"
}
```

### Entity: ATMTerminal

| Field | Type | Description |
|-------|------|-------------|
| atm_id | VARCHAR(20) (PK) | ATM terminal ID |
| location | VARCHAR(500) | Physical address |
| bank_id | VARCHAR(20) | Owning bank |
| status | ENUM | 'ONLINE', 'OFFLINE', 'MAINTENANCE', 'OUT_OF_CASH' |
| cash_level | DECIMAL(15,2) | Total cash available |
| last_replenished_at | TIMESTAMP | Last cash refill |
| last_heartbeat_at | TIMESTAMP | Last status ping |

```json
{
  "atm_id": "ATM_NYC_001",
  "location": "123 Main St, New York, NY 10001",
  "bank_id": "021000021",
  "status": "ONLINE",
  "cash_level": 45000.00,
  "last_replenished_at": "2024-06-20T06:00:00Z",
  "last_heartbeat_at": "2024-06-20T16:45:00Z"
}
```

### Entity: Card

| Field | Type | Description |
|-------|------|-------------|
| card_number_hash | VARCHAR(64) (PK) | SHA-256 hash of card number |
| account_id | UUID (FK) | Linked account |
| card_type | ENUM | 'DEBIT', 'ATM_ONLY' |
| pin_hash | VARCHAR(64) | HSM-encrypted PIN hash |
| expiry_date | DATE | Card expiration |
| status | ENUM | 'ACTIVE', 'BLOCKED', 'EXPIRED' |
| failed_pin_attempts | INT | Consecutive failed PIN entries |

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| Customer → Card | One-to-Many | Customer may have multiple cards |
| Card → Account | Many-to-One | Multiple cards can link to one account |
| Account → Transaction | One-to-Many | An account has many transactions |
| Account → Bank | Many-to-One | Accounts belong to banks |
| ATM → Transaction | One-to-Many | An ATM processes many transactions |
| ATM → CashCassette | One-to-Many | ATM has denomination-specific cassettes |

---

**Next** → [🔄 API Design](02-api-design.md)
