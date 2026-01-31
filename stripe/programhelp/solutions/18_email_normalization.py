"""
Stripe Interview: Email Normalization & Verification

Source: LeetCode 929 - Unique Email Addresses (Google interview classic)
        ⚠️ NOT from programhelp.net - This is a common string manipulation problem
        often associated with Google interviews, included here for completeness

Problem:
Check if two email addresses are equivalent under Stripe's normalization rules:
1. Ignore '.' in the local name (before @)
2. Ignore anything after '+' in the local name

Example:
    "stripe.test+payments@gmail.com" == "stripetest@gmail.com"  # True

Follow-ups:
1. Count unique emails in a list
2. Group emails by normalized form
3. Handle subdomain variations (plus.google.com vs gmail.com)

Time: 30-45 minutes
Focus: String manipulation, normalization rules, clean code

=============================================================================
TEST CASES
=============================================================================

Test 1: Basic equivalence with dots
    Email A: "test.email@gmail.com"
    Email B: "testemail@gmail.com"
    Output:  True (dots ignored)

Test 2: Equivalence with plus sign
    Email A: "test+spam@gmail.com"
    Email B: "test@gmail.com"
    Output:  True (+spam ignored)

Test 3: Combined dots and plus
    Email A: "stripe.test+payments@gmail.com"
    Email B: "stripetest@gmail.com"
    Output:  True

Test 4: Different local parts
    Email A: "user1@gmail.com"
    Email B: "user2@gmail.com"
    Output:  False

Test 5: Different domains
    Email A: "test@gmail.com"
    Email B: "test@yahoo.com"
    Output:  False

Test 6: Case sensitivity
    Email A: "Test@Gmail.com"
    Email B: "test@gmail.com"
    Output:  True (domains case-insensitive, local part?)

=============================================================================
FOLLOW-UP: Count Unique Emails
=============================================================================

Test 7: Count unique
    Input:  ["a.b@c.com", "ab@c.com", "a.b+x@c.com", "d@c.com"]
    Output: 2 (first three normalize to same, d is different)

Test 8: All unique
    Input:  ["a@b.com", "c@d.com", "e@f.com"]
    Output: 3

Test 9: All same
    Input:  ["a.b.c@x.com", "abc@x.com", "a+test@x.com"]
    Wait - these don't all normalize to same. Let me fix:
    Input:  ["a.b.c@x.com", "abc@x.com", "a.bc@x.com"]
    Output: 1

EDGE CASES:
- Empty email string
- No @ symbol (invalid)
- Multiple @ symbols (invalid)
- Empty local part (@domain.com)
- Empty domain (local@)
- Only dots in local part (dots removed = empty)
- Plus sign with nothing after it (test+@gmail.com)
- Dots in domain (should NOT be removed)
- Unicode characters in email
- Very long email addresses
- Subdomain handling (a@mail.google.com vs a@gmail.com)
"""

from dataclasses import dataclass
from typing import Optional
from collections import defaultdict


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class Email:
    """Parsed email with local and domain parts"""
    local: str
    domain: str
    original: str
    
    @property
    def normalized(self) -> str:
        """Get normalized email string"""
        return f"{self.local}@{self.domain}"
    
    def __eq__(self, other: 'Email') -> bool:
        """Compare by normalized form"""
        if not isinstance(other, Email):
            return False
        return self.normalized == other.normalized
    
    def __hash__(self) -> int:
        return hash(self.normalized)


# =============================================================================
# Part 1: Basic Email Normalization
# =============================================================================

