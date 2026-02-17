# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Document Upload | Customers upload documents (PDF, images, scanned docs) with metadata (type, description, urgency) |
| FR-02 | Document Types | Support multiple document types: tax forms, compliance certs, identity docs, employment verification, custom |
| FR-03 | Review Queue | Internal audit team sees a prioritized queue of documents awaiting review |
| FR-04 | Reviewer Assignment | Assign documents to specific reviewers based on expertise, workload, and availability |
| FR-05 | Review Actions | Reviewers can approve, reject (with reason), or request additional information |
| FR-06 | SLA Tracking | Each document has a review deadline (SLA); system tracks time-to-review and warns before breach |
| FR-07 | Escalation | Auto-escalate documents approaching SLA deadline to senior reviewers or managers |
| FR-08 | Status Tracking | Customers can check real-time status of their submitted documents |
| FR-09 | Notifications | Notify customers on status changes (approved, rejected, info-requested); notify reviewers on new assignments |
| FR-10 | Audit Trail | Complete history of every action taken on a document (who, what, when) for compliance |
| FR-11 | Batch Upload | Customers can upload multiple documents at once (e.g., onboarding packet of 10+ docs) |
| FR-12 | Comments & Threads | Reviewers and customers can exchange comments on a document |
| FR-13 | Dashboard & Analytics | Reviewer performance metrics, SLA compliance rates, queue depth, avg review time |
| FR-14 | Document Versioning | Customer can re-upload a corrected version after rejection; previous versions preserved |

### Priority Matrix

```
                        IMPACT
                    Low         High
                ┌───────────┬───────────┐
           High │  FR-12    │  FR-01    │
                │  FR-11    │  FR-03    │
     FREQUENCY  │           │  FR-05    │
                │           │  FR-08    │
                ├───────────┼───────────┤
           Low  │  FR-13    │  FR-04    │
                │  FR-14    │  FR-06    │
                │           │  FR-07    │
                │           │  FR-09    │
                │           │  FR-10    │
                └───────────┴───────────┘
```

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Availability** | 99.99% | Document upload must always work; blocked uploads block customer onboarding |
| **Upload Latency** | < 5s for 2 MB file | Customers expect fast uploads; slow = abandonment |
| **Status Check Latency** | P99 < 200ms | Customers check status frequently; must feel instant |
| **Review Action Latency** | P99 < 500ms | Reviewers process 50+ docs/day; slow UI kills productivity |
| **SLA Compliance** | > 98% within SLA | Missed SLAs = customer churn, compliance risk, legal exposure |
| **Data Durability** | 99.999999999% (11 nines) | Documents are legal records; losing one is unacceptable |
| **Security** | SOC 2 Type II, encryption at rest + transit | Documents contain PII, tax data, SSNs |
| **Scalability** | Handle 10x upload spikes (tax season) | January-April = 5-10x normal volume |
| **Audit Compliance** | Full immutable audit trail | Regulators can request review history at any time |
| **Retention** | 7 years (configurable per doc type) | Tax documents: 7 years, ID docs: per regulation |

### CAP Theorem Trade-offs

```
    Document Upload & Storage: CP (Consistent + Partition Tolerant)
    - Document must be durably stored before confirmation
    - Metadata must be consistent (no orphaned files, no lost uploads)

    Review Queue & Status: AP (Available + Partition Tolerant)
    - Reviewer queue must always be available
    - Slightly stale queue ordering acceptable during partitions
    - Status checks must always respond (even if slightly behind)

    Audit Trail: CP
    - Every action must be durably recorded
    - Cannot lose audit events; compliance requires completeness
```

---

## 3. Scale Estimation

### Volume Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Customer companies | 20,000 | Rippling customer base |
| Employees | 5 million | ~250 avg per company |
| Document uploads/day (avg) | 50,000 | Routine HR/compliance |
| Document uploads/day (peak) | 500,000 | Tax season (Jan-Apr) |
| Avg document size | 2 MB | PDFs, scanned images |
| Reviews completed/day | 50,000 | 200 reviewers × 250 docs/day |
| Status checks/day | 500,000 | Customers polling for updates |
| Comments/day | 30,000 | ~0.6 comments per review |

