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
│  │   📤 UPLOAD     │    │   🔍 REVIEW     │    │   📊 STATUS     │         │
│  │  (Customer)     │    │  (Reviewer)     │    │  (Customer)     │         │
│  │                 │    │                 │    │                 │         │
│  │ • Upload Doc    │    │ • Get Queue     │    │ • Get Status    │         │
│  │ • Batch Upload  │    │ • Start Review  │    │ • List My Docs  │         │
│  │ • Re-upload     │    │ • Submit Decision│   │ • Get Audit Log │         │
│  │   (new version) │    │ • Reassign      │    │                 │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   💬 COMMENTS   │    │   ⚠️ ESCALATION │    │   📈 ANALYTICS  │         │
│  │                 │    │  (System/Mgr)   │    │  (Manager)      │         │
│  │ • Add Comment   │    │ • Escalate      │    │ • SLA Dashboard │         │
│  │ • List Comments │    │ • Reassign      │    │ • Reviewer Stats│         │
│  │                 │    │ • Override SLA   │    │ • Queue Depth   │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Common Response Format

### Success Response

```json
{
  "success": true,
  "data": { },
  "meta": {
    "request_id": "req_abc123",
    "timestamp": "2024-06-20T16:45:00Z"
  }
}
```

### Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | INVALID_REQUEST | Malformed request or missing required fields |
| 401 | UNAUTHORIZED | Invalid or missing auth token |
| 403 | FORBIDDEN | Insufficient permissions (e.g., customer trying to approve) |
| 404 | NOT_FOUND | Document or reviewer not found |
| 409 | CONFLICT | State conflict (e.g., approving an already-rejected doc) |
| 413 | FILE_TOO_LARGE | Upload exceeds 50 MB limit |
| 415 | UNSUPPORTED_TYPE | File type not allowed |
| 422 | INVALID_STATE_TRANSITION | Invalid workflow transition |
| 429 | RATE_LIMITED | Too many requests |
| 500 | INTERNAL_ERROR | Server error |

---

## 3. Document Upload APIs (Customer)

### POST /api/v1/documents/upload-url — Get Presigned Upload URL

Customer requests a presigned S3 URL to upload directly to storage (file never passes through API server).

**Request:**

```json
{
  "file_name": "w9-john-smith.pdf",
  "file_size_bytes": 1048576,
  "mime_type": "application/pdf",
  "document_type": "TAX_FORM",
  "title": "W-9 Form - John Smith (Employee #1234)",
  "priority": "NORMAL",
  "metadata": {
    "employee_id": "emp_1234",
    "tax_year": 2024
  }
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "document_id": "doc_w9_acme_001",
    "upload_url": "https://s3.amazonaws.com/rippling-docs/documents/cmp_acme_001/doc_w9_acme_001/v1/w9-john-smith.pdf?X-Amz-Signature=...",
    "upload_method": "PUT",
    "upload_headers": {
      "Content-Type": "application/pdf",
      "x-amz-server-side-encryption": "AES256"
    },
    "upload_expires_at": "2024-06-20T17:00:00Z",
    "callback_url": "/api/v1/documents/doc_w9_acme_001/confirm-upload"
  }
}
```

### POST /api/v1/documents/{document_id}/confirm-upload — Confirm Upload Complete

Called by client after successful S3 upload to trigger the review pipeline.

**Request:**

```json
{
  "checksum_sha256": "a1b2c3d4e5f6..."
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "document_id": "doc_w9_acme_001",
    "status": "QUEUED",
    "sla_deadline": "2024-06-22T16:00:00Z",
    "position_in_queue": 142
  }
}
```

### POST /api/v1/documents/{document_id}/versions — Upload New Version

After rejection or info-requested, customer uploads a corrected version.

**Request:**

```json
{
  "file_name": "w9-john-smith-corrected.pdf",
  "file_size_bytes": 1100000,
  "mime_type": "application/pdf"
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "version_id": "ver_def456",
    "version_number": 2,
    "upload_url": "https://s3.amazonaws.com/rippling-docs/...",
    "upload_expires_at": "2024-06-22T17:00:00Z"
  }
}
```

### POST /api/v1/documents/batch — Batch Upload (Multiple Documents)

