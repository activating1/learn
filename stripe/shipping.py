"""
5) Shipping Cost Calculator (Tiered Pricing)

📌 Stripe Intern VO (Level-based)

Level 1 — Fixed Unit Price

Each order:

{"country":"US","product":"mouse","qty":2}


Fee table:

{"US":{"mouse":550,"laptop":1000},"CA":{"mouse":600,"laptop":1100}}


Compute:
sum(qty * unitPrice) across all orders.

Sample

Orders:

[
 {"country":"US","product":"mouse","qty":2},
 {"country":"CA","product":"laptop","qty":1}
]


Output:

2*550 + 1*1100 = 2200

Level 2 — Incremental Tier Pricing

Tier table example for "mouse":

[
 {"min":1,"max":10,"unit":1.0},
 {"min":11,"max":20,"unit":0.8},
 {"min":21,"max":null,"unit":0.5}
]


Order qty = 15
Cost:

first 10 → 10*1.0

next 5 → 5*0.8
Total = 14.0

Level 3 — Fixed + Incremental Modes

Each tier has type:

"incremental" as above

"fixed" means within bracket, total is fixed

Example:

{"min":1,"max":5,"type":"fixed","price":100}


If qty=3 → total=100
If qty=5 → total=100
If qty=7 → first 5 fixed=100 + remaining incremental tier.

✅ Follow-ups:

Multi-currency conversion

Negative cases: missing tier

Testcase:
fee_table = {
    "US": {
        "mouse": [
            {"min": 1, "max": 10, "type": "incremental", "unit": 1.0},
            {"min": 11, "max": 20, "type": "incremental", "unit": 0.8},
            {"min": 21, "max": None, "type": "incremental", "unit": 0.5}
        ],
        "laptop": [
            {"min": 1, "max": 1, "type": "fixed", "price": 20.0},
            {"min": 2, "max": None, "type": "incremental", "unit": 15.0}
        ]
    },
    "CA": {
        "mouse": [
            {"min": 1, "max": 5, "type": "fixed", "price": 6.0},
            {"min": 6, "max": None, "type": "incremental", "unit": 1.5}
        ]
    }
}

"""




from abc import ABC, abstractmethod
from typing import Dict, List


class TierStrategy(ABC):
    @abstractmethod
    def compute(self, tier: dict, units: int) -> float:
        pass


class IncrementalTierStrategy(TierStrategy):
    def compute(self, tier: dict, units: int) -> float:
        return units * tier["unit"]


class FixedTierStrategy(TierStrategy):
    def compute(self, tier: dict, units: int) -> float:
        return tier["price"]  # independent of units inside tier


class TierStrategyFactory:
    STRATEGIES = {
        "incremental": IncrementalTierStrategy(),
        "fixed": FixedTierStrategy()
    }

    @staticmethod
    def get(strategy_type: str) -> TierStrategy:
        if strategy_type not in TierStrategyFactory.STRATEGIES:
            raise ValueError(f"Unknown tier type {strategy_type}")
        return TierStrategyFactory.STRATEGIES[strategy_type]


class TieredShippingCalculator:
    def __init__(self, fee_table: dict):
        self.fee_table = fee_table

    def compute_product_cost(self, tiers: List[dict], qty: int) -> float:
        remaining = qty
        total = 0.0

        for tier in tiers:
            if remaining <= 0:
                break

            mn, mx = tier["min"], tier["max"]
            upper = mx if mx is not None else qty
            tier_units = max(0, min(remaining, upper - mn + 1))

            if tier_units <= 0:
                continue

            strategy = TierStrategyFactory.get(tier["type"])
            total += strategy.compute(tier, tier_units)
            remaining -= tier_units

        return total

    def compute(self, orders: List[dict]) -> float:
        total = 0.0

        for o in orders:
            country = o["country"]
            product = o["product"]
            qty = o["qty"]

            if qty <= 0:
                continue

            if country not in self.fee_table or product not in self.fee_table[country]:
                raise KeyError(f"Missing fee config for {country}:{product}")

            tiers = self.fee_table[country][product]
            total += self.compute_product_cost(tiers, qty)

        return total
