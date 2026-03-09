# Quora-like Q&A REST API (Django)

A minimal Quora-style REST API built with Django + Django REST Framework.
All data is stored **in-memory** (no database required for the core API).

## Features

| Endpoint | Method | Description |
|---|---|---|
| `/api/questions/` | `GET` | List all questions |
| `/api/questions/` | `POST` | Create a question |
| `/api/questions/<id>/` | `GET` | Get question detail + its answers |
| `/api/questions/<id>/answers/` | `GET` | List answers for a question |
| `/api/questions/<id>/answers/` | `POST` | Post an answer to a question |
| `/api/questions/<id>/answers/<id>/upvote/` | `POST` | Upvote an answer |

---

## Setup Steps (Follow These to Recreate from Scratch)

### 1. Create Project Directory

```bash
mkdir rippling_web_api
cd rippling_web_api
```

### 2. Create & Activate Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate   # macOS/Linux
# venv\Scripts\activate    # Windows
```

### 3. Install Dependencies

```bash
pip install django djangorestframework
pip freeze > requirements.txt
```

### 4. Scaffold Django Project + App

```bash
django-admin startproject quora_api .    # note the dot — creates project in current dir
python manage.py startapp qa
```

This gives you:

```
rippling_web_api/
├── manage.py
├── requirements.txt
├── quora_api/          ← project config
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
└── qa/                 ← your app
    ├── __init__.py
    ├── admin.py
    ├── apps.py
    ├── migrations/
    ├── models.py
    ├── tests.py
    └── views.py
```

### 5. Register the App in Settings

Edit `quora_api/settings.py` — add to `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    # ... default apps ...
    "rest_framework",
    "qa",
]
```

### 6. Create the In-Memory Store (`qa/store.py`)

Since no database is needed, create a thread-safe singleton that holds questions and answers in Python dicts. Key design decisions:

- **Singleton pattern** so the store is shared across requests.
- **`threading.Lock`** for thread safety under concurrent requests.
- **UUID** for IDs (mimics a real database primary key).
- **`reset()` method** so tests can clear state between runs.

### 7. Create Serializers (`qa/serializers.py`)

Use DRF's `Serializer` (not `ModelSerializer`, since there are no Django models). Define:

- `QuestionCreateSerializer` — validates `title` + `body` on POST.
- `QuestionSerializer` — serializes full question data.
- `AnswerCreateSerializer` — validates `body` on POST.
- `AnswerSerializer` — serializes full answer data including `upvotes`.

### 8. Create Views (`qa/views.py`)

Use `@api_view` function-based views (simplest approach for a timed interview):

- `question_list` — handles `GET` (list) and `POST` (create).
- `question_detail` — handles `GET` (retrieve question + its answers).
- `answer_list` — handles `GET` (list) and `POST` (create) scoped to a question.
- `answer_upvote` — handles `POST` (increment upvote counter).

### 9. Wire Up URLs

**`qa/urls.py`:**

```python
from django.urls import path
from . import views

urlpatterns = [
    path("questions/", views.question_list),
    path("questions/<str:question_id>/", views.question_detail),
    path("questions/<str:question_id>/answers/", views.answer_list),
    path("questions/<str:question_id>/answers/<str:answer_id>/upvote/", views.answer_upvote),
]
```

**`quora_api/urls.py`:**

```python
from django.urls import include, path

urlpatterns = [
    path("api/", include("qa.urls")),
]
```

### 10. Run the Server

```bash
python manage.py runserver
```

### 11. Test with cURL

```bash
# Create a question
curl -X POST http://localhost:8000/api/questions/ \
  -H "Content-Type: application/json" \
  -d '{"title": "What is Django?", "body": "Explain the Django framework."}'

# List questions
curl http://localhost:8000/api/questions/

# Post an answer (replace <question_id> with actual ID)
curl -X POST http://localhost:8000/api/questions/<question_id>/answers/ \
  -H "Content-Type: application/json" \
  -d '{"body": "Django is a Python web framework."}'

# Upvote an answer (replace IDs)
curl -X POST http://localhost:8000/api/questions/<question_id>/answers/<answer_id>/upvote/

