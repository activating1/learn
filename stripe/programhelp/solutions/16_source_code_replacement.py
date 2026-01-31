"""
Stripe Interview: Source Code Replacement

Source: https://programhelp.net/en/vo/stripe-interview-complete-guide-with-exclusive-questions/

Problem:
Given a source code string and a list of replacement specs, replace the content
at specific positions according to the given replacement requirements.

Example:
    sourceCode = "num foo;"
    replacements = [
        {"start": 0, "before": "num", "after": "String"},
        {"start": 4, "before": "foo", "after": "bar"}
    ]
    Output: "String bar;"

Key Challenges:
- Handling overlapping replacements
- Maintaining correct positions after each replacement
- Validating that 'before' matches actual content at position

Time: 45-60 minutes
Focus: String manipulation, position tracking, clean validation

=============================================================================
TEST CASES
=============================================================================

Test 1: Single replacement
    Input:  "hello world"
    Replacements: [{"start": 0, "before": "hello", "after": "hi"}]
    Output: "hi world"

Test 2: Multiple non-overlapping replacements
    Input:  "num foo;"
    Replacements: [
        {"start": 0, "before": "num", "after": "String"},
        {"start": 4, "before": "foo", "after": "bar"}
    ]
    Output: "String bar;"

Test 3: Replacement that changes length (shorter to longer)
    Input:  "int x = 1;"
    Replacements: [{"start": 0, "before": "int", "after": "long long"}]
    Output: "long long x = 1;"

Test 4: Replacement that changes length (longer to shorter)
    Input:  "String name"
    Replacements: [{"start": 0, "before": "String", "after": "int"}]
    Output: "int name"

Test 5: Replacements processed right-to-left (to maintain positions)
    Input:  "abc def ghi"
    Replacements: [
        {"start": 0, "before": "abc", "after": "XXXX"},
        {"start": 8, "before": "ghi", "after": "ZZ"}
    ]
    Output: "XXXX def ZZ" (process from end to preserve positions)

Test 6: Overlapping replacements (should error or skip)
    Input:  "abcdef"
    Replacements: [
        {"start": 0, "before": "abcd", "after": "X"},
        {"start": 2, "before": "cdef", "after": "Y"}
    ]
    Output: Error - overlapping ranges

EDGE CASES:
- Empty source code → return empty
- Empty replacements list → return original
- Replacement at end of string
- Replacement of entire string
- 'before' doesn't match content at position → error
- Start position out of bounds → error
- Replacing with empty string (deletion)
- Replacing empty string (insertion) if supported
- Unicode characters in source
- Very long source code with many replacements
"""

from dataclasses import dataclass
from typing import Optional


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class Replacement:
    """Represents a single replacement instruction"""
    start: int
    before: str
    after: str
    
    @property
    def end(self) -> int:
        """End position (exclusive) of the 'before' string"""
        "num foo"[0:].replace("num", "ft")
        return self.start + len(self.before)
    
    @property
    def length_delta(self) -> int:
        """Change in length after replacement"""
        return len(self.after) - len(self.before)


@dataclass
class ReplacementResult:
    """Result of replacement operation with metadata"""
    success: bool
    result: str
    applied_count: int
    skipped_count: int
    errors: list[str]


# =============================================================================
# Part 1: Basic Replacement (No Overlaps)
# =============================================================================

class SimpleSourceReplacer:
    """
    Performs source code replacements at specified positions.
    
    Strategy: Process replacements from end to start to avoid position shifts.
    
    Design Pattern: Command Pattern - each replacement is a command
    """
    
    @staticmethod
    def replace(source: str, replacements: list[dict]) -> str:
        """
        Apply replacements to source code.
        
        Args:
            source: Original source code string
            replacements: List of {start, before, after} specs
            
        Returns:
            Modified source code
            
        Example:
            >>> replace("num foo;", [{"start": 0, "before": "num", "after": "String"}])
            "String foo;"
        """
        # Convert to Replacement objects
        specs = [Replacement(**r) for r in replacements]
        
        # Sort by start position descending (process from end to avoid shifts)
        specs.sort(key=lambda r: r.start, reverse=True)
        
        result = source
        
        for spec in specs:
            # Validate the 'before' string matches at position
            actual = result[spec.start:spec.end]
            if actual == spec.before:
                # Apply replacement
                result = result[:spec.start] + spec.after + result[spec.end:]
        
        return result


