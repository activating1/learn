"""
Stripe Interview: Transaction Fee Calculator

Source: https://programhelp.net/en/vo/stripe-2026-new-grad-vo-interview/
        https://programhelp.net/en/vo/stripe-vo-real-coding-2/

Problem:
Parse CSV transactions and calculate fees based on transaction status.

Part 1: Basic fee calculation
- payment_completed: amount × 2.1% + 30
- dispute_lost: 15
- dispute_won: 15 if provider = "card", else 0

Part 2: Multi-Country Fee Extension
- For payment_completed, fee rate varies by (provider, country)
- Other statuses unchanged

Key assessment points:
- Structure clarity
- State classification
- Business rule accuracy
- Code maintainability

Time: 40-50 minutes
Focus: Business logic, clean code, extensibility

=============================================================================
TEST CASES - Part 1 (Basic Fee Calculation)
=============================================================================

Test 1: payment_completed standard
    Input:  {"status": "payment_completed", "amount": 1000, "provider": "card"}
    Fee:    1000 × 0.021 + 30 = 21 + 30 = 51

Test 2: payment_completed small amount
    Input:  {"status": "payment_completed", "amount": 100}
    Fee:    100 × 0.021 + 30 = 2.1 + 30 = 32.1

Test 3: dispute_lost (flat fee)
    Input:  {"status": "dispute_lost", "amount": 5000, "provider": "card"}
    Fee:    15 (amount doesn't matter)

Test 4: dispute_won with card provider
    Input:  {"status": "dispute_won", "provider": "card"}
    Fee:    15

Test 5: dispute_won with non-card provider
    Input:  {"status": "dispute_won", "provider": "bank_transfer"}
    Fee:    0

=============================================================================
TEST CASES - Part 2 (Multi-Country Rates)
=============================================================================

Test 1: US with card
    Input:  {"status": "payment_completed", "amount": 1000, "provider": "card", "country": "US"}
    Rate:   2.9% + 30 (example US rate)
    Fee:    1000 × 0.029 + 30 = 59

Test 2: EU with card (lower rate)
    Input:  {"status": "payment_completed", "amount": 1000, "provider": "card", "country": "EU"}
    Rate:   1.4% + 25 (example EU rate)
    Fee:    1000 × 0.014 + 25 = 39

Test 3: Unknown country (fallback to default)
    Input:  {"status": "payment_completed", "amount": 1000, "country": "XX"}
    Fee:    Use default 2.1% + 30 = 51

Test 4: Bank transfer (different rate than card)
    Input:  {"status": "payment_completed", "amount": 1000, "provider": "bank", "country": "US"}
    Fee:    Different rate table for bank provider

EDGE CASES:
- Amount = 0 → fee = 30 (just the fixed component)
- Negative amount (refund?) → handle appropriately
- Unknown status → error or skip
- Missing provider field → default to card?
- Missing country field → use default rate
- Very large amount (overflow considerations)
- Decimal amounts (cents precision)
- CSV with malformed rows
- Empty CSV file
- Headers with different casing
"""

from dataclasses import dataclass
from collections import defaultdict
from typing import Optional, Callable
from enum import Enum
import csv
from io import StringIO


# =============================================================================
# Domain Models
# =============================================================================

class TransactionStatus(Enum):
    PAYMENT_COMPLETED = "payment_completed"
    DISPUTE_LOST = "dispute_lost"
    DISPUTE_WON = "dispute_won"


class CardProvider(Enum):
    CARD = "card"
    PAYPAL = "paypal"
    BANK_TRANSFER = "bank_transfer"


@dataclass
class Transaction:
    """Represents a payment transaction"""
    id: str
    user_id: str
    amount: float
    provider: str
    country: str
    status: str
    
    @property
    def status_enum(self) -> Optional[TransactionStatus]:
        try:
            return TransactionStatus(self.status.lower().strip())
        except ValueError:
            return None


@dataclass
class FeeResult:
    """Result of fee calculation for a transaction"""
    transaction_id: str
    user_id: str
    fee: float
    status: str


# =============================================================================
# Part 1: Basic Fee Calculator
# =============================================================================