# Get question detail with answers
curl http://localhost:8000/api/questions/<question_id>/
```

### 12. Run Tests

```bash
python manage.py test qa -v2
```

### 13. Initialize Git

```bash
git init
git add .
git commit -m "Initial commit: Quora-like Q&A API"
```

---

## System Design: Moving from Dev to Production

This is the critical part of the interview — the interviewer wants to see you think about real-world concerns. Below is a comprehensive treatment.

---

### 1. Data Persistence

**Problem:** In-memory storage means all data is lost on restart.

**Solution:**
- Replace the in-memory store with a relational database (PostgreSQL is the standard choice for Django).
- Define Django models (`Question`, `Answer`) with proper fields, indexes, and foreign keys.
- Use Django's ORM and migrations to manage schema changes.
- For upvote counts at scale, consider a separate `Vote` table with a unique constraint on `(user_id, answer_id)` to prevent double-voting, and denormalize the count into the `Answer` row using `F()` expressions for atomic increments.

**Follow-up — Why PostgreSQL over MySQL?**
- Better support for JSON fields, full-text search, and advanced indexing.
- Django's ORM has first-class PostgreSQL support (`django.contrib.postgres`).
- ACID compliance with MVCC means better concurrent read/write performance.

---

### 2. Authentication & Authorization

**Problem:** Currently there's no concept of users — anyone can post/upvote anything.

**Solution:**
- Use Django's built-in `User` model + DRF's authentication classes.
- For a REST API, use **Token Authentication** (simple) or **JWT** (stateless, better for microservices).
- Add `user` foreign key to Question and Answer models.
- Implement permission classes:
  - `IsAuthenticated` for creating questions/answers.
  - Custom permission to only allow the author to edit/delete their own content.
- Prevent duplicate upvotes by tracking `(user_id, answer_id)` pairs.

---

### 3. Input Validation & Security

**Problem:** The API currently trusts all input.

**Solution:**
- DRF serializers already provide basic validation — extend them.
- Add rate limiting (e.g., `django-ratelimit` or DRF's `throttle_classes`) to prevent spam.
- Sanitize HTML/markdown input to prevent XSS if rendering user content.
- Set `ALLOWED_HOSTS`, rotate `SECRET_KEY`, set `DEBUG = False` in production.
- Use HTTPS everywhere (terminate TLS at the load balancer or use `django-sslserver` in dev).
- Add CORS configuration (`django-cors-headers`) if the API serves a frontend on a different domain.

---

### 4. API Design Improvements

**Pagination:**
- Use DRF's `PageNumberPagination` or `CursorPagination` for list endpoints.
- Without pagination, listing all questions is O(n) and the response grows unbounded.

**Filtering & Search:**
- Add `django-filter` for query parameter filtering (e.g., `?search=django`).
- For full-text search, use PostgreSQL's `SearchVector` or Elasticsearch.

**Sorting:**
- Allow sorting answers by `upvotes` (most popular first) or `created_at` (newest first).
- Default sort: answers by upvotes descending within a question.

**Versioning:**
- Prefix URLs with `/api/v1/` so you can evolve the API without breaking clients.

---

### 5. Scaling the Application

#### 5a. Horizontal Scaling (Application Tier)

- Replace `runserver` with a production WSGI server: **Gunicorn** (sync) or **Uvicorn** (async via ASGI).
- Run multiple Gunicorn workers (`gunicorn quora_api.wsgi -w 4 -b 0.0.0.0:8000`).
- Put an **Nginx** reverse proxy in front for static files, SSL termination, and connection buffering.
- Deploy behind a **load balancer** (AWS ALB, GCP LB) that distributes traffic across multiple app server instances.
- With in-memory storage, horizontal scaling breaks (each worker has its own copy). This is why a shared database is mandatory.

#### 5b. Database Scaling

- **Read replicas:** Route read queries to replicas using Django's database router.
- **Connection pooling:** Use `pgBouncer` to avoid exhausting database connections.
- **Indexing:** Add indexes on `question_id` (answers table), `created_at`, and any field used in WHERE/ORDER BY clauses.
- **Sharding:** If data grows beyond a single machine, shard by `question_id` hash. This keeps question + answers co-located.

#### 5c. Caching

- **Application-level caching:** Use Redis/Memcached with Django's cache framework.
- Cache hot questions and their answer lists. Invalidate on new answer or upvote.
- Use `@cache_page` decorator for read-heavy endpoints.
- **Upvote counts:** Keep a counter in Redis for hot answers, flush to DB periodically (write-behind cache).

---

### 6. Deployment & Infrastructure

**Containerization:**
- Dockerize the application:
  ```
  FROM python:3.12-slim
  WORKDIR /app
  COPY requirements.txt .
  RUN pip install --no-cache-dir -r requirements.txt
  COPY . .
  CMD ["gunicorn", "quora_api.wsgi", "-w", "4", "-b", "0.0.0.0:8000"]
  ```
- Use Docker Compose for local dev (app + PostgreSQL + Redis).

**Orchestration:**
- Deploy on Kubernetes (EKS/GKE) for auto-scaling, rolling deployments, and health checks.
- Define liveness/readiness probes pointing to a `/health/` endpoint.

**CI/CD Pipeline:**
- Run tests on every PR (GitHub Actions / GitLab CI).
- Lint with `flake8`/`ruff`, format with `black`.
- Auto-deploy to staging on merge, promote to production after manual approval.

**Environment Configuration:**
- Use environment variables for `SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `DEBUG`, `ALLOWED_HOSTS`.
- Never commit secrets — use `.env` files locally and a secrets manager (AWS SSM, Vault) in production.

---

### 7. Monitoring & Observability

