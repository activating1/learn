# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: Scalable File Upload & Storage Pipeline

### The Problem

V1 uploads files through the API server and stores them as PostgreSQL BLOBs:
- 50 MB file = 50 MB in API server memory during upload
- 100 concurrent uploads = 5 GB RAM consumed
- PostgreSQL BLOBs: terrible for backup, replication, and query performance
- DB grows by 100 GB/day with binary data — maintenance nightmare
- Downloading files = DB read + stream through API server (double bandwidth)

### Naive Approach

```python
# File passes THROUGH the API server
@app.post("/upload")
def upload(file: UploadFile):
    file_bytes = file.read()            # 50 MB in memory
    db.execute(
        "INSERT INTO documents (file_data) VALUES (%s)",
        file_bytes                       # 50 MB BLOB in PostgreSQL
    )
    return {"status": "ok"}

# Problems:
# 1. API server is a bottleneck (memory + CPU for streaming)
# 2. DB stores binary (slow backups, bloated WAL, slow replication)
# 3. No virus scanning, no thumbnail generation
# 4. No resumable uploads for large files
```

### Optimized: Presigned URL Direct-to-S3 Upload

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    SCALABLE FILE UPLOAD PIPELINE                             │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐    Step 1: Request upload URL                            │
│  │   Customer   │──────────────────────────────────────┐                   │
│  │   Client     │                                      │                   │
│  └──────┬───────┘                                      ▼                   │
│         │                                    ┌──────────────────┐          │
│         │                                    │  API Server       │          │
│         │                                    │                  │          │
│         │                                    │  1. Validate req │          │
│         │                                    │  2. Create doc   │          │
│         │                                    │     record in DB │          │
│         │                                    │     (status:     │          │
│         │                                    │      PENDING_    │          │
│         │                                    │      UPLOAD)     │          │
│         │                                    │  3. Generate     │          │
│         │                                    │     presigned    │          │
│         │                                    │     S3 PUT URL   │          │
│         │                                    │  4. Return URL   │          │
│         │    Step 2: Upload file             │     to client    │          │
│         │    directly to S3                  └──────────────────┘          │
│         │    (API server NOT involved)                                      │
│         │                                                                   │
│         └───────────────────────────────────────┐                          │
│                                                  ▼                          │
│                                        ┌──────────────────┐                │
│                                        │     Amazon S3     │                │
│                                        │                  │                │
│                                        │  Bucket:         │                │
│                                        │  rippling-docs   │                │
│                                        │                  │                │
│                                        │  Key:            │                │
│                                        │  /documents/     │                │
│                                        │  {company_id}/   │                │
│                                        │  {doc_id}/       │                │
│                                        │  v{version}/     │                │
│                                        │  {filename}      │                │
│                                        │                  │                │
│                                        │  Encryption:     │                │
│                                        │  AES-256-SSE     │                │
│                                        └────────┬─────────┘                │
│                                                  │                          │
│         Step 3: S3 Event Notification            │                          │
│                                                  ▼                          │
│                                        ┌──────────────────┐                │
│                                        │  S3 Event → SQS  │                │
│                                        │  (ObjectCreated) │                │
│                                        └────────┬─────────┘                │
│                                                  │                          │
│                                     ┌────────────┼────────────┐            │
│                                     ▼            ▼            ▼            │
│                              ┌───────────┐ ┌───────────┐ ┌───────────┐    │
│                              │  Verify   │ │  Virus    │ │ Thumbnail │    │
│                              │  Checksum │ │  Scan     │ │ Generator │    │
│                              │  + Size   │ │ (ClamAV)  │ │ (if image)│    │
│                              └─────┬─────┘ └─────┬─────┘ └─────┬─────┘    │
│                                    │             │             │            │
│                                    └─────────────┼─────────────┘            │
│                                                  ▼                          │
│                                        ┌──────────────────┐                │
│                                        │  Upload Confirm  │                │
│                                        │  Worker          │                │
│                                        │                  │                │
│                                        │  1. Verify all   │                │
│                                        │     checks pass  │                │
│                                        │  2. Update doc   │                │
│                                        │     status →     │                │
│                                        │     QUEUED       │                │
│                                        │  3. Calculate    │                │
│                                        │     SLA deadline │                │
│                                        │  4. Emit event:  │                │
│                                        │     doc.queued   │                │
│                                        └──────────────────┘                │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Presigned URL Generation

```python
import boto3
from datetime import datetime, timedelta

class FileUploadService:
    def __init__(self):
        self.s3 = boto3.client('s3')
        self.bucket = 'rippling-docs'

    def generate_upload_url(self, doc_id: str, company_id: str,
                            version: int, filename: str, mime_type: str) -> dict:
        """Generate a presigned S3 PUT URL. File goes directly client → S3."""

        s3_key = f"documents/{company_id}/{doc_id}/v{version}/{filename}"

        presigned_url = self.s3.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': self.bucket,
                'Key': s3_key,
                'ContentType': mime_type,
                'ServerSideEncryption': 'AES256',
                'Metadata': {
                    'document-id': doc_id,
                    'company-id': company_id,
                    'version': str(version)
                }
            },
            ExpiresIn=3600  # URL valid for 1 hour
        )

        return {
            'upload_url': presigned_url,
            'upload_method': 'PUT',
            'upload_headers': {
                'Content-Type': mime_type,
                'x-amz-server-side-encryption': 'AES256'
            },
            's3_key': s3_key,
            'expires_at': (datetime.utcnow() + timedelta(hours=1)).isoformat()
        }

    def generate_download_url(self, s3_key: str, expiry_seconds: int = 3600) -> str:
        """Generate a presigned GET URL for reviewers/customers to download."""
        return self.s3.generate_presigned_url(
            'get_object',
            Params={'Bucket': self.bucket, 'Key': s3_key},
            ExpiresIn=expiry_seconds
        )
```

