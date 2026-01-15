"""
Stripe Interview: Fraud Score Calculator

Problem (from programhelp.net):
You are given:
- transactions_list: list of transactions for a day
- merchants_list: list of merchants with base_score
- rules_list: list of rules corresponding to each transaction

Calculate each merchant's fraud score based on transaction behavior.

Scoring Rules (applied in SEPARATE PASSES):
1. Transaction amount rule: If amount > min_transaction_amount, multiply current_score by multiplicative_factor
2. Repeat customer rule: If customer has 3+ transactions to same merchant, add additive_factors cumulatively
3. High-frequency hourly rule: If 3+ transactions from same customer in same hour:
   - Hour 12-17: ADD penalty each time
   - Hour 9-11 or 18-21: SUBTRACT penalty each time

Key insight: Rules must be applied in SEPARATE PASSES (not combined in one loop)

Time: 45-60 minutes
Focus: State management, multi-pass processing, rule-based systems
Sources: https://programhelp.net/oa/stripe-oa-questions-software-engineer/

=============================================================================
TEST CASES
=============================================================================

Test 1: Transaction amount rule only
    Merchants: [{"id": "M1", "base_score": 100}]
    Transactions: [{"merchant": "M1", "amount": 5000, "customer": "C1", "hour": 10}]
    Rules: {"min_amount": 1000, "multiplier": 1.5}
    Output: M1 score = 100 × 1.5 = 150

Test 2: Repeat customer rule (3+ transactions)
    Merchants: [{"id": "M1", "base_score": 100}]
    Transactions: [
        {"merchant": "M1", "customer": "C1"},
        {"merchant": "M1", "customer": "C1"},
        {"merchant": "M1", "customer": "C1"}  # 3rd triggers
    ]
    Rules: {"additive_factor": 20}
    Output: M1 score = 100 + 20 = 120 (triggered on 3rd txn)

Test 3: Repeat customer - 4th and 5th transactions
    Merchants: [{"id": "M1", "base_score": 100}]
    Transactions: 5 transactions from C1 to M1
    Rules: {"additive_factor": 10}
    Output: M1 score = 100 + 10 + 10 + 10 = 130 (3rd, 4th, 5th each add)

Test 4: High-frequency hourly rule (peak hours 12-17)
    Merchants: [{"id": "M1", "base_score": 100}]
    Transactions: 3 transactions from C1 in hour 14
    Rules: {"penalty": 15}
    Output: M1 score = 100 + 15 = 115 (add during peak)

Test 5: High-frequency hourly rule (off-peak 9-11)
    Merchants: [{"id": "M1", "base_score": 100}]
    Transactions: 3 transactions from C1 in hour 10
    Rules: {"penalty": 15}
    Output: M1 score = 100 - 15 = 85 (subtract during off-peak)

Test 6: Combined rules - all apply
    Merchants: [{"id": "M1", "base_score": 100}]
    Apply amount rule first, then repeat, then hourly
    Order of operations matters!

EDGE CASES:
- No transactions for a merchant → score unchanged
- Customer with exactly 2 transactions (doesn't trigger repeat rule)
- Exactly 3 transactions in same hour (triggers on 3rd)
- Hour = 12 exactly (boundary of peak hours)
- Hour = 17 exactly (boundary of peak hours)
- Hour = 11 (boundary of off-peak)
- Hour = 21 (boundary of off-peak)
- Hour outside 9-21 range (no hourly rule)
- Multiple merchants with interleaved transactions
- Zero base score (multiplier has no effect)
- Negative additive factors (allowed?)
"""

from dataclasses import dataclass, field
from collections import defaultdict
from typing import Optional


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class Transaction:
    """A single transaction"""
    id: str
    merchant_id: str
    customer_id: str
    amount: float
    hour: int  # 0-23
    
    def __post_init__(self):
        # Validate hour
        if not 0 <= self.hour <= 23:
            raise ValueError(f"Invalid hour: {self.hour}")


@dataclass
class Merchant:
    """Merchant with base score"""
    id: str
    name: str
    base_score: float


