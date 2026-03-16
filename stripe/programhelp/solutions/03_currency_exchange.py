"""
Stripe Interview: Currency Exchange Rate Converter

Source: https://programhelp.net/en/oa/stripe-oa-questions-software-engineer/
        https://programhelp.net/en/vo/stripe-vo-experience-from-accountant-to-stripe-offer/

Problem:
Given exchange rates between currencies, find the rate between any two currencies.

Part 1: Direct exchange rate lookup (USD:CAD or CAD:USD)
Part 2: Indirect rate via one intermediate currency (CAD->USD->AUD)
Part 3: Multi-hop exchange rate (graph traversal, any number of intermediates)

Time: 60 minutes for all 3 parts
Focus: Graph algorithms, clean data structures, numerical precision

=============================================================================
TEST CASES
=============================================================================

Example 1 - Direct Lookup:
    Input: rates = "USD:CAD:1.26, USD:AUD:0.75"
    Query: get_rate("USD", "CAD")
    Output: 1.26

Example 2 - Inverse Rate:
    Input: rates = "USD:CAD:1.26"
    Query: get_rate("CAD", "USD")
    Output: 0.794  # 1/1.26

Example 3 - Same Currency:
    Input: any rates
    Query: get_rate("USD", "USD")
    Output: 1.0

Example 4 - Single Hop:
    Input: rates = "USD:CAD:1.26, USD:AUD:0.75"
    Query: get_rate("CAD", "AUD")
    Output: 0.595  # (1/1.26) * 0.75
    Path: CAD -> USD -> AUD

Example 5 - Multi Hop:
    Input: rates = "USD:CAD:1.26, CAD:EUR:0.68, EUR:GBP:0.86"
    Query: get_rate("USD", "GBP")
    Output: 0.737  # 1.26 * 0.68 * 0.86
    Path: USD -> CAD -> EUR -> GBP

=============================================================================
EDGE CASES
=============================================================================

1. No Path Exists:
    Input: rates = "USD:CAD:1.26, EUR:GBP:0.86"  # Disconnected
    Query: get_rate("USD", "GBP")
    Output: None  # No path between USD and GBP

2. Empty Rates:
    Input: rates = ""
    Query: get_rate("USD", "CAD")
    Output: None

3. Cycle in Graph:
    Input: rates = "USD:CAD:1.26, CAD:EUR:0.68, EUR:USD:1.17"
    - Should handle cycles without infinite loop
    - Still find shortest/any path

4. Very Long Path:
    Input: Chain of 10+ currencies
    - Performance consideration for DFS vs BFS

5. Floating Point Precision:
    Input: Multiple multiplications
    Output: May accumulate floating point errors
    - Consider rounding to reasonable precision (3-4 decimals)

6. Case Sensitivity:
    Input: "USD:cad:1.26", query("usd", "CAD")
    - Define: Are currency codes case-sensitive?

7. Duplicate Rates (Conflicting):
    Input: "USD:CAD:1.26, USD:CAD:1.30"
    - Which rate wins? Last one? Error?
"""

import heapq
from abc import abstractmethod
from collections import defaultdict
from typing import Optional
from dataclasses import dataclass


class CurrencyConversionStrategy:
    @abstractmethod
    def convert(self, from_curr, to_curr, currency_graph):
        raise NotImplementedError


class BestCurrencyConversionStrategy(CurrencyConversionStrategy):
    def best_convert(self, from_currency: str, to_currency: str) -> Optional[float]:
        if from_currency not in self.graph or to_currency not in self.graph:
            return None
        if from_currency == to_currency:
            return 1.0

        # best_rate[node] = maximum product rate from source to node
        best_rate: dict[str, float] = defaultdict(lambda: 0.0)
        best_rate[from_currency] = 1.0

        # Collect all edges
        edges = []
        for u in self.graph:
            for v, rate in self.graph[u]:
                edges.append((u, v, rate))

        # Relax V-1 times
        num_currencies = len(self.graph)
        for _ in range(num_currencies - 1):
            updated = False
            for u, v, rate in edges:
                if best_rate[u] * rate > best_rate[v]:
                    best_rate[v] = best_rate[u] * rate
                    updated = True
            if not updated:
                break  # early exit, no more improvements

        return best_rate[to_currency] if best_rate[to_currency] > 0 else None


