# 🔌 API Design

[← Previous: Requirements & Entities](./01-requirements-and-entities.md) | [Next: Basic HLD →](./03-basic-hld.md)

---

## Overview

This document defines the RESTful API design for the Workflow Automation Platform. APIs are grouped by domain and follow REST conventions with consistent error handling.

---

## 1. API Conventions

### Base URL
```
Production: https://api.workflow.io/v1
Sandbox:    https://sandbox-api.workflow.io/v1
```

### Authentication
```http
Authorization: Bearer <access_token>
X-Org-ID: org_550e8400-e29b-41d4-a716-446655440000
```

### Common Headers
```http
Content-Type: application/json
Accept: application/json
X-Request-ID: req_abc123def456  # For tracing
X-Idempotency-Key: idem_xyz789  # For mutation operations
```

### Pagination
```http
GET /workflows?limit=20&cursor=eyJpZCI6MTIzfQ
```

Response:
```json
{
  "data": [...],
  "pagination": {
    "next_cursor": "eyJpZCI6MTQzfQ",
    "has_more": true
  }
}
```

### Error Response Format
```json
{
  "error": {
    "code": "WORKFLOW_NOT_FOUND",
    "message": "Workflow with ID wf_123 not found",
    "details": {
      "workflow_id": "wf_123"
    },
    "request_id": "req_abc123def456"
  }
}
```

### Common Error Codes

| HTTP Code | Error Code | Description |
|-----------|------------|-------------|
| 400 | INVALID_REQUEST | Malformed request body |
| 401 | UNAUTHORIZED | Missing or invalid auth token |
| 403 | FORBIDDEN | Insufficient permissions |
| 404 | NOT_FOUND | Resource not found |
| 409 | CONFLICT | Resource conflict (duplicate, version mismatch) |
| 422 | VALIDATION_ERROR | Business logic validation failed |
| 429 | RATE_LIMITED | Too many requests |
| 500 | INTERNAL_ERROR | Server error |

---

## 2. Workflow APIs

### 2.1 List Workflows

