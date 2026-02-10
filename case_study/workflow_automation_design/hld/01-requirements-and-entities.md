# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](./02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description | Priority |
|----|-------------|-------------|----------|
| FR-01 | **Workflow Creation** | Create workflows with triggers, actions, and logic via UI/API | P0 |
| FR-02 | **Trigger Management** | Support webhooks, scheduled triggers, and polling triggers | P0 |
| FR-03 | **Action Execution** | Execute actions on connected applications (create, update, delete, send) | P0 |
| FR-04 | **Connector Framework** | Pluggable connector system for 3rd party app integrations | P0 |
| FR-05 | **Data Transformation** | Map fields between steps, apply formulas, filter data | P0 |
| FR-06 | **Conditional Logic** | Support if/else branching, switch statements, loops | P0 |
| FR-07 | **Error Handling** | Configurable retry policies, fallback actions, error notifications | P0 |
| FR-08 | **Execution History** | Full audit trail of workflow executions with step-level details | P0 |
| FR-09 | **Authentication Management** | OAuth, API key, and credential management for connectors | P0 |
| FR-10 | **Workflow Versioning** | Version control for workflows with rollback capability | P1 |
| FR-11 | **Real-time Monitoring** | Live dashboard showing execution status, errors, performance | P1 |
| FR-12 | **Team Collaboration** | Shared workspaces, permissions, workflow templates | P1 |
| FR-13 | **Rate Limiting** | Protect against runaway workflows and API abuse | P0 |
| FR-14 | **Workflow Testing** | Test workflows with sample data before activation | P1 |
| FR-15 | **Bulk Operations** | Process multiple records in single workflow execution | P1 |

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Throughput** | 1,500 workflow executions/sec (100M+/day) | Handle enterprise workloads |
| **Trigger Latency** | < 1 second from event to workflow start | Near real-time automation |
| **Action Execution** | < 5 seconds per action (excluding external API) | Responsive automation |
| **Availability** | 99.99% (52 min downtime/year) | Business-critical workflows |
| **Durability** | Zero lost executions | Every trigger must be processed |
| **Exactly-once Semantics** | Guaranteed for workflow steps | No duplicate side effects |
| **Scalability** | 10x current load without redesign | Future growth |
| **Multi-tenancy** | Strong isolation between customers | Enterprise security |
| **Global Distribution** | < 100ms latency worldwide | International customers |
| **Recovery Time (RTO)** | < 5 minutes | Quick disaster recovery |
| **Horizontal Scalability** | Linear scaling with workers | Cost-effective scaling |

---

## 3. Scale Estimation

### Traffic Estimation

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              TRAFFIC ESTIMATION                                           │
└─────────────────────────────────────────────────────────────────────────────────────────┘

Active Customers: 100,000 organizations
Average Workflows per Org: 20
Total Active Workflows: 2,000,000

Trigger Distribution:
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│  Trigger Type        │ % of Workflows │ Avg Frequency      │ Daily Triggers            │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│  Webhook             │ 40%            │ 50/day per workflow │ 40M triggers/day          │
│  Scheduled           │ 35%            │ 10/day per workflow │ 7M triggers/day           │
│  Polling             │ 25%            │ 288/day (5-min poll)│ 144M polls → 15M triggers │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│  TOTAL                                                      │ ~62M workflow starts/day  │
└─────────────────────────────────────────────────────────────────────────────────────────┘

Peak Traffic Multiplier: 3x average
Average Executions/Second: 62M / 86,400 ≈ 720 exec/sec
Peak Executions/Second: 720 × 3 ≈ 2,160 exec/sec
Design Target: 3,000 executions/sec (with headroom)

