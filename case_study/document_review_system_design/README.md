# 📄 Document Review System (Rippling Audit) - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable document review system where Rippling's customers upload documents (tax forms, compliance certificates, identity documents, employment verification, etc.) for review by an internal audit team. Each document has a time-to-review SLA, and the system must manage reviewer workload, enforce deadlines, handle large file uploads, and provide real-time status visibility to customers.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Rippling customer companies | 20,000+ | SMBs to enterprises |
| Employees across all customers | 5 million | Average ~250 employees/company |
| Document uploads/day | 50,000 | Tax season peaks at 5-10x |
| Avg document size | 2 MB | PDFs, images, scanned docs |
| Internal audit reviewers | 200 | Across time zones, specialized teams |
| Review SLA (standard) | 48 hours | From upload to final decision |
| Review SLA (priority) | 4 hours | Compliance-critical documents |
| Documents in system (1 year) | ~18 million | 50K/day × 365 |
| Customer portal reads/day | 500,000 | Customers checking review status |
| Reviewer actions/day | 100,000 | Approve, reject, request-more-info |

## Document Structure

```
document_review_system_design/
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
   - Scalable File Upload & Storage Pipeline
   - Smart Reviewer Assignment & Workload Balancing
   - SLA Enforcement & Deadline Tracking
   - Review Workflow State Machine & Audit Trail
   - Real-Time Status & Notification System
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| File Storage | S3 + presigned URLs | Large files bypass API servers; direct client-to-S3 upload |
| Review Queue | Priority queue (Redis Sorted Set) | SLA-aware ordering; near-deadline docs surface first |
| Assignment | Weighted round-robin + skill-based routing | Balance load; route tax docs to tax specialists |
| State Machine | Explicit FSM with audit log | Every transition recorded; compliance requires full trail |
| Notifications | Event-driven (Kafka → push/email/webhook) | Async, decoupled; customers get real-time status updates |
| SLA Tracking | Scheduler + TTL-based escalation | Auto-escalate before breach; metrics for team capacity planning |

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| Document Upload (presigned URL) | < 200ms (URL generation) | 80ms |
| Upload to S3 (2 MB file) | < 5s | 3s |
| Reviewer Queue Load | < 300ms | 150ms |
| Status Check (customer) | < 200ms | 100ms |
| Review Action (approve/reject) | < 500ms | 250ms |
| Notification Delivery | < 30s | 10s |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