### S3 Bucket Configuration

```python
# Lifecycle rules
{
    "Rules": [
        {
            "ID": "transition-to-ia",
            "Filter": {"Prefix": "documents/"},
            "Status": "Enabled",
            "Transitions": [
                {"Days": 90, "StorageClass": "STANDARD_IA"},    # 90 days → Infrequent Access
                {"Days": 365, "StorageClass": "GLACIER"},        # 1 year → Glacier
            ],
            "Expiration": {"Days": 2555}  # 7 years → delete (compliance)
        }
    ]
}

# Bucket policy: encryption at rest, block public access, versioning enabled
# CORS: Allow PUT from customer domains (for presigned upload)
```

### Performance Comparison

| Metric | V1 (API + BLOB) | Presigned URL + S3 |
|--------|-----------------|-------------------|
| API server memory per upload | 50 MB (file in memory) | ~1 KB (metadata only) |
| Upload latency (2 MB file) | 5-15s (API + DB write) | 80ms (URL gen) + 3s (S3 direct) |
| Concurrent upload capacity | ~20 (1 GB RAM limit) | 10,000+ (S3 handles it) |
| Storage cost (1 year, 37 TB) | $9,250/yr (RDS storage) | $851/yr (S3) + $400 (IA+Glacier) |
| DB size | 37 TB (bloated with BLOBs) | 36.5 GB (metadata only) |
| Backup time | Hours (37 TB DB) | Seconds (36.5 GB DB) |
| Virus scanning | None | ClamAV on every upload |
| Download | DB read → API stream | Presigned URL (direct S3) |

### Architecture Improvement

```
V1:  Client → API Server (50 MB in RAM) → PostgreSQL (BLOB)

V2:  Client → API Server (1 KB metadata) → presigned URL
     Client → S3 directly (file upload)
     S3 → SQS → Workers (verify, scan, confirm) → DB (metadata only)
```

---

## Deep Dive 2: Smart Reviewer Assignment & Workload Balancing

### The Problem

V1 uses round-robin assignment:
- Tax documents assigned to identity document reviewers (no skill matching)
- All reviewers get equal load regardless of capacity or shift hours
- FIFO queue: urgent 4-hour SLA docs stuck behind 100 normal 48-hour docs
- No awareness of reviewer timezone or working hours → docs assigned at 3 AM

### Naive Approach

```python
# Simple round-robin — ignores skills, load, timezone, SLA
def assign_document(doc):
    reviewer = db.query("""
        SELECT * FROM reviewers WHERE is_active = true
        ORDER BY current_load ASC LIMIT 1
    """)
    db.execute("UPDATE documents SET assigned_reviewer_id = %s", reviewer.id)
```

### Optimized: Skill-Based Routing + SLA-Aware Priority Queue

