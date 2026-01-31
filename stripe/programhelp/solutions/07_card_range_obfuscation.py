"""
Stripe Interview: Card Range Obfuscation

Source: https://programhelp.net/en/oa/stripe-oa-interview-questions-experience/

Problem:
You are given a list of credit card number ranges represented as [start, end].
For security reasons, you must output obfuscated ranges, replacing digits with "X"
except for the first 2 and last 2 digits.

Rules:
- If two ranges overlap or are adjacent, merge them into one
- Output the merged and obfuscated ranges in ascending order

Time: 30-40 minutes
Focus: Interval merging, string manipulation, edge cases

=============================================================================
TEST CASES
=============================================================================

Test 1: Basic overlapping ranges
    Input:  [[4000000000000000, 4000000000000010],
             [4000000000000005, 4000000000000020]]
    Merged: [[4000000000000000, 4000000000000020]]
    Output: [["40XXXXXXXXXXXX00", "40XXXXXXXXXXXX20"]]

Test 2: Adjacent ranges (should merge)
    Input:  [[4000000000000000, 4000000000000010],
             [4000000000000011, 4000000000000020]]
    Merged: [[4000000000000000, 4000000000000020]]
    Output: [["40XXXXXXXXXXXX00", "40XXXXXXXXXXXX20"]]

Test 3: Non-overlapping ranges (should NOT merge)
    Input:  [[4000000000000000, 4000000000000010],
             [4000000000000050, 4000000000000060]]
    Output: [["40XXXXXXXXXXXX00", "40XXXXXXXXXXXX10"],
             ["40XXXXXXXXXXXX50", "40XXXXXXXXXXXX60"]]

Test 4: Single card range (start == end)
    Input:  [[5123456789012345, 5123456789012345]]
    Output: [["51XXXXXXXXXXXX45", "51XXXXXXXXXXXX45"]]

Test 5: Multiple overlapping ranges requiring chained merge
    Input:  [[1000000000000000, 1000000000000010],
             [1000000000000005, 1000000000000015],
             [1000000000000012, 1000000000000025]]
    Merged: [[1000000000000000, 1000000000000025]]
    Output: [["10XXXXXXXXXXXX00", "10XXXXXXXXXXXX25"]]

Test 6: Unsorted input ranges
    Input:  [[4000000000000050, 4000000000000060],
             [4000000000000000, 4000000000000010],
             [4000000000000008, 4000000000000055]]
    Merged: [[4000000000000000, 4000000000000060]]
    Output: [["40XXXXXXXXXXXX00", "40XXXXXXXXXXXX60"]]

EDGE CASES:
- Empty input list → return []
- Range with start > end → invalid input, handle gracefully
- Ranges with different card prefixes (Visa 4xxx, MC 5xxx)
- All ranges merge into one giant range
- Card numbers at boundary (0000000000000000 to 9999999999999999)
- Exactly 16-digit cards (standard) vs shorter/longer numbers
"""

from dataclasses import dataclass
from typing import Optional


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class CardRange:
    """Represents a range of card numbers"""
    start: int
    end: int
    
    def __post_init__(self):
        if self.start > self.end:
            self.start, self.end = self.end, self.start
    
    def overlaps_or_adjacent(self, other: 'CardRange') -> bool:
        """Check if this range overlaps or is adjacent to another"""
        # Two ranges [a,b] and [c,d] overlap/adjacent if:
        # max(a,c) <= min(b,d) + 1
        return max(self.start, other.start) <= min(self.end, other.end) + 1
    
    def merge(self, other: 'CardRange') -> 'CardRange':
        """Merge with another range (assumes they overlap/adjacent)"""
        return CardRange(
            start=min(self.start, other.start),
            end=max(self.end, other.end)
        )
    
    def __lt__(self, other: 'CardRange') -> bool:
        """For sorting by start, then by end"""
        if self.start != other.start:
            return self.start < other.start
        return self.end < other.end


@dataclass
class ObfuscatedRange:
    """Represents an obfuscated card range"""
    start: str
    end: str
    
    def __str__(self) -> str:
        return f"[{self.start}, {self.end}]"


# =============================================================================
# Core Logic
# =============================================================================

class RangeMerger:
    """
    Merges overlapping or adjacent ranges.
    
    Algorithm: Sort + Linear scan
    1. Sort ranges by start value
    2. Iterate and merge consecutive overlapping ranges
    
    Time: O(n log n) for sorting
    Space: O(n) for result
    """
    
    @staticmethod
    def merge(ranges: list[CardRange]) -> list[CardRange]:
        """
        Merge overlapping or adjacent ranges.
        
        Args:
            ranges: List of CardRange objects
            
        Returns:
            List of merged, non-overlapping ranges
        """
        if not ranges:
            return []
        
        # Sort by start value
        sorted_ranges = sorted(ranges)
        
        merged = [sorted_ranges[0]]
        
        for current in sorted_ranges[1:]:
            last = merged[-1]
            
            if last.overlaps_or_adjacent(current):
                # Merge by updating the last range
                merged[-1] = last.merge(current)
            else:
                # No overlap, add as new range
                merged.append(current)
        
        return merged


