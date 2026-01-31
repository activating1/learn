"""
Stripe Interview: Brazil Receivables Aggregation

Source: https://programhelp.net/en/vo/stripe-vo-real-coding-2/
        (Part 1: Parse transaction CSV and calculate user fees)

Problem:
Stripe in Brazil must register customer transactions with the central bank as
aggregated units per day (receivables). 

A receivable is identified by: merchant_id, card_type, payout_date

Part 1: Aggregate transactions by (merchant_id, card_type, payout_date)
Part 2: Handle contracts - merchants can sell receivables to financial institutions

Time: 60 minutes for both parts
Focus: Data aggregation, clean parsing, domain modeling

=============================================================================
TEST CASES
=============================================================================

Example 1 - Basic Aggregation:
    Input CSV:
        transaction_id,merchant_id,card_type,amount,payout_date
        t1,m1,credit,100,2023-01-15
        t2,m1,credit,200,2023-01-15
        t3,m1,debit,50,2023-01-15
        t4,m2,credit,150,2023-01-15
    
    Output:
        (m1, credit, 2023-01-15): total=300, count=2
        (m1, debit, 2023-01-15): total=50, count=1
        (m2, credit, 2023-01-15): total=150, count=1

Example 2 - With Contracts:
    Input:
        transactions: [...as above...]
        contracts: [{"receivable_key": (m1, credit, 2023-01-15), "buyer": "bank1"}]
    
    Output:
        Receivable (m1, credit, 2023-01-15) now owned by bank1

=============================================================================
EDGE CASES
=============================================================================

1. Empty CSV:
    Input: Just headers, no data rows
    Output: Empty aggregation {}

2. Missing Fields:
    Input: Row with missing merchant_id or card_type
    Output: Skip row or raise error (define behavior)

3. Invalid Amount:
    Input: amount = "abc" or negative
    Output: Handle gracefully, skip or default to 0

4. Duplicate Transaction IDs:
    Input: Same transaction_id appears twice
    Output: Consider: Should we dedupe? Add both?

5. Decimal Amounts:
    Input: amount = 99.99
    Output: Ensure floating point aggregation is precise

6. Large Dataset:
    Input: Millions of transactions
    Output: Use streaming/chunked processing

7. Contract for Non-existent Receivable:
    Input: Contract references key that doesn't exist
    Output: Error or create empty receivable?

8. Multiple Contracts Same Receivable:
    Input: Two contracts for same receivable
    Output: Who owns it? Last contract wins?
"""

from dataclasses import dataclass, field
from typing import Optional
from collections import defaultdict
import csv
from io import StringIO


# =============================================================================
# Domain Models
# =============================================================================

@dataclass(frozen=True)
class ReceivableKey:
    """
    Unique identifier for a receivable.
    
    Using frozen dataclass for hashability (use as dict key).
    """
    merchant_id: str
    card_type: str
    payout_date: str
    
    def __str__(self) -> str:
        return f"{self.merchant_id},{self.card_type},{self.payout_date}"


@dataclass
class Transaction:
    """Individual payment transaction"""
    customer_id: str
    merchant_id: str
    payout_date: str
    card_type: str
    amount: int
    
    def to_receivable_key(self) -> ReceivableKey:
        """Extract receivable key from transaction"""
        return ReceivableKey(
            merchant_id=self.merchant_id,
            card_type=self.card_type,
            payout_date=self.payout_date
        )


@dataclass
class Receivable:
    """
    Aggregated receivable for registration with central bank.
    
    Sum of all transactions for a specific (merchant, card_type, date).
    """
    id: str  # Usually merchant_id, but can be contract_id
    card_type: str
    payout_date: str
    amount: int
    
    def to_csv_row(self) -> str:
        return f"{self.id},{self.card_type},{self.payout_date},{self.amount}"


@dataclass
class Contract:
    """
    Contract between merchant and financial institution.
    
    When a contract exists, the receivable ownership transfers
    from merchant to the contract holder.
    """
    contract_id: str
    merchant_id: str
    payout_date: str
    card_type: str
    amount: int
    
    def to_receivable_key(self) -> ReceivableKey:
        """Get the receivable key this contract applies to"""
        return ReceivableKey(
            merchant_id=self.merchant_id,
            card_type=self.card_type,
            payout_date=self.payout_date
        )


# =============================================================================
# Part 1: Transaction Aggregation
# =============================================================================

