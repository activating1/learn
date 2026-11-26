
# ChatGPT System Design — Staff-Level Interview Notes

## 1. Problem statement

Design a large-scale conversational AI platform similar to ChatGPT.

The system should support:

- Creating and managing conversations.
- Sending user messages and receiving streaming assistant responses.
- Maintaining conversation history and context.
- Executing tools and external actions.
- Supporting different models and model capabilities.
- Handling large-scale concurrent inference workloads.
- Supporting attachments, multimodal inputs, and long conversations.

**Design principle:** Separate the conversational control plane from the inference execution plane and the durable conversation storage layer.

These are logical boundaries; they do not necessarily need to be separate microservices.

---

# 2. Functional requirements

### Core requirements

1. Create, list, retrieve, rename, and delete conversations.
2. Send messages and receive streaming responses.
3. Maintain ordered conversation history.
4. Support assistant messages, tool calls, and tool results.
5. Execute tools and continue model generation.
6. Support conversation context management and long histories.
7. Support attachments and multimodal inputs.
8. Handle interrupted, cancelled, and retried generations.

### Non-functional requirements

| Requirement       | Design consideration                                        |
| ----------------- | ----------------------------------------------------------- |
| High availability | Replicated services and storage                             |
| Scalability       | Horizontally scalable APIs, storage, and GPU pools          |
| Low latency       | Streaming, efficient routing, batching                      |
| Durability        | Persist user messages before inference                      |
| Consistency       | Ordered messages and read-after-write within a conversation |
| Fairness          | Per-user quotas and weighted scheduling                     |
| Fault tolerance   | Retries, idempotency, worker recovery                       |
| Cost efficiency   | Batching, caching, model routing, GPU utilization           |
| Security          | Authentication, authorization, isolation, encryption        |

---

# 3. Core entities

| Entity          | Important fields                                    |
| --------------- | --------------------------------------------------- |
| User            | user_id, account metadata, quota                    |
| Conversation    | conversation_id, user_id, title, timestamps, status |
| Message         | message_id, conversation_id, sequence, role, status |
| MessagePart     | type, content, attachment reference                 |
| Generation      | generation_id, model, status, token usage           |
| ToolExecution   | execution_id, tool, arguments, result, status       |
| Attachment      | file_id, object reference, metadata                 |
| ModelDeployment | model, version, region, capacity                    |
| Worker          | worker_id, model, health, available capacity        |

A conversation contains an ordered sequence of messages. A single user turn may produce multiple assistant messages, tool calls, and tool results.

Message roles commonly include:

- User
- Assistant
- Tool

A message may contain multiple parts rather than just a text string.

---

# 4. APIs — brief view

| API                               | Purpose                                  |
| --------------------------------- | ---------------------------------------- |
| POST /conversations               | Create conversation                      |
| GET /conversations                | List user's conversations                |
| GET /conversations/{id}           | Get conversation metadata                |
| GET /conversations/{id}/messages  | Paginated history                        |
| POST /conversations/{id}/messages | Append user message and start generation |
| GET /generations/{id}             | Get generation status                    |
| POST /generations/{id}/cancel     | Cancel generation                        |
| DELETE /conversations/{id}        | Delete conversation                      |

The message submission API should support an idempotency key.

Streaming can use SSE or WebSockets. SSE is a straightforward option for server-to-client token streaming; WebSockets are useful when persistent bidirectional communication is needed.

---

# 5. High-level architecture

```
                         CLIENT
                            |
                     API Gateway
                            |
                  Authentication / Quota
                            |
                    Conversation API
                            |
                    Orchestrator
                     /          \
                    /            \
          Conversation        Model Gateway
             Storage               |
                 |             Model Router
                 |                 |
                 |          Admission Controller
                 |                 |
                 |          Model-specific Queues
                 |                 |
                 |          Inference Scheduler
                 |                 |
                 |            GPU Workers
                 |                 |
                 |          Inference Runtime
                 |                 |
                 |          Token Generation
                 |                 |
                 |          Streaming Service
                 |                 |
                 +-------------- CLIENT

                  Tool Execution Service
                         |
                    External Tools
```

Additional supporting systems:

- Conversation metadata and message stores.
- Cache.
- Object storage.
- Model deployment registry.
- Worker health and capacity registry.
- Autoscaler.
- Quota and priority management.
- Observability and billing/usage accounting.