class EmailNormalizer:
    """
    Normalizes email addresses according to rules:
    1. Remove '.' from local part
    2. Remove everything after '+' in local part
    3. Lowercase the domain (optional, but common)
    
    Design: Pure function approach for testability
    """
    
    @staticmethod
    def normalize(email: str) -> str:
        """
        Normalize an email address.
        
        Args:
            email: Raw email string
            
        Returns:
            Normalized email string
            
        Example:
            >>> normalize("Stripe.Test+payments@Gmail.com")
            "stripetest@gmail.com"
        """
        if "@" not in email:
            return email.lower()
        
        parts = email.split("@")
        if len(parts) != 2:
            return email.lower()
        
        local, domain = parts
        
        # Step 1: Remove everything after '+'
        plus_idx = local.find("+")
        if plus_idx != -1:
            local = local[:plus_idx]
        
        # Step 2: Remove all '.' from local part
        local = local.replace(".", "")
        
        # Step 3: Lowercase everything
        local = local.lower()
        domain = domain.lower()
        
        return f"{local}@{domain}"
    
    @staticmethod
    def parse(email: str) -> Email:
        """
        Parse email into structured Email object.
        
        Returns Email with original and normalized parts.
        """
        normalized = EmailNormalizer.normalize(email)
        
        if "@" in normalized:
            local, domain = normalized.split("@", 1)
        else:
            local, domain = normalized, ""
        
        return Email(local=local, domain=domain, original=email)


def are_same_email(email1: str, email2: str) -> bool:
    """
    Check if two emails are equivalent after normalization.
    
    Example:
        >>> are_same_email("stripe.test+payments@gmail.com", "stripetest@gmail.com")
        True
    """
    normalizer = EmailNormalizer()
    return normalizer.normalize(email1) == normalizer.normalize(email2)


def solve_part1(email1: str, email2: str) -> bool:
    """
    Part 1: Check email equivalence
    
    Example:
        Input: "stripe.test+payments@gmail.com", "stripetest@gmail.com"
        Output: True
    """
    return are_same_email(email1, email2)


# =============================================================================
# Part 2: Count Unique Emails
# =============================================================================

def count_unique_emails(emails: list[str]) -> int:
    """
    Count unique emails after normalization.
    
    Args:
        emails: List of email strings
        
    Returns:
        Number of unique normalized emails
        
    Example:
        >>> count_unique_emails([
        ...     "test.email+alex@gmail.com",
        ...     "test.e.mail+bob@gmail.com",
        ...     "testemail+david@gmail.com"
        ... ])
        1  # All normalize to "testemail@gmail.com"
    """
    normalizer = EmailNormalizer()
    normalized_set = set()
    
    for email in emails:
        normalized_set.add(normalizer.normalize(email))
    
    return len(normalized_set)


def solve_part2(emails: list[str]) -> int:
    """
    Part 2: Count unique emails
    
    LeetCode 929: Unique Email Addresses
    """
    return count_unique_emails(emails)


# =============================================================================
# Part 3: Group Emails by Normalized Form
# =============================================================================

def group_emails(emails: list[str]) -> dict[str, list[str]]:
    """
    Group emails by their normalized form.
    
    Args:
        emails: List of email strings
        
    Returns:
        Dict mapping normalized email to list of original emails
        
    Example:
        >>> group_emails([
        ...     "test.email@gmail.com",
        ...     "test+work@gmail.com",
        ...     "other@company.com"
        ... ])
        {
            "testemail@gmail.com": ["test.email@gmail.com", "test+work@gmail.com"],
            "other@company.com": ["other@company.com"]
        }
    """
    normalizer = EmailNormalizer()
    groups: dict[str, list[str]] = defaultdict(list)
    
    for email in emails:
        normalized = normalizer.normalize(email)
        groups[normalized].append(email)
    
    return dict(groups)


def solve_part3(emails: list[str]) -> dict[str, list[str]]:
    """Part 3: Group emails by normalized form"""
    return group_emails(emails)


# =============================================================================
# Part 4: Advanced - Domain Aliasing
# =============================================================================