def solve_part1(source: str, replacements: list[dict]) -> str:
    """
    Part 1: Basic source code replacement
    
    Example:
        Input:
            sourceCode = "num foo;"
            replacements = [
                {"start": 0, "before": "num", "after": "String"},
                {"start": 4, "before": "foo", "after": "bar"}
            ]
        Output: "String bar;"
    """
    return SimpleSourceReplacer.replace(source, replacements)


# =============================================================================
# Part 2: With Validation and Error Reporting
# =============================================================================

class ValidatingSourceReplacer:
    """
    Source replacer with comprehensive validation and error reporting.
    
    Validates:
    - 'before' string matches content at position
    - Positions are within bounds
    - No overlapping replacements (in same pass)
    """
    
    def __init__(self, source: str):
        self.source = source
        self.errors: list[str] = []
    
    def validate_replacement(self, spec: Replacement) -> bool:
        """Check if replacement is valid"""
        # Check bounds
        if spec.start < 0:
            self.errors.append(f"Invalid start position: {spec.start}")
            return False
        
        if spec.end > len(self.source):
            self.errors.append(
                f"Replacement extends beyond source: position {spec.start}, "
                f"length {len(spec.before)}, source length {len(self.source)}"
            )
            return False
        
        # Check 'before' matches
        actual = self.source[spec.start:spec.end]
        if actual != spec.before:
            self.errors.append(
                f"Mismatch at position {spec.start}: "
                f"expected '{spec.before}', found '{actual}'"
            )
            return False
        
        return True
    
    def check_overlaps(self, specs: list[Replacement]) -> list[tuple[int, int]]:
        """Find overlapping replacement pairs"""
        overlaps = []
        sorted_specs = sorted(specs, key=lambda r: r.start)
        
        for i in range(len(sorted_specs) - 1):
            if sorted_specs[i].end > sorted_specs[i + 1].start:
                overlaps.append((i, i + 1))
        
        return overlaps
    
    def replace(self, replacements: list[dict]) -> ReplacementResult:
        """
        Apply replacements with full validation.
        
        Returns:
            ReplacementResult with success status and details
        """
        specs = [Replacement(**r) for r in replacements]
        
        # Check for overlaps
        overlaps = self.check_overlaps(specs)
        if overlaps:
            for i, j in overlaps:
                self.errors.append(
                    f"Overlapping replacements at indices {i} and {j}"
                )
        
        # Sort by position descending
        specs.sort(key=lambda r: r.start, reverse=True)
        
        result = self.source
        applied = 0
        skipped = 0
        
        for spec in specs:
            # Validate against current result (positions shift!)
            actual = result[spec.start:spec.end] if spec.end <= len(result) else ""
            
            if actual == spec.before:
                result = result[:spec.start] + spec.after + result[spec.end:]
                applied += 1
            else:
                skipped += 1
                self.errors.append(
                    f"Skipped replacement at {spec.start}: "
                    f"expected '{spec.before}', found '{actual}'"
                )
        
        return ReplacementResult(
            success=len(self.errors) == 0,
            result=result,
            applied_count=applied,
            skipped_count=skipped,
            errors=self.errors
        )


def solve_part2(source: str, replacements: list[dict]) -> ReplacementResult:
    """
    Part 2: Replacement with validation
    
    Returns detailed result including errors
    """
    replacer = ValidatingSourceReplacer(source)
    return replacer.replace(replacements)


# =============================================================================
# Part 3: Batch Processing with Conflict Resolution
# =============================================================================

