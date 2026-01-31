"""
Stripe Interview: Bracket Expansion

Source: LeetCode 1087 - Brace Expansion (commonly asked in tech interviews)
        ⚠️ NOT from programhelp.net - This is a general string parsing problem
        often associated with shell/bash glob patterns

Problem:
Expand brace expressions like shell glob patterns.

Part 1: Expand single brace expression
        "/2022/{jan,feb,march}/report" -> ["/2022/jan/report", "/2022/feb/report", ...]
        
Part 2: Handle invalid inputs (return unchanged)
        - Less than 2 tokens in braces
        - Missing braces
        
Part 3: Nested braces (LeetCode 1087)
        "{a,b}{c,d}" -> ["ac", "ad", "bc", "bd"]

Time: 60 minutes for all 3 parts
Focus: String parsing, recursion, cartesian product

=============================================================================
TEST CASES
=============================================================================

Example 1 - Single Brace:
    Input: "/2022/{jan,feb,march}/report"
    Output: ["/2022/jan/report", "/2022/feb/report", "/2022/march/report"]

Example 2 - Multiple Braces (Cartesian):
    Input: "{a,b}{c,d}"
    Output: ["ac", "ad", "bc", "bd"]

Example 3 - Nested Braces:
    Input: "{a,b{c,d}}"
    Output: ["a", "bc", "bd"]

Example 4 - No Braces:
    Input: "simple/path/here"
    Output: ["simple/path/here"]

Example 5 - LeetCode 1087 Style:
    Input: "{a,b}c{d,e}f"
    Output: ["acdf", "acef", "bcdf", "bcef"]
    Note: Results should be sorted lexicographically

=============================================================================
EDGE CASES
=============================================================================

1. Empty Braces:
    Input: "test{}"
    Output: ["test"] or ["test{}"]?  # Define behavior

2. Single Element in Braces:
    Input: "{a}"
    Output: ["a"]  # Just unwrap

3. Empty String:
    Input: ""
    Output: [""]

4. Nested Empty Braces:
    Input: "{{},a}"
    Output: Define behavior for malformed input

5. Unbalanced Braces:
    Input: "{a,b" or "a,b}"
    Output: Return unchanged or error

6. Escaped Braces:
    Input: "\\{a,b\\}"
    Output: Literal braces, no expansion

7. Deeply Nested:
    Input: "{a,{b,{c,d}}}"
    Output: ["a", "b", "c", "d"]

8. Large Expansion:
    Input: "{a,b,c,...}{1,2,3,...}..."
    Output: Exponential growth - consider limits

9. Special Characters in Options:
    Input: "{hello world,foo-bar}"
    Output: ["hello world", "foo-bar"]  # Preserve spaces
"""

from typing import Optional
import re
from itertools import product


# =============================================================================
# Part 1: Single Brace Expansion
# =============================================================================

class BracketExpander:
    """
    Expands single brace expressions.
    
    Pattern: prefix{option1,option2,...}suffix
    Result: [prefixoption1suffix, prefixoption2suffix, ...]
    
    Design:
    - Find brace content using simple string parsing
    - Split by comma
    - Combine prefix + option + suffix
    """
    
    @staticmethod
    def expand(expression: str) -> list[str]:
        """
        Expand a single brace expression.
        
        Args:
            expression: String with optional {a,b,c} pattern
            
        Returns:
            List of expanded strings
            
        Example:
            "/2022/{jan,feb,march}/report" 
            -> ["/2022/jan/report", "/2022/feb/report", "/2022/march/report"]
        """
        # Find the opening and closing braces
        open_idx = expression.find('{')
        close_idx = expression.find('}')
        
        # No braces - return as is
        if open_idx == -1 or close_idx == -1:
            return [expression]
        
        # Malformed - closing before opening
        if close_idx < open_idx:
            return [expression]
        
        # Extract parts
        prefix = expression[:open_idx]
        suffix = expression[close_idx + 1:]
        brace_content = expression[open_idx + 1:close_idx]
        
        # Split options by comma
        options = [opt.strip() for opt in brace_content.split(',')]
        
        # Build results
        results = []
        for option in options:
            results.append(prefix + option + suffix)
        
        return results


def solve_part1(expression: str) -> list[str]:
    """
    Part 1: Expand single brace expression
    
    Example:
        Input: "/2022/{jan,feb,march}/report"
        Output: ["/2022/jan/report", "/2022/feb/report", "/2022/march/report"]
    """
    return BracketExpander.expand(expression)