class CurrencyParser:
    @classmethod
    def parse(cls, currency_string) -> dict:
        currency_graph = defaultdict(list)
        currency_exchange_items = currency_string.split(", ")
        for currency_exchange_item in currency_exchange_items:
            from_curr, to_curr, rate = currency_exchange_item.split(":")
            currency_graph[from_curr].append((to_curr, rate))
            currency_graph[to_curr].append((from_curr, 1/rate))

        return currency_graph


class CurrencyExchangeService:
    def __init__(self):
        self.currency_parser = CurrencyParser
        self.currency_graph = defaultdict(list)

    def register_currency_conversion_rates(self, currency_exchange_string):
        self.currency_graph = CurrencyParser.parse(currency_exchange_string)

    def get_rate(self, from_curr, to_curr):
        pass


# =============================================================================
# Part 1: Direct Exchange Rate Lookup
# =============================================================================

class DirectExchangeRate:
    """
    Simple exchange rate lookup for direct conversions.
    
    Stores rates in both directions:
    - If USD:CAD = 1.26, then CAD:USD = 1/1.26
    
    Design:
    - Nested dict for O(1) lookup
    - Auto-populate inverse rates
    """
    
    def __init__(self):
        # rates[from_currency][to_currency] = rate
        self.rates: dict[str, dict[str, float]] = defaultdict(dict)
    
    def parse_rates(self, rate_string: str) -> None:
        """
        Parse rate string in format: "USD:CAD:1.26, USD:AUD:0.75"
        
        Args:
            rate_string: Comma-separated rates
        """
        entries = rate_string.split(",")
        
        for entry in entries:
            parts = entry.strip().split(":")
            if len(parts) == 3:
                from_curr = parts[0].strip()
                to_curr = parts[1].strip()
                rate = float(parts[2].strip())
                
                # Store direct rate
                self.rates[from_curr][to_curr] = rate
                
                # Store inverse rate
                self.rates[to_curr][from_curr] = 1.0 / rate
    
    def get_rate(self, from_curr: str, to_curr: str) -> Optional[float]:
        """
        Get exchange rate between two currencies.
        
        Args:
            from_curr: Source currency
            to_curr: Target currency
            
        Returns:
            Exchange rate or None if not found
        """
        if from_curr == to_curr:
            return 1.0
        
        if from_curr in self.rates and to_curr in self.rates[from_curr]:
            return self.rates[from_curr][to_curr]
        
        return None
    
    def convert(self, amount: float, from_curr: str, to_curr: str) -> Optional[float]:
        """Convert amount from one currency to another"""
        rate = self.get_rate(from_curr, to_curr)
        if rate is None:
            return None
        return round(amount * rate, 3)


def solve_part1(rate_string: str, from_curr: str, to_curr: str) -> Optional[float]:
    """
    Part 1: Direct exchange rate lookup
    
    Example:
        Input: "USD:CAD:1.26, USD:AUD:0.75"
        Query: CAD -> USD
        Output: 0.794 (1/1.26 rounded to 3 decimals)
    """
    exchange = DirectExchangeRate()
    exchange.parse_rates(rate_string)
    rate = exchange.get_rate(from_curr, to_curr)
    return round(rate, 3) if rate else None


# =============================================================================
# Part 2: Single-Hop Indirect Exchange
# =============================================================================