@dataclass
class Rule:
    """Scoring rule for a transaction"""
    transaction_id: str
    min_transaction_amount: float
    multiplicative_factor: float
    additive_factor: float
    hourly_penalty: float


@dataclass
class MerchantScore:
    """Tracks merchant's score and related statistics"""
    merchant_id: str
    current_score: float
    
    # Track customer transactions for repeat rule
    customer_transaction_counts: dict = field(default_factory=lambda: defaultdict(int))
    
    # Track customer-hour transactions for frequency rule
    customer_hour_counts: dict = field(default_factory=lambda: defaultdict(int))


# =============================================================================
# Fraud Score Calculator
# =============================================================================

class FraudScoreCalculator:
    """
    Calculates merchant fraud scores using multi-pass rule processing.
    
    CRITICAL: Stripe explicitly requires rules to be applied in SEPARATE PASSES.
    This tests whether you prioritize code clarity over premature optimization.
    
    Design:
    - Each rule type is a separate pass
    - State is accumulated across transactions
    - Clear separation of concerns
    """
    
    def __init__(self):
        self.merchant_scores: dict[str, MerchantScore] = {}
        self.transactions: list[Transaction] = []
        self.rules: dict[str, Rule] = {}  # transaction_id -> Rule
        
        # State for tracking patterns
        self.customer_merchant_txns: dict[tuple, list] = defaultdict(list)  # (merchant, customer) -> [txn_ids]
        self.customer_merchant_hour_txns: dict[tuple, list] = defaultdict(list)  # (merchant, customer, hour) -> [txn_ids]
    
    def load_data(
        self,
        merchants: list[dict],
        transactions: list[dict],
        rules: list[dict]
    ) -> None:
        """Load and index all data"""
        # Initialize merchant scores
        for m in merchants:
            self.merchant_scores[m['id']] = MerchantScore(
                merchant_id=m['id'],
                current_score=m['base_score']
            )
        
        # Load transactions and build indexes
        for t in transactions:
            txn = Transaction(
                id=t['id'],
                merchant_id=t['merchant_id'],
                customer_id=t['customer_id'],
                amount=t['amount'],
                hour=t['hour']
            )
            self.transactions.append(txn)
            
            # Build indexes for pattern detection
            key_mc = (txn.merchant_id, txn.customer_id)
            self.customer_merchant_txns[key_mc].append(txn.id)
            
            key_mch = (txn.merchant_id, txn.customer_id, txn.hour)
            self.customer_merchant_hour_txns[key_mch].append(txn.id)
        
        # Load rules
        for r in rules:
            self.rules[r['transaction_id']] = Rule(
                transaction_id=r['transaction_id'],
                min_transaction_amount=r['min_transaction_amount'],
                multiplicative_factor=r['multiplicative_factor'],
                additive_factor=r['additive_factor'],
                hourly_penalty=r['hourly_penalty']
            )
    
    def calculate_scores(self) -> dict[str, float]:
        """
        Calculate final scores using THREE SEPARATE PASSES.
        
        This is the key design decision Stripe tests for.
        """
        # PASS 1: Transaction Amount Rule
        self._apply_transaction_amount_rule()
        
        # PASS 2: Repeat Customer Rule
        self._apply_repeat_customer_rule()
        
        # PASS 3: High-Frequency Hourly Rule
        self._apply_hourly_frequency_rule()
        
        # Return final scores
        return {
            merchant_id: score.current_score 
            for merchant_id, score in self.merchant_scores.items()
        }
    
    def _apply_transaction_amount_rule(self) -> None:
        """
        PASS 1: Apply multiplicative factor based on transaction amount.
        
        If transaction.amount > rule.min_transaction_amount:
            merchant.score *= rule.multiplicative_factor
        """
        for txn in self.transactions:
            if txn.id not in self.rules:
                continue
            
            rule = self.rules[txn.id]
            merchant = self.merchant_scores.get(txn.merchant_id)
            
            if merchant and txn.amount > rule.min_transaction_amount:
                merchant.current_score *= rule.multiplicative_factor
    
    def _apply_repeat_customer_rule(self) -> None:
        """
        PASS 2: Add penalty for repeat customers (3+ transactions).
        
        If customer has made 3+ transactions to same merchant,
        add ALL corresponding rules' additive_factors cumulatively.
        """
        for (merchant_id, customer_id), txn_ids in self.customer_merchant_txns.items():
            if len(txn_ids) >= 3:
                merchant = self.merchant_scores.get(merchant_id)
                if not merchant:
                    continue
                
                # Add additive factors for ALL transactions in this group
                for txn_id in txn_ids:
                    if txn_id in self.rules:
                        merchant.current_score += self.rules[txn_id].additive_factor
    
    def _apply_hourly_frequency_rule(self) -> None:
        """
        PASS 3: Apply hourly frequency penalties.
        
        If 3+ transactions from same customer in same hour to same merchant:
        - Hour 12-17 (inclusive): ADD penalty for 3rd and each subsequent transaction
        - Hour 9-11 or 18-21 (inclusive): SUBTRACT penalty for 3rd and each subsequent
        """
        for (merchant_id, customer_id, hour), txn_ids in self.customer_merchant_hour_txns.items():
            if len(txn_ids) < 3:
                continue
            
            merchant = self.merchant_scores.get(merchant_id)
            if not merchant:
                continue
            
            # Determine if hour triggers add or subtract
            is_add_hour = 12 <= hour <= 17
            is_subtract_hour = (9 <= hour <= 11) or (18 <= hour <= 21)
            
            if not (is_add_hour or is_subtract_hour):
                continue  # Outside penalty hours
            
            # Apply penalty for 3rd and subsequent transactions
            for txn_id in txn_ids[2:]:  # Starting from index 2 (3rd transaction)
                if txn_id in self.rules:
                    penalty = self.rules[txn_id].hourly_penalty
                    if is_add_hour:
                        merchant.current_score += penalty
                    else:  # is_subtract_hour
                        merchant.current_score -= penalty


