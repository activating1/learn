"""
Stripe Interview: Shipping Fee Calculator

Source: https://programhelp.net/en/vo/stripe-vo-round-1-review/
        https://programhelp.net/en/vo/stripe-vo-preparation-reflection-amp-real-world-questions/

Problem:
Given an order with items (each having country, product_type, quantity) and a 
price table (nested map: country -> product -> unit_cost), calculate total shipping fee.

The interviewer says:
"Imagine you have an order. Each item in the order has a country, a product type, 
and a quantity. We also give you a price table - it's a nested map: country to 
product to unit shipping cost. Write a function to calculate total shipping fee."

Follow-ups:
- Handle missing prices (fallback to default)
- Handle discounts for bulk orders
- Handle multiple shipping zones

Time: 30-40 minutes
Focus: Nested data structures, clean lookups, extensibility

=============================================================================
TEST CASES
=============================================================================

Test 1: Simple single item lookup
    Order: [{"country": "US", "product": "book", "quantity": 2}]
    Prices: {"US": {"book": 5.00}}
    Output: 2 × 5.00 = $10.00

Test 2: Multiple items, same country
    Order: [
        {"country": "US", "product": "book", "quantity": 2},
        {"country": "US", "product": "electronics", "quantity": 1}
    ]
    Prices: {"US": {"book": 5.00, "electronics": 15.00}}
    Output: 2×5 + 1×15 = $25.00

Test 3: Multiple countries
    Order: [
        {"country": "US", "product": "book", "quantity": 1},
        {"country": "EU", "product": "book", "quantity": 1}
    ]
    Prices: {"US": {"book": 5.00}, "EU": {"book": 7.00}}
    Output: 5 + 7 = $12.00

Test 4: Missing country (fallback to default)
    Order: [{"country": "JP", "product": "book", "quantity": 1}]
    Prices: {"US": {"book": 5.00}, "DEFAULT": {"book": 10.00}}
    Output: $10.00 (uses DEFAULT)

Test 5: Missing product (fallback to default)
    Order: [{"country": "US", "product": "furniture", "quantity": 1}]
    Prices: {"US": {"book": 5.00, "DEFAULT": 20.00}}
    Output: $20.00 (uses DEFAULT product price)

Test 6: Bulk discount
    Order: [{"country": "US", "product": "book", "quantity": 100}]
    Prices: {"US": {"book": 5.00}}
    Discount: 10% for quantity > 50
    Output: 100 × 5.00 × 0.90 = $450.00

EDGE CASES:
- Empty order → $0.00
- Quantity = 0 → ignore item
- Negative quantity → error or treat as 0
- Unknown country AND unknown product (double fallback)
- Price = 0 (free shipping for product)
- Very large quantities (integer overflow?)
- Floating point precision (cents rounding)
- Null/None values in order items
"""

from dataclasses import dataclass, field
from typing import Optional
from collections import defaultdict


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class OrderItem:
    """Single item in an order"""
    country: str
    product_type: str
    quantity: int
    
    def __post_init__(self):
        if self.quantity < 0:
            raise ValueError("Quantity cannot be negative")


@dataclass
class Order:
    """Collection of items to ship"""
    id: str
    items: list[OrderItem] = field(default_factory=list)
    
    def add_item(self, country: str, product_type: str, quantity: int) -> None:
        self.items.append(OrderItem(country, product_type, quantity))


@dataclass
class ShippingResult:
    """Result of shipping calculation"""
    order_id: str
    total_fee: float
    item_fees: list[tuple[str, str, int, float]]  # (country, product, qty, fee)
    warnings: list[str] = field(default_factory=list)


# =============================================================================
# Part 1: Basic Shipping Fee Calculator
# =============================================================================