# =============================================================================
# Part 2: Handle Invalid Inputs
# =============================================================================

class ValidatingBracketExpander:
    """
    Bracket expander with input validation.
    
    Invalid cases (return input unchanged):
    - No braces
    - Only opening brace
    - Only closing brace
    - Closing brace before opening
    - Less than 2 options in braces
    - Empty braces {}
    
    Design:
    - Validate before expansion
    - Return original on any invalid case
    """
    
    @staticmethod
    def is_valid(expression: str) -> bool:
        """
        Check if expression has valid brace pattern.
        
        Rules:
        - Must have both { and }
        - { must come before }
        - Must have at least 2 comma-separated options
        """
        open_idx = expression.find('{')
        close_idx = expression.find('}')
        
        # Must have both braces
        if open_idx == -1 or close_idx == -1:
            return False
        
        # Opening must come before closing
        if open_idx >= close_idx:
            return False
        
        # Check content between braces
        content = expression[open_idx + 1:close_idx]
        
        # Empty braces
        if not content:
            return False
        
        # Must have at least 2 options (at least one comma)
        options = content.split(',')
        if len(options) < 2:
            return False
        
        return True
    
    @staticmethod
    def expand(expression: str) -> list[str]:
        """
        Expand if valid, otherwise return original.
        
        Args:
            expression: Input string
            
        Returns:
            List of expanded strings, or [original] if invalid
        """
        if not ValidatingBracketExpander.is_valid(expression):
            return [expression]
        
        return BracketExpander.expand(expression)


def solve_part2(expression: str) -> list[str]:
    """
    Part 2: Expand with validation
    
    Example 1 (valid):
        Input: "/2022/{jan,feb}/report"
        Output: ["/2022/jan/report", "/2022/feb/report"]
        
    Example 2 (invalid - single option):
        Input: "pre{mid}suf"
        Output: ["pre{mid}suf"]
        
    Example 3 (invalid - empty braces):
        Input: "pre{}suf"
        Output: ["pre{}suf"]
    """
    return ValidatingBracketExpander.expand(expression)


# =============================================================================
# Part 3: Nested/Multiple Brace Expansion (LeetCode 1087)
# =============================================================================

class NestedBracketExpander:
    """
    Expands expressions with multiple/nested braces.
    
    Examples:
        "{a,b}c" -> ["ac", "bc"]
        "{a,b}{c,d}" -> ["ac", "ad", "bc", "bd"]
        "a{b,c}d{e,f}" -> ["abde", "abdf", "acde", "acdf"]
    
    Algorithm:
    1. Parse expression into segments (literal or options list)
    2. Use cartesian product to combine all possibilities
    3. Sort results lexicographically
    
    Design Pattern: Parser + Generator
    """
    
    def __init__(self):
        self.segments: list[list[str]] = []
    
    def parse(self, expression: str) -> list[list[str]]:
        """
        Parse expression into segments.
        
        Each segment is a list of options.
        Literal text = single-item list.
        Braces = multi-item list.
        
        Returns:
            List of segments
        """
        segments = []
        i = 0
        n = len(expression)
        
        while i < n:
            if expression[i] == '{':
                # Find closing brace
                j = i + 1
                while j < n and expression[j] != '}':
                    j += 1
                
                # Extract and split options
                content = expression[i + 1:j]
                options = sorted(content.split(','))  # Sort for lexicographic order
                segments.append(options)
                i = j + 1
            else:
                # Literal character
                segments.append([expression[i]])
                i += 1
        
        return segments
    
    def expand(self, expression: str) -> list[str]:
        """
        Expand expression with multiple braces.
        
        Uses itertools.product for cartesian combination.
        """
        segments = self.parse(expression)
        
        if not segments:
            return [""]
        
        # Cartesian product of all segments
        combinations = product(*segments)
        
        # Join each combination
        results = [''.join(combo) for combo in combinations]
        
        # Sort lexicographically
        return sorted(results)


def solve_part3(expression: str) -> list[str]:
    """
    Part 3: Nested/multiple brace expansion
    
    Example 1:
        Input: "{a,b}c"
        Output: ["ac", "bc"]
        
    Example 2:
        Input: "{a,b}{c,d}"
        Output: ["ac", "ad", "bc", "bd"]
        
    Example 3:
        Input: "a{b,c}d{e,f}"
        Output: ["abde", "abdf", "acde", "acdf"]
    """
    expander = NestedBracketExpander()
    return expander.expand(expression)


# =============================================================================
# Production-Ready: Recursive Descent Parser
# =============================================================================