Average Actions per Workflow: 5 actions
Total Action Executions: 62M × 5 = 310M actions/day
Peak Actions/Second: 310M / 86,400 × 3 ≈ 10,800 actions/sec
```

### Storage Estimation

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              STORAGE ESTIMATION                                           │
└─────────────────────────────────────────────────────────────────────────────────────────┘

Workflow Definition Size:
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ Component            │ Size (bytes)                                                      │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│ Workflow metadata    │ 500                                                               │
│ Trigger config       │ 1,000                                                             │
│ Actions (avg 5)      │ 5 × 2,000 = 10,000                                                │
│ Data mappings        │ 5,000                                                             │
│ Error handling       │ 1,000                                                             │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│ TOTAL per workflow   │ ~17.5 KB → ~20 KB with overhead                                  │
└─────────────────────────────────────────────────────────────────────────────────────────┘

Workflow Definitions Storage: 2M workflows × 20 KB = 40 GB

Execution History Size:
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ Component            │ Size (bytes)                                                      │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│ Execution metadata   │ 200                                                               │
│ Trigger payload      │ 2,000                                                             │
│ Step results (avg 5) │ 5 × 5,000 = 25,000                                                │
│ Logs and errors      │ 3,000                                                             │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│ TOTAL per execution  │ ~30 KB                                                            │
└─────────────────────────────────────────────────────────────────────────────────────────┘

Daily Execution Storage: 62M × 30 KB = 1.86 TB/day
Monthly Storage: 56 TB/month
Yearly Storage: 680 TB/year (before compression/tiering)

With Compression (5:1): 136 TB/year
With 30-day hot retention: 56 TB hot + archival
```

### Connector & Credential Storage

```
Connectors: 10,000 supported apps × 100 KB avg = 1 GB
Credentials per Org: 20 connections × 2 KB = 40 KB
Total Credentials: 100K orgs × 40 KB = 4 GB (encrypted)
```

---

## 4. Core Entities

### 4.1 Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              ENTITY RELATIONSHIP DIAGRAM                                  │
└─────────────────────────────────────────────────────────────────────────────────────────┘

     ┌──────────────────┐
     │   ORGANIZATION   │
     │                  │
     │  id              │
     │  name            │
     │  plan            │
     │  settings        │
     └────────┬─────────┘
              │ 1
              │
              ▼ N
     ┌──────────────────┐          ┌──────────────────┐
     │      USER        │          │   CONNECTION     │
     │                  │          │  (Credentials)   │
     │  id              │          │                  │
     │  email           │          │  id              │
     │  role            │          │  connector_id    │
     │  org_id          │          │  org_id          │
     └──────────────────┘          │  credentials     │◀────┐
                                   │  status          │     │
     ┌──────────────────┐          └────────┬─────────┘     │
     │    CONNECTOR     │                   │               │
     │   (App Template) │                   │               │
     │                  │                   │               │
     │  id              │ 1                 │ N             │
     │  name            │◀──────────────────┘               │
     │  auth_type       │                                   │
     │  triggers        │                                   │
     │  actions         │                                   │
     │  config_schema   │                                   │
     └──────────────────┘                                   │
                                                            │
                                                            │
     ┌──────────────────┐                                   │
     │    WORKFLOW      │───────────────────────────────────┘
     │                  │ uses connections
     │  id              │
     │  org_id          │
     │  name            │
     │  status          │
     │  version         │
     │  trigger         │─────────┐
     │  steps[]         │         │
     │  error_handling  │         │
     └────────┬─────────┘         │
              │ 1                 │
              │                   │
              ▼ N                 │
     ┌──────────────────┐         │
     │    EXECUTION     │         │
     │                  │         │
     │  id              │         │
     │  workflow_id     │         │
     │  workflow_version│         │
     │  trigger_data    │◀────────┘
     │  status          │
     │  started_at      │
     │  completed_at    │
     │  steps[]         │─────────┐
     └──────────────────┘         │
                                  │
                                  │
                                  ▼
     ┌──────────────────────────────────────────────────────────────────────────────┐
     │                           STEP EXECUTION                                      │
     │                                                                               │
     │   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐     │
     │   │   step[0]   │──▶│   step[1]   │──▶│   step[2]   │──▶│   step[3]   │     │
     │   │             │   │             │   │             │   │             │     │
     │   │ trigger_data│   │ action_input│   │ action_input│   │ action_input│     │
     │   │ output      │   │ output      │   │ output      │   │ output      │     │
     │   │ status      │   │ status      │   │ status      │   │ status      │     │
     │   │ error       │   │ error       │   │ error       │   │ error       │     │
     │   │ duration_ms │   │ duration_ms │   │ duration_ms │   │ duration_ms │     │
     │   └─────────────┘   └─────────────┘   └─────────────┘   └─────────────┘     │
     │                                                                               │
     └──────────────────────────────────────────────────────────────────────────────┘


     ┌──────────────────┐
     │  WORKFLOW_STEP   │
     │   (Definition)   │
     │                  │
     │  id              │
     │  type            │ ─── trigger | action | condition | loop | parallel
     │  connector_id    │
     │  action_type     │
     │  config          │
     │  input_mapping   │
     │  conditions      │
     │  error_handling  │
     │  position        │
     └──────────────────┘