### Storage Estimation

| Data Type | Daily Growth | 1-Year Total |
|-----------|-------------|-------------|
| Document files (S3) | 50K × 2 MB = 100 GB | 36.5 TB |
| Document metadata (DB) | 50K × 2 KB = 100 MB | 36.5 GB |
| Audit trail events | 200K × 500 bytes = 100 MB | 36.5 GB |
| Comments | 30K × 1 KB = 30 MB | 11 GB |
| Review queue state | ~200K active docs × 500 bytes = 100 MB | ~100 MB (active only) |
| **Total (1 year)** | | **~37 TB (dominated by files)** |

### Throughput Estimation

| Operation | QPS (avg) | QPS (peak) |
|-----------|-----------|------------|
| Document upload | 0.6 | 6 (tax season) |
| Status check (customer) | 6 | 30 |
| Review queue load | 2 | 10 |
| Review action (approve/reject) | 1.2 | 5 |
| Notification send | 3 | 15 |
| Audit trail write | 2.5 | 12 |

*Note: QPS is relatively low. The challenges here are not throughput but SLA enforcement, workflow correctness, file handling at scale, and assignment fairness.*

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────────┐
    │              │ 1     N │                  │
    │   Company    │────────►│    Document      │
    │  (customer)  │uploads  │                  │
    └──────────────┘         └──────┬───────────┘
                                    │
                          ┌─────────┼──────────┬─────────────┐
                          │ 1       │ 1        │ 1           │
                          ▼         ▼          ▼             ▼
                   ┌────────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐
                   │  Document  │ │  Review  │ │  Comment │ │  AuditEvent  │
                   │  Version   │ │Assignment│ │  Thread  │ │  (immutable) │
                   │  (files)   │ │          │ │          │ │              │
                   └────────────┘ └────┬─────┘ └──────────┘ └──────────────┘
                                       │
                                       │ N    1
                                       ▼
                                 ┌──────────────┐
                                 │   Reviewer    │
                                 │  (audit team) │
                                 └──────┬───────┘
                                        │
                                        │ belongs to
                                        ▼
                                 ┌──────────────┐
                                 │  ReviewTeam   │
                                 │  (tax, compliance,│
                                 │   identity)   │
                                 └──────────────┘