# =============================================================================
# Convenience Function
# =============================================================================

def calculate_fraud_scores(
    merchants: list[dict],
    transactions: list[dict],
    rules: list[dict]
) -> dict[str, float]:
    """
    Calculate fraud scores for all merchants.
    
    Args:
        merchants: List of {"id": str, "base_score": float}
        transactions: List of {"id": str, "merchant_id": str, "customer_id": str, "amount": float, "hour": int}
        rules: List of {"transaction_id": str, "min_transaction_amount": float, 
                        "multiplicative_factor": float, "additive_factor": float, "hourly_penalty": float}
    
    Returns:
        Dict of merchant_id -> final_score
    """
    calculator = FraudScoreCalculator()
    calculator.load_data(merchants, transactions, rules)
    return calculator.calculate_scores()


# =============================================================================
# Alternative: Single-Pass with Clear Separation (Interview Variant)
# =============================================================================

class FraudScoreCalculatorSinglePass:
    """
    Alternative implementation that processes in logical phases.
    
    Use this if interviewer allows single-pass but wants clear structure.
    Still separates the logic clearly.
    """
    
    def calculate(
        self,
        merchants: list[dict],
        transactions: list[dict],
        rules: list[dict]
    ) -> dict[str, float]:
        # Initialize scores
        scores = {m['id']: m['base_score'] for m in merchants}
        rules_map = {r['transaction_id']: r for r in rules}
        
        # Build pattern maps
        mc_counts = defaultdict(list)  # (merchant, customer) -> amounts
        mch_counts = defaultdict(list)  # (merchant, customer, hour) -> (txn_id, amount)
        
        # Phase 1: Collect data and apply transaction amount rule
        for txn in transactions:
            tid = txn['id']
            mid = txn['merchant_id']
            cid = txn['customer_id']
            amount = txn['amount']
            hour = txn['hour']
            
            mc_counts[(mid, cid)].append(amount)
            mch_counts[(mid, cid, hour)].append((tid, amount))
            
            # Transaction amount rule (multiplicative)
            if tid in rules_map:
                rule = rules_map[tid]
                if amount > rule['min_transaction_amount']:
                    scores[mid] *= rule['multiplicative_factor']
        
        # Phase 2: Repeat customer rule
        for (mid, cid), amounts in mc_counts.items():
            if len(amounts) >= 3:
                # Need to find all transaction IDs for this merchant-customer pair
                for txn in transactions:
                    if txn['merchant_id'] == mid and txn['customer_id'] == cid:
                        if txn['id'] in rules_map:
                            scores[mid] += rules_map[txn['id']]['additive_factor']
        
        # Phase 3: Hourly frequency rule
        for (mid, cid, hour), txn_list in mch_counts.items():
            if len(txn_list) >= 3:
                is_add = 12 <= hour <= 17
                is_sub = (9 <= hour <= 11) or (18 <= hour <= 21)
                
                for tid, _ in txn_list[2:]:  # 3rd and subsequent
                    if tid in rules_map:
                        penalty = rules_map[tid]['hourly_penalty']
                        if is_add:
                            scores[mid] += penalty
                        elif is_sub:
                            scores[mid] -= penalty
        
        return scores


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("FRAUD SCORE CALCULATOR TESTS")
    print("=" * 60)
    
    # Test 1: Transaction amount rule only
    print("\n--- Test 1: Transaction Amount Rule ---")
    
    merchants_1 = [
        {"id": "M1", "name": "Merchant 1", "base_score": 100.0}
    ]
    transactions_1 = [
        {"id": "T1", "merchant_id": "M1", "customer_id": "C1", "amount": 500, "hour": 10}
    ]
    rules_1 = [
        {"transaction_id": "T1", "min_transaction_amount": 100, 
         "multiplicative_factor": 1.5, "additive_factor": 0, "hourly_penalty": 0}
    ]
    
    result = calculate_fraud_scores(merchants_1, transactions_1, rules_1)
    print(f"Base: 100, Amount 500 > 100, Factor 1.5 -> {result['M1']}")
    assert result['M1'] == 150.0, f"Expected 150.0, got {result['M1']}"
    print("✓ Transaction amount rule passed")
    
    # Test 2: Repeat customer rule
    print("\n--- Test 2: Repeat Customer Rule (3+ transactions) ---")
    
    merchants_2 = [
        {"id": "M1", "name": "Merchant 1", "base_score": 100.0}
    ]
    transactions_2 = [
        {"id": "T1", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 10},
        {"id": "T2", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 11},
        {"id": "T3", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 12},
    ]
    rules_2 = [
        {"transaction_id": "T1", "min_transaction_amount": 1000, 
         "multiplicative_factor": 1.0, "additive_factor": 10, "hourly_penalty": 0},
        {"transaction_id": "T2", "min_transaction_amount": 1000, 
         "multiplicative_factor": 1.0, "additive_factor": 20, "hourly_penalty": 0},
        {"transaction_id": "T3", "min_transaction_amount": 1000, 
         "multiplicative_factor": 1.0, "additive_factor": 30, "hourly_penalty": 0},
    ]
    
    result = calculate_fraud_scores(merchants_2, transactions_2, rules_2)
    # 3 transactions -> add all additive factors: 100 + 10 + 20 + 30 = 160
    print(f"Base: 100, 3 transactions -> add 10+20+30 = {result['M1']}")
    assert result['M1'] == 160.0, f"Expected 160.0, got {result['M1']}"
    print("✓ Repeat customer rule passed")
    
    # Test 3: Hourly frequency rule - ADD hours (12-17)
    print("\n--- Test 3: Hourly Frequency Rule (ADD hours 12-17) ---")
    
    merchants_3 = [
        {"id": "M1", "name": "Merchant 1", "base_score": 100.0}
    ]
    transactions_3 = [
        {"id": "T1", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 14},
        {"id": "T2", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 14},
        {"id": "T3", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 14},  # 3rd in hour 14
        {"id": "T4", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 14},  # 4th
    ]
    rules_3 = [
        {"transaction_id": f"T{i}", "min_transaction_amount": 1000, 
         "multiplicative_factor": 1.0, "additive_factor": 0, "hourly_penalty": 5}
        for i in range(1, 5)
    ]
    
    result = calculate_fraud_scores(merchants_3, transactions_3, rules_3)
    # Hour 14 is in 12-17 range -> ADD penalty for T3 and T4: 100 + 5 + 5 = 110
    print(f"Hour 14 (add range), 4 transactions -> add penalty for 3rd,4th = {result['M1']}")
    assert result['M1'] == 110.0, f"Expected 110.0, got {result['M1']}"
    print("✓ Hourly ADD rule passed")
    
    # Test 4: Hourly frequency rule - SUBTRACT hours (9-11)
    print("\n--- Test 4: Hourly Frequency Rule (SUBTRACT hours 9-11) ---")
    
    merchants_4 = [
        {"id": "M1", "name": "Merchant 1", "base_score": 100.0}
    ]
    transactions_4 = [
        {"id": "T1", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 10},
        {"id": "T2", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 10},
        {"id": "T3", "merchant_id": "M1", "customer_id": "C1", "amount": 50, "hour": 10},
    ]
    rules_4 = [
        {"transaction_id": f"T{i}", "min_transaction_amount": 1000, 
         "multiplicative_factor": 1.0, "additive_factor": 0, "hourly_penalty": 15}
        for i in range(1, 4)
    ]
    
    result = calculate_fraud_scores(merchants_4, transactions_4, rules_4)
    # Hour 10 is in 9-11 range -> SUBTRACT penalty: 100 - 15 = 85
    print(f"Hour 10 (subtract range), 3 transactions -> subtract penalty for 3rd = {result['M1']}")
    assert result['M1'] == 85.0, f"Expected 85.0, got {result['M1']}"
    print("✓ Hourly SUBTRACT rule passed")
    
    # Test 5: Combined rules (multi-pass)
    print("\n--- Test 5: Combined Rules (Multi-Pass) ---")
    
    merchants_5 = [
        {"id": "M1", "name": "Merchant 1", "base_score": 100.0}
    ]
    transactions_5 = [
        {"id": "T1", "merchant_id": "M1", "customer_id": "C1", "amount": 500, "hour": 14},
        {"id": "T2", "merchant_id": "M1", "customer_id": "C1", "amount": 500, "hour": 14},
        {"id": "T3", "merchant_id": "M1", "customer_id": "C1", "amount": 500, "hour": 14},
    ]
    rules_5 = [
        {"transaction_id": "T1", "min_transaction_amount": 100, 
         "multiplicative_factor": 1.2, "additive_factor": 10, "hourly_penalty": 5},
        {"transaction_id": "T2", "min_transaction_amount": 100, 
         "multiplicative_factor": 1.1, "additive_factor": 10, "hourly_penalty": 5},
        {"transaction_id": "T3", "min_transaction_amount": 100, 
         "multiplicative_factor": 1.0, "additive_factor": 10, "hourly_penalty": 5},
    ]
    
    result = calculate_fraud_scores(merchants_5, transactions_5, rules_5)
    
    # Pass 1 (multiplicative): 100 * 1.2 * 1.1 * 1.0 = 132
    # Pass 2 (repeat customer, 3 txns): 132 + 10 + 10 + 10 = 162
    # Pass 3 (hourly, hour 14, add): 162 + 5 = 167 (only T3 is 3rd)
    expected = 100 * 1.2 * 1.1 * 1.0 + 10 + 10 + 10 + 5
    print(f"Combined result: {result['M1']}")
    print(f"Expected: 100 * 1.2 * 1.1 + 30 + 5 = {expected}")
    assert abs(result['M1'] - expected) < 0.01, f"Expected {expected}, got {result['M1']}"
    print("✓ Combined rules test passed")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

