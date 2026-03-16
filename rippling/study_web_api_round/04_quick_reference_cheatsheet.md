# Quick Reference Cheatsheet

## Django + DRF Syntax You Might Need to Look Up

### Project Setup (Already Provided)
```bash
pip install django djangorestframework
django-admin startproject quora_api .
python manage.py startapp qa
```

### settings.py
```python
INSTALLED_APPS = [
    # ...
    "rest_framework",
    "qa",
]
```

### Function-Based Views
```python
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

@api_view(["GET", "POST"])
def my_view(request):
    if request.method == "GET":
        return Response(data)
    # POST
    return Response(data, status=status.HTTP_201_CREATED)
```

### Serializers (No Model)
```python
from rest_framework import serializers

class MySerializer(serializers.Serializer):
    title = serializers.CharField(max_length=300)
    body = serializers.CharField()
    count = serializers.IntegerField(read_only=True, default=0)
```

### URL Wiring
```python
# qa/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path("questions/", views.question_list),
    path("questions/<str:qid>/", views.question_detail),
]

# project/urls.py
from django.urls import include, path
urlpatterns = [
    path("api/", include("qa.urls")),
]
```

### Tests
```python
from django.test import TestCase
from rest_framework.test import APIClient

class MyTest(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_something(self):
        resp = self.client.post("/api/questions/", {"title": "T", "body": "B"}, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertIn("id", resp.data)
```

### Running
```bash
python manage.py runserver
python manage.py test qa -v2
```

---

## Threading Primitives

```python
import threading

lock = threading.Lock()

# Context manager (preferred)
with lock:
    # critical section
    pass

# Manual acquire/release
lock.acquire()
try:
    # critical section
finally:
    lock.release()
```

**Lock vs RLock:**
- `Lock` — can only be acquired once, must be released before re-acquiring
- `RLock` — reentrant, same thread can acquire multiple times (must release same number of times)

---

## HTTP Status Codes Quick Reference

| Code | Name | When to Use |
|------|------|-------------|
| 200 | OK | Successful GET, PUT, PATCH |
| 201 | Created | Successful POST that creates a resource |
| 204 | No Content | Successful DELETE |
| 400 | Bad Request | Invalid input / validation failure |
| 401 | Unauthorized | Missing or invalid auth credentials |
| 403 | Forbidden | Valid auth but insufficient permissions |
| 404 | Not Found | Resource doesn't exist |
| 405 | Method Not Allowed | Wrong HTTP method for endpoint |
| 409 | Conflict | Duplicate resource (e.g., double vote) |
| 422 | Unprocessable Entity | Syntactically correct but semantically invalid |
| 429 | Too Many Requests | Rate limited |
| 500 | Internal Server Error | Unhandled server exception |

---

## ACID Quick Reference

| Property | One-Liner | Example |
|----------|-----------|---------|
| **A**tomicity | All or nothing | Vote + increment both succeed or both roll back |
| **C**onsistency | Valid state to valid state | UNIQUE constraint prevents double votes |
| **I**solation | Transactions don't interfere | Two concurrent upvotes both counted |
| **D**urability | Committed = persisted | Votes survive server crash |

---

## Pagination Types Quick Reference

| Type | URL Example | Best For |
|------|-------------|----------|
| **Offset** | `?page=3&size=20` | Small datasets, need "page X of Y" |
| **Cursor** | `?cursor=abc123&limit=20` | Large datasets, infinite scroll |
| **Keyset** | `?after=2024-01-01&limit=20` | Time-series data, real-time feeds |

---

## Password Hashing Quick Reference

| Algorithm | Speed | Good for Passwords? | Notes |
|-----------|-------|---------------------|-------|
| MD5 | Very fast | No | Broken, collisions found |
| SHA-256 | Fast | No (unless salted + iterated) | General-purpose hash |
| PBKDF2 | Slow (configurable) | Yes | Django default |
| bcrypt | Slow (configurable) | Yes | Industry standard |
| Argon2 | Slow + memory-hard | Yes (best) | Resists GPU attacks |

---

## Common SQL Injection Patterns

```sql
-- Input: ' OR '1'='1
SELECT * FROM users WHERE username = '' OR '1'='1'
-- Returns all users

-- Input: '; DROP TABLE users; --
SELECT * FROM users WHERE username = ''; DROP TABLE users; --'
-- Deletes the table

-- Prevention: parameterized query
SELECT * FROM users WHERE username = %s
-- %s is replaced safely by the driver
```

---

## Performance Debugging Checklist

1. Check application metrics (latency percentiles, error rates)
2. Check infrastructure metrics (CPU, memory, disk, network)
3. Check database (slow query log, `EXPLAIN ANALYZE`, connection pool)
4. Check dependencies (external API latency, retry rates)
5. Profile the code (`cProfile`, `py-spy`)
6. Check for N+1 queries (Django Debug Toolbar)
7. Check caching hit rates
8. Load test to reproduce (`locust`, `k6`)
