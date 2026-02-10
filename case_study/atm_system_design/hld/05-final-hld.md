# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────┐
  │                    ATM Terminal                               │
  │                                                               │
  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐   │
  │  │ Card      │ │ PIN Pad   │ │ Cash      │ │ Receipt   │   │
  │  │ Reader    │ │ (+HSM)    │ │ Dispenser │ │ Printer   │   │
  │  └───────────┘ └───────────┘ └───────────┘ └───────────┘   │
  │                                                               │
  │  ┌──────────────────────────────────────────────────────┐    │
  │  │  ATM Controller Software                              │    │
  │  │  • Transaction orchestration                         │    │
  │  │  • Offline mode (local SQLite + card cache)          │    │
  │  │  • Store-and-forward queue                           │    │
  │  │  • Hardware monitoring                               │    │
  │  └──────────────────────────────────────────────────────┘    │
  └─────────────────────────┬───────────────────────────────────┘
                            │ TLS 1.3 + mTLS + VPN
                            ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │                        BANK NETWORK                                   │
  │                                                                       │
  │  ┌──────────────────────────────────────────────────────┐            │
  │  │              Load Balancer (Active-Active)            │            │
  │  │              DNS-based failover across DCs             │            │
  │  └──────────────────────┬───────────────────────────────┘            │
  │                          │                                            │
  │        ┌─────────────────┼─────────────────┐                         │
  │        ▼                 ▼                 ▼                         │
  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐                │
  │  │ Gateway      │ │ Gateway      │ │ Gateway      │                │
  │  │ (DC-East)    │ │ (DC-West)    │ │ (DC-Central) │                │
  │  │              │ │              │ │              │                │
  │  │ • Auth       │ │              │ │              │                │
  │  │ • Rate limit │ │              │ │              │                │
  │  │ • Routing    │ │              │ │              │                │
  │  └──────┬───────┘ └──────┬───────┘ └──────┬───────┘                │
  │         │                │                │                         │
  │         └────────────────┼────────────────┘                         │
  │                          │                                           │
  │              ┌───────────┼───────────┐                              │
  │              ▼           ▼           ▼                              │
  │     ┌──────────────┐ ┌──────────────┐ ┌──────────────┐            │
  │     │ Transaction  │ │ Fraud        │ │ Auth         │            │
  │     │ Service      │ │ Detection    │ │ Service      │            │
  │     │              │ │ Service      │ │              │            │
  │     │ • Two-phase  │ │              │ │ • PIN verify │            │
  │     │   withdrawal │ │ • Rules      │ │   (HSM)     │            │
  │     │ • Hold/debit │ │ • ML model   │ │ • Card check│            │
  │     │ • Compensate │ │ • Velocity   │ │ • Session   │            │
  │     │ • Idempotency│ │ • Geo-anomaly│ │              │            │
  │     └──────┬───────┘ └──────────────┘ └──────────────┘            │
  │            │                                                        │
  │     ┌──────┴──────────────────────────────────────────┐            │
  │     ▼                                                  ▼            │
  │  ┌──────────────────┐                    ┌──────────────────┐      │
  │  │  Redis Cluster   │                    │  PostgreSQL      │      │
  │  │                  │                    │  (Primary +      │      │
  │  │  • Idempotency   │                    │   Sync Replicas) │      │
  │  │    keys          │                    │                  │      │
  │  │  • Session cache │                    │  • accounts      │      │
  │  │  • Rate limits   │                    │  • transactions  │      │
  │  │  • Fraud rules   │                    │  • cards         │      │
  │  └──────────────────┘                    │  • audit_log     │      │
  │                                           └──────────────────┘      │
  │                                                                     │
  │  ┌──────────────────────────────────────────────────────┐          │
  │  │  Audit & Reconciliation                                │          │
  │  │                                                        │          │
  │  │  • Append-only audit log (immutable)                  │          │
  │  │  • Daily reconciliation batch job                     │          │
  │  │  • Settlement engine (interbank)                      │          │
  │  │  • S3 archival (7-year retention)                     │          │
  │  └──────────────────────────────────────────────────────┘          │
  │                                                                     │
  │  ┌──────────────────────────────────────────────────────┐          │
  │  │  Interbank Network (for partner bank cards)            │          │
  │  │                                                        │          │
  │  │  Gateway → Interbank Switch (e.g., VISA/Mastercard)   │          │
  │  │         → Partner Bank → Authorization → Response      │          │
  │  └──────────────────────────────────────────────────────┘          │
  │                                                                     │
  └──────────────────────────────────────────────────────────────────────┘