```

---

### 4.2 Entity Schemas

#### Organization

```json
{
  "entity": "Organization",
  "description": "Customer organization/tenant",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique organization identifier"
    },
    "name": {
      "type": "VARCHAR(255)",
      "description": "Organization display name"
    },
    "slug": {
      "type": "VARCHAR(100)",
      "description": "URL-safe identifier"
    },
    "plan": {
      "type": "ENUM",
      "values": ["free", "starter", "professional", "enterprise"],
      "description": "Subscription plan"
    },
    "settings": {
      "type": "JSONB",
      "description": "Organization-level settings"
    },
    "limits": {
      "type": "JSONB",
      "description": "Rate limits and quotas"
    },
    "status": {
      "type": "ENUM",
      "values": ["active", "suspended", "cancelled"],
      "description": "Account status"
    },
    "created_at": {
      "type": "TIMESTAMP",
      "description": "Creation timestamp"
    }
  }
}
```

**Example:**
```json
{
  "id": "org_550e8400-e29b-41d4-a716-446655440000",
  "name": "Acme Corporation",
  "slug": "acme-corp",
  "plan": "professional",
  "settings": {
    "timezone": "America/New_York",
    "default_error_notification": "ops@acme.com",
    "audit_log_retention_days": 90
  },
  "limits": {
    "max_workflows": 100,
    "max_executions_per_day": 100000,
    "max_execution_duration_seconds": 3600,
    "max_payload_size_mb": 10
  },
  "status": "active",
  "created_at": "2024-01-15T08:30:00Z"
}
```

---

#### Connector

```json
{
  "entity": "Connector",
  "description": "Integration template for a third-party application",
  "fields": {
    "id": {
      "type": "VARCHAR(100)",
      "description": "Unique connector identifier (e.g., 'slack', 'gmail')"
    },
    "name": {
      "type": "VARCHAR(255)",
      "description": "Display name"
    },
    "description": {
      "type": "TEXT",
      "description": "Connector description"
    },
    "icon_url": {
      "type": "VARCHAR(2048)",
      "description": "Icon URL"
    },
    "auth_type": {
      "type": "ENUM",
      "values": ["oauth2", "api_key", "basic", "custom"],
      "description": "Authentication method"
    },
    "auth_config": {
      "type": "JSONB",
      "description": "OAuth endpoints, scopes, etc."
    },
    "triggers": {
      "type": "JSONB[]",
      "description": "Available triggers"
    },
    "actions": {
      "type": "JSONB[]",
      "description": "Available actions"
    },
    "rate_limits": {
      "type": "JSONB",
      "description": "API rate limit configuration"
    },
    "version": {
      "type": "VARCHAR(20)",
      "description": "Connector version"
    },
    "status": {
      "type": "ENUM",
      "values": ["active", "beta", "deprecated"],
      "description": "Connector status"
    }
  }
}
```

**Example:**
```json
{
  "id": "slack",
  "name": "Slack",
  "description": "Connect to Slack workspaces for messaging and notifications",
  "icon_url": "https://assets.connector.io/icons/slack.svg",
  "auth_type": "oauth2",
  "auth_config": {
    "authorization_url": "https://slack.com/oauth/v2/authorize",
    "token_url": "https://slack.com/api/oauth.v2.access",
    "scopes": ["chat:write", "channels:read", "users:read"],
    "refresh_enabled": true
  },
  "triggers": [
    {
      "id": "new_message",
      "name": "New Message in Channel",
      "description": "Triggers when a new message is posted",
      "type": "webhook",
      "config_schema": {
        "type": "object",
        "properties": {
          "channel_id": {"type": "string", "title": "Channel"}
        },
        "required": ["channel_id"]
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "text": {"type": "string"},
          "user_id": {"type": "string"},
          "channel_id": {"type": "string"},
          "timestamp": {"type": "string"}
        }
      }
    }
  ],
  "actions": [
    {
      "id": "send_message",
      "name": "Send Message",
      "description": "Send a message to a channel or user",
      "config_schema": {
        "type": "object",
        "properties": {
          "channel": {"type": "string", "title": "Channel/User"},
          "text": {"type": "string", "title": "Message"},
          "blocks": {"type": "array", "title": "Block Kit Blocks"}
        },
        "required": ["channel", "text"]
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "message_ts": {"type": "string"},
          "channel": {"type": "string"}
        }
      }
    }
  ],
  "rate_limits": {
    "requests_per_minute": 60,
    "burst_limit": 10
  },
  "version": "2.3.0",
  "status": "active"
}
```

---

#### Connection

```json
{
  "entity": "Connection",
  "description": "User's authenticated connection to a third-party app",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique connection identifier"
    },
    "org_id": {
      "type": "UUID",
      "description": "FK to Organization"
    },
    "connector_id": {
      "type": "VARCHAR(100)",
      "description": "FK to Connector"
    },
    "name": {
      "type": "VARCHAR(255)",
      "description": "User-defined connection name"
    },
    "credentials": {
      "type": "BYTEA",
      "description": "Encrypted credentials (OAuth tokens, API keys)"
    },
    "metadata": {
      "type": "JSONB",
      "description": "Connection metadata (account info, permissions)"
    },
    "status": {
      "type": "ENUM",
      "values": ["active", "expired", "revoked", "error"],
      "description": "Connection health status"
    },
    "expires_at": {
      "type": "TIMESTAMP",
      "description": "Token expiration time"
    },
    "last_used_at": {
      "type": "TIMESTAMP",
      "description": "Last successful use"
    },
    "created_at": {
      "type": "TIMESTAMP",
      "description": "Creation timestamp"
    }
  }
}
```

**Example:**
```json
{
  "id": "conn_7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "org_id": "org_550e8400-e29b-41d4-a716-446655440000",
  "connector_id": "slack",
  "name": "Acme Slack Workspace",
  "credentials": "[ENCRYPTED_BLOB]",
  "metadata": {
    "team_id": "T0123456789",
    "team_name": "Acme Corp",
    "user_id": "U0123456789",
    "scopes": ["chat:write", "channels:read"]
  },
  "status": "active",
  "expires_at": "2024-08-15T14:22:00Z",
  "last_used_at": "2024-07-20T10:15:30Z",
  "created_at": "2024-01-20T09:00:00Z"
}
```

---

#### Workflow

```json
{
  "entity": "Workflow",
  "description": "Automation workflow definition",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique workflow identifier"
    },
    "org_id": {
      "type": "UUID",
      "description": "FK to Organization"
    },
    "name": {
      "type": "VARCHAR(255)",
      "description": "Workflow name"
    },
    "description": {
      "type": "TEXT",
      "description": "Workflow description"
    },
    "status": {
      "type": "ENUM",
      "values": ["draft", "active", "paused", "archived"],
      "description": "Workflow status"
    },
    "version": {
      "type": "INTEGER",
      "description": "Current version number"
    },
    "trigger": {
      "type": "JSONB",
      "description": "Trigger configuration"
    },
    "steps": {
      "type": "JSONB[]",
      "description": "Ordered list of workflow steps"
    },
    "error_handling": {
      "type": "JSONB",
      "description": "Global error handling configuration"
    },
    "settings": {
      "type": "JSONB",
      "description": "Workflow settings (timeout, concurrency)"
    },
    "folder_id": {
      "type": "UUID",
      "description": "Optional folder for organization"
    },
    "created_by": {
      "type": "UUID",
      "description": "FK to User who created"
    },
    "created_at": {
      "type": "TIMESTAMP",
      "description": "Creation timestamp"
    },
    "updated_at": {
      "type": "TIMESTAMP",
      "description": "Last update timestamp"
    }
  }
}
```

**Example:**
```json
{
  "id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "org_id": "org_550e8400-e29b-41d4-a716-446655440000",
  "name": "New Lead to Slack Notification",
  "description": "When a new lead is created in Salesforce, notify the sales team in Slack",
  "status": "active",
  "version": 3,
  "trigger": {
    "type": "webhook",
    "connector_id": "salesforce",
    "trigger_id": "new_lead",
    "connection_id": "conn_salesforce_123",
    "config": {
      "object_type": "Lead",
      "filter": "Status = 'New'"
    },
    "webhook_url": "https://hooks.workato.io/wf/8a3c1f2e/trigger/abc123"
  },
  "steps": [
    {
      "id": "step_001",
      "name": "Format Message",
      "type": "transform",
      "config": {
        "output": {
          "message": "🎉 New Lead: {{trigger.Name}} from {{trigger.Company}}\nEmail: {{trigger.Email}}\nSource: {{trigger.LeadSource}}"
        }
      }
    },
    {
      "id": "step_002",
      "name": "Check Lead Value",
      "type": "condition",
      "config": {
        "conditions": [
          {
            "field": "{{trigger.AnnualRevenue}}",
            "operator": "greater_than",
            "value": 100000
          }
        ],
        "if_true": "step_003",
        "if_false": "step_004"
      }
    },
    {
      "id": "step_003",
      "name": "Notify Enterprise Team",
      "type": "action",
      "connector_id": "slack",
      "action_id": "send_message",
      "connection_id": "conn_7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "config": {
        "channel": "#enterprise-leads",
        "text": "{{step_001.message}}"
      }
    },
    {
      "id": "step_004",
      "name": "Notify General Team",
      "type": "action",
      "connector_id": "slack",
      "action_id": "send_message",
      "connection_id": "conn_7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "config": {
        "channel": "#leads",
        "text": "{{step_001.message}}"
      }
    }
  ],
  "error_handling": {
    "on_error": "notify",
    "retry_policy": {
      "max_retries": 3,
      "initial_delay_seconds": 60,
      "backoff_multiplier": 2
    },
    "notify_email": "ops@acme.com"
  },
  "settings": {
    "timeout_seconds": 300,
    "max_concurrent_executions": 10
  },
  "created_by": "user_123",
  "created_at": "2024-03-10T11:00:00Z",
  "updated_at": "2024-07-15T14:30:00Z"
}
```

---

#### Execution

```json
{
  "entity": "Execution",
  "description": "Single workflow execution instance",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique execution identifier"
    },
    "workflow_id": {
      "type": "UUID",
      "description": "FK to Workflow"
    },
    "workflow_version": {
      "type": "INTEGER",
      "description": "Workflow version at execution time"
    },
    "org_id": {
      "type": "UUID",
      "description": "FK to Organization (denormalized)"
    },
    "status": {
      "type": "ENUM",
      "values": ["pending", "running", "success", "failed", "cancelled", "timeout"],
      "description": "Execution status"
    },
    "trigger_type": {
      "type": "VARCHAR(50)",
      "description": "How the execution was triggered"
    },
    "trigger_data": {
      "type": "JSONB",
      "description": "Input data from trigger"
    },
    "context": {
      "type": "JSONB",
      "description": "Execution context (metadata, runtime info)"
    },
    "current_step_id": {
      "type": "VARCHAR(100)",
      "description": "Current executing step"
    },
    "steps": {
      "type": "JSONB[]",
      "description": "Step execution results"
    },
    "error": {
      "type": "JSONB",
      "description": "Error details if failed"
    },
    "started_at": {
      "type": "TIMESTAMP",
      "description": "Execution start time"
    },
    "completed_at": {
      "type": "TIMESTAMP",
      "description": "Execution completion time"
    },
    "duration_ms": {
      "type": "INTEGER",
      "description": "Total execution duration"
    }
  }
}
```

**Example:**
```json
{
  "id": "exec_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "workflow_id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "workflow_version": 3,
  "org_id": "org_550e8400-e29b-41d4-a716-446655440000",
  "status": "success",
  "trigger_type": "webhook",
  "trigger_data": {
    "Id": "00Q5e000003XyZzEAK",
    "Name": "John Smith",
    "Company": "TechStartup Inc",
    "Email": "john@techstartup.com",
    "LeadSource": "Web",
    "AnnualRevenue": 500000,
    "Status": "New"
  },
  "context": {
    "trigger_timestamp": "2024-07-20T15:30:00Z",
    "source_ip": "52.88.123.45",
    "idempotency_key": "sf_lead_00Q5e000003XyZzEAK"
  },
  "current_step_id": null,
  "steps": [
    {
      "step_id": "step_001",
      "name": "Format Message",
      "status": "success",
      "started_at": "2024-07-20T15:30:00.150Z",
      "completed_at": "2024-07-20T15:30:00.155Z",
      "duration_ms": 5,
      "input": {},
      "output": {
        "message": "🎉 New Lead: John Smith from TechStartup Inc\nEmail: john@techstartup.com\nSource: Web"
      }
    },
    {
      "step_id": "step_002",
      "name": "Check Lead Value",
      "status": "success",
      "started_at": "2024-07-20T15:30:00.156Z",
      "completed_at": "2024-07-20T15:30:00.158Z",
      "duration_ms": 2,
      "input": {"AnnualRevenue": 500000},
      "output": {"branch": "if_true", "next_step": "step_003"}
    },
    {
      "step_id": "step_003",
      "name": "Notify Enterprise Team",
      "status": "success",
      "started_at": "2024-07-20T15:30:00.159Z",
      "completed_at": "2024-07-20T15:30:00.892Z",
      "duration_ms": 733,
      "input": {
        "channel": "#enterprise-leads",
        "text": "🎉 New Lead: John Smith from TechStartup Inc..."
      },
      "output": {
        "message_ts": "1721487000.123456",
        "channel": "C0123ENTERPRISE"
      }
    }
  ],
  "error": null,
  "started_at": "2024-07-20T15:30:00.100Z",
  "completed_at": "2024-07-20T15:30:00.900Z",
  "duration_ms": 800
}
```

---

#### Trigger Subscription

```json
{
  "entity": "TriggerSubscription",
  "description": "Active trigger subscription (for webhook/polling management)",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique subscription identifier"
    },
    "workflow_id": {
      "type": "UUID",
      "description": "FK to Workflow"
    },
    "trigger_type": {
      "type": "ENUM",
      "values": ["webhook", "polling", "scheduled"],
      "description": "Type of trigger"
    },
    "connector_id": {
      "type": "VARCHAR(100)",
      "description": "FK to Connector"
    },
    "connection_id": {
      "type": "UUID",
      "description": "FK to Connection"
    },
    "external_id": {
      "type": "VARCHAR(255)",
      "description": "External subscription ID (from 3rd party)"
    },
    "webhook_url": {
      "type": "VARCHAR(2048)",
      "description": "Our webhook endpoint URL"
    },
    "schedule": {
      "type": "VARCHAR(100)",
      "description": "Cron expression for scheduled triggers"
    },
    "polling_config": {
      "type": "JSONB",
      "description": "Polling configuration (interval, cursor)"
    },
    "status": {
      "type": "ENUM",
      "values": ["active", "paused", "failed", "expired"],
      "description": "Subscription status"
    },
    "last_triggered_at": {
      "type": "TIMESTAMP",
      "description": "Last trigger timestamp"
    },
    "next_poll_at": {
      "type": "TIMESTAMP",
      "description": "Next polling time (for polling triggers)"
    },
    "created_at": {
      "type": "TIMESTAMP",
      "description": "Creation timestamp"
    }
  }
}
```

**Example:**
```json
{
  "id": "sub_f0e9d8c7-b6a5-4321-fedc-ba0987654321",
  "workflow_id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "trigger_type": "webhook",
  "connector_id": "salesforce",
  "connection_id": "conn_salesforce_123",
  "external_id": "0AF5e000000XyZzCAK",
  "webhook_url": "https://hooks.workflow.io/wf/8a3c1f2e/trigger/abc123def456",
  "schedule": null,
  "polling_config": null,
  "status": "active",
  "last_triggered_at": "2024-07-20T15:30:00Z",
  "next_poll_at": null,
  "created_at": "2024-03-10T11:00:00Z"
}
```

---

## 5. Relationships Summary

| Relationship | Type | Description |
|--------------|------|-------------|
| Organization → User | 1:N | An organization has multiple users |
| Organization → Workflow | 1:N | An organization owns multiple workflows |
| Organization → Connection | 1:N | An organization has multiple app connections |
| Connector → Connection | 1:N | A connector template can have many user connections |
| Workflow → Execution | 1:N | A workflow has many executions |
| Workflow → TriggerSubscription | 1:1 | Active workflow has one trigger subscription |
| Connection → Workflow | N:M | Workflows use multiple connections, connections used by multiple workflows |
| Execution → StepExecution | 1:N | An execution contains multiple step results |

---

## 6. Key Design Considerations

### 6.1 Workflow Definition vs Execution

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                     WORKFLOW DEFINITION vs EXECUTION                                      │
└─────────────────────────────────────────────────────────────────────────────────────────┘

WORKFLOW DEFINITION (Static):                 EXECUTION (Dynamic):
───────────────────────────                   ─────────────────────

┌────────────────────────┐                    ┌────────────────────────┐
│ What should happen     │                    │ What actually happened │
│                        │                    │                        │
│ • Steps to execute     │    Trigger fires   │ • Actual step results  │
│ • Conditions to check  │ ─────────────────▶ │ • Real data values     │
│ • Data mappings        │                    │ • Timing information   │
│ • Error policies       │                    │ • Errors encountered   │
│                        │                    │                        │
│ Mutable (can edit)     │                    │ Immutable (audit log)  │
│ Versioned              │                    │ References version     │
└────────────────────────┘                    └────────────────────────┘

Why version workflows?
• Executions reference the exact workflow version they ran
• Can roll back to previous versions
• Active executions complete with their original version
• New executions use the latest version
```

