"""
Stripe Interview: HTTP Header Parser

Problem A: General HTTP Header Parser
Given a raw HTTP Request string, parse out the headers and handle:
- Duplicate keys
- Case sensitivity
- Malformed inputs
- Blank lines

Problem B: Accept-Language Header Parser (specific case)
Parse "Accept-Language: en-US,en;q=0.8,fr;q=0.9,de;q=0.7"
Return languages ordered by quality value (q). Default q=1.0 if missing.
Break ties by order of appearance.

Time: 30-40 minutes
Focus: String parsing, edge cases, robustness, testability

=============================================================================
TEST CASES - Problem A (HTTP Header Parser)
=============================================================================

Test 1: Standard HTTP request
    Input:  "GET /path HTTP/1.1\\r\\n"
            "Host: example.com\\r\\n"
            "Content-Type: application/json\\r\\n"
            "\\r\\n"
    Output: {"Host": "example.com", "Content-Type": "application/json"}

Test 2: Duplicate headers (should combine or last-wins)
    Input:  "Cookie: session=abc\\r\\n"
            "Cookie: user=123\\r\\n"
    Output: {"Cookie": ["session=abc", "user=123"]} OR last-wins

Test 3: Case insensitive header names
    Input:  "content-type: text/html\\r\\n"
            "CONTENT-TYPE: application/json\\r\\n"
    Output: Headers should be treated as same key

Test 4: Header with colon in value
    Input:  "Date: Mon, 01 Jan 2024 12:00:00 GMT\\r\\n"
    Output: {"Date": "Mon, 01 Jan 2024 12:00:00 GMT"}

Test 5: Malformed header (no colon)
    Input:  "InvalidHeader\\r\\n"
    Output: Skip or error handling

=============================================================================
TEST CASES - Problem B (Accept-Language Parser)
=============================================================================

Test 1: Standard with quality values
    Input:  "Accept-Language: en-US,en;q=0.8,fr;q=0.9,de;q=0.7"
    Output: ["en-US", "fr", "en", "de"]  # sorted by q desc, default q=1.0

Test 2: No quality values (all default to 1.0)
    Input:  "Accept-Language: en,fr,de"
    Output: ["en", "fr", "de"]  # preserve order

Test 3: All same quality (preserve order)
    Input:  "Accept-Language: en;q=0.5,fr;q=0.5,de;q=0.5"
    Output: ["en", "fr", "de"]  # first-come order

Test 4: Mixed with and without quality
    Input:  "Accept-Language: de;q=0.8,en-US,fr;q=0.9"
    Output: ["en-US", "fr", "de"]  # en-US has q=1.0

EDGE CASES:
- Empty header value → return []
- Whitespace around language tags → trim
- Invalid q value (not a number) → handle gracefully
- q value out of range (q>1 or q<0) → clamp or reject
- Single language in list
- Language tag with region code (en-US vs en)
- Very long Accept-Language header (100+ languages)
- Extra semicolons or commas
"""

from dataclasses import dataclass, field
from typing import Optional
from collections import OrderedDict
import re


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class Header:
    """Represents a single HTTP header"""
    name: str
    value: str
    original_name: str  # Preserve original casing
    
    def __str__(self) -> str:
        return f"{self.original_name}: {self.value}"


@dataclass
class ParsedRequest:
    """Represents a parsed HTTP request"""
    method: str
    path: str
    http_version: str
    headers: dict[str, list[str]]  # name (lowercase) -> list of values
    body: str
    
    def get_header(self, name: str) -> Optional[str]:
        """Get first value of a header (case-insensitive)"""
        values = self.headers.get(name.lower())
        return values[0] if values else None
    
    def get_all_headers(self, name: str) -> list[str]:
        """Get all values of a header (for duplicates)"""
        return self.headers.get(name.lower(), [])


@dataclass
class Language:
    """Represents a language preference from Accept-Language"""
    code: str
    quality: float
    order: int  # Original order for tie-breaking
    
    def __lt__(self, other: 'Language') -> bool:
        # Higher quality first, then earlier order
        if self.quality != other.quality:
            return self.quality > other.quality
        return self.order < other.order


# =============================================================================
# Part A: General HTTP Header Parser
# =============================================================================

