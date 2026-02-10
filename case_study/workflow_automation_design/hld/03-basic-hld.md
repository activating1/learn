# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](./02-api-design.md) | [Next: Deep Dives →](./04-deep-dives.md)

---

## Overview

This document presents the **initial, straightforward architecture** for the Workflow Automation Platform. We intentionally start with a simple design to clearly identify its limitations and set up the "why we need to improve" narrative for the deep dives.

---

## V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                     WORKFLOW AUTOMATION PLATFORM - V1 (NAIVE) ARCHITECTURE                   │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

                                    ┌─────────────────────┐
                                    │   EXTERNAL APPS     │
                                    │ (Slack, Salesforce) │
                                    └──────────┬──────────┘
                                               │
                                               │ Webhooks / API Calls
                                               │
                                               ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                      LOAD BALANCER                                           │
│                                     (Single Region)                                          │
└──────────────────────────────────────────┬──────────────────────────────────────────────────┘
                                           │
                    ┌──────────────────────┼──────────────────────┐
                    ▼                      ▼                      ▼
          ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
          │   API Server    │    │   API Server    │    │   API Server    │
          │   (Monolith)    │    │   (Monolith)    │    │   (Monolith)    │
          │                 │    │                 │    │                 │
          │ - Webhook Handler│   │ - Webhook Handler│   │ - Webhook Handler│
          │ - Workflow CRUD │    │ - Workflow CRUD │    │ - Workflow CRUD │
          │ - Execution     │    │ - Execution     │    │ - Execution     │
          │   Engine        │    │   Engine        │    │   Engine        │
          │ - Polling Jobs  │    │ - Polling Jobs  │    │ - Polling Jobs  │
          └────────┬────────┘    └────────┬────────┘    └────────┬────────┘
                   │                      │                      │
                   └──────────────────────┼──────────────────────┘
                                          │
                   ┌──────────────────────┼──────────────────────┐
                   │                      │                      │
                   ▼                      ▼                      ▼
         ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
         │                 │    │                 │    │                 │
         │   PostgreSQL    │    │   PostgreSQL    │    │     Redis       │
         │    (Primary)    │◀──▶│    (Replica)    │    │    (Cache)      │
         │                 │    │   (Read Only)   │    │                 │
         │ - Workflows     │    │                 │    │ - Sessions      │
         │ - Connections   │    │                 │    │ - Rate Limits   │
         │ - Executions    │    │                 │    │ - Dedup Keys    │
         │ - History       │    │                 │    │                 │
         └─────────────────┘    └─────────────────┘    └─────────────────┘


┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                                   SCHEDULED JOBS (CRON)                                      │
│                                                                                              │
│   ┌─────────────────────┐    ┌─────────────────────┐    ┌─────────────────────┐            │
│   │  Polling Scheduler  │    │  Scheduled Trigger  │    │   Cleanup Job       │            │
│   │  (Every 1 min)      │    │  (Every 1 min)      │    │   (Daily)           │            │
│   │                     │    │                     │    │                     │            │
│   │  Check all polling  │    │  Find workflows due │    │  Archive old        │            │
│   │  workflows for new  │    │  to run, execute    │    │  executions         │            │
│   │  data               │    │  them               │    │                     │            │
│   └─────────────────────┘    └─────────────────────┘    └─────────────────────┘            │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘


TRAFFIC FLOWS:
──────────────

1. Webhook Trigger:
   External App ──▶ LB ──▶ API Server ──▶ Execute Workflow (sync) ──▶ Call External APIs ──▶ Save to DB

2. Polling Trigger:
   Cron Job ──▶ API Server ──▶ Poll External App ──▶ If new data ──▶ Execute Workflow

3. Scheduled Trigger:
   Cron Job ──▶ Find due workflows ──▶ Execute each one

4. Manual Trigger:
   User API Call ──▶ LB ──▶ API Server ──▶ Execute Workflow (sync)