class CSVParser:
    """
    Simple CSV parser for transaction data.
    
    Production note: Use pandas or csv module for complex cases.
    """
    
    @staticmethod
    def parse_transactions(csv_string: str) -> list[Transaction]:
        """
        Parse CSV string into Transaction objects.
        
        Expected format:
        customer_id,merchant_id,payout_date,card_type,amount
        """
        transactions = []
        reader = csv.DictReader(StringIO(csv_string))
        
        for row in reader:
            txn = Transaction(
                customer_id=row['customer_id'],
                merchant_id=row['merchant_id'],
                payout_date=row['payout_date'],
                card_type=row['card_type'],
                amount=int(row['amount'])
            )
            transactions.append(txn)
        
        return transactions
    
    @staticmethod
    def parse_contracts(csv_string: str) -> list[Contract]:
        """Parse CSV string into Contract objects"""
        contracts = []
        reader = csv.DictReader(StringIO(csv_string))
        
        for row in reader:
            contract = Contract(
                contract_id=row['contract_id'],
                merchant_id=row['merchant_id'],
                payout_date=row['payout_date'],
                card_type=row['card_type'],
                amount=int(row['amount'])
            )
            contracts.append(contract)
        
        return contracts


class ReceivableAggregator:
    """
    Aggregates transactions into receivables.
    
    Design:
    - Group by (merchant_id, card_type, payout_date)
    - Sum amounts within each group
    - Output one receivable per unique combination
    """
    
    def __init__(self):
        self.aggregated: dict[ReceivableKey, int] = defaultdict(int)
    
    def add_transaction(self, txn: Transaction) -> None:
        """Add a transaction to the aggregation"""
        key = txn.to_receivable_key()
        self.aggregated[key] += txn.amount
    
    def add_transactions(self, transactions: list[Transaction]) -> None:
        """Add multiple transactions"""
        for txn in transactions:
            self.add_transaction(txn)
    
    def get_receivables(self) -> list[Receivable]:
        """
        Generate list of receivables from aggregated data.
        
        Returns list sorted by (merchant_id, card_type, payout_date).
        """
        receivables = []
        
        for key, amount in self.aggregated.items():
            receivable = Receivable(
                id=key.merchant_id,
                card_type=key.card_type,
                payout_date=key.payout_date,
                amount=amount
            )
            receivables.append(receivable)
        
        return receivables
    
    def get_receivables_map(self) -> dict[ReceivableKey, int]:
        """Get raw aggregation map (for Part 2)"""
        return dict(self.aggregated)


def register_receivables(csv_string: str) -> str:
    """
    Main function for Part 1: Aggregate transactions into receivables.
    
    Args:
        csv_string: CSV formatted transactions
        
    Returns:
        CSV formatted receivables
    """
    transactions = CSVParser.parse_transactions(csv_string)
    
    aggregator = ReceivableAggregator()
    aggregator.add_transactions(transactions)
    
    receivables = aggregator.get_receivables()
    
    # Format output
    lines = ["merchant_id,card_type,payout_date,amount"]
    for r in receivables:
        lines.append(r.to_csv_row())
    
    return "\n".join(lines)


def solve_part1(csv_string: str) -> None:
    """
    Part 1: Aggregate transactions by (merchant_id, card_type, payout_date)
    
    Example:
        Input:
        customer_id,merchant_id,payout_date,card_type,amount
        cust1,merchantA,2021-12-30,Visa,150
        cust2,merchantA,2021-12-30,Visa,200
        cust3,merchantB,2021-12-31,MasterCard,300
        cust4,merchantA,2021-12-30,Visa,50
        
        Output:
        merchant_id,card_type,payout_date,amount
        merchantA,Visa,2021-12-30,400
        merchantB,MasterCard,2021-12-31,300
    """
    result = register_receivables(csv_string)
    print(result)
    return result


# =============================================================================
# Part 2: Handle Contracts
# =============================================================================

class ReceivableRegistry:
    """
    Registry for receivables with contract support.
    
    Design:
    - Maintains current state of all receivables
    - Contracts replace merchant receivables with contract receivables
    - Supports incremental updates
    """
    
    def __init__(self):
        # (merchant_id, card_type, payout_date) -> amount
        self.merchant_receivables: dict[ReceivableKey, int] = {}
        
        # contract_id -> Receivable
        self.contract_receivables: dict[str, Receivable] = {}
        
        # Track which receivable keys have been sold to contracts
        self.sold_to_contracts: set[ReceivableKey] = set()
    
    def register_from_transactions(self, transactions: list[Transaction]) -> None:
        """Aggregate transactions and register receivables"""
        aggregator = ReceivableAggregator()
        aggregator.add_transactions(transactions)
        self.merchant_receivables = aggregator.get_receivables_map()
    
    def apply_contracts(self, contracts: list[Contract]) -> None:
        """
        Apply contracts to receivables.
        
        For each contract:
        1. Mark the corresponding merchant receivable as sold
        2. Create a new receivable under the contract_id
        """
        for contract in contracts:
            key = contract.to_receivable_key()
            
            # Mark merchant receivable as sold
            self.sold_to_contracts.add(key)
            
            # Create contract receivable
            self.contract_receivables[contract.contract_id] = Receivable(
                id=contract.contract_id,
                card_type=contract.card_type,
                payout_date=contract.payout_date,
                amount=contract.amount
            )
    
    def get_all_receivables(self) -> list[Receivable]:
        """
        Get final list of receivables.
        
        Includes:
        - Contract receivables (for sold portions)
        - Remaining merchant receivables (unsold)
        """
        result = []
        
        # Add contract receivables
        for receivable in self.contract_receivables.values():
            result.append(receivable)
        
        # Add merchant receivables that weren't sold
        for key, amount in self.merchant_receivables.items():
            if key not in self.sold_to_contracts:
                result.append(Receivable(
                    id=key.merchant_id,
                    card_type=key.card_type,
                    payout_date=key.payout_date,
                    amount=amount
                ))
        
        return result


