"""
Stripe Interview: Accept-Language Header Parser

Source: https://programhelp.net/en/oa/stripe-oa-interview-questions-experience/
        https://programhelp.net/en/vo/stripe-interview-process-explained-2025-edition/

=============================================================================
PROBLEM (from OA - stripe-oa-interview-questions-experience)
=============================================================================

You are given an HTTP header string in the format:
    Accept-Language: en-US,en;q=0.8,fr;q=0.9,de;q=0.7

Parse the string and return the list of languages ordered by their quality 
value (q). If q is missing, it defaults to 1.0. Ties should be broken by 
the order of appearance.

Output for the above example should be:
    ["en-US", "fr", "en", "de"]

=============================================================================
PROBLEM (from VO - stripe-interview-process-explained-2025-edition)  
=============================================================================

In an HTTP request, the Accept-Language header describes the list of languages 
that the requester would like content returned in. This header takes the form 
of a comma-separated list of language tags.

For example: Accept-Language: en-US, fr-CA, fr-FR

This means the reader would accept:
- American English (most preferred)
- French as spoken in Canada
- French as spoken in France

We are writing a server that needs to return content in an acceptable language.
Our server does not support all possible languages, but there is a set of 
languages that we DO support.

Write a function that takes two arguments:
1. A string representing the value of the Accept-Language header
2. A set of supported languages

Returns a list of language tags that are suitable for the request, in 
descending order of preference (same order as they appear in header).

Examples:
    parse_accept_language("en-US, fr-CA, fr-FR", ["fr-FR", "en-US"])
    # Returns: ["en-US", "fr-FR"]
    
    parse_accept_language("fr-CA, fr-FR", ["en-US", "fr-FR"])
    # Returns: ["fr-FR"]
    
    parse_accept_language("en-US", ["en-US", "fr-CA"])
    # Returns: ["en-US"]

=============================================================================
TEST CASES
=============================================================================

Part 1 (OA - Basic parsing with quality):
    Test 1: "en-US,en;q=0.8,fr;q=0.9,de;q=0.7" -> ["en-US", "fr", "en", "de"]
    Test 2: "en,fr,de" -> ["en", "fr", "de"]  (all q=1.0, preserve order)
    Test 3: "en;q=0.5,fr;q=0.5" -> ["en", "fr"]  (same q, preserve order)
    Test 4: "" -> []

Part 2 (VO - With supported languages filter):
    Test 1: ("en-US, fr-CA, fr-FR", ["fr-FR", "en-US"]) -> ["en-US", "fr-FR"]
    Test 2: ("fr-CA, fr-FR", ["en-US", "fr-FR"]) -> ["fr-FR"]
    Test 3: ("en-US", ["en-US", "fr-CA"]) -> ["en-US"]
    Test 4: ("de-DE", ["en-US", "fr-FR"]) -> []  (no match)

EDGE CASES:
- Empty header -> []
- Whitespace around language tags -> trim
- Invalid q value -> use default 1.0
- q out of range (>1 or <0) -> clamp to [0, 1]
- No supported languages match -> []

Time: 30-40 minutes
Focus: String parsing, sorting, filtering
"""

from dataclasses import dataclass
from typing import Optional


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class LanguagePreference:
    """Represents a single language preference with quality value"""
    code: str
    quality: float
    order: int  # Original position for tie-breaking
    
    def __lt__(self, other: 'LanguagePreference') -> bool:
        """Sort by quality descending, then by order ascending"""
        if self.quality != other.quality:
            return self.quality > other.quality  # Higher quality first
        return self.order < other.order  # Earlier appearance wins ties


# =============================================================================
# Part 1: Basic Accept-Language Parser (OA Version)
# =============================================================================

class AcceptLanguageParser:
    """
    Parses Accept-Language header values.
    
    Format: en-US,en;q=0.8,fr;q=0.9,de;q=0.7
    
    Rules:
    - If q is missing, defaults to 1.0
    - Higher q = higher priority
    - Ties broken by order of appearance
    """
    
    DEFAULT_QUALITY = 1.0
    
    def parse(self, header_value: str) -> list[str]:
        """
        Parse Accept-Language header and return languages sorted by quality.
        
        Args:
            header_value: e.g., "en-US,en;q=0.8,fr;q=0.9"
            
        Returns:
            List of language codes sorted by quality (descending)
            
        Example:
            >>> parser.parse("en-US,en;q=0.8,fr;q=0.9,de;q=0.7")
            ["en-US", "fr", "en", "de"]
        """
        if not header_value or not header_value.strip():
            return []
        
        preferences = []
        parts = header_value.split(',')
        
        for order, part in enumerate(parts):
            pref = self._parse_single_language(part.strip(), order)
            if pref:
                preferences.append(pref)
        
        # Sort by quality (desc), then by original order (asc)
        preferences.sort()
        
        return [pref.code for pref in preferences]
    
    def _parse_single_language(self, part: str, order: int) -> Optional[LanguagePreference]:
        """
        Parse a single language entry like "en-US" or "en;q=0.8"
        """
        if not part:
            return None
        
        # Split by semicolon to separate language from quality
        segments = part.split(';')
        code = segments[0].strip()
        
        if not code:
            return None
        
        # Extract quality value
        quality = self.DEFAULT_QUALITY
        
        for segment in segments[1:]:
            segment = segment.strip()
            if segment.lower().startswith('q='):
                try:
                    q_value = float(segment[2:])
                    # Clamp to valid range [0, 1]
                    quality = max(0.0, min(1.0, q_value))
                except ValueError:
                    # Invalid q value, keep default
                    pass
        
        return LanguagePreference(code=code, quality=quality, order=order)


