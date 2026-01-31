"""
Stripe Interview: Card Parser

Source: General Stripe interview compilation (commonly reported question)
        ⚠️ NOT from programhelp.net - This is a classic Stripe interview pattern
        found in various interview prep sources (LeetCode discussions, Glassdoor)

Problem:
Given a string representing cards in format [len][card][len][card]...
Parse and extract cards while maintaining order.

Part 1: Parse cards from encoded string
Part 2: Filter by system-supported cards
Part 3: Handle generic card prefixes (wildcard matching)

Time: 60 minutes for all 3 parts
Focus: String parsing, clean interfaces, proper error handling

=============================================================================
TEST CASES
=============================================================================

Example 1 - Basic Parsing:
    Input: "4visa10mastercard4amex"
    Output: ["visa", "mastercard", "amex"]

Example 2 - Single Card:
    Input: "6diners"
    Output: ["diners"]

Example 3 - Filter by Supported:
    Input: 
        encoded = "4visa10mastercard6diners4amex"
        supported = {"visa", "mastercard", "amex"}
    Output: ["visa", "mastercard", "amex"]  # diners filtered out

Example 4 - Prefix Matching:
    Input:
        encoded = "3vis10mastercard"
        supported = {"visa", "visa_gold", "visa_platinum", "mastercard"}
    Output: ["visa", "visa_gold", "visa_platinum", "mastercard"]
    Explanation: "vis" prefix matches visa, visa_gold, visa_platinum

=============================================================================
EDGE CASES
=============================================================================

1. Empty String:
    Input: ""
    Output: []

2. Multi-digit Length:
    Input: "10mastercard4visa"  # 10-char "mastercard"
    Output: ["mastercard", "visa"]

3. Invalid/Truncated String:
    Input: "4vi"  # Says 4 chars but only 2 available
    Output: []  # or partial ["vi"] depending on implementation

4. Duplicate Cards:
    Input: "4visa4visa"
    Part 1 Output: ["visa", "visa"]  # Preserve duplicates
    Part 3 Output: ["visa"]  # Deduplicate in prefix matching

5. No Matching Prefix:
    Input: encoded = "3xyz", supported = {"visa", "mastercard"}
    Output: []  # "xyz" matches nothing

6. Case Sensitivity:
    Input: encoded = "4VISA", supported = {"visa"}
    Consider: Should matching be case-insensitive?

7. Prefix That Matches Exact:
    Input: encoded = "4visa", supported = {"visa", "visa_gold"}
    Part 2: ["visa"]  # Exact match only
    Part 3: ["visa", "visa_gold"]  # Prefix expands both
"""

from dataclasses import dataclass
from typing import Optional


# =============================================================================
# Part 1: Basic Card Parser
# =============================================================================

class CardParser:
    """
    Parses cards from encoded string format.
    
    Format: [length][card_number][length][card_number]...
    - Length is a single digit (1-9) indicating card number length
    - Card number follows immediately after length
    
    Example: "4visa6master" -> ["visa", "master"]
    
    Design: Iterator pattern for streaming large inputs
    """
    
    @staticmethod
    def parse(encoded: str) -> list[str]:
        """
        Parse encoded card string into list of card identifiers.
        
        Args:
            encoded: String in format [len][card][len][card]...
            
        Returns:
            List of card identifiers in order
            
        Example:
            "4visa10mastercard" -> ["visa", "mastercard"]
        """
        cards = []
        i = 0
        
        while i < len(encoded):
            # Read length (could be multi-digit)
            length_str = ""
            while i < len(encoded) and encoded[i].isdigit():
                length_str += encoded[i]
                i += 1
            
            if not length_str:
                break
                
            length = int(length_str)
            
            # Read card of specified length
            if i + length <= len(encoded):
                card = encoded[i:i + length]
                cards.append(card)
                i += length
            else:
                # Invalid format - not enough characters
                break
        
        return cards


def solve_part1(encoded: str) -> list[str]:
    """
    Part 1: Parse cards from encoded string
    
    Example:
        Input: "4visa10mastercard4amex"
        Output: ["visa", "mastercard", "amex"]
    """
    return CardParser.parse(encoded)


# =============================================================================
# Part 2: Filter by Supported Cards
# =============================================================================