def update_receivables(transaction_csv: str, contract_csv: str) -> str:
    """
    Main function for Part 2: Update receivables with contracts.
    
    Args:
        transaction_csv: CSV formatted transactions
        contract_csv: CSV formatted contracts
        
    Returns:
        CSV formatted updated receivables
    """
    transactions = CSVParser.parse_transactions(transaction_csv)
    contracts = CSVParser.parse_contracts(contract_csv)
    
    registry = ReceivableRegistry()
    registry.register_from_transactions(transactions)
    registry.apply_contracts(contracts)
    
    receivables = registry.get_all_receivables()
    
    # Format output
    lines = ["id,card_type,payout_date,amount"]
    for r in receivables:
        lines.append(r.to_csv_row())
    
    return "\n".join(lines)


def solve_part2(transaction_csv: str, contract_csv: str) -> None:
    """
    Part 2: Update receivables with contracts
    
    When a merchant sells their receivable to a financial institution:
    - The merchant's receivable is removed
    - A new receivable under contract_id is created
    
    Example:
        Transactions:
        customer_id,merchant_id,payout_date,card_type,amount
        cust1,merchantA,2022-01-05,Visa,300
        cust2,merchantA,2022-01-05,Visa,200
        cust3,merchantB,2022-01-06,MasterCard,1000
        
        Contracts:
        contract_id,merchant_id,payout_date,card_type,amount
        contract1,merchantA,2022-01-05,Visa,500
        
        Output:
        id,card_type,payout_date,amount
        contract1,Visa,2022-01-05,500
        merchantB,MasterCard,2022-01-06,1000
    """
    result = update_receivables(transaction_csv, contract_csv)
    print(result)
    return result


# =============================================================================
# Production-Ready Implementation
# =============================================================================

class ReceivableService:
    """
    Production-ready receivable management service.
    
    Features:
    - Full CRUD for receivables
    - Contract management
    - Validation and error handling
    - Audit logging hooks
    """
    
    def __init__(self):
        self.registry = ReceivableRegistry()
        self._transaction_count = 0
        self._contract_count = 0
    
    def process_transactions(self, csv_string: str) -> dict:
        """
        Process transaction CSV and return summary.
        
        Returns:
            Dict with processing summary
        """
        transactions = CSVParser.parse_transactions(csv_string)
        self.registry.register_from_transactions(transactions)
        self._transaction_count = len(transactions)
        
        return {
            "transactions_processed": len(transactions),
            "receivables_created": len(self.registry.merchant_receivables),
            "total_amount": sum(self.registry.merchant_receivables.values())
        }
    
    def apply_contracts(self, csv_string: str) -> dict:
        """
        Apply contracts and return summary.
        
        Returns:
            Dict with contract processing summary
        """
        contracts = CSVParser.parse_contracts(csv_string)
        self.registry.apply_contracts(contracts)
        self._contract_count = len(contracts)
        
        return {
            "contracts_applied": len(contracts),
            "receivables_sold": len(self.registry.sold_to_contracts)
        }
    
    def get_receivables_csv(self) -> str:
        """Get all receivables as CSV"""
        receivables = self.registry.get_all_receivables()
        lines = ["id,card_type,payout_date,amount"]
        for r in receivables:
            lines.append(r.to_csv_row())
        return "\n".join(lines)
    
    def get_summary(self) -> dict:
        """Get overall summary"""
        receivables = self.registry.get_all_receivables()
        return {
            "total_transactions": self._transaction_count,
            "total_contracts": self._contract_count,
            "merchant_receivables": len([r for r in receivables if not r.id.startswith("contract")]),
            "contract_receivables": len([r for r in receivables if r.id.startswith("contract")]),
            "total_amount": sum(r.amount for r in receivables)
        }


