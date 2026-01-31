"""
Stripe Interview: Account Balance / Debt Settlement

Source: https://programhelp.net/en/vo/stripe-sde-interview-experience-guide/

Problem:
Simulate account transactions, calculate the final balance of each account,
and optimize the number of transactions needed to settle all debts.

This is similar to the "Minimum Number of Transactions to Settle Debt" problem
(LeetCode 465-style).

Part 1: Calculate final balances after all transactions
Part 2: Find minimum number of transactions to settle all debts
Part 3: Ensure auditability (track all transactions)

Key assessment points:
- Financial transaction logic modelingee3
- Data structure selection (hash map / heap)
- Balance of ideas and code hierarchy

Time: 45-60 minutes
Focus: Graph algorithms, backtracking, financial logic
Sources: User provided interview description

=============================================================================
TEST CASES - Part 1 (Balance Calculation)
=============================================================================

Test 1: Simple two-party transaction
    Transactions: [{"from": "A", "to": "B", "amount": 100}]
    Balances: {"A": -100, "B": 100}

Test 2: Multiple transactions, same parties
    Transactions: [
        {"from": "A", "to": "B", "amount": 100},
        {"from": "B", "to": "A", "amount": 30}
    ]
    Balances: {"A": -70, "B": 70}

Test 3: Three-party circular
    Transactions: [
        {"from": "A", "to": "B", "amount": 100},
        {"from": "B", "to": "C", "amount": 100},
        {"from": "C", "to": "A", "amount": 100}
    ]
    Balances: {"A": 0, "B": 0, "C": 0}

=============================================================================
TEST CASES - Part 2 (Minimum Transactions to Settle)
=============================================================================

Test 1: Two parties, one transaction
    Balances: {"A": -50, "B": 50}
    Min Transactions: 1 (A pays B $50)

Test 2: Three parties, two transactions
    Balances: {"A": -100, "B": 60, "C": 40}
    Min Transactions: 2 (A pays B $60, A pays C $40)

Test 3: Already balanced
    Balances: {"A": 0, "B": 0, "C": 0}
    Min Transactions: 0

Test 4: Classic 3-party optimization
    Transactions: [
        {"from": "A", "to": "B", "amount": 10},
        {"from": "B", "to": "C", "amount": 5},
        {"from": "C", "to": "A", "amount": 5}
    ]
    Net: A=-5, B=5, C=0
    Min Transactions: 1 (A pays B $5)

Test 5: Four parties with matching pairs
    Balances: {"A": -10, "B": -10, "C": 10, "D": 10}
    Min Transactions: 2 (A→C, B→D) instead of naive 4

EDGE CASES:
- Empty transaction list → all balances = 0
- Single person (no transactions possible)
- All transactions between same two parties
- Very large number of parties (performance)
- Fractional amounts (cents precision)
- Negative amounts in input (treat as reverse?)
- Same person as from and to (invalid?)
- Zero amount transaction (no-op)
"""
import copy
from dataclasses import dataclass, field
from collections import defaultdict
from typing import Optional
import heapq


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class Transaction:
    """Represents a transaction between two parties"""
    id: str
    from_account: str
    to_account: str
    amount: float
    
    def __str__(self) -> str:
        return f"{self.from_account} -> {self.to_account}: ${self.amount:.2f}"


@dataclass
class SettlementTransaction:
    """A settlement transaction to balance debts"""
    from_account: str
    to_account: str
    amount: float
    reason: str = "debt_settlement"
    
    def __str__(self) -> str:
        return f"{self.from_account} pays {self.to_account}: ${self.amount:.2f}"


@dataclass
class Account:
    """Account with balance tracking"""
    id: str
    balance: float = 0.0
    transaction_history: list = field(default_factory=list)


# =============================================================================
# Part 1: Balance Calculator
# =============================================================================