class CardObfuscator:
    """
    Obfuscates card numbers for security.
    
    Rules:
    - Keep first N digits visible
    - Keep last M digits visible
    - Replace middle digits with 'X'
    
    Default: First 2 and last 2 digits visible
    """
    
    def __init__(self, visible_prefix: int = 2, visible_suffix: int = 2):
        self.visible_prefix = visible_prefix
        self.visible_suffix = visible_suffix
    
    def obfuscate(self, card_number: int, length: int = 16) -> str:
        """
        Obfuscate a card number.
        
        Args:
            card_number: The card number as integer
            length: Expected length of card number string
            
        Returns:
            Obfuscated string like "40XXXXXXXXXXXX20"
        """
        card_str = str(card_number).zfill(length)
        
        if len(card_str) <= self.visible_prefix + self.visible_suffix:
            # Card too short to obfuscate meaningfully
            return card_str
        
        prefix = card_str[:self.visible_prefix]
        suffix = card_str[-self.visible_suffix:]
        middle_length = len(card_str) - self.visible_prefix - self.visible_suffix
        
        return prefix + ('X' * middle_length) + suffix
    
    def obfuscate_range(self, card_range: CardRange, length: int = 16) -> ObfuscatedRange:
        """Obfuscate both start and end of a range"""
        return ObfuscatedRange(
            start=self.obfuscate(card_range.start, length),
            end=self.obfuscate(card_range.end, length)
        )


# =============================================================================
# Main Solution
# =============================================================================

class CardRangeProcessor:
    """
    Full pipeline: Parse -> Merge -> Obfuscate -> Output
    
    Design:
    - Separate concerns (parsing, merging, obfuscation)
    - Configurable obfuscation rules
    - Easy to test each component
    """
    
    def __init__(
        self, 
        visible_prefix: int = 2, 
        visible_suffix: int = 2,
        card_length: int = 16
    ):
        self.merger = RangeMerger()
        self.obfuscator = CardObfuscator(visible_prefix, visible_suffix)
        self.card_length = card_length
    
    def process(self, ranges: list[list[int]]) -> list[list[str]]:
        """
        Process card ranges: merge and obfuscate.
        
        Args:
            ranges: List of [start, end] pairs as integers
            
        Returns:
            List of [obfuscated_start, obfuscated_end] pairs
        """
        # Convert to CardRange objects
        card_ranges = [CardRange(start=r[0], end=r[1]) for r in ranges]
        
        # Merge overlapping ranges
        merged = self.merger.merge(card_ranges)
        
        # Obfuscate each range
        result = []
        for card_range in merged:
            obfuscated = self.obfuscator.obfuscate_range(card_range, self.card_length)
            result.append([obfuscated.start, obfuscated.end])
        
        return result


def process_card_ranges(ranges: list[list[int]]) -> list[list[str]]:
    """
    Main function to process card ranges.
    
    Args:
        ranges: List of [start, end] integer pairs
        
    Returns:
        Merged and obfuscated ranges
    """
    processor = CardRangeProcessor()
    return processor.process(ranges)


# =============================================================================
# Follow-up: Different Obfuscation Patterns
# =============================================================================

class FlexibleObfuscator:
    """
    More flexible obfuscation supporting different patterns.
    
    Patterns:
    - "****-****-****-1234" (PCI-DSS style)
    - "4XXX-XXXX-XXXX-XX20" (BIN + last 2)
    - Custom patterns
    """
    
    @staticmethod
    def pci_format(card_number: int) -> str:
        """PCI-DSS compliant: only last 4 visible"""
        card_str = str(card_number).zfill(16)
        last_four = card_str[-4:]
        return f"****-****-****-{last_four}"
    
    @staticmethod
    def bin_format(card_number: int) -> str:
        """BIN visible: first 6 + last 4"""
        card_str = str(card_number).zfill(16)
        bin_prefix = card_str[:6]
        last_four = card_str[-4:]
        return f"{bin_prefix}******{last_four}"
    
    @staticmethod
    def custom_format(card_number: int, mask: str) -> str:
        """
        Apply custom mask pattern.
        
        Mask uses:
        - '#' for visible digit
        - 'X' for hidden digit
        - '-' or ' ' for formatting
        
        Example mask: "##XX-XXXX-XXXX-XX##"
        """
        card_str = str(card_number).zfill(16)
        result = []
        digit_idx = 0
        
        for char in mask:
            if char == '#':
                result.append(card_str[digit_idx] if digit_idx < len(card_str) else '0')
                digit_idx += 1
            elif char == 'X':
                result.append('X')
                digit_idx += 1
            else:
                result.append(char)
        
        return ''.join(result)