```json
{
  "documents": [
    {
      "file_name": "w9-john-smith.pdf",
      "file_size_bytes": 1048576,
      "mime_type": "application/pdf",
      "document_type": "TAX_FORM",
      "title": "W-9 Form - John Smith"
    },
    {
      "file_name": "id-john-smith.jpg",
      "file_size_bytes": 2097152,
      "mime_type": "image/jpeg",
      "document_type": "IDENTITY_DOC",
      "title": "Photo ID - John Smith"
    }
  ]
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "batch_id": "batch_abc123",
    "documents": [
      { "document_id": "doc_001", "upload_url": "...", "status": "PENDING_UPLOAD" },
      { "document_id": "doc_002", "upload_url": "...", "status": "PENDING_UPLOAD" }
    ]
  }
}
```

---

## 4. Document Status APIs (Customer)

### GET /api/v1/documents — List Customer's Documents

```
GET /api/v1/documents?status=IN_REVIEW,QUEUED&document_type=TAX_FORM
    &sort=submitted_at_desc&cursor={cursor}&limit=20
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "document_id": "doc_w9_acme_001",
      "title": "W-9 Form - John Smith (Employee #1234)",
      "document_type": "TAX_FORM",
      "status": "IN_REVIEW",
      "priority": "NORMAL",
      "current_version": 1,
      "submitted_at": "2024-06-20T16:00:00Z",
      "sla_deadline": "2024-06-22T16:00:00Z",
      "sla_remaining_hours": 30.5,
      "reviewer_name": "Alice J.",
      "last_activity": "Review started by Alice J.",
      "last_activity_at": "2024-06-21T09:15:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "eyJ0cyI6MTcxOH0=",
    "has_more": true,
    "total_count": 47
  }
}
```

### GET /api/v1/documents/{document_id} — Document Detail

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "document_id": "doc_w9_acme_001",
    "title": "W-9 Form - John Smith (Employee #1234)",
    "document_type": "TAX_FORM",
    "status": "IN_REVIEW",
    "priority": "NORMAL",
    "versions": [
      {
        "version_number": 1,
        "file_name": "w9-john-smith.pdf",
        "file_size_bytes": 1048576,
        "download_url": "https://s3.amazonaws.com/rippling-docs/...?X-Amz-Signature=...",
        "uploaded_at": "2024-06-20T16:00:00Z"
      }
    ],
    "sla_deadline": "2024-06-22T16:00:00Z",
    "sla_remaining_hours": 30.5,
    "timeline": [
      { "event": "Document uploaded", "actor": "Jane (Acme Corp)", "at": "2024-06-20T16:00:00Z" },
      { "event": "Queued for review", "actor": "System", "at": "2024-06-20T16:00:05Z" },
      { "event": "Assigned to Alice J.", "actor": "System", "at": "2024-06-20T16:05:00Z" },
      { "event": "Review started", "actor": "Alice J.", "at": "2024-06-21T09:15:00Z" }
    ]
  }
}
```

### GET /api/v1/documents/{document_id}/audit-trail — Full Audit Trail

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "event_id": "evt_001",
      "event_type": "UPLOADED",
      "actor": "Jane (Acme Corp)",
      "actor_type": "CUSTOMER",
      "metadata": { "file_name": "w9-john-smith.pdf", "file_size": 1048576 },
      "created_at": "2024-06-20T16:00:00Z"
    },
    {
      "event_id": "evt_002",
      "event_type": "ASSIGNED",
      "actor": "System",
      "actor_type": "SYSTEM",
      "metadata": { "reviewer": "Alice J.", "reason": "skill_match:TAX_FORM" },
      "created_at": "2024-06-20T16:05:00Z"
    }
  ]
}
```

---

## 5. Review APIs (Reviewer / Internal)

### GET /api/v1/review/queue — Get Reviewer's Queue

```
GET /api/v1/review/queue?sort=sla_deadline_asc&status=ASSIGNED,IN_REVIEW&limit=50
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "reviewer": {
      "reviewer_id": "rev_alice_001",
      "current_load": 8,
      "max_concurrent": 15
    },
    "documents": [
      {
        "document_id": "doc_w9_acme_001",
        "company_name": "Acme Corp",
        "title": "W-9 Form - John Smith",
        "document_type": "TAX_FORM",
        "status": "IN_REVIEW",
        "priority": "NORMAL",
        "sla_deadline": "2024-06-22T16:00:00Z",
        "sla_remaining_hours": 30.5,
        "sla_urgency": "GREEN",
        "version_count": 1,
        "submitted_at": "2024-06-20T16:00:00Z",
        "download_url": "https://s3.amazonaws.com/...?X-Amz-Signature=..."
      }
    ],
    "queue_stats": {
      "total_assigned": 8,
      "sla_green": 5,
      "sla_yellow": 2,
      "sla_red": 1
    }
  }
}
```