```http
GET /workflows
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| status | string | Filter by status (draft, active, paused, archived) |
| folder_id | uuid | Filter by folder |
| connector_id | string | Filter by connector used |
| search | string | Search by name/description |
| sort | string | Sort field (created_at, updated_at, name) |
| order | string | Sort order (asc, desc) |
| limit | integer | Page size (default 20, max 100) |
| cursor | string | Pagination cursor |

**Response:**
```json
{
  "data": [
    {
      "id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
      "name": "New Lead to Slack Notification",
      "description": "Notify sales team when new lead arrives",
      "status": "active",
      "version": 3,
      "trigger": {
        "type": "webhook",
        "connector_id": "salesforce",
        "trigger_id": "new_lead"
      },
      "stats": {
        "executions_24h": 47,
        "success_rate_24h": 0.98,
        "avg_duration_ms": 850
      },
      "created_at": "2024-03-10T11:00:00Z",
      "updated_at": "2024-07-15T14:30:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "eyJpZCI6IndmXzEyMyJ9",
    "has_more": true
  }
}
```

---

### 2.2 Create Workflow

```http
POST /workflows
```

**Request:**
```json
{
  "name": "New Lead to Slack Notification",
  "description": "Notify sales team when new lead arrives",
  "trigger": {
    "connector_id": "salesforce",
    "trigger_id": "new_lead",
    "connection_id": "conn_salesforce_123",
    "config": {
      "object_type": "Lead",
      "filter": "Status = 'New'"
    }
  },
  "steps": [
    {
      "id": "step_001",
      "name": "Format Message",
      "type": "transform",
      "config": {
        "output": {
          "message": "🎉 New Lead: {{trigger.Name}} from {{trigger.Company}}"
        }
      }
    },
    {
      "id": "step_002",
      "name": "Send to Slack",
      "type": "action",
      "connector_id": "slack",
      "action_id": "send_message",
      "connection_id": "conn_slack_456",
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
    "timeout_seconds": 300
  }
}
```

**Response (201 Created):**
```json
{
  "id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "name": "New Lead to Slack Notification",
  "status": "draft",
  "version": 1,
  "trigger": {...},
  "steps": [...],
  "webhook_url": null,
  "created_at": "2024-07-20T10:00:00Z",
  "updated_at": "2024-07-20T10:00:00Z"
}
```

---

### 2.3 Get Workflow

```http
GET /workflows/{workflow_id}
```

**Response:**
```json
{
  "id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "name": "New Lead to Slack Notification",
  "description": "Notify sales team when new lead arrives",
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
    }
  },
  "steps": [
    {
      "id": "step_001",
      "name": "Format Message",
      "type": "transform",
      "config": {
        "output": {
          "message": "🎉 New Lead: {{trigger.Name}} from {{trigger.Company}}"
        }
      }
    },
    {
      "id": "step_002",
      "name": "Send to Slack",
      "type": "action",
      "connector_id": "slack",
      "action_id": "send_message",
      "connection_id": "conn_slack_456",
      "config": {
        "channel": "#leads",
        "text": "{{step_001.message}}"
      },
      "error_handling": {
        "on_error": "continue",
        "retry_policy": {
          "max_retries": 2
        }
      }
    }
  ],
  "error_handling": {
    "on_error": "notify",
    "notify_email": "ops@acme.com"
  },
  "settings": {
    "timeout_seconds": 300,
    "max_concurrent_executions": 10
  },
  "webhook_url": "https://hooks.workflow.io/wf/8a3c1f2e/trigger/abc123",
  "subscription": {
    "id": "sub_f0e9d8c7-b6a5-4321-fedc-ba0987654321",
    "status": "active",
    "last_triggered_at": "2024-07-20T15:30:00Z"
  },
  "stats": {
    "total_executions": 1523,
    "executions_24h": 47,
    "success_rate_24h": 0.98,
    "avg_duration_ms": 850
  },
  "created_by": {
    "id": "user_123",
    "name": "John Doe"
  },
  "created_at": "2024-03-10T11:00:00Z",
  "updated_at": "2024-07-15T14:30:00Z"
}
```

---

### 2.4 Update Workflow

```http
PUT /workflows/{workflow_id}
```

**Request:**
```json
{
  "name": "New Lead to Slack Notification (Updated)",
  "steps": [
    {
      "id": "step_001",
      "name": "Format Message",
      "type": "transform",
      "config": {
        "output": {
          "message": "🎉 NEW LEAD: {{trigger.Name}} from {{trigger.Company}}\nEmail: {{trigger.Email}}"
        }
      }
    },
    {
      "id": "step_002",
      "name": "Send to Slack",
      "type": "action",
      "connector_id": "slack",
      "action_id": "send_message",
      "connection_id": "conn_slack_456",
      "config": {
        "channel": "#leads",
        "text": "{{step_001.message}}"
      }
    }
  ]
}
```

**Response (200 OK):**
```json
{
  "id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "name": "New Lead to Slack Notification (Updated)",
  "status": "active",
  "version": 4,
  "updated_at": "2024-07-20T16:00:00Z"
}
```

---

### 2.5 Activate/Pause Workflow

```http
POST /workflows/{workflow_id}/activate
POST /workflows/{workflow_id}/pause
```

**Response (200 OK):**
```json
{
  "id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "status": "active",
  "webhook_url": "https://hooks.workflow.io/wf/8a3c1f2e/trigger/abc123",
  "subscription": {
    "id": "sub_f0e9d8c7-b6a5-4321-fedc-ba0987654321",
    "status": "active"
  }
}
```

---

### 2.6 Delete Workflow

```http
DELETE /workflows/{workflow_id}
```

**Response (204 No Content)**

---

### 2.7 Get Workflow Versions

```http
GET /workflows/{workflow_id}/versions
```

**Response:**
```json
{
  "data": [
    {
      "version": 4,
      "created_at": "2024-07-20T16:00:00Z",
      "created_by": "user_123",
      "change_summary": "Updated message format"
    },
    {
      "version": 3,
      "created_at": "2024-07-15T14:30:00Z",
      "created_by": "user_123",
      "change_summary": "Added error handling"
    }
  ]
}
```

---

### 2.8 Rollback Workflow Version

```http
POST /workflows/{workflow_id}/rollback
```

**Request:**
```json
{
  "target_version": 3
}
```

**Response (200 OK):**
```json
{
  "id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "version": 5,
  "rolled_back_from": 4,
  "rolled_back_to": 3
}
```

---

## 3. Execution APIs

### 3.1 Trigger Workflow Manually

```http
POST /workflows/{workflow_id}/execute
```

**Request:**
```json
{
  "trigger_data": {
    "Name": "Test Lead",
    "Company": "Test Corp",
    "Email": "test@example.com"
  },
  "options": {
    "test_mode": false,
    "idempotency_key": "test-run-001"
  }
}
```

**Response (202 Accepted):**
```json
{
  "execution_id": "exec_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "pending",
  "workflow_id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "started_at": "2024-07-20T16:30:00Z"
}
```

---

### 3.2 List Executions

```http
GET /workflows/{workflow_id}/executions
GET /executions  # Org-wide
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| status | string | Filter by status |
| started_after | timestamp | Filter by start time |
| started_before | timestamp | Filter by start time |
| limit | integer | Page size |
| cursor | string | Pagination cursor |