class ShippingFeeCalculator:
    """
    Calculates shipping fees using nested price table.
    
    Price Table Structure:
    {
        "US": {
            "electronics": 5.99,
            "clothing": 3.99,
            "books": 2.99
        },
        "UK": {
            "electronics": 7.99,
            ...
        }
    }
    
    Design:
    - Clean nested lookup
    - Configurable default price
    - Easy to extend with discounts, zones, etc.
    """
    
    def __init__(
        self, 
        price_table: dict[str, dict[str, float]],
        default_price: float = 0.0
    ):
        """
        Initialize with price table.
        
        Args:
            price_table: Nested dict of country -> product -> unit_cost
            default_price: Price to use if no match found
        """
        self.price_table = price_table
        self.default_price = default_price
    
    def get_unit_price(self, country: str, product_type: str) -> float:
        """
        Get unit shipping price for country/product.
        
        Returns:
            Unit price or default if not found
        """
        country_prices = self.price_table.get(country.upper())
        if not country_prices:
            return self.default_price
        
        return country_prices.get(product_type.lower(), self.default_price)
    
    def calculate_item_fee(self, item: OrderItem) -> float:
        """Calculate shipping fee for a single item"""
        unit_price = self.get_unit_price(item.country, item.product_type)
        return unit_price * item.quantity
    
    def calculate_order_fee(self, order: Order) -> float:
        """
        Calculate total shipping fee for an order.
        
        Args:
            order: Order with items
            
        Returns:
            Total shipping fee
        """
        total = 0.0
        for item in order.items:
            total += self.calculate_item_fee(item)
        return total
    
    def calculate_with_details(self, order: Order) -> ShippingResult:
        """Calculate with detailed breakdown"""
        item_fees = []
        total = 0.0
        warnings = []
        
        for item in order.items:
            unit_price = self.get_unit_price(item.country, item.product_type)
            fee = unit_price * item.quantity
            
            if unit_price == self.default_price:
                warnings.append(
                    f"Using default price for {item.country}/{item.product_type}"
                )
            
            item_fees.append((item.country, item.product_type, item.quantity, fee))
            total += fee
        
        return ShippingResult(
            order_id=order.id,
            total_fee=total,
            item_fees=item_fees,
            warnings=warnings
        )


# =============================================================================
# Part 2: With Bulk Discounts
# =============================================================================

@dataclass
class DiscountRule:
    """Rule for quantity-based discounts"""
    min_quantity: int
    discount_percent: float  # 0.0 to 1.0


class ShippingFeeCalculatorWithDiscounts(ShippingFeeCalculator):
    """
    Extended calculator with bulk discounts.
    
    Discounts applied per item based on quantity thresholds.
    """
    
    def __init__(
        self, 
        price_table: dict[str, dict[str, float]],
        discount_rules: list[DiscountRule] = None,
        default_price: float = 0.0
    ):
        super().__init__(price_table, default_price)
        # Sort by min_quantity descending for proper matching
        self.discount_rules = sorted(
            discount_rules or [],
            key=lambda r: r.min_quantity,
            reverse=True
        )
    
    def get_discount(self, quantity: int) -> float:
        """Get applicable discount percentage for quantity"""
        for rule in self.discount_rules:
            if quantity >= rule.min_quantity:
                return rule.discount_percent
        return 0.0
    
    def calculate_item_fee(self, item: OrderItem) -> float:
        """Calculate fee with discount applied"""
        base_fee = super().calculate_item_fee(item)
        discount = self.get_discount(item.quantity)
        return base_fee * (1 - discount)


# =============================================================================
# Part 3: Multi-Zone Shipping
# =============================================================================

