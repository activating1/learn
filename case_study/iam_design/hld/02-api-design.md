# API Design

## 📋 Overview

This document defines the RESTful APIs for our IAM system. The APIs are organized into the following categories:

| Category | Purpose | Key Endpoints |
|----------|---------|---------------|
| **Identity APIs** | Manage users, groups, service accounts | `/users`, `/groups` |
| **Role APIs** | RBAC role management | `/roles`, `/role-assignments` |
| **Policy APIs** | ABAC policy management | `/policies` |
| **Relationship APIs** | ReBAC relationship tuples | `/relationships` |
| **Authorization APIs** | Access decision requests | `/authorize`, `/check` |
| **Resource APIs** | Resource hierarchy management | `/resources` |
| **Audit APIs** | Query audit logs | `/audit/logs` |

---

## 🔐 API Authentication & Headers

All API requests require authentication and include standard headers:

```
┌─────────────────────────────────────────────────────────────┐
│                    REQUIRED HEADERS                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Authorization: Bearer <jwt_token>                          │
│  X-Tenant-ID: tenant_acme_corp                              │
│  X-Request-ID: req_abc123  (for tracing)                    │
│  Content-Type: application/json                             │
│                                                              │
│  OPTIONAL:                                                  │
│  X-Idempotency-Key: idempotency_xyz  (for write operations) │
│  X-Consistency-Token: token_abc (for read-after-write)      │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 👤 Identity APIs

### 1. User Management

#### Create User
```http
POST /api/v1/users

Request:
{
  "email": "alice@acme.com",
  "display_name": "Alice Smith",
  "type": "HUMAN",
  "attributes": {
    "department": "engineering",
    "location": "NYC",
    "clearance_level": 3
  }
}

Response: 201 Created
{
  "user_id": "user_abc123",
  "email": "alice@acme.com",
  "display_name": "Alice Smith",
  "status": "ACTIVE",
  "type": "HUMAN",
  "attributes": {
    "department": "engineering",
    "location": "NYC",
    "clearance_level": 3
  },
  "created_at": "2024-01-15T10:00:00Z"
}
```

#### Get User
```http
GET /api/v1/users/{user_id}

Response: 200 OK
{
  "user_id": "user_abc123",
  "email": "alice@acme.com",
  "display_name": "Alice Smith",
  "status": "ACTIVE",
  "type": "HUMAN",
  "attributes": {...},
  "groups": [
    {"group_id": "group_engineering", "name": "Engineering"}
  ],
  "roles": [
    {"role_id": "role_developer", "name": "Developer", "scope": "global"}
  ],
  "created_at": "2024-01-15T10:00:00Z",
  "last_login_at": "2024-01-20T08:30:00Z"
}
```

#### Update User
```http
PATCH /api/v1/users/{user_id}

Request:
{
  "display_name": "Alice Johnson",
  "attributes": {
    "department": "platform"
  }
}

Response: 200 OK
{
  "user_id": "user_abc123",
  "email": "alice@acme.com",
  "display_name": "Alice Johnson",
  "attributes": {
    "department": "platform",
    "location": "NYC",
    "clearance_level": 3
  },
  "updated_at": "2024-01-25T14:00:00Z"
}
```

#### Disable/Enable User
```http
POST /api/v1/users/{user_id}/disable

Response: 200 OK
{
  "user_id": "user_abc123",
  "status": "INACTIVE",
  "disabled_at": "2024-01-25T14:00:00Z"
}

POST /api/v1/users/{user_id}/enable

Response: 200 OK
{
  "user_id": "user_abc123",
  "status": "ACTIVE",
  "enabled_at": "2024-01-25T14:00:00Z"
}
```

#### List Users
```http
GET /api/v1/users?status=ACTIVE&department=engineering&page_size=50&page_token=xyz