```
┌────────────────────────────────────────────────────────────────────────────┐
│               SMART ASSIGNMENT & PRIORITY QUEUE                             │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  New Document Arrives (status: QUEUED)                                     │
│      │                                                                      │
│      ▼                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Step 1: CLASSIFY & PRIORITIZE                               │          │
│  │                                                              │          │
│  │  Priority Score = f(SLA urgency, document type,              │          │
│  │                     customer tier, resubmission)             │          │
│  │                                                              │          │
│  │  Score components:                                           │          │
│  │  ┌────────────────────┬────────┬──────────────────────────┐ │          │
│  │  │ Signal             │ Weight │ How                       │ │          │
│  │  ├────────────────────┼────────┼──────────────────────────┤ │          │
│  │  │ SLA time remaining │  0.40  │ Less time = higher score │ │          │
│  │  │ Priority flag      │  0.25  │ URGENT=1, HIGH=0.7, ...  │ │          │
│  │  │ Customer tier      │  0.15  │ ENTERPRISE=1, STARTER=0.3│ │          │
│  │  │ Resubmission       │  0.10  │ 2nd+ attempt = boost     │ │          │
│  │  │ Document type      │  0.10  │ Compliance > routine     │ │          │
│  │  └────────────────────┴────────┴──────────────────────────┘ │          │
│  └───────────────────────┬──────────────────────────────────────┘          │
│                          │                                                  │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Step 2: INSERT INTO PRIORITY QUEUE (Redis Sorted Set)       │          │
│  │                                                              │          │
│  │  Key: review_queue:{document_type}                           │          │
│  │  Score: -priority_score (negative = highest first)           │          │
│  │  Member: document_id                                         │          │
│  │                                                              │          │
│  │  ZADD review_queue:TAX_FORM -0.85 doc_w9_acme_001          │          │
│  │  ZADD review_queue:IDENTITY_DOC -0.72 doc_id_xyz_002        │          │
│  │                                                              │          │
│  │  ┌──────────────────────────────────────────┐               │          │
│  │  │  review_queue:TAX_FORM                    │               │          │
│  │  │                                           │               │          │
│  │  │  Score  │ Document     │ SLA      │ Why   │               │          │
│  │  │  -0.95 │ doc_urgent1  │ 2h left  │ URGENT│               │          │
│  │  │  -0.85 │ doc_w9_acme  │ 30h left │ ENTERP│               │          │
│  │  │  -0.60 │ doc_w9_small │ 45h left │ NORMAL│               │          │
│  │  │  -0.30 │ doc_w9_old   │ 46h left │ LOW   │               │          │
│  │  └──────────────────────────────────────────┘               │          │
│  └───────────────────────┬──────────────────────────────────────┘          │
│                          │                                                  │
│                          ▼                                                  │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Step 3: ASSIGN TO BEST-FIT REVIEWER                         │          │
│  │                                                              │          │
│  │  Eligible reviewers = filter by:                             │          │
│  │  1. Skill match (specializations includes document_type)    │          │
│  │  2. On shift (current time within shift_start..shift_end    │          │
│  │     in reviewer's timezone)                                  │          │
│  │  3. Under capacity (current_load < max_concurrent_reviews)  │          │
│  │  4. Active (is_active = true)                                │          │
│  │                                                              │          │
│  │  From eligible, pick by:                                     │          │
│  │  • Lowest load ratio (current_load / max_concurrent)        │          │
│  │  • If tie: prefer senior reviewer for URGENT docs           │          │
│  │  • If no eligible: hold in queue (assign when shift starts) │          │
│  │                                                              │          │
│  └──────────────────────────────────────────────────────────────┘          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Assignment Algorithm

```python
class SmartAssigner:

    def assign(self, document: Document) -> Optional[Reviewer]:
        """Assign document to best-fit reviewer."""

        # 1. Find eligible reviewers
        eligible = self._find_eligible_reviewers(document)

        if not eligible:
            # No eligible reviewer right now — stays in queue
            # SLA tracker will escalate if needed
            return None

        # 2. Score each eligible reviewer
        scored = []
        for reviewer in eligible:
            score = self._reviewer_score(reviewer, document)
            scored.append((score, reviewer))

        # 3. Pick the best (highest score)
        scored.sort(key=lambda x: x[0], reverse=True)
        best_reviewer = scored[0][1]

        # 4. Atomic assignment (optimistic locking)
        success = db.execute("""
            UPDATE reviewers
            SET current_load = current_load + 1
            WHERE reviewer_id = %s
              AND current_load < max_concurrent_reviews  -- Guard clause
            RETURNING reviewer_id
        """, best_reviewer.reviewer_id)

        if not success:
            # Race condition: reviewer filled up. Retry with next best.
            return self.assign(document)

        return best_reviewer

    def _find_eligible_reviewers(self, document: Document) -> List[Reviewer]:
        now = datetime.utcnow()
        return db.query("""
            SELECT r.* FROM reviewers r
            WHERE r.is_active = true
              AND r.current_load < r.max_concurrent_reviews
              AND %s = ANY(r.specializations)          -- Skill match
              AND %s::time BETWEEN r.shift_start       -- On shift
                  AND r.shift_end                       -- (in reviewer's TZ)
            ORDER BY (r.current_load::float / r.max_concurrent_reviews) ASC
        """, document.document_type, now)

    def _reviewer_score(self, reviewer: Reviewer, document: Document) -> float:
        """Higher score = better fit."""
        load_ratio = 1.0 - (reviewer.current_load / reviewer.max_concurrent_reviews)
        seniority_bonus = 0.2 if (reviewer.is_senior and document.priority == 'URGENT') else 0.0
        return load_ratio + seniority_bonus


class QueueRebalancer:
    """Periodically check for unassigned docs and retry assignment."""

    def rebalance(self):
        """Run every 60 seconds."""
        unassigned = redis.zrange("review_queue:unassigned", 0, 100)
        for doc_id in unassigned:
            document = db.get_document(doc_id)
            reviewer = SmartAssigner().assign(document)
            if reviewer:
                redis.zrem("review_queue:unassigned", doc_id)
                emit_event("document.assigned", {
                    "document_id": doc_id,
                    "reviewer_id": reviewer.reviewer_id
                })
```

### Queue Priority Recalculation

```python
class PriorityCalculator:
    """SLA-aware priority that increases as deadline approaches."""

    def calculate(self, document: Document) -> float:
        # Base priority from explicit flag
        base = {'URGENT': 1.0, 'HIGH': 0.7, 'NORMAL': 0.4, 'LOW': 0.2}[document.priority]

        # SLA urgency (increases as deadline approaches)
        remaining = (document.sla_deadline - datetime.utcnow()).total_seconds()
        total_sla = (document.sla_deadline - document.submitted_at).total_seconds()
        sla_consumed_ratio = 1.0 - (remaining / total_sla)
        sla_urgency = min(sla_consumed_ratio ** 2, 1.0)  # Quadratic: accelerates near deadline

        # Customer tier
        tier_score = {'ENTERPRISE': 1.0, 'PROFESSIONAL': 0.6, 'STARTER': 0.3}[document.company.sla_tier]

        # Resubmission boost (customer already waited once)
        resub_boost = 0.2 if document.current_version > 1 else 0.0

        return (0.40 * sla_urgency +
                0.25 * base +
                0.15 * tier_score +
                0.10 * resub_boost +
                0.10 * self._type_score(document.document_type))

    # Key insight: priorities are DYNAMIC — they increase over time as SLA approaches.
    # A normal doc submitted 47 hours ago (1 hour left) scores HIGHER than an
    # urgent doc submitted 1 hour ago (3 hours left).
