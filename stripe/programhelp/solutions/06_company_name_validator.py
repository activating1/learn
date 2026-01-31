"""
Stripe Interview: Atlas Company Name Validator

Source: https://programhelp.net/en/oa/stripe-oa-interview-questions-experience/

Problem:
Given a company name string, determine whether it is valid according to Stripe's rules.

Rules:
- The name must not contain special characters (only letters, numbers, and spaces allowed)
- Length should be between 2 and 50 characters
- The name must not appear in a given blacklist of forbidden names

Return "valid" if the name passes all checks, otherwise "invalid".

Time: 20-30 minutes
Focus: Input validation, clean code, comprehensive edge case handling

=============================================================================
TEST CASES
=============================================================================

Example 1 - Valid Name:
    Input: "Stripe Inc", blacklist=["Test Corp"]
    Output: "valid"

Example 2 - Contains Special Characters:
    Input: "Stripe@Inc!"
    Output: "invalid"  # @ and ! not allowed

Example 3 - In Blacklist:
    Input: "Forbidden Corp", blacklist=["Forbidden Corp"]
    Output: "invalid"

Example 4 - Too Short:
    Input: "A"
    Output: "invalid"  # Less than 2 characters

Example 5 - Too Long:
    Input: "A" * 51
    Output: "invalid"  # More than 50 characters

Example 6 - Numbers Allowed:
    Input: "Company123"
    Output: "valid"  # Numbers are OK

=============================================================================
EDGE CASES
=============================================================================

1. Exactly 2 Characters:
    Input: "AB"
    Output: "valid"  # Minimum boundary

2. Exactly 50 Characters:
    Input: "A" * 50
    Output: "valid"  # Maximum boundary

3. Only Spaces:
    Input: "   "
    Output: Consider: Valid (spaces allowed) or invalid (no content)?

4. Leading/Trailing Spaces:
    Input: "  Stripe Inc  "
    Output: "valid" or trim first?

5. Empty String:
    Input: ""
    Output: "invalid"  # 0 < 2

6. Unicode Characters:
    Input: "Stripe™ Inc" or "Café Corp"
    Output: "invalid" (only ASCII letters) or "valid" (all Unicode letters)?

7. Case-Sensitive Blacklist:
    Input: "forbidden corp", blacklist=["Forbidden Corp"]
    Output: Consider: Case-insensitive matching?

8. Blacklist with Patterns:
    Input: blacklist=["*Corp", "Test*"]
    Output: Consider: Wildcard matching support?

9. Null/None Input:
    Input: None
    Output: "invalid" or raise error

10. Tab and Newline:
    Input: "Stripe\\tInc" or "Stripe\\nInc"
    Output: "invalid"  # Only space, not other whitespace
"""

import re
from dataclasses import dataclass
from typing import Optional
from enum import Enum


# =============================================================================
# Domain Models
# =============================================================================

class ValidationResult(Enum):
    VALID = "valid"
    INVALID = "invalid"


@dataclass
class ValidationError:
    """Detailed validation error for debugging/logging"""
    field: str
    message: str
    value: Optional[str] = None


class ValidationRule:
    """
    Base class for validation rules.
    
    Design Pattern: Strategy Pattern
    Each rule is a separate strategy that can be composed.
    """
    
    def validate(self, name: str) -> Optional[ValidationError]:
        """
        Validate the name.
        
        Returns:
            None if valid, ValidationError if invalid
        """
        raise NotImplementedError


# =============================================================================
# Validation Rules
# =============================================================================

class LengthRule(ValidationRule):
    """Validates name length is within bounds"""
    
    def __init__(self, min_length: int = 2, max_length: int = 50):
        self.min_length = min_length
        self.max_length = max_length
    
    def validate(self, name: str) -> Optional[ValidationError]:
        if len(name) < self.min_length:
            return ValidationError(
                field="name",
                message=f"Name must be at least {self.min_length} characters",
                value=name
            )
        if len(name) > self.max_length:
            return ValidationError(
                field="name",
                message=f"Name must be at most {self.max_length} characters",
                value=name
            )
        return None