class BasicFeeCalculator:
    """
    Calculates transaction fees based on status.
    
    Fee Rules:
    - payment_completed: amount × 2.1% + 30
    - dispute_lost: flat $15
    - dispute_won: $15 if card provider, $0 otherwise
    
    Design:
    - Strategy pattern for different status handlers
    - Easy to extend with new statuses
    - Clear separation of fee logic
    """
    
    # Default rates
    PAYMENT_COMPLETED_RATE = 0.021  # 2.1%
    PAYMENT_COMPLETED_FIXED = 30.0
    DISPUTE_LOST_FEE = 15.0
    DISPUTE_WON_CARD_FEE = 15.0
    
    def calculate_fee(self, transaction: Transaction) -> float:
        """
        Calculate fee for a single transaction.
        
        Args:
            transaction: Transaction object
            
        Returns:
            Fee amount (float)
        """
        status = transaction.status.lower().strip()
        
        if status == "payment_completed":
            return self._fee_payment_completed(transaction)
        elif status == "dispute_lost":
            return self._fee_dispute_lost(transaction)
        elif status == "dispute_won":
            return self._fee_dispute_won(transaction)
        else:
            # Unknown status - no fee or raise error based on requirements
            return 0.0
    
    def _fee_payment_completed(self, txn: Transaction) -> float:
        """Fee: amount × 2.1% + 30"""
        return txn.amount * self.PAYMENT_COMPLETED_RATE + self.PAYMENT_COMPLETED_FIXED
    
    def _fee_dispute_lost(self, txn: Transaction) -> float:
        """Fee: flat $15"""
        return self.DISPUTE_LOST_FEE
    
    def _fee_dispute_won(self, txn: Transaction) -> float:
        """Fee: $15 if card provider, $0 otherwise"""
        if txn.provider.lower().strip() == "card":
            return self.DISPUTE_WON_CARD_FEE
        return 0.0


# =============================================================================
# Part 2: Multi-Country Fee Extension
# =============================================================================

@dataclass
class FeeRate:
    """Fee rate configuration"""
    percentage: float
    fixed: float


class MultiCountryFeeCalculator:
    """
    Extended calculator with country/provider-specific rates.
    
    For payment_completed:
    - Rate varies by (provider, country) tuple
    - Falls back to default rate if not specified
    
    Other statuses remain unchanged.
    
    Design:
    - Configuration-driven rates (easy to update without code changes)
    - Tuple keys for (provider, country) lookup
    - Clean fallback to defaults
    """
    
    DEFAULT_RATE = FeeRate(percentage=0.021, fixed=30.0)
    DISPUTE_LOST_FEE = 15.0
    DISPUTE_WON_CARD_FEE = 15.0
    
    def __init__(self, rate_config: dict[tuple[str, str], FeeRate] = None):
        """
        Initialize with optional rate configuration.
        
        Args:
            rate_config: Dict mapping (provider, country) -> FeeRate
        """
        self.rates = rate_config or {}
    
    def add_rate(self, provider: str, country: str, percentage: float, fixed: float = 30.0) -> None:
        """Add or update a rate configuration"""
        key = (provider.lower(), country.upper())
        self.rates[key] = FeeRate(percentage=percentage, fixed=fixed)
    
    def get_rate(self, provider: str, country: str) -> FeeRate:
        """Get rate for provider/country, falling back to default"""
        key = (provider.lower(), country.upper())
        return self.rates.get(key, self.DEFAULT_RATE)
    
    def calculate_fee(self, transaction: Transaction) -> float:
        """Calculate fee with country-specific rates"""
        status = transaction.status.lower().strip()
        
        if status == "payment_completed":
            return self._fee_payment_completed(transaction)
        elif status == "dispute_lost":
            return self.DISPUTE_LOST_FEE
        elif status == "dispute_won":
            return self._fee_dispute_won(transaction)
        else:
            return 0.0
    
    def _fee_payment_completed(self, txn: Transaction) -> float:
        """Fee: amount × rate(provider, country) + fixed"""
        rate = self.get_rate(txn.provider, txn.country)
        return txn.amount * rate.percentage + rate.fixed
    
    def _fee_dispute_won(self, txn: Transaction) -> float:
        if txn.provider.lower().strip() == "card":
            return self.DISPUTE_WON_CARD_FEE
        return 0.0


