# 🔄 Scalable Workflow Automation Platform Design

## System Overview

Design a **Workato/Zapier-like** workflow automation platform that enables users to connect different applications and automate workflows through triggers, actions, and complex orchestration.

## What is Workflow Automation?

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                           WORKFLOW AUTOMATION CONCEPT                                     │
└─────────────────────────────────────────────────────────────────────────────────────────┘

    USER DEFINES A WORKFLOW ("Recipe" or "Zap"):
    
    ┌────────────────┐     ┌────────────────┐     ┌────────────────┐     ┌────────────────┐
    │    TRIGGER     │     │    ACTION 1    │     │    ACTION 2    │     │    ACTION 3    │
    │                │     │                │     │                │     │                │
    │  "When new     │────▶│  "Create row   │────▶│  "Send Slack   │────▶│  "Add to       │
    │   email in     │     │   in Google    │     │   notification"│     │   Salesforce"  │
    │   Gmail"       │     │   Sheets"      │     │                │     │                │
    └────────────────┘     └────────────────┘     └────────────────┘     └────────────────┘
    
    When the trigger fires, all actions execute in sequence (or parallel based on config)
```

## Key Features to Support

| Feature | Description | Examples |
|---------|-------------|----------|
| **Triggers** | Events that start workflows | Webhook, Scheduled, Polling (check for new data) |
| **Actions** | Operations performed on apps | Create record, Send message, Update data |
| **Connectors** | Integrations with 3rd party apps | Slack, Gmail, Salesforce, Stripe, etc. |
| **Data Mapping** | Transform data between steps | Field mapping, formulas, filters |
| **Branching** | Conditional logic in workflows | If/Else, Switch, Loops |
| **Error Handling** | Graceful failure management | Retry, Fallback, Alerting |
| **Workflow History** | Audit trail of executions | Logs, Replay, Debugging |

## Scale Targets

- **1M+ active workflows**
- **100M+ workflow executions/day**
- **10,000+ connected applications**
- **99.99% availability**
- **Sub-second trigger detection**

---

## Documents

| # | Document | Description |
|---|----------|-------------|
| 1 | [Requirements & Entities](./hld/01-requirements-and-entities.md) | Functional/Non-functional requirements, core entities, schemas |
| 2 | [API Design](./hld/02-api-design.md) | REST APIs for workflow management and execution |
| 3 | [Basic HLD (V1)](./hld/03-basic-hld.md) | Naive architecture with identified problems |
| 4 | [Deep Dives](./hld/04-deep-dives.md) | All optimization deep dives in one document |
| 5 | [Final HLD](./hld/05-final-hld.md) | Production-ready architecture with all optimizations |

---

## Architecture Preview

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                                 HIGH-LEVEL OVERVIEW                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

                              ┌─────────────────────┐
                              │   EXTERNAL APPS     │
                              │  (Slack, Gmail...)  │
                              └──────────┬──────────┘
                                         │
                              ┌──────────▼──────────┐
                              │   TRIGGER LAYER     │
                              │  Webhooks/Polling   │
                              └──────────┬──────────┘
                                         │
                              ┌──────────▼──────────┐
                              │  ORCHESTRATION      │
                              │     ENGINE          │
                              └──────────┬──────────┘
                                         │
                   ┌─────────────────────┼─────────────────────┐
                   │                     │                     │
          ┌────────▼────────┐   ┌────────▼────────┐   ┌────────▼────────┐
          │  Action Workers │   │  Action Workers │   │  Action Workers │
          │   (Execute)     │   │   (Execute)     │   │   (Execute)     │
          └────────┬────────┘   └────────┬────────┘   └────────┬────────┘
                   │                     │                     │
                   └─────────────────────┼─────────────────────┘
                                         │
                              ┌──────────▼──────────┐
                              │   EXTERNAL APPS     │
                              │  (Salesforce, DB...)│
                              └─────────────────────┘
```

---

[Start Reading: Requirements & Entities →](./hld/01-requirements-and-entities.md)