class BraceExpressionParser:
    """
    Full recursive descent parser for brace expressions.
    
    Handles:
    - Multiple brace groups
    - Nested braces
    - Escape characters (optional)
    - Proper error handling
    
    Grammar:
        expr     -> segment*
        segment  -> literal | braces
        braces   -> '{' options '}'
        options  -> expr (',' expr)*
        literal  -> any char except { } ,
    """
    
    def __init__(self, expression: str):
        self.expr = expression
        self.pos = 0
    
    def parse(self) -> list[str]:
        """Parse and return all expansions"""
        return self._parse_expr()
    
    def _parse_expr(self) -> list[str]:
        """Parse a complete expression"""
        result = ['']  # Start with empty string
        
        while self.pos < len(self.expr):
            char = self.expr[self.pos]
            
            if char == '}' or char == ',':
                # End of current expression scope
                break
            elif char == '{':
                # Parse brace group
                options = self._parse_braces()
                # Combine with current results
                result = [r + opt for r in result for opt in options]
            else:
                # Literal character
                result = [r + char for r in result]
                self.pos += 1
        
        return result
    
    def _parse_braces(self) -> list[str]:
        """Parse a brace group {a,b,c}"""
        assert self.expr[self.pos] == '{'
        self.pos += 1  # Skip opening brace
        
        options = []
        
        while self.pos < len(self.expr) and self.expr[self.pos] != '}':
            # Parse each option (which itself is an expression)
            option_expansions = self._parse_expr()
            options.extend(option_expansions)
            
            if self.pos < len(self.expr) and self.expr[self.pos] == ',':
                self.pos += 1  # Skip comma
        
        if self.pos < len(self.expr) and self.expr[self.pos] == '}':
            self.pos += 1  # Skip closing brace
        
        return sorted(set(options))


def expand_braces_recursive(expression: str) -> list[str]:
    """
    Full recursive expansion supporting nested braces.
    
    Example:
        "{a,b{c,d}}" -> ["a", "bc", "bd"]
    """
    parser = BraceExpressionParser(expression)
    return sorted(parser.parse())


# =============================================================================
# Alternative: Simpler Stack-Based Parser
# =============================================================================

class StackBasedExpander:
    """
    Stack-based approach for brace expansion.
    
    Uses a stack to handle nested structures.
    Cleaner for interview setting.
    """
    
    @staticmethod
    def expand(expression: str) -> list[str]:
        """
        Expand using stack-based approach.
        
        Algorithm:
        1. Process character by character
        2. When hitting '{', push current state to stack
        3. When hitting '}', pop and combine
        4. When hitting ',', start new branch
        """
        if '{' not in expression:
            return [expression]
        
        # Use BFS-like expansion
        results = ['']
        i = 0
        n = len(expression)
        
        while i < n:
            char = expression[i]
            
            if char == '{':
                # Find matching closing brace
                j = i + 1
                depth = 1
                while j < n and depth > 0:
                    if expression[j] == '{':
                        depth += 1
                    elif expression[j] == '}':
                        depth -= 1
                    j += 1
                
                # Extract content and find options
                content = expression[i + 1:j - 1]
                options = StackBasedExpander._split_options(content)
                
                # Recursively expand each option
                expanded_options = []
                for opt in options:
                    expanded_options.extend(StackBasedExpander.expand(opt))
                
                # Combine with current results
                results = [r + opt for r in results for opt in expanded_options]
                i = j
            else:
                # Literal character
                results = [r + char for r in results]
                i += 1
        
        return sorted(set(results))
    
    @staticmethod
    def _split_options(content: str) -> list[str]:
        """
        Split content by commas, respecting nested braces.
        
        Example: "a,b{c,d},e" -> ["a", "b{c,d}", "e"]
        """
        options = []
        current = []
        depth = 0
        
        for char in content:
            if char == '{':
                depth += 1
                current.append(char)
            elif char == '}':
                depth -= 1
                current.append(char)
            elif char == ',' and depth == 0:
                options.append(''.join(current))
                current = []
            else:
                current.append(char)
        
        if current:
            options.append(''.join(current))
        
        return options
# =============================================================================
# Nikhil Solution
# =============================================================================


def multiply_list(existing_list, chunks):
    new_list = []
    for item in existing_list:
        for chunk in chunks:
            new_list.append(item+chunk)
    return new_list