class BatchSourceReplacer:
    """
    Handles multiple replacement batches with conflict resolution.
    
    Strategies for overlapping replacements:
    1. FIRST_WINS: First replacement at a position wins
    2. LAST_WINS: Last replacement at a position wins
    3. MERGE: Try to merge overlapping replacements (advanced)
    """
    
    class Strategy:
        FIRST_WINS = "first_wins"
        LAST_WINS = "last_wins"
    
    def __init__(self, strategy: str = "first_wins"):
        self.strategy = strategy
    
    def _resolve_conflicts(
        self, 
        specs: list[Replacement]
    ) -> list[Replacement]:
        """Resolve overlapping replacements based on strategy"""
        if not specs:
            return []
        
        # Sort by start position
        sorted_specs = sorted(specs, key=lambda r: (r.start, -r.end))
        
        if self.strategy == self.Strategy.FIRST_WINS:
            # Keep first replacement, skip overlapping
            result = [sorted_specs[0]]
            last_end = sorted_specs[0].end
            
            for spec in sorted_specs[1:]:
                if spec.start >= last_end:
                    result.append(spec)
                    last_end = spec.end
            
            return result
        
        elif self.strategy == self.Strategy.LAST_WINS:
            # Reverse to give priority to later items
            reversed_specs = list(reversed(sorted_specs))
            result = [reversed_specs[0]]
            first_start = reversed_specs[0].start
            
            for spec in reversed_specs[1:]:
                if spec.end <= first_start:
                    result.append(spec)
                    first_start = spec.start
            
            return list(reversed(result))
        
        return sorted_specs
    
    def replace(self, source: str, replacements: list[dict]) -> str:
        """Apply replacements with conflict resolution"""
        specs = [Replacement(**r) for r in replacements]
        resolved = self._resolve_conflicts(specs)
        
        # Sort descending for safe replacement
        resolved.sort(key=lambda r: r.start, reverse=True)
        
        result = source
        for spec in resolved:
            if spec.end <= len(result):
                actual = result[spec.start:spec.end]
                if actual == spec.before:
                    result = result[:spec.start] + spec.after + result[spec.end:]
        
        return result


def solve_part3(
    source: str, 
    replacements: list[dict],
    strategy: str = "first_wins"
) -> str:
    """
    Part 3: Batch replacement with conflict resolution
    
    Example with overlaps:
        source = "hello world"
        replacements = [
            {"start": 0, "before": "hello", "after": "hi"},
            {"start": 3, "before": "lo wo", "after": "p w"}  # overlaps!
        ]
        
        FIRST_WINS: "hi world" (second skipped)
        LAST_WINS: "help w rld" (first skipped) - Note: this may not work as expected
    """
    replacer = BatchSourceReplacer(strategy)
    return replacer.replace(source, replacements)


# =============================================================================
# Test Cases with Edge Cases
# =============================================================================