Response: 200 OK
{
  "users": [
    {"user_id": "user_abc123", "email": "alice@acme.com", ...},
    {"user_id": "user_def456", "email": "bob@acme.com", ...}
  ],
  "next_page_token": "abc123",
  "total_count": 150
}
```

---

### 2. Group Management

#### Create Group
```http
POST /api/v1/groups

Request:
{
  "name": "Engineering Team",
  "description": "All engineering staff",
  "type": "STATIC",
  "parent_group_id": null
}

Response: 201 Created
{
  "group_id": "group_engineering",
  "name": "Engineering Team",
  "description": "All engineering staff",
  "type": "STATIC",
  "member_count": 0,
  "created_at": "2024-01-15T10:00:00Z"
}
```

#### Create Dynamic Group (Attribute-based membership)
```http
POST /api/v1/groups

Request:
{
  "name": "NYC Employees",
  "description": "Auto-populated based on location",
  "type": "DYNAMIC",
  "membership_rule": {
    "attribute": "location",
    "operator": "equals",
    "value": "NYC"
  }
}

Response: 201 Created
{
  "group_id": "group_nyc_employees",
  "name": "NYC Employees",
  "type": "DYNAMIC",
  "membership_rule": {...},
  "member_count": 45,
  "created_at": "2024-01-15T10:00:00Z"
}
```

#### Add Members to Group
```http
POST /api/v1/groups/{group_id}/members

Request:
{
  "members": [
    {"user_id": "user_abc123"},
    {"user_id": "user_def456"},
    {"group_id": "group_frontend"}  // Nested group
  ],
  "expires_at": null  // Optional time-bound membership
}

Response: 200 OK
{
  "added": [
    {"user_id": "user_abc123", "added_at": "2024-01-15T10:00:00Z"},
    {"user_id": "user_def456", "added_at": "2024-01-15T10:00:00Z"},
    {"group_id": "group_frontend", "added_at": "2024-01-15T10:00:00Z"}
  ],
  "member_count": 35
}
```

#### Remove Members from Group
```http
DELETE /api/v1/groups/{group_id}/members

Request:
{
  "members": [
    {"user_id": "user_abc123"}
  ]
}

Response: 200 OK
{
  "removed": [
    {"user_id": "user_abc123", "removed_at": "2024-01-15T10:00:00Z"}
  ],
  "member_count": 34
}
```

#### List Group Members
```http
GET /api/v1/groups/{group_id}/members?include_nested=true

Response: 200 OK
{
  "members": [
    {
      "type": "user",
      "user_id": "user_abc123",
      "email": "alice@acme.com",
      "membership_type": "direct"
    },
    {
      "type": "user", 
      "user_id": "user_xyz789",
      "email": "charlie@acme.com",
      "membership_type": "inherited",
      "inherited_from": "group_frontend"
    },
    {
      "type": "group",
      "group_id": "group_frontend",
      "name": "Frontend Team"
    }
  ],
  "total_count": 35
}
```

---

## 🎭 Role APIs (RBAC)

### 1. Role Management

#### Create Role
```http
POST /api/v1/roles

Request:
{
  "name": "Editor",
  "description": "Can read and write documents",
  "parent_role_id": null,
  "permissions": [
    "document:read",
    "document:write",
    "document:comment",
    "folder:read",
    "folder:list"
  ]
}

Response: 201 Created
{
  "role_id": "role_editor",
  "name": "Editor",
  "description": "Can read and write documents",
  "type": "CUSTOM",
  "parent_role_id": null,
  "permissions": [
    {"permission": "document:read", "inherited": false},
    {"permission": "document:write", "inherited": false},
    ...
  ],
  "created_at": "2024-01-15T10:00:00Z"
}
```

#### Create Role with Inheritance
```http
POST /api/v1/roles

Request:
{
  "name": "Senior Editor",
  "description": "Editor with delete permissions",
  "parent_role_id": "role_editor",
  "permissions": [
    "document:delete",
    "document:share"
  ]
}

