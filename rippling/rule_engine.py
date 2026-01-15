"""
═══════════════════════════════════════════════════════════════════════════════
PROBLEM: Rule Engine for Expense Validation (Rippling Interview Question)
═══════════════════════════════════════════════════════════════════════════════

We have a list of expenses and rules. The aim is to validate rules for each expense.

EXPENSE STRUCTURE:
{
    "expense_id": "1",
    "item_id": "Item1",
    "expense_type": "Food",           # Food, Entertainment, Travel, etc.
    "amount_in_usd": 250,
    "seller_type": "restaurant",      # restaurant, club, taxi, etc.
    "seller_name": "ABC Restaurant"
}

EXAMPLE RULES:
- Rule 1: Total expense should not be > 175
- Rule 2: Seller type "restaurant" should not have expense more than 45
- Rule 3: Entertainment expense type should not be charged (blocked)

FOLLOW-UPS:
- Aggregation rules: Total expense on a trip should not exceed X
- Category limits: Total food expense on a trip should not exceed X

DESIGN PATTERNS USED:
1. Strategy Pattern - Each rule type is a strategy implementing a common interface
2. Factory Pattern - Create rules from configuration
3. Open/Closed Principle - Easy to add new rule types without modifying existing code

═══════════════════════════════════════════════════════════════════════════════
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


# ═══════════════════════════════════════════════════════════════════
# DATA MODELS
# ═══════════════════════════════════════════════════════════════════

@dataclass
class Expense:
    """Represents a single expense item."""
    expense_id: str
    item_id: str
    expense_type: str       # Food, Entertainment, Travel, etc.
    amount_in_usd: float
    seller_type: str        # restaurant, club, taxi, etc.
    seller_name: str
    trip_id: Optional[str] = None  # For follow-up: trip-based aggregation


@dataclass
class RuleViolation:
    """Represents a rule violation with details."""
    rule_name: str
    message: str
    violating_expenses: list[str] = field(default_factory=list)  # expense IDs


# ═══════════════════════════════════════════════════════════════════
# RULE INTERFACE (Strategy Pattern)
# ═══════════════════════════════════════════════════════════════════

class Rule(ABC):
    """
    Abstract base class for all rules.
    Each rule implements the Strategy pattern.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable rule name."""
        pass

    @abstractmethod
    def evaluate(self, expenses: list[Expense]) -> Optional[RuleViolation]:
        """
        Evaluate the rule against a list of expenses.
        Returns None if rule passes, RuleViolation if it fails.
        """
        pass


# ═══════════════════════════════════════════════════════════════════
# CONCRETE RULE IMPLEMENTATIONS
# ═══════════════════════════════════════════════════════════════════

class TotalExpenseLimitRule(Rule):
    """Rule: Total expense should not exceed a limit."""

    def __init__(self, limit: float):
        self.limit = limit

    @property
    def name(self) -> str:
        return f"TotalExpenseLimit({self.limit})"

    def evaluate(self, expenses: list[Expense]) -> Optional[RuleViolation]:
        total = sum(e.amount_in_usd for e in expenses)
        if total > self.limit:
            return RuleViolation(
                rule_name=self.name,
                message=f"Total expense ${total:.2f} exceeds limit ${self.limit:.2f}",
                violating_expenses=[e.expense_id for e in expenses]
            )
        return None


class SellerTypeLimitRule(Rule):
    """Rule: Expenses from a specific seller type should not exceed a limit."""

    def __init__(self, seller_type: str, limit: float):
        self.seller_type = seller_type.lower()
        self.limit = limit

    @property
    def name(self) -> str:
        return f"SellerTypeLimit({self.seller_type}, {self.limit})"

    def evaluate(self, expenses: list[Expense]) -> Optional[RuleViolation]:
        matching = [e for e in expenses if e.seller_type.lower() == self.seller_type]
        total = sum(e.amount_in_usd for e in matching)

        if total > self.limit:
            return RuleViolation(
                rule_name=self.name,
                message=f"Expense for seller type '{self.seller_type}' is ${total:.2f}, exceeds limit ${self.limit:.2f}",
                violating_expenses=[e.expense_id for e in matching]
            )
        return None


class BlockedExpenseTypeRule(Rule):
    """Rule: A specific expense type is not allowed (blocked)."""

    def __init__(self, blocked_type: str):
        self.blocked_type = blocked_type.lower()

    @property
    def name(self) -> str:
        return f"BlockedExpenseType({self.blocked_type})"

    def evaluate(self, expenses: list[Expense]) -> Optional[RuleViolation]:
        violations = [e for e in expenses if e.expense_type.lower() == self.blocked_type]

        if violations:
            return RuleViolation(
                rule_name=self.name,
                message=f"Expense type '{self.blocked_type}' is not allowed",
                violating_expenses=[e.expense_id for e in violations]
            )
        return None


class ExpenseTypeLimitRule(Rule):
    """Rule: Expenses of a specific type should not exceed a limit."""

    def __init__(self, expense_type: str, limit: float):
        self.expense_type = expense_type.lower()
        self.limit = limit

    @property
    def name(self) -> str:
        return f"ExpenseTypeLimit({self.expense_type}, {self.limit})"

    def evaluate(self, expenses: list[Expense]) -> Optional[RuleViolation]:
        matching = [e for e in expenses if e.expense_type.lower() == self.expense_type]
        total = sum(e.amount_in_usd for e in matching)

        if total > self.limit:
            return RuleViolation(
                rule_name=self.name,
                message=f"Expense type '{self.expense_type}' total is ${total:.2f}, exceeds limit ${self.limit:.2f}",
                violating_expenses=[e.expense_id for e in matching]
            )
        return None


class SingleExpenseLimitRule(Rule):
    """Rule: No single expense should exceed a limit."""

    def __init__(self, limit: float):
        self.limit = limit

    @property
    def name(self) -> str:
        return f"SingleExpenseLimit({self.limit})"

    def evaluate(self, expenses: list[Expense]) -> Optional[RuleViolation]:
        violations = [e for e in expenses if e.amount_in_usd > self.limit]

        if violations:
            return RuleViolation(
                rule_name=self.name,
                message=f"Found {len(violations)} expense(s) exceeding ${self.limit:.2f}",
                violating_expenses=[e.expense_id for e in violations]
            )
        return None


# ═══════════════════════════════════════════════════════════════════
# FOLLOW-UP: TRIP-BASED AGGREGATION RULES
# ═══════════════════════════════════════════════════════════════════

class TripTotalLimitRule(Rule):
    """Rule: Total expense per trip should not exceed a limit."""

    def __init__(self, limit: float):
        self.limit = limit

    @property
    def name(self) -> str:
        return f"TripTotalLimit({self.limit})"

    def evaluate(self, expenses: list[Expense]) -> Optional[RuleViolation]:
        # Group by trip_id
        trips: dict[str, list[Expense]] = {}
        for e in expenses:
            trip_id = e.trip_id or "default"
            if trip_id not in trips:
                trips[trip_id] = []
            trips[trip_id].append(e)

        # Check each trip
        violating = []
        for trip_id, trip_expenses in trips.items():
            total = sum(e.amount_in_usd for e in trip_expenses)
            if total > self.limit:
                violating.extend(trip_expenses)

        if violating:
            return RuleViolation(
                rule_name=self.name,
                message=f"Trip expense limit of ${self.limit:.2f} exceeded",
                violating_expenses=[e.expense_id for e in violating]
            )
        return None


# ═══════════════════════════════════════════════════════════════════
# RULE ENGINE
# ═══════════════════════════════════════════════════════════════════

class RuleEngine:
    """
    Engine to evaluate multiple rules against expenses.
    Uses Strategy pattern - rules are interchangeable strategies.
    """

    def __init__(self):
        self.rules: list[Rule] = []

    def add_rule(self, rule: Rule) -> "RuleEngine":
        """Add a rule to the engine. Returns self for chaining."""
        self.rules.append(rule)
        return self

    def evaluate(self, expenses: list[Expense]) -> list[RuleViolation]:
        """
        Evaluate all rules against the expenses.
        Returns a list of violations (empty if all rules pass).
        """
        violations = []
        for rule in self.rules:
            result = rule.evaluate(expenses)
            if result:
                violations.append(result)
        return violations

    def evaluate_with_summary(self, expenses: list[Expense]) -> dict:
        """Evaluate and return a summary with pass/fail status."""
        violations = self.evaluate(expenses)
        return {
            "passed": len(violations) == 0,
            "total_rules": len(self.rules),
            "passed_rules": len(self.rules) - len(violations),
            "failed_rules": len(violations),
            "violations": violations
        }


# ═══════════════════════════════════════════════════════════════════
# TEST SUITE
# ═══════════════════════════════════════════════════════════════════

def run_tests():
    print("=" * 70)
    print("TEST SUITE: Rule Engine for Expense Validation")
    print("=" * 70)

    # ──────────────────────────────────────────────────────────────────
    # Test 1: Basic example from the problem
    # ──────────────────────────────────────────────────────────────────
    print("\n" + "─" * 70)
    print("Test 1: Basic Example from Problem")
    print("─" * 70)

    expenses = [
        Expense("1", "Item1", "Food", 100, "restaurant", "ABC Restaurant"),
        Expense("2", "Item2", "Entertainment", 80, "club", "XYZ Club"),
        Expense("3", "Item3", "Travel", 50, "taxi", "Uber"),
    ]
    print("Expenses:")
    for e in expenses:
        print(f"  {e.expense_id}: {e.expense_type} @ {e.seller_type} = ${e.amount_in_usd}")

    engine = RuleEngine()
    engine.add_rule(TotalExpenseLimitRule(175))           # Total <= 175
    engine.add_rule(SellerTypeLimitRule("restaurant", 45)) # Restaurant <= 45
    engine.add_rule(BlockedExpenseTypeRule("Entertainment")) # No Entertainment

    print("\nRules:")
    for rule in engine.rules:
        print(f"  - {rule.name}")

    result = engine.evaluate_with_summary(expenses)
    print(f"\nResult: {'FAILED' if not result['passed'] else 'PASSED'}")
    print(f"  Passed: {result['passed_rules']}/{result['total_rules']}")

    print("\nViolations:")
    for v in result['violations']:
        print(f"  ✗ {v.rule_name}: {v.message}")

    # Expected: 3 violations (total > 175, restaurant > 45, entertainment blocked)
    assert len(result['violations']) == 3, f"Expected 3 violations, got {len(result['violations'])}"
    print("\n✓ Test 1 passed")

    # ──────────────────────────────────────────────────────────────────
    # Test 2: All rules pass
    # ──────────────────────────────────────────────────────────────────
    print("\n" + "─" * 70)
    print("Test 2: All Rules Pass")
    print("─" * 70)

    expenses = [
        Expense("1", "Item1", "Food", 30, "restaurant", "Small Cafe"),
        Expense("2", "Item2", "Travel", 40, "taxi", "Uber"),
    ]

    engine = RuleEngine()
    engine.add_rule(TotalExpenseLimitRule(175))
    engine.add_rule(SellerTypeLimitRule("restaurant", 45))
    engine.add_rule(BlockedExpenseTypeRule("Entertainment"))

    result = engine.evaluate_with_summary(expenses)
    assert result['passed'], "Expected all rules to pass"
    print(f"Total: ${sum(e.amount_in_usd for e in expenses)} (limit: 175) ✓")
    print(f"Restaurant: $30 (limit: 45) ✓")
    print(f"Entertainment: None ✓")
    print("\n✓ Test 2 passed")

    # ──────────────────────────────────────────────────────────────────
    # Test 3: Single expense limit
    # ──────────────────────────────────────────────────────────────────
    print("\n" + "─" * 70)
    print("Test 3: Single Expense Limit Rule")
    print("─" * 70)

    expenses = [
        Expense("1", "Item1", "Food", 50, "restaurant", "Cafe"),
        Expense("2", "Item2", "Travel", 200, "airline", "Delta"),  # Exceeds!
        Expense("3", "Item3", "Travel", 30, "taxi", "Uber"),
    ]

    engine = RuleEngine()
    engine.add_rule(SingleExpenseLimitRule(100))  # No single expense > 100

    violations = engine.evaluate(expenses)
    assert len(violations) == 1
    assert "2" in violations[0].violating_expenses
    print(f"Found violation: Expense #2 (${200}) exceeds single limit of $100")
    print("\n✓ Test 3 passed")

    # ──────────────────────────────────────────────────────────────────
    # Test 4: Expense type limit (Follow-up)
    # ──────────────────────────────────────────────────────────────────
    print("\n" + "─" * 70)
    print("Test 4: Expense Type Limit (Follow-up)")
    print("─" * 70)

    expenses = [
        Expense("1", "Item1", "Food", 30, "restaurant", "Cafe A"),
        Expense("2", "Item2", "Food", 40, "restaurant", "Cafe B"),
        Expense("3", "Item3", "Food", 35, "grocery", "Walmart"),  # Total food = 105
        Expense("4", "Item4", "Travel", 50, "taxi", "Uber"),
    ]

    engine = RuleEngine()
    engine.add_rule(ExpenseTypeLimitRule("Food", 100))  # Food limit = 100

    violations = engine.evaluate(expenses)
    assert len(violations) == 1
    print(f"Total Food expense: ${30+40+35} (limit: $100)")
    print(f"Violation: {violations[0].message}")
    print("\n✓ Test 4 passed")

    # ──────────────────────────────────────────────────────────────────
    # Test 5: Trip-based aggregation (Follow-up)
    # ──────────────────────────────────────────────────────────────────
    print("\n" + "─" * 70)
    print("Test 5: Trip-Based Aggregation (Follow-up)")
    print("─" * 70)

    expenses = [
        # Trip 1: Total = 180 (exceeds 150)
        Expense("1", "Item1", "Food", 80, "restaurant", "Cafe", trip_id="trip1"),
        Expense("2", "Item2", "Travel", 100, "taxi", "Uber", trip_id="trip1"),
        # Trip 2: Total = 90 (OK)
        Expense("3", "Item3", "Food", 40, "restaurant", "Cafe", trip_id="trip2"),
        Expense("4", "Item4", "Travel", 50, "taxi", "Uber", trip_id="trip2"),
    ]

    engine = RuleEngine()
    engine.add_rule(TripTotalLimitRule(150))  # Each trip <= 150

    violations = engine.evaluate(expenses)
    assert len(violations) == 1
    print(f"Trip 1 total: $180 (limit: $150) ✗")
    print(f"Trip 2 total: $90 (limit: $150) ✓")
    print(f"Violating expenses: {violations[0].violating_expenses}")
    print("\n✓ Test 5 passed")

    # ──────────────────────────────────────────────────────────────────
    # Test 6: Multiple rules, multiple violations
    # ──────────────────────────────────────────────────────────────────
    print("\n" + "─" * 70)
    print("Test 6: Complex Scenario - Multiple Rules")
    print("─" * 70)

    expenses = [
        Expense("1", "Item1", "Food", 60, "restaurant", "Fancy Restaurant"),
        Expense("2", "Item2", "Entertainment", 50, "club", "Night Club"),
        Expense("3", "Item3", "Travel", 80, "taxi", "Uber"),
        Expense("4", "Item4", "Food", 30, "grocery", "Walmart"),
    ]

    engine = RuleEngine()
    engine.add_rule(TotalExpenseLimitRule(200))           # Total = 220, FAIL
    engine.add_rule(SellerTypeLimitRule("restaurant", 50)) # Restaurant = 60, FAIL
    engine.add_rule(BlockedExpenseTypeRule("Entertainment")) # Has entertainment, FAIL
    engine.add_rule(SingleExpenseLimitRule(100))          # All < 100, PASS
    engine.add_rule(ExpenseTypeLimitRule("Food", 100))    # Food = 90, PASS

    result = engine.evaluate_with_summary(expenses)
    print(f"Total expense: ${sum(e.amount_in_usd for e in expenses)}")
    print(f"\nResult: {result['passed_rules']}/{result['total_rules']} rules passed")
    print("\nViolations:")
    for v in result['violations']:
        print(f"  ✗ {v.message}")

    assert len(result['violations']) == 3
    print("\n✓ Test 6 passed")

    # ──────────────────────────────────────────────────────────────────
    # Test 7: Empty expenses
    # ──────────────────────────────────────────────────────────────────
    print("\n" + "─" * 70)
    print("Test 7: Edge Case - Empty Expenses")
    print("─" * 70)

    engine = RuleEngine()
    engine.add_rule(TotalExpenseLimitRule(100))
    engine.add_rule(BlockedExpenseTypeRule("Entertainment"))

    result = engine.evaluate_with_summary([])
    assert result['passed']
    print("No expenses → All rules pass ✓")
    print("\n✓ Test 7 passed")

    print("\n" + "=" * 70)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 70)


def demo():
    """Interactive demo showing the rule engine in action."""
    print("\n" + "═" * 70)
    print("DEMO: Expense Rule Engine")
    print("═" * 70)

    # Sample expenses
    expenses = [
        Expense("EXP001", "Lunch", "Food", 45, "restaurant", "Italian Bistro"),
        Expense("EXP002", "Team Dinner", "Food", 120, "restaurant", "Steakhouse"),
        Expense("EXP003", "Concert", "Entertainment", 75, "venue", "Madison Square"),
        Expense("EXP004", "Airport Taxi", "Travel", 50, "taxi", "Yellow Cab"),
        Expense("EXP005", "Hotel", "Lodging", 200, "hotel", "Marriott"),
    ]

    print("\n📋 EXPENSES:")
    print("-" * 70)
    total = 0
    for e in expenses:
        print(f"  [{e.expense_id}] {e.expense_type:15} | {e.seller_type:12} | ${e.amount_in_usd:>7.2f} | {e.seller_name}")
        total += e.amount_in_usd
    print("-" * 70)
    print(f"  {'TOTAL':15} | {'':<12} | ${total:>7.2f}")

    # Configure rules
    engine = RuleEngine()
    engine.add_rule(TotalExpenseLimitRule(400))
    engine.add_rule(SellerTypeLimitRule("restaurant", 100))
    engine.add_rule(BlockedExpenseTypeRule("Entertainment"))
    engine.add_rule(SingleExpenseLimitRule(150))
    engine.add_rule(ExpenseTypeLimitRule("Food", 150))

    print("\n📜 RULES:")
    for rule in engine.rules:
        print(f"  • {rule.name}")

    # Evaluate
    result = engine.evaluate_with_summary(expenses)

    print("\n📊 EVALUATION RESULT:")
    print("-" * 70)
    status = "✅ APPROVED" if result['passed'] else "❌ REJECTED"
    print(f"  Status: {status}")
    print(f"  Rules Passed: {result['passed_rules']}/{result['total_rules']}")

    if result['violations']:
        print("\n  ⚠️  VIOLATIONS:")
        for v in result['violations']:
            print(f"      • {v.rule_name}")
            print(f"        {v.message}")
            print(f"        Affected: {', '.join(v.violating_expenses)}")


if __name__ == "__main__":
    run_tests()
    demo()