class HTTPHeaderParser:
    """
    Parses HTTP request headers.
    
    Features:
    - Case-insensitive header names (per RFC 2616)
    - Support for duplicate headers (stored as list)
    - Handles malformed input gracefully
    - Preserves header value whitespace
    
    Design:
    - Stateless parser (functional style)
    - Returns structured result object
    - Easy to extend for specific header parsing
    """
    
    # HTTP/1.1 line ending
    CRLF = "\r\n"
    LF = "\n"
    
    def parse(self, raw_request: str) -> ParsedRequest:
        """
        Parse raw HTTP request string.
        
        Args:
            raw_request: Full HTTP request as string
            
        Returns:
            ParsedRequest with method, path, headers, body
        """
        # Normalize line endings
        normalized = raw_request.replace(self.CRLF, self.LF)
        
        # Split into lines
        lines = normalized.split(self.LF)
        
        if not lines:
            return ParsedRequest("", "", "", {}, "")
        
        # Parse request line
        method, path, version = self._parse_request_line(lines[0])
        
        # Parse headers (until blank line)
        headers = OrderedDict()
        body_start = 1
        
        for i, line in enumerate(lines[1:], start=1):
            if not line.strip():
                # Blank line - end of headers
                body_start = i + 1
                break
            
            header = self._parse_header_line(line)
            if header:
                name_lower = header.name.lower()
                if name_lower not in headers:
                    headers[name_lower] = []
                headers[name_lower].append(header.value)
        
        # Everything after blank line is body
        body = self.LF.join(lines[body_start:]) if body_start < len(lines) else ""
        
        return ParsedRequest(
            method=method,
            path=path,
            http_version=version,
            headers=dict(headers),
            body=body.strip()
        )
    
    def _parse_request_line(self, line: str) -> tuple[str, str, str]:
        """Parse the first line: GET /path HTTP/1.1"""
        parts = line.strip().split(' ')
        
        if len(parts) >= 3:
            return parts[0], parts[1], ' '.join(parts[2:])
        elif len(parts) == 2:
            return parts[0], parts[1], ""
        elif len(parts) == 1:
            return parts[0], "", ""
        else:
            return "", "", ""
    
    def _parse_header_line(self, line: str) -> Optional[Header]:
        """
        Parse a single header line.
        
        Format: Header-Name: Header Value
        
        Handles:
        - Missing colon (returns None)
        - Empty value
        - Leading/trailing whitespace in value
        """
        colon_idx = line.find(':')
        
        if colon_idx == -1:
            # No colon - malformed header, skip
            return None
        
        name = line[:colon_idx].strip()
        value = line[colon_idx + 1:].strip()
        
        if not name:
            # Empty header name - malformed
            return None
        
        return Header(
            name=name.lower(),
            value=value,
            original_name=name
        )
    
    def parse_headers_only(self, header_string: str) -> dict[str, list[str]]:
        """
        Parse just headers (no request line).
        
        Useful for parsing header blocks from other contexts.
        """
        lines = header_string.replace(self.CRLF, self.LF).split(self.LF)
        headers = OrderedDict()
        
        for line in lines:
            if not line.strip():
                continue
            
            header = self._parse_header_line(line)
            if header:
                name_lower = header.name.lower()
                if name_lower not in headers:
                    headers[name_lower] = []
                headers[name_lower].append(header.value)
        
        return dict(headers)


# =============================================================================
# Part B: Accept-Language Parser
# =============================================================================