```

### Performance Comparison

| Metric | V1 (Round-Robin + FIFO) | Smart Assignment |
|--------|------------------------|-----------------|
| Skill-matched assignments | ~20% (random) | > 95% |
| SLA breach rate | 15% (FIFO ignores urgency) | < 2% (SLA-aware priority) |
| Reviewer utilization variance | High (some at 100%, some idle) | < 15% variance |
| Urgent doc wait time | Same as normal (FIFO) | Immediate (highest priority) |
| Off-shift assignments | Common (24/7 round-robin) | Zero (timezone-aware) |
| Rebalancing | None | Every 60 seconds |

### Architecture Improvement

```
V1:  New doc → round-robin → random reviewer (ignores everything)

V2:  New doc → Priority Calculator → Redis Sorted Set Queue
     Queue → Smart Assigner → Skill + Load + Shift filter → Best reviewer
     Every 60s: Rebalancer retries unassigned docs
```

---

## Deep Dive 3: SLA Enforcement & Deadline Tracking

### The Problem

V1 checks SLAs via 15-minute cron:
- Breach detected up to 14 minutes late
- No warning before breach (only discovers AFTER the fact)
- No escalation path — just sends an email
- No tracking of SLA health across the queue

### Naive Approach

```python
# Cron: runs every 15 minutes
def check_slas():
    breached = db.query("SELECT * FROM documents WHERE sla_deadline < NOW() AND NOT sla_breached")
    for doc in breached:
        doc.sla_breached = True
        send_email(doc.reviewer, "SLA BREACHED!")

# Problems:
# 1. 14-minute detection lag
# 2. No warning at 80% SLA consumed
# 3. No escalation (just email, no reassignment)
# 4. No proactive action to PREVENT breach
```

### Optimized: Delayed Message Queue + Multi-Stage Escalation

```
┌────────────────────────────────────────────────────────────────────────────┐
│               SLA ENFORCEMENT ENGINE                                        │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  When document enters queue (QUEUED status):                               │
│      │                                                                      │
│      ▼                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Schedule SLA Timers (Delayed Messages)                      │          │
│  │                                                              │          │
│  │  For SLA deadline = T:                                       │          │
│  │                                                              │          │
│  │  Timer 1: T - 50% SLA → "SLA_WARNING_50"                   │          │
│  │           (24h doc → fire at +12h)                           │          │
│  │           Action: Bump priority in queue                     │          │
│  │                                                              │          │
│  │  Timer 2: T - 80% SLA → "SLA_WARNING_80"                   │          │
│  │           (24h doc → fire at +19.2h)                         │          │
│  │           Action: Notify reviewer + manager. If unassigned   │          │
│  │                   or not started → auto-reassign to senior   │          │
│  │                                                              │          │
│  │  Timer 3: T - 95% SLA → "SLA_CRITICAL"                     │          │
│  │           (24h doc → fire at +22.8h)                         │          │
│  │           Action: Escalate to team lead. Page on-call if     │          │
│  │                   after hours.                               │          │
│  │                                                              │          │
│  │  Timer 4: T → "SLA_BREACHED"                                │          │
│  │           Action: Mark breached. Notify customer. Page mgr.  │          │
│  │                                                              │          │
│  └──────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  Implementation: Redis keyspace notifications OR                            │
│                  SQS delay queues OR                                        │
│                  Kafka scheduled messages                                   │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  SLA Timer Store (Redis)                                     │          │
│  │                                                              │          │
│  │  Sorted Set: sla_timers                                      │          │
│  │  Score = Unix timestamp when timer should fire               │          │
│  │  Member = {document_id}:{timer_type}                         │          │
│  │                                                              │          │
│  │  ZADD sla_timers 1719043200 "doc_001:SLA_WARNING_50"        │          │
│  │  ZADD sla_timers 1719069120 "doc_001:SLA_WARNING_80"        │          │
│  │  ZADD sla_timers 1719082080 "doc_001:SLA_CRITICAL"          │          │
│  │  ZADD sla_timers 1719086400 "doc_001:SLA_BREACHED"          │          │
│  └──────────────────────────────────────────────────────────────┘          │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  SLA Poller (runs every 10 seconds)                          │          │
│  │                                                              │          │
│  │  fired = ZRANGEBYSCORE sla_timers 0 {now}                   │          │
│  │  for each timer in fired:                                    │          │
│  │      if document still needs action:                         │          │
│  │          execute_escalation(timer.type, timer.document_id)  │          │
│  │      ZREM sla_timers timer                                   │          │
│  │                                                              │          │
│  │  If document is completed before timer fires:                │          │
│  │      Cancel all remaining timers for that document           │          │
│  │      ZREM sla_timers "doc_001:*"                             │          │
│  └──────────────────────────────────────────────────────────────┘          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Escalation Logic

