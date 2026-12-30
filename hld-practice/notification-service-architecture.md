# Distributed Notification Service Architecture

High-throughput, at-least-once delivery system with channel & priority isolation, idempotency, delayed retry orchestration, and webhook-based delivery tracking.

> **Note for GitHub:** Save the generated architecture diagram image in your repository (e.g., `./assets/architecture-diagram.png`) and update the image path below.

![Distributed Notification Service Architecture](./assets/architecture-diagram.png)

---

## Table of Contents

1. [PostgreSQL Database Schema](#1-postgresql-database-schema)
2. [Redis Key Design](#2-redis-key-design)
3. [Kafka Topic Topology](#3-kafka-topic-topology)
4. [Ingestion API Contract](#4-ingestion-api-contract)
5. [Task State Machine](#5-task-state-machine)
6. [Architecture Deep-Dive FAQs](#6-architecture-deep-dive-faqs)

---

## 1. PostgreSQL Database Schema

### A. User Preferences Table (`user_preferences`)
Changes to this table are streamed in real time via **CDC (Debezium)** into Redis so Stage 1 workers never hammer Postgres on the hot path.

```sql
CREATE TABLE user_preferences (
    user_id            UUID PRIMARY KEY,
    email_enabled      BOOLEAN NOT NULL DEFAULT TRUE,
    sms_enabled        BOOLEAN NOT NULL DEFAULT TRUE,
    push_enabled       BOOLEAN NOT NULL DEFAULT TRUE,
    marketing_opt_in   BOOLEAN NOT NULL DEFAULT FALSE,
    quiet_hours_start  TIME,                 -- e.g., '22:00:00'
    quiet_hours_end    TIME,                 -- e.g., '08:00:00'
    timezone           VARCHAR(50) NOT NULL DEFAULT 'UTC',
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

### B. Delivery Tasks Table (`notification_delivery_tasks`)
Horizontally sharded (e.g., Citus/Postgres sharding) and **range-partitioned by `created_at` (daily/weekly)** so partitions older than 30–90 days can be instantly dropped and archived to S3.

```sql
CREATE TABLE notification_delivery_tasks (
    id                  BIGSERIAL,
    idempotency_key     VARCHAR(128) NOT NULL,  -- e.g., "{event_id}:{user_id}:{channel}"
    event_id            UUID NOT NULL,
    user_id             UUID NOT NULL,
    channel             VARCHAR(16) NOT NULL,   -- 'SMS', 'EMAIL', 'PUSH'
    priority            VARCHAR(16) NOT NULL,   -- 'HIGH', 'BULK'
    status              VARCHAR(24) NOT NULL,   -- 'IN_PROGRESS', 'SENT', 'DELIVERED', 'FAILED_4XX', 'FAILED_DLQ', 'SUPPRESSED'
    locked_until        TIMESTAMPTZ,            -- Lease expiration timestamp for crash recovery
    retry_count         SMALLINT NOT NULL DEFAULT 0,
    provider_name       VARCHAR(32),            -- 'TWILIO_VIP', 'TWILIO_BULK', 'SENDGRID', 'FCM'
    provider_message_id VARCHAR(128),           -- Used to correlate incoming vendor webhooks
    error_code          VARCHAR(32),            -- e.g., '400_INVALID_PHONE', '503_TIMEOUT'
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (idempotency_key, created_at)   -- Partition key included in PK
) PARTITION BY RANGE (created_at);

-- Fast lookup for incoming vendor webhooks (Twilio/SendGrid delivery receipts)
CREATE INDEX idx_tasks_provider_msg_id
    ON notification_delivery_tasks (provider_message_id)
    WHERE provider_message_id IS NOT NULL;

-- Partial index for the Background Sweeper Job (tiny index, ultra-fast scan)
CREATE INDEX idx_tasks_expired_leases
    ON notification_delivery_tasks (locked_until)
    WHERE status = 'IN_PROGRESS';
```

---

## 2. Redis Key Design

| Purpose | Key Pattern | Data Type | TTL |
| :--- | :--- | :--- | :--- |
| **User Preferences (CDC)** | `prefs:{user_id}` | `HASH` (`sms`, `email`, `push`, `marketing`) | None (updated via CDC) |
| **Per-User Rate Limiter** | `ratelimit:{user_id}:{channel}:{category}` | `STRING` (Atomic `INCR`) | 24 hours |
| **Hot Deduplication Cache** | `dedupe:{idempotency_key}` | `STRING` (`1`) | 24 hours |

---

## 3. Kafka Topic Topology

| Topic Name | Partition Key | Consumers | Purpose |
| :--- | :--- | :--- | :--- |
| `raw-events-topic` | `user_id` | Stage 1 Routing Workers | Buffers incoming API traffic; keeps ingestion thin. |
| `sms-high`, `email-high`, `push-high` | `user_id` | VIP Delivery Workers | Transactional alerts (OTPs, fraud); isolated from bulk blasts. |
| `sms-bulk`, `email-bulk`, `push-bulk` | `user_id` | Bulk Delivery Workers | Marketing campaigns; routed to separate vendor sub-accounts. |
| `{channel}-retry-1m`, `{channel}-retry-5m` | `user_id` | Delayed Retry Consumers | Non-blocking exponential backoff for `5xx` vendor blips. |
| `{channel}-dlq` | `user_id` | On-call / Replay Tool | Poison pills and messages that exhausted all retries. |
| `delivery-status-topic` | `provider_message_id` | Batch Status Updaters | Buffers vendor webhook storms before batch-updating Postgres. |

---

## 4. Ingestion API Contract

**`POST /v1/notifications`** → Returns **`202 Accepted`**

```json
{
  "event_id": "evt_9f8b7c6d-5e4a-3b2c-1d0e-9f8a7b6c5d4e",
  "user_id": "usr_12345",
  "category": "TRANSACTIONAL",
  "priority": "HIGH",
  "channels": ["SMS", "PUSH"],
  "template_id": "otp_login_v2",
  "payload": {
    "otp_code": "482910",
    "expires_in_mins": 5
  }
}
```

---

## 5. Task State Machine

1. **`IN_PROGRESS`** (`locked_until = NOW() + 60s`): Worker claims the task atomically. If the worker crashes, the **Background Sweeper** re-enqueues it once `locked_until` expires.
2. **`SENT`**: External vendor returned `200 OK` and a `provider_message_id`.
3. **`DELIVERED`**: Vendor webhook confirmed the message reached the user's device.
4. **`FAILED_4XX`**: Permanent client/data error (e.g., invalid phone number)—never retried.
5. **`FAILED_DLQ`**: Exhausted `retry-1m` and `retry-5m` after `5xx` errors; parked in DLQ.
6. **`SUPPRESSED`**: Dropped in Stage 1 due to user opt-out or per-user rate limit.

---

## 6. Architecture Deep-Dive FAQs

### 1. Why use separate Kafka topics per channel (`sms`, `email`, `push`) instead of one topic with one partition per channel?
In Kafka, a single partition can only be consumed by **one worker** within a consumer group at a time. Putting all SMS traffic into a single partition caps you at one SMS worker total. Using a dedicated topic per channel—each with multiple partitions keyed by `user_id`—lets you scale SMS, Email, and Push worker pools independently based on channel load.

### 2. Why does hashing event metadata with a timestamp fail for deduplication?
If an upstream client times out and retries the exact same request 2 seconds later, the timestamp changes—producing a completely different hash and letting the duplicate slip through. Instead, the upstream caller generates a deterministic **`idempotency_key`** (e.g., `{event_id}:{user_id}:{channel}`), which is enforced via a unique constraint in Postgres (and cached in Redis for 24 hours for fast lookups).

### 3. How do we prevent a notification from getting stuck in `IN_PROGRESS` forever if a worker crashes?
We use the **Lease Pattern** paired with a **Background Sweeper**:
* When a worker claims a task, it sets `status = 'IN_PROGRESS'` and `locked_until = NOW() + 60s`.
* If the worker crashes before calling Twilio/SendGrid, the lease expires after 60 seconds.
* Either Kafka redelivers the message and another worker atomically steals the expired lease (`WHERE status = 'IN_PROGRESS' AND locked_until < NOW()`), or a lightweight **Background Sweeper** scans the partial index for expired leases and re-publishes them to Kafka.

### 4. How do we implement delayed retries in Kafka without blocking the partition or triggering rebalance storms?
Never call `Thread.sleep()` inside a Kafka worker—it stalls every message behind it and exceeds `max.poll.interval.ms`. Instead:
* **4xx errors** (e.g., invalid phone number) are marked `FAILED_4XX` immediately and never retried.
* **5xx errors** (transient vendor blips) are immediately published to dedicated **Delayed Retry Topics** (`retry-1m` → `retry-5m` → `dlq`) with a `retry_at` header, and the main topic offset is committed right away.
* For full vendor outages, a **Circuit Breaker** pauses consumption on that channel's workers and periodically probes with a single test request before resuming.

### 5. How do we keep User Preference lookups fast without serving stale data?
Stage 1 workers read preferences from **Redis** (`prefs:{user_id}`) instead of hitting Postgres on every event. To avoid the dual-write problem and stale caches when a user opts out, **real-time CDC** (e.g., Debezium reading Postgres WAL) streams preference updates directly into Redis.

### 6. How do we stop a 5-million-message Black Friday blast from delaying a user's 2FA OTP?
Simply adding more partitions doesn't help—marketing messages still queue ahead of OTPs in every partition and burn through your vendor API quota. We isolate them at two layers:
* **Internal:** Separate Kafka topics and dedicated worker pools (`sms-high` vs. `sms-bulk`).
* **External:** Separate vendor sub-accounts / IP pools (VIP account for transactional OTPs, Bulk account for marketing). This isolates rate limits and protects your transactional sender reputation from spam reports.

### 7. How do we stop the Delivery Tasks database from hitting billions of rows and slowing down?
Combine three layers:
* **Horizontal Sharding** (by `idempotency_key`) to scale write throughput.
* **Time-Based Partitioning** (daily/weekly partitions on `created_at`) so partitions older than 30–90 days can be instantly `DROP`ped and archived to S3 without expensive `DELETE` queries.
* **24-hour Redis Cache** for hot deduplication lookups.

### 8. How do we protect a user if a buggy upstream service fires 100 marketing events with different idempotency keys?
Stage 1 workers enforce a **Per-User Rate Limiter** in Redis using an atomic counter (`INCR` on `ratelimit:{user_id}:{channel}:{category}` with a 24-hour TTL). If the user exceeds the limit (e.g., 3 marketing messages/day), the event is marked `SUPPRESSED` and dropped before reaching Stage 2. `HIGH` priority transactional alerts (OTPs, fraud alerts) always bypass this limiter.

### 9. A `200 OK` from Twilio/SendGrid only means they accepted the request. How do we track actual delivery without DDoSing our own DB?
External vendors send **Webhooks** (delivery receipts) once the carrier/device confirms delivery. To survive webhook storms after a 5M marketing blast, our Webhook Ingestion Service verifies the vendor's HMAC signature and pushes the event straight into Kafka (`delivery-status-topic`). Downstream workers then **batch-update** `notification_delivery_tasks` to `DELIVERED` or `FAILED` using `provider_message_id`.
