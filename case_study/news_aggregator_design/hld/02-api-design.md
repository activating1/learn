# 🔄 API Design

[← Previous: Requirements & Entities](01-requirements-and-entities.md) | [Next: Basic HLD →](03-basic-hld.md)

---

## 1. API Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              API DOMAINS                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   📰 FEED       │    │   🔍 SEARCH     │    │   📊 TRENDING   │         │
│  │                 │    │                 │    │                 │         │
│  │ • Home Feed     │    │ • Search Articles│    │ • Get Trending  │         │
│  │ • Category Feed │    │ • Autocomplete  │    │ • Topic Details │         │
│  │ • Topic Feed    │    │                 │    │                 │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   📄 ARTICLES   │    │   👤 USER       │    │   🔔 NOTIFS     │         │
│  │                 │    │                 │    │                 │         │
│  │ • Get Article   │    │ • Get Interests │    │ • Get Notifs    │         │
│  │ • Get Cluster   │    │ • Update Prefs  │    │ • Mark Read     │         │
│  │ • Save Article  │    │ • Reading Hist. │    │ • Subscribe     │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Common Response Format

### Success Response

```json
{
  "success": true,
  "data": { },
  "meta": {
    "request_id": "req_abc123",
    "timestamp": "2024-06-20T16:45:00Z"
  }
}
```

### Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | INVALID_REQUEST | Malformed request |
| 401 | UNAUTHORIZED | Invalid or missing auth token |
| 404 | NOT_FOUND | Article/topic not found |
| 429 | RATE_LIMITED | Too many requests |
| 500 | INTERNAL_ERROR | Server error |

---

## 3. Feed APIs

### GET /api/v1/feed — Personalized Home Feed

```
GET /api/v1/feed?cursor={cursor}&limit=20&language=en
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "type": "cluster",
      "cluster_id": "cls_x1y2z3",
      "title": "Major AI Breakthrough in Natural Language Processing",
      "summary": "Multiple sources report a significant advancement in NLP...",
      "primary_topic": "technology",
      "article_count": 47,
      "representative_article": {
        "article_id": "art_a1b2c3d4",
        "source": { "name": "CNN", "credibility_score": 0.85 },
        "title": "Major AI Breakthrough Announced by Research Lab",
        "image_url": "https://cdn.example.com/images/ai-breakthrough.jpg",
        "published_at": "2024-06-20T14:30:00Z"
      },
      "other_sources": [
        { "name": "BBC", "article_id": "art_e5f6g7" },
        { "name": "Reuters", "article_id": "art_h8i9j0" }
      ],
      "trending_score": 0.92,
      "updated_at": "2024-06-20T16:45:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "eyJ0cyI6MTcxODg3MDkwMH0=",
    "has_more": true,
    "count": 20
  }
}
```

### GET /api/v1/feed/category/{category} — Category Feed

```
GET /api/v1/feed/category/technology?cursor={cursor}&limit=20
```

### GET /api/v1/feed/topic/{topic} — Topic Feed

```
GET /api/v1/feed/topic/artificial-intelligence?cursor={cursor}&limit=20
```

---

## 4. Article APIs