Response: 201 Created
{
  "role_id": "role_senior_editor",
  "name": "Senior Editor",
  "parent_role_id": "role_editor",
  "permissions": [
    // Inherited from parent
    {"permission": "document:read", "inherited": true},
    {"permission": "document:write", "inherited": true},
    {"permission": "document:comment", "inherited": true},
    {"permission": "folder:read", "inherited": true},
    {"permission": "folder:list", "inherited": true},
    // Directly assigned
    {"permission": "document:delete", "inherited": false},
    {"permission": "document:share", "inherited": false}
  ]
}
```

#### Get Role with Effective Permissions
```http
GET /api/v1/roles/{role_id}?expand=effective_permissions

Response: 200 OK
{
  "role_id": "role_senior_editor",
  "name": "Senior Editor",
  "parent_role_id": "role_editor",
  "role_hierarchy": ["role_editor", "role_senior_editor"],
  "direct_permissions": ["document:delete", "document:share"],
  "effective_permissions": [
    "document:read",
    "document:write", 
    "document:comment",
    "document:delete",
    "document:share",
    "folder:read",
    "folder:list"
  ]
}
```

---

### 2. Role Assignment

#### Assign Role to User (Global)
```http
POST /api/v1/role-assignments

Request:
{
  "principal_type": "user",
  "principal_id": "user_abc123",
  "role_id": "role_developer"
}

Response: 201 Created
{
  "assignment_id": "assign_001",
  "principal_type": "user",
  "principal_id": "user_abc123",
  "role_id": "role_developer",
  "scope": "global",
  "created_at": "2024-01-15T10:00:00Z"
}
```

#### Assign Role to User (Scoped to Resource)
```http
POST /api/v1/role-assignments

Request:
{
  "principal_type": "user",
  "principal_id": "user_abc123",
  "role_id": "role_admin",
  "resource_type": "project",
  "resource_id": "project_x"
}

Response: 201 Created
{
  "assignment_id": "assign_002",
  "principal_type": "user",
  "principal_id": "user_abc123",
  "role_id": "role_admin",
  "scope": "resource",
  "resource_type": "project",
  "resource_id": "project_x",
  "created_at": "2024-01-15T10:00:00Z"
}
```

#### Assign Role with Condition (Time-bound)
```http
POST /api/v1/role-assignments

Request:
{
  "principal_type": "group",
  "principal_id": "group_contractors",
  "role_id": "role_editor",
  "condition": {
    "time_range": {
      "start": "09:00",
      "end": "18:00",
      "timezone": "America/New_York",
      "days": ["MON", "TUE", "WED", "THU", "FRI"]
    }
  },
  "expires_at": "2024-06-30T23:59:59Z"
}

Response: 201 Created
{
  "assignment_id": "assign_003",
  "principal_type": "group",
  "principal_id": "group_contractors",
  "role_id": "role_editor",
  "condition": {...},
  "expires_at": "2024-06-30T23:59:59Z",
  "created_at": "2024-01-15T10:00:00Z"
}
```

#### List Role Assignments for Principal
```http
GET /api/v1/role-assignments?principal_type=user&principal_id=user_abc123

Response: 200 OK
{
  "assignments": [
    {
      "assignment_id": "assign_001",
      "role_id": "role_developer",
      "role_name": "Developer",
      "scope": "global"
    },
    {
      "assignment_id": "assign_002",
      "role_id": "role_admin",
      "role_name": "Administrator",
      "scope": "resource",
      "resource_type": "project",
      "resource_id": "project_x"
    }
  ]
}
```

#### Revoke Role Assignment
```http
DELETE /api/v1/role-assignments/{assignment_id}

Response: 204 No Content
```

---

## 📜 Policy APIs (ABAC)

### Create Policy
```http
POST /api/v1/policies