## Component responsibilities

| Component            | Responsibility                                       |
| -------------------- | ---------------------------------------------------- |
| API Gateway          | Authentication, request validation, rate limits      |
| Conversation API     | Conversation and message APIs                        |
| Orchestrator         | Controls the lifecycle of a user turn                |
| Storage Service      | Durable history, ordering, pagination                |
| Model Gateway        | Common interface to model deployments                |
| Model Router         | Chooses which model/deployment                       |
| Admission Controller | Accepts, queues, defers, or rejects overload         |
| Request Queue        | Buffers accepted inference requests                  |
| Inference Scheduler  | Selects a suitable GPU replica                       |
| Inference Runtime    | Executes model computation                           |
| Continuous Batcher   | Groups active sequences for each execution iteration |
| KV Cache Manager     | Manages inference attention state                    |
| Streaming Service    | Delivers tokens to the client                        |
| Tool Executor        | Runs tool calls and returns results                  |
| Autoscaler           | Adjusts capacity based on demand                     |

**Important distinction:** These are logical responsibilities, not necessarily separate services.

A practical deployment could group:

1. API and conversation frontend.
2. Inference control plane.
3. GPU inference runtime.
4. Storage infrastructure.
5. Tool execution infrastructure.

---

# 6. End-to-end request flow

Example: User asks, "Find the latest weather in Pune."

1. Client sends a message with conversation ID and idempotency key.
2. API Gateway authenticates and applies request limits.
3. Conversation service validates ownership.
4. User message is durably persisted.
5. Orchestrator loads recent conversation context and relevant instructions.
6. Model Gateway receives the model request.
7. Model Router selects a suitable model deployment.
8. Admission Controller checks quota, queue delay, and capacity.
9. Request enters the appropriate model queue.
10. Inference Scheduler assigns a GPU replica.
11. Inference Runtime executes prefill and decode.
12. Model emits a tool call.
13. Orchestrator invokes Tool Executor.
14. Tool result is appended to conversation history.
15. Orchestrator sends the updated context back to the model.
16. Model generates its final response.
17. Streaming Service sends tokens to the client.
18. Assistant message is finalized in storage.
19. Usage and generation metadata are recorded.

The orchestration layer manages the multi-step lifecycle. The inference runtime should not own the entire conversation lifecycle.

---

# 7. Inference subsystem — deep dive

This is one of the most important scaling challenges because GPU resources are expensive and model execution is stateful.

## 7.1 Why a naive inference system fails

Naive design:

```
API -> Single Queue -> GPU Workers
```

Problems:

- Central queue becomes a bottleneck.
- Different models compete for the same capacity.
- Long requests cause head-of-line blocking.
- Static batching wastes GPU capacity.
- KV cache memory gets exhausted.
- Prefill and decode workloads interfere.
- Retries can cause duplicate or wasted computation.
- GPU worker failures interrupt active generations.

## 7.2 Improved inference architecture

```
Model Gateway
      |
Model Router
      |
Admission Controller
      |
Model-specific Queues
      |
Distributed Inference Scheduler
      |
GPU Replica Pools
      |
Inference Runtime
  ├── Continuous Batcher
  ├── KV Cache Manager
  ├── Prefill Execution
  └── Decode Execution
      |
Streaming Service
```

### Model Router

Chooses the model or deployment based on:

- User-selected model.
- Capability requirements.
- Latency and cost targets.
- Model availability.
- Deployment version.

It answers: **Which model should handle this request?**

### Admission Controller

Checks whether the system can accept the request.

Inputs:

- User quota.
- Tenant concurrency.
- Queue delay.
- Available GPU capacity.
- KV cache capacity.
- Priority.

It can accept, defer, or reject requests.

Without it, queues grow without bound and latency becomes unpredictable.

### Request Queue

Buffers accepted work while GPU capacity is unavailable.

Use separate queues or scheduling classes for:

- Different model families.
- Different priorities.
- Potentially prefill and decode workloads.

Queues should be bounded and support backpressure.

### Inference Scheduler

Chooses the GPU replica that should execute a request.

It considers:

- Model compatibility.
- GPU availability.
- Current active sequences.
- KV cache capacity.
- Queue delay.
- GPU topology and locality.
- Worker health.