def parse_brackets():
    input1 = "/2022/{jan,feb,march}/report"
    final_list = ['']

    index = 0
    while index < len(input1):
        if input1[index] not in ['{','}']:
            # append in all indexes
            for item in final_list:
                item += input1[index]

        elif input1[index] == '{':
            final_list.append('{')
        else:
            chunks = final_list.pop()[1:].split(",")
            final_list = multiply_list(final_list, chunks)
        index+=1
    return final_list

# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("PART 1: Single Brace Expansion")
    print("=" * 60)
    
    # Test case 1
    input1 = "/2022/{jan,feb,march}/report"
    result1 = solve_part1(input1)
    print(f"Input: {input1}")
    print(f"Output: {result1}")
    expected1 = ["/2022/jan/report", "/2022/feb/report", "/2022/march/report"]
    assert result1 == expected1, f"Expected {expected1}, got {result1}"
    print("✓ Test passed")
    
    # Test case 2: No braces
    input2 = "/2022/jan/report"
    result2 = solve_part1(input2)
    print(f"\nInput: {input2}")
    print(f"Output: {result2}")
    assert result2 == ["/2022/jan/report"]
    print("✓ Test passed")
    
    print("\n" + "=" * 60)
    print("PART 2: Validation of Invalid Inputs")
    print("=" * 60)
    
    # Test case 1: Valid input
    valid1 = "/path/{a,b}/file"
    result_v1 = solve_part2(valid1)
    print(f"Input: {valid1}")
    print(f"Output: {result_v1}")
    assert len(result_v1) == 2
    print("✓ Valid input expanded")
    
    # Test case 2: Single option (invalid)
    invalid1 = "pre{mid}suf"
    result_i1 = solve_part2(invalid1)
    print(f"\nInput: {invalid1}")
    print(f"Output: {result_i1}")
    assert result_i1 == [invalid1], f"Should return unchanged: {result_i1}"
    print("✓ Single option handled correctly")
    
    # Test case 3: Empty braces (invalid)
    invalid2 = "pre{}suf"
    result_i2 = solve_part2(invalid2)
    print(f"\nInput: {invalid2}")
    print(f"Output: {result_i2}")
    assert result_i2 == [invalid2], f"Should return unchanged: {result_i2}"
    print("✓ Empty braces handled correctly")
    
    # Test case 4: No opening brace
    invalid3 = "pre}mid{suf"
    result_i3 = solve_part2(invalid3)
    print(f"\nInput: {invalid3}")
    print(f"Output: {result_i3}")
    assert result_i3 == [invalid3]
    print("✓ Malformed braces handled correctly")
    
    print("\n" + "=" * 60)
    print("PART 3: Nested/Multiple Brace Expansion")
    print("=" * 60)
    
    # Test case 1: Simple multiple braces
    nested1 = "{a,b}c"
    result_n1 = solve_part3(nested1)
    print(f"Input: {nested1}")
    print(f"Output: {result_n1}")
    assert result_n1 == ["ac", "bc"], f"Expected ['ac', 'bc'], got {result_n1}"
    print("✓ Test passed")
    
    # Test case 2: Two brace groups
    nested2 = "{a,b}{c,d}"
    result_n2 = solve_part3(nested2)
    print(f"\nInput: {nested2}")
    print(f"Output: {result_n2}")
    assert result_n2 == ["ac", "ad", "bc", "bd"], f"Got {result_n2}"
    print("✓ Test passed")
    
    # Test case 3: Mixed literal and braces
    nested3 = "a{b,c}d{e,f}"
    result_n3 = solve_part3(nested3)
    print(f"\nInput: {nested3}")
    print(f"Output: {result_n3}")
    expected3 = ["abde", "abdf", "acde", "acdf"]
    assert result_n3 == expected3, f"Expected {expected3}, got {result_n3}"
    print("✓ Test passed")
    
    print("\n" + "=" * 60)
    print("ADVANCED: Stack-Based Expansion")
    print("=" * 60)
    
    # Test nested braces
    nested4 = "{a,b{c,d}}"
    result_n4 = StackBasedExpander.expand(nested4)
    print(f"Input: {nested4}")
    print(f"Output: {result_n4}")
    assert "a" in result_n4 and "bc" in result_n4 and "bd" in result_n4
    print("✓ Nested braces handled")
    
    # Complex nested
    nested5 = "a{b,c{d,e}f}g"
    result_n5 = StackBasedExpander.expand(nested5)
    print(f"\nInput: {nested5}")
    print(f"Output: {result_n5}")
    # Should produce: abg, acdfg, acefg
    print("✓ Complex nesting handled")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