### POST /api/v1/review/{document_id}/start — Start Review

```json
{ }
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "document_id": "doc_w9_acme_001",
    "status": "IN_REVIEW",
    "review_started_at": "2024-06-21T09:15:00Z",
    "download_url": "https://s3.amazonaws.com/...?X-Amz-Signature=..."
  }
}
```

### POST /api/v1/review/{document_id}/decision — Submit Review Decision

**Request (Approve):**

```json
{
  "decision": "APPROVED",
  "notes": "W-9 verified. TIN matches IRS records."
}
```

**Request (Reject):**

```json
{
  "decision": "REJECTED",
  "rejection_reason": "TIN does not match the name provided. Please have employee re-sign with correct information.",
  "rejection_category": "INVALID_INFORMATION"
}
```

**Request (Request More Info):**

```json
{
  "decision": "INFO_REQUESTED",
  "info_request": "Please also upload the employee's state tax withholding form."
}
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "document_id": "doc_w9_acme_001",
    "status": "APPROVED",
    "decision": "APPROVED",
    "review_completed_at": "2024-06-21T10:30:00Z",
    "review_duration_minutes": 75,
    "sla_met": true
  }
}
```

### POST /api/v1/review/{document_id}/reassign — Reassign Document

```json
{
  "new_reviewer_id": "rev_bob_002",
  "reason": "Requires compliance expertise"
}
```

---

## 6. Comment APIs

### POST /api/v1/documents/{document_id}/comments — Add Comment

**Request:**

```json
{
  "body": "The TIN on line 1 doesn't match the signature. Please check.",
  "is_internal": false
}
```

### GET /api/v1/documents/{document_id}/comments — List Comments

```
GET /api/v1/documents/doc_w9_acme_001/comments?include_internal=true
```

---

## 7. Escalation APIs (Manager / System)

### POST /api/v1/documents/{document_id}/escalate — Escalate Document

```json
{
  "reason": "Approaching SLA deadline, current reviewer unresponsive",
  "escalate_to": "rev_senior_001"
}
```

### PUT /api/v1/documents/{document_id}/sla — Override SLA (Manager Only)

```json
{
  "new_sla_deadline": "2024-06-23T16:00:00Z",
  "reason": "Customer requested extension due to employee on leave"
}
```

---

## 8. Analytics APIs (Manager)

### GET /api/v1/analytics/dashboard — Review Dashboard

```
GET /api/v1/analytics/dashboard?period=last_7_days
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "queue_depth": {
      "total": 1247,
      "by_status": { "QUEUED": 420, "ASSIGNED": 315, "IN_REVIEW": 512 },
      "by_priority": { "URGENT": 23, "HIGH": 89, "NORMAL": 1050, "LOW": 85 }
    },
    "sla_compliance": {
      "met": 4850,
      "breached": 150,
      "compliance_rate": 0.97
    },
    "avg_review_time_hours": 18.5,
    "avg_time_in_queue_hours": 4.2,
    "reviews_completed_today": 247,
    "reviewer_utilization": 0.72
  }
}
```

---

## 9. Webhook Events (for Customer Integration)

Rippling pushes status updates to customer's webhook URL:

```json
{
  "event_type": "document.status_changed",
  "document_id": "doc_w9_acme_001",
  "new_status": "APPROVED",
  "previous_status": "IN_REVIEW",
  "timestamp": "2024-06-21T10:30:00Z",
  "details": {
    "decision": "APPROVED",
    "notes": "W-9 verified."
  }
}
```

---

## 10. Rate Limiting

| API Category | Rate Limit | Window |
|-------------|------------|--------|
| Document upload | 100 req | 1 minute |
| Status checks | 60 req | 1 minute |
| Review actions | 30 req | 1 minute |
| Comments | 30 req | 1 minute |
| Analytics | 10 req | 1 minute |
| Batch upload | 10 req | 1 minute |

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
