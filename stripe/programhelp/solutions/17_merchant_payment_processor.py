"""
Stripe Interview: Merchant & Payment Command Processor

Source: https://programhelp.net/en/vo/stripe-interview-guide-sde-process-and-preparation/
        https://programhelp.net/en/vo/stripe-vo-interview-experience-from-preparation-to-review-exclusive-questions/
        https://programhelp.net/en/vo/stripe-vo-preparation-reflection-amp-real-world-questions/

Problem:
Simulate a basic merchant and payment system by processing commands:
- INIT merchant_id balance: Initialize a merchant with balance
- CREATE payment_id merchant_id amount: Create a payment (adds to balance when processed)

Output: Final balance for each merchant

Follow-ups:
1. Handle payment status (pending, completed, failed)
2. Handle refunds
3. Handle idempotency (prevent duplicate payments)

Time: 45-60 minutes
Focus: Command pattern, state management, clean interfaces

=============================================================================
TEST CASES
=============================================================================

Test 1: Basic initialization and payment
    Commands: [
        "INIT M1 1000",
        "CREATE P1 M1 500"
    ]
    Output: {"M1": 1500}

Test 2: Multiple merchants
    Commands: [
        "INIT M1 1000",
        "INIT M2 2000",
        "CREATE P1 M1 500",
        "CREATE P2 M2 300"
    ]
    Output: {"M1": 1500, "M2": 2300}

Test 3: Multiple payments to same merchant
    Commands: [
        "INIT M1 100",
        "CREATE P1 M1 50",
        "CREATE P2 M1 25",
        "CREATE P3 M1 25"
    ]
    Output: {"M1": 200}

Test 4: Payment to non-existent merchant (error)
    Commands: [
        "CREATE P1 M1 500"  # M1 not initialized
    ]
    Output: Error - merchant not found

Test 5: Idempotency - duplicate payment ID
    Commands: [
        "INIT M1 1000",
        "CREATE P1 M1 500",
        "CREATE P1 M1 500"  # Same payment ID
    ]
    Output: {"M1": 1500}  # Second CREATE ignored

=============================================================================
FOLLOW-UP TEST CASES
=============================================================================

Test 6: Payment status transitions
    Commands: [
        "INIT M1 1000",
        "CREATE P1 M1 500",        # Status: pending
        "COMPLETE P1",              # Status: completed, balance += 500
    ]
    Output: {"M1": 1500}

Test 7: Failed payment (no balance change)
    Commands: [
        "INIT M1 1000",
        "CREATE P1 M1 500",
        "FAIL P1"
    ]
    Output: {"M1": 1000}  # No change since failed

Test 8: Refund
    Commands: [
        "INIT M1 1000",
        "CREATE P1 M1 500",
        "COMPLETE P1",
        "REFUND P1"
    ]
    Output: {"M1": 1000}  # Back to original

EDGE CASES:
- INIT with zero balance
- INIT with negative balance (allowed?)
- Duplicate INIT for same merchant → error or update?
- Payment with amount = 0
- Payment with negative amount (should error)
- COMPLETE on already completed payment → no-op
- REFUND on pending payment → error
- REFUND on failed payment → error
- REFUND twice on same payment → error
- Very large payment amounts
- Invalid command format
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from collections import defaultdict


# =============================================================================
# Domain Models
# =============================================================================

class PaymentStatus(Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"


@dataclass
class Merchant:
    """Represents a merchant account"""
    merchant_id: str
    balance: int
    
    def credit(self, amount: int) -> None:
        """Add amount to balance"""
        self.balance += amount
    
    def debit(self, amount: int) -> bool:
        """Subtract amount from balance if sufficient funds"""
        if self.balance >= amount:
            self.balance -= amount
            return True
        return False


@dataclass
class Payment:
    """Represents a payment transaction"""
    payment_id: str
    merchant_id: str
    amount: int
    status: PaymentStatus = PaymentStatus.PENDING


# =============================================================================
# Part 1: Basic Command Processor
# =============================================================================

class SimplePaymentProcessor:
    """
    Processes INIT and CREATE commands for merchants.
    
    Commands:
    - "INIT m1 1000" -> Initialize merchant m1 with balance 1000
    - "CREATE p1 m1 200" -> Create payment p1 for merchant m1, amount 200
    
    When a payment is created, amount is immediately added to balance.
    
    Design Pattern: Command Processor
    """
    
    def __init__(self):
        self.merchants: dict[str, Merchant] = {}
    
    def process_command(self, command: str) -> None:
        """Process a single command"""
        parts = command.strip().split()
        
        if not parts:
            return
        
        action = parts[0].upper()
        
        if action == "INIT":
            # INIT merchant_id balance
            if len(parts) >= 3:
                merchant_id = parts[1]
                balance = int(parts[2])
                self.merchants[merchant_id] = Merchant(merchant_id, balance)
        
        elif action == "CREATE":
            # CREATE payment_id merchant_id amount
            if len(parts) >= 4:
                payment_id = parts[1]
                merchant_id = parts[2]
                amount = int(parts[3])
                
                # Add to merchant balance if merchant exists
                if merchant_id in self.merchants:
                    self.merchants[merchant_id].credit(amount)
    
    def process_commands(self, commands: list[str]) -> dict[str, int]:
        """Process all commands and return final balances"""
        for command in commands:
            self.process_command(command)
        
        return {m_id: m.balance for m_id, m in self.merchants.items()}


def solve_part1(commands: list[str]) -> dict[str, int]:
    """
    Part 1: Basic merchant payment processing
    
    Example:
        Input: ["INIT m1 1000", "CREATE p1 m1 200", "CREATE p2 m1 300"]
        Output: {"m1": 1500}
    """
    processor = SimplePaymentProcessor()
    return processor.process_commands(commands)


# =============================================================================
# Part 2: With Payment Status and Tracking
# =============================================================================

class PaymentProcessor:
    """
    Full payment processor with status tracking.
    
    Supports:
    - INIT: Initialize merchant
    - CREATE: Create pending payment
    - COMPLETE: Complete a pending payment (adds to balance)
    - FAIL: Mark payment as failed
    - REFUND: Refund a completed payment
    """
    
    def __init__(self):
        self.merchants: dict[str, Merchant] = {}
        self.payments: dict[str, Payment] = {}
    
    def process_command(self, command: str) -> Optional[str]:
        """
        Process command and return status message.
        
        Returns:
            Status message or None
        """
        parts = command.strip().split()
        if not parts:
            return None
        
        action = parts[0].upper()
        
        if action == "INIT":
            return self._handle_init(parts)
        elif action == "CREATE":
            return self._handle_create(parts)
        elif action == "COMPLETE":
            return self._handle_complete(parts)
        elif action == "FAIL":
            return self._handle_fail(parts)
        elif action == "REFUND":
            return self._handle_refund(parts)
        
        return f"Unknown command: {action}"
    
    def _handle_init(self, parts: list[str]) -> str:
        """Handle INIT command"""
        if len(parts) < 3:
            return "Error: INIT requires merchant_id and balance"
        
        merchant_id = parts[1]
        try:
            balance = int(parts[2])
        except ValueError:
            return f"Error: Invalid balance '{parts[2]}'"
        
        if merchant_id in self.merchants:
            return f"Error: Merchant {merchant_id} already exists"
        
        self.merchants[merchant_id] = Merchant(merchant_id, balance)
        return f"Merchant {merchant_id} initialized with balance {balance}"
    
    def _handle_create(self, parts: list[str]) -> str:
        """Handle CREATE command - creates PENDING payment"""
        if len(parts) < 4:
            return "Error: CREATE requires payment_id, merchant_id, amount"
        
        payment_id = parts[1]
        merchant_id = parts[2]
        
        try:
            amount = int(parts[3])
        except ValueError:
            return f"Error: Invalid amount '{parts[3]}'"
        
        if payment_id in self.payments:
            return f"Error: Payment {payment_id} already exists"
        
        if merchant_id not in self.merchants:
            return f"Error: Merchant {merchant_id} not found"
        
        self.payments[payment_id] = Payment(payment_id, merchant_id, amount)
        return f"Payment {payment_id} created (pending)"
    
    def _handle_complete(self, parts: list[str]) -> str:
        """Handle COMPLETE command - completes payment and credits merchant"""
        if len(parts) < 2:
            return "Error: COMPLETE requires payment_id"
        
        payment_id = parts[1]
        
        if payment_id not in self.payments:
            return f"Error: Payment {payment_id} not found"
        
        payment = self.payments[payment_id]
        
        if payment.status != PaymentStatus.PENDING:
            return f"Error: Payment {payment_id} is {payment.status.value}"
        
        # Complete payment and credit merchant
        payment.status = PaymentStatus.COMPLETED
        self.merchants[payment.merchant_id].credit(payment.amount)
        
        return f"Payment {payment_id} completed"
    
    def _handle_fail(self, parts: list[str]) -> str:
        """Handle FAIL command - marks payment as failed"""
        if len(parts) < 2:
            return "Error: FAIL requires payment_id"
        
        payment_id = parts[1]
        
        if payment_id not in self.payments:
            return f"Error: Payment {payment_id} not found"
        
        payment = self.payments[payment_id]
        
        if payment.status != PaymentStatus.PENDING:
            return f"Error: Payment {payment_id} is {payment.status.value}"
        
        payment.status = PaymentStatus.FAILED
        return f"Payment {payment_id} failed"
    
    def _handle_refund(self, parts: list[str]) -> str:
        """Handle REFUND command - refunds a completed payment"""
        if len(parts) < 2:
            return "Error: REFUND requires payment_id"
        
        payment_id = parts[1]
        
        if payment_id not in self.payments:
            return f"Error: Payment {payment_id} not found"
        
        payment = self.payments[payment_id]
        
        if payment.status != PaymentStatus.COMPLETED:
            return f"Error: Cannot refund {payment.status.value} payment"
        
        merchant = self.merchants[payment.merchant_id]
        
        # Check if merchant has sufficient balance
        if not merchant.debit(payment.amount):
            return f"Error: Insufficient balance for refund"
        
        payment.status = PaymentStatus.REFUNDED
        return f"Payment {payment_id} refunded"
    
    def process_commands(self, commands: list[str]) -> list[str]:
        """Process all commands and return status messages"""
        return [self.process_command(cmd) for cmd in commands if cmd.strip()]
    
    def get_balances(self) -> dict[str, int]:
        """Get final merchant balances"""
        return {m_id: m.balance for m_id, m in self.merchants.items()}
    
    def get_payment_summary(self) -> dict[str, dict]:
        """Get payment summary by status"""
        summary: dict[PaymentStatus, list[str]] = defaultdict(list)
        
        for p_id, payment in self.payments.items():
            summary[payment.status].append(p_id)
        
        return {status.value: ids for status, ids in summary.items()}


def solve_part2(commands: list[str]) -> tuple[dict[str, int], list[str]]:
    """
    Part 2: Full payment lifecycle
    
    Example:
        Input: [
            "INIT m1 1000",
            "CREATE p1 m1 200",
            "CREATE p2 m1 300",
            "COMPLETE p1",
            "FAIL p2"
        ]
        Output: ({"m1": 1200}, [status messages...])
    """
    processor = PaymentProcessor()
    messages = processor.process_commands(commands)
    return processor.get_balances(), messages


# =============================================================================
# Part 3: Idempotency Support
# =============================================================================

class IdempotentPaymentProcessor(PaymentProcessor):
    """
    Payment processor with idempotency key support.
    
    Each command can have an optional idempotency key.
    If the same key is used twice, the second request returns
    the cached result instead of processing again.
    
    Format: "COMMAND args... --idempotency-key=KEY"
    """
    
    def __init__(self):
        super().__init__()
        self.idempotency_cache: dict[str, str] = {}
    
    def process_command(self, command: str) -> Optional[str]:
        """Process command with idempotency support"""
        # Extract idempotency key if present
        idempotency_key = None
        cmd_parts = command.split("--idempotency-key=")
        
        if len(cmd_parts) > 1:
            idempotency_key = cmd_parts[1].strip()
            command = cmd_parts[0].strip()
        
        # Check idempotency cache
        if idempotency_key and idempotency_key in self.idempotency_cache:
            return f"[Cached] {self.idempotency_cache[idempotency_key]}"
        
        # Process normally
        result = super().process_command(command)
        
        # Cache result if idempotency key provided
        if idempotency_key and result:
            self.idempotency_cache[idempotency_key] = result
        
        return result


def solve_part3(commands: list[str]) -> tuple[dict[str, int], list[str]]:
    """
    Part 3: Idempotent payment processing
    
    Example:
        Input: [
            "INIT m1 1000",
            "CREATE p1 m1 200 --idempotency-key=req123",
            "CREATE p1 m1 200 --idempotency-key=req123",  # duplicate
            "COMPLETE p1"
        ]
        
        Second CREATE returns cached result, balance = 1200 (not 1400)
    """
    processor = IdempotentPaymentProcessor()
    messages = processor.process_commands(commands)
    return processor.get_balances(), messages


# =============================================================================
# Test Cases with Edge Cases
# =============================================================================

def run_tests():
    """Comprehensive test suite"""
    print("=" * 70)
    print("PART 1: Basic Merchant Payment Processing")
    print("=" * 70)
    
    # Test 1: Basic flow
    commands1 = [
        "INIT m1 1000",
        "CREATE p1 m1 200",
        "CREATE p2 m1 300"
    ]
    result1 = solve_part1(commands1)
    print(f"Test 1 - Basic: {result1}")
    assert result1 == {"m1": 1500}, f"Expected {{'m1': 1500}}, got {result1}"
    print("✓ Passed")
    
    # Test 2: Multiple merchants
    commands2 = [
        "INIT m1 100",
        "INIT m2 200",
        "CREATE p1 m1 50",
        "CREATE p2 m2 100",
        "CREATE p3 m1 25"
    ]
    result2 = solve_part1(commands2)
    print(f"\nTest 2 - Multiple merchants: {result2}")
    assert result2 == {"m1": 175, "m2": 300}, f"Got {result2}"
    print("✓ Passed")
    
    # Test 3: Empty commands
    result3 = solve_part1([])
    print(f"\nTest 3 - Empty: {result3}")
    assert result3 == {}, f"Expected empty dict, got {result3}"
    print("✓ Passed")
    
    # Test 4: Payment to non-existent merchant (should be ignored)
    commands4 = [
        "INIT m1 100",
        "CREATE p1 m2 50"  # m2 doesn't exist
    ]
    result4 = solve_part1(commands4)
    print(f"\nTest 4 - Non-existent merchant: {result4}")
    assert result4 == {"m1": 100}, f"Expected {{'m1': 100}}, got {result4}"
    print("✓ Passed")
    
    # Test 5: Zero balance and zero amount
    commands5 = [
        "INIT m1 0",
        "CREATE p1 m1 0"
    ]
    result5 = solve_part1(commands5)
    print(f"\nTest 5 - Zero values: {result5}")
    assert result5 == {"m1": 0}, f"Expected {{'m1': 0}}, got {result5}"
    print("✓ Passed")
    
    # Test 6: Large amounts
    commands6 = [
        "INIT m1 1000000000",
        "CREATE p1 m1 999999999"
    ]
    result6 = solve_part1(commands6)
    print(f"\nTest 6 - Large amounts: {result6}")
    assert result6 == {"m1": 1999999999}, f"Got {result6}"
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("PART 2: Payment Status and Lifecycle")
    print("=" * 70)
    
    # Test 7: Complete flow with status
    commands7 = [
        "INIT m1 1000",
        "CREATE p1 m1 200",
        "CREATE p2 m1 300",
        "COMPLETE p1",
        "FAIL p2"
    ]
    balances7, messages7 = solve_part2(commands7)
    print(f"\nTest 7 - Complete/Fail:")
    print(f"  Balances: {balances7}")
    print(f"  Messages: {messages7[:3]}...")
    assert balances7 == {"m1": 1200}, f"Expected {{'m1': 1200}}, got {balances7}"
    print("✓ Passed")
    
    # Test 8: Refund flow
    commands8 = [
        "INIT m1 1000",
        "CREATE p1 m1 500",
        "COMPLETE p1",
        "REFUND p1"
    ]
    balances8, messages8 = solve_part2(commands8)
    print(f"\nTest 8 - Refund:")
    print(f"  Balances: {balances8}")
    assert balances8 == {"m1": 1000}, f"Expected {{'m1': 1000}}, got {balances8}"
    print("✓ Passed")
    
    # Test 9: Can't refund pending payment
    commands9 = [
        "INIT m1 1000",
        "CREATE p1 m1 500",
        "REFUND p1"  # p1 is still pending
    ]
    balances9, messages9 = solve_part2(commands9)
    print(f"\nTest 9 - Refund pending (should fail):")
    print(f"  Last message: {messages9[-1]}")
    assert "Error" in messages9[-1] or "pending" in messages9[-1].lower()
    print("✓ Passed")
    
    # Test 10: Can't complete twice
    commands10 = [
        "INIT m1 1000",
        "CREATE p1 m1 500",
        "COMPLETE p1",
        "COMPLETE p1"  # Already completed
    ]
    balances10, messages10 = solve_part2(commands10)
    print(f"\nTest 10 - Double complete (should fail):")
    print(f"  Balances: {balances10}")
    assert balances10 == {"m1": 1500}, f"Expected 1500 (not 2000)"
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("PART 3: Idempotency")
    print("=" * 70)
    
    # Test 11: Idempotent creates
    commands11 = [
        "INIT m1 1000",
        "CREATE p1 m1 200 --idempotency-key=req123",
        "CREATE p1 m1 200 --idempotency-key=req123",  # Duplicate
        "COMPLETE p1"
    ]
    balances11, messages11 = solve_part3(commands11)
    print(f"\nTest 11 - Idempotent CREATE:")
    print(f"  Balances: {balances11}")
    print(f"  Messages: {messages11}")
    assert balances11 == {"m1": 1200}, f"Expected 1200, got {balances11}"
    assert "[Cached]" in messages11[2]  # Third message should be cached
    print("✓ Passed")
    
    # Test 12: Different idempotency keys
    commands12 = [
        "INIT m1 1000",
        "CREATE p1 m1 200 --idempotency-key=req1",
        "CREATE p2 m1 300 --idempotency-key=req2",
        "COMPLETE p1",
        "COMPLETE p2"
    ]
    balances12, messages12 = solve_part3(commands12)
    print(f"\nTest 12 - Different keys:")
    print(f"  Balances: {balances12}")
    assert balances12 == {"m1": 1500}, f"Expected 1500, got {balances12}"
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("All tests passed! ✓")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()

#
# from abc import abstractmethod
# from pydantic import BaseModel
#
#
# class CommandType(Enum):
#     INIT = "INIT"
#     CREATE = "CREATE"
#     COMPLETE = "COMPLETE"
#
#
# class CommandInput(BaseModel):
#     type: CommandType
#     merchant: str
#     payment: Optional[str] = None
#     amount: Optional[float] = None
#     idempotency_key: Optional[str] = None
#
#
# class Command:
#     @abstractmethod
#     def execute(self, command_input, merchants):
#         pass
#
#
# class InitCommand(Command):
#     def execute(self, command_input: CommandInput, merchants):
#         merchants[command_input.merchant] = Merchant(
#             name=command_input.merchant,
#             balance=command_input.amount,
#             payments=[]
#         )
#
#
# class CreateCommand(Command):
#     def execute(self, command_input: CommandInput, merchants):
#         if command_input.merchant not in merchants:
#             raise Exception("Merchant not found")
#
#         merchant = merchants[command_input.merchant]
#
#         if command_input.payment in merchant.payments:
#             raise Exception("Payment already processed")
#
#         merchant.balance += command_input.amount
#         merchant.payments.append(command_input.payment)
#
#
# class CommandFactory:
#     def get_command_executor(self, command):
#         return {
#             CommandType.INIT: InitCommand,
#             CommandType.CREATE: CreateCommand
#         }.get(command)
#
#
# class Merchant(BaseModel):
#     name: str
#     balance: float
#     payments: list
#
#
# class CommandParser:
#     @classmethod
#     def parse(cls, command):
#         items = command.split(" ")
#         if items[0] == CommandType.CREATE.value:
#             return CommandInput(
#                 type=CommandType.CREATE,
#                 payment=items[1],
#                 merchant=items[2],
#                 amount=items[3],
#                 idempotency_key=items[4] if len(items)>4 else None
#             )
#         elif items[0] == CommandType.INIT.value:
#             return CommandInput(
#                 type=CommandType.INIT,
#                 merchant=items[1],
#                 amount=items[2]
#             )
#         return None
#
#
# class PaymentProcessor:
#     def __init__(self):
#         self.merchants = {}
#         self.command_factory = CommandFactory()
#
#     def parse_commands(self, commands):
#         return [CommandParser.parse(command=command) for command in commands]
#
#     def execute_command(self, command_input: CommandInput):
#         command_executor = self.command_factory.get_command_executor(command=command_input.type)
#         command_executor().execute(command_input, self.merchants)
#
#     def process(self, commands):
#         command_inputs = self.parse_commands(commands)
#         for command_input in command_inputs:
#             self.execute_command(command_input)
#
#         return self.merchants
#
#
# commands11 = [
#     "INIT m1 1000",
#     "CREATE p1 m1 200 --idempotency-key=req123",
#     "CREATE p2 m1 200 --idempotency-key=req123",  # Duplicate
#     "INIT m2 1000",
#     "CREATE p1 m2 200 --idempotency-key=req123",
# ]
# print(PaymentProcessor().process(commands11))