Request:
{
  "name": "Department Document Access",
  "description": "Users can access documents in their department",
  "effect": "ALLOW",
  "priority": 100,
  "principal_spec": {
    "type": "user",
    "attributes": {
      "status": "ACTIVE"
    }
  },
  "action_spec": {
    "actions": ["document:read", "document:write"]
  },
  "resource_spec": {
    "type": "document"
  },
  "conditions": [
    {
      "attribute": "subject.department",
      "operator": "equals",
      "value": {"ref": "resource.department"}
    }
  ]
}

Response: 201 Created
{
  "policy_id": "policy_dept_access",
  "name": "Department Document Access",
  "effect": "ALLOW",
  "priority": 100,
  "status": "ACTIVE",
  "version": 1,
  "created_at": "2024-01-15T10:00:00Z"
}
```

### Create Deny Policy (Higher Priority)
```http
POST /api/v1/policies

Request:
{
  "name": "Block External Access to Secrets",
  "description": "Prevent access to critical secrets from outside corporate network",
  "effect": "DENY",
  "priority": 1000,
  "principal_spec": {
    "type": "*"
  },
  "action_spec": {
    "actions": ["*"]
  },
  "resource_spec": {
    "type": "secret",
    "attributes": {
      "sensitivity": "critical"
    }
  },
  "conditions": [
    {
      "attribute": "context.ip_address",
      "operator": "not_in_cidr",
      "value": "10.0.0.0/8"
    }
  ]
}

Response: 201 Created
{
  "policy_id": "policy_block_external_secrets",
  "name": "Block External Access to Secrets",
  "effect": "DENY",
  "priority": 1000,
  ...
}
```

### Update Policy
```http
PATCH /api/v1/policies/{policy_id}

Request:
{
  "conditions": [
    {
      "attribute": "subject.department",
      "operator": "equals",
      "value": {"ref": "resource.department"}
    },
    {
      "attribute": "context.mfa_verified",
      "operator": "equals",
      "value": true
    }
  ]
}

Response: 200 OK
{
  "policy_id": "policy_dept_access",
  "version": 2,  // Incremented
  "updated_at": "2024-01-20T14:00:00Z"
}
```

### List Policies
```http
GET /api/v1/policies?effect=ALLOW&resource_type=document

Response: 200 OK
{
  "policies": [
    {
      "policy_id": "policy_dept_access",
      "name": "Department Document Access",
      "effect": "ALLOW",
      "priority": 100,
      "status": "ACTIVE"
    },
    ...
  ],
  "total_count": 25
}
```

### Test Policy (Dry Run)
```http
POST /api/v1/policies/test

Request:
{
  "policy_id": "policy_dept_access",
  "test_cases": [
    {
      "principal": {
        "type": "user",
        "id": "user_abc123",
        "attributes": {"department": "engineering", "status": "ACTIVE"}
      },
      "action": "document:read",
      "resource": {
        "type": "document",
        "id": "doc_xyz",
        "attributes": {"department": "engineering"}
      },
      "context": {}
    },
    {
      "principal": {
        "type": "user",
        "id": "user_def456",
        "attributes": {"department": "marketing", "status": "ACTIVE"}
      },
      "action": "document:read",
      "resource": {
        "type": "document",
        "id": "doc_xyz",
        "attributes": {"department": "engineering"}
      },
      "context": {}
    }
  ]
}

Response: 200 OK
{
  "results": [
    {
      "test_case": 0,
      "decision": "ALLOW",
      "matched_conditions": true,
      "evaluation_details": {
        "subject.department": "engineering",
        "resource.department": "engineering",
        "condition_result": true
      }
    },
    {
      "test_case": 1,
      "decision": "NO_MATCH",
      "matched_conditions": false,
      "evaluation_details": {
        "subject.department": "marketing",
        "resource.department": "engineering",
        "condition_result": false
      }
    }
  ]
}
```

---

## 🔗 Relationship APIs (ReBAC)

### Create Relationship (Direct Share)
```http
POST /api/v1/relationships