class BalanceCalculator:
    """
    Calculates final balances after all transactions.
    
    Simple net balance: for each transaction A->B of amount X:
    - A's balance decreases by X (owes X)
    - B's balance increases by X (owed X)
    
    Final balance > 0: others owe you
    Final balance < 0: you owe others
    """
    
    def calculate_balances(self, transactions: list[dict]) -> dict[str, float]:
        """
        Calculate net balance for each account.
        
        Args:
            transactions: List of {"from": str, "to": str, "amount": float}
            
        Returns:
            Dict of account_id -> net_balance
        """
        balances = defaultdict(float)
        
        for txn in transactions:
            from_acc = txn['from']
            to_acc = txn['to']
            amount = txn['amount']
            
            balances[from_acc] -= amount  # Sender loses money
            balances[to_acc] += amount    # Receiver gains money
        
        return dict(balances)
    
    def get_non_zero_balances(self, transactions: list[dict]) -> dict[str, float]:
        """Get only accounts with non-zero balance"""
        balances = self.calculate_balances(transactions)
        return {acc: bal for acc, bal in balances.items() if bal != 0}


# =============================================================================
# Part 2: Minimum Transaction Settlement
# =============================================================================

class DebtSettler:
    """
    Finds minimum number of transactions to settle all debts.
    
    Problem: Given net balances (some positive, some negative),
    find minimum transactions to make all balances zero.
    
    Algorithm: Backtracking with pruning
    - Match debtors (negative balance) with creditors (positive balance)
    - Try all combinations, track minimum
    
    Optimization: Match opposite signs to cancel debts
    """
    # (A, 40), (D, 20), (B, -30), (C, -20), (E, -10) -> (A, B, 30), (A, E, 10), (D, C, 20)
    def backtrack(self, balances, curr_index, settlements, final_ans):
        # Skip zero balances
        while curr_index < len(balances) and balances[curr_index][1] == 0:
            curr_index += 1
        
        # Base case: all settled
        if curr_index == len(balances):
            if not final_ans or len(settlements) < len(final_ans[0]):
                final_ans.clear()
                final_ans.append(copy.deepcopy(settlements))
            return
        
        # Pruning: current path already worse
        if final_ans and len(settlements) >= len(final_ans[0]):
            return
        
        curr_name, curr_bal = balances[curr_index]
        
        # Since sorted (+ first, - after), we only look at negatives
        for i in range(curr_index + 1, len(balances)):
            other_name, other_bal = balances[i]
            
            if other_bal >= 0:
                continue  # Skip other positives
            
            # Settle amount = min of what's owed and what's due
            settle_amt = min(curr_bal, -other_bal)
            
            # Record settlement: debtor pays creditor
            settlements.append((other_name, curr_name, settle_amt))
            
            # Apply settlement
            balances[curr_index] = (curr_name, curr_bal - settle_amt)
            balances[i] = (other_name, other_bal + settle_amt)
            
            # Recurse from same index (curr might have remaining balance)
            self.backtrack(balances, curr_index, settlements, final_ans)
            
            # Backtrack
            settlements.pop()
            balances[curr_index] = (curr_name, curr_bal)
            balances[i] = (other_name, other_bal)


    def find_minimum_transactions(self, non_zero: list) -> list:
        # Sort: positives first (descending), then negatives (ascending by abs)
        sorted_balances = sorted(non_zero, key=lambda x: -x[1])
        final_ans = []
        self.backtrack(sorted_balances, 0, [], final_ans)
        return final_ans[0] if final_ans else []

    def settle_debts(self, balances: dict[str, float]) -> list[SettlementTransaction]:
        """
        Find minimum transactions to settle all debts.
        
        Args:
            balances: Dict of account_id -> net_balance
            
        Returns:
            List of settlement transactions
        """
        # Filter out zero balances
        non_zero = [(acc, bal) for acc, bal in balances.items() if abs(bal) > 0.001]
        
        if not non_zero:
            return []
        
        # Separate into debtors (negative) and creditors (positive)
        amounts = [bal for _, bal in non_zero]
        accounts = [acc for acc, _ in non_zero]
        
        # Use backtracking to find minimum transactions
        min_transactions = []
        self._backtrack(amounts, accounts, 0, [], min_transactions)
        
        return min_transactions
    
    def _backtrack(
        self,
        amounts: list[float],
        accounts: list[str],
        start: int,
        current: list[SettlementTransaction],
        best: list[SettlementTransaction]
    ) -> None:
        """Backtracking helper to find minimum transactions"""
        # Skip zero amounts
        while start < len(amounts) and abs(amounts[start]) < 0.001:
            start += 1
        
        if start == len(amounts):
            # All settled
            if not best or len(current) < len(best):
                best.clear()
                best.extend(current)
            return
        
        # Pruning: if current >= best, no need to continue
        if best and len(current) >= len(best):
            return
        
        # Try settling with each subsequent account with opposite sign
        for i in range(start + 1, len(amounts)):
            if amounts[start] * amounts[i] < 0:  # Opposite signs
                # Determine transaction
                if amounts[start] < 0:
                    # start owes money, i is owed money
                    settle_amount = min(-amounts[start], amounts[i])
                    txn = SettlementTransaction(
                        from_account=accounts[start],
                        to_account=accounts[i],
                        amount=settle_amount
                    )
                else:
                    # i owes money, start is owed money
                    settle_amount = min(amounts[start], -amounts[i])
                    txn = SettlementTransaction(
                        from_account=accounts[i],
                        to_account=accounts[start],
                        amount=settle_amount
                    )
                
                # Apply transaction
                amounts[start] += settle_amount if amounts[start] < 0 else -settle_amount
                amounts[i] += -settle_amount if amounts[i] > 0 else settle_amount
                current.append(txn)
                
                # Recurse
                self._backtrack(amounts, accounts, start, current, best)
                
                # Backtrack
                amounts[start] -= settle_amount if amounts[start] < 0 else -settle_amount
                amounts[i] -= -settle_amount if amounts[i] > 0 else settle_amount
                current.pop()
    
    def settle_greedy(self, balances: dict[str, float]) -> list[SettlementTransaction]:
        """
        Greedy settlement (simpler but may not be optimal).
        
        Match largest creditor with largest debtor.
        """
        transactions = []
        
        # Separate and sort
        debtors = []  # (amount, account) - amount is positive (abs of debt)
        creditors = []  # (amount, account)
        
        for acc, bal in balances.items():
            if bal < -0.001:
                heapq.heappush(debtors, (-(-bal), acc))  # Max heap (negative for max)
            elif bal > 0.001:
                heapq.heappush(creditors, (-bal, acc))  # Max heap
        
        while debtors and creditors:
            debt_amt, debtor = heapq.heappop(debtors)
            credit_amt, creditor = heapq.heappop(creditors)
            
            debt_amt = -debt_amt  # Convert back to positive
            credit_amt = -credit_amt
            
            settle_amount = min(debt_amt, credit_amt)
            
            transactions.append(SettlementTransaction(
                from_account=debtor,
                to_account=creditor,
                amount=settle_amount
            ))
            
            remaining_debt = debt_amt - settle_amount
            remaining_credit = credit_amt - settle_amount
            
            if remaining_debt > 0.001:
                heapq.heappush(debtors, (-remaining_debt, debtor))
            if remaining_credit > 0.001:
                heapq.heappush(creditors, (-remaining_credit, creditor))
        
        return transactions