### GET /api/v1/articles/{article_id} — Get Article

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "article_id": "art_a1b2c3d4",
    "source": {
      "source_id": "src_cnn_001",
      "name": "CNN",
      "domain": "cnn.com",
      "credibility_score": 0.85
    },
    "title": "Major AI Breakthrough Announced by Research Lab",
    "summary": "Scientists at a leading research lab have demonstrated...",
    "content": "Full article text...",
    "author": "John Smith",
    "url": "https://cnn.com/2024/06/20/tech/ai-breakthrough.html",
    "image_url": "https://cdn.example.com/images/ai-breakthrough.jpg",
    "topics": ["technology", "artificial-intelligence"],
    "cluster_id": "cls_x1y2z3",
    "published_at": "2024-06-20T14:30:00Z",
    "is_saved": false
  }
}
```

### GET /api/v1/clusters/{cluster_id} — Get Story Cluster

```
GET /api/v1/clusters/{cluster_id}?limit=10
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "cluster_id": "cls_x1y2z3",
    "title": "Major AI Breakthrough in Natural Language Processing",
    "summary": "Multiple sources report...",
    "article_count": 47,
    "articles": [
      {
        "article_id": "art_a1b2c3d4",
        "source": { "name": "CNN" },
        "title": "Major AI Breakthrough Announced by Research Lab",
        "published_at": "2024-06-20T14:30:00Z"
      },
      {
        "article_id": "art_e5f6g7",
        "source": { "name": "BBC" },
        "title": "Research Lab Achieves AI Milestone",
        "published_at": "2024-06-20T14:45:00Z"
      }
    ],
    "timeline": [
      { "time": "2024-06-20T14:30:00Z", "event": "Story first reported by CNN" },
      { "time": "2024-06-20T14:45:00Z", "event": "BBC picks up the story" }
    ]
  }
}
```

### POST /api/v1/articles/{article_id}/save — Save Article

### DELETE /api/v1/articles/{article_id}/save — Unsave Article

---

## 5. Search APIs

### GET /api/v1/search — Search Articles

```
GET /api/v1/search?q=AI+breakthrough&language=en&from=2024-06-01&to=2024-06-20&limit=20
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "article_id": "art_a1b2c3d4",
      "source": { "name": "CNN", "credibility_score": 0.85 },
      "title": "Major AI Breakthrough Announced by Research Lab",
      "summary": "Scientists at a leading research lab...",
      "image_url": "https://cdn.example.com/images/ai-breakthrough.jpg",
      "published_at": "2024-06-20T14:30:00Z",
      "relevance_score": 0.95
    }
  ],
  "pagination": {
    "next_cursor": "eyJvZmZzZXQiOjIwfQ==",
    "has_more": true,
    "total_results": 1243
  }
}
```

### GET /api/v1/search/autocomplete — Autocomplete

```
GET /api/v1/search/autocomplete?q=AI+break&limit=5
```

**Response:**

```json
{
  "success": true,
  "data": [
    "AI breakthrough research",
    "AI breakthrough 2024",
    "AI breaking news",
    "AI breakthrough applications"
  ]
}
```

---

## 6. Trending APIs

### GET /api/v1/trending — Get Trending Topics

```
GET /api/v1/trending?language=en&location=US&limit=10
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "topic": "AI Breakthrough",
      "cluster_id": "cls_x1y2z3",
      "article_count": 47,
      "trending_score": 0.92,
      "representative_image": "https://cdn.example.com/images/ai-breakthrough.jpg",
      "sources_count": 15,
      "first_reported_at": "2024-06-20T14:30:00Z"
    }
  ]
}
```

---

## 7. User Preference APIs

### GET /api/v1/user/interests — Get User Interests

### PUT /api/v1/user/interests — Update Interests

**Request:**

```json
{
  "topics": [
    { "topic": "technology", "weight": 0.9 },
    { "topic": "business", "weight": 0.7 },
    { "topic": "sports", "weight": 0.3 }
  ],
  "sources": [
    { "source_id": "src_cnn_001", "weight": 0.8 },
    { "source_id": "src_bbc_001", "weight": 0.9 }
  ],
  "blocked_sources": ["src_tabloid_001"]
}
```

### GET /api/v1/user/history — Reading History

```
GET /api/v1/user/history?cursor={cursor}&limit=20
```

---

## 8. Rate Limiting

| API Category | Rate Limit | Window |
|-------------|------------|--------|
| Feed reads | 60 req | 1 minute |
| Search | 30 req | 1 minute |
| Article detail | 100 req | 1 minute |
| Trending | 30 req | 1 minute |
| User preferences | 10 req | 1 minute |

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