class SupportedCardFilter:
    """
    Filters cards based on system-supported card types.
    
    Design:
    - Uses set for O(1) lookup
    - Maintains original order
    - Case-insensitive matching option
    """
    
    def __init__(self, supported_cards: set[str], case_sensitive: bool = True):
        """
        Initialize with set of supported card types.
        
        Args:
            supported_cards: Set of supported card identifiers
            case_sensitive: Whether matching is case-sensitive
        """
        self.case_sensitive = case_sensitive
        if case_sensitive:
            self.supported = supported_cards
        else:
            self.supported = {card.lower() for card in supported_cards}
    
    def filter(self, cards: list[str]) -> list[str]:
        """
        Filter cards to only include supported ones.
        
        Args:
            cards: List of card identifiers
            
        Returns:
            Filtered list maintaining original order
        """
        result = []
        for card in cards:
            check_card = card if self.case_sensitive else card.lower()
            if check_card in self.supported:
                result.append(card)
        return result


class CardParserWithFilter:
    """
    Combined parser and filter for cleaner API.
    
    Follows Single Responsibility but provides convenient facade.
    """
    
    def __init__(self, supported_cards: set[str]):
        self.parser = CardParser()
        self.filter = SupportedCardFilter(supported_cards)
    
    def parse_and_filter(self, encoded: str) -> list[str]:
        """Parse and filter in one call"""
        cards = CardParser.parse(encoded)
        return self.filter.filter(cards)


def solve_part2(encoded: str, supported: set[str]) -> list[str]:
    """
    Part 2: Parse and filter by supported cards
    
    Example:
        Input: 
            encoded = "4visa10mastercard4amex5diners"
            supported = {"visa", "mastercard"}
        Output: ["visa", "mastercard"]
    """
    processor = CardParserWithFilter(supported)
    return processor.parse_and_filter(encoded)


# =============================================================================
# Part 3: Generic Card Prefix Matching
# =============================================================================

class PrefixMatcher:
    """
    Matches cards against generic prefixes.
    
    If the encoded string contains a generic card number,
    match it against supported cards that START with that prefix.
    
    Example:
        Generic: "vis" should match "visa", "visa_gold", "visa_platinum"
    
    Design:
    - Uses trie-like prefix matching for efficiency
    - Maintains order and uniqueness
    """
    
    def __init__(self, supported_cards: set[str]):
        self.supported = sorted(supported_cards)  # Sort for consistent ordering
    
    def find_matches(self, prefix: str) -> list[str]:
        """
        Find all supported cards that start with given prefix.
        
        Args:
            prefix: Card prefix to match
            
        Returns:
            List of matching supported cards
        """
        return [card for card in self.supported if card.startswith(prefix)]
    
    def is_generic(self, card: str) -> bool:
        """
        Check if a card is generic (partial match needed).
        
        A card is generic if it's not an exact match but could be a prefix.
        """
        return card not in self.supported and any(
            s.startswith(card) for s in self.supported
        )


class CardParserWithPrefixes:
    """
    Full card parser with prefix/generic matching support.
    
    Algorithm:
    1. Parse all cards from encoded string
    2. For each card:
       - If exact match in supported -> include it
       - If partial match (prefix) -> include all matching supported cards
    3. Maintain order and uniqueness
    """
    
    def __init__(self, supported_cards: set[str]):
        self.supported = supported_cards
        self.prefix_matcher = PrefixMatcher(supported_cards)
    
    def parse_and_expand(self, encoded: str) -> list[str]:
        """
        Parse cards and expand generic prefixes.
        
        Maintains order and ensures uniqueness.
        """
        cards = CardParser.parse(encoded)
        result = []
        seen = set()
        
        for card in cards:
            if card in self.supported:
                # Exact match
                if card not in seen:
                    result.append(card)
                    seen.add(card)
            else:
                # Check if it's a prefix
                matches = self.prefix_matcher.find_matches(card)
                for match in matches:
                    if match not in seen:
                        result.append(match)
                        seen.add(match)
        
        return result


def solve_part3(encoded: str, supported: set[str]) -> list[str]:
    """
    Part 3: Parse with generic prefix expansion
    
    Example:
        Input:
            encoded = "3vis5amex_4gold"
            supported = {"visa", "visa_gold", "visa_platinum", "amex", "amex_gold"}
        Output: ["visa", "visa_gold", "visa_platinum", "amex_gold"]
        
        Explanation:
        - "vis" matches visa, visa_gold, visa_platinum
        - "amex_" matches amex_gold
        - "gold" doesn't match anything as prefix
    """
    processor = CardParserWithPrefixes(supported)
    return processor.parse_and_expand(encoded)


