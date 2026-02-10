# 🏧 ATM System - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable ATM (Automated Teller Machine) system. The system handles cash withdrawals, balance inquiries, deposits, and transfers with strong consistency guarantees, security, offline capability, and fault tolerance — key requirements for financial systems.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| ATM terminals | 100,000 | Nationwide network |
| Transactions/day | 50 million | ~500 per ATM |
| Peak transactions/sec | 2,000 | Morning/lunch rush |
| Avg transaction time | 30 seconds | User interaction time |
| Concurrent active ATMs | 80,000 | 80% utilization at peak |
| Bank accounts | 200 million | Across all partner banks |
| Avg withdrawal | $200 | Cash dispensing |
| Uptime requirement | 99.99% | Financial system SLA |

## Document Structure

```
atm_system_design/
├── README.md                           # This file
└── hld/
    ├── 01-requirements-and-entities.md # Functional & Non-Functional Requirements
    ├── 02-api-design.md                # API Specifications
    ├── 03-basic-hld.md                 # Naive V1 Architecture
    ├── 04-deep-dives.md                # All Deep Dives
    └── 05-final-hld.md                 # Complete Optimized Architecture
```

## Reading Order

1. **Start Here** → [Requirements & Entities](hld/01-requirements-and-entities.md)
2. **APIs** → [API Design](hld/02-api-design.md)
3. **Naive Design** → [Basic HLD V1](hld/03-basic-hld.md)
4. **Deep Dives** → [All Optimizations](hld/04-deep-dives.md)
   - Transaction Atomicity & ACID Guarantees
   - Network Partition & Offline Mode
   - Cash Dispenser Failure Handling
   - Idempotency & Duplicate Prevention
   - Security (PIN, Encryption, Fraud Detection)
   - Reconciliation & Audit Trail
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Transaction Processing | 2PC with compensating transactions | Strong consistency for money |
| Offline Mode | Store-and-forward with limits | ATM usable during network issues |
| Cash Dispensing | Two-phase (debit first, then dispense) | Dispense failure → auto-reverse |
| Idempotency | Transaction ID + idempotency key | Retry-safe, no double deductions |
| Security | E2E encryption, HSM for PINs, fraud ML | Multi-layer defense |
| Audit | Immutable append-only log | Regulatory compliance, dispute resolution |

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| PIN Verification | < 500ms | 300ms |
| Balance Inquiry | < 1s | 600ms |
| Cash Withdrawal | < 3s (approval) | 2s |
| Cash Dispensing | < 10s (mechanical) | 8s |
| Deposit Acknowledgment | < 2s | 1.5s |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
