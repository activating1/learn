# Identity & Access Management (IAM) System Design

## 📚 What This Document Is About

We're designing a **comprehensive IAM system** similar to AWS IAM, that can handle:
- **Fine-grained access control** for millions of resources
- **Multiple authorization models** (RBAC, ABAC, ReBAC)
- **Sub-millisecond policy evaluation** at scale
- **Complete audit trail** for compliance
- **Hierarchical resource management** with inheritance

---

## 🎯 The Core Problem

```
Alice wants to access a file in a shared folder.

Seems simple? Here's what the system must answer in < 1ms:

1. WHO is Alice?
   - Is she authenticated?
   - What groups is she in?
   - What roles does she have?
   - What attributes describe her? (department, location, clearance)

2. WHAT is she trying to do?
   - Read? Write? Delete? Share?
   - Is this action allowed on this resource type?

3. ON WHAT resource?
   - What's the resource hierarchy? (org → project → folder → file)
   - What permissions are inherited from parent?
   - Are there explicit denies that override allows?

4. UNDER WHAT conditions?
   - Time-based restrictions? (business hours only)
   - Location-based? (only from corporate network)
   - MFA required?
   - Resource state conditions? (only if status=draft)

5. AND keep a record of everything for:
   - Security audits
   - Compliance (SOC2, HIPAA, GDPR)
   - Forensic investigation
```

---

## 🗺️ THE COMPLETE JOURNEY MAP

This is the progression of concepts and solutions:

| File | Topic | What You'll Learn |
|------|-------|-------------------|
| **[01-problem-statement.md](./01-problem-statement.md)** | Requirements | All the complexity of real-world IAM |
| **[02-api-design.md](./02-api-design.md)** | API Design | RESTful APIs for identity, policy, and authorization |
| **[HLD-01](./hld/01-identity-management.md)** | Identity Management | Users, Groups, Service Accounts, Federation |
| **[HLD-02](./hld/02-access-control-models.md)** | Access Control Models | RBAC, ABAC, ReBAC - when to use which |
| **[HLD-03](./hld/03-policy-engine.md)** | Policy Engine | How policies are evaluated efficiently |
| **[HLD-04](./hld/04-resource-hierarchy.md)** | Resource Hierarchy | Inheritance, effective permissions |
| **[HLD-05](./hld/05-final-architecture.md)** | Final Architecture | Putting it all together at scale |

---

## 🔑 KEY CONCEPTS YOU'LL LEARN

### 1. The Three Pillars of Access Control