```

---

## Component Responsibilities

| Component | Responsibility | Technology | Instance Count |
|-----------|----------------|------------|----------------|
| **Load Balancer** | Distribute traffic, SSL termination | Nginx/HAProxy | 2 (HA) |
| **API Server** | Handle all requests, execute workflows | Node.js/Express | 5 |
| **PostgreSQL Primary** | Store all data, handle writes | PostgreSQL 15 | 1 |
| **PostgreSQL Replica** | Handle read queries | PostgreSQL 15 | 1 |
| **Redis** | Cache, sessions, rate limiting | Redis 7 | 1 |
| **Polling Scheduler** | Poll external apps for new data | Python cron | 1 |
| **Schedule Executor** | Execute scheduled workflows | Python cron | 1 |
| **Cleanup Job** | Archive old execution history | Python cron | 1 |

---

## Database Schema (V1)

```sql
-- Organizations Table
CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    plan VARCHAR(50) DEFAULT 'free',
    settings JSONB DEFAULT '{}',
    limits JSONB DEFAULT '{}',
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Connections Table (Encrypted Credentials)
CREATE TABLE connections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id UUID NOT NULL REFERENCES organizations(id),
    connector_id VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    credentials BYTEA NOT NULL,  -- Encrypted
    metadata JSONB DEFAULT '{}',
    status VARCHAR(20) DEFAULT 'active',
    expires_at TIMESTAMPTZ,
    last_used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_connections_org ON connections(org_id);

-- Workflows Table
CREATE TABLE workflows (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id UUID NOT NULL REFERENCES organizations(id),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    status VARCHAR(20) DEFAULT 'draft',
    version INTEGER DEFAULT 1,
    trigger JSONB NOT NULL,
    steps JSONB NOT NULL,
    error_handling JSONB DEFAULT '{}',
    settings JSONB DEFAULT '{}',
    webhook_secret VARCHAR(64),
    created_by UUID,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_workflows_org ON workflows(org_id);
CREATE INDEX idx_workflows_status ON workflows(status);

-- Workflow Versions Table
CREATE TABLE workflow_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id UUID NOT NULL REFERENCES workflows(id),
    version INTEGER NOT NULL,
    trigger JSONB NOT NULL,
    steps JSONB NOT NULL,
    error_handling JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(workflow_id, version)
);

-- Trigger Subscriptions Table
CREATE TABLE trigger_subscriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id UUID NOT NULL REFERENCES workflows(id),
    trigger_type VARCHAR(50) NOT NULL,
    connector_id VARCHAR(100),
    connection_id UUID REFERENCES connections(id),
    external_id VARCHAR(255),
    webhook_url TEXT,
    schedule VARCHAR(100),
    polling_config JSONB,
    status VARCHAR(20) DEFAULT 'active',
    last_triggered_at TIMESTAMPTZ,
    next_poll_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_subscriptions_workflow ON trigger_subscriptions(workflow_id);
CREATE INDEX idx_subscriptions_next_poll ON trigger_subscriptions(next_poll_at) 
    WHERE trigger_type = 'polling';

-- Executions Table
CREATE TABLE executions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id UUID NOT NULL REFERENCES workflows(id),
    workflow_version INTEGER NOT NULL,
    org_id UUID NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    trigger_type VARCHAR(50),
    trigger_data JSONB,
    context JSONB DEFAULT '{}',
    current_step_id VARCHAR(100),
    steps JSONB DEFAULT '[]',
    error JSONB,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    duration_ms INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_executions_workflow ON executions(workflow_id);