```python
class SLAEnforcer:

    def schedule_timers(self, document: Document):
        """Schedule all SLA timers when document enters queue."""
        sla_duration = (document.sla_deadline - document.submitted_at).total_seconds()

        timers = [
            (document.submitted_at + timedelta(seconds=sla_duration * 0.50), 'SLA_WARNING_50'),
            (document.submitted_at + timedelta(seconds=sla_duration * 0.80), 'SLA_WARNING_80'),
            (document.submitted_at + timedelta(seconds=sla_duration * 0.95), 'SLA_CRITICAL'),
            (document.sla_deadline, 'SLA_BREACHED'),
        ]

        for fire_at, timer_type in timers:
            redis.zadd('sla_timers', {
                f"{document.document_id}:{timer_type}": fire_at.timestamp()
            })

    def cancel_timers(self, document_id: str):
        """Cancel all timers when document is completed."""
        for timer_type in ['SLA_WARNING_50', 'SLA_WARNING_80', 'SLA_CRITICAL', 'SLA_BREACHED']:
            redis.zrem('sla_timers', f"{document_id}:{timer_type}")

    def execute_escalation(self, timer_type: str, document_id: str):
        """Execute the appropriate escalation action."""
        document = db.get_document(document_id)

        # Skip if already completed
        if document.status in ('APPROVED', 'REJECTED', 'CANCELLED'):
            return

        if timer_type == 'SLA_WARNING_50':
            # Bump priority in queue
            PriorityCalculator().recalculate(document)
            emit_audit_event(document_id, 'SLA_WARNING', {'level': '50%'})

        elif timer_type == 'SLA_WARNING_80':
            # Notify reviewer and manager
            notify(document.assigned_reviewer_id, "Review due soon", urgent=True)
            notify(get_manager(document.assigned_reviewer_id), "SLA at 80%", urgent=True)

            # If not started yet → reassign to senior reviewer
            if document.status in ('QUEUED', 'ASSIGNED'):
                senior = find_senior_reviewer(document.document_type)
                if senior:
                    reassign(document, senior, reason="SLA_ESCALATION_80")

            emit_audit_event(document_id, 'SLA_WARNING', {'level': '80%'})

        elif timer_type == 'SLA_CRITICAL':
            # Escalate to team lead
            team_lead = get_team_lead(document.document_type)
            reassign(document, team_lead, reason="SLA_CRITICAL_ESCALATION")
            page_oncall(f"SLA critical: {document_id} — 5% time remaining")
            emit_audit_event(document_id, 'SLA_CRITICAL', {})

        elif timer_type == 'SLA_BREACHED':
            document.sla_breached = True
            db.update(document)
            notify_customer(document.company_id, f"Review delayed: {document.title}")
            alert_management(document_id)
            emit_audit_event(document_id, 'SLA_BREACHED', {})
```

### SLA Dashboard Data

```python
# Real-time SLA health (computed from Redis sorted set + DB)
def get_sla_dashboard():
    now = datetime.utcnow()
    active_docs = db.query("SELECT * FROM documents WHERE status NOT IN ('APPROVED','REJECTED','CANCELLED')")

    return {
        'total_active': len(active_docs),
        'sla_green':  len([d for d in active_docs if sla_remaining(d) > 0.50]),  # > 50% remaining
        'sla_yellow': len([d for d in active_docs if 0.20 < sla_remaining(d) <= 0.50]),
        'sla_red':    len([d for d in active_docs if 0.0 < sla_remaining(d) <= 0.20]),
        'sla_breached': len([d for d in active_docs if d.sla_breached]),
        'avg_remaining_hours': mean([remaining_hours(d) for d in active_docs]),
        'breaching_in_1_hour': len([d for d in active_docs if remaining_hours(d) < 1]),
    }
```

### Performance Comparison

| Metric | V1 (15-min Cron) | SLA Enforcement Engine |
|--------|-----------------|----------------------|
| Breach detection lag | Up to 14 minutes | < 10 seconds |
| Pre-breach warning | None | 50%, 80%, 95% thresholds |
| Escalation | Email only (no action) | Auto-reassign + page on-call |
| Priority adjustment | Static | Dynamic (increases as deadline approaches) |
| Timer cancellation | N/A | Immediate when doc completed |
| Dashboard granularity | None | Real-time (green/yellow/red) |

### Architecture Improvement

```
V1:  Cron (15 min) → Scan all docs → Email if breached (reactive)

V2:  Doc queued → Schedule 4 timers in Redis Sorted Set
     Poller (10s) → Fire due timers → Bump priority / Notify / Reassign / Page
     Doc completed → Cancel all timers
     Dashboard → Real-time SLA health from Redis
```

---

## Deep Dive 4: Review Workflow State Machine & Audit Trail

### The Problem

V1 uses free-form `UPDATE` on the `status` column:
- Can approve a cancelled document (invalid transition)
- Two reviewers can approve the same document simultaneously (race condition)
- Previous status overwritten — no history of transitions
- Regulators require: "Who changed what, when, and why?"

### Naive Approach

```python
# No state validation — any transition allowed
def approve_document(doc_id, reviewer_id):
    db.execute("UPDATE documents SET status = 'APPROVED' WHERE id = %s", doc_id)
    # Oops: What if status was already CANCELLED?
    # Oops: What if another reviewer just rejected it?
```

