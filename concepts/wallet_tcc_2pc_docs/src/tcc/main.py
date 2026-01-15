"""
Digital Wallet TCC Demo
=======================

Based on "System Design Interview Vol. 2" - Chapter 12: Digital Wallet

This demo showcases the complete TCC (Try-Confirm-Cancel) pattern for
distributed wallet transfers with:

1. Partitioned wallet service (sharding)
2. TCC coordinator with phase status tracking
3. Idempotent operations
4. Recovery mechanism
5. TTL-based reservation expiry
6. Audit ledger

Run: python main.py
"""

from decimal import Decimal
import time

from models import TransferTxn
from partition_locator import PartitionLocator
from ledger_service import LedgerService
from orchestrator import TCCCoordinator


def print_section(title: str):
    """Print a section header."""
    print(f"\n{'#'*70}")
    print(f"# {title}")
    print(f"{'#'*70}")


def print_balances(locator: PartitionLocator):
    """Print all wallet balances across partitions."""
    print("\n📊 WALLET BALANCES:")
    summary = locator.get_global_balance_summary()
    for wallet_id in sorted(summary.keys()):
        info = summary[wallet_id]
        print(f"   {wallet_id}: available={info['available']}, "
              f"frozen={info['frozen']}, partition={info['partition']}")


def print_ledger(ledger: LedgerService):
    """Print ledger entries."""
    print(f"\n📒 LEDGER ({ledger.get_entry_count()} entries):")
    print(ledger.format_entries())


def demo_successful_transfer(coordinator: TCCCoordinator, locator: PartitionLocator, ledger: LedgerService):
    """Demo 1: Successful transfer between wallets."""
    print_section("DEMO 1: Successful Transfer (A -> B, $1000)")
    
    txn = TransferTxn.create(
        from_wallet="Alice",
        to_wallet="Bob",
        amount=Decimal("1000"),
        currency="USD",
    )
    
    result = coordinator.execute_transfer(txn)
    
    print(f"\n✅ Result: {result}")
    print_balances(locator)
    print_ledger(ledger)


def demo_insufficient_funds(coordinator: TCCCoordinator, locator: PartitionLocator, ledger: LedgerService):
    """Demo 2: Transfer fails due to insufficient funds."""
    print_section("DEMO 2: Insufficient Funds (Alice -> Charlie, $999999)")
    
    txn = TransferTxn.create(
        from_wallet="Alice",
        to_wallet="Charlie",
        amount=Decimal("999999"),  # Way more than Alice has
        currency="USD",
    )
    
    result = coordinator.execute_transfer(txn)
    
    print(f"\n❌ Result: {result}")
    print_balances(locator)
    print_ledger(ledger)


def demo_idempotency(coordinator: TCCCoordinator, locator: PartitionLocator, ledger: LedgerService):
    """Demo 3: Idempotent transaction handling."""
    print_section("DEMO 3: Idempotency (Same request sent twice)")
    
    # Create transaction with specific idempotency key
    idempotency_key = "client-request-12345"
    
    txn1 = TransferTxn.create(
        from_wallet="Bob",
        to_wallet="Charlie",
        amount=Decimal("500"),
        currency="USD",
        idempotency_key=idempotency_key,
    )
    
    print("\n📤 First request:")
    result1 = coordinator.execute_transfer(txn1)
    print(f"   Result: {result1}")
    
    # Simulate duplicate request (same idempotency key, new txn object)
    txn2 = TransferTxn.create(
        from_wallet="Bob",
        to_wallet="Charlie",
        amount=Decimal("500"),
        currency="USD",
        idempotency_key=idempotency_key,  # Same key!
    )
    
    print("\n📤 Duplicate request (same idempotency key):")
    result2 = coordinator.execute_transfer(txn2)
    print(f"   Result: {result2}")
    print(f"   Same transaction returned: {result1.txn_id == result2.txn_id}")
    
    print_balances(locator)
    print_ledger(ledger)


def demo_confirm_failure_and_recovery(coordinator: TCCCoordinator, locator: PartitionLocator, ledger: LedgerService):
    """Demo 4: Confirm phase fails, then recovery succeeds."""
    print_section("DEMO 4: Confirm Failure + Recovery")
    
    # Find Charlie's partition and set it to fail on confirm
    charlie_partition = locator.get_partition("Charlie")
    
    print("\n⚠️  Simulating confirm failure on Charlie's partition...")
    charlie_partition.fail_confirm = True
    
    txn = TransferTxn.create(
        from_wallet="Charlie",
        to_wallet="Alice",
        amount=Decimal("200"),
        currency="USD",
    )
    
    result = coordinator.execute_transfer(txn)
    
    print(f"\n🔄 Result after failure: {result}")
    print(f"   Status: {result.status.value}")
    print(f"   Error: {result.error}")
    
    # Show that funds are stuck in frozen state
    print("\n⏳ Funds are frozen (TRY succeeded, CONFIRM failed):")
    print_balances(locator)
    
    # Now fix the partition and run recovery
    print("\n🔧 Fixing partition and running recovery...")
    charlie_partition.fail_confirm = False
    
    coordinator.run_recovery()
    
    # Refresh the transaction
    recovered_txn = coordinator.get_transaction(txn.txn_id)
    
    print(f"\n✅ After recovery: {recovered_txn}")
    print_balances(locator)
    print_ledger(ledger)