It answers: **Where should the request execute?**

It should not make token-by-token scheduling decisions.

### Inference Runtime

Executes actual model computation on GPUs.

Examples of runtime technologies include vLLM and TensorRT-LLM.

It manages:

- Model weights.
- Tensor execution.
- Prefill and decode.
- Active sequences.
- Batching.
- KV cache.

It answers: **How is the model executed?**

---

## 7.3 Continuous batching

Static batching:

- Collect a fixed group of requests.
- Execute them together.
- Wait for the entire batch to finish.

Problem: short requests can wait behind long requests, and GPU capacity may be wasted.

Continuous batching:

- Add new requests as capacity becomes available.
- Remove completed sequences.
- Recompute the active batch at each generation iteration.

This improves GPU utilization and request throughput.

The continuous batcher typically lives inside the inference runtime.

**Do not confuse it with the inference scheduler:**

- Inference scheduler selects a GPU replica.
- Continuous batcher selects active sequences to execute on that GPU.

## 7.4 KV cache

Autoregressive generation repeatedly uses the previous tokens' attention keys and values.

Without KV caching, the model would repeatedly recompute attention state for the entire preceding sequence.

KV cache stores those intermediate K/V tensors.

Approximate memory requirement:

```
KV memory =
  2 × layers
    × KV heads
    × head dimension
    × sequence length
    × active sequences
    × bytes per element
```

The factor 2 accounts for keys and values.

KV cache is a major GPU memory constraint. A request may be compute-feasible but impossible to admit because there is insufficient KV memory.

### PagedAttention

PagedAttention divides KV cache into fixed-size blocks.

- Logical token blocks map to physical memory blocks.
- Blocks can be allocated and released dynamically.
- Reduces memory fragmentation.
- Helps manage variable-length sequences.
- Can enable prefix/block reuse where supported.

This is an inference runtime memory-management technique, not an external cache service.

## 7.5 Prefill and decode

| Phase   | Work                                     | Main concern                           |
| ------- | ---------------------------------------- | -------------------------------------- |
| Prefill | Process prompt tokens and build KV cache | Compute and time-to-first-token        |
| Decode  | Generate subsequent tokens               | Memory bandwidth and per-token latency |

Metrics:

- TTFT: Time to First Token.
- TPOT: Time Per Output Token.
- Tokens per second.
- GPU utilization.
- KV cache utilization.

### Disaggregated prefill/decode

We can use separate GPU pools:

```
Prefill Pool -> KV Transfer -> Decode Pool
```

Benefits:

- Independent scaling.
- Different hardware/runtime optimization.
- Reduced interference between phases.

Costs:

- KV transfer bandwidth and latency.
- More coordination.
- More complex failure recovery.
- Possible loss of locality.

This is useful at sufficiently large scale, but not always worth the added complexity.

## 7.6 Inference fairness and autoscaling

Use:

- Weighted fair scheduling.
- Per-user concurrency limits.
- Priority classes.
- Aging to prevent starvation.
- Per-model capacity management.

Autoscale using:

- Queue delay.
- Pending requests.
- GPU utilization.
- KV cache pressure.
- Prefill and decode throughput.
- TTFT and TPOT.

GPU provisioning and model loading take time, so warm capacity and predictive scaling may be needed.

## 7.7 Inference failures

Example: a GPU worker crashes halfway through generation.

Possible recovery:

1. Detect worker failure.
2. Mark its active generations as interrupted.
3. Decide whether the generation is resumable.
4. Reassign work if possible.
5. Recompute lost state if KV cache is unavailable.
6. Resume or restart generation according to policy.

Exact-once inference execution is generally unrealistic. Use at-least-once dispatch where appropriate, with generation IDs, controlled retries, and deduplicated externally visible effects.

---

# 8. Conversation storage — deep dive

Conversation storage has a different scaling profile from inference.

It handles:

- Very high write volume.
- Recent-history reads.
- Conversation listing.
- Long-lived history.
- Concurrent requests.
- Streaming response lifecycle.
- Large attachments.

Do not treat it as a simple CRUD database.

## 8.1 Illustrative load estimate

Design assumptions, not actual OpenAI traffic:

| Metric                     | Assumption |
| -------------------------- | ---------- |
| Daily active users         | 100M       |
| Messages per user/day      | 20         |
| Logical message writes/day | 2B         |
| Average logical writes/sec | \~23K      |
| Peak multiplier            | 5×         |
| Peak logical writes/sec    | \~116K     |