CREATE INDEX idx_executions_org ON executions(org_id);
CREATE INDEX idx_executions_status ON executions(status);
CREATE INDEX idx_executions_started ON executions(started_at);
```

---

## Request Flow Walkthrough

### Flow 1: Webhook Trigger → Workflow Execution

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              WEBHOOK TRIGGER FLOW (V1)                                       │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

  External      Load         API           PostgreSQL        External
    App        Balancer     Server                           APIs (Slack, etc)
     │           │            │               │                   │
     │  POST /hooks/wf/123    │               │                   │
     │──────────────────────▶ │               │                   │
     │           │            │               │                   │
     │           │  Forward   │               │                   │
     │           │───────────▶│               │                   │
     │           │            │               │                   │
     │           │            │  Load Workflow│                   │
     │           │            │──────────────▶│                   │
     │           │            │               │                   │
     │           │            │◀──────────────│                   │
     │           │            │               │                   │
     │           │            │  Load Connections                 │
     │           │            │──────────────▶│                   │
     │           │            │               │                   │
     │           │            │◀──────────────│                   │
     │           │            │               │                   │
     │           │            │  Create Execution                 │
     │           │            │──────────────▶│                   │
     │           │            │               │                   │
     │           │            │◀──────────────│                   │
     │           │            │               │                   │
     │           │            │  ┌─────────────────────────────┐  │
     │           │            │  │ EXECUTE STEPS (SYNCHRONOUS) │  │
     │           │            │  └─────────────────────────────┘  │
     │           │            │               │                   │
     │           │            │  Step 1: Transform Data          │
     │           │            │  (in-memory, ~5ms)               │
     │           │            │               │                   │
     │           │            │  Step 2: Call Slack API          │
     │           │            │───────────────────────────────────▶│
     │           │            │               │                   │
     │           │            │               │   ⏱️ 500-2000ms   │
     │           │            │◀───────────────────────────────────│
     │           │            │               │                   │
     │           │            │  Step 3: Call Salesforce         │
     │           │            │───────────────────────────────────▶│
     │           │            │               │                   │
     │           │            │               │   ⏱️ 300-1500ms   │
     │           │            │◀───────────────────────────────────│
     │           │            │               │                   │
     │           │            │  Save Execution Results          │
     │           │            │──────────────▶│                   │
     │           │            │               │                   │
     │           │            │◀──────────────│                   │
     │           │            │               │                   │
     │  200 OK   │◀───────────│               │                   │
     │◀──────────│            │               │                   │
     │           │            │               │                   │

    TOTAL TIME: 2-5 seconds per execution (blocking the webhook response!)
    
    ⚠️ PROBLEM: External app waits for entire workflow to complete
    ⚠️ PROBLEM: If workflow takes >30 seconds, webhook may timeout
```

**Code Example (V1 Webhook Handler):**

```javascript
// V1 - Naive Webhook Handler (PROBLEMATIC)
app.post('/hooks/wf/:workflowId/trigger/:secret', async (req, res) => {
    const { workflowId, secret } = req.params;
    const triggerData = req.body;
    
    try {
        // 1. Load workflow from database
        const workflow = await db.query(
            'SELECT * FROM workflows WHERE id = $1 AND webhook_secret = $2 AND status = $3',
            [workflowId, secret, 'active']
        );
        
        if (!workflow) {
            return res.status(404).json({ error: 'Workflow not found' });
        }
        
        // 2. Create execution record
        const execution = await db.query(`
            INSERT INTO executions 
            (workflow_id, workflow_version, org_id, status, trigger_type, trigger_data, started_at)
            VALUES ($1, $2, $3, 'running', 'webhook', $4, NOW())
            RETURNING id
        `, [workflowId, workflow.version, workflow.org_id, triggerData]);
        
        // 3. Execute workflow steps SYNCHRONOUSLY
        const context = { trigger: triggerData, steps: {} };
        const stepResults = [];
        
        for (const step of workflow.steps) {
            const stepStart = Date.now();
            
            try {
                // Execute step based on type
                let result;
                if (step.type === 'transform') {
                    result = await executeTransform(step, context);
                } else if (step.type === 'action') {
                    // Load connection credentials
                    const connection = await db.query(
                        'SELECT * FROM connections WHERE id = $1',
                        [step.connection_id]
                    );
                    
                    // Decrypt credentials
                    const credentials = decrypt(connection.credentials);
                    
                    // Call external API
                    result = await executeAction(step, context, credentials);
                    //              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                    //              This can take 500ms - 30 seconds!
                }
                
                // Store result in context for next steps
                context.steps[step.id] = result;
                
                stepResults.push({
                    step_id: step.id,
                    status: 'success',
                    duration_ms: Date.now() - stepStart,
                    output: result
                });
                
            } catch (error) {
                stepResults.push({
                    step_id: step.id,
                    status: 'failed',
                    error: error.message
                });
                throw error; // Fail the whole workflow
            }
        }
        
        // 4. Update execution with results
        await db.query(`
            UPDATE executions 
            SET status = 'success', steps = $1, completed_at = NOW(), 
                duration_ms = EXTRACT(EPOCH FROM (NOW() - started_at)) * 1000
            WHERE id = $2
        `, [JSON.stringify(stepResults), execution.id]);
        
        // 5. Return success AFTER all steps complete
        res.status(200).json({
            execution_id: execution.id,
            status: 'success'
        });
        
    } catch (error) {
        console.error('Workflow execution error:', error);
        res.status(500).json({ error: 'Execution failed' });
    }
});
```