```

---

## 2. Request Flow: Cash Withdrawal (Optimized)

```
┌────────┐  ┌─────────┐  ┌────────┐  ┌───────┐  ┌───────┐  ┌──────┐  ┌────┐
│  ATM   │  │ Gateway │  │  Auth  │  │ Fraud │  │ Txn   │  │Redis │  │ DB │
└───┬────┘  └───┬─────┘  └───┬────┘  └───┬───┘  │ Svc   │  └──┬───┘  └─┬──┘
    │           │            │           │      └───┬───┘     │        │
    │ 1. Card + PIN (encrypted)          │          │         │        │
    │──────────►│            │           │          │         │        │
    │           │──────────►│           │          │         │        │
    │           │           │ HSM verify│          │         │        │ 300ms
    │           │◄──────────│ PIN OK    │          │         │        │
    │           │           │           │          │         │        │
    │ 2. Withdraw $200 (idempotency_key)│          │         │        │
    │──────────►│           │           │          │         │        │
    │           │ Check idempotency key  │          │         │        │
    │           │────────────────────────────────────────────►│        │ 1ms
    │           │◄────────────────────────────────────────────│ NEW    │
    │           │           │           │          │         │        │
    │           │ Fraud check            │          │         │        │
    │           │──────────────────────►│          │         │        │ 50ms
    │           │◄──────────────────────│ APPROVE  │         │        │
    │           │           │           │          │         │        │
    │           │ Phase 1: Authorize     │          │         │        │
    │           │──────────────────────────────────►│         │        │
    │           │           │           │          │────────────────►│
    │           │           │           │          │ SELECT FOR     │
    │           │           │           │          │ UPDATE +       │
    │           │           │           │          │ place hold     │ 50ms
    │           │           │           │          │◄───────────────│
    │           │◄──────────────────────────────────│ AUTHORIZED    │
    │◄──────────│ Dispense instruction   │          │         │        │
    │           │           │           │          │         │        │
    │ 3. ATM dispenses cash (mechanical) │          │         │        │ 8s
    │           │           │           │          │         │        │
    │ 4. Confirm dispensed   │           │          │         │        │
    │──────────►│           │           │          │         │        │
    │           │ Phase 2: Complete      │          │         │        │
    │           │──────────────────────────────────►│         │        │
    │           │           │           │          │────────────────►│
    │           │           │           │          │ Debit balance  │
    │           │           │           │          │ + audit log    │ 30ms
    │           │           │           │          │◄───────────────│
    │◄──────────│ Receipt    │           │          │         │        │
    │           │           │           │          │         │        │

    Total user-perceived: ~2s (auth) + 8s (dispense) = ~10s
    Financial approval: ~500ms
```

---

## 3. Final Performance Metrics

| Metric | V1 (Naive) | Final (Optimized) | Improvement |
|--------|-----------|-------------------|-------------|
| Dispenser failure → $ loss | Customer loses money | Auto-reversed | Critical fix |
| Double-spend possible | Yes (race condition) | No (serializable + hold) | Critical fix |
| Retry safety | Double-deduction | Idempotent (safe retries) | Critical fix |
| Network failure | ATM unusable | Offline mode ($200 limit) | New capability |
| PIN security | Plaintext in transit | HSM encrypted end-to-end | Critical fix |
| Fraud detection | None | Real-time ML + rules | New capability |
| Transaction audit | None | Immutable 7-year log | Compliance |
| Availability | Single gateway (99%) | Multi-DC (99.99%) | 100x fewer outages |
| Authorization latency | 1-3s | 500ms | 2-6x |

---

## 4. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **ATM Software** | C/C++ embedded | Real-time hardware control, HSM integration |
| **Gateway** | Java / Go | High reliability, proven in financial systems |
| **Database** | PostgreSQL (synchronous replication) | ACID, strong consistency, mature |
| **Cache / Idempotency** | Redis Cluster | Sub-ms lookups, TTL for idempotency keys |
| **PIN Security** | Thales / Atalla HSM | Hardware-grade encryption, PCI compliant |
| **Fraud Detection** | Custom rules + TensorFlow | Real-time scoring, adaptable models |
| **Audit Log** | Append-only PostgreSQL + S3 | Immutable, long-term archival |
| **Communication** | TLS 1.3 + mTLS + VPN | End-to-end encryption, mutual authentication |
| **Monitoring** | Prometheus + Grafana + PagerDuty | 24/7 monitoring for financial SLA |

---

## 5. Key Design Decisions Summary

| # | Decision | Choice | Why |
|---|----------|--------|-----|
| 1 | Transaction model | Two-phase (hold → dispense → complete/reverse) | Never lose customer money |
| 2 | Concurrency | SELECT FOR UPDATE + optimistic version | Prevent double-spend race condition |
| 3 | Idempotency | Client-generated key + Redis dedup | Safe retries, no duplicates |
| 4 | Offline mode | Store-and-forward with conservative limits | Service continuity, limited risk |
| 5 | PIN processing | HSM-to-HSM encryption, never plaintext | PCI-DSS compliance, security |
| 6 | Fraud detection | Inline real-time (< 100ms) | Block fraud before authorization |
| 7 | High availability | Active-active multi-DC, sync replication | 99.99% uptime for financial system |
| 8 | Audit trail | Immutable append-only log, 7-year retention | Regulatory compliance |

---

## 6. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Action |
|--------|----------------|--------|
| Transaction failure rate | > 1% | Investigate, check DB health |
| ATM offline count | > 1% of fleet | Check network, dispatch maintenance |
| Fraud alert rate | > 0.5% | Review fraud rules, check for attack |
| Authorization latency P99 | > 3s | Scale gateway, check DB |
| Hold timeout rate | > 0.1% | Check ATM connectivity, dispenser health |
| Cash level critical | < $5,000 | Dispatch replenishment |
| Failed PIN attempts spike | > 2x normal | Potential card skimming attack |

### Disaster Recovery

| Strategy | RPO | RTO | Implementation |
|----------|-----|-----|----------------|
| Multi-DC active-active | 0 | < 30s | Synchronous replication, DNS failover |
| Database backup | < 1 min | < 5 min | Point-in-time recovery |
| Audit log backup | < 1 hour | Immediate (S3) | Continuous archival to S3 |
| ATM offline mode | N/A | Immediate | Local decision engine kicks in |

---

**Back to** → [🏧 README](../README.md)