### Optimized: Explicit State Machine + Immutable Audit Log

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    DOCUMENT REVIEW STATE MACHINE                             │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                    ┌──────────────┐                                         │
│                    │  PENDING_    │                                         │
│          ┌────────►│  UPLOAD      │                                         │
│          │         └──────┬───────┘                                         │
│    (new doc               │ upload confirmed                                │
│     created)              ▼                                                 │
│                    ┌──────────────┐                                         │
│                    │   QUEUED     │◄──────────────────────┐                │
│                    └──────┬───────┘                       │                │
│                           │ reviewer assigned             │                │
│                           ▼                               │                │
│                    ┌──────────────┐                       │                │
│                    │   ASSIGNED   │──────────┐            │                │
│                    └──────┬───────┘          │            │                │
│                           │ reviewer opens   │ reassign   │                │
│                           ▼                  │ (→QUEUED)  │                │
│                    ┌──────────────┐          │            │                │
│              ┌────►│  IN_REVIEW   │◄─────────┘            │                │
│              │     └──┬───┬───┬───┘                       │                │
│              │        │   │   │                            │                │
│    (new ver  │        │   │   │                            │                │
│     uploaded)│        │   │   │                            │                │
│              │        ▼   │   ▼                            │                │
│         ┌────────┐    │   │  ┌──────────────┐            │                │
│         │ INFO_  │    │   │  │  REJECTED    │            │                │
│         │REQUESTED│◄──┘   │  │  (with reason)│            │                │
│         └────┬───┘        │  └──────────────┘            │                │
│              │            │                               │                │
│              │ customer   ▼                               │                │
│              │ re-uploads                                 │                │
│              └────────────────────────────────────────────┘                │
│                           │                                                │
│                           ▼                                                │
│                    ┌──────────────┐                                        │
│                    │  APPROVED    │                                        │
│                    └──────────────┘                                        │
│                                                                            │
│  From ANY state:                                                          │
│  ────────► CANCELLED (by customer or admin)                               │
│                                                                            │
└────────────────────────────────────────────────────────────────────────────┘
```

### State Machine Implementation

```python
from enum import Enum
from typing import Optional

class DocStatus(Enum):
    PENDING_UPLOAD = "PENDING_UPLOAD"
    QUEUED = "QUEUED"
    ASSIGNED = "ASSIGNED"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    INFO_REQUESTED = "INFO_REQUESTED"
    CANCELLED = "CANCELLED"

# Valid transitions: from_status → set of allowed to_statuses
VALID_TRANSITIONS = {
    DocStatus.PENDING_UPLOAD: {DocStatus.QUEUED, DocStatus.CANCELLED},
    DocStatus.QUEUED:         {DocStatus.ASSIGNED, DocStatus.CANCELLED},
    DocStatus.ASSIGNED:       {DocStatus.IN_REVIEW, DocStatus.QUEUED, DocStatus.CANCELLED},
    DocStatus.IN_REVIEW:      {DocStatus.APPROVED, DocStatus.REJECTED,
                               DocStatus.INFO_REQUESTED, DocStatus.CANCELLED},
    DocStatus.INFO_REQUESTED: {DocStatus.IN_REVIEW, DocStatus.CANCELLED},
    DocStatus.APPROVED:       set(),  # Terminal state
    DocStatus.REJECTED:       set(),  # Terminal state
    DocStatus.CANCELLED:      set(),  # Terminal state
}

class DocumentStateMachine:

    def transition(self, document_id: str, new_status: DocStatus,
                   actor_id: str, actor_type: str,
                   metadata: dict = None) -> Document:
        """
        Atomically transition document status with validation and audit logging.
        Uses optimistic locking to prevent race conditions.
        """

        # 1. Load current state with row-level lock
        doc = db.query_with_lock("""
            SELECT * FROM documents WHERE document_id = %s FOR UPDATE
        """, document_id)

        current_status = DocStatus(doc.status)

        # 2. Validate transition
        if new_status not in VALID_TRANSITIONS[current_status]:
            raise InvalidStateTransition(
                f"Cannot transition from {current_status} to {new_status}. "
                f"Valid transitions: {VALID_TRANSITIONS[current_status]}"
            )

        # 3. Apply transition
        now = datetime.utcnow()
        updates = {"status": new_status.value, "updated_at": now}

        if new_status == DocStatus.IN_REVIEW:
            updates["review_started_at"] = now
        elif new_status in (DocStatus.APPROVED, DocStatus.REJECTED):
            updates["review_completed_at"] = now

        db.execute("""
            UPDATE documents SET status = %(status)s, updated_at = %(updated_at)s,
                review_started_at = COALESCE(%(review_started_at)s, review_started_at),
                review_completed_at = COALESCE(%(review_completed_at)s, review_completed_at)
            WHERE document_id = %(document_id)s
        """, {**updates, "document_id": document_id})

        # 4. Write immutable audit event (APPEND-ONLY — never updated/deleted)
        audit_event = {
            "event_id": str(uuid4()),
            "document_id": document_id,
            "actor_id": actor_id,
            "actor_type": actor_type,
            "event_type": new_status.value,
            "from_status": current_status.value,
            "to_status": new_status.value,
            "metadata": metadata or {},
            "created_at": now,
        }
        db.execute("""
            INSERT INTO audit_events (event_id, document_id, actor_id, actor_type,
                event_type, metadata, created_at)
            VALUES (%(event_id)s, %(document_id)s, %(actor_id)s, %(actor_type)s,
                %(event_type)s, %(metadata)s, %(created_at)s)
        """, audit_event)

        # 5. Emit event for downstream consumers (notifications, SLA, analytics)
        kafka.produce("document-events", {
            "event_type": f"document.{new_status.value.lower()}",
            "document_id": document_id,
            "from_status": current_status.value,
            "to_status": new_status.value,
            "actor_id": actor_id,
            "timestamp": now.isoformat(),
        })

        # 6. Cancel SLA timers if terminal state
        if new_status in (DocStatus.APPROVED, DocStatus.REJECTED, DocStatus.CANCELLED):
            SLAEnforcer().cancel_timers(document_id)

        return db.get_document(document_id)