---

### Flow 2: Polling Trigger

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              POLLING TRIGGER FLOW (V1)                                       │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    Cron Job          API Server          PostgreSQL         External APIs
        │                 │                   │                   │
        │  Every 1 minute │                   │                   │
        │                 │                   │                   │
        │  Get all polling│                   │                   │
        │  subscriptions  │                   │                   │
        │────────────────▶│                   │                   │
        │                 │──────────────────▶│                   │
        │                 │                   │                   │
        │                 │◀──────────────────│                   │
        │                 │  (10,000 rows)    │                   │
        │                 │                   │                   │
        │  FOR EACH subscription:            │                   │
        │  ────────────────────────          │                   │
        │                 │                   │                   │
        │                 │  Poll External API                   │
        │                 │───────────────────────────────────────▶│
        │                 │                   │                   │
        │                 │                   │   Check for new   │
        │                 │                   │   records         │
        │                 │                   │   (200-2000ms)    │
        │                 │◀───────────────────────────────────────│
        │                 │                   │                   │
        │                 │  If new data:     │                   │
        │                 │  Execute workflow │                   │
        │                 │  (same as webhook flow)              │
        │                 │                   │                   │

    ⚠️ PROBLEM: 10,000 polling workflows × 1 poll each = 10,000 API calls per minute
    ⚠️ PROBLEM: Sequential processing takes too long
    ⚠️ PROBLEM: Cron job can overlap with next run
    ⚠️ PROBLEM: Rate limiting on external APIs
```

**Code Example (V1 Polling Job):**

```python
# V1 - Naive Polling Job (PROBLEMATIC)
import time
from datetime import datetime

def poll_all_workflows():
    # Get ALL polling subscriptions due to run
    subscriptions = db.query("""
        SELECT s.*, w.*, c.credentials
        FROM trigger_subscriptions s
        JOIN workflows w ON s.workflow_id = w.id
        JOIN connections c ON s.connection_id = c.id
        WHERE s.trigger_type = 'polling'
          AND s.status = 'active'
          AND s.next_poll_at <= NOW()
    """)
    
    print(f"Processing {len(subscriptions)} polling workflows...")  # Could be 10,000+!
    
    # Process SEQUENTIALLY (very slow!)
    for sub in subscriptions:
        try:
            # Poll external API
            connector = get_connector(sub.connector_id)
            new_records = connector.poll(
                credentials=decrypt(sub.credentials),
                config=sub.polling_config,
                last_poll=sub.last_triggered_at
            )
            
            # For each new record, execute workflow
            for record in new_records:
                execute_workflow(sub.workflow_id, record)  # Synchronous!
            
            # Update next poll time
            db.execute("""
                UPDATE trigger_subscriptions 
                SET next_poll_at = NOW() + INTERVAL '5 minutes',
                    last_triggered_at = NOW()
                WHERE id = %s
            """, [sub.id])
            
        except Exception as e:
            print(f"Error polling {sub.id}: {e}")
            # Continue to next (no proper error handling)
    
    print(f"Completed in {time.time() - start}s")

# Run every minute via cron
# 0 * * * * * python poll_job.py
```

---

### Flow 3: Query Execution History

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              EXECUTION HISTORY QUERY (V1)                                    │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

   Dashboard          API Server          PostgreSQL
      │                  │                    │
      │  GET /executions?workflow_id=wf_123&limit=100
      │─────────────────▶│                    │
      │                  │                    │
      │                  │  SELECT * FROM executions
      │                  │  WHERE workflow_id = ...
      │                  │  ORDER BY started_at DESC
      │                  │  LIMIT 100
      │                  │────────────────────▶│
      │                  │                    │
      │                  │                    │ ⏱️ Scanning millions
      │                  │                    │    of rows...
      │                  │                    │    5-30 seconds!
      │                  │                    │
      │                  │◀────────────────────│
      │                  │                    │
      │◀─────────────────│                    │
      │                  │                    │

    ⚠️ PROBLEM: Execution table has billions of rows
    ⚠️ PROBLEM: Even with index, pagination is slow
    ⚠️ PROBLEM: JSONB steps column is huge
```