def run_tests():
    """Comprehensive test suite with edge cases"""
    print("=" * 70)
    print("PART 1: Basic Source Code Replacement")
    print("=" * 70)
    
    # Test 1: Basic replacement
    source1 = "num foo;"
    replacements1 = [
        {"start": 0, "before": "num", "after": "String"},
        {"start": 4, "before": "foo", "after": "bar"}
    ]
    result1 = solve_part1(source1, replacements1)
    print(f"Test 1 - Basic: '{source1}' -> '{result1}'")
    assert result1 == "String bar;", f"Expected 'String bar;', got '{result1}'"
    print("✓ Passed")
    
    # Test 2: Empty replacements
    source2 = "hello world"
    result2 = solve_part1(source2, [])
    print(f"\nTest 2 - Empty replacements: '{source2}' -> '{result2}'")
    assert result2 == source2, f"Expected '{source2}', got '{result2}'"
    print("✓ Passed")
    
    # Test 3: Single character replacement
    source3 = "a"
    replacements3 = [{"start": 0, "before": "a", "after": "b"}]
    result3 = solve_part1(source3, replacements3)
    print(f"\nTest 3 - Single char: '{source3}' -> '{result3}'")
    assert result3 == "b", f"Expected 'b', got '{result3}'"
    print("✓ Passed")
    
    # Test 4: Replacement that changes length
    source4 = "int x = 1;"
    replacements4 = [
        {"start": 0, "before": "int", "after": "long long"},
        {"start": 4, "before": "x", "after": "counter"}
    ]
    result4 = solve_part1(source4, replacements4)
    print(f"\nTest 4 - Length change: '{source4}' -> '{result4}'")
    assert result4 == "long long counter = 1;", f"Got '{result4}'"
    print("✓ Passed")
    
    # Test 5: Adjacent replacements (no overlap)
    source5 = "abc"
    replacements5 = [
        {"start": 0, "before": "a", "after": "X"},
        {"start": 1, "before": "b", "after": "Y"},
        {"start": 2, "before": "c", "after": "Z"}
    ]
    result5 = solve_part1(source5, replacements5)
    print(f"\nTest 5 - Adjacent: '{source5}' -> '{result5}'")
    assert result5 == "XYZ", f"Expected 'XYZ', got '{result5}'"
    print("✓ Passed")
    
    # Test 6: Mismatched 'before' (should skip)
    source6 = "hello"
    replacements6 = [{"start": 0, "before": "world", "after": "hi"}]  # doesn't match
    result6 = solve_part1(source6, replacements6)
    print(f"\nTest 6 - Mismatch skip: '{source6}' -> '{result6}'")
    assert result6 == "hello", f"Expected 'hello', got '{result6}'"
    print("✓ Passed")
    
    # Test 7: Empty source
    source7 = ""
    replacements7 = [{"start": 0, "before": "", "after": "new"}]
    result7 = solve_part1(source7, replacements7)
    print(f"\nTest 7 - Empty source: '{source7}' -> '{result7}'")
    assert result7 == "new", f"Expected 'new', got '{result7}'"
    print("✓ Passed")
    
    # Test 8: Replace with empty string (deletion)
    source8 = "hello world"
    replacements8 = [{"start": 5, "before": " world", "after": ""}]
    result8 = solve_part1(source8, replacements8)
    print(f"\nTest 8 - Deletion: '{source8}' -> '{result8}'")
    assert result8 == "hello", f"Expected 'hello', got '{result8}'"
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("PART 2: Validation and Error Reporting")
    print("=" * 70)
    
    # Test 9: Valid replacement with report
    source9 = "var x = 10;"
    replacements9 = [
        {"start": 0, "before": "var", "after": "const"},
        {"start": 4, "before": "x", "after": "count"}
    ]
    result9 = solve_part2(source9, replacements9)
    print(f"\nTest 9 - Valid with report:")
    print(f"  Source: '{source9}'")
    print(f"  Result: '{result9.result}'")
    print(f"  Applied: {result9.applied_count}, Skipped: {result9.skipped_count}")
    assert result9.success, "Expected success"
    assert result9.result == "const count = 10;", f"Got '{result9.result}'"
    print("✓ Passed")
    
    # Test 10: Invalid position
    source10 = "hello"
    replacements10 = [{"start": 100, "before": "x", "after": "y"}]
    result10 = solve_part2(source10, replacements10)
    print(f"\nTest 10 - Out of bounds:")
    print(f"  Errors: {result10.errors}")
    assert result10.skipped_count > 0 or len(result10.errors) > 0
    print("✓ Passed (errors reported)")
    
    print("\n" + "=" * 70)
    print("PART 3: Conflict Resolution")
    print("=" * 70)
    
    # Test 11: Overlapping with FIRST_WINS
    source11 = "abcdefgh"
    replacements11 = [
        {"start": 0, "before": "abcd", "after": "XXXX"},
        {"start": 2, "before": "cdef", "after": "YYYY"}  # overlaps
    ]
    result11 = solve_part3(source11, replacements11, "first_wins")
    print(f"\nTest 11 - Overlaps (FIRST_WINS):")
    print(f"  Source: '{source11}' -> '{result11}'")
    assert result11 == "XXXXefgh", f"Expected 'XXXXefgh', got '{result11}'"
    print("✓ Passed")
    
    # Test 12: Non-overlapping
    source12 = "hello world test"
    replacements12 = [
        {"start": 0, "before": "hello", "after": "hi"},
        {"start": 6, "before": "world", "after": "earth"},
        {"start": 12, "before": "test", "after": "demo"}
    ]
    result12 = solve_part3(source12, replacements12)
    print(f"\nTest 12 - No overlaps:")
    print(f"  Source: '{source12}' -> '{result12}'")
    assert result12 == "hi earth demo", f"Expected 'hi earth demo', got '{result12}'"
    print("✓ Passed")
    
    # Test 13: All replacements at same position (edge case)
    source13 = "test"
    replacements13 = [
        {"start": 0, "before": "test", "after": "one"},
        {"start": 0, "before": "test", "after": "two"},
        {"start": 0, "before": "test", "after": "three"}
    ]
    result13 = solve_part3(source13, replacements13, "first_wins")
    print(f"\nTest 13 - Same position (FIRST_WINS): '{source13}' -> '{result13}'")
    assert result13 == "one", f"Expected 'one', got '{result13}'"
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("All tests passed! ✓")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()