# =============================================================================
# Part 3: Auditable Settlement
# =============================================================================

@dataclass
class AuditLog:
    """Audit log entry for a transaction"""
    timestamp: int
    transaction_type: str
    from_account: str
    to_account: str
    amount: float
    balance_before: dict
    balance_after: dict
    
    def __str__(self) -> str:
        return f"[{self.timestamp}] {self.transaction_type}: {self.from_account} -> {self.to_account} ${self.amount:.2f}"


class AuditableSettlementSystem:
    """
    Settlement system with full audit trail.
    
    Features:
    - Tracks all original transactions
    - Records settlement transactions
    - Maintains balance history
    - Provides verification
    """
    
    def __init__(self):
        self.balances: dict[str, float] = defaultdict(float)
        self.audit_log: list[AuditLog] = []
        self.timestamp = 0
    
    def process_transaction(self, from_acc: str, to_acc: str, amount: float) -> None:
        """Process a single transaction with audit logging"""
        balance_before = dict(self.balances)
        
        self.balances[from_acc] -= amount
        self.balances[to_acc] += amount
        
        self.timestamp += 1
        self.audit_log.append(AuditLog(
            timestamp=self.timestamp,
            transaction_type="payment",
            from_account=from_acc,
            to_account=to_acc,
            amount=amount,
            balance_before=balance_before,
            balance_after=dict(self.balances)
        ))
    
    def process_transactions(self, transactions: list[dict]) -> None:
        """Process multiple transactions"""
        for txn in transactions:
            self.process_transaction(txn['from'], txn['to'], txn['amount'])
    
    def settle_all_debts(self) -> list[SettlementTransaction]:
        """Settle all debts and log settlements"""
        settler = DebtSettler()
        settlements = settler.settle_greedy(dict(self.balances))
        
        for s in settlements:
            balance_before = dict(self.balances)
            
            # When debtor pays creditor:
            # - Debtor's negative balance increases (less debt)
            # - Creditor's positive balance decreases (less credit owed)
            self.balances[s.from_account] += s.amount  # Debtor pays off debt
            self.balances[s.to_account] -= s.amount    # Creditor receives payment
            
            self.timestamp += 1
            self.audit_log.append(AuditLog(
                timestamp=self.timestamp,
                transaction_type="settlement",
                from_account=s.from_account,
                to_account=s.to_account,
                amount=s.amount,
                balance_before=balance_before,
                balance_after=dict(self.balances)
            ))
        
        return settlements
    
    def verify_settlement(self) -> bool:
        """Verify all balances are zero after settlement"""
        return all(abs(bal) < 0.001 for bal in self.balances.values())
    
    def get_audit_trail(self) -> list[str]:
        """Get human-readable audit trail"""
        return [str(log) for log in self.audit_log]