---

## 🚨 Problems with V1 Architecture

### Problem Summary Table

| # | Problem | Impact | Severity |
|---|---------|--------|----------|
| P1 | **Synchronous Execution** | Webhook timeouts, blocked responses | 🔴 Critical |
| P2 | **No Work Queue** | Can't handle load spikes, no retry | 🔴 Critical |
| P3 | **Sequential Polling** | Can't scale polling workflows | 🔴 Critical |
| P4 | **Single Execution Engine** | No parallelism, resource contention | 🔴 Critical |
| P5 | **No Exactly-Once Guarantee** | Duplicate executions on retry | 🟠 High |
| P6 | **Monolithic Design** | Can't scale components independently | 🟠 High |
| P7 | **Execution History Bloat** | Slow queries, high storage cost | 🟠 High |
| P8 | **No Circuit Breaker** | Cascade failures when external API down | 🟠 High |
| P9 | **Single Region** | High latency for global customers | 🟠 High |
| P10 | **Credential Hot-Loading** | Security risk, no caching | 🟡 Medium |
| P11 | **No Workflow Isolation** | One bad workflow affects others | 🟠 High |
| P12 | **Limited Observability** | Hard to debug execution issues | 🟡 Medium |

---

### P1: Synchronous Execution (🔴 Critical)

**The Problem:**
```
Webhook POST ──▶ API Server ──▶ Execute ALL steps ──▶ Response
                                      │
                                 ⏱️ 2-30 seconds
                                      │
                    External app WAITS for all this!
```

**Why It's Bad:**
- External apps have webhook timeout limits (typically 30 seconds)
- User workflows can have 10+ steps, each calling external APIs
- Long-running workflows cause timeout failures
- Retries cause duplicate executions
- API server threads blocked, limiting concurrency

**Real Scenario:**
```
Salesforce Webhook ──▶ Our System ──▶ 
    Step 1: Enrich data from Clearbit (2s)
    Step 2: Create HubSpot contact (1.5s)
    Step 3: Add to Mailchimp list (1s)
    Step 4: Send Slack notification (0.5s)
    Step 5: Log to Google Sheets (1s)
    Step 6: Create Jira ticket (2s)
    ─────────────────────────────────
    TOTAL: 8+ seconds

Salesforce webhook timeout: 5 seconds
Result: TIMEOUT, workflow fails, user gets error
```

---

### P2: No Work Queue (🔴 Critical)

**The Problem:**
```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                           NO QUEUE = NO RESILIENCE                                           │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Normal Traffic:                          Spike (Marketing campaign launches):
    
    ▁▁▁▂▂▂▃▃▄▄▅▅▅▅▄▄▃▃▂▂▁▁                  ▁▁▁▂▂▂▃▃▄▄▅▅██████████████████████
    (100-500 webhooks/sec)                   (10,000+ webhooks/sec)
                                                        │
                                                        │ No buffer!
                                                        ▼
                                            ┌───────────────────────────────┐
                                            │        SYSTEM CRASH           │
                                            │                               │
                                            │  - API servers overwhelmed    │
                                            │  - DB connections exhausted   │
                                            │  - Memory OOM                 │
                                            │  - Webhooks fail = lost data  │
                                            └───────────────────────────────┘
```

**What's Missing:**
- No message queue to buffer incoming webhooks
- No way to retry failed executions automatically
- No backpressure handling
- No priority queuing (critical workflows blocked by bulk)

---

### P3: Sequential Polling (🔴 Critical)

**The Problem:**
```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                           SEQUENTIAL POLLING = TIME BOMB                                     │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

We have: 10,000 polling workflows
Each poll takes: 200-2000ms (average 500ms)
Sequential processing time: 10,000 × 500ms = 5,000 seconds = 83 minutes!

But polling interval is 5 minutes!

    Timeline:
    ─────────────────────────────────────────────────────────────────────────────▶
    
    t=0        t=5min     t=10min    t=15min
    │          │          │          │
    ├──────────┤          │          │
    │ Run 1    │◀── Supposed to finish here
    │          │          │          │
    │          ├──────────┤          │
    │          │ Run 2    │◀── But Run 1 still running!
    │          │          │          │
    ├──────────┼──────────┼──────────┤
    │        OVERLAPPING RUNS        │
    │    Multiple crons fighting     │
    │    for same resources          │
    └─────────────────────────────────┘
```