def demo_multi_partition_transfer(coordinator: TCCCoordinator, locator: PartitionLocator, ledger: LedgerService):
    """Demo 5: Transfer between wallets on different partitions."""
    print_section("DEMO 5: Multi-Partition Transfer (Alice -> Dave)")
    
    # Check partitions
    alice_partition = locator.get_partition_id_for_wallet("Alice")
    dave_partition = locator.get_partition_id_for_wallet("Dave")
    
    print(f"\n   Alice is on partition: {alice_partition}")
    print(f"   Dave is on partition: {dave_partition}")
    
    txn = TransferTxn.create(
        from_wallet="Alice",
        to_wallet="Dave",
        amount=Decimal("750"),
        currency="USD",
    )
    
    result = coordinator.execute_transfer(txn)
    
    print(f"\n✅ Result: {result}")
    print_balances(locator)
    print_ledger(ledger)


def demo_phase_status_inspection(coordinator: TCCCoordinator):
    """Demo 6: Inspect phase status table."""
    print_section("DEMO 6: Phase Status Table Inspection")
    
    print("\n📋 PHASE STATUS TABLE:")
    for txn_id, phase_record in coordinator.phase_status_db.items():
        txn = coordinator.get_transaction(txn_id)
        print(f"\n   Transaction: {txn_id[:8]}...")
        print(f"   Overall Status: {phase_record.overall_status.value}")
        print(f"   Participants:")
        for participant_id, phase in phase_record.participants.items():
            print(f"      {participant_id}:")
            print(f"         Role: {phase.role.value}")
            print(f"         Status: {phase.status.value}")
            print(f"         Partition: {phase.partition_id}")
            print(f"         Reservation: {phase.reservation_id[:8] if phase.reservation_id else 'None'}...")


def demo_reservation_expiry(coordinator: TCCCoordinator, locator: PartitionLocator, ledger: LedgerService):
    """Demo 7: TTL-based reservation expiry."""
    print_section("DEMO 7: Reservation Expiry (TTL)")
    
    # Get a partition and create a reservation that will expire
    dave_partition = locator.get_partition("Dave")
    
    print("\n⏰ Creating reservation with 1-second TTL...")
    
    # Manually create a reservation with short TTL
    res_id = dave_partition.try_debit(
        txn_id="test-expiry-txn",
        wallet_id="Dave",
        amount=Decimal("100"),
        ttl_seconds=1  # Very short TTL
    )
    
    print(f"   Created reservation: {res_id[:8]}...")
    print_balances(locator)
    
    print("\n⏳ Waiting for expiry...")
    time.sleep(1.5)
    
    print("\n🧹 Running expiry cleanup...")
    expired = dave_partition.expire_old_reservations()
    print(f"   Expired reservations: {len(expired)}")
    
    print("\n✅ After expiry (funds returned to available):")
    print_balances(locator)


def main():
    """Run all TCC demos."""
    print("""
╔══════════════════════════════════════════════════════════════════════════╗
║                    DIGITAL WALLET - TCC PATTERN DEMO                      ║
║                                                                           ║
║  Based on "System Design Interview Vol. 2" - Chapter 12: Digital Wallet  ║
╚══════════════════════════════════════════════════════════════════════════╝
    """)
    
    # Initialize system components
    print("🚀 Initializing system...")
    print("-" * 50)
    
    # Create partition locator with 3 partitions (simulating sharded DB)
    locator = PartitionLocator(num_partitions=3)
    
    # Create ledger for audit trail
    ledger = LedgerService()
    
    # Create TCC coordinator
    coordinator = TCCCoordinator(locator, ledger)
    
    # Create wallets (distributed across partitions)
    print("\n📝 Creating wallets...")
    
    # Get partitions for each wallet and create them
    wallets_to_create = [
        ("Alice", Decimal("10000")),
        ("Bob", Decimal("5000")),
        ("Charlie", Decimal("3000")),
        ("Dave", Decimal("7500")),
    ]
    
    for wallet_id, balance in wallets_to_create:
        partition = locator.get_partition(wallet_id)
        partition.create_wallet(wallet_id, balance, "USD")
    
    print_balances(locator)
    
    # Run demos
    demo_successful_transfer(coordinator, locator, ledger)
    demo_insufficient_funds(coordinator, locator, ledger)
    demo_idempotency(coordinator, locator, ledger)
    demo_confirm_failure_and_recovery(coordinator, locator, ledger)
    demo_multi_partition_transfer(coordinator, locator, ledger)
    demo_phase_status_inspection(coordinator)
    demo_reservation_expiry(coordinator, locator, ledger)
    
    # Final summary
    print_section("FINAL STATE")
    print_balances(locator)
    print_ledger(ledger)
    
    print("\n" + "="*70)
    print("✅ All demos completed successfully!")
    print("="*70)


if __name__ == "__main__":
    main()