class CharacterRule(ValidationRule):
    """Validates name contains only allowed characters"""
    
    # Only letters, numbers, and spaces
    ALLOWED_PATTERN = re.compile(r'^[a-zA-Z0-9 ]+$')
    
    def validate(self, name: str) -> Optional[ValidationError]:
        if not self.ALLOWED_PATTERN.match(name):
            return ValidationError(
                field="name",
                message="Name can only contain letters, numbers, and spaces",
                value=name
            )
        return None


class BlacklistRule(ValidationRule):
    """Validates name is not in blacklist"""
    
    def __init__(self, blacklist: set[str], case_sensitive: bool = False):
        self.case_sensitive = case_sensitive
        if case_sensitive:
            self.blacklist = blacklist
        else:
            self.blacklist = {name.lower() for name in blacklist}
    
    def validate(self, name: str) -> Optional[ValidationError]:
        check_name = name if self.case_sensitive else name.lower()
        if check_name in self.blacklist:
            return ValidationError(
                field="name",
                message="Name is in the forbidden list",
                value=name
            )
        return None


class NotEmptyRule(ValidationRule):
    """Validates name is not empty or whitespace only"""
    
    def validate(self, name: str) -> Optional[ValidationError]:
        if not name or not name.strip():
            return ValidationError(
                field="name",
                message="Name cannot be empty or whitespace only",
                value=name
            )
        return None


class NoLeadingTrailingSpaceRule(ValidationRule):
    """Validates name doesn't have leading/trailing spaces"""
    
    def validate(self, name: str) -> Optional[ValidationError]:
        if name != name.strip():
            return ValidationError(
                field="name",
                message="Name cannot have leading or trailing spaces",
                value=name
            )
        return None


class NoConsecutiveSpacesRule(ValidationRule):
    """Validates name doesn't have consecutive spaces"""
    
    def validate(self, name: str) -> Optional[ValidationError]:
        if "  " in name:
            return ValidationError(
                field="name",
                message="Name cannot have consecutive spaces",
                value=name
            )
        return None


# =============================================================================
# Main Validator
# =============================================================================

class CompanyNameValidator:
    """
    Validates company names according to Stripe's Atlas rules.
    
    Design:
    - Composable validation rules
    - Early exit on first failure (or collect all errors)
    - Easy to extend with new rules
    """
    
    def __init__(
        self, 
        blacklist: set[str] = None,
        min_length: int = 2,
        max_length: int = 50,
        case_sensitive_blacklist: bool = False
    ):
        self.rules: list[ValidationRule] = [
            NotEmptyRule(),
            LengthRule(min_length, max_length),
            CharacterRule(),
            NoLeadingTrailingSpaceRule(),
            NoConsecutiveSpacesRule(),
        ]
        
        if blacklist:
            self.rules.append(BlacklistRule(blacklist, case_sensitive_blacklist))
    
    def validate(self, name: str) -> ValidationResult:
        """
        Validate company name.
        
        Returns:
            ValidationResult.VALID or ValidationResult.INVALID
        """
        for rule in self.rules:
            error = rule.validate(name)
            if error:
                return ValidationResult.INVALID
        return ValidationResult.VALID
    
    def validate_with_errors(self, name: str) -> tuple[ValidationResult, list[ValidationError]]:
        """
        Validate and return all errors (not just first).
        
        Useful for showing all validation issues at once.
        """
        errors = []
        for rule in self.rules:
            error = rule.validate(name)
            if error:
                errors.append(error)
        
        result = ValidationResult.INVALID if errors else ValidationResult.VALID
        return result, errors


# =============================================================================
# Simple Function Interface
# =============================================================================

