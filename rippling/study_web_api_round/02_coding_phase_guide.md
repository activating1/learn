# Coding Phase Guide (40 minutes)

## Minute-by-Minute Plan

| Time | Task |
|------|------|
| 0–3 min | Requirement discussion — clarify MVP scope |
| 3–8 min | Set up project structure: `store.py`, `serializers.py`, `urls.py` |
| 8–20 min | Implement `POST /questions/` + `GET /questions/` with tests |
| 20–30 min | When prompted: add `POST /questions/<id>/upvote/` (concurrency-safe) |
| 30–40 min | Add ranking by upvotes, write more tests, polish |

---

## Requirement Gathering (First 3 Minutes)

### Questions to Ask

1. "Are we building this for anonymous users or do we need user accounts?"
   - Expect: start anonymous, discuss auth later
2. "For questions — do we need title + body, or just a body?"
   - Expect: title + body
3. "Should list return all questions or paginated?"
   - Expect: all for MVP, discuss pagination later
4. "Any specific sorting for the list?"
   - Expect: chronological for MVP, by upvotes later
5. "Do we need edit/delete, or just create and read?"
   - Expect: just create and read for MVP
6. "Are answers in scope for the initial coding, or just questions?"
   - Clarify upfront

### MVP Scope to Propose

> "For the 40-minute coding window, I'll build:
> 1. An in-memory store with a thread-safe singleton pattern
> 2. Create question (POST) with title + body validation
> 3. List questions (GET)
> 4. Tests for both endpoints
> 5. Then extend with upvoting when prompted"

---

## Step 1: In-Memory Store (`qa/store.py`)

### Design Decisions to Verbalize

- **Singleton** — shared state across all request threads
- **Double-checked locking** — thread-safe instantiation
- **`threading.Lock`** — protects mutations (create, upvote)
- **UUID** — mimics database primary keys
- **`reset()`** — allows tests to clear state between runs
- **Dict-based storage** — O(1) lookup by ID

### Key Implementation Points

```python
import threading
import uuid
from datetime import datetime, timezone

class InMemoryStore:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._questions = {}
        self._data_lock = threading.Lock()
        self._initialized = True
```

**Why double-checked locking?** Without the inner check, two threads could both pass the outer check before either acquires the lock, creating two instances.

---

## Step 2: Serializers (`qa/serializers.py`)

### Why Use Serializers?

- **Input validation** — DRF handles required fields, types, max_length
- **Output formatting** — consistent response structure
- **Separation of concerns** — views stay clean
- Shows interviewer you know DRF beyond basic Django

```python
from rest_framework import serializers

class QuestionCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=300)
    body = serializers.CharField()

class QuestionSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    title = serializers.CharField()
    body = serializers.CharField()
    created_at = serializers.CharField(read_only=True)
    upvotes = serializers.IntegerField(read_only=True, default=0)
```

---

## Step 3: Views (`qa/views.py`)

### Use `@api_view` (Not Class-Based Views)

- Simpler, faster to write in an interview
- Easy to understand for the interviewer
- Sufficient for the scope

```python
@api_view(["GET", "POST"])
def question_list(request):
    if request.method == "GET":
        questions = store.list_questions()
        serializer = QuestionSerializer(questions, many=True)
        return Response(serializer.data)

    serializer = QuestionCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    question = store.create_question(
        title=serializer.validated_data["title"],
        body=serializer.validated_data["body"],
    )
    return Response(QuestionSerializer(question).data, status=status.HTTP_201_CREATED)
```

### HTTP Status Codes to Use

| Scenario | Code | Constant |
|----------|------|----------|
| Successful GET | 200 | `HTTP_200_OK` |
| Successful POST (created) | 201 | `HTTP_201_CREATED` |
| Validation error (bad input) | 400 | `HTTP_400_BAD_REQUEST` |
| Resource not found | 404 | `HTTP_404_NOT_FOUND` |
| Method not allowed | 405 | `HTTP_405_METHOD_NOT_ALLOWED` |

---

## Step 4: URL Wiring

**`qa/urls.py`:**
```python
from django.urls import path
from . import views

urlpatterns = [
    path("questions/", views.question_list),
    path("questions/<str:question_id>/", views.question_detail),
    path("questions/<str:question_id>/upvote/", views.question_upvote),
]
```

**`project/urls.py`:**
```python
from django.urls import include, path

urlpatterns = [
    path("api/", include("qa.urls")),
]
```

---

## Step 5: Upvote with Concurrency Safety

When prompted: "We want to support ranking questions by upvote"

### Add to Store

```python
def upvote_question(self, question_id: str) -> dict | None:
    with self._data_lock:
        question = self._questions.get(question_id)
        if question is None:
            return None
        question["upvotes"] += 1
        return question

def list_questions(self, sort_by_upvotes: bool = False) -> list[dict]:
    questions = list(self._questions.values())
    if sort_by_upvotes:
        questions.sort(key=lambda q: q["upvotes"], reverse=True)
    return questions
```

### Key Point: The Lock

The `with self._data_lock:` ensures that read-modify-write of `upvotes` is atomic. Without it, two concurrent requests could:
1. Both read `upvotes = 5`
2. Both write `upvotes = 6`
3. Lost update — should be 7

---

## Step 6: Tests (`qa/tests.py`)

```python
from django.test import TestCase
from rest_framework.test import APIClient
from .store import store

class QuestionAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        store.reset()

    def test_create_question(self):
        resp = self.client.post("/api/questions/", {
            "title": "What is Django?",
            "body": "Explain Django framework."
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["title"], "What is Django?")
        self.assertIn("id", resp.data)

    def test_list_questions(self):
        store.create_question("Q1", "Body 1")
        store.create_question("Q2", "Body 2")
        resp = self.client.get("/api/questions/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

    def test_create_question_validation(self):
        resp = self.client.post("/api/questions/", {}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_question_not_found(self):
        resp = self.client.get("/api/questions/nonexistent/")
        self.assertEqual(resp.status_code, 404)

    def test_upvote_question(self):
        q = store.create_question("Q1", "Body")
        resp = self.client.post(f"/api/questions/{q['id']}/upvote/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["upvotes"], 1)
```

### Testing Tips

- Always call `store.reset()` in `setUp()` — tests share the singleton
- Test both happy path and error cases
- Test validation (missing fields, empty fields)
- Test 404s for nonexistent resources