```

### Entity: Company

| Field | Type | Description |
|-------|------|-------------|
| company_id | UUID (PK) | Unique identifier |
| name | VARCHAR(300) | Company name |
| plan_tier | ENUM | 'STARTER', 'PROFESSIONAL', 'ENTERPRISE' |
| sla_tier | ENUM | 'STANDARD' (48h), 'PRIORITY' (4h) |
| primary_contact_email | VARCHAR(255) | Main contact for notifications |
| webhook_url | VARCHAR(500) | Optional webhook for status updates |
| created_at | TIMESTAMP | Account creation |

```json
{
  "company_id": "cmp_acme_001",
  "name": "Acme Corp",
  "plan_tier": "PROFESSIONAL",
  "sla_tier": "STANDARD",
  "primary_contact_email": "hr@acme.com",
  "webhook_url": "https://acme.com/webhooks/rippling",
  "created_at": "2023-01-15T10:00:00Z"
}
```

### Entity: Document

| Field | Type | Description |
|-------|------|-------------|
| document_id | UUID (PK) | Unique identifier |
| company_id | UUID (FK) | Uploading company |
| uploaded_by | UUID (FK) | User who uploaded |
| document_type | ENUM | 'TAX_FORM', 'COMPLIANCE_CERT', 'IDENTITY_DOC', 'EMPLOYMENT_VERIFICATION', 'CUSTOM' |
| title | VARCHAR(500) | Document title / description |
| status | ENUM | 'UPLOADED', 'QUEUED', 'ASSIGNED', 'IN_REVIEW', 'APPROVED', 'REJECTED', 'INFO_REQUESTED', 'CANCELLED' |
| priority | ENUM | 'LOW', 'NORMAL', 'HIGH', 'URGENT' |
| current_version | INT | Latest version number |
| assigned_reviewer_id | UUID (FK, nullable) | Currently assigned reviewer |
| sla_deadline | TIMESTAMP | When review must be completed |
| sla_breached | BOOLEAN | Whether SLA has been breached |
| submitted_at | TIMESTAMP | When document entered the queue |
| review_started_at | TIMESTAMP | When reviewer started review |
| review_completed_at | TIMESTAMP | When final decision was made |
| created_at | TIMESTAMP | Upload time |
| updated_at | TIMESTAMP | Last status change |

```json
{
  "document_id": "doc_w9_acme_001",
  "company_id": "cmp_acme_001",
  "uploaded_by": "usr_jane_hr",
  "document_type": "TAX_FORM",
  "title": "W-9 Form - John Smith (Employee #1234)",
  "status": "IN_REVIEW",
  "priority": "NORMAL",
  "current_version": 1,
  "assigned_reviewer_id": "rev_alice_001",
  "sla_deadline": "2024-06-22T16:00:00Z",
  "sla_breached": false,
  "submitted_at": "2024-06-20T16:00:00Z",
  "review_started_at": "2024-06-21T09:15:00Z",
  "review_completed_at": null,
  "created_at": "2024-06-20T16:00:00Z",
  "updated_at": "2024-06-21T09:15:00Z"
}
```

### Entity: DocumentVersion

| Field | Type | Description |
|-------|------|-------------|
| version_id | UUID (PK) | Unique identifier |
| document_id | UUID (FK) | Parent document |
| version_number | INT | 1, 2, 3... |
| file_key | VARCHAR(500) | S3 object key |
| file_name | VARCHAR(255) | Original filename |
| file_size_bytes | BIGINT | File size |
| mime_type | VARCHAR(100) | application/pdf, image/jpeg, etc. |
| checksum_sha256 | VARCHAR(64) | File integrity hash |
| uploaded_by | UUID | Who uploaded this version |
| uploaded_at | TIMESTAMP | When this version was uploaded |

```json
{
  "version_id": "ver_abc123",
  "document_id": "doc_w9_acme_001",
  "version_number": 1,
  "file_key": "documents/cmp_acme_001/doc_w9_acme_001/v1/w9-john-smith.pdf",
  "file_name": "w9-john-smith.pdf",
  "file_size_bytes": 1048576,
  "mime_type": "application/pdf",
  "checksum_sha256": "a1b2c3d4e5f6...",
  "uploaded_by": "usr_jane_hr",
  "uploaded_at": "2024-06-20T16:00:00Z"
}
```

### Entity: Reviewer

| Field | Type | Description |
|-------|------|-------------|
| reviewer_id | UUID (PK) | Unique identifier |
| name | VARCHAR(200) | Reviewer name |
| email | VARCHAR(255) | Email |
| team_id | UUID (FK) | Review team |
| specializations | JSONB | Document types they can review |
| max_concurrent_reviews | INT | Workload cap |
| current_load | INT | Current active assignments |
| is_active | BOOLEAN | Available for assignment |
| is_senior | BOOLEAN | Can handle escalations |
| timezone | VARCHAR(50) | Working timezone |
| shift_start | TIME | Shift start (local) |
| shift_end | TIME | Shift end (local) |

```json
{
  "reviewer_id": "rev_alice_001",
  "name": "Alice Johnson",
  "email": "alice@rippling.com",
  "team_id": "team_tax_001",
  "specializations": ["TAX_FORM", "COMPLIANCE_CERT"],
  "max_concurrent_reviews": 15,
  "current_load": 8,
  "is_active": true,
  "is_senior": true,
  "timezone": "America/New_York",
  "shift_start": "09:00:00",
  "shift_end": "17:00:00"
}
```

### Entity: ReviewAssignment

| Field | Type | Description |
|-------|------|-------------|
| assignment_id | UUID (PK) | Unique identifier |
| document_id | UUID (FK) | Document being reviewed |
| reviewer_id | UUID (FK) | Assigned reviewer |
| assigned_at | TIMESTAMP | Assignment time |
| started_at | TIMESTAMP | When reviewer opened the doc |
| completed_at | TIMESTAMP | When review was finished |
| decision | ENUM (nullable) | 'APPROVED', 'REJECTED', 'INFO_REQUESTED', null |
| rejection_reason | TEXT | Required if rejected |
| reassignment_reason | TEXT | If reassigned, why |
| is_escalation | BOOLEAN | Whether this is an escalated assignment |

```json
{
  "assignment_id": "asgn_xyz789",
  "document_id": "doc_w9_acme_001",
  "reviewer_id": "rev_alice_001",
  "assigned_at": "2024-06-20T16:05:00Z",
  "started_at": "2024-06-21T09:15:00Z",
  "completed_at": null,
  "decision": null,
  "rejection_reason": null,
  "reassignment_reason": null,
  "is_escalation": false
}
```

### Entity: AuditEvent (Immutable)

| Field | Type | Description |
|-------|------|-------------|
| event_id | UUID (PK) | Unique identifier |
| document_id | UUID (FK) | Related document |
| actor_id | UUID | Who performed the action |
| actor_type | ENUM | 'CUSTOMER', 'REVIEWER', 'SYSTEM' |
| event_type | ENUM | 'UPLOADED', 'QUEUED', 'ASSIGNED', 'REASSIGNED', 'REVIEW_STARTED', 'APPROVED', 'REJECTED', 'INFO_REQUESTED', 'VERSION_UPLOADED', 'ESCALATED', 'SLA_WARNING', 'SLA_BREACHED', 'COMMENT_ADDED' |
| metadata | JSONB | Event-specific data |
| created_at | TIMESTAMP | Immutable event timestamp |

```json
{
  "event_id": "evt_audit_001",
  "document_id": "doc_w9_acme_001",
  "actor_id": "rev_alice_001",
  "actor_type": "REVIEWER",
  "event_type": "REVIEW_STARTED",
  "metadata": {
    "assignment_id": "asgn_xyz789",
    "time_in_queue_minutes": 1035
  },
  "created_at": "2024-06-21T09:15:00Z"
}
```

### Entity: Comment

| Field | Type | Description |
|-------|------|-------------|
| comment_id | UUID (PK) | Unique identifier |
| document_id | UUID (FK) | Related document |
| author_id | UUID | Who wrote it |
| author_type | ENUM | 'CUSTOMER', 'REVIEWER' |
| body | TEXT | Comment text |
| is_internal | BOOLEAN | Internal-only (reviewer-to-reviewer) or visible to customer |
| created_at | TIMESTAMP | When posted |

```json
{
  "comment_id": "cmt_001",
  "document_id": "doc_w9_acme_001",
  "author_id": "rev_alice_001",
  "author_type": "REVIEWER",
  "body": "The TIN on this W-9 doesn't match the name. Please ask the employee to re-submit.",
  "is_internal": false,
  "created_at": "2024-06-21T09:30:00Z"
}
```

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| Company → Document | One-to-Many | A company uploads many documents |
| Document → DocumentVersion | One-to-Many | A document has multiple versions (re-uploads) |
| Document → ReviewAssignment | One-to-Many | A document may be assigned to multiple reviewers over time (reassignment, escalation) |
| Reviewer → ReviewAssignment | One-to-Many | A reviewer handles many assignments |
| Reviewer → ReviewTeam | Many-to-One | Reviewers belong to specialized teams |
| Document → AuditEvent | One-to-Many | Every action produces an immutable audit event |
| Document → Comment | One-to-Many | Documents have comment threads |

---

**Next** → [🔄 API Design](02-api-design.md)