---

### P4: Single Execution Engine (🔴 Critical)

**The Problem:**
```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                           ALL WORK ON SAME SERVERS                                           │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

API Server (same process):
├── Handling incoming webhooks
├── Executing workflows (CPU + Network I/O)
├── Serving API requests
├── Running database queries
└── Processing polling jobs

Problems:
- One long-running workflow blocks other requests
- Can't scale execution separately from API
- No parallelism within workflow (steps run sequentially)
- Memory pressure from many concurrent executions
```

---

### P5: No Exactly-Once Guarantee (🟠 High)

**The Problem:**
```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                           DUPLICATE EXECUTION SCENARIOS                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Scenario 1: Webhook Retry
─────────────────────────
External App ──▶ POST webhook ──▶ Our system starts execution
                                        │
                         (2 seconds pass, external app times out)
                                        │
External App ──▶ RETRY webhook ──▶ Our system starts ANOTHER execution
                                        │
                         Both executions complete = DUPLICATE!

Scenario 2: Server Crash Mid-Execution
──────────────────────────────────────
Execution starts ──▶ Step 1 ✓ ──▶ Step 2 ✓ ──▶ Step 3 ──X (server crash)
                                                         │
                                        (no checkpoint, lost state)
                                                         │
On recovery: Retry from beginning ──▶ Step 1 (AGAIN!) ──▶ Step 2 (AGAIN!)
                                              │                │
                                         Duplicate!       Duplicate!
```

**Impact:**
- Slack messages sent twice
- Duplicate records created in Salesforce
- Double charges in Stripe
- Data integrity issues

---

### P6: Monolithic Design (🟠 High)

**The Problem:**
```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                           MONOLITH = CAN'T SCALE INDEPENDENTLY                               │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

API Server (Monolith):
┌────────────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐     │
│  │  Webhook    │  │  Workflow   │  │  Execution  │  │  Polling    │  │  Connector  │     │
│  │  Handler    │  │  CRUD       │  │  Engine     │  │  Manager    │  │  Runtime    │     │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘     │
│                                                                                             │
│  ALL IN SAME PROCESS, ALL USING SAME RESOURCES                                             │
│                                                                                             │
└────────────────────────────────────────────────────────────────────────────────────────────┘

Problem: Execution engine needs 10x more resources than other components
         But we have to scale the ENTIRE monolith!
         
         Want: 3 API servers, 30 execution workers
         Have: 30 API servers (wasteful!) with 30 execution workers
```

---

### P7: Execution History Bloat (🟠 High)

**The Problem:**
```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                           EXECUTION TABLE GROWTH                                             │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Daily Executions: 62M
Each Execution Row: ~30 KB (including JSONB steps)
Daily Storage: 62M × 30 KB = 1.86 TB/day
Monthly Storage: 56 TB/month

After 1 year: 680 TB in a single PostgreSQL table!

Query Performance:
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ SELECT * FROM executions WHERE workflow_id = 'wf_123' ORDER BY started_at DESC LIMIT 100   │
│                                                                                              │
│ EXPLAIN ANALYZE:                                                                             │
│ Index Scan using idx_executions_workflow                                                     │
│   -> Sort (started_at DESC)                                                                  │
│   -> Limit 100                                                                               │
│   Actual Time: 45,234.567 ms (45 SECONDS!)                                                  │
│                                                                                              │
│ ⚠️ Even with index, sorting billions of rows is SLOW                                        │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### P8: No Circuit Breaker (🟠 High)

**The Problem:**
```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                           CASCADE FAILURE SCENARIO                                           │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

Slack API goes down:
─────────────────────

Time 0:00 - Slack returns 503
    │
    ├── Workflow 1 ──▶ Call Slack ──▶ Wait... timeout (30s) ──▶ Fail
    ├── Workflow 2 ──▶ Call Slack ──▶ Wait... timeout (30s) ──▶ Fail
    ├── Workflow 3 ──▶ Call Slack ──▶ Wait... timeout (30s) ──▶ Fail
    │   ... hundreds more ...
    │
    ▼