**Response:**
```json
{
  "data": [
    {
      "id": "exec_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "workflow_id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
      "workflow_name": "New Lead to Slack Notification",
      "status": "success",
      "trigger_type": "webhook",
      "duration_ms": 850,
      "started_at": "2024-07-20T15:30:00Z",
      "completed_at": "2024-07-20T15:30:00.850Z"
    },
    {
      "id": "exec_b2c3d4e5-f6a7-8901-bcde-f12345678901",
      "workflow_id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
      "workflow_name": "New Lead to Slack Notification",
      "status": "failed",
      "trigger_type": "webhook",
      "duration_ms": 1200,
      "error": {
        "step_id": "step_002",
        "code": "ACTION_FAILED",
        "message": "Slack API returned 429 Too Many Requests"
      },
      "started_at": "2024-07-20T15:25:00Z",
      "completed_at": "2024-07-20T15:25:01.200Z"
    }
  ],
  "pagination": {
    "next_cursor": "eyJpZCI6ImV4ZWNfMTIzIn0",
    "has_more": true
  }
}
```

---

### 3.3 Get Execution Details

```http
GET /executions/{execution_id}
```

**Response:**
```json
{
  "id": "exec_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "workflow_id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "workflow_version": 3,
  "status": "success",
  "trigger_type": "webhook",
  "trigger_data": {
    "Id": "00Q5e000003XyZzEAK",
    "Name": "John Smith",
    "Company": "TechStartup Inc",
    "Email": "john@techstartup.com"
  },
  "steps": [
    {
      "step_id": "step_001",
      "name": "Format Message",
      "type": "transform",
      "status": "success",
      "started_at": "2024-07-20T15:30:00.150Z",
      "completed_at": "2024-07-20T15:30:00.155Z",
      "duration_ms": 5,
      "input": {
        "trigger": {
          "Name": "John Smith",
          "Company": "TechStartup Inc"
        }
      },
      "output": {
        "message": "🎉 New Lead: John Smith from TechStartup Inc"
      }
    },
    {
      "step_id": "step_002",
      "name": "Send to Slack",
      "type": "action",
      "connector_id": "slack",
      "action_id": "send_message",
      "status": "success",
      "started_at": "2024-07-20T15:30:00.156Z",
      "completed_at": "2024-07-20T15:30:00.850Z",
      "duration_ms": 694,
      "input": {
        "channel": "#leads",
        "text": "🎉 New Lead: John Smith from TechStartup Inc"
      },
      "output": {
        "message_ts": "1721487000.123456",
        "channel": "C0123LEADS"
      },
      "retries": 0
    }
  ],
  "started_at": "2024-07-20T15:30:00.100Z",
  "completed_at": "2024-07-20T15:30:00.850Z",
  "duration_ms": 750
}
```