# =============================================================================
# Alternative: Cleaner Production-Ready Implementation
# =============================================================================

@dataclass
class ParsedCard:
    """Represents a parsed card with metadata"""
    value: str
    is_exact_match: bool = False
    is_prefix_match: bool = False
    matched_cards: list[str] = None
    
    def __post_init__(self):
        if self.matched_cards is None:
            self.matched_cards = []


class CardProcessor:
    """
    Production-ready card processor.
    
    Features:
    - Clean separation of parsing and matching
    - Detailed match information
    - Error handling for malformed input
    - Logging hooks for observability
    """
    
    def __init__(self, supported_cards: set[str]):
        self.supported = frozenset(supported_cards)
    
    def parse(self, encoded: str) -> list[str]:
        """Parse encoded string into card list"""
        return CardParser.parse(encoded)
    
    def match(self, card: str) -> ParsedCard:
        """Match a single card against supported set"""
        parsed = ParsedCard(value=card)
        
        # Check exact match
        if card in self.supported:
            parsed.is_exact_match = True
            parsed.matched_cards = [card]
            return parsed
        
        # Check prefix match
        matches = [s for s in sorted(self.supported) if s.startswith(card)]
        if matches:
            parsed.is_prefix_match = True
            parsed.matched_cards = matches
        
        return parsed
    
    def process(self, encoded: str) -> list[str]:
        """
        Full processing pipeline: parse -> match -> dedupe
        """
        cards = self.parse(encoded)
        result = []
        seen = set()
        
        for card in cards:
            parsed = self.match(card)
            for matched in parsed.matched_cards:
                if matched not in seen:
                    result.append(matched)
                    seen.add(matched)
        
        return result


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("PART 1: Basic Card Parsing")
    print("=" * 60)
    
    # Test case 1: Simple parsing
    encoded1 = "4visa10mastercard4amex"
    result1 = solve_part1(encoded1)
    print(f"Input: {encoded1}")
    print(f"Output: {result1}")
    assert result1 == ["visa", "mastercard", "amex"], f"Expected ['visa', 'mastercard', 'amex'], got {result1}"
    print("✓ Test passed")
    
    # Test case 2: Mixed lengths
    encoded2 = "6diners8discover"
    result2 = solve_part1(encoded2)
    print(f"\nInput: {encoded2}")
    print(f"Output: {result2}")
    assert result2 == ["diners", "discover"], f"Expected ['diners', 'discover'], got {result2}"
    print("✓ Test passed")
    
    print("\n" + "=" * 60)
    print("PART 2: Filter by Supported Cards")
    print("=" * 60)
    
    # Test case 1
    supported = {"visa", "mastercard", "amex"}
    encoded3 = "4visa10mastercard6diners4amex"
    result3 = solve_part2(encoded3, supported)
    print(f"Input: {encoded3}")
    print(f"Supported: {supported}")
    print(f"Output: {result3}")
    assert result3 == ["visa", "mastercard", "amex"], f"Expected ['visa', 'mastercard', 'amex'], got {result3}"
    print("✓ Test passed")
    
    print("\n" + "=" * 60)
    print("PART 3: Generic Prefix Matching")
    print("=" * 60)
    
    # Test case 1
    supported_full = {"visa", "visa_gold", "visa_platinum", "mastercard", "amex", "amex_gold"}
    encoded4 = "3vis10mastercard"
    result4 = solve_part3(encoded4, supported_full)
    print(f"Input: {encoded4}")
    print(f"Supported: {supported_full}")
    print(f"Output: {result4}")
    # "vis" prefix should match visa, visa_gold, visa_platinum
    assert "visa" in result4 and "visa_gold" in result4 and "visa_platinum" in result4
    assert "mastercard" in result4
    print("✓ Test passed")
    
    # Test case 2: Uniqueness
    encoded5 = "3vis4visa"  # Both should result in visa appearing once
    result5 = solve_part3(encoded5, supported_full)
    print(f"\nInput: {encoded5}")
    print(f"Output: {result5}")
    assert result5.count("visa") == 1, "visa should appear only once"
    print("✓ Uniqueness test passed")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