If there are 2–3 physical storage operations per logical message, peak physical operations could reach approximately 230K–350K/sec.

At 2 KB per message, raw payload volume is approximately 4 TB/day, or 1.46 PB/year.

This excludes replication, indexes, metadata, attachments, and backups.

The estimate establishes why horizontal partitioning and bounded database concurrency are necessary.

## 8.2 Data model

### Conversation metadata

```
{
  "conversation_id": "conv_123",
  "user_id": "user_456",
  "title": "System design discussion",
  "created_at": 1795700000,
  "updated_at": 1795701200,
  "last_message_seq": 108,
  "status": "active"
}
```

### Message record

```
{
  "conversation_id": "conv_123",
  "sequence": 108,
  "message_id": "msg_789",
  "role": "assistant",
  "content_ref": "blob_abc",
  "status": "completed",
  "created_at": 1795701200
}
```

### Message content

```
{
  "message_id": "msg_789",
  "parts": [
    {"type": "text", "text": "Here is the answer"},
    {"type": "attachment", "ref": "file_123"}
  ]
}
```

Small content can be stored inline. Large content and binary attachments can be externalized to object storage.

Avoid a separate content-store lookup for every ordinary small text message.

## 8.3 Separate access patterns

| Data                    | Partition key   | Sort key                     |
| ----------------------- | --------------- | ---------------------------- |
| Message history         | conversation_id | sequence                     |
| User conversation index | user_id         | updated_at + conversation_id |
| Large content           | content_id      | —                            |

Why separate these?

- History retrieval is conversation-oriented.
- Conversation listing is user-oriented.
- Large attachments have different storage and lifecycle needs.

We may use separate tables or stores optimized for each access pattern.

## 8.4 Message ordering

Messages require a monotonically increasing sequence within a conversation.

Example:

```
conv_123

last_sequence = 108

atomic increment -> 109
atomic increment -> 110
```

A conditional atomic update can allocate the next sequence.

This serializes writes within one conversation, but different conversations can proceed independently.

A hot conversation may require a per-conversation serialized writer or actor-like coordinator.

**Important:** Sequence allocation alone does not guarantee ordered visibility.

If sequence 110 is persisted before 109, readers may see a gap. Strict visible ordering requires serializing the complete append or using a transactional append.

Possible approaches:

1. Transactionally allocate sequence and insert the message.
2. Use an ordered per-conversation writer.
3. Track committed progress separately from allocated sequence.

Never assume sequence numbers are contiguous if failed writes can leave gaps.

## 8.5 Partitioning long conversations

A conversation can grow very large.

Start with:

```
Partition key = conversation_id
Sort key = sequence
```

If partition size or throughput becomes a problem, use sequence-range buckets:

```
partition_key = conversation_id + bucket_id
sort_key = sequence

bucket_id = floor(sequence / 1000)
```

Example:

- Sequences 1–1000 → bucket 0.
- Sequences 1001–2000 → bucket 1.
- Sequences 2001–3000 → bucket 2.

The metadata's latest committed sequence helps locate the newest bucket.

Introduce this complexity when actual partition limits justify it.

## 8.6 Write path

```
Client
  |
Conversation API
  |
Validate ownership + idempotency
  |
Allocate sequence
  |
Persist user message
  |
Update conversation metadata
  |
Acknowledge
  |
Start inference
```

Persist the user message before starting inference.

Use idempotency keys so client retries do not create duplicate logical messages.

For assistant responses:

- Create a pending/streaming message.
- Stream tokens independently to the client.
- Periodically checkpoint if the durability requirement justifies it.
- Finalize the message on completion.
- Mark interrupted or failed on errors.

Do not synchronously persist every generated token into the main message database.

## 8.7 Read path

Use cursor-based pagination:

```
SELECT *
FROM messages
WHERE conversation_id = ?
  AND sequence < ?
ORDER BY sequence DESC
LIMIT 50;
```

Avoid large OFFSET pagination.

The model generally needs a bounded context, not the entire conversation.

Potential caching:

- Conversation metadata.
- Recent conversation lists.
- Frequently accessed recent message windows.

The durable message store remains the source of truth.

---

