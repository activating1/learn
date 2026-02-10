# Stripe VO: API Integration Challenge

**Source:** 
- https://programhelp.net/en/vo/stripe-interview-complete-guide-with-exclusive-questions/
- https://programhelp.net/en/vo/stripe-vo-interview-5rounds-experience-guide/

**Round Type:** Integration (45-60 minutes)

---

## Problem Description

You are given:
1. A link to a code repository
2. An API endpoint
3. Expected JSON response format

**Tasks:**
1. Clone the repository
2. Set up the environment
3. Call the specified API endpoint
4. Compare actual response with expected response
5. Store/process the returned data

---

## Key Skills Tested

1. **Git Operations**
   - Clone repository
   - Navigate project structure
   - Read README/documentation

2. **API Calls**
   - HTTP request methods (GET, POST)
   - Request headers and parameters
   - Error handling

3. **JSON Processing**
   - Parse JSON responses
   - Compare expected vs actual
   - Handle nested data structures

4. **Environment Setup**
   - Install dependencies
   - Configure environment variables
   - Run project locally

---

## Example Scenario

```
Given:
- Repository: https://github.com/stripe/example-repo
- API Endpoint: GET /api/v1/users/{user_id}/transactions
- Expected Response:
  {
    "user_id": "u_123",
    "transactions": [
      {"id": "t_1", "amount": 100, "status": "completed"},
      {"id": "t_2", "amount": 50, "status": "pending"}
    ]
  }

Tasks:
1. Clone the repo and set up the project
2. Make the API call with user_id = "u_123"
3. Verify the response matches expected format
4. Store transactions in a local data structure
```

---

## Preparation Tips

### 1. Practice Git Operations
```bash
git clone <repo-url>
cd <repo>
cat README.md
pip install -r requirements.txt  # or npm install
```

### 2. Practice API Calls (Python)
```python
import requests

def fetch_data(endpoint, params=None, headers=None):
    """Make API call with error handling"""
    try:
        response = requests.get(endpoint, params=params, headers=headers)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"API Error: {e}")
        return None
```

### 3. JSON Comparison
```python
import json

def compare_responses(expected, actual):
    """Compare two JSON objects"""
    differences = []
    
    for key in expected:
        if key not in actual:
            differences.append(f"Missing key: {key}")
        elif expected[key] != actual[key]:
            differences.append(f"Mismatch at {key}: expected {expected[key]}, got {actual[key]}")
    
    return differences
```

### 4. Data Storage Pattern
```python
from dataclasses import dataclass
from typing import List

@dataclass
class Transaction:
    id: str
    amount: float
    status: str

def parse_transactions(json_data) -> List[Transaction]:
    """Parse JSON into structured data"""
    return [
        Transaction(
            id=t['id'],
            amount=t['amount'],
            status=t['status']
        )
        for t in json_data.get('transactions', [])
    ]
```

---

## Common Pitfalls

1. **Not reading README first** - Dependencies and setup instructions
2. **Wrong request method** - GET vs POST
3. **Missing headers** - Authorization, Content-Type
4. **Ignoring error responses** - Always handle 4xx/5xx errors
5. **String/int type mismatches** - JSON parsing quirks

---

## Interview Approach

1. **First 5 minutes:** Read README, understand project structure
2. **Next 10 minutes:** Set up environment, install dependencies
3. **Next 20 minutes:** Implement API call and data processing
4. **Remaining time:** Test, debug, handle edge cases

**Communicate throughout** - Explain what you're doing and why.