# =============================================================================
# Convenience Functions
# =============================================================================

def calculate_balances(transactions: list[dict]) -> dict[str, float]:
    """Calculate final balances for all accounts"""
    calculator = BalanceCalculator()
    return calculator.calculate_balances(transactions)


def settle_debts(transactions: list[dict]) -> list[dict]:
    """
    Find minimum transactions to settle all debts.
    
    Returns:
        List of {"from": str, "to": str, "amount": float}
    """
    calculator = BalanceCalculator()
    balances = calculator.get_non_zero_balances(transactions)
    
    settler = DebtSettler()
    settlements = settler.settle_greedy(balances)
    
    return [
        {"from": s.from_account, "to": s.to_account, "amount": s.amount}
        for s in settlements
    ]


# =============================================================================
# Comprehensive Test Cases with Edge Cases
# =============================================================================

def run_comprehensive_tests():
    """Comprehensive test suite with edge cases"""
    print("=" * 70)
    print("ACCOUNT BALANCE SETTLEMENT - COMPREHENSIVE TESTS")
    print("=" * 70)
    
    # Test 1: Basic balance calculation
    print("\n--- Test 1: Basic Balance Calculation ---")
    transaction = [("A", 40), ("D", 20), ("B", -30), ("C", -20), ("E", -10)]
    DebtSettler().find_minimum_transactions(transaction)
    transactions_1 = [
        {"from": "A", "to": "B", "amount": 100},
        {"from": "B", "to": "C", "amount": 50},
        {"from": "C", "to": "A", "amount": 30},
    ]
    
    balances = calculate_balances(transactions_1)
    print("Transactions:")
    for t in transactions_1:
        print(f"  {t['from']} -> {t['to']}: ${t['amount']}")
    print("Balances:")
    for acc, bal in sorted(balances.items()):
        print(f"  {acc}: ${bal:+.2f}")
    
    assert balances['A'] == -70, f"Expected -70, got {balances['A']}"
    assert balances['B'] == 50, f"Expected 50, got {balances['B']}"
    assert balances['C'] == 20, f"Expected 20, got {balances['C']}"
    print("✓ Passed")
    
    # Test 2: Debt settlement
    print("\n--- Test 2: Debt Settlement ---")
    
    settlements = settle_debts(transactions_1)
    print("Settlement transactions:")
    for s in settlements:
        print(f"  {s['from']} pays {s['to']}: ${s['amount']:.2f}")
    
    total_from_a = sum(s['amount'] for s in settlements if s['from'] == 'A')
    assert abs(total_from_a - 70) < 0.01
    print("✓ Passed")
    
    # Test 3: Empty transactions
    print("\n--- Test 3: Empty Transactions ---")
    empty_balances = calculate_balances([])
    assert empty_balances == {}
    empty_settlements = settle_debts([])
    assert empty_settlements == []
    print("✓ Passed (empty handled)")
    
    # Test 4: Single transaction
    print("\n--- Test 4: Single Transaction ---")
    single = [{"from": "A", "to": "B", "amount": 100}]
    single_balances = calculate_balances(single)
    assert single_balances['A'] == -100
    assert single_balances['B'] == 100
    single_settlements = settle_debts(single)
    assert len(single_settlements) == 1
    print("✓ Passed")
    
    # Test 5: Self-transfer (edge case)
    print("\n--- Test 5: Self-Transfer ---")
    self_transfer = [{"from": "A", "to": "A", "amount": 100}]
    self_balances = calculate_balances(self_transfer)
    assert self_balances['A'] == 0
    print("✓ Passed (self-transfer results in zero)")
    
    # Test 6: Already balanced
    print("\n--- Test 6: Already Balanced ---")
    balanced = [
        {"from": "A", "to": "B", "amount": 50},
        {"from": "B", "to": "A", "amount": 50},
    ]
    balanced_settlements = settle_debts(balanced)
    assert len(balanced_settlements) == 0
    print("✓ Passed")
    
    # Test 7: Large number of parties
    print("\n--- Test 7: Many Parties ---")
    many_parties = [
        {"from": f"P{i}", "to": f"P{(i+1) % 10}", "amount": 10}
        for i in range(10)
    ]
    many_balances = calculate_balances(many_parties)
    # Circular transfers should balance out
    for acc, bal in many_balances.items():
        assert bal == 0, f"{acc} should be 0, got {bal}"
    print("✓ Passed (circular debts cancel)")
    
    # Test 8: Zero amount transaction
    print("\n--- Test 8: Zero Amount ---")
    zero_txn = [{"from": "A", "to": "B", "amount": 0}]
    zero_balances = calculate_balances(zero_txn)
    assert zero_balances.get('A', 0) == 0
    assert zero_balances.get('B', 0) == 0
    print("✓ Passed")
    
    # Test 9: Floating point amounts
    print("\n--- Test 9: Floating Point Amounts ---")
    float_txns = [
        {"from": "A", "to": "B", "amount": 33.33},
        {"from": "B", "to": "C", "amount": 33.33},
        {"from": "C", "to": "A", "amount": 33.33},
    ]
    float_balances = calculate_balances(float_txns)
    for acc, bal in float_balances.items():
        assert abs(bal) < 0.01, f"{acc} should be ~0, got {bal}"
    print("✓ Passed")
    
    # Test 10: Large amounts
    print("\n--- Test 10: Large Amounts ---")
    large_txns = [
        {"from": "A", "to": "B", "amount": 1000000000},
        {"from": "B", "to": "C", "amount": 500000000},
    ]
    large_balances = calculate_balances(large_txns)
    assert large_balances['A'] == -1000000000
    assert large_balances['B'] == 500000000
    assert large_balances['C'] == 500000000
    print("✓ Passed")
    
    # Test 11: Auditable system
    print("\n--- Test 11: Auditable Settlement System ---")
    
    system = AuditableSettlementSystem()
    system.process_transactions(transactions_1)
    
    settlements_11 = system.settle_all_debts()
    
    assert system.verify_settlement(), "Settlement verification failed"
    print(f"Settlements: {len(settlements_11)}")
    print("✓ Settlement verified")
    
    # Test 12: Audit trail completeness
    print("\n--- Test 12: Audit Trail ---")
    assert len(system.audit_log) > 0
    for log in system.audit_log:
        assert log.transaction_type in ["payment", "settlement"]
        assert log.balance_before is not None
        assert log.balance_after is not None
    print(f"Audit entries: {len(system.audit_log)}")
    print("✓ Passed")
    
    # Test 13: Complex multi-party
    print("\n--- Test 13: Complex Multi-Party ---")
    complex_txns = [
        {"from": "A", "to": "B", "amount": 10},
        {"from": "B", "to": "C", "amount": 5},
        {"from": "C", "to": "D", "amount": 10},
        {"from": "D", "to": "A", "amount": 5},
        {"from": "A", "to": "C", "amount": 15},
    ]
    complex_settlements = settle_debts(complex_txns)
    print(f"Complex scenario: {len(complex_settlements)} settlements")
    print("✓ Passed")
    
    # Test 14: Verify settlement correctness
    print("\n--- Test 14: Verify Settlement Correctness ---")
    test_txns = [
        {"from": "X", "to": "Y", "amount": 100},
        {"from": "Y", "to": "Z", "amount": 50},
    ]
    test_balances = calculate_balances(test_txns)
    test_settlements = settle_debts(test_txns)
    
    # Apply settlements to verify they zero out
    final_balances = dict(test_balances)
    for s in test_settlements:
        final_balances[s['from']] += s['amount']
        final_balances[s['to']] -= s['amount']
    
    for acc, bal in final_balances.items():
        assert abs(bal) < 0.01, f"{acc} should be 0 after settlement, got {bal}"
    print("✓ Settlement correctly zeroes all balances")
    
    # Test 15: One debtor, many creditors
    print("\n--- Test 15: One Debtor, Many Creditors ---")
    one_debtor = [
        {"from": "A", "to": "B", "amount": 100},
        {"from": "A", "to": "C", "amount": 100},
        {"from": "A", "to": "D", "amount": 100},
    ]
    one_debtor_balances = calculate_balances(one_debtor)
    assert one_debtor_balances['A'] == -300
    one_debtor_settlements = settle_debts(one_debtor)
    total_settled = sum(s['amount'] for s in one_debtor_settlements if s['from'] == 'A')
    assert abs(total_settled - 300) < 0.01
    print("✓ Passed")
    
    # Test 16: Many debtors, one creditor
    print("\n--- Test 16: Many Debtors, One Creditor ---")
    many_debtors = [
        {"from": "A", "to": "X", "amount": 50},
        {"from": "B", "to": "X", "amount": 50},
        {"from": "C", "to": "X", "amount": 50},
    ]
    many_debtors_balances = calculate_balances(many_debtors)
    assert many_debtors_balances['X'] == 150
    many_debtors_settlements = settle_debts(many_debtors)
    total_to_x = sum(s['amount'] for s in many_debtors_settlements if s['to'] == 'X')
    assert abs(total_to_x - 150) < 0.01
    print("✓ Passed")
    
    # Test 17: Negative amount (edge case - invalid but should handle)
    print("\n--- Test 17: Edge Case - Negative Amount ---")
    # Negative amounts could represent refunds
    negative_txn = [{"from": "A", "to": "B", "amount": -50}]
    neg_balances = calculate_balances(negative_txn)
    # A: -(-50) = +50, B: +(-50) = -50
    assert neg_balances['A'] == 50
    assert neg_balances['B'] == -50
    print("✓ Handled (negative = reverse direction)")
    
    print("\n" + "=" * 70)
    print("All comprehensive tests passed! ✓")
    print("=" * 70)


if __name__ == "__main__":
    run_comprehensive_tests()

