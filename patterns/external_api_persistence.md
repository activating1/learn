# Pattern: Never Losing External API Response IDs

## Problem Statement

When a Celery task (or any async worker) calls an external API that creates a resource and returns an ID, there's a critical failure window:

```
[API call succeeds] → [Worker crashes] → [ID never persisted]
```

The external system has committed the record, but we lose the reference to it forever.

---

## The Core Issue

We have a **two-phase operation that cannot be made atomic**:

1. **Phase 1**: External API creates record, returns ID (committed on their side)
2. **Phase 2**: We persist that ID in our database (committed on our side)

If the worker dies between Phase 1 and Phase 2, the ID is lost. The external system has the record, but we have no way to reference it.

---

## Why Transactional Outbox Doesn't Help

A common first instinct is "use transactional outbox!" But this pattern solves the **opposite problem**:

| Pattern | What It Solves |
|---------|----------------|
| **Transactional Outbox** | Ensures outgoing messages are reliably sent by writing them to an outbox table in the same DB transaction as business logic |
| **Our Problem** | Capturing an external system's response before the worker dies |

The transactional outbox can guarantee we *sent* the request, but it cannot capture what the external system *returned*.

**Failure Scenario:**
```
1. Write to outbox: "API call requested" ✓
2. Outbox publisher sends API request ✓
3. External API creates record, returns ID ✓
4. Worker crashes before persisting ID ✗
   → ID is LOST
```

---

## Solutions

### Solution 1: Idempotency Keys (Gold Standard)

Generate the reference ID on **YOUR side** before calling the API. Persist it first, then call with it.

```python
import uuid
from django.db import transaction

def create_external_record(params: dict):
    # Generate ID on YOUR side
    idempotency_key = str(uuid.uuid4())
    
    # Persist BEFORE calling (in same transaction as your business logic)
    with transaction.atomic():
        pending_record = PendingExternalRecord.objects.create(
            idempotency_key=idempotency_key,
            params=params,
            status='PENDING'
        )
    
    # Now call the API with your idempotency key
    response = external_api.create(
        idempotency_key=idempotency_key,
        **params
    )
    
    # Update with external ID
    PendingExternalRecord.objects.filter(
        idempotency_key=idempotency_key
    ).update(
        external_id=response['id'],
        status='CREATED'
    )
    
    return response['id']
```

**Why This Works:**

| Failure Point | Recovery Path |
|---------------|---------------|
| Worker dies before API call | Record has `status='PENDING'`, retry the call |
| Worker dies after API call, before update | Query external API using `idempotency_key` |
| Retry with same key | Well-designed APIs return existing record (idempotent) |

**Requirements:**
The external API must support at least one of:
- Idempotency keys (client token)
- Query/lookup by client-provided reference

---

### Solution 2: Webhook/Callback Pattern

Instead of relying on the synchronous response, have the external system call you back.

```python
def create_external_record_with_callback(params: dict):
    request_id = str(uuid.uuid4())
    
    # Persist with YOUR reference BEFORE calling
    PendingRecord.objects.create(
        request_id=request_id,
        params=params,
        status='AWAITING_CALLBACK'
    )
    
    # Tell external API to call YOU back with the result
    external_api.create(
        callback_url=f"https://yourapi.com/webhooks/external/{request_id}",
        **params
    )
    
    # Don't wait for response - webhook will arrive


# Webhook handler (separate endpoint)
@csrf_exempt
def handle_external_callback(request):
    data = json.loads(request.body)
    request_id = data['request_id']
    external_id = data['external_id']
    
    PendingRecord.objects.filter(request_id=request_id).update(
        external_id=external_id,
        status='CREATED'
    )
    
    return HttpResponse(status=200)
```

**Why This Works:**
- Even if your worker dies immediately after calling the API, the webhook still arrives later
- The external system is responsible for delivery (usually with retries)
- You've already persisted your `request_id` so you can match the callback

**Requirements:**
- External API must support webhook/callback URLs
- Your webhook endpoint must be idempotent (same callback may arrive multiple times)

---

### Solution 3: Write-Ahead Logging with Multiple Stores

If you can't change the external API, minimize the failure window by writing to multiple stores immediately.

```python
def create_with_write_ahead(params: dict):
    request_id = str(uuid.uuid4())
    
    # 1. Persist intent BEFORE calling
    intent = ExternalAPIIntent.objects.create(
        request_id=request_id,
        params=params,
        status='IN_PROGRESS',
        started_at=timezone.now()
    )
    
    try:
        # 2. Call API
        response = external_api.create(**params)
        external_id = response['id']
        
        # 3. IMMEDIATELY write to cache (faster, survives brief outages)
        cache.set(f"external_id:{request_id}", external_id, timeout=86400)
        
        # 4. Then write to primary DB
        intent.external_id = external_id
        intent.status = 'COMPLETED'
        intent.completed_at = timezone.now()
        intent.save()
        
        return external_id
        
    except Exception as e:
        intent.status = 'FAILED'
        intent.error = str(e)
        intent.save()
        raise
```