# =============================================================================
# User Expense Aggregator
# =============================================================================

class UserExpenseCalculator:
    """
    Aggregates fees by user.
    
    Parses CSV transactions, calculates fees, and groups by user_id.
    """
    
    def __init__(self, fee_calculator):
        self.fee_calculator = fee_calculator
    
    def parse_csv(self, csv_string: str) -> list[Transaction]:
        """Parse CSV string into Transaction objects"""
        transactions = []
        reader = csv.DictReader(StringIO(csv_string))
        
        for row in reader:
            txn = Transaction(
                id=row.get('id', row.get('transaction_id', '')),
                user_id=row['user_id'],
                amount=float(row['amount']),
                provider=row['provider'],
                country=row.get('country', 'US'),
                status=row['status']
            )
            transactions.append(txn)
        
        return transactions
    
    def calculate_user_expenses(self, csv_string: str) -> dict[str, float]:
        """
        Calculate total fees per user.
        
        Args:
            csv_string: CSV formatted transaction data
            
        Returns:
            Dict of user_id -> total_fees
        """
        transactions = self.parse_csv(csv_string)
        user_fees = defaultdict(float)
        
        for txn in transactions:
            fee = self.fee_calculator.calculate_fee(txn)
            user_fees[txn.user_id] += fee
        
        return dict(user_fees)
    
    def calculate_with_details(self, csv_string: str) -> list[FeeResult]:
        """Calculate fees with full details"""
        transactions = self.parse_csv(csv_string)
        results = []
        
        for txn in transactions:
            fee = self.fee_calculator.calculate_fee(txn)
            results.append(FeeResult(
                transaction_id=txn.id,
                user_id=txn.user_id,
                fee=fee,
                status=txn.status
            ))
        
        return results


# =============================================================================
# Convenience Functions
# =============================================================================

def calculate_transaction_fees(csv_string: str) -> dict[str, float]:
    """
    Part 1: Calculate fees using basic rules.
    
    Returns:
        Dict of user_id -> total_fees
    """
    calculator = UserExpenseCalculator(BasicFeeCalculator())
    return calculator.calculate_user_expenses(csv_string)