### 6.2 Trigger Types Comparison

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              TRIGGER TYPE COMPARISON                                      │
└─────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ Type       │ How It Works                  │ Latency    │ Cost      │ Use Case          │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│            │                               │            │           │                   │
│ Webhook    │ External app POSTs to us      │ Real-time  │ Low       │ Event-driven apps │
│            │ when event occurs             │ (< 1 sec)  │           │ (Slack, GitHub)   │
│            │                               │            │           │                   │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│            │                               │            │           │                   │
│ Polling    │ We periodically check the     │ Up to poll │ Higher    │ Apps without      │
│            │ external app for new data     │ interval   │ (API calls)│ webhook support   │
│            │                               │ (1-15 min) │           │                   │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│            │                               │            │           │                   │
│ Scheduled  │ Run at specific times         │ Exact time │ Low       │ Daily reports,    │
│            │ (cron-like)                   │            │           │ sync jobs         │
│            │                               │            │           │                   │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│            │                               │            │           │                   │
│ Manual     │ User clicks "Run Now"         │ Instant    │ Low       │ Testing, one-off  │
│            │                               │            │           │ operations        │
│            │                               │            │           │                   │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. What's Next

The next document covers the **API Design** where we define all endpoints for:
- Workflow CRUD operations
- Execution management
- Connector and connection handling
- Trigger subscription management
- Execution history and debugging

[Next: API Design →](./02-api-design.md)

---

[← Back to README](../README.md) | [Next: API Design →](./02-api-design.md)