# =============================================================================
# Part 2: Accept-Language with Supported Languages Filter (VO Version)
# =============================================================================

class AcceptLanguageWithFilter:
    """
    Extended parser that filters by supported languages.
    
    Takes the Accept-Language header AND a set of supported languages,
    returns only the intersection in preference order.
    """
    
    def __init__(self):
        self.parser = AcceptLanguageParser()
    
    def parse(
        self, 
        header_value: str, 
        supported_languages: list[str]
    ) -> list[str]:
        """
        Parse Accept-Language and filter by supported languages.
        
        Args:
            header_value: Accept-Language header value
            supported_languages: List of languages our server supports
            
        Returns:
            Languages that are both requested AND supported, in preference order
            
        Example:
            >>> parser.parse("en-US, fr-CA, fr-FR", ["fr-FR", "en-US"])
            ["en-US", "fr-FR"]
        """
        if not header_value or not header_value.strip():
            return []
        
        if not supported_languages:
            return []
        
        # Convert supported to set for O(1) lookup
        supported_set = set(supported_languages)
        
        # Parse header (this preserves order from header)
        preferences = []
        parts = header_value.split(',')
        
        for order, part in enumerate(parts):
            code = part.strip()
            # Handle quality notation (strip it for matching)
            if ';' in code:
                code = code.split(';')[0].strip()
            
            if code and code in supported_set:
                preferences.append((order, code))
        
        # Sort by original order (preference order from header)
        preferences.sort(key=lambda x: x[0])
        
        return [code for _, code in preferences]


# =============================================================================
# Convenience Functions
# =============================================================================

def parse_accept_language(header_value: str) -> list[str]:
    """
    Part 1: Parse Accept-Language header and return sorted languages.
    
    Example:
        >>> parse_accept_language("en-US,en;q=0.8,fr;q=0.9,de;q=0.7")
        ["en-US", "fr", "en", "de"]
    """
    parser = AcceptLanguageParser()
    return parser.parse(header_value)


def parse_accept_language_with_supported(
    header_value: str, 
    supported_languages: list[str]
) -> list[str]:
    """
    Part 2: Parse Accept-Language and filter by supported languages.
    
    Example:
        >>> parse_accept_language_with_supported(
        ...     "en-US, fr-CA, fr-FR", 
        ...     ["fr-FR", "en-US"]
        ... )
        ["en-US", "fr-FR"]
    """
    parser = AcceptLanguageWithFilter()
    return parser.parse(header_value, supported_languages)


# =============================================================================
# Follow-up: Language Matching with Wildcards
# =============================================================================

