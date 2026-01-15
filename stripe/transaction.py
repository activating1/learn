"""
4) Transaction Fraud Detector (4-Part Phone Screen Task)

📌 Stripe phone screen (multi-part practical).

Problem

You are processing a CSV file of transactions with 6 columns:

userId,country,amount,paymentMethod,timeRange,deviceId

Part 1 — Integrity Check

Mark transaction as INVALID if any field missing.

Part 2 — High Risk Rules

Flag as SUSPICIOUS if:

amount outside [minAmount, maxAmount]

payment method is blocked

Part 3 — Behavioral Matching

Each user has historical baseline:

allowedCountries

typicalTimeRanges

averageAmountRange

If transaction matches fewer than 50% of baseline attributes → suspicious.

Part 4 — Error Codes

Instead of SUSPICIOUS, print specific codes:

MISSING_FIELD

AMOUNT_OUT_OF_RANGE

BLOCKED_METHOD

BEHAVIOR_MISMATCH

Output top 2 codes by priority, else OK.

Example Input
transaction = "u1,US,900,CREDIT,EVENING,dev5"
baseline = {"countries":["US","CA"], "timeRanges":["EVENING"], "amountRange":[100,500]}
blockedMethods = ["BITCOIN"]
amountRangeAllowed = [50,800]

Output
AMOUNT_OUT_OF_RANGE


✅ Follow-ups:

Multiple transactions streaming (window aggregation)

Output formatted table aligned columns
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Set, Tuple, Optional


# ----------------------------------------------------------
# Domain Model
# ----------------------------------------------------------

@dataclass
class Transaction:
    user_id: str
    country: str
    amount: int
    payment_method: str
    time_range: str
    device_id: str


class TransactionParser:
    """
    Responsible only for parsing (Single Responsibility Principle)
    """
    REQUIRED_FIELDS = 6

    def parse(self, raw: str) -> Optional[Transaction]:
        parts = raw.split(",")

        if len(parts) != self.REQUIRED_FIELDS:
            return None

        if any(p.strip() == "" for p in parts):
            return None

        try:
            return Transaction(
                user_id=parts[0],
                country=parts[1],
                amount=int(parts[2]),
                payment_method=parts[3],
                time_range=parts[4],
                device_id=parts[5]
            )
        except ValueError:
            return None


# ----------------------------------------------------------
# Rule Abstraction (Strategy Pattern)
# ----------------------------------------------------------

class FraudRule(ABC):
    """
    Strategy interface for Fraud Rules
    """

    @property
    @abstractmethod
    def code(self) -> str:
        pass

    @abstractmethod
    def evaluate(self, tx: Optional[Transaction], baseline: Dict) -> bool:
        """
        Returns True if fraud rule triggers.
        """
        pass


# ----------------------------------------------------------
# Concrete Rules
# ----------------------------------------------------------

class MissingFieldRule(FraudRule):
    @property
    def code(self) -> str:
        return "MISSING_FIELD"

    def evaluate(self, tx: Optional[Transaction], baseline: Dict) -> bool:
        return tx is None


class AmountOutOfRangeRule(FraudRule):
    def __init__(self, allowed_amount_range: Tuple[int, int]):
        self.low, self.high = allowed_amount_range

    @property
    def code(self) -> str:
        return "AMOUNT_OUT_OF_RANGE"

    def evaluate(self, tx: Optional[Transaction], baseline: Dict) -> bool:
        if tx is None:
            return False
        return tx.amount < self.low or tx.amount > self.high


class BlockedMethodRule(FraudRule):
    def __init__(self, blocked_methods: Set[str]):
        self.blocked_methods = blocked_methods

    @property
    def code(self) -> str:
        return "BLOCKED_METHOD"

    def evaluate(self, tx: Optional[Transaction], baseline: Dict) -> bool:
        if tx is None:
            return False
        return tx.payment_method in self.blocked_methods


class BehaviorMismatchRule(FraudRule):
    """
    Baseline has:
      - countries
      - timeRanges
      - amountRange
    """
    @property
    def code(self) -> str:
        return "BEHAVIOR_MISMATCH"

    def evaluate(self, tx: Optional[Transaction], baseline: Dict) -> bool:
        if tx is None:
            return False

        # Follow-up: if baseline missing → don't mismatch
        if not baseline:
            return False

        match_count = 0
        total = 3

        if tx.country in baseline.get("countries", []):
            match_count += 1
        if tx.time_range in baseline.get("timeRanges", []):
            match_count += 1

        if "amountRange" in baseline:
            low, high = baseline["amountRange"]
            if low <= tx.amount <= high:
                match_count += 1

        return (match_count / total) < 0.5


# ----------------------------------------------------------
# Factory Pattern (Rule construction)
# ----------------------------------------------------------

class RuleFactory:
    """
    Builds fraud rules from configuration
    """

    @staticmethod
    def build_rules(blocked_methods: Set[str], allowed_amount_range: Tuple[int, int]) -> List[FraudRule]:
        return [
            MissingFieldRule(),
            AmountOutOfRangeRule(allowed_amount_range),
            BlockedMethodRule(blocked_methods),
            BehaviorMismatchRule()
        ]


# ----------------------------------------------------------
# Fraud Engine (Chain of Responsibility)
# ----------------------------------------------------------

class FraudEngine:
    """
    Evaluates all rules in priority order and returns top 2 codes.
    """
    def __init__(self, rules: List[FraudRule]):
        self.rules = rules

    def check(self, tx: Optional[Transaction], baseline: Dict) -> str:
        triggered = []

        for rule in self.rules:
            if rule.evaluate(tx, baseline):
                triggered.append(rule.code)

            # Stripe requirement: missing field should return immediately
            if "MISSING_FIELD" in triggered:
                return "MISSING_FIELD"

        if not triggered:
            return "OK"

        return ",".join(triggered[:2])


# ----------------------------------------------------------
# Facade / Service Layer
# ----------------------------------------------------------

class FraudDetectionService:
    """
    High-level wrapper: parse input -> run rules -> output result
    """
    def __init__(self, blocked_methods: Set[str], allowed_amount_range: Tuple[int, int]):
        self.parser = TransactionParser()
        rules = RuleFactory.build_rules(blocked_methods, allowed_amount_range)
        self.engine = FraudEngine(rules)

    def evaluate(self, raw_tx: str, baseline: Dict) -> str:
        tx = self.parser.parse(raw_tx)
        return self.engine.check(tx, baseline)