# =============================================================================
# Follow-up: Validate Card Ranges
# =============================================================================

class CardRangeValidator:
    """
    Validates card ranges before processing.
    
    Checks:
    - Range is valid (start <= end)
    - Card numbers are correct length
    - Card numbers pass Luhn check (optional)
    """
    
    @staticmethod
    def is_valid_range(start: int, end: int, length: int = 16) -> bool:
        """Basic validation"""
        if start > end:
            return False
        
        # Check length
        if len(str(start)) > length or len(str(end)) > length:
            return False
        
        return True
    
    @staticmethod
    def luhn_check(card_number: int) -> bool:
        """
        Luhn algorithm to validate card number.
        
        Most real card numbers pass this check.
        """
        digits = [int(d) for d in str(card_number)]
        
        # Double every second digit from right
        for i in range(len(digits) - 2, -1, -2):
            doubled = digits[i] * 2
            if doubled > 9:
                doubled -= 9
            digits[i] = doubled
        
        return sum(digits) % 10 == 0


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("CARD RANGE OBFUSCATION TESTS")
    print("=" * 60)
    
    # Test 1: Basic obfuscation
    print("\n--- Basic Obfuscation ---")
    obfuscator = CardObfuscator(visible_prefix=2, visible_suffix=2)
    
    test_cards = [
        4000000000000000,
        4111111111111111,
        5500000000000004,
    ]
    
    for card in test_cards:
        obfuscated = obfuscator.obfuscate(card)
        print(f"{card} -> {obfuscated}")
    
    # Test 2: Range merging
    print("\n--- Range Merging ---")
    
    ranges_to_merge = [
        CardRange(1000, 2000),
        CardRange(1500, 2500),  # Overlaps with first
        CardRange(3000, 4000),  # Separate
        CardRange(2501, 2800),  # Adjacent to merged [1000,2500]
    ]
    
    merged = RangeMerger.merge(ranges_to_merge)
    print("Input ranges:")
    for r in ranges_to_merge:
        print(f"  [{r.start}, {r.end}]")
    print("Merged ranges:")
    for r in merged:
        print(f"  [{r.start}, {r.end}]")
    
    # Should merge to: [1000, 2800], [3000, 4000]
    assert len(merged) == 2
    assert merged[0].start == 1000 and merged[0].end == 2800
    assert merged[1].start == 3000 and merged[1].end == 4000
    print("✓ Merge test passed")
    
    # Test 3: Full pipeline
    print("\n--- Full Pipeline ---")
    
    input_ranges = [
        [4000000000000000, 4000000000000010],
        [4000000000000005, 4000000000000020],  # Overlaps
        [5500000000000000, 5500000000000100],  # Different BIN
    ]
    
    result = process_card_ranges(input_ranges)
    print("Input:")
    for r in input_ranges:
        print(f"  {r}")
    print("Output (merged + obfuscated):")
    for r in result:
        print(f"  {r}")
    
    # First two should merge, third separate
    assert len(result) == 2
    assert result[0][0] == "40XXXXXXXXXXXX00"
    assert result[0][1] == "40XXXXXXXXXXXX20"
    print("✓ Pipeline test passed")
    
    # Test 4: Edge cases
    print("\n--- Edge Cases ---")
    
    # Empty input
    empty_result = process_card_ranges([])
    assert empty_result == []
    print("✓ Empty input handled")
    
    # Single range
    single_result = process_card_ranges([[4111111111111111, 4111111111111111]])
    assert len(single_result) == 1
    print("✓ Single range handled")
    
    # Adjacent ranges (should merge)
    adjacent_ranges = [
        [4000000000000000, 4000000000000005],
        [4000000000000006, 4000000000000010],  # Adjacent
    ]
    adjacent_result = process_card_ranges(adjacent_ranges)
    assert len(adjacent_result) == 1
    print("✓ Adjacent ranges merged")
    
    # Test 5: Flexible obfuscation patterns
    print("\n--- Flexible Obfuscation Patterns ---")
    
    test_card = 4111222233334444
    
    pci = FlexibleObfuscator.pci_format(test_card)
    print(f"PCI-DSS format: {pci}")
    assert pci == "****-****-****-4444"
    
    bin_fmt = FlexibleObfuscator.bin_format(test_card)
    print(f"BIN format: {bin_fmt}")
    assert bin_fmt == "411122******4444"
    
    custom = FlexibleObfuscator.custom_format(test_card, "##XX-XXXX-XXXX-XX##")
    print(f"Custom format: {custom}")
    assert custom == "41XX-XXXX-XXXX-XX44"
    
    print("✓ Flexible patterns test passed")
    
    # Test 6: Luhn validation
    print("\n--- Luhn Validation ---")
    
    valid_cards = [4532015112830366, 5425233430109903]
    for card in valid_cards:
        is_valid = CardRangeValidator.luhn_check(card)
        print(f"{card}: {'Valid' if is_valid else 'Invalid'}")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