# 9. Worker connection pools

At high scale, database connections can become a bottleneck independently of query throughput.

Example:

```
500 service instances
32 database shards
10 connections per shard per instance

500 × 32 × 10 = 160,000 potential connections
```

This can overwhelm the database.

### Application-side connection pooling

Each storage worker:

1. Gets a reusable connection.
2. Executes a query.
3. Returns the connection to the pool.
4. Allows another request to reuse it.

### Database-side proxy/pooler

A database proxy can:

- Limit backend connections.
- Multiplex clients where supported.
- Perform health checks.
- Route connections.
- Protect the database from connection spikes.

For PostgreSQL, PgBouncer is a familiar example. Transaction pooling improves multiplexing but has session-state limitations.

### Two deployment patterns

**Pattern A: Pool per storage-service instance**

Simpler and usually a good starting point.

**Pattern B: Dedicated storage workers**

API workers send storage commands to a smaller worker fleet that owns shard-aware pools.

Adds a network hop but provides centralized control over connection usage and backpressure.

Do not introduce Pattern B unless the simpler pattern is insufficient.

### Pool controls

| Control               | Purpose                                 |
| --------------------- | --------------------------------------- |
| Maximum connections   | Prevent connection exhaustion           |
| In-flight query limit | Bound database concurrency              |
| Connection timeout    | Avoid indefinite waits                  |
| Query timeout         | Bound slow operations                   |
| Idle timeout          | Reclaim unused connections              |
| Circuit breaker       | Stop repeated calls to unhealthy shards |
| Bounded queue         | Prevent unbounded request accumulation  |

**Connection pooling is not request queuing.**

When connections are exhausted, requests may wait briefly in a bounded queue. Once that queue fills, apply backpressure or reject requests.

Use per-shard limits so one hot shard cannot consume all database concurrency.

## 9.1 Shard routing

Simple starting point:

```
shard_id = hash(conversation_id) % shard_count
```

But changing shard count moves many keys.

A more flexible architecture:

```
conversation_id
      |
logical partition
      |
shard map
      |
physical database shard
```

Use logical/virtual partitions or consistent hashing.

Shard migration:

1. Copy existing data.
2. Catch up ongoing writes.
3. Switch routing.
4. Validate.
5. Retire old data after confirmation.

---

# 10. Database-first vs event-log-first vs hybrid

Three possible storage designs:

| Design          | Advantages                                          | Trade-offs                                      |
| --------------- | --------------------------------------------------- | ----------------------------------------------- |
| Database-first  | Simple reads, transactions, immediate visibility    | Database handles all write pressure             |
| Event-log-first | Durable ordered writes, replay, decoupled consumers | Materialized views may be eventually consistent |
| Hybrid          | Durable log plus read-optimized database            | More components and operational complexity      |

### Database-first

Write messages directly to partitioned storage.

Useful when transactional writes and immediate reads are the priority.

### Event-log-first

Append events to a partitioned log, then asynchronously materialize message history and metadata.

Useful for replay, multiple consumers, and decoupled processing.

But asynchronous materialization introduces read-after-write complexity.

### Hybrid

Use an ordered durable log for the write path and a database optimized for reads.

This is a possible large-scale design, but it should not be assumed to be necessary. A transactional partitioned database may be sufficient.

**Interview recommendation:** Explain the trade-off first. Select the hybrid architecture only if write decoupling, replay, or multiple downstream consumers justify it.

---

# 11. Failure handling and correctness

| Failure                    | Strategy                                        |
| -------------------------- | ----------------------------------------------- |
| API worker crash           | Client retry with idempotency key               |
| Duplicate submission       | Deduplicate using request/message ID            |
| Database timeout           | Bounded exponential retry                       |
| Shard unavailable          | Replica failover or retryable error             |
| Pool exhausted             | Bounded wait and backpressure                   |
| Metadata update fails      | Reconcile from durable message records          |
| GPU worker crashes         | Mark generation interrupted and recover/restart |
| Tool execution retries     | Tool idempotency key and execution state        |
| Streaming connection drops | Reconnect/status lookup where supported         |

Correctness principles:

- User messages should be durable before inference begins.
- Message order is scoped to a conversation, not global.
- Retries must not create duplicate logical messages.
- Generation execution is not guaranteed to be exactly once.
- Tool side effects need their own idempotency controls.
- The system must distinguish allocated, persisted, committed, streaming, completed, and interrupted states.