class AcceptLanguageWithWildcard:
    """
    Extended parser that handles wildcard language matching.
    
    For example:
    - "en" matches "en-US", "en-GB", etc.
    - "fr" matches "fr-FR", "fr-CA", etc.
    """
    
    def parse(
        self, 
        header_value: str, 
        supported_languages: list[str]
    ) -> list[str]:
        """
        Parse with partial/wildcard matching.
        
        If user requests "en", match "en-US" from supported.
        """
        if not header_value or not supported_languages:
            return []
        
        result = []
        parts = header_value.split(',')
        
        for part in parts:
            requested = part.strip()
            if ';' in requested:
                requested = requested.split(';')[0].strip()
            
            if not requested:
                continue
            
            # Check exact match first
            if requested in supported_languages:
                if requested not in result:
                    result.append(requested)
                continue
            
            # Check partial match (e.g., "en" matches "en-US")
            for supported in supported_languages:
                if supported.startswith(requested + '-') or requested.startswith(supported + '-'):
                    if supported not in result:
                        result.append(supported)
        
        return result


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("PART 1: Basic Accept-Language Parser (OA)")
    print("=" * 60)
    
    # Test 1: Standard with quality values
    result1 = parse_accept_language("en-US,en;q=0.8,fr;q=0.9,de;q=0.7")
    print(f"\nTest 1: 'en-US,en;q=0.8,fr;q=0.9,de;q=0.7'")
    print(f"  Expected: ['en-US', 'fr', 'en', 'de']")
    print(f"  Got:      {result1}")
    assert result1 == ["en-US", "fr", "en", "de"], f"Failed: {result1}"
    print("  ✓ Passed")
    
    # Test 2: No quality values (all default to 1.0, preserve order)
    result2 = parse_accept_language("en,fr,de")
    print(f"\nTest 2: 'en,fr,de' (no q values)")
    print(f"  Expected: ['en', 'fr', 'de']")
    print(f"  Got:      {result2}")
    assert result2 == ["en", "fr", "de"], f"Failed: {result2}"
    print("  ✓ Passed")
    
    # Test 3: Equal quality (preserve order)
    result3 = parse_accept_language("en;q=0.5,fr;q=0.5,de;q=0.5")
    print(f"\nTest 3: 'en;q=0.5,fr;q=0.5,de;q=0.5' (equal q)")
    print(f"  Expected: ['en', 'fr', 'de']")
    print(f"  Got:      {result3}")
    assert result3 == ["en", "fr", "de"], f"Failed: {result3}"
    print("  ✓ Passed")
    
    # Test 4: Empty input
    result4 = parse_accept_language("")
    print(f"\nTest 4: '' (empty)")
    print(f"  Expected: []")
    print(f"  Got:      {result4}")
    assert result4 == [], f"Failed: {result4}"
    print("  ✓ Passed")
    
    # Test 5: Mixed with and without quality
    result5 = parse_accept_language("de;q=0.8,en-US,fr;q=0.9")
    print(f"\nTest 5: 'de;q=0.8,en-US,fr;q=0.9' (mixed)")
    print(f"  Expected: ['en-US', 'fr', 'de'] (en-US has q=1.0)")
    print(f"  Got:      {result5}")
    assert result5 == ["en-US", "fr", "de"], f"Failed: {result5}"
    print("  ✓ Passed")
    
    # Test 6: Whitespace handling
    result6 = parse_accept_language("  en-US , fr ; q=0.9 ")
    print(f"\nTest 6: '  en-US , fr ; q=0.9 ' (whitespace)")
    print(f"  Expected: ['en-US', 'fr']")
    print(f"  Got:      {result6}")
    assert result6 == ["en-US", "fr"], f"Failed: {result6}"
    print("  ✓ Passed")
    
    print("\n" + "=" * 60)
    print("PART 2: Accept-Language with Supported Filter (VO)")
    print("=" * 60)
    
    # Test 7: Basic filter
    result7 = parse_accept_language_with_supported(
        "en-US, fr-CA, fr-FR", 
        ["fr-FR", "en-US"]
    )
    print(f"\nTest 7: ('en-US, fr-CA, fr-FR', ['fr-FR', 'en-US'])")
    print(f"  Expected: ['en-US', 'fr-FR']")
    print(f"  Got:      {result7}")
    assert result7 == ["en-US", "fr-FR"], f"Failed: {result7}"
    print("  ✓ Passed")
    
    # Test 8: Only one match
    result8 = parse_accept_language_with_supported(
        "fr-CA, fr-FR", 
        ["en-US", "fr-FR"]
    )
    print(f"\nTest 8: ('fr-CA, fr-FR', ['en-US', 'fr-FR'])")
    print(f"  Expected: ['fr-FR']")
    print(f"  Got:      {result8}")
    assert result8 == ["fr-FR"], f"Failed: {result8}"
    print("  ✓ Passed")
    
    # Test 9: Single language
    result9 = parse_accept_language_with_supported(
        "en-US", 
        ["en-US", "fr-CA"]
    )
    print(f"\nTest 9: ('en-US', ['en-US', 'fr-CA'])")
    print(f"  Expected: ['en-US']")
    print(f"  Got:      {result9}")
    assert result9 == ["en-US"], f"Failed: {result9}"
    print("  ✓ Passed")
    
    # Test 10: No match
    result10 = parse_accept_language_with_supported(
        "de-DE", 
        ["en-US", "fr-FR"]
    )
    print(f"\nTest 10: ('de-DE', ['en-US', 'fr-FR'])")
    print(f"  Expected: []")
    print(f"  Got:      {result10}")
    assert result10 == [], f"Failed: {result10}"
    print("  ✓ Passed")
    
    # Test 11: Empty header
    result11 = parse_accept_language_with_supported("", ["en-US"])
    print(f"\nTest 11: ('', ['en-US']) (empty header)")
    print(f"  Expected: []")
    print(f"  Got:      {result11}")
    assert result11 == [], f"Failed: {result11}"
    print("  ✓ Passed")
    
    # Test 12: Empty supported list
    result12 = parse_accept_language_with_supported("en-US", [])
    print(f"\nTest 12: ('en-US', []) (no supported)")
    print(f"  Expected: []")
    print(f"  Got:      {result12}")
    assert result12 == [], f"Failed: {result12}"
    print("  ✓ Passed")
    
    print("\n" + "=" * 60)
    print("FOLLOW-UP: Wildcard Matching")
    print("=" * 60)
    
    wildcard_parser = AcceptLanguageWithWildcard()
    
    # Test 13: Partial match
    result13 = wildcard_parser.parse("en", ["en-US", "en-GB", "fr-FR"])
    print(f"\nTest 13: 'en' matches ['en-US', 'en-GB', 'fr-FR']")
    print(f"  Expected: ['en-US', 'en-GB']")
    print(f"  Got:      {result13}")
    assert "en-US" in result13 and "en-GB" in result13
    print("  ✓ Passed")
    
    print("\n" + "=" * 60)
    print("ALL TESTS PASSED! ✓")
    print("=" * 60)