class ZonedShippingCalculator:
    """
    Shipping calculator with zone-based pricing.
    
    Countries are grouped into zones, and pricing is per zone + product.
    
    Zone Structure:
    {
        "domestic": ["US", "CA"],
        "europe": ["UK", "DE", "FR"],
        "asia": ["JP", "CN", "KR"]
    }
    """
    
    def __init__(
        self,
        zone_mapping: dict[str, list[str]],  # zone_name -> [countries]
        zone_prices: dict[str, dict[str, float]],  # zone_name -> product -> price
        default_zone: str = "international",
        default_price: float = 9.99
    ):
        # Build reverse mapping: country -> zone
        self.country_to_zone = {}
        for zone, countries in zone_mapping.items():
            for country in countries:
                self.country_to_zone[country.upper()] = zone
        
        self.zone_prices = zone_prices
        self.default_zone = default_zone
        self.default_price = default_price
    
    def get_zone(self, country: str) -> str:
        """Get shipping zone for a country"""
        return self.country_to_zone.get(country.upper(), self.default_zone)
    
    def get_unit_price(self, country: str, product_type: str) -> float:
        """Get unit price based on zone"""
        zone = self.get_zone(country)
        zone_table = self.zone_prices.get(zone, {})
        return zone_table.get(product_type.lower(), self.default_price)
    
    def calculate_order_fee(self, order: Order) -> float:
        """Calculate total shipping fee"""
        total = 0.0
        for item in order.items:
            unit_price = self.get_unit_price(item.country, item.product_type)
            total += unit_price * item.quantity
        return total


# =============================================================================
# Convenience Function
# =============================================================================