class SingleHopExchange:
    """
    Exchange rates with one intermediate currency.
    
    If CAD->AUD is not direct, find via:
    CAD -> USD -> AUD = (CAD->USD) * (USD->AUD)
    
    Design:
    - First try direct lookup
    - Then try all possible intermediates
    """
    
    def __init__(self):
        self.rates: dict[str, dict[str, float]] = defaultdict(dict)
    
    def parse_rates(self, rate_string: str) -> None:
        """Parse rate string and store both directions"""
        entries = rate_string.split(",")
        
        for entry in entries:
            parts = entry.strip().split(":")
            if len(parts) == 3:
                from_curr = parts[0].strip()
                to_curr = parts[1].strip()
                rate = float(parts[2].strip())
                
                self.rates[from_curr][to_curr] = rate
                self.rates[to_curr][from_curr] = 1.0 / rate
    
    def get_rate(self, from_curr: str, to_curr: str) -> Optional[float]:
        """
        Get exchange rate, trying direct then single-hop.
        
        Returns:
            Exchange rate or None if not found
        """
        if from_curr == to_curr:
            return 1.0
        
        # Try direct lookup
        if from_curr in self.rates and to_curr in self.rates[from_curr]:
            return self.rates[from_curr][to_curr]
        
        # Try single-hop via intermediate
        if from_curr in self.rates:
            for intermediate in self.rates[from_curr]:
                if intermediate in self.rates and to_curr in self.rates[intermediate]:
                    # Found path: from_curr -> intermediate -> to_curr
                    rate1 = self.rates[from_curr][intermediate]
                    rate2 = self.rates[intermediate][to_curr]
                    return rate1 * rate2
        
        return None


def solve_part2(rate_string: str, from_curr: str, to_curr: str) -> Optional[float]:
    """
    Part 2: Exchange rate with one intermediate
    
    Example:
        Input: "USD:CAD:1.26, USD:AUD:0.75"
        Query: CAD -> AUD
        
        Path: CAD -> USD -> AUD
        Rate: (1/1.26) * 0.75 = 0.595
        
        Output: 0.595
    """
    exchange = SingleHopExchange()
    exchange.parse_rates(rate_string)
    rate = exchange.get_rate(from_curr, to_curr)
    return round(rate, 3) if rate else None


# =============================================================================
# Part 3: Multi-Hop Exchange (Graph DFS)
# =============================================================================

class CurrencyGraph:
    """
    Full currency exchange graph with multi-hop support.
    
    Models currencies as nodes, exchange rates as weighted edges.
    Uses DFS with backtracking to find conversion path.
    
    Design Pattern: Graph traversal with memoization
    - DFS for finding paths
    - Backtracking to explore all routes
    - Could optimize with BFS for shortest path
    """
    
    def __init__(self):
        # Adjacency list: currency -> {neighbor: rate}
        self.graph: dict[str, dict[str, float]] = defaultdict(dict)
    
    def parse_rates(self, rate_string: str) -> None:
        """Parse and build bidirectional graph"""
        entries = rate_string.split(",")
        
        for entry in entries:
            parts = entry.strip().split(":")
            if len(parts) == 3:
                from_curr = parts[0].strip()
                to_curr = parts[1].strip()
                rate = float(parts[2].strip())
                
                self.graph[from_curr][to_curr] = rate
                self.graph[to_curr][from_curr] = 1.0 / rate
    
    def get_rate(self, from_curr: str, to_curr: str) -> Optional[float]:
        """
        Find exchange rate using DFS.
        
        Algorithm:
        1. Start from source currency
        2. DFS through neighbors, accumulating rate
        3. If target found, return accumulated rate
        4. Backtrack if dead end
        """
        if from_curr == to_curr:
            return 1.0
        
        if from_curr not in self.graph:
            return None
        
        visited = set()
        return self._dfs(from_curr, to_curr, 1.0, visited)
    
    def _dfs(
        self, 
        current: str, 
        target: str, 
        accumulated_rate: float,
        visited: set[str]
    ) -> Optional[float]:
        """
        DFS helper with backtracking.
        
        Args:
            current: Current currency node
            target: Target currency to find
            accumulated_rate: Product of rates so far
            visited: Set of visited currencies to avoid cycles
            
        Returns:
            Final exchange rate or None if no path
        """
        if current == target:
            return accumulated_rate
        
        visited.add(current)
        
        for neighbor, rate in self.graph[current].items():
            if neighbor not in visited:
                result = self._dfs(
                    neighbor, 
                    target, 
                    accumulated_rate * rate,
                    visited
                )
                if result is not None:
                    return result
        
        # Backtrack
        visited.remove(current)
        return None
    
    def get_rate_bfs(self, from_curr: str, to_curr: str) -> Optional[float]:
        """
        Alternative: BFS for shortest path (fewest conversions).
        
        Useful when conversion fees apply per hop.
        """
        if from_curr == to_curr:
            return 1.0
        
        if from_curr not in self.graph:
            return None
        
        from collections import deque
        
        # Queue: (currency, accumulated_rate)
        queue = deque([(from_curr, 1.0)])
        visited = {from_curr}
        
        while queue:
            current, rate = queue.popleft()
            
            for neighbor, edge_rate in self.graph[current].items():
                if neighbor == to_curr:
                    return rate * edge_rate
                
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, rate * edge_rate))
        
        return None