class AdvancedEmailNormalizer:
    """
    Extended normalizer with domain aliasing.
    
    Some email providers have multiple domains that are equivalent:
    - googlemail.com == gmail.com
    - plus.google.com == gmail.com (subdomain routing)
    """
    
    # Domain aliases - map aliases to canonical domain
    DOMAIN_ALIASES = {
        "googlemail.com": "gmail.com",
        "google.com": "gmail.com",
    }
    
    # Domains where '.' is significant (not ignored)
    DOT_SIGNIFICANT_DOMAINS = {
        "outlook.com",
        "hotmail.com",
        "yahoo.com",
    }
    
    def __init__(
        self, 
        use_domain_aliases: bool = True,
        dot_matters_everywhere: bool = False
    ):
        self.use_domain_aliases = use_domain_aliases
        self.dot_matters_everywhere = dot_matters_everywhere
    
    def normalize(self, email: str) -> str:
        """
        Normalize with advanced rules.
        
        Args:
            email: Raw email string
            
        Returns:
            Normalized email string
        """
        if "@" not in email:
            return email.lower()
        
        parts = email.split("@")
        if len(parts) != 2:
            return email.lower()
        
        local, domain = parts
        domain = domain.lower()
        
        # Apply domain aliasing
        if self.use_domain_aliases and domain in self.DOMAIN_ALIASES:
            domain = self.DOMAIN_ALIASES[domain]
        
        # Handle '+' - always remove suffix
        plus_idx = local.find("+")
        if plus_idx != -1:
            local = local[:plus_idx]
        
        # Handle '.' - depends on domain
        if not self.dot_matters_everywhere:
            if domain not in self.DOT_SIGNIFICANT_DOMAINS:
                local = local.replace(".", "")
        
        local = local.lower()
        
        return f"{local}@{domain}"
    
    def are_equivalent(self, email1: str, email2: str) -> bool:
        """Check if two emails are equivalent"""
        return self.normalize(email1) == self.normalize(email2)


def solve_part4(
    email1: str, 
    email2: str, 
    use_domain_aliases: bool = True
) -> bool:
    """
    Part 4: Advanced email equivalence with domain aliasing
    
    Example:
        Input: "test@googlemail.com", "test@gmail.com"
        Output: True (with domain aliases enabled)
    """
    normalizer = AdvancedEmailNormalizer(use_domain_aliases=use_domain_aliases)
    return normalizer.are_equivalent(email1, email2)


# =============================================================================
# Test Cases with Edge Cases
# =============================================================================

