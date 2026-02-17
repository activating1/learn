# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive architecture for our document review system. We start simple to expose the bottlenecks that will guide our deep-dive optimizations.

**Philosophy**: Start simple, identify problems, then optimize with clear justification.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────┐
  │  Customer Portal │
  │  (Web / API)    │
  └────────┬────────┘
           │  HTTP multipart upload (file + metadata)
           ▼
  ┌──────────────────────────────┐
  │        API Server            │
  │                              │
  │  1. Receive file in memory   │
  │  2. Validate file type/size  │
  │  3. Write file to local disk │
  │  4. Save metadata to DB      │
  │  5. Return 200 OK            │
  └──────────────┬───────────────┘
                 │
                 │ Writes everything
                 ▼
  ┌──────────────────────────────┐
  │     Primary PostgreSQL DB    │
  │                              │
  │  ┌──────────┐ ┌───────────┐ │
  │  │documents │ │ reviewers │ │
  │  └──────────┘ └───────────┘ │
  │  ┌──────────┐ ┌───────────┐ │
  │  │assignments│ │audit_events││
  │  └──────────┘ └───────────┘ │
  │  ┌──────────┐               │
  │  │ files    │ (BLOBs!)     │
  │  └──────────┘               │
  └──────────────┬───────────────┘
                 │
                 │ Reads
                 ▼
  ┌──────────────────────────────┐
  │     Reviewer Dashboard       │
  │                              │
  │  • Queue: SELECT ... ORDER   │
  │    BY submitted_at ASC       │
  │  • Download: Read BLOB       │
  │  • Decide: UPDATE status     │
  └──────────────────────────────┘

  ┌──────────────────────────────┐
  │     SLA Checker (Cron)       │
  │     Runs every 15 minutes    │
  │                              │
  │  SELECT * FROM documents     │
  │  WHERE status NOT IN         │
  │    ('APPROVED','REJECTED')   │
  │    AND sla_deadline < NOW()  │
  │  → Mark as SLA_BREACHED      │
  │  → Send email notification   │
  └──────────────────────────────┘
```

---

## 3. Component Responsibilities

| Component | Responsibility | Technology |
|-----------|---------------|------------|
| **API Server** | Handle uploads (file in memory/disk), save to DB, serve status | Monolith (Node.js/Python) |
| **Primary DB** | Store everything: metadata, files (BLOBs), assignments, audit trail | PostgreSQL |
| **Reviewer Dashboard** | Query DB for queue, download files, submit decisions | Web app querying DB |
| **SLA Cron** | Periodically scan for SLA breaches, send email | Cron job every 15 min |

---

## 4. Request Flows

### 4.1 Document Upload (Naive)

```python
@app.post("/api/v1/documents")
def upload_document(file: UploadFile, metadata: dict):
    # 1. Read entire file into API server memory
    file_bytes = file.read()                    # Blocks; 50 MB file = 50 MB RAM

    # 2. Validate
    if len(file_bytes) > 50_000_000:
        return 413, "File too large"

    # 3. Save file as BLOB in PostgreSQL
    doc_id = uuid4()
    db.execute("""
        INSERT INTO documents (id, company_id, title, status, file_data, ...)
        VALUES (%s, %s, %s, 'QUEUED', %s, ...)
    """, doc_id, metadata.company_id, metadata.title, file_bytes)

    # 4. Simple round-robin assignment
    reviewer = db.execute("""
        SELECT * FROM reviewers
        WHERE is_active = true
        ORDER BY current_load ASC
        LIMIT 1
    """)
    db.execute("UPDATE documents SET assigned_reviewer_id = %s WHERE id = %s",
               reviewer.id, doc_id)
    db.execute("UPDATE reviewers SET current_load = current_load + 1 WHERE id = %s",
               reviewer.id)

    # 5. Send email notification (synchronous)
    send_email(reviewer.email, f"New document assigned: {metadata.title}")

    return 200, {"document_id": doc_id, "status": "QUEUED"}

# Problems: File in memory, BLOB in DB, sync email, naive assignment, no SLA calc
```

### 4.2 Reviewer Queue (Naive)

```sql
-- Simple FIFO queue — no priority, no SLA awareness
SELECT d.*, r.name as reviewer_name
FROM documents d
JOIN reviewers r ON d.assigned_reviewer_id = r.id
WHERE d.assigned_reviewer_id = :reviewer_id
  AND d.status IN ('ASSIGNED', 'IN_REVIEW')
ORDER BY d.submitted_at ASC;

-- Problem: Tax specialist sees identity docs, no skill matching
-- Problem: FIFO ignores SLA deadlines — doc due in 1 hour same priority as due in 47 hours
```

### 4.3 SLA Check (Naive)

```python
# Cron job: runs every 15 minutes
def check_sla_breaches():
    breached = db.query("""
        SELECT * FROM documents
        WHERE status NOT IN ('APPROVED', 'REJECTED', 'CANCELLED')
          AND sla_deadline < NOW()
          AND sla_breached = false
    """)
    for doc in breached:
        db.execute("UPDATE documents SET sla_breached = true WHERE id = %s", doc.id)
        send_email(doc.reviewer_email, f"SLA BREACHED: {doc.title}")
        send_email(manager_email, f"SLA BREACHED: {doc.title}")