Request:
{
  "resource_type": "document",
  "resource_id": "readme.md",
  "relation": "viewer",
  "subject_type": "user",
  "subject_id": "bob"
}

Response: 201 Created
{
  "tuple_id": "tuple_001",
  "resource": "document:readme.md",
  "relation": "viewer",
  "subject": "user:bob",
  "created_at": "2024-01-15T10:00:00Z"
}
```

### Create Relationship (Group Access)
```http
POST /api/v1/relationships

Request:
{
  "resource_type": "project",
  "resource_id": "backend",
  "relation": "editor",
  "subject_type": "group",
  "subject_id": "engineering",
  "subject_relation": "member"
}

Response: 201 Created
{
  "tuple_id": "tuple_002",
  "resource": "project:backend",
  "relation": "editor",
  "subject": "group:engineering#member",
  "created_at": "2024-01-15T10:00:00Z"
}
```

### Create Parent Relationship (Hierarchy)
```http
POST /api/v1/relationships

Request:
{
  "resource_type": "document",
  "resource_id": "spec.md",
  "relation": "parent",
  "subject_type": "folder",
  "subject_id": "docs"
}

Response: 201 Created
{
  "tuple_id": "tuple_003",
  "resource": "document:spec.md",
  "relation": "parent",
  "subject": "folder:docs",
  "created_at": "2024-01-15T10:00:00Z"
}
```

### List Relationships for Resource
```http
GET /api/v1/relationships?resource_type=document&resource_id=readme.md

Response: 200 OK
{
  "relationships": [
    {
      "tuple_id": "tuple_001",
      "relation": "owner",
      "subject": "user:alice"
    },
    {
      "tuple_id": "tuple_002",
      "relation": "viewer",
      "subject": "user:bob"
    },
    {
      "tuple_id": "tuple_003",
      "relation": "parent",
      "subject": "folder:docs"
    }
  ]
}
```

### Delete Relationship
```http
DELETE /api/v1/relationships

Request:
{
  "resource_type": "document",
  "resource_id": "readme.md",
  "relation": "viewer",
  "subject_type": "user",
  "subject_id": "bob"
}

Response: 204 No Content
```

### Expand Relationships (Get all subjects with relation)
```http
GET /api/v1/relationships/expand?resource_type=folder&resource_id=docs&relation=viewer

Response: 200 OK
{
  "subjects": [
    {
      "subject": "user:alice",
      "path": ["folder:docs#owner"]  // Direct owner implies viewer
    },
    {
      "subject": "user:bob",
      "path": ["folder:docs#viewer"]  // Direct viewer
    },
    {
      "subject": "user:charlie",
      "path": [
        "folder:docs#parent",
        "project:backend#editor",
        "group:engineering#member"
      ]  // Inherited through hierarchy
    }
  ]
}
```

---

## ✅ Authorization APIs (Core Decision API)

### Check Authorization (Single)
```http
POST /api/v1/authorize/check

Request:
{
  "principal": {
    "type": "user",
    "id": "user_alice_123"
  },
  "action": "document:write",
  "resource": {
    "type": "document",
    "id": "project-x/readme.md"
  },
  "context": {
    "ip_address": "10.0.0.50",
    "timestamp": "2024-01-15T10:30:00Z",
    "mfa_verified": true
  }
}

Response: 200 OK
{
  "allowed": true,
  "decision_id": "dec_abc123",
  "reason": "Role 'editor' grants document:write permission",
  "evaluated_policies": [
    {
      "policy_id": "role_editor_permissions",
      "effect": "ALLOW",
      "matched": true
    }
  ],
  "resolution_path": {
    "principal": "user:alice",
    "roles": ["role_editor"],
    "groups": ["group_engineering"],
    "relation_path": null
  },
  "latency_ms": 0.45
}
```

### Check Authorization (Denied Example)
```http
POST /api/v1/authorize/check