class AcceptLanguageParser:
    """
    Parses Accept-Language header values.
    
    Format: en-US,en;q=0.8,fr;q=0.9,de;q=0.7
    
    Rules:
    - If q is missing, defaults to 1.0
    - Higher q = higher priority
    - Ties broken by order of appearance
    
    Returns languages sorted by priority.
    """
    
    DEFAULT_QUALITY = 1.0
    
    def parse(self, header_value: str) -> list[str]:
        """
        Parse Accept-Language header value.
        
        Args:
            header_value: e.g., "en-US,en;q=0.8,fr;q=0.9"
            
        Returns:
            List of language codes sorted by quality (descending)
        """
        if not header_value or not header_value.strip():
            return []
        
        languages = []
        parts = header_value.split(',')
        
        for order, part in enumerate(parts):
            lang = self._parse_language_part(part.strip(), order)
            if lang:
                languages.append(lang)
        
        # Sort by quality (desc), then by order (asc)
        languages.sort()
        
        return [lang.code for lang in languages]
    
    def _parse_language_part(self, part: str, order: int) -> Optional[Language]:
        """
        Parse a single language entry.
        
        Format: "en-US" or "en;q=0.8"
        """
        if not part:
            return None
        
        # Split by semicolon
        segments = part.split(';')
        code = segments[0].strip()
        
        if not code:
            return None
        
        # Parse quality factor
        quality = self.DEFAULT_QUALITY
        
        for segment in segments[1:]:
            segment = segment.strip()
            if segment.startswith('q='):
                try:
                    quality = float(segment[2:])
                    # Clamp to valid range
                    quality = max(0.0, min(1.0, quality))
                except ValueError:
                    pass  # Keep default quality
        
        return Language(code=code, quality=quality, order=order)
    
    def parse_with_details(self, header_value: str) -> list[Language]:
        """Parse and return full Language objects with quality info"""
        if not header_value:
            return []
        
        languages = []
        parts = header_value.split(',')
        
        for order, part in enumerate(parts):
            lang = self._parse_language_part(part.strip(), order)
            if lang:
                languages.append(lang)
        
        languages.sort()
        return languages


# =============================================================================
# Combined: Full HTTP Parser with Accept-Language Support
# =============================================================================

class FullHTTPParser:
    """
    Complete HTTP parser with specialized header parsing.
    
    Combines general header parsing with specific parsers
    for complex headers like Accept-Language, Cookie, etc.
    """
    
    def __init__(self):
        self.header_parser = HTTPHeaderParser()
        self.accept_lang_parser = AcceptLanguageParser()
    
    def parse(self, raw_request: str) -> ParsedRequest:
        """Parse full HTTP request"""
        return self.header_parser.parse(raw_request)
    
    def get_preferred_languages(self, request: ParsedRequest) -> list[str]:
        """Extract and sort languages from Accept-Language header"""
        accept_lang = request.get_header("Accept-Language")
        if not accept_lang:
            return []
        return self.accept_lang_parser.parse(accept_lang)
    
    def get_content_type(self, request: ParsedRequest) -> Optional[str]:
        """Extract Content-Type (common need)"""
        return request.get_header("Content-Type")


# =============================================================================
# Convenience Functions
# =============================================================================

def parse_http_headers(raw_request: str) -> dict[str, list[str]]:
    """
    Simple function to parse HTTP headers.
    
    Returns:
        Dict mapping header names (lowercase) to list of values
    """
    parser = HTTPHeaderParser()
    result = parser.parse(raw_request)
    return result.headers


def parse_accept_language(header_value: str) -> list[str]:
    """
    Parse Accept-Language header and return sorted languages.
    
    Example:
        Input: "en-US,en;q=0.8,fr;q=0.9,de;q=0.7"
        Output: ["en-US", "fr", "en", "de"]
    """
    parser = AcceptLanguageParser()
    return parser.parse(header_value)


# =============================================================================
# Follow-up: Cookie Parser
# =============================================================================

