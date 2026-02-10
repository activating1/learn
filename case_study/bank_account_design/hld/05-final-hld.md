# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────┐
  │   API Clients             │
  │   (Web, Mobile, ATM,     │
  │    Partner APIs)          │
  └────────────┬──────────────┘
               │
               ▼
  ┌──────────────────────────┐
  │      API Gateway          │
  │   • Rate limiting         │
  │   • Authentication        │
  │   • Request routing       │
  └────────────┬──────────────┘
               │
        ┌──────┼──────┐
        ▼      ▼      ▼
  ┌──────────┐ ┌──────────┐ ┌──────────┐
  │ Account  │ │ Transfer │ │ Inquiry  │
  │ Service  │ │ Service  │ │ Service  │
  │          │ │          │ │          │
  │ • Open   │ │ • Same-  │ │ • Balance│
  │ • Close  │ │   shard  │ │ • History│
  │ • Deposit│ │   transfer│ │ • State- │
  │ • Withdraw│ │ • Cross- │ │   ment  │
  │          │ │   shard  │ │          │
  │          │ │   (SAGA) │ │          │
  └────┬─────┘ └────┬─────┘ └────┬─────┘
       │            │            │
       │     ┌──────┴──────┐     │
       │     │             │     │
       ▼     ▼             ▼     ▼
  ┌──────────────┐    ┌──────────────┐
  │  Redis       │    │  Shard Router │
  │  Cluster     │    │              │
  │              │    │  Consistent  │
  │  • Idempotency│   │  hashing on  │
  │    keys      │    │  account_id  │
  │  • Balance   │    │              │
  │    cache     │    └──────┬───────┘
  │  • Rate limits│          │
  └──────────────┘           │
                    ┌────────┼────────┬────────┐
                    ▼        ▼        ▼        ▼
              ┌──────────┐ ┌──────────┐     ┌──────────┐
              │ Shard 0  │ │ Shard 1  │ ... │ Shard 63 │
              │          │ │          │     │          │
              │ Primary  │ │ Primary  │     │ Primary  │
              │+2 Sync   │ │+2 Sync   │     │+2 Sync   │
              │ Replicas │ │ Replicas │     │ Replicas │
              │          │ │          │     │          │
              │ Tables:  │ │          │     │          │
              │ accounts │ │          │     │          │
              │ txns     │ │          │     │          │
              │ ledger   │ │          │     │          │
              │ events   │ │          │     │          │
              │ idempotency│          │     │          │
              └──────────┘ └──────────┘     └──────────┘

  ┌──────────────────────────────────────────────────────────────────────┐
  │                        Kafka Event Bus                                │
  │                                                                       │
  │  Topics:                                                              │
  │  • account.events     (all state changes for event sourcing)         │
  │  • transfer.saga      (cross-shard transfer coordination)            │
  │  • audit.events       (compliance audit trail)                       │
  │  • notification.events (customer notifications)                      │
  └──────────────┬──────────────────────┬─────────────────────────────────┘
                 │                      │
                 ▼                      ▼
  ┌──────────────────────┐   ┌──────────────────────┐
  │  Event Store          │   │  Audit Service        │
  │  (S3 + Athena)        │   │                      │
  │                      │   │  • Immutable log      │
  │  • All events archived│   │  • 7-year retention   │
  │  • State reconstruction│  │  • Compliance reports │
  │  • ML / Analytics     │   │  • Dispute resolution │
  └──────────────────────┘   └──────────────────────┘

  ┌──────────────────────────────────────────────────────────────────────┐
  │                    Batch Processing                                    │
  │                                                                       │
  │  • Daily integrity check (∑debits = ∑credits)                        │
  │  • Monthly interest calculation                                      │
  │  • Statement generation                                              │
  │  • Balance snapshot generation                                       │
  └──────────────────────────────────────────────────────────────────────┘
```

---

## 2. Request Flow: Fund Transfer (Same Shard)

```
┌────────┐  ┌─────────┐  ┌────────┐  ┌───────┐  ┌────┐
│ Client │  │ API GW  │  │Transfer│  │ Redis │  │ DB │
│        │  │         │  │  Svc   │  │       │  │    │
└───┬────┘  └───┬─────┘  └───┬────┘  └───┬───┘  └─┬──┘
    │           │            │           │        │
    │ Transfer  │            │           │        │
    │ $100 A→B  │            │           │        │
    │──────────►│            │           │        │
    │           │───────────►│           │        │
    │           │            │ Check idempotency  │
    │           │            │──────────►│        │ 1ms
    │           │            │◄──────────│ NEW    │
    │           │            │           │        │
    │           │            │ BEGIN SERIALIZABLE  │
    │           │            │───────────────────►│
    │           │            │ LOCK A, LOCK B     │
    │           │            │ (sorted order)     │
    │           │            │ Check balance      │ 20ms
    │           │            │ Debit A, Credit B  │
    │           │            │ Ledger entries     │
    │           │            │ Record txns        │
    │           │            │ Store idempotency  │
    │           │            │ COMMIT             │
    │           │            │◄───────────────────│
    │           │            │           │        │
    │           │            │ Invalidate cache   │
    │           │            │──────────►│        │
    │           │            │           │        │
    │           │            │ Publish event      │
    │           │            │──────────►(Kafka)  │
    │           │            │           │        │
    │◄──────────│◄───────────│ 200 OK    │        │
    │           │            │           │        │

    Total latency: ~100ms