Request:
{
  "principal": {
    "type": "user",
    "id": "user_bob_456"
  },
  "action": "document:delete",
  "resource": {
    "type": "document",
    "id": "project-x/readme.md"
  },
  "context": {
    "ip_address": "203.0.113.50"  // External IP
  }
}

Response: 200 OK
{
  "allowed": false,
  "decision_id": "dec_def456",
  "reason": "Explicit deny: External IP not allowed for delete operations",
  "evaluated_policies": [
    {
      "policy_id": "policy_block_external_delete",
      "effect": "DENY",
      "matched": true
    },
    {
      "policy_id": "role_editor_permissions",
      "effect": "ALLOW",
      "matched": true,
      "overridden": true  // DENY takes precedence
    }
  ],
  "latency_ms": 0.52
}
```

### Batch Authorization Check
```http
POST /api/v1/authorize/check-batch

Request:
{
  "principal": {
    "type": "user",
    "id": "user_alice_123"
  },
  "checks": [
    {
      "action": "document:read",
      "resource": {"type": "document", "id": "doc1"}
    },
    {
      "action": "document:write",
      "resource": {"type": "document", "id": "doc1"}
    },
    {
      "action": "document:delete",
      "resource": {"type": "document", "id": "doc1"}
    },
    {
      "action": "document:read",
      "resource": {"type": "document", "id": "doc2"}
    }
  ],
  "context": {
    "ip_address": "10.0.0.50"
  }
}

Response: 200 OK
{
  "results": [
    {"index": 0, "allowed": true, "reason": "Role editor"},
    {"index": 1, "allowed": true, "reason": "Role editor"},
    {"index": 2, "allowed": false, "reason": "No delete permission"},
    {"index": 3, "allowed": true, "reason": "Shared via group"}
  ],
  "summary": {
    "total": 4,
    "allowed": 3,
    "denied": 1
  },
  "latency_ms": 1.2
}
```

### List Accessible Resources
```http
POST /api/v1/authorize/list-resources

Request:
{
  "principal": {
    "type": "user",
    "id": "user_alice_123"
  },
  "action": "document:read",
  "resource_type": "document",
  "parent_resource": {
    "type": "folder",
    "id": "project-x"
  },
  "page_size": 100
}

Response: 200 OK
{
  "resources": [
    {"resource_id": "document:project-x/readme.md", "reason": "owner"},
    {"resource_id": "document:project-x/spec.md", "reason": "group:engineering#editor"},
    {"resource_id": "document:project-x/design.md", "reason": "role:developer"}
  ],
  "next_page_token": "token_xyz",
  "total_count": 45
}
```

### List Permissions for Principal on Resource
```http
POST /api/v1/authorize/list-permissions

Request:
{
  "principal": {
    "type": "user",
    "id": "user_alice_123"
  },
  "resource": {
    "type": "document",
    "id": "project-x/readme.md"
  }
}

Response: 200 OK
{
  "permissions": [
    {
      "action": "document:read",
      "allowed": true,
      "source": "role:editor"
    },
    {
      "action": "document:write",
      "allowed": true,
      "source": "role:editor"
    },
    {
      "action": "document:delete",
      "allowed": false,
      "source": null
    },
    {
      "action": "document:share",
      "allowed": true,
      "source": "relation:owner"
    }
  ]
}
```

---

## 📁 Resource APIs

### Register Resource
```http
POST /api/v1/resources

Request:
{
  "resource_id": "document:project-x/readme.md",
  "resource_type": "document",
  "parent_id": "folder:project-x",
  "owner_id": "user_alice_123",
  "attributes": {
    "department": "engineering",
    "classification": "internal"
  }
}

Response: 201 Created
{
  "resource_id": "document:project-x/readme.md",
  "resource_type": "document",
  "parent_id": "folder:project-x",
  "owner_id": "user_alice_123",
  "attributes": {...},
  "created_at": "2024-01-15T10:00:00Z"
}
```

### Get Resource with Hierarchy
```http
GET /api/v1/resources/{resource_id}?expand=hierarchy