**Recovery Process:**
```python
def recover_orphaned_intents():
    """Run periodically to find and alert on orphaned records."""
    stale_threshold = timezone.now() - timedelta(minutes=10)
    
    orphaned = ExternalAPIIntent.objects.filter(
        status='IN_PROGRESS',
        started_at__lt=stale_threshold
    )
    
    for intent in orphaned:
        # Check cache first
        cached_id = cache.get(f"external_id:{intent.request_id}")
        if cached_id:
            intent.external_id = cached_id
            intent.status = 'RECOVERED'
            intent.save()
        else:
            # Alert for manual reconciliation
            alert_ops_team(
                f"Orphaned API intent: {intent.request_id}",
                params=intent.params
            )
```

---

## When External API Has No Idempotency Support

If the external API:
- ❌ Doesn't support idempotency keys
- ❌ Doesn't support query by client-reference
- ❌ Doesn't support webhooks

**Then there is no 100% reliable solution.** The failure window cannot be fully closed.

### Best Mitigations:

1. **Minimize the Window**
   - Do the DB write immediately after receiving the response
   - No logging, no processing, no other I/O between response and persist

2. **Detect Failures**
   - Monitor for orphaned `IN_PROGRESS` records
   - Alert when records stay in progress beyond expected duration

3. **Manual Reconciliation**
   - Contact the external provider to match orphaned records
   - Use timestamps, input parameters, or other correlating data

4. **Push Back on API Design**
   - This is a design smell - escalate to the API provider
   - Well-designed APIs for critical operations MUST support idempotency

---

## Decision Matrix

| Scenario | Recommended Solution |
|----------|---------------------|
| External API supports idempotency keys | **Solution 1: Idempotency Keys** |
| External API supports webhooks | **Solution 2: Webhook Pattern** |
| External API supports neither | **Solution 3: Write-Ahead + Manual Recovery** |
| Building the API yourself | Implement idempotency keys from day one |

---

## Real-World Example: AWS Marketplace ChangeSets

AWS Catalog API supports `clientToken` for idempotency:

```python
class AWSPrivateOfferCreateInput(InputInterface):
    idempotency_key: str  # Required, client-generated UUID
    
    def to_changeset(self):
        return {
            'clientToken': self.idempotency_key,  # AWS uses this!
            'catalog': 'AWSMarketplace',
            'changeSet': [...]
        }
```

**How We Use It:**
1. Generate `idempotency_key` before calling AWS
2. Persist to `AWSPrivateOffer` with `status='SUBMITTING'`
3. Call AWS with `clientToken=idempotency_key`
4. Update record with `changeset_id` from response

**If worker crashes after step 3:**
- We still have the `idempotency_key` in our database
- We can retry the API call - AWS returns existing changeset
- Or query AWS using the client token to find the changeset

---

## Anti-Patterns to Avoid

### ❌ Fire and Forget
```python
# BAD: No record of what we requested
response = external_api.create(**params)
MyModel.objects.create(external_id=response['id'])
```

### ❌ Persisting After Processing
```python
# BAD: Too much code between response and persist
response = external_api.create(**params)
validated = validate_response(response)  # ← Worker could die here
enriched = enrich_data(validated)         # ← Or here
notify_user(enriched)                     # ← Or here
MyModel.objects.create(external_id=response['id'])  # Too late!
```

### ❌ Assuming Transactional Outbox Solves This
```python
# BAD: Outbox only guarantees the request was SENT
with transaction.atomic():
    offer = Offer.objects.create(...)
    OutboxEvent.objects.create(
        event_type='CREATE_EXTERNAL',
        payload=offer.to_dict()
    )
# The outbox publisher will call the API, but if it crashes
# after receiving the response, the ID is still lost!
```

---

## Summary

| Pattern | Use When | Guarantees |
|---------|----------|------------|
| **Idempotency Keys** | API supports client tokens | Safe retry, no duplicates |
| **Webhooks** | API supports callbacks | Eventual delivery even on crash |
| **Write-Ahead Logging** | No API support | Detection + manual recovery |
| **Transactional Outbox** | Need reliable message sending | ❌ Does NOT solve this problem |

**The Gold Standard:** Generate your reference ID first, persist it, then call the API with it. This inverts the problem - instead of capturing their ID, they use yours.

