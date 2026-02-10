"""
Stripe OA: SQL Active Sites Query

Source: https://programhelp.net/en/oa/stripe/stripe-oa-real-exam-questions-sharing/

Problem:
In the dynamically evolving realm of web hosting, providing clients with a clear 
asset overview is key to enhancing user experience. Create a report on all clients 
and the number of active websites they own.

The report should include:
- email: The client's email address
- total_active_sites: The total number of active websites per client

Results should be sorted in ascending order by email.
Note: Only include active websites (is_active = 1).

=============================================================================
TABLE STRUCTURE
=============================================================================

customers:
    - id (integer, primary key): The client's identifier
    - email (VARCHAR(255)): The client's email address

sites:
    - customer_id (integer, foreign key): Points to customers.id
    - url (VARCHAR(255)): The website's URL
    - is_active (boolean): Website status (1 = active, 0 = inactive)

=============================================================================
EXAMPLE DATA
=============================================================================

customers:
| id | email              |
|----|-------------------|
| 1  | alice@example.com |
| 2  | bob@example.com   |
| 3  | carol@example.com |

sites:
| customer_id | url                | is_active |
|-------------|-------------------|-----------|
| 1           | alice-site1.com   | 1         |
| 1           | alice-site2.com   | 1         |
| 1           | alice-inactive.com| 0         |
| 2           | bob-site.com      | 1         |
| 3           | carol-inactive.com| 0         |

Expected Output:
| email              | total_active_sites |
|-------------------|-------------------|
| alice@example.com | 2                 |
| bob@example.com   | 1                 |
| carol@example.com | 0                 |

=============================================================================
SQL SOLUTION
=============================================================================
"""

# The SQL solution:
SQL_SOLUTION = """
SELECT 
    c.email,
    COUNT(CASE WHEN s.is_active = 1 THEN 1 END) AS total_active_sites
FROM 
    customers c
LEFT JOIN 
    sites s ON c.id = s.customer_id
GROUP BY 
    c.id, c.email
ORDER BY 
    c.email ASC;
"""

# Alternative using SUM:
SQL_SOLUTION_ALT = """
SELECT 
    c.email,
    COALESCE(SUM(s.is_active), 0) AS total_active_sites
FROM 
    customers c
LEFT JOIN 
    sites s ON c.id = s.customer_id
GROUP BY 
    c.id, c.email
ORDER BY 
    c.email ASC;
"""

# Alternative with subquery (more explicit):
SQL_SOLUTION_SUBQUERY = """
SELECT 
    c.email,
    (
        SELECT COUNT(*) 
        FROM sites s 
        WHERE s.customer_id = c.id AND s.is_active = 1
    ) AS total_active_sites
FROM 
    customers c
ORDER BY 
    c.email ASC;
"""


# =============================================================================
# Python Implementation (for testing without a database)
# =============================================================================

from dataclasses import dataclass
from collections import defaultdict


@dataclass
class Customer:
    id: int
    email: str


@dataclass
class Site:
    customer_id: int
    url: str
    is_active: bool


def get_active_sites_report(
    customers: list[Customer],
    sites: list[Site]
) -> list[tuple[str, int]]:
    """
    Python implementation of the SQL query.
    Returns list of (email, total_active_sites) tuples sorted by email.
    """
    # Count active sites per customer
    active_counts = defaultdict(int)
    
    for site in sites:
        if site.is_active:
            active_counts[site.customer_id] += 1
    
    # Build result with all customers
    result = []
    for customer in customers:
        count = active_counts.get(customer.id, 0)
        result.append((customer.email, count))
    
    # Sort by email
    result.sort(key=lambda x: x[0])
    
    return result


def format_report(result: list[tuple[str, int]]) -> str:
    """Format result as table"""
    lines = []
    lines.append(f"{'email':<25} | {'total_active_sites':>18}")
    lines.append("-" * 46)
    for email, count in result:
        lines.append(f"{email:<25} | {count:>18}")
    return "\n".join(lines)


# =============================================================================
# Test Cases
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("SQL ACTIVE SITES QUERY")
    print("=" * 60)
    
    # Test data
    customers = [
        Customer(1, "alice@example.com"),
        Customer(2, "bob@example.com"),
        Customer(3, "carol@example.com"),
    ]
    
    sites = [
        Site(1, "alice-site1.com", True),
        Site(1, "alice-site2.com", True),
        Site(1, "alice-inactive.com", False),
        Site(2, "bob-site.com", True),
        Site(3, "carol-inactive.com", False),
    ]
    
    result = get_active_sites_report(customers, sites)
    
    print("\nPython Result:")
    print(format_report(result))
    
    expected = [
        ("alice@example.com", 2),
        ("bob@example.com", 1),
        ("carol@example.com", 0),
    ]
    
    assert result == expected, f"Expected {expected}, got {result}"
    print("\n✓ Test passed!")
    
    print("\n" + "=" * 60)
    print("SQL SOLUTIONS")
    print("=" * 60)
    
    print("\n--- Solution 1 (COUNT with CASE) ---")
    print(SQL_SOLUTION)
    
    print("--- Solution 2 (SUM with COALESCE) ---")
    print(SQL_SOLUTION_ALT)
    
    print("--- Solution 3 (Subquery) ---")
    print(SQL_SOLUTION_SUBQUERY)
    
    print("\n" + "=" * 60)
    print("EDGE CASE: Customer with no sites")
    print("=" * 60)
    
    customers_edge = [
        Customer(1, "active@test.com"),
        Customer(2, "nosites@test.com"),  # No sites at all
    ]
    
    sites_edge = [
        Site(1, "site1.com", True),
    ]
    
    result_edge = get_active_sites_report(customers_edge, sites_edge)
    print(format_report(result_edge))
    
    assert result_edge == [("active@test.com", 1), ("nosites@test.com", 0)]
    print("\n✓ Edge case passed!")
    
    print("\n" + "=" * 60)
    print("ALL TESTS PASSED!")
    print("=" * 60)











