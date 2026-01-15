# Digital Wallet Implementation

A complete implementation of the Digital Wallet system from **System Design Interview Vol. 2 - Chapter 12**.

## 🎯 Concepts Demonstrated

| Concept | PDF Reference | Implementation |
|---------|---------------|----------------|
| **Event Sourcing** | "Store all changes as immutable events" | `core/event_store.py` |
| **Command-Event Pattern** | "Commands → Validation → Events" | `core/command_handler.py` |
| **CQRS** | "Separate read and write paths" | `core/state_machine.py` (read), `core/event_store.py` (write) |
| **Saga Pattern** | "Execute forward, compensate backward" | `saga/orchestrator.py` |
| **Phase Status Table** | "Local cache of remote state" | `saga/saga_store.py` |
| **Partitioning** | "hash(account_id) % NUM_PARTITIONS" | `distributed/partition_locator.py` |
| **Compensation** | "Undo previous steps if later step fails" | `saga/orchestrator.py` |

## 📁 Project Structure

```
src/
├── __init__.py                 # Package documentation
├── main.py                     # Demo runner
├── models/                     # Domain models
│   ├── commands.py             # Command definitions (intentions)
│   ├── events.py               # Event definitions (facts)
│   ├── saga.py                 # Saga and PhaseStatus models
│   └── state.py                # State machine models
├── core/                       # Event Sourcing + CQRS
│   ├── event_store.py          # Append-only event log
│   ├── state_machine.py        # In-memory state projection
│   └── command_handler.py      # Command → Event logic
├── distributed/                # Partitioning
│   ├── partition.py            # Wallet partition (event store + state)
│   └── partition_locator.py    # Hash-based routing
├── saga/                       # Distributed Transactions
│   ├── orchestrator.py         # Saga coordination
│   └── saga_store.py           # Saga persistence
└── api/                        # High-level API
    └── service.py              # WalletService facade
```

## 🚀 Running the Demo

```bash
# From the wallet_design directory
cd backend/zzzz/case_study/wallet_design

# Run the demo
python -m src.main
```

## 📊 Demo Output

The demo shows:

1. **Basic Operations** - Account creation, deposits
2. **Successful Transfer** - Saga with 2 steps (debit + credit)
3. **Cross-Partition Transfer** - Saga across different partitions
4. **Insufficient Funds** - Validation prevents invalid operations
5. **Account Not Found** - Compensation in action
6. **Idempotency** - Safe retries with command IDs
7. **Event Replay** - Reconstructing balance from events

## 🔑 Key Flows

### Command-Event Pattern

```
User Request
    │
    ▼
┌─────────────────┐
│    Command      │  "Please transfer $100"
│  (Intention)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Validation    │  Check: balance >= amount?
└────────┬────────┘
         │
    ┌────┴────┐
    │         │
  Valid    Invalid
    │         │
    ▼         ▼
┌───────┐  ┌───────┐
│ Event │  │ Error │
└───────┘  └───────┘
```

### Saga Pattern (Transfer)

```
                    Saga Orchestrator
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
         ▼                 ▼                 ▼
    ┌─────────┐      ┌──────────┐     ┌───────────┐
    │ Step 1  │      │  Step 2  │     │ Complete  │
    │ DEBIT   │ ───► │ CREDIT   │ ───►│  or       │
    │ Alice   │      │  Bob     │     │ Compensate│
    └─────────┘      └──────────┘     └───────────┘
         │                 │
         ▼                 ▼
    Partition 0       Partition 1
    (Event Log)       (Event Log)
```

### Event Sourcing

```
Event Log (Append-Only):
┌──────────────────────────────────────────────────┐
│ seq │ timestamp  │ type            │ data        │
├─────┼────────────┼─────────────────┼─────────────┤
│  1  │ 10:00:00   │ ACCOUNT_CREATED │ alice, $0   │
│  2  │ 10:00:01   │ FUNDS_DEPOSITED │ alice, +$100│
│  3  │ 10:00:02   │ FUNDS_DEBITED   │ alice, -$25 │
│  4  │ 10:00:03   │ FUNDS_CREDITED  │ bob, +$25   │
└──────────────────────────────────────────────────┘

State Machine (Derived):
  alice: $0 + $100 - $25 = $75
  bob:   $0 + $25 = $25
```

## 💡 Key Design Decisions

### 1. Commands vs Events

```python
# Command: Intention (may fail)
class TransferCommand:
    from_account: str
    to_account: str
    amount: int
    
# Event: Fact (already happened)
class FundsDebitedEvent:
    account_id: str
    amount: int
    destination_account: str
    saga_id: str
```

### 2. Event Sourcing

```python
# Events are IMMUTABLE - never modify, only append
event_store.append(event)  # Always append, never update

# State is DERIVED by replaying events
for event in event_store.get_all_events():
    state_machine.apply_event(event)
```

### 3. Saga Compensation

```python
# If Step 2 fails, compensate Step 1
try:
    execute_step(step_1_debit)    # Alice -$100
    execute_step(step_2_credit)   # Bob +$100
except:
    compensate(step_1_debit)      # Alice +$100 (reverse)
```

### 4. Idempotency

```python
# Same command_id = Same result
if state_machine.is_step_processed(step_id):
    return cached_result  # Don't re-execute
```

## 🧪 Testing

```python
# Example test for saga compensation
def test_compensation_on_failure():
    wallet = WalletService()
    
    wallet.create_account("alice", initial_balance=10000)
    # Don't create "ghost" account
    
    alice_before = wallet.get_balance("alice")
    
    # This should fail and compensate
    result = wallet.transfer("alice", "ghost", 5000)
    
    assert result.status == TransferStatus.COMPENSATED
    assert wallet.get_balance("alice") == alice_before  # Restored!
```

## 📚 References

- [System Design Interview Vol. 2 - Chapter 12](file://12_Digital_Wallet.pdf)
- [Event Sourcing - Martin Fowler](https://martinfowler.com/eaaDev/EventSourcing.html)
- [CQRS - Martin Fowler](https://martinfowler.com/bliki/CQRS.html)
- [Saga Pattern](https://microservices.io/patterns/data/saga.html)