```

---

## 3. Request Flow: Cross-Shard Transfer (SAGA)

```
┌────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│ Client │  │ Transfer │  │ Shard A  │  │ Shard B  │
│        │  │ Coord.   │  │ (source) │  │ (dest)   │
└───┬────┘  └───┬──────┘  └───┬──────┘  └───┬──────┘
    │           │              │              │
    │ Transfer  │              │              │
    │──────────►│              │              │
    │           │              │              │
    │           │ 1. HOLD $100 │              │
    │           │─────────────►│              │
    │           │◄─────────────│ HELD         │
    │           │              │              │
    │           │ 2. CREDIT $100              │
    │           │────────────────────────────►│
    │           │◄────────────────────────────│ CREDITED
    │           │              │              │
    │           │ 3. CONFIRM   │              │
    │           │─────────────►│              │
    │           │◄─────────────│ COMPLETED    │
    │           │              │              │
    │◄──────────│ 200 OK       │              │
    │           │              │              │

    If step 2 fails:
    │           │ COMPENSATE: Release hold    │
    │           │─────────────►│              │
    │           │◄─────────────│ RELEASED     │
    │◄──────────│ 400 FAILED   │              │

    Total latency: ~300ms (3 DB roundtrips)
```

---

## 4. Final Performance Metrics

| Metric | V1 (Naive) | Final (Optimized) | Improvement |
|--------|-----------|-------------------|-------------|
| Transfer atomicity | Money can vanish | All-or-nothing | Critical fix |
| Deadlock possible | Yes | No (lock ordering) | Critical fix |
| Race condition | Double-spend | SERIALIZABLE prevents | Critical fix |
| Retry safety | Double deduction | Idempotent | Critical fix |
| Max TPS | ~5K (single DB) | 10K+ (64 shards) | 2x+ |
| Balance query latency | 20ms (DB) | 2ms (Redis cache) | 10x |
| Transfer latency (same shard) | 100ms | 100ms | Same |
| Transfer latency (cross-shard) | N/A | 300ms (SAGA) | New capability |
| Integrity verification | Not possible | Double-entry daily check | New capability |
| Audit trail | None | Complete event sourcing | Compliance |

---

## 5. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **API Gateway** | Kong / Envoy | Rate limiting, auth, routing |
| **Account Service** | Java / Go | Strong typing, proven in finance |
| **Transfer Coordinator** | Java (SAGA orchestrator) | Reliable cross-shard coordination |
| **Database** | PostgreSQL (sharded, sync replication) | ACID, serializable isolation, mature |
| **Cache** | Redis Cluster | Balance cache, idempotency keys |
| **Event Bus** | Apache Kafka | Event sourcing, audit trail, async |
| **Event Store** | S3 (Parquet) + Athena | Long-term event archive, compliance |
| **Batch Processing** | Apache Spark | Interest calc, integrity checks, statements |
| **Monitoring** | Prometheus + Grafana + PagerDuty | Financial SLA monitoring |

---

## 6. Key Design Decisions Summary

| # | Decision | Choice | Why |
|---|----------|--------|-----|
| 1 | Transaction model | SERIALIZABLE isolation + SELECT FOR UPDATE | Absolute consistency for money |
| 2 | Deadlock prevention | Lock ordering by sorted account_id | Deterministic, simple, proven |
| 3 | Bookkeeping | Double-entry ledger | Self-auditing, integrity verification |
| 4 | Idempotency | Client key + stored response in same txn | Retry-safe, atomic with business logic |
| 5 | Sharding | Account-based consistent hashing (64 shards) | Co-locate account data, horizontal scale |
| 6 | Cross-shard transfer | SAGA with compensation | Can't use 2PC across shards, reliable recovery |
| 7 | Audit | Event sourcing + immutable log | Full history, compliance, state reconstruction |
| 8 | Replication | Synchronous 2-replica | Zero data loss (RPO=0) for financial data |

---

## 7. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Action |
|--------|----------------|--------|
| Transaction failure rate | > 0.1% | Investigate immediately |
| Integrity check (∑D ≠ ∑C) | Any mismatch | **HALT SYSTEM** — critical bug |
| Transfer latency P99 | > 500ms | Scale services, check DB |
| Idempotency collision rate | Any unexpected | Investigate client SDK |
| SAGA compensation rate | > 1% | Check destination shard health |
| DB replication lag | > 100ms | Alert DBA, check network |
| Connection pool utilization | > 80% | Add read replicas |

### Disaster Recovery

| Strategy | RPO | RTO | Implementation |
|----------|-----|-----|----------------|
| Synchronous replication | 0 | < 30s | 2 sync replicas per shard |
| Point-in-time recovery | < 1 min | < 10 min | PostgreSQL PITR + WAL archival |
| Event replay | 0 | Variable | Reconstruct state from event log |
| Cross-region DR | < 1 min | < 5 min | Async replication to DR region |

### Compliance

| Requirement | Implementation |
|-------------|---------------|
| SOX (financial reporting) | Complete audit trail via event sourcing |
| PCI-DSS (data security) | Encryption at rest + transit, access controls |
| KYC/AML | Customer verification on account open |
| Data retention (7 years) | Events archived to S3 Glacier |
| Balance verification | Daily double-entry integrity check |

---

**Back to** → [🏦 README](../README.md)