Time 0:30 - All API server threads blocked waiting for Slack!
    │
    ├── No threads available for NEW requests
    ├── Webhooks from OTHER apps (Salesforce, HubSpot) start failing
    ├── Health checks fail, load balancer removes servers
    │
    ▼
Time 1:00 - COMPLETE SYSTEM OUTAGE
            (caused by ONE external API!)
```

---

### P9: Single Region (🟠 High)

**The Problem:**
```
                              US-EAST-1
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        │                         │                         │
    ┌───┴───┐                 ┌───┴───┐                 ┌───┴───┐
    │ User  │                 │ User  │                 │ User  │
    │(Tokyo)│                 │ (NYC) │                 │(Sydney)│
    └───────┘                 └───────┘                 └───────┘
        │                         │                         │
    RTT: 200ms               RTT: 20ms               RTT: 150ms
        │                         │                         │
        
Tokyo user webhook latency: 200ms + execution time
Sydney user webhook latency: 150ms + execution time

For real-time integrations, this is unacceptable!
```

---

### P10-P12: Additional Problems

**P10: Credential Hot-Loading (🟡 Medium)**
- Credentials loaded from DB on every execution
- No caching = unnecessary DB load
- Decryption overhead on every request
- Security risk if connection pool leaks

**P11: No Workflow Isolation (🟠 High)**
- One customer's infinite loop affects all customers
- No resource quotas per workflow
- Memory leak in one connector crashes all executions
- No tenant isolation for security

**P12: Limited Observability (🟡 Medium)**
- No distributed tracing across steps
- Logs scattered across servers
- No real-time metrics
- Hard to debug "why did my workflow fail?"

---

## Why We Need to Improve

| Problem | Naive Solution | Why It Won't Work |
|---------|----------------|-------------------|
| Sync execution | Use async/await | Still blocks, just internally async |
| No queue | Add Redis queue | Redis not durable, no exactly-once |
| Slow polling | More cron workers | Still sequential per worker, no coordination |
| Monolith | Split into microservices | Need proper event architecture |
| History bloat | Delete old data | Users need audit trail |
| No circuit breaker | Add timeouts | Timeouts don't prevent cascade |
| Single region | Add CDN | CDN doesn't help with execution |

---

## Architecture Limitations Summary

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                            V1 ARCHITECTURE LIMITATIONS                                       │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  SCALABILITY                                                                                │
│  ├── Max throughput: ~500 executions/sec (need 3,000+)                                     │
│  ├── Sequential polling limits scale                                                        │
│  └── Monolith prevents independent scaling                                                  │
│                                                                                              │
│  LATENCY                                                                                    │
│  ├── Webhook response: 2-30 seconds (should be <100ms)                                     │
│  ├── Query latency: 5-45 seconds (should be <100ms)                                        │
│  └── Single region adds 100-200ms for global users                                         │
│                                                                                              │
│  RELIABILITY                                                                                │
│  ├── No exactly-once guarantees                                                             │
│  ├── No graceful degradation                                                                │
│  └── One bad actor affects everyone                                                         │
│                                                                                              │
│  COST                                                                                       │
│  ├── Execution history storage: $50K+/month                                                │
│  ├── Scaling monolith wastes resources                                                      │
│  └── No tiered execution (all workflows same priority)                                     │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## What We Need: Deep Dives

The following deep dives will address each problem:

| Deep Dive | Problems Addressed | Key Improvement |
|-----------|-------------------|-----------------|
| **Async Execution with Message Queues** | P1, P2, P10 | Decouple ingestion from execution |
| **Distributed Workflow Orchestration** | P4, P5, P11 | Exactly-once, parallel, isolated |
| **Scalable Polling Architecture** | P3 | Distributed, rate-limited polling |
| **Event-Driven Step Execution** | P4, P6 | Independent worker scaling |
| **Time-Series Execution Storage** | P7 | ClickHouse/TimescaleDB for history |
| **Resilience Patterns** | P8 | Circuit breakers, bulkheads, retries |
| **Global Distribution** | P9 | Multi-region with local execution |

---

## What's Next

The next document contains **all deep dives** that transform this naive architecture into a production-ready system.

[Next: Deep Dives →](./04-deep-dives.md)

---

[← Previous: API Design](./02-api-design.md) | [Next: Deep Dives →](./04-deep-dives.md)