---

### 3.4 Replay Execution

```http
POST /executions/{execution_id}/replay
```

**Request:**
```json
{
  "from_step": "step_002",
  "override_data": {
    "channel": "#leads-test"
  }
}
```

**Response (202 Accepted):**
```json
{
  "execution_id": "exec_c3d4e5f6-a7b8-9012-cdef-123456789012",
  "replayed_from": "exec_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "pending"
}
```

---

### 3.5 Cancel Execution

```http
POST /executions/{execution_id}/cancel
```

**Response (200 OK):**
```json
{
  "id": "exec_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "cancelled",
  "cancelled_at": "2024-07-20T16:00:00Z"
}
```

---

## 4. Connection APIs

### 4.1 List Connections

```http
GET /connections
```

**Response:**
```json
{
  "data": [
    {
      "id": "conn_7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "connector_id": "slack",
      "connector_name": "Slack",
      "name": "Acme Slack Workspace",
      "status": "active",
      "metadata": {
        "team_name": "Acme Corp",
        "scopes": ["chat:write", "channels:read"]
      },
      "last_used_at": "2024-07-20T10:15:30Z",
      "expires_at": "2024-08-15T14:22:00Z",
      "created_at": "2024-01-20T09:00:00Z"
    }
  ]
}
```

---

### 4.2 Initiate OAuth Connection

```http
POST /connections/oauth/initiate
```

**Request:**
```json
{
  "connector_id": "slack",
  "name": "Production Slack",
  "redirect_uri": "https://app.workflow.io/connections/callback"
}
```

**Response:**
```json
{
  "authorization_url": "https://slack.com/oauth/v2/authorize?client_id=xxx&scope=chat:write,channels:read&state=abc123",
  "state": "abc123",
  "expires_at": "2024-07-20T16:15:00Z"
}
```

---

### 4.3 Complete OAuth Connection

```http
POST /connections/oauth/complete
```

**Request:**
```json
{
  "connector_id": "slack",
  "state": "abc123",
  "code": "oauth_code_from_callback"
}
```

**Response (201 Created):**
```json
{
  "id": "conn_7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "connector_id": "slack",
  "name": "Production Slack",
  "status": "active",
  "metadata": {
    "team_id": "T0123456789",
    "team_name": "Acme Corp"
  }
}
```

---

### 4.4 Create API Key Connection

```http
POST /connections
```

**Request:**
```json
{
  "connector_id": "stripe",
  "name": "Production Stripe",
  "credentials": {
    "api_key": "sk_live_xxxxxxxxxxxxx"
  }
}
```

**Response (201 Created):**
```json
{
  "id": "conn_stripe_789",
  "connector_id": "stripe",
  "name": "Production Stripe",
  "status": "active"
}
```

---

### 4.5 Test Connection

```http
POST /connections/{connection_id}/test
```

**Response:**
```json
{
  "status": "success",
  "message": "Connection is working correctly",
  "account_info": {
    "name": "Acme Corp",
    "email": "admin@acme.com"
  },
  "tested_at": "2024-07-20T16:00:00Z"
}
```

---

### 4.6 Refresh Connection

```http
POST /connections/{connection_id}/refresh
```

**Response:**
```json
{
  "id": "conn_7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "status": "active",
  "expires_at": "2024-08-20T14:22:00Z",
  "refreshed_at": "2024-07-20T16:00:00Z"
}
```

---

### 4.7 Delete Connection

```http
DELETE /connections/{connection_id}
```

**Response (204 No Content)**

**Note:** Returns 409 Conflict if connection is used by active workflows.

---

## 5. Connector APIs

### 5.1 List Connectors