def calculate_transaction_fees_multi_country(
    csv_string: str,
    rate_config: dict[tuple[str, str], tuple[float, float]] = None
) -> dict[str, float]:
    """
    Part 2: Calculate fees with country-specific rates.
    
    Args:
        csv_string: CSV transaction data
        rate_config: Optional dict of (provider, country) -> (percentage, fixed)
    
    Returns:
        Dict of user_id -> total_fees
    """
    fee_calc = MultiCountryFeeCalculator()
    
    if rate_config:
        for (provider, country), (pct, fixed) in rate_config.items():
            fee_calc.add_rate(provider, country, pct, fixed)
    
    calculator = UserExpenseCalculator(fee_calc)
    return calculator.calculate_user_expenses(csv_string)


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("TRANSACTION FEE CALCULATOR TESTS")
    print("=" * 60)
    
    # Test 1: Basic payment_completed
    print("\n--- Test 1: Payment Completed Fee ---")
    
    csv_1 = """id,user_id,amount,provider,country,status
T1,U1,1000,card,US,payment_completed"""
    
    result = calculate_transaction_fees(csv_1)
    # Fee = 1000 * 0.021 + 30 = 21 + 30 = 51
    print(f"Amount: 1000, Fee: {result['U1']}")
    assert result['U1'] == 51.0, f"Expected 51.0, got {result['U1']}"
    print("✓ Payment completed fee correct")
    
    # Test 2: Dispute lost
    print("\n--- Test 2: Dispute Lost Fee ---")
    
    csv_2 = """id,user_id,amount,provider,country,status
T1,U1,500,card,US,dispute_lost"""
    
    result = calculate_transaction_fees(csv_2)
    print(f"Dispute lost fee: {result['U1']}")
    assert result['U1'] == 15.0, f"Expected 15.0, got {result['U1']}"
    print("✓ Dispute lost fee correct")
    
    # Test 3: Dispute won - card provider
    print("\n--- Test 3: Dispute Won (Card) ---")
    
    csv_3a = """id,user_id,amount,provider,country,status
T1,U1,500,card,US,dispute_won"""
    
    result = calculate_transaction_fees(csv_3a)
    print(f"Dispute won (card): {result['U1']}")
    assert result['U1'] == 15.0, f"Expected 15.0, got {result['U1']}"
    print("✓ Dispute won (card) fee correct")
    
    # Test 4: Dispute won - non-card provider
    print("\n--- Test 4: Dispute Won (PayPal) ---")
    
    csv_3b = """id,user_id,amount,provider,country,status
T1,U1,500,paypal,US,dispute_won"""
    
    result = calculate_transaction_fees(csv_3b)
    print(f"Dispute won (paypal): {result['U1']}")
    assert result['U1'] == 0.0, f"Expected 0.0, got {result['U1']}"
    print("✓ Dispute won (non-card) fee correct")
    
    # Test 5: Multiple transactions per user
    print("\n--- Test 5: Multiple Transactions ---")
    
    csv_5 = """id,user_id,amount,provider,country,status
T1,U1,1000,card,US,payment_completed
T2,U1,500,card,US,dispute_lost
T3,U2,2000,paypal,US,payment_completed
T4,U2,100,card,US,dispute_won"""
    
    result = calculate_transaction_fees(csv_5)
    # U1: 51 + 15 = 66
    # U2: (2000 * 0.021 + 30) + 15 = 42 + 30 + 15 = 87
    print(f"U1 total: {result['U1']}")
    print(f"U2 total: {result['U2']}")
    assert result['U1'] == 66.0, f"Expected 66.0, got {result['U1']}"
    assert result['U2'] == 87.0, f"Expected 87.0, got {result['U2']}"
    print("✓ Multiple transactions aggregated correctly")
    
    # Test 6: Multi-country rates (Part 2)
    print("\n--- Test 6: Multi-Country Rates ---")
    
    rate_config = {
        ("visa", "US"): (0.021, 30),
        ("visa", "JP"): (0.024, 30),
        ("paypal", "EU"): (0.019, 25),
    }
    
    csv_6 = """id,user_id,amount,provider,country,status
T1,U1,1000,visa,US,payment_completed
T2,U2,1000,visa,JP,payment_completed
T3,U3,1000,paypal,EU,payment_completed"""
    
    result = calculate_transaction_fees_multi_country(csv_6, rate_config)
    
    # U1: 1000 * 0.021 + 30 = 51
    # U2: 1000 * 0.024 + 30 = 54
    # U3: 1000 * 0.019 + 25 = 44
    print(f"U1 (visa, US): {result['U1']}")
    print(f"U2 (visa, JP): {result['U2']}")
    print(f"U3 (paypal, EU): {result['U3']}")
    
    assert result['U1'] == 51.0, f"Expected 51.0, got {result['U1']}"
    assert result['U2'] == 54.0, f"Expected 54.0, got {result['U2']}"
    assert result['U3'] == 44.0, f"Expected 44.0, got {result['U3']}"
    print("✓ Multi-country rates applied correctly")
    
    # Test 7: Default rate fallback
    print("\n--- Test 7: Default Rate Fallback ---")
    
    csv_7 = """id,user_id,amount,provider,country,status
T1,U1,1000,unknown_provider,XX,payment_completed"""
    
    result = calculate_transaction_fees_multi_country(csv_7, rate_config)
    # Should use default: 1000 * 0.021 + 30 = 51
    print(f"Unknown provider/country (default): {result['U1']}")
    assert result['U1'] == 51.0, f"Expected 51.0, got {result['U1']}"
    print("✓ Default rate fallback works")
    
    # Test 8: Fee details
    print("\n--- Test 8: Detailed Fee Results ---")
    
    calculator = UserExpenseCalculator(BasicFeeCalculator())
    details = calculator.calculate_with_details(csv_5)
    
    print("Transaction fee details:")
    for d in details:
        print(f"  {d.transaction_id}: {d.user_id}, {d.status}, fee=${d.fee:.2f}")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