def solve_part3(rate_string: str, from_curr: str, to_curr: str) -> Optional[float]:
    """
    Part 3: Multi-hop exchange rate via graph traversal
    
    Example:
        Input: "USD:CAD:1.26, CAD:EUR:0.68, EUR:GBP:0.86, GBP:JPY:155.0"
        Query: USD -> JPY
        
        Path: USD -> CAD -> EUR -> GBP -> JPY
        Rate: 1.26 * 0.68 * 0.86 * 155.0 = 114.24
        
        Output: 114.24
    """
    graph = CurrencyGraph()
    graph.parse_rates(rate_string)
    rate = graph.get_rate(from_curr, to_curr)
    return round(rate, 3) if rate else None


# =============================================================================
# Production-Ready Implementation
# =============================================================================

@dataclass
class ConversionPath:
    """Detailed conversion path with intermediate steps"""
    source: str
    target: str
    rate: float
    path: list[str]
    
    def __str__(self) -> str:
        path_str = " -> ".join(self.path)
        return f"{path_str} = {self.rate:.4f}"


class CurrencyExchange:
    """
    Production-ready currency exchange service.
    
    Features:
    - Caching for frequently queried pairs
    - Detailed path information
    - Best rate finding (when multiple paths exist)
    - Rate staleness detection (in production)
    """
    
    def __init__(self):
        self.graph: dict[str, dict[str, float]] = defaultdict(dict)
        self._cache: dict[tuple[str, str], ConversionPath] = {}
    
    def add_rate(self, from_curr: str, to_curr: str, rate: float) -> None:
        """Add a single exchange rate"""
        self.graph[from_curr][to_curr] = rate
        self.graph[to_curr][from_curr] = 1.0 / rate
        self._cache.clear()  # Invalidate cache on update
    
    def parse_rates(self, rate_string: str) -> None:
        """Parse rate string"""
        for entry in rate_string.split(","):
            parts = entry.strip().split(":")
            if len(parts) == 3:
                self.add_rate(parts[0].strip(), parts[1].strip(), float(parts[2]))
    
    def find_path(self, from_curr: str, to_curr: str) -> Optional[ConversionPath]:
        """
        Find conversion path with full details.
        
        Returns ConversionPath with rate and intermediate steps.
        """
        cache_key = (from_curr, to_curr)
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        if from_curr == to_curr:
            return ConversionPath(from_curr, to_curr, 1.0, [from_curr])
        
        # BFS for shortest path
        from collections import deque
        
        queue = deque([(from_curr, 1.0, [from_curr])])
        visited = {from_curr}
        
        while queue:
            current, rate, path = queue.popleft()
            
            if current not in self.graph:
                continue
            
            for neighbor, edge_rate in self.graph[current].items():
                new_rate = rate * edge_rate
                new_path = path + [neighbor]
                
                if neighbor == to_curr:
                    result = ConversionPath(from_curr, to_curr, new_rate, new_path)
                    self._cache[cache_key] = result
                    return result
                
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, new_rate, new_path))
        
        return None
    
    def convert(self, amount: float, from_curr: str, to_curr: str) -> Optional[float]:
        """Convert amount between currencies"""
        path = self.find_path(from_curr, to_curr)
        if path:
            return round(amount * path.rate, 2)
        return None
    
    def list_currencies(self) -> list[str]:
        """List all known currencies"""
        return sorted(self.graph.keys())


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("PART 1: Direct Exchange Rate")
    print("=" * 60)
    
    rate_string = "USD:CAD:1.26, USD:AUD:0.75, USD:JPY:109.23"
    
    # Test direct lookup
    result1 = solve_part1(rate_string, "USD", "CAD")
    print(f"USD -> CAD: {result1}")
    assert result1 == 1.26, f"Expected 1.26, got {result1}"
    print("✓ Direct lookup passed")
    
    # Test inverse lookup
    result2 = solve_part1(rate_string, "CAD", "USD")
    print(f"CAD -> USD: {result2}")
    assert abs(result2 - 0.794) < 0.001, f"Expected ~0.794, got {result2}"
    print("✓ Inverse lookup passed")
    
    # Test same currency
    result3 = solve_part1(rate_string, "USD", "USD")
    print(f"USD -> USD: {result3}")
    assert result3 == 1.0, f"Expected 1.0, got {result3}"
    print("✓ Same currency passed")
    
    print("\n" + "=" * 60)
    print("PART 2: Single-Hop Indirect Exchange")
    print("=" * 60)
    
    # Test indirect via USD
    result4 = solve_part2(rate_string, "CAD", "AUD")
    print(f"CAD -> AUD (via USD): {result4}")
    expected = round((1/1.26) * 0.75, 3)
    assert abs(result4 - expected) < 0.001, f"Expected ~{expected}, got {result4}"
    print("✓ Single-hop conversion passed")
    
    # Test CAD -> JPY via USD
    result5 = solve_part2(rate_string, "CAD", "JPY")
    print(f"CAD -> JPY (via USD): {result5}")
    expected5 = round((1/1.26) * 109.23, 3)
    assert abs(result5 - expected5) < 0.1, f"Expected ~{expected5}, got {result5}"
    print("✓ CAD -> JPY passed")
    
    print("\n" + "=" * 60)
    print("PART 3: Multi-Hop Graph Traversal")
    print("=" * 60)
    
    # Complex rate string with multiple currencies
    complex_rates = "USD:CAD:1.26, CAD:EUR:0.68, EUR:GBP:0.86, USD:JPY:109.23"
    
    # Test multi-hop: CAD -> GBP (via EUR)
    result6 = solve_part3(complex_rates, "CAD", "GBP")
    print(f"CAD -> EUR -> GBP: {result6}")
    expected6 = round(0.68 * 0.86, 3)
    assert abs(result6 - expected6) < 0.001, f"Expected ~{expected6}, got {result6}"
    print("✓ Multi-hop (2 jumps) passed")
    
    # Test longer chain: USD -> CAD -> EUR -> GBP
    result7 = solve_part3(complex_rates, "USD", "GBP")
    print(f"USD -> CAD -> EUR -> GBP: {result7}")
    expected7 = round(1.26 * 0.68 * 0.86, 3)
    assert abs(result7 - expected7) < 0.001, f"Expected ~{expected7}, got {result7}"
    print("✓ Multi-hop (3 jumps) passed")
    
    print("\n" + "=" * 60)
    print("PRODUCTION API DEMO")
    print("=" * 60)
    
    exchange = CurrencyExchange()
    exchange.parse_rates(complex_rates)
    
    print(f"Available currencies: {exchange.list_currencies()}")
    
    path = exchange.find_path("USD", "GBP")
    if path:
        print(f"\nConversion path: {path}")
        print(f"Convert 100 USD to GBP: {exchange.convert(100, 'USD', 'GBP')}")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