Response: 200 OK
{
  "resource_id": "document:project-x/readme.md",
  "resource_type": "document",
  "owner_id": "user_alice_123",
  "attributes": {...},
  "hierarchy": [
    {"resource_id": "org:acme-corp", "type": "organization"},
    {"resource_id": "project:project-x", "type": "project"},
    {"resource_id": "folder:project-x", "type": "folder"},
    {"resource_id": "document:project-x/readme.md", "type": "document"}
  ],
  "inherited_policies": [
    {"policy_id": "policy_org_baseline", "from": "org:acme-corp"},
    {"policy_id": "policy_project_x", "from": "project:project-x"}
  ]
}
```

### Move Resource (Change Parent)
```http
PATCH /api/v1/resources/{resource_id}/move

Request:
{
  "new_parent_id": "folder:project-y"
}

Response: 200 OK
{
  "resource_id": "document:readme.md",
  "old_parent_id": "folder:project-x",
  "new_parent_id": "folder:project-y",
  "moved_at": "2024-01-20T14:00:00Z"
}
```

---

## 📊 Audit APIs

### Query Audit Logs
```http
GET /api/v1/audit/logs?
  start_time=2024-01-01T00:00:00Z&
  end_time=2024-01-31T23:59:59Z&
  principal_id=user_alice_123&
  decision=DENY&
  page_size=100

Response: 200 OK
{
  "logs": [
    {
      "log_id": "log_abc123",
      "timestamp": "2024-01-15T10:30:00Z",
      "event_type": "ACCESS_DECISION",
      "principal_id": "user:alice",
      "action": "document:delete",
      "resource_id": "document:secret.md",
      "decision": "DENY",
      "reason": "No delete permission",
      "policies_evaluated": ["policy_123"],
      "context": {
        "ip_address": "10.0.0.50"
      }
    },
    ...
  ],
  "next_page_token": "token_xyz",
  "total_count": 15
}
```

### Get Access History for Resource
```http
GET /api/v1/audit/resources/{resource_id}/access-history?days=30

Response: 200 OK
{
  "resource_id": "document:project-x/readme.md",
  "access_summary": {
    "total_accesses": 450,
    "unique_principals": 12,
    "by_action": {
      "document:read": 400,
      "document:write": 45,
      "document:share": 5
    },
    "denied_attempts": 3
  },
  "top_principals": [
    {"principal_id": "user:alice", "access_count": 200},
    {"principal_id": "user:bob", "access_count": 150}
  ]
}
```

---

## 🔄 API Response Codes

```
┌─────────────────────────────────────────────────────────────┐
│                   HTTP RESPONSE CODES                        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  2xx SUCCESS                                                │
│  ──────────                                                  │
│  200 OK              - Successful read/update               │
│  201 Created         - Successful create                    │
│  204 No Content      - Successful delete                    │
│                                                              │
│  4xx CLIENT ERRORS                                          │
│  ─────────────────                                           │
│  400 Bad Request     - Invalid request format               │
│  401 Unauthorized    - Missing/invalid authentication       │
│  403 Forbidden       - Authenticated but not authorized     │
│  404 Not Found       - Resource doesn't exist               │
│  409 Conflict        - Resource already exists/conflict     │
│  422 Unprocessable   - Semantic validation error            │
│  429 Too Many Reqs   - Rate limited                         │
│                                                              │
│  5xx SERVER ERRORS                                          │
│  ─────────────────                                           │
│  500 Internal Error  - Unexpected server error              │
│  503 Unavailable     - Service temporarily down             │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## ⏭️ What's Next?

With the APIs defined, let's design the system architecture:
1. **[03-basic-hld.md](./03-basic-hld.md)** - Initial High-Level Design
2. Deep dives into RBAC, ABAC, ReBAC implementations