```http
GET /connectors
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| category | string | Filter by category (crm, messaging, database) |
| search | string | Search by name |
| status | string | Filter by status (active, beta) |

**Response:**
```json
{
  "data": [
    {
      "id": "slack",
      "name": "Slack",
      "description": "Connect to Slack workspaces",
      "icon_url": "https://assets.workflow.io/icons/slack.svg",
      "category": "messaging",
      "auth_type": "oauth2",
      "status": "active",
      "triggers_count": 5,
      "actions_count": 12
    },
    {
      "id": "salesforce",
      "name": "Salesforce",
      "description": "Connect to Salesforce CRM",
      "icon_url": "https://assets.workflow.io/icons/salesforce.svg",
      "category": "crm",
      "auth_type": "oauth2",
      "status": "active",
      "triggers_count": 15,
      "actions_count": 25
    }
  ]
}
```

---

### 5.2 Get Connector Details

```http
GET /connectors/{connector_id}
```

**Response:**
```json
{
  "id": "slack",
  "name": "Slack",
  "description": "Connect to Slack workspaces for messaging and notifications",
  "icon_url": "https://assets.workflow.io/icons/slack.svg",
  "category": "messaging",
  "auth_type": "oauth2",
  "auth_config": {
    "scopes_required": ["chat:write", "channels:read"],
    "scopes_optional": ["users:read", "files:write"]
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
          "channel_id": {
            "type": "string",
            "title": "Channel",
            "x-connector-lookup": "list_channels"
          }
        },
        "required": ["channel_id"]
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "text": {"type": "string", "description": "Message text"},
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
          "channel": {
            "type": "string",
            "title": "Channel/User",
            "x-connector-lookup": "list_channels"
          },
          "text": {
            "type": "string",
            "title": "Message",
            "x-supports-variables": true
          }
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
  "lookups": [
    {
      "id": "list_channels",
      "name": "List Channels",
      "description": "Get available Slack channels"
    }
  ]
}
```

---

### 5.3 Execute Connector Lookup

```http
POST /connectors/{connector_id}/lookups/{lookup_id}
```

**Request:**
```json
{
  "connection_id": "conn_7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "parameters": {
    "search": "sales"
  }
}
```

**Response:**
```json
{
  "data": [
    {"id": "C0123SALES", "name": "#sales", "type": "channel"},
    {"id": "C0456SALESOPS", "name": "#sales-ops", "type": "channel"}
  ]
}
```

---

## 6. Webhook Trigger APIs

### 6.1 Receive Webhook (External → Our System)

```http
POST /hooks/wf/{workflow_id}/trigger/{secret}
```

This endpoint receives webhooks from external applications.

**Request (from external app):**
```json
{
  "Id": "00Q5e000003XyZzEAK",
  "Name": "John Smith",
  "Company": "TechStartup Inc"
}
```

**Response (202 Accepted):**
```json
{
  "execution_id": "exec_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "accepted"
}
```

---

### 6.2 Verify Webhook Signature

External apps may sign webhooks. We verify them:

```http
POST /hooks/wf/{workflow_id}/trigger/{secret}
X-Webhook-Signature: sha256=abc123def456...
```

---

## 7. Monitoring & Analytics APIs

### 7.1 Get Workflow Stats

```http
GET /workflows/{workflow_id}/stats
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| period | string | Time period (1h, 24h, 7d, 30d) |
| granularity | string | Data granularity (minute, hour, day) |

**Response:**
```json
{
  "period": "24h",
  "summary": {
    "total_executions": 156,
    "successful": 151,
    "failed": 5,
    "success_rate": 0.968,
    "avg_duration_ms": 823,
    "p95_duration_ms": 1450,
    "p99_duration_ms": 2100
  },
  "by_status": {
    "success": 151,
    "failed": 5,
    "timeout": 0,
    "cancelled": 0
  },
  "error_breakdown": [
    {
      "error_code": "ACTION_FAILED",
      "count": 3,
      "step_id": "step_002",
      "message": "Slack API rate limited"
    },
    {
      "error_code": "CONNECTION_ERROR",
      "count": 2,
      "step_id": "step_003",
      "message": "Connection expired"
    }
  ],
  "time_series": [
    {
      "timestamp": "2024-07-20T00:00:00Z",
      "executions": 5,
      "success_rate": 1.0,
      "avg_duration_ms": 756
    },
    {
      "timestamp": "2024-07-20T01:00:00Z",
      "executions": 8,
      "success_rate": 0.875,
      "avg_duration_ms": 892
    }
  ]
}
```