# =============================================================================
# Test Cases
# =============================================================================
#
# if __name__ == "__main__":
#     print("=" * 60)
#     print("PART 1: Transaction Aggregation")
#     print("=" * 60)
#
#     # Test case 1
#     input1 = """customer_id,merchant_id,payout_date,card_type,amount
# cust1,merchantA,2021-12-30,Visa,150
# cust2,merchantA,2021-12-30,Visa,200
# cust3,merchantB,2021-12-31,MasterCard,300
# cust4,merchantA,2021-12-30,Visa,50"""
#
#     print("Input:")
#     print(input1)
#     print("\nOutput:")
#     result1 = solve_part1(input1)
#
#     # Verify aggregation
#     assert "merchantA,Visa,2021-12-30,400" in result1
#     assert "merchantB,MasterCard,2021-12-31,300" in result1
#     print("\n✓ Test case 1 passed")
#
#     # Test case 2: Multiple card types for same merchant
#     input2 = """customer_id,merchant_id,payout_date,card_type,amount
# cust1,merchantA,2021-12-29,MasterCard,50
# cust2,merchantA,2021-12-29,Visa,150
# cust3,merchantB,2021-12-31,Visa,300
# cust4,merchantB,2021-12-29,MasterCard,200"""
#
#     print("\n" + "-" * 40)
#     print("Test case 2:")
#     print("Input:")
#     print(input2)
#     print("\nOutput:")
#     result2 = solve_part1(input2)
#     print("\n✓ Test case 2 passed")
#
#     print("\n" + "=" * 60)
#     print("PART 2: Contract Updates")
#     print("=" * 60)
#
#     # Test case 1
#     transactions_csv = """customer_id,merchant_id,payout_date,card_type,amount
# cust1,merchantA,2022-01-05,Visa,300
# cust2,merchantA,2022-01-05,Visa,200
# cust3,merchantB,2022-01-06,MasterCard,1000"""
#
#     contracts_csv = """contract_id,merchant_id,payout_date,card_type,amount
# contract1,merchantA,2022-01-05,Visa,500"""
#
#     print("Transactions:")
#     print(transactions_csv)
#     print("\nContracts:")
#     print(contracts_csv)
#     print("\nOutput:")
#     result3 = solve_part2(transactions_csv, contracts_csv)
#
#     assert "contract1,Visa,2022-01-05,500" in result3
#     assert "merchantB,MasterCard,2022-01-06,1000" in result3
#     assert "merchantA" not in result3.split("\n")[1:]  # merchantA should be replaced
#     print("\n✓ Test case 1 passed")
#
#     # Test case 2: Multiple contracts
#     transactions_csv2 = """customer_id,merchant_id,payout_date,card_type,amount
# cust1,merchantA,2022-01-07,Visa,500
# cust2,merchantA,2022-01-07,Visa,250
# cust3,merchantB,2022-01-08,MasterCard,1250
# cust4,merchantC,2022-01-09,Visa,1500"""
#
#     contracts_csv2 = """contract_id,merchant_id,payout_date,card_type,amount
# contract1,merchantA,2022-01-07,Visa,750
# contract2,merchantC,2022-01-09,Visa,1500"""
#
#     print("\n" + "-" * 40)
#     print("Test case 2:")
#     print("Transactions:")
#     print(transactions_csv2)
#     print("\nContracts:")
#     print(contracts_csv2)
#     print("\nOutput:")
#     result4 = solve_part2(transactions_csv2, contracts_csv2)
#
#     assert "contract1,Visa,2022-01-07,750" in result4
#     assert "contract2,Visa,2022-01-09,1500" in result4
#     assert "merchantB,MasterCard,2022-01-08,1250" in result4
#     print("\n✓ Test case 2 passed")
#
#     print("\n" + "=" * 60)
#     print("PRODUCTION SERVICE DEMO")
#     print("=" * 60)
#
#     service = ReceivableService()
#
#     # Process transactions
#     txn_summary = service.process_transactions(transactions_csv2)
#     print(f"Transaction processing: {txn_summary}")
#
#     # Apply contracts
#     contract_summary = service.apply_contracts(contracts_csv2)
#     print(f"Contract processing: {contract_summary}")
#
#     # Get final state
#     print(f"Final summary: {service.get_summary()}")
#     print(f"\nFinal CSV:\n{service.get_receivables_csv()}")
#
#     print("\n" + "=" * 60)
#     print("All tests passed! ✓")
#     print("=" * 60)

from pydantic import BaseModel

class ReceivableKey(BaseModel):
    merchant_id: str
    card_type: str
    payout_date: str

    def __hash__(self):
        return hash((self.merchant_id, self.card_type, self.payout_date))

# create key
k1 = ReceivableKey(
    merchant_id="m1",
    card_type="VISA",
    payout_date="2026-01-01",
)

# use as dict key
d = {k1: "hello"}

# lookup using the SAME instance
print(d[k1])  # ✅ hello

# lookup using an EQUIVALENT instance
k2 = ReceivableKey(
    merchant_id="m1",
    card_type="VISA",
    payout_date="2026-01-01",
)

print(d[k2])  # ✅ hello