def check_company_name(name: str, blacklist: set[str] = None) -> str:
    """
    Main function to validate company name.
    
    Args:
        name: Company name to validate
        blacklist: Set of forbidden names
        
    Returns:
        "valid" or "invalid"
    """
    validator = CompanyNameValidator(blacklist=blacklist or set())
    result = validator.validate(name)
    return result.value


# =============================================================================
# Extended: Batch Validation
# =============================================================================

@dataclass
class CompanyValidationResult:
    """Result for a single company validation"""
    name: str
    is_valid: bool
    errors: list[str]


class BatchValidator:
    """
    Validates multiple company names efficiently.
    
    Useful for bulk imports or data migration.
    """
    
    def __init__(self, blacklist: set[str] = None):
        self.validator = CompanyNameValidator(blacklist=blacklist or set())
    
    def validate_batch(self, names: list[str]) -> list[CompanyValidationResult]:
        """Validate a batch of company names"""
        results = []
        
        for name in names:
            result, errors = self.validator.validate_with_errors(name)
            results.append(CompanyValidationResult(
                name=name,
                is_valid=(result == ValidationResult.VALID),
                errors=[e.message for e in errors]
            ))
        
        return results
    
    def filter_valid(self, names: list[str]) -> list[str]:
        """Return only valid names from the list"""
        return [
            name for name in names
            if self.validator.validate(name) == ValidationResult.VALID
        ]


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("COMPANY NAME VALIDATION TESTS")
    print("=" * 60)
    
    blacklist = {"Stripe", "Google", "Meta", "Test Company"}
    
    # Valid cases
    valid_cases = [
        "Acme Corporation",
        "ABC123",
        "My Company",
        "A1",  # Minimum length
        "A" * 50,  # Maximum length
        "Tech Solutions 2024",
    ]
    
    print("\n--- Valid Names ---")
    for name in valid_cases:
        result = check_company_name(name, blacklist)
        status = "✓" if result == "valid" else "✗"
        print(f"{status} '{name}' -> {result}")
        assert result == "valid", f"Expected valid for '{name}'"
    
    # Invalid cases
    invalid_cases = [
        ("", "Empty string"),
        ("A", "Too short"),
        ("A" * 51, "Too long"),
        ("Test@Company", "Special character @"),
        ("Hello!", "Special character !"),
        ("Company-Name", "Contains hyphen"),
        ("Stripe", "In blacklist"),
        ("  Leading", "Leading space"),
        ("Trailing  ", "Trailing space"),
        ("Double  Space", "Consecutive spaces"),
        ("   ", "Only whitespace"),
    ]
    
    print("\n--- Invalid Names ---")
    for name, reason in invalid_cases:
        result = check_company_name(name, blacklist)
        status = "✓" if result == "invalid" else "✗"
        print(f"{status} '{name}' -> {result} ({reason})")
        assert result == "invalid", f"Expected invalid for '{name}' ({reason})"
    
    # Test with detailed errors
    print("\n--- Detailed Error Reporting ---")
    validator = CompanyNameValidator(blacklist=blacklist)
    
    test_name = "Stripe@Corp!"
    result, errors = validator.validate_with_errors(test_name)
    print(f"Name: '{test_name}'")
    print(f"Result: {result.value}")
    print("Errors:")
    for error in errors:
        print(f"  - {error.message}")
    
    # Batch validation
    print("\n--- Batch Validation ---")
    batch_validator = BatchValidator(blacklist=blacklist)
    
    names_to_validate = [
        "Valid Company",
        "Another Good One",
        "Bad@Name",
        "Stripe",  # Blacklisted
        "OK Corp",
    ]
    
    results = batch_validator.validate_batch(names_to_validate)
    for r in results:
        status = "✓" if r.is_valid else "✗"
        errors = f" (errors: {r.errors})" if r.errors else ""
        print(f"{status} '{r.name}'{errors}")
    
    valid_only = batch_validator.filter_valid(names_to_validate)
    print(f"\nValid names only: {valid_only}")
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)