def calculate_shipping_fee(
    items: list[dict],
    price_table: dict[str, dict[str, float]],
    default_price: float = 0.0
) -> float:
    """
    Calculate total shipping fee for items.
    
    Args:
        items: List of {"country": str, "product_type": str, "quantity": int}
        price_table: Nested dict of country -> product -> unit_cost
        default_price: Default unit price if no match
    
    Returns:
        Total shipping fee
    """
    calculator = ShippingFeeCalculator(price_table, default_price)
    
    order = Order(id="temp")
    for item in items:
        order.add_item(
            country=item['country'],
            product_type=item['product_type'],
            quantity=item['quantity']
        )
    
    return calculator.calculate_order_fee(order)


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("SHIPPING FEE CALCULATOR TESTS")
    print("=" * 60)
    
    # Sample price table
    price_table = {
        "US": {
            "electronics": 5.99,
            "clothing": 3.99,
            "books": 2.99
        },
        "UK": {
            "electronics": 7.99,
            "clothing": 5.99,
            "books": 3.99
        },
        "JP": {
            "electronics": 9.99,
            "clothing": 6.99,
            "books": 4.99
        }
    }
    
    # Test 1: Basic calculation
    print("\n--- Test 1: Basic Shipping Fee ---")
    
    items = [
        {"country": "US", "product_type": "electronics", "quantity": 2},
        {"country": "US", "product_type": "books", "quantity": 3}
    ]
    
    fee = calculate_shipping_fee(items, price_table)
    # 2 * 5.99 + 3 * 2.99 = 11.98 + 8.97 = 20.95
    print(f"Items: 2 electronics + 3 books (US)")
    print(f"Total fee: ${fee:.2f}")
    assert abs(fee - 20.95) < 0.01, f"Expected 20.95, got {fee}"
    print("✓ Basic calculation correct")
    
    # Test 2: Multiple countries
    print("\n--- Test 2: Multiple Countries ---")
    
    items_multi = [
        {"country": "US", "product_type": "electronics", "quantity": 1},
        {"country": "UK", "product_type": "electronics", "quantity": 1},
        {"country": "JP", "product_type": "electronics", "quantity": 1}
    ]
    
    fee = calculate_shipping_fee(items_multi, price_table)
    # 5.99 + 7.99 + 9.99 = 23.97
    print(f"1 electronics each from US, UK, JP")
    print(f"Total fee: ${fee:.2f}")
    assert abs(fee - 23.97) < 0.01, f"Expected 23.97, got {fee}"
    print("✓ Multi-country calculation correct")
    
    # Test 3: Missing price (default)
    print("\n--- Test 3: Missing Price (Default) ---")
    
    items_missing = [
        {"country": "XX", "product_type": "unknown", "quantity": 5}
    ]
    
    fee = calculate_shipping_fee(items_missing, price_table, default_price=1.99)
    # 5 * 1.99 = 9.95
    print(f"Unknown country/product with default $1.99")
    print(f"Total fee: ${fee:.2f}")
    assert abs(fee - 9.95) < 0.01, f"Expected 9.95, got {fee}"
    print("✓ Default price fallback works")
    
    # Test 4: Detailed result
    print("\n--- Test 4: Detailed Result ---")
    
    calculator = ShippingFeeCalculator(price_table, default_price=1.99)
    order = Order(id="ORD-001")
    order.add_item("US", "electronics", 2)
    order.add_item("XX", "unknown", 1)  # Will use default
    
    result = calculator.calculate_with_details(order)
    print(f"Order: {result.order_id}")
    print(f"Total: ${result.total_fee:.2f}")
    print("Items:")
    for country, product, qty, fee in result.item_fees:
        print(f"  {country}/{product} x{qty}: ${fee:.2f}")
    if result.warnings:
        print("Warnings:", result.warnings)
    print("✓ Detailed result works")
    
    # Test 5: Bulk discounts
    print("\n--- Test 5: Bulk Discounts ---")
    
    discount_rules = [
        DiscountRule(min_quantity=10, discount_percent=0.20),  # 20% off for 10+
        DiscountRule(min_quantity=5, discount_percent=0.10),   # 10% off for 5+
    ]
    
    discount_calc = ShippingFeeCalculatorWithDiscounts(
        price_table, 
        discount_rules
    )
    
    # Small order - no discount
    order_small = Order(id="SMALL")
    order_small.add_item("US", "electronics", 2)
    fee_small = discount_calc.calculate_order_fee(order_small)
    print(f"2 items (no discount): ${fee_small:.2f}")
    assert abs(fee_small - 11.98) < 0.01
    
    # Medium order - 10% discount
    order_medium = Order(id="MEDIUM")
    order_medium.add_item("US", "electronics", 5)
    fee_medium = discount_calc.calculate_order_fee(order_medium)
    # 5 * 5.99 * 0.9 = 26.955
    print(f"5 items (10% off): ${fee_medium:.2f}")
    assert abs(fee_medium - 26.955) < 0.01
    
    # Large order - 20% discount
    order_large = Order(id="LARGE")
    order_large.add_item("US", "electronics", 10)
    fee_large = discount_calc.calculate_order_fee(order_large)
    # 10 * 5.99 * 0.8 = 47.92
    print(f"10 items (20% off): ${fee_large:.2f}")
    assert abs(fee_large - 47.92) < 0.01
    
    print("✓ Bulk discounts work correctly")
    
    # Test 6: Zone-based shipping
    print("\n--- Test 6: Zone-Based Shipping ---")
    
    zone_mapping = {
        "domestic": ["US", "CA"],
        "europe": ["UK", "DE", "FR"],
        "asia": ["JP", "CN", "KR"]
    }
    
    zone_prices = {
        "domestic": {"electronics": 4.99, "clothing": 2.99},
        "europe": {"electronics": 8.99, "clothing": 5.99},
        "asia": {"electronics": 12.99, "clothing": 8.99},
        "international": {"electronics": 15.99, "clothing": 10.99}
    }
    
    zone_calc = ZonedShippingCalculator(zone_mapping, zone_prices)
    
    order_zone = Order(id="ZONE-TEST")
    order_zone.add_item("US", "electronics", 1)   # domestic
    order_zone.add_item("DE", "electronics", 1)   # europe
    order_zone.add_item("AU", "electronics", 1)   # international (default)
    
    fee_zone = zone_calc.calculate_order_fee(order_zone)
    # 4.99 + 8.99 + 15.99 = 29.97
    print(f"US (domestic) + DE (europe) + AU (intl)")
    print(f"Total: ${fee_zone:.2f}")
    assert abs(fee_zone - 29.97) < 0.01
    print("✓ Zone-based shipping works")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