# Problem: 15-minute granularity — SLA can breach up to 14 min before detection
# Problem: No warning before breach — only detects AFTER it's too late
# Problem: No escalation path — just emails
```

---

## 5. Problems with V1 Architecture

```
┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: File Upload     │  API server OOM on   │  50 MB file = 50 MB RAM.     │
│  Through API Server  │  concurrent uploads  │  100 concurrent = 5 GB RAM.  │
│  (BLOB in DB)        │  DB bloated with     │  PostgreSQL BLOB = terrible  │
│                      │  binary data         │  backup, slow queries.       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: Naive Reviewer  │  Tax docs go to      │  Round-robin ignores         │
│  Assignment          │  identity reviewers  │  specialization. Overloaded  │
│  (round-robin)       │  Some reviewers      │  reviewers get more docs.    │
│                      │  overloaded, others  │  No skill-based routing.     │
│                      │  idle                │                               │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: SLA Checked     │  Breach detected up  │  15-min cron = 14-min max    │
│  Only by Cron        │  to 14 min late. No  │  detection lag. No warning   │
│  (15-min interval)   │  pre-breach warning  │  at 80% SLA consumed. No    │
│                      │  or escalation       │  proactive escalation.       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: No State        │  Invalid transitions │  Can approve a cancelled     │
│  Machine             │  possible. Race      │  doc. Two reviewers approve  │
│  (just UPDATE)       │  conditions on       │  same doc. No formal FSM     │
│                      │  concurrent reviews  │  enforcing valid transitions.│
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: Synchronous     │  Upload blocked by   │  Sending email takes 1-3s.   │
│  Notifications       │  slow email sending  │  Upload latency = file +     │
│  (in request path)   │  Customer waits for  │  DB write + email send.      │
│                      │  email to complete   │  Failure = upload fails.     │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: No Real-Time    │  Customer has to     │  No WebSocket or push.       │
│  Status Updates      │  manually refresh    │  Status stale until page     │
│                      │  page to see changes │  refresh. No webhook for     │
│                      │                      │  programmatic integration.   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: FIFO Queue      │  Urgent docs wait    │  FIFO: first in, first out.  │
│  (no priority)       │  behind 100 normal   │  4-hour SLA doc behind 100   │
│                      │  docs. SLA breach    │  48-hour SLA docs = breach.  │
│                      │  for high-priority   │  No priority, no SLA-aware   │
│                      │                      │  ordering.                   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P8: No Audit Trail  │  Compliance failure  │  UPDATE overwrites previous  │
│  (mutable updates)   │  — can't prove who   │  state. No history of who    │
│                      │  did what and when   │  changed what. Regulators    │
│                      │                      │  require full trail.         │
│                      │                      │                               │
└──────────────────────┴──────────────────────┴───────────────────────────────┘
```

### Problem Impact Summary

| Problem | Current State | Target State | Gap |
|---------|-------------|-------------|-----|
| P1: File upload | 50 MB through API, BLOB in DB | Direct S3 upload, presigned URL | Architectural change |
| P2: Assignment | Round-robin (skill-blind) | Skill-based + load-balanced | New capability |
| P3: SLA detection | 15-min cron (post-breach only) | Real-time tracking + pre-breach escalation | 15 min → real-time |
| P4: State machine | Free-form UPDATE | Enforced FSM with transition rules | New capability |
| P5: Notifications | Sync in request path | Async event-driven (Kafka) | Latency: 3s → 0ms (async) |
| P6: Real-time status | Manual refresh | WebSocket + webhook push | New capability |
| P7: Queue ordering | FIFO | SLA-aware priority queue | New capability |
| P8: Audit trail | Mutable UPDATEs | Immutable append-only event log | Compliance requirement |

---

## 6. Optimization Roadmap

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          OPTIMIZATION ROADMAP                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Deep Dive 1: Scalable File Upload & Storage Pipeline                       │
│  Solve: P1 (File through API + BLOB in DB)                                 │
│                                                                              │
│  Deep Dive 2: Smart Reviewer Assignment & Workload Balancing                │
│  Solve: P2 (Naive round-robin), P7 (FIFO queue)                           │
│                                                                              │
│  Deep Dive 3: SLA Enforcement & Deadline Tracking                           │
│  Solve: P3 (Cron-based SLA check)                                          │
│                                                                              │
│  Deep Dive 4: Review Workflow State Machine & Audit Trail                   │
│  Solve: P4 (No state machine), P8 (No audit trail)                        │
│                                                                              │
│  Deep Dive 5: Real-Time Status & Notification System                        │
│  Solve: P5 (Sync notifications), P6 (No real-time status)                 │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
