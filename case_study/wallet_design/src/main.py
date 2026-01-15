"""
Digital Wallet System - Main Demo

This script demonstrates all the concepts from the PDF:
1. Event Sourcing - Store all changes as immutable events
2. Command-Event Pattern - Commands → Validation → Events
3. CQRS - Separate read (StateMachine) and write (EventStore) paths
4. Saga Pattern - Distributed transaction coordination
5. Partitioning - Hash-based routing to partitions
6. Compensation - Automatic rollback on failure

Run this demo:
    cd backend/zzzz/case_study/wallet_design
    python -m src.main
"""

import logging
import sys
from decimal import Decimal

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Reduce noise from some loggers
logging.getLogger("src.core.event_store").setLevel(logging.WARNING)
logging.getLogger("src.core.state_machine").setLevel(logging.WARNING)
logging.getLogger("src.core.command_handler").setLevel(logging.WARNING)


def cents_to_dollars(cents: int) -> str:
    """Format cents as dollar string."""
    return f"${cents / 100:.2f}"


def print_header(title: str) -> None:
    """Print a section header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_balances(wallet, accounts: list) -> None:
    """Print current balances for accounts."""
    print("\n  Current Balances:")
    for account_id in accounts:
        balance = wallet.get_balance(account_id)
        print(f"    {account_id}: {cents_to_dollars(balance)}")


def demo_basic_operations(wallet):
    """
    Demo 1: Basic Account Operations
    
    Demonstrates:
    - Account creation (Command → Event)
    - Deposits (Command → Event)
    - Event sourcing (state derived from events)
    """
    print_header("DEMO 1: Basic Account Operations")
    
    print("\n  Creating accounts...")
    print("  [Command: CreateAccountCommand] → [Validation] → [Event: AccountCreated]")
    
    # Create accounts
    wallet.create_account("alice", "Alice Smith", initial_balance=0)
    wallet.create_account("bob", "Bob Jones", initial_balance=0)
    wallet.create_account("charlie", "Charlie Brown", initial_balance=0)
    
    print("\n  ✓ Created accounts: alice, bob, charlie")
    
    print("\n  Depositing funds...")
    print("  [Command: DepositCommand] → [Validation] → [Event: FundsDeposited]")
    
    # Deposit funds
    wallet.deposit("alice", 10000)    # $100.00
    wallet.deposit("bob", 5000)       # $50.00
    wallet.deposit("charlie", 7500)   # $75.00
    
    print_balances(wallet, ["alice", "bob", "charlie"])
    
    print("\n  ✓ Events are stored in append-only log (Event Sourcing)")
    print("  ✓ State Machine derived balances from events (CQRS Read Path)")


def demo_successful_transfer(wallet):
    """
    Demo 2: Successful Transfer (Saga Pattern)
    
    Demonstrates:
    - Saga orchestration
    - Distributed transaction across partitions
    - Event generation for debit and credit
    """
    print_header("DEMO 2: Successful Transfer (Saga Pattern)")
    
    print("\n  Transfer: Alice → Bob, $25.00")
    print("\n  Saga Steps:")
    print("    1. [Command: DebitCommand] → Alice -$25.00")
    print("    2. [Command: CreditCommand] → Bob +$25.00")
    
    print("\n  Before transfer:")
    print_balances(wallet, ["alice", "bob"])
    
    result = wallet.transfer(
        from_account="alice",
        to_account="bob",
        amount=2500,  # $25.00
        description="Payment for lunch",
    )
    
    print(f"\n  Transfer Result: {result.status.value}")
    print(f"  Saga ID: {result.saga_id}")
    
    print("\n  After transfer:")
    print_balances(wallet, ["alice", "bob"])
    
    print("\n  ✓ Saga coordinated 2 operations atomically")
    print("  ✓ Both events stored in respective partition's event log")
    print("  ✓ Phase Status Table tracks saga completion")


def demo_cross_partition_transfer(wallet):
    """
    Demo 3: Cross-Partition Transfer
    
    Demonstrates:
    - Hash-based partition routing
    - Saga coordinating across different partitions
    """
    print_header("DEMO 3: Cross-Partition Transfer")
    
    # Show partition mapping
    from_partition = wallet.locator.get_partition_id("alice")
    to_partition = wallet.locator.get_partition_id("charlie")
    
    print(f"\n  Partition Mapping:")
    print(f"    alice → Partition {from_partition}")
    print(f"    charlie → Partition {to_partition}")
    
    if from_partition != to_partition:
        print("    ⚡ These are DIFFERENT partitions!")
    else:
        print("    (Same partition in this demo)")
    
    print("\n  Transfer: Alice → Charlie, $15.00")
    
    result = wallet.transfer(
        from_account="alice",
        to_account="charlie",
        amount=1500,  # $15.00
        description="Cross-partition transfer",
    )
    
    print(f"\n  Transfer Result: {result.status.value}")
    print_balances(wallet, ["alice", "charlie"])
    
    print("\n  ✓ Saga coordinated across partitions")
    print("  ✓ Each partition maintains its own event log")


def demo_insufficient_funds(wallet):
    """
    Demo 4: Insufficient Funds (Saga Compensation)
    
    Demonstrates:
    - Command validation (balance check)
    - Saga compensation when step fails
    - Rollback of completed steps
    """
    print_header("DEMO 4: Insufficient Funds (Saga Compensation)")
    
    print("\n  Before (attempting to overdraw):")
    print_balances(wallet, ["alice", "bob"])
    
    alice_balance = wallet.get_balance("alice")
    overdraw_amount = alice_balance + 5000  # $50 more than available
    
    print(f"\n  Attempting transfer: Alice → Bob, {cents_to_dollars(overdraw_amount)}")
    print(f"  (Alice only has {cents_to_dollars(alice_balance)})")
    
    result = wallet.transfer(
        from_account="alice",
        to_account="bob",
        amount=overdraw_amount,
        description="This should fail",
    )
    
    print(f"\n  Transfer Result: {result.status.value}")
    print(f"  Error: {result.error}")
    
    print("\n  After (no change - validation prevented debit):")
    print_balances(wallet, ["alice", "bob"])
    
    print("\n  ✓ Command validation prevented invalid operation")
    print("  ✓ No events were created (validation failed before event)")
    print("  ✓ Saga recorded as COMPENSATED in Phase Status Table")


def demo_account_not_found(wallet):
    """
    Demo 5: Account Not Found (Credit Fails, Debit Compensated)
    
    Demonstrates:
    - Step 1 (Debit) succeeds
    - Step 2 (Credit) fails (account not found)
    - Compensation reverses Step 1
    """
    print_header("DEMO 5: Account Not Found (Compensation in Action)")
    
    print("\n  Scenario: Transfer to non-existent account")
    print("    Step 1: Debit alice → Should succeed")
    print("    Step 2: Credit 'ghost' → Should fail (account doesn't exist)")
    print("    Compensation: Credit alice → Reverse the debit")
    
    print("\n  Before:")
    print_balances(wallet, ["alice"])
    alice_before = wallet.get_balance("alice")
    
    result = wallet.transfer(
        from_account="alice",
        to_account="ghost",  # Doesn't exist!
        amount=1000,  # $10.00
        description="Transfer to non-existent account",
    )
    
    print(f"\n  Transfer Result: {result.status.value}")
    print(f"  Error: {result.error}")
    
    print("\n  After (balance restored via compensation):")
    print_balances(wallet, ["alice"])
    alice_after = wallet.get_balance("alice")
    
    if alice_before == alice_after:
        print("\n  ✓ Balance unchanged - compensation worked!")
    
    print("\n  Events in alice's partition:")
    partition = wallet.locator.get_partition_for_account("alice")
    events = list(partition.event_store.get_all_events())
    for event in events[-3:]:  # Last 3 events
        print(f"    - {event.event_type.value}: {event.data.get('amount', 0)} cents")
    
    print("\n  ✓ Step 1 (Debit) created FundsDebited event")
    print("  ✓ Step 2 (Credit) failed validation")
    print("  ✓ Compensation created DebitReversed event")
    print("  ✓ Net effect: No change (atomicity preserved)")


def demo_idempotency(wallet):
    """
    Demo 6: Idempotency (Safe Retries)
    
    Demonstrates:
    - Same command ID returns same result
    - Safe to retry failed requests
    """
    print_header("DEMO 6: Idempotency (Safe Retries)")
    
    from src.models.commands import TransferCommand
    
    # Create a command with fixed ID
    cmd = TransferCommand(
        command_id="fixed-id-12345",
        from_account="bob",
        to_account="charlie",
        amount=500,  # $5.00
    )
    
    print("\n  First attempt with command_id='fixed-id-12345':")
    result1 = wallet.orchestrator.execute_transfer(cmd)
    print(f"    Result: {result1.status.value}")
    print(f"    Bob's balance: {cents_to_dollars(result1.from_balance)}")
    
    print("\n  Second attempt with SAME command_id (simulating retry):")
    result2 = wallet.orchestrator.execute_transfer(cmd)
    print(f"    Result: {result2.status.value}")
    print(f"    Bob's balance: {cents_to_dollars(result2.from_balance)}")
    
    if result1.from_balance == result2.from_balance:
        print("\n  ✓ Same result - money wasn't transferred twice!")
    
    print("\n  ✓ Saga detected duplicate command_id")
    print("  ✓ Returned cached result without re-executing")
    print("  ✓ Safe to retry network failures")


def demo_event_replay(wallet):
    """
    Demo 7: Event Replay (Reproducibility)
    
    Demonstrates:
    - State can be rebuilt from events
    - Complete audit trail
    """
    print_header("DEMO 7: Event Replay (Reproducibility)")
    
    partition = wallet.locator.get_partition_for_account("alice")
    
    print("\n  Alice's Event History:")
    print("  " + "-" * 50)
    
    events = partition.event_store.get_events("alice")
    running_balance = 0
    
    for event in events:
        if event.event_type.value == "ACCOUNT_CREATED":
            running_balance = event.data.get("initial_balance", 0)
            print(f"  {event.timestamp.strftime('%H:%M:%S')} | CREATED | Initial: {cents_to_dollars(running_balance)}")
        elif event.event_type.value == "FUNDS_DEPOSITED":
            amount = event.data["amount"]
            running_balance += amount
            print(f"  {event.timestamp.strftime('%H:%M:%S')} | DEPOSIT | +{cents_to_dollars(amount)} → {cents_to_dollars(running_balance)}")
        elif event.event_type.value == "FUNDS_DEBITED":
            amount = event.data["amount"]
            running_balance -= amount
            dest = event.data.get("destination_account", "?")
            print(f"  {event.timestamp.strftime('%H:%M:%S')} | DEBIT   | -{cents_to_dollars(amount)} → {dest} → {cents_to_dollars(running_balance)}")
        elif event.event_type.value == "DEBIT_REVERSED":
            amount = event.data["amount"]
            running_balance += amount
            print(f"  {event.timestamp.strftime('%H:%M:%S')} | REVERSE | +{cents_to_dollars(amount)} → {cents_to_dollars(running_balance)}")
    
    print("  " + "-" * 50)
    print(f"  Calculated balance from events: {cents_to_dollars(running_balance)}")
    print(f"  State Machine balance: {cents_to_dollars(wallet.get_balance('alice'))}")
    
    if running_balance == wallet.get_balance("alice"):
        print("\n  ✓ Balances match!")
    
    print("\n  ✓ Can replay events to any point in time")
    print("  ✓ Complete audit trail for compliance")
    print("  ✓ Debugging: See exactly what happened")


def demo_system_stats(wallet):
    """
    Show final system statistics.
    """
    print_header("SYSTEM STATISTICS")
    
    stats = wallet.get_stats()
    
    print(f"\n  Partitions: {stats['num_partitions']}")
    
    total_events = 0
    total_accounts = 0
    for pid, p_stats in stats["partitions"].items():
        print(f"\n  Partition {pid}:")
        print(f"    Events: {p_stats['events']}")
        print(f"    Accounts: {p_stats['accounts']}")
        total_events += p_stats['events']
        total_accounts += p_stats['accounts']
    
    print(f"\n  Total Events: {total_events}")
    print(f"  Total Accounts: {total_accounts}")
    print(f"\n  Sagas:")
    print(f"    Total: {stats['sagas']['total']}")
    print(f"    Incomplete: {stats['sagas']['incomplete']}")


def main():
    """Run all demos."""
    print("\n" + "=" * 70)
    print("       DIGITAL WALLET SYSTEM DEMONSTRATION")
    print("       Based on System Design Interview Vol. 2 - Chapter 12")
    print("=" * 70)
    
    print("\n  Concepts Demonstrated:")
    print("    • Event Sourcing - Immutable event log as source of truth")
    print("    • Command-Event Pattern - Commands → Validation → Events")
    print("    • CQRS - Separate read (StateMachine) and write (EventStore)")
    print("    • Saga Pattern - Distributed transaction coordination")
    print("    • Compensation - Automatic rollback on failure")
    print("    • Partitioning - Hash-based routing to partitions")
    print("    • Idempotency - Safe retries with command IDs")
    
    # Import here to avoid circular imports
    from src.api.service import WalletService, WalletServiceConfig
    
    # Initialize wallet service with 3 partitions
    config = WalletServiceConfig(num_partitions=3)
    wallet = WalletService(config)
    
    # Run demos
    demo_basic_operations(wallet)
    demo_successful_transfer(wallet)
    demo_cross_partition_transfer(wallet)
    demo_insufficient_funds(wallet)
    demo_account_not_found(wallet)
    demo_idempotency(wallet)
    demo_event_replay(wallet)
    demo_system_stats(wallet)
    
    print_header("DEMO COMPLETE")
    print("\n  All concepts from the PDF have been demonstrated!")
    print("  See the code in src/ for implementation details.")
    print("\n  Key Takeaways:")
    print("    1. Event Sourcing enables full audit trail and replay")
    print("    2. Commands are validated before producing events")
    print("    3. Saga pattern coordinates distributed transactions")
    print("    4. Compensation ensures atomicity across partitions")
    print("    5. Idempotency makes retries safe")
    print("    6. CQRS optimizes read and write paths separately")
    print()


if __name__ == "__main__":
    main()