```

### Audit Trail as Append-Only Event Store

```sql
-- Immutable audit_events table — NO UPDATE or DELETE allowed
CREATE TABLE audit_events (
    event_id    UUID PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES documents(document_id),
    actor_id    UUID NOT NULL,
    actor_type  VARCHAR(20) NOT NULL,  -- 'CUSTOMER', 'REVIEWER', 'SYSTEM'
    event_type  VARCHAR(50) NOT NULL,
    metadata    JSONB DEFAULT '{}',
    created_at  TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Prevent updates and deletes (compliance requirement)
CREATE RULE no_update_audit AS ON UPDATE TO audit_events DO INSTEAD NOTHING;
CREATE RULE no_delete_audit AS ON DELETE TO audit_events DO INSTEAD NOTHING;

-- Index for fast timeline queries
CREATE INDEX idx_audit_events_document ON audit_events(document_id, created_at);
```

### Performance Comparison

| Metric | V1 (Free-form UPDATE) | State Machine + Audit Log |
|--------|----------------------|--------------------------|
| Invalid transitions | Possible (any → any) | Rejected with clear error |
| Race conditions | Two reviewers can approve | FOR UPDATE lock prevents |
| Audit completeness | None (overwritten) | Every transition recorded |
| Compliance readiness | Fail | Full immutable trail |
| Debugging | "Why is this REJECTED?" → unknown | Full timeline: who, what, when |
| Rollback analysis | Impossible | Replay events to reconstruct state |

### Architecture Improvement

```
V1:  API → UPDATE status = 'APPROVED' (no validation, no history)

V2:  API → StateMachine.transition()
           │
           ├─→ Validate (is this transition allowed?)
           ├─→ Atomic UPDATE with row lock (prevent race conditions)
           ├─→ INSERT into audit_events (immutable, append-only)
           ├─→ Kafka event (for notifications, SLA, analytics)
           └─→ Cancel SLA timers if terminal state
```

---

## Deep Dive 5: Real-Time Status & Notification System

### The Problem

V1 sends notifications synchronously in the request path:
- Upload blocked while email sends (1-3 seconds)
- Email failure = upload failure (coupling)
- Customer has to manually refresh to see status changes
- No webhook support for programmatic integrations
- No notification preferences (everything via email)

### Naive Approach

```python
# Synchronous: upload waits for email to send
def upload_document(file, metadata):
    doc = save_to_db(file, metadata)
    send_email(reviewer.email, "New doc assigned")  # Blocks 1-3 seconds
    send_email(customer.email, "Doc received")       # Blocks 1-3 seconds
    return doc  # Customer waited 2-6 seconds for emails they don't see
```

### Optimized: Event-Driven Notification with Multi-Channel Delivery

```
┌────────────────────────────────────────────────────────────────────────────┐
│               EVENT-DRIVEN NOTIFICATION SYSTEM                              │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Any state change in the system produces a Kafka event:                    │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Kafka Topic: document-events                                 │          │
│  │                                                              │          │
│  │  {event_type: "document.approved",                           │          │
│  │   document_id: "doc_001",                                    │          │
│  │   company_id: "cmp_acme",                                    │          │
│  │   actor_id: "rev_alice",                                     │          │
│  │   timestamp: "2024-06-21T10:30:00Z"}                        │          │
│  └────────────────────┬─────────────────────────────────────────┘          │
│                       │                                                     │
│          ┌────────────┼────────────┬────────────┬───────────┐              │
│          ▼            ▼            ▼            ▼           ▼              │
│  ┌────────────┐ ┌──────────┐ ┌──────────┐ ┌─────────┐ ┌─────────┐       │
│  │  Email     │ │ WebSocket│ │ Webhook  │ │ In-App  │ │  Slack  │        │
│  │  Worker    │ │ Pusher   │ │ Delivery │ │ Notif   │ │ Bot     │        │
│  │            │ │          │ │          │ │         │ │         │        │
│  │ Send via   │ │ Push to  │ │ POST to  │ │ Store   │ │ Post to │        │
│  │ SES/       │ │ customer │ │ customer │ │ in DB   │ │ channel │        │
│  │ SendGrid   │ │ browser  │ │ webhook  │ │ for     │ │         │        │
│  │            │ │ session  │ │ URL      │ │ portal  │ │         │        │
│  └────────────┘ └──────────┘ └──────────┘ └─────────┘ └─────────┘       │
│                                                                             │
│  Each consumer is independent — email failure doesn't affect webhooks.     │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### WebSocket for Real-Time Customer Status

```python
# Server-side: push status updates to connected customers
class StatusWebSocket:
    """
    Customers connect via WebSocket to receive real-time status updates.
    One connection per customer session.
    """

    # Redis Pub/Sub channels per company
    # Channel: status_updates:{company_id}

    async def handle_connection(self, websocket, company_id: str):
        """Stream status updates to connected customer."""
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"status_updates:{company_id}")

        try:
            async for message in pubsub.listen():
                if message['type'] == 'message':
                    await websocket.send(message['data'])
        finally:
            await pubsub.unsubscribe(f"status_updates:{company_id}")


class StatusPublisher:
    """Kafka consumer that publishes status updates to Redis Pub/Sub."""

    def process_event(self, event: dict):
        company_id = event['company_id']
        document_id = event['document_id']

        # Build customer-facing status update
        update = {
            "type": "document_status_changed",
            "document_id": document_id,
            "new_status": event['to_status'],
            "message": self._human_readable(event),
            "timestamp": event['timestamp']
        }

        # Publish to Redis Pub/Sub (WebSocket consumers pick it up)
        redis.publish(f"status_updates:{company_id}", json.dumps(update))

        # Also update the status cache (for API polling fallback)
        redis.hset(f"doc_status:{document_id}", mapping={
            "status": event['to_status'],
            "updated_at": event['timestamp'],
            "message": update['message']
        })
        redis.expire(f"doc_status:{document_id}", 86400)  # 24h TTL

    def _human_readable(self, event: dict) -> str:
        messages = {
            'QUEUED': 'Your document has been received and is in the review queue.',
            'ASSIGNED': 'Your document has been assigned to a reviewer.',
            'IN_REVIEW': 'Your document is currently being reviewed.',
            'APPROVED': 'Your document has been approved!',
            'REJECTED': 'Your document requires attention. Please check the details.',
            'INFO_REQUESTED': 'Additional information is needed for your document.',
        }
        return messages.get(event.get('to_status'), 'Document status updated.')
```

### Webhook Delivery with Retry

```python
class WebhookDelivery:
    """Reliable webhook delivery to customer systems."""

    MAX_RETRIES = 5
    BACKOFF_BASE = 2  # 2, 4, 8, 16, 32 seconds

    async def deliver(self, event: dict):
        company = db.get_company(event['company_id'])
        if not company.webhook_url:
            return

        payload = {
            "event_type": f"document.{event['to_status'].lower()}",
            "document_id": event['document_id'],
            "new_status": event['to_status'],
            "timestamp": event['timestamp'],
            "details": event.get('metadata', {})
        }

        # Sign the payload (HMAC-SHA256) so customer can verify authenticity
        signature = hmac.new(
            company.webhook_secret.encode(),
            json.dumps(payload).encode(),
            hashlib.sha256
        ).hexdigest()

        for attempt in range(self.MAX_RETRIES):
            try:
                response = await aiohttp.post(
                    company.webhook_url,
                    json=payload,
                    headers={
                        "X-Rippling-Signature": signature,
                        "X-Rippling-Event": payload['event_type'],
                        "X-Rippling-Delivery-Attempt": str(attempt + 1)
                    },
                    timeout=aiohttp.ClientTimeout(total=10)
                )
                if response.status < 300:
                    return  # Success
                elif response.status >= 400 and response.status < 500:
                    return  # Client error — don't retry (their problem)
            except Exception:
                pass

            # Exponential backoff
            await asyncio.sleep(self.BACKOFF_BASE ** attempt)

        # All retries failed — log to dead letter queue
        kafka.produce("webhook-dlq", {**payload, "webhook_url": company.webhook_url})
```

### Notification Preferences

```python
# Each company configures which channels they want for which events
NOTIFICATION_RULES = {
    'document.approved':       ['email', 'webhook', 'in_app'],
    'document.rejected':       ['email', 'webhook', 'in_app', 'slack'],
    'document.info_requested': ['email', 'webhook', 'in_app'],
    'document.sla_warning':    ['email', 'slack'],  # Internal only
    'document.sla_breached':   ['email', 'slack', 'pager'],  # Internal only
    'document.assigned':       ['in_app'],  # Reviewer only
}
```

### Performance Comparison

| Metric | V1 (Sync Email) | Event-Driven Multi-Channel |
|--------|-----------------|---------------------------|
| Upload latency impact | +2-6s (email in path) | 0ms (fully async) |
| Email failure impact | Upload fails | Zero (decoupled) |
| Status update delivery | Manual refresh | < 1s (WebSocket push) |
| Webhook support | None | Reliable with retry + signing |
| Notification channels | Email only | Email, WebSocket, webhook, in-app, Slack |
| Channel failure isolation | All-or-nothing | Each channel independent |

### Architecture Improvement

```
V1:  API → Send Email (blocks 2-6s) → Return Response

V2:  API → Return Response immediately
     │
     └─→ Kafka (document-events)
              │
              ├─→ Email Worker (async, SES)
              ├─→ WebSocket Pusher (Redis Pub/Sub → client)
              ├─→ Webhook Delivery (with retry + HMAC signing)
              ├─→ In-App Notification (store in DB)
              └─→ Slack Bot (for internal alerts)
```

---

## Summary: All Deep Dives Impact

```
┌─────────────────────────┬──────────────────────┬──────────────────────┐
│      Deep Dive          │    Problem Solved    │    Key Metric        │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 1. File Upload          │ API OOM on uploads   │ 50 MB RAM → 1 KB    │
│    & Storage            │ BLOB in DB           │ DB: 37 TB → 37 GB   │
│                         │                      │ Cost: 10x cheaper    │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 2. Smart Assignment     │ Skill-blind round-   │ SLA breach:          │
│    & Priority Queue     │ robin, FIFO queue    │ 15% → < 2%          │
│                         │                      │ Skill match: > 95%   │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 3. SLA Enforcement      │ 15-min cron, post-   │ Detection: 14 min → │
│                         │ breach detection     │ 10 seconds           │
│                         │ only                 │ 4-stage escalation   │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 4. State Machine        │ Invalid transitions  │ Zero invalid states  │
│    & Audit Trail        │ No audit history     │ Full immutable trail │
│                         │ Race conditions      │ SOC 2 compliant      │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 5. Real-Time Status     │ Sync notifications   │ Upload: -6s latency  │
│    & Notifications      │ Manual refresh       │ Status: < 1s push    │
│                         │ Email only           │ 5 channels           │
└─────────────────────────┴──────────────────────┴──────────────────────┘
```

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
