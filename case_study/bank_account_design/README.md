# 🏦 Bank Account Service - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable bank account management service. The system handles account lifecycle (open/close), deposits, withdrawals, fund transfers, and transaction history with ACID guarantees, audit logging, and clean OOP design principles.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Total accounts | 200 million | Across all account types |
| Active accounts | 100 million | Monthly active |
| Transactions/day | 500 million | Deposits, withdrawals, transfers |
| Transfers/day | 100 million | Account-to-account |
| Peak TPS | 10,000 | End of month, payroll days |
| Avg transaction value | $500 | Mix of small and large |
| Daily settlement volume | $250 billion | 500M × $500 |
| Uptime requirement | 99.999% (5 nines) | Financial critical system |

## Document Structure

```
bank_account_design/
├── README.md                           # This file
└── hld/
    ├── 01-requirements-and-entities.md # Functional & Non-Functional Requirements
    ├── 02-api-design.md                # RESTful API Specifications
    ├── 03-basic-hld.md                 # Naive V1 Architecture
    ├── 04-deep-dives.md                # All Deep Dives
    └── 05-final-hld.md                 # Complete Optimized Architecture
```

## Reading Order

1. **Start Here** → [Requirements & Entities](hld/01-requirements-and-entities.md)
2. **APIs** → [API Design](hld/02-api-design.md)
3. **Naive Design** → [Basic HLD V1](hld/03-basic-hld.md)
4. **Deep Dives** → [All Optimizations](hld/04-deep-dives.md)
   - ACID Transactions & Transfer Atomicity
   - Deadlock Prevention (Lock Ordering)
   - Double-Entry Bookkeeping
   - Idempotency & Exactly-Once Processing
   - Database Sharding for Accounts
   - Event Sourcing & Audit Trail
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Transaction Model | ACID with serializable isolation | Money must never be created/lost |
| Transfer Strategy | Lock ordering by account_id | Prevents deadlocks in concurrent transfers |
| Bookkeeping | Double-entry | Every debit has matching credit; self-auditing |
| Idempotency | Client-generated idempotency key | Safe retries, no duplicates |
| Sharding | Account-based consistent hashing | Co-locates account data, handles cross-shard via saga |
| Audit | Event sourcing + immutable log | Full history, compliance, reconstruction |

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| Balance Inquiry | < 50ms | 20ms |
| Deposit | < 200ms | 100ms |
| Withdrawal | < 200ms | 100ms |
| Transfer (same bank) | < 500ms | 300ms |
| Transaction History | < 300ms | 150ms |
| Account Open | < 1s | 500ms |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