def run_tests():
    """Comprehensive test suite"""
    print("=" * 70)
    print("PART 1: Basic Email Normalization")
    print("=" * 70)
    
    # Test 1: Example from problem
    email1 = "stripe.test+payments@gmail.com"
    email2 = "stripetest@gmail.com"
    result1 = solve_part1(email1, email2)
    print(f"Test 1 - Basic match:")
    print(f"  '{email1}' == '{email2}': {result1}")
    assert result1 is True, f"Expected True"
    print("✓ Passed")
    
    # Test 2: Different emails
    email3 = "alice@gmail.com"
    email4 = "bob@gmail.com"
    result2 = solve_part1(email3, email4)
    print(f"\nTest 2 - Different users: {result2}")
    assert result2 is False, f"Expected False"
    print("✓ Passed")
    
    # Test 3: Multiple dots
    email5 = "a.b.c.d@gmail.com"
    email6 = "abcd@gmail.com"
    result3 = solve_part1(email5, email6)
    print(f"\nTest 3 - Multiple dots: '{email5}' == '{email6}': {result3}")
    assert result3 is True
    print("✓ Passed")
    
    # Test 4: Plus with complex suffix
    email7 = "test+filter1+filter2@gmail.com"
    email8 = "test@gmail.com"
    result4 = solve_part1(email7, email8)
    print(f"\nTest 4 - Multiple plus signs: {result4}")
    assert result4 is True  # Only first + matters
    print("✓ Passed")
    
    # Test 5: Case insensitivity
    email9 = "TEST@GMAIL.COM"
    email10 = "test@gmail.com"
    result5 = solve_part1(email9, email10)
    print(f"\nTest 5 - Case insensitive: '{email9}' == '{email10}': {result5}")
    assert result5 is True
    print("✓ Passed")
    
    # Test 6: Different domains
    email11 = "test@gmail.com"
    email12 = "test@yahoo.com"
    result6 = solve_part1(email11, email12)
    print(f"\nTest 6 - Different domains: {result6}")
    assert result6 is False
    print("✓ Passed")
    
    # Test 7: Empty local part (edge case)
    email13 = "+only@gmail.com"
    email14 = "@gmail.com"
    result7 = solve_part1(email13, email14)
    print(f"\nTest 7 - Empty local after +: '{email13}' == '{email14}': {result7}")
    assert result7 is True  # Both become empty local
    print("✓ Passed")
    
    # Test 8: Dots in domain (should NOT be removed)
    email15 = "test@mail.google.com"
    email16 = "test@mailgooglecom"
    result8 = solve_part1(email15, email16)
    print(f"\nTest 8 - Dots in domain preserved: {result8}")
    assert result8 is False  # Domain dots matter
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("PART 2: Count Unique Emails")
    print("=" * 70)
    
    # Test 9: LeetCode example
    emails_lc = [
        "test.email+alex@leetcode.com",
        "test.e.mail+bob.cathy@leetcode.com",
        "testemail+david@lee.tcode.com"
    ]
    result9 = solve_part2(emails_lc)
    print(f"\nTest 9 - LeetCode example: {result9}")
    assert result9 == 2  # 2 unique: testemail@leetcode.com, testemail@lee.tcode.com
    print("✓ Passed")
    
    # Test 10: All same
    emails_same = [
        "test.email@gmail.com",
        "test.e.mail@gmail.com",
        "testemail+filter@gmail.com"
    ]
    result10 = solve_part2(emails_same)
    print(f"\nTest 10 - All same: {result10}")
    assert result10 == 1
    print("✓ Passed")
    
    # Test 11: All different
    emails_diff = [
        "alice@gmail.com",
        "bob@gmail.com",
        "charlie@yahoo.com"
    ]
    result11 = solve_part2(emails_diff)
    print(f"\nTest 11 - All different: {result11}")
    assert result11 == 3
    print("✓ Passed")
    
    # Test 12: Empty list
    result12 = solve_part2([])
    print(f"\nTest 12 - Empty list: {result12}")
    assert result12 == 0
    print("✓ Passed")
    
    # Test 13: Single email
    result13 = solve_part2(["only@email.com"])
    print(f"\nTest 13 - Single email: {result13}")
    assert result13 == 1
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("PART 3: Group Emails")
    print("=" * 70)
    
    # Test 14: Grouping
    emails_group = [
        "user.name@gmail.com",
        "username+work@gmail.com",
        "user.n.a.m.e+personal@gmail.com",
        "other@company.com"
    ]
    result14 = solve_part3(emails_group)
    print(f"\nTest 14 - Grouping:")
    for normalized, originals in result14.items():
        print(f"  {normalized}: {originals}")
    assert len(result14["username@gmail.com"]) == 3
    assert len(result14["other@company.com"]) == 1
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("PART 4: Advanced Domain Aliasing")
    print("=" * 70)
    
    # Test 15: Google domain aliases
    email17 = "test@googlemail.com"
    email18 = "test@gmail.com"
    result15 = solve_part4(email17, email18, use_domain_aliases=True)
    print(f"\nTest 15 - Google aliases (enabled): {result15}")
    assert result15 is True
    print("✓ Passed")
    
    # Test 16: Aliases disabled
    result16 = solve_part4(email17, email18, use_domain_aliases=False)
    print(f"\nTest 16 - Google aliases (disabled): {result16}")
    assert result16 is False
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("EDGE CASE TESTS")
    print("=" * 70)
    
    # Test 17: Only dots in local
    email19 = "....@gmail.com"
    email20 = "@gmail.com"
    result17 = solve_part1(email19, email20)
    print(f"\nTest 17 - Only dots: '{email19}' == '{email20}': {result17}")
    assert result17 is True
    print("✓ Passed")
    
    # Test 18: Plus at start
    email21 = "+suffix@gmail.com"
    email22 = "@gmail.com"
    result18 = solve_part1(email21, email22)
    print(f"\nTest 18 - Plus at start: {result18}")
    assert result18 is True
    print("✓ Passed")
    
    # Test 19: International characters (edge case - might fail)
    email23 = "üser@example.com"
    normalized = EmailNormalizer.normalize(email23)
    print(f"\nTest 19 - International: '{email23}' -> '{normalized}'")
    print("✓ Handled (behavior may vary)")
    
    # Test 20: Very long email
    long_local = "a" * 64
    long_email = f"{long_local}@example.com"
    normalized = EmailNormalizer.normalize(long_email)
    print(f"\nTest 20 - Long email ({len(long_email)} chars): normalized")
    assert len(normalized) == len(long_email)
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("All tests passed! ✓")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()