class CookieParser:
    """
    Parses Cookie header values.
    
    Format: "name1=value1; name2=value2"
    """
    
    def parse(self, cookie_string: str) -> dict[str, str]:
        """Parse cookie string into dict"""
        cookies = {}
        
        if not cookie_string:
            return cookies
        
        pairs = cookie_string.split(';')
        for pair in pairs:
            pair = pair.strip()
            if '=' in pair:
                key, value = pair.split('=', 1)
                cookies[key.strip()] = value.strip()
        
        return cookies


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("HTTP HEADER PARSER TESTS")
    print("=" * 60)
    
    # Test 1: Basic HTTP request parsing
    print("\n--- Test 1: Basic Request Parsing ---")
    
    raw_request = """GET /api/users HTTP/1.1
Host: api.stripe.com
Accept: application/json
Content-Type: application/json
Authorization: Bearer token123

{"name": "test"}"""
    
    parser = HTTPHeaderParser()
    result = parser.parse(raw_request)
    
    print(f"Method: {result.method}")
    print(f"Path: {result.path}")
    print(f"Version: {result.http_version}")
    print(f"Headers: {result.headers}")
    print(f"Body: {result.body}")
    
    assert result.method == "GET"
    assert result.path == "/api/users"
    assert result.get_header("host") == "api.stripe.com"
    assert result.get_header("HOST") == "api.stripe.com"  # Case insensitive
    print("✓ Basic parsing passed")
    
    # Test 2: Duplicate headers
    print("\n--- Test 2: Duplicate Headers ---")
    
    raw_with_dupes = """GET / HTTP/1.1
Set-Cookie: session=abc123
Set-Cookie: user=john
Accept: text/html"""
    
    result2 = parser.parse(raw_with_dupes)
    cookies = result2.get_all_headers("Set-Cookie")
    print(f"All Set-Cookie values: {cookies}")
    
    assert len(cookies) == 2
    assert "session=abc123" in cookies
    assert "user=john" in cookies
    print("✓ Duplicate headers handled")
    
    # Test 3: Malformed input
    print("\n--- Test 3: Malformed Input ---")
    
    malformed = """GET /path HTTP/1.1
Good-Header: value
BadHeaderNoColon
Another: valid
: EmptyName
"""
    
    result3 = parser.parse(malformed)
    print(f"Parsed headers: {result3.headers}")
    
    assert "good-header" in result3.headers
    assert "another" in result3.headers
    # BadHeaderNoColon and :EmptyName should be skipped
    print("✓ Malformed headers handled gracefully")
    
    # Test 4: Accept-Language parsing
    print("\n--- Test 4: Accept-Language Parsing ---")
    
    accept_lang = "en-US,en;q=0.8,fr;q=0.9,de;q=0.7"
    languages = parse_accept_language(accept_lang)
    
    print(f"Input: {accept_lang}")
    print(f"Sorted languages: {languages}")
    
    assert languages == ["en-US", "fr", "en", "de"], f"Got {languages}"
    print("✓ Accept-Language parsing passed")
    
    # Test 5: Accept-Language edge cases
    print("\n--- Test 5: Accept-Language Edge Cases ---")
    
    # Missing q defaults to 1.0
    result_a = parse_accept_language("en,fr;q=0.9")
    print(f"Missing q: {result_a}")
    assert result_a[0] == "en"  # en has q=1.0
    
    # Equal quality - order matters
    result_b = parse_accept_language("fr;q=0.8,de;q=0.8")
    print(f"Equal quality: {result_b}")
    assert result_b == ["fr", "de"]  # fr comes first
    
    # Empty/whitespace
    result_c = parse_accept_language("")
    print(f"Empty input: {result_c}")
    assert result_c == []
    
    result_d = parse_accept_language("   ")
    assert result_d == []
    
    print("✓ Edge cases handled")
    
    # Test 6: Accept-Language with details
    print("\n--- Test 6: Accept-Language Details ---")
    
    al_parser = AcceptLanguageParser()
    details = al_parser.parse_with_details("en-US,en;q=0.8,fr;q=0.9,*;q=0.1")
    
    for lang in details:
        print(f"  {lang.code}: q={lang.quality}")
    
    # Test 7: Cookie parsing
    print("\n--- Test 7: Cookie Parsing ---")
    
    cookie_parser = CookieParser()
    cookies = cookie_parser.parse("session=abc123; user=john; theme=dark")
    
    print(f"Parsed cookies: {cookies}")
    assert cookies["session"] == "abc123"
    assert cookies["user"] == "john"
    assert cookies["theme"] == "dark"
    print("✓ Cookie parsing passed")
    
    # Test 8: Full integration
    print("\n--- Test 8: Full Integration ---")
    
    full_request = """GET /page HTTP/1.1
Host: example.com
Accept-Language: es-ES,es;q=0.9,en;q=0.8
Cookie: session=xyz; user=alice

body content"""
    
    full_parser = FullHTTPParser()
    parsed = full_parser.parse(full_request)
    languages = full_parser.get_preferred_languages(parsed)
    
    print(f"Preferred languages: {languages}")
    assert languages == ["es-ES", "es", "en"]
    
    cookie_header = parsed.get_header("Cookie")
    if cookie_header:
        cookies = CookieParser().parse(cookie_header)
        print(f"Cookies: {cookies}")
    
    print("✓ Integration test passed")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