```
┌─────────────────────────────────────────────────────────────────┐
│                    THE THREE PILLARS                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐ │
│   │  AUTHENTICATION │  │  AUTHORIZATION  │  │    AUDITING     │ │
│   │    (AuthN)      │  │    (AuthZ)      │  │                 │ │
│   │                 │  │                 │  │                 │ │
│   │  "WHO are you?" │  │ "WHAT can you  │  │ "WHAT did you   │ │
│   │                 │  │  do?"           │  │  do?"           │ │
│   │                 │  │                 │  │                 │ │
│   │  • Passwords    │  │  • Roles        │  │  • Access logs  │ │
│   │  • MFA          │  │  • Policies     │  │  • Change logs  │ │
│   │  • SSO/SAML     │  │  • Permissions  │  │  • Compliance   │ │
│   │  • OAuth/OIDC   │  │  • Conditions   │  │  • Forensics    │ │
│   └─────────────────┘  └─────────────────┘  └─────────────────┘ │
│                                                                  │
│   This case study focuses primarily on AUTHORIZATION (AuthZ)    │
│   but covers how it integrates with the other pillars.          │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 2. Access Control Models Comparison

```
┌──────────────────────────────────────────────────────────────────┐
│                  ACCESS CONTROL MODELS                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                   │
│  RBAC (Role-Based Access Control)                                │
│  ─────────────────────────────────                               │
│  User → Role → Permissions                                       │
│  "Admins can delete any resource"                                │
│  ✅ Simple to understand and manage                              │
│  ❌ Role explosion in complex systems                            │
│                                                                   │
│  ABAC (Attribute-Based Access Control)                           │
│  ─────────────────────────────────────                           │
│  User Attributes + Resource Attributes + Environment → Decision │
│  "Users from Engineering can access Engineering documents"       │
│  ✅ Very flexible, handles complex scenarios                     │
│  ❌ Policies can become complex, harder to audit                 │
│                                                                   │
│  ReBAC (Relationship-Based Access Control)                       │
│  ──────────────────────────────────────────                      │
│  User → Relationship → Resource                                  │
│  "Users can edit documents they own or are shared with them"     │
│  ✅ Natural for collaborative systems (Google Docs, etc.)        │
│  ❌ Requires graph database for efficient traversal              │
│                                                                   │
│  REAL SYSTEMS (like AWS IAM, Google Cloud IAM):                  │
│  Use a COMBINATION of all three models!                          │
│                                                                   │
└──────────────────────────────────────────────────────────────────┘
```

### 3. The Policy Evaluation Challenge

```
┌──────────────────────────────────────────────────────────────────┐
│              POLICY EVALUATION CHALLENGE                          │
├──────────────────────────────────────────────────────────────────┤
│                                                                   │
│  SCALE:                                                          │
│  • 10,000+ users                                                 │
│  • 1,000+ roles                                                  │
│  • 100,000+ policies                                             │
│  • 10,000,000+ resources                                         │
│  • 1,000,000+ authorization requests/second                      │
│                                                                   │
│  LATENCY REQUIREMENT:                                            │
│  • < 1ms per authorization decision                              │
│  • Every API call needs authorization                            │
│  • Slow authorization = slow everything                          │
│                                                                   │
│  THE QUESTION:                                                   │
│  How do you evaluate complex policies across millions of         │
│  resources in under 1 millisecond?                               │
│                                                                   │
│  TECHNIQUES WE'LL EXPLORE:                                       │
│  ├── Policy compilation to efficient data structures             │
│  ├── Aggressive caching with smart invalidation                  │
│  ├── Pre-computation of effective permissions                    │
│  └── Distributed policy evaluation                               │
│                                                                   │
└──────────────────────────────────────────────────────────────────┘
```

---

## 📁 Documentation Structure

```
iam_design/
├── README.md                           # ← YOU ARE HERE
├── 01-problem-statement.md             # Requirements & Constraints
├── 02-api-design.md                    # RESTful API Design
│
├── hld/                                # High-Level Design
│   ├── 01-identity-management.md       # Users, Groups, Service Accounts
│   ├── 02-access-control-models.md     # RBAC, ABAC, ReBAC deep dive
│   ├── 03-policy-engine.md             # Policy language & evaluation
│   ├── 04-resource-hierarchy.md        # Hierarchy & inheritance
│   └── 05-final-architecture.md        # Complete system architecture
│
├── lld/                                # Low-Level Design
│   ├── 01-data-models.md               # Database schemas
│   └── 02-implementation.md            # Code examples
│
└── src/                                # Reference implementation
```

---

## 🚀 Reading Order

**Follow this exact order to understand the progression:**

1. **[01-problem-statement.md](./01-problem-statement.md)** - What are we building?
2. **[02-api-design.md](./02-api-design.md)** - What's the API?
3. **[hld/01-identity-management.md](./hld/01-identity-management.md)** - Identity foundations
4. **[hld/02-access-control-models.md](./hld/02-access-control-models.md)** - RBAC vs ABAC vs ReBAC
5. **[hld/03-policy-engine.md](./hld/03-policy-engine.md)** - Policy evaluation engine
6. **[hld/04-resource-hierarchy.md](./hld/04-resource-hierarchy.md)** - Resource hierarchy
7. **[hld/05-final-architecture.md](./hld/05-final-architecture.md)** - Put it all together

---

## 💡 Quick Answers to Common Questions

### Q: What's the difference between Role and Permission?
**A:** A **Permission** is an atomic access right (e.g., "read:document"). A **Role** is a collection of permissions bundled together for convenience (e.g., "Editor" role has read, write, comment permissions).

### Q: Why not just use RBAC for everything?
**A:** RBAC works well for coarse-grained access but leads to "role explosion" when you need fine-grained control. Example: You'd need roles like "NYC-Office-Engineering-Senior-ReadWrite" for every combination of attributes.

### Q: What is a Policy vs Permission?
**A:** A **Permission** is a simple allow/deny. A **Policy** is a rule that can include conditions: "Allow read on documents IF user.department == resource.department AND time is business hours".

### Q: How does AWS IAM handle "Deny takes precedence"?
**A:** AWS uses explicit deny > explicit allow > implicit deny. If ANY policy says "Deny", access is denied regardless of any "Allow" policies.

### Q: What is Zanzibar?
**A:** Google's global authorization system that powers Google Drive, Google Cloud, etc. It uses ReBAC with a "tuple-based" model: (user, relation, object). We'll study its architecture.

---

## 📊 Final Architecture Preview

```
┌─────────────────────────────────────────────────────────────────────┐
│                    THE COMPLETE IAM SYSTEM                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [Client Request] → [API Gateway] → [Auth Middleware]              │
│                                            │                         │
│                                            ▼                         │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │                    POLICY DECISION POINT (PDP)              │    │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │    │
│   │  │ Identity    │  │ Policy      │  │ Resource            │ │    │
│   │  │ Resolver    │  │ Evaluator   │  │ Hierarchy Resolver  │ │    │
│   │  └─────────────┘  └─────────────┘  └─────────────────────┘ │    │
│   └────────────────────────────────────────────────────────────┘    │
│                          │                                           │
│            ┌─────────────┼─────────────┐                            │
│            ▼             ▼             ▼                            │
│   ┌──────────────┐ ┌──────────────┐ ┌──────────────┐                │
│   │  Identity    │ │   Policy     │ │  Resource    │                │
│   │   Store      │ │   Store      │ │   Store      │                │
│   │ (Users,Groups│ │ (Policies,   │ │ (Hierarchy,  │                │
│   │  Roles)      │ │  Roles)      │ │  Permissions)│                │
│   └──────────────┘ └──────────────┘ └──────────────┘                │
│                                                                      │
│   [Audit Logger] ←── All access decisions are logged                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📖 References

- [AWS IAM Documentation](https://docs.aws.amazon.com/IAM/latest/UserGuide/)
- [Google Cloud IAM](https://cloud.google.com/iam/docs/overview)
- [Google Zanzibar Paper](https://research.google/pubs/pub48190/)
- [NIST RBAC Model](https://csrc.nist.gov/projects/role-based-access-control)
- [XACML Standard](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)
- [Open Policy Agent (OPA)](https://www.openpolicyagent.org/)
- [SpiceDB (Open Source Zanzibar)](https://authzed.com/spicedb)