---

### 7.2 Get Organization Usage

```http
GET /usage
```

**Response:**
```json
{
  "period": {
    "start": "2024-07-01T00:00:00Z",
    "end": "2024-07-31T23:59:59Z"
  },
  "plan": {
    "name": "professional",
    "included_executions": 100000
  },
  "usage": {
    "total_executions": 67543,
    "executions_remaining": 32457,
    "percentage_used": 67.54,
    "workflows_active": 45,
    "connections_active": 23
  },
  "by_workflow": [
    {
      "workflow_id": "wf_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
      "name": "New Lead to Slack",
      "executions": 15234,
      "percentage": 22.5
    }
  ]
}
```

---

### 7.3 Get System Health

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "components": {
    "api": "healthy",
    "execution_engine": "healthy",
    "database": "healthy",
    "message_queue": "healthy"
  },
  "latency": {
    "webhook_processing_ms": 45,
    "execution_start_ms": 120
  },
  "timestamp": "2024-07-20T16:00:00Z"
}
```

---

## 8. Rate Limiting

### Rate Limit Headers

All responses include rate limit information:

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 950
X-RateLimit-Reset: 1721487600
```

### Rate Limits by Endpoint

| Endpoint Category | Limit | Window |
|-------------------|-------|--------|
| Workflow CRUD | 100 | per minute |
| Execution Trigger | 1000 | per minute |
| Execution List/Get | 500 | per minute |
| Connection Operations | 50 | per minute |
| Webhook Ingestion | 10000 | per minute |

### Rate Limit Exceeded Response

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

```json
{
  "error": {
    "code": "RATE_LIMITED",
    "message": "Rate limit exceeded. Retry after 30 seconds.",
    "retry_after": 30
  }
}
```

---

## 9. API Summary Table

| Domain | Method | Endpoint | Description |
|--------|--------|----------|-------------|
| **Workflows** | GET | /workflows | List workflows |
| | POST | /workflows | Create workflow |
| | GET | /workflows/{id} | Get workflow |
| | PUT | /workflows/{id} | Update workflow |
| | DELETE | /workflows/{id} | Delete workflow |
| | POST | /workflows/{id}/activate | Activate workflow |
| | POST | /workflows/{id}/pause | Pause workflow |
| | POST | /workflows/{id}/execute | Manual trigger |
| | GET | /workflows/{id}/versions | List versions |
| | POST | /workflows/{id}/rollback | Rollback version |
| **Executions** | GET | /executions | List all executions |
| | GET | /workflows/{id}/executions | List workflow executions |
| | GET | /executions/{id} | Get execution details |
| | POST | /executions/{id}/replay | Replay execution |
| | POST | /executions/{id}/cancel | Cancel execution |
| **Connections** | GET | /connections | List connections |
| | POST | /connections | Create connection |
| | GET | /connections/{id} | Get connection |
| | DELETE | /connections/{id} | Delete connection |
| | POST | /connections/{id}/test | Test connection |
| | POST | /connections/{id}/refresh | Refresh tokens |
| | POST | /connections/oauth/initiate | Start OAuth flow |
| | POST | /connections/oauth/complete | Complete OAuth |
| **Connectors** | GET | /connectors | List connectors |
| | GET | /connectors/{id} | Get connector details |
| | POST | /connectors/{id}/lookups/{lookup} | Execute lookup |
| **Webhooks** | POST | /hooks/wf/{id}/trigger/{secret} | Receive webhook |
| **Analytics** | GET | /workflows/{id}/stats | Workflow statistics |
| | GET | /usage | Organization usage |
| | GET | /health | System health |

---

## What's Next

The next document covers the **Basic HLD (V1 - Naive Architecture)** where we design a simple initial architecture and identify all its problems.

[Next: Basic HLD →](./03-basic-hld.md)

---

[← Previous: Requirements & Entities](./01-requirements-and-entities.md) | [Next: Basic HLD →](./03-basic-hld.md)