- **Logging:** Use structured logging (`python-json-logger`). Ship logs to ELK/CloudWatch/Datadog.
- **Metrics:** Track request latency, error rates (5xx), upvote throughput. Use Prometheus + Grafana or Datadog.
- **Alerting:** Alert on error rate spikes, high latency (p99 > 500ms), and database connection pool exhaustion.
- **APM:** Use Sentry for error tracking, New Relic/Datadog APM for request tracing.
- **Health checks:** Add a `/health/` endpoint that returns 200 if the app is up and can reach the DB.

---

### 8. Handling High Traffic on Upvotes

Upvoting is a **write-heavy, high-contention** operation. If a viral answer gets thousands of upvotes per second:

**Problem:** Naive `UPDATE answers SET upvotes = upvotes + 1` causes row-level lock contention.

**Solutions (pick based on scale):**

1. **Atomic DB Update (small scale):**
   ```python
   Answer.objects.filter(id=answer_id).update(upvotes=F("upvotes") + 1)
   ```
   Uses database-level atomic increment — no race conditions, but still one write per upvote.

2. **Redis Counter + Periodic Flush (medium scale):**
   - Increment a Redis counter on each upvote: `INCR answer:{id}:upvotes`.
   - A background worker (Celery) flushes counts to the DB every N seconds.
   - Read path returns `db_count + redis_count`.

3. **Event Sourcing / Message Queue (large scale):**
   - Each upvote produces a message on Kafka/SQS.
   - A consumer aggregates counts in batches and writes to DB.
   - Decouples the write path from the user request (fire-and-forget).

---

### 9. Preventing Abuse

- **Rate limiting:** Per-user and per-IP limits on upvotes and question/answer creation.
- **Duplicate vote prevention:** Store `(user_id, answer_id)` pairs; reject if already exists.
- **Spam detection:** Use heuristics (too many questions in a short time, repetitive content) or ML-based classifiers.
- **CAPTCHA:** For anonymous users or after suspicious activity spikes.
- **Content moderation:** Flag content for review if it matches profanity filters or is reported by users.

---

### 10. Data Model Evolution

If the system grows, you'd extend the schema:

```
User
  ├── id, username, email, password_hash, created_at

Question
  ├── id, user_id (FK), title, body, created_at, updated_at
  ├── INDEX on user_id, created_at

Answer
  ├── id, question_id (FK), user_id (FK), body, upvotes, created_at, updated_at
  ├── INDEX on question_id, user_id, upvotes

Vote
  ├── id, user_id (FK), answer_id (FK), created_at
  ├── UNIQUE(user_id, answer_id)
  ├── INDEX on answer_id

Tag
  ├── id, name
  ├── UNIQUE(name)

QuestionTag
  ├── question_id (FK), tag_id (FK)
  ├── UNIQUE(question_id, tag_id)
```

---

### 11. Interview Questions You Should Be Ready For

| # | Question | Key Points |
|---|---|---|
| 1 | How would you handle 10k upvotes/sec on a single answer? | Redis counter + batch flush, or event queue |
| 2 | How do you prevent a user from upvoting twice? | Unique constraint on (user_id, answer_id) in a Vote table |
| 3 | What happens to your in-memory store if the server crashes? | All data lost — this is why you need a persistent DB |
| 4 | How would you deploy this to AWS? | Docker + ECS/EKS, RDS for PostgreSQL, ElastiCache for Redis, ALB |
| 5 | How would you add search? | PostgreSQL full-text search for MVP, Elasticsearch for scale |
| 6 | How do you handle N+1 queries? | `select_related` / `prefetch_related` in Django ORM |
| 7 | How would you test this in CI? | `python manage.py test` in GitHub Actions, with a test DB |
| 8 | What's the difference between WSGI and ASGI? | WSGI is synchronous (Gunicorn), ASGI is async (Uvicorn) for WebSocket/long-poll support |
| 9 | How would you add real-time notifications? | WebSockets via Django Channels + Redis as the channel layer |
| 10 | What's your caching strategy? | Cache question detail + answer list in Redis, invalidate on writes |
| 11 | How do you handle database migrations with zero downtime? | Additive migrations first (add column), deploy code, then remove old column |
| 12 | What about GDPR / data deletion? | Soft-delete users, cascade to anonymize their content |
| 13 | How would you implement pagination for answers? | Cursor-based pagination (more efficient than offset for large datasets) |
| 14 | What if the in-memory store runs out of RAM? | LRU eviction or move to external store — this is a core limitation of in-memory approach |
| 15 | How to scale reads vs writes? | Read replicas for reads, write to primary; CQRS pattern at extreme scale |

---

## Project Structure (Final)

```
rippling_web_api/
├── .gitignore
├── README.md
├── manage.py
├── requirements.txt
├── quora_api/               ← Django project settings
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
└── qa/                      ← Main application
    ├── __init__.py
    ├── admin.py
    ├── apps.py
    ├── migrations/
    ├── models.py            ← Empty (no DB models needed)
    ├── serializers.py       ← DRF serializers for validation
    ├── store.py             ← Thread-safe in-memory data store
    ├── tests.py             ← Full test suite
    ├── urls.py              ← App URL routing
    └── views.py             ← API endpoint logic
```