---

# 12. Deep dives still to cover

The following are important gaps in our discussion. Prioritize them during a Staff-level interview.

## Priority 1 — Core architecture gaps

| Deep dive                  | Why it matters                                                                       |
| -------------------------- | ------------------------------------------------------------------------------------ |
| Orchestrator state machine | Owns the lifecycle across model calls, tools, retries, and cancellation              |
| Context management         | Determines which history, system instructions, and summaries enter the model context |
| Multi-region architecture  | Availability, data residency, routing, replication, and failover                     |
| Tool execution             | Sandboxing, timeouts, idempotency, retries, and untrusted tool output                |
| Streaming protocol         | Disconnects, buffering, backpressure, cancellation, and reconnection                 |
| Conversation consistency   | Concurrent user turns, optimistic concurrency, ordering, and conflict handling       |

## Priority 2 — Inference optimization

| Deep dive                     | Why it matters                                                    |
| ----------------------------- | ----------------------------------------------------------------- |
| Tensor parallelism            | Splits model computation across GPUs                              |
| Pipeline parallelism          | Splits model layers across GPU groups                             |
| GPU topology-aware scheduling | Places workloads to minimize communication overhead               |
| Speculative decoding          | Uses draft tokens to accelerate generation                        |
| Prefix caching                | Reuses KV state for repeated prompt prefixes                      |
| KV cache transfer             | Important for disaggregated prefill/decode                        |
| Model loading and rollout     | Warmup, versioning, draining, and GPU capacity during deployments |
| Long-context scheduling       | Controls memory and compute cost of very long prompts             |

## Priority 3 — Product and platform concerns

| Deep dive                          | Why it matters                                                          |
| ---------------------------------- | ----------------------------------------------------------------------- |
| Safety and moderation              | Input/output policy checks and abuse prevention                         |
| Memory and retrieval               | Long-term user context and retrieval boundaries                         |
| Attachments and multimodal storage | Images, audio, video, documents, and object storage                     |
| Search and indexing                | Full-text search and conversation retrieval                             |
| Quotas and billing                 | Token accounting, usage attribution, and cost controls                  |
| Observability                      | TTFT, TPOT, queue delay, storage latency, tool latency, and error rates |
| Data deletion and retention        | Cascading deletion, backups, object storage, and compliance             |
| Security and isolation             | Tenant boundaries, encryption, secrets, and tool sandboxing             |

---

# 13. Staff-level discussion points

At Staff level, do not just present the architecture. Explain the trade-offs and why each boundary exists.

Be prepared to defend these decisions:

1. Why separate the orchestrator from inference execution?
2. Why distinguish model routing, admission control, and GPU scheduling?
3. Why continuous batching instead of static batching?
4. Why is KV cache a primary capacity constraint?
5. Why separate prefill and decode only when scale justifies it?
6. Why partition message history by conversation?
7. Why maintain a separate user-to-conversation access path?
8. Why require idempotency and ordered append semantics?
9. Why are connection pools and bounded concurrency necessary?
10. When does an event log justify its operational complexity?
11. What happens when a GPU worker, storage shard, or tool fails?
12. How do we scale without creating hot partitions or noisy-neighbor problems?

## Key metrics to remember

**API and orchestration**

- Request rate.
- Error rate.
- End-to-end latency.
- Active generations.
- Tool execution latency.

**Inference**

- TTFT.
- TPOT.
- Tokens/sec.
- Queue wait time.
- GPU utilization.
- KV cache utilization.
- Active sequences per replica.

**Storage**

- Read/write throughput.
- p50/p95/p99 latency.
- Connection pool saturation.
- Per-shard throughput.
- Hot partition rate.
- Cache hit rate.
- Replication lag.

---

# 14. Final mental model

Remember the system as five major layers:

1. **Conversation layer** — owns users' conversations, messages, ordering, and history.
2. **Orchestration layer** — coordinates a user turn, context, tools, retries, and generation state.
3. **Inference control plane** — selects models, controls admission, queues work, and schedules GPU replicas.
4. **Inference execution plane** — runs model computation, batching, KV cache, prefill, and decode.
5. **Platform layer** — storage, caching, object storage, security, quotas, observability, and autoscaling.

