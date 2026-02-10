# 🔄 API Design

[← Previous: Requirements & Entities](01-requirements-and-entities.md) | [Next: Basic HLD →](03-basic-hld.md)

---

## 1. API Overview

Our API follows RESTful conventions with JSON payloads. We organize APIs into logical domains:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              API DOMAINS                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │                 │    │                 │    │                 │         │
│  │   🔐 AUTH       │    │   👤 USERS      │    │   📝 POSTS      │         │
│  │                 │    │                 │    │                 │         │
│  │ • Register      │    │ • Get Profile   │    │ • Create Post   │         │
│  │ • Login         │    │ • Update Profile│    │ • Get Post      │         │
│  │ • Logout        │    │ • Get Followers │    │ • Delete Post   │         │
│  │ • Refresh Token │    │ • Get Following │    │ • Archive Post  │         │
│  │                 │    │ • Search Users  │    │                 │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │                 │    │                 │    │                 │         │
│  │   📰 FEED       │    │   👥 SOCIAL     │    │   🔍 SEARCH     │         │
│  │                 │    │                 │    │                 │         │
│  │ • Home Feed     │    │ • Follow        │    │ • Search Users  │         │
│  │ • Explore Feed  │    │ • Unfollow      │    │ • Search Tags   │         │
│  │                 │    │ • Like          │    │ • Explore       │         │
│  │                 │    │ • Unlike        │    │ • Trending      │         │
│  │                 │    │ • Comment       │    │                 │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐                                │
│  │                 │    │                 │                                │
│  │   📸 MEDIA      │    │   🔔 NOTIFS     │                                │
│  │                 │    │                 │                                │
│  │ • Upload        │    │ • Get Notifs    │                                │
│  │ • Get Status    │    │ • Mark Read     │                                │
│  │                 │    │                 │                                │
│  └─────────────────┘    └─────────────────┘                                │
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
    "request_id": "req_abc123xyz",
    "timestamp": "2024-06-20T16:45:00Z"
  }
}
```

### Paginated Response

```json
{
  "success": true,
  "data": [ ],
  "pagination": {
    "next_cursor": "eyJpZCI6MTIzNDV9",
    "has_more": true,
    "count": 20
  },
  "meta": {
    "request_id": "req_abc123xyz",
    "timestamp": "2024-06-20T16:45:00Z"
  }
}
```

### Error Response

```json
{
  "success": false,
  "error": {
    "code": "POST_NOT_FOUND",
    "message": "The requested post does not exist",
    "details": {
      "post_id": "post_invalid123"
    }
  },
  "meta": {
    "request_id": "req_abc123xyz",
    "timestamp": "2024-06-20T16:45:00Z"
  }
}
```

### Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | INVALID_REQUEST | Malformed request body |
| 401 | UNAUTHORIZED | Invalid or missing auth token |
| 403 | FORBIDDEN | Not allowed to perform this action |
| 404 | NOT_FOUND | Resource does not exist |
| 409 | CONFLICT | Duplicate resource (e.g., already following) |
| 413 | MEDIA_TOO_LARGE | Uploaded file exceeds size limit |
| 429 | RATE_LIMITED | Too many requests |
| 500 | INTERNAL_ERROR | Server error |

---

## 3. Post APIs

### POST /api/v1/posts — Create Post

```
┌─────────────────────────────────────────────────────────────────┐
│  POST /api/v1/posts                                              │
│  Auth: Required (Bearer Token)                                   │
│  Content-Type: multipart/form-data                               │
└─────────────────────────────────────────────────────────────────┘
```

**Request:**

```json
{
  "caption": "Beautiful sunset at the beach! 🌅 #sunset #beach",
  "location": "Santa Monica, CA",
  "media_ids": ["med_upload_abc123", "med_upload_def456"]
}
```

> Note: Media is uploaded first via the Media Upload API, then referenced by `media_ids`.

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "post_id": "post_x1y2z3",
    "user": {
      "user_id": "usr_a1b2c3d4",
      "username": "john_doe",
      "profile_pic_url": "https://cdn.example.com/profiles/usr_a1b2c3d4.jpg"
    },
    "caption": "Beautiful sunset at the beach! 🌅 #sunset #beach",
    "location": "Santa Monica, CA",
    "media": [
      {
        "media_id": "med_upload_abc123",
        "media_type": "IMAGE",
        "url": "https://cdn.example.com/media/std/med_abc123.jpg",
        "width": 1080,
        "height": 1080
      }
    ],
    "like_count": 0,
    "comment_count": 0,
    "created_at": "2024-06-20T18:45:00Z"
  }
}
```

### GET /api/v1/posts/{post_id} — Get Post

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "post_id": "post_x1y2z3",
    "user": {
      "user_id": "usr_a1b2c3d4",
      "username": "john_doe",
      "profile_pic_url": "https://cdn.example.com/profiles/usr_a1b2c3d4.jpg",
      "is_verified": false
    },
    "caption": "Beautiful sunset at the beach! 🌅 #sunset #beach",
    "location": "Santa Monica, CA",
    "media": [
      {
        "media_id": "med_abc123",
        "media_type": "IMAGE",
        "url": "https://cdn.example.com/media/std/med_abc123.jpg",
        "thumbnail_url": "https://cdn.example.com/media/thumb/med_abc123.jpg",
        "width": 1080,
        "height": 1080
      }
    ],
    "like_count": 342,
    "comment_count": 28,
    "has_liked": true,
    "created_at": "2024-06-20T18:45:00Z"
  }
}
```

### DELETE /api/v1/posts/{post_id} — Delete Post

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "post_id": "post_x1y2z3",
    "deleted": true
  }
}
```

---

## 4. Feed APIs

### GET /api/v1/feed — Home Feed

```
┌─────────────────────────────────────────────────────────────────┐
│  GET /api/v1/feed?cursor={cursor}&limit=20                       │
│  Auth: Required (Bearer Token)                                   │
└─────────────────────────────────────────────────────────────────┘
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "post_id": "post_x1y2z3",
      "user": {
        "user_id": "usr_f9e8d7c6",
        "username": "jane_smith",
        "profile_pic_url": "https://cdn.example.com/profiles/usr_f9e8d7c6.jpg",
        "is_verified": true
      },
      "caption": "Morning vibes ☕",
      "media": [
        {
          "media_id": "med_abc123",
          "media_type": "IMAGE",
          "url": "https://cdn.example.com/media/std/med_abc123.jpg"
        }
      ],
      "like_count": 1205,
      "comment_count": 89,
      "has_liked": false,
      "created_at": "2024-06-20T08:15:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "eyJ0cyI6MTcxODg3MDkwMH0=",
    "has_more": true,
    "count": 20
  }
}
```

### GET /api/v1/explore — Explore Feed

```
GET /api/v1/explore?cursor={cursor}&limit=30&category=trending
```

Returns trending/recommended posts for discovery.

---

## 5. Social APIs

### POST /api/v1/users/{user_id}/follow — Follow User

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "following": true,
    "followee": {
      "user_id": "usr_f9e8d7c6",
      "username": "jane_smith",
      "follower_count": 15001
    }
  }
}
```

### DELETE /api/v1/users/{user_id}/follow — Unfollow User

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "following": false,
    "followee": {
      "user_id": "usr_f9e8d7c6",
      "username": "jane_smith",
      "follower_count": 15000
    }
  }
}
```

### POST /api/v1/posts/{post_id}/like — Like Post

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "post_id": "post_x1y2z3",
    "liked": true,
    "like_count": 343
  }
}
```

### DELETE /api/v1/posts/{post_id}/like — Unlike Post

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "post_id": "post_x1y2z3",
    "liked": false,
    "like_count": 342
  }
}
```

### POST /api/v1/posts/{post_id}/comments — Add Comment

**Request:**

```json
{
  "text": "Stunning photo! 😍",
  "parent_comment_id": null
}
```

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "comment_id": "cmt_m1n2o3",
    "post_id": "post_x1y2z3",
    "user": {
      "user_id": "usr_a1b2c3d4",
      "username": "john_doe",
      "profile_pic_url": "https://cdn.example.com/profiles/usr_a1b2c3d4.jpg"
    },
    "text": "Stunning photo! 😍",
    "parent_comment_id": null,
    "like_count": 0,
    "created_at": "2024-06-20T19:15:00Z"
  }
}
```

### GET /api/v1/posts/{post_id}/comments — Get Comments

```
GET /api/v1/posts/{post_id}/comments?cursor={cursor}&limit=20
```

---

## 6. User APIs

### GET /api/v1/users/{user_id} — Get User Profile

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "user_id": "usr_a1b2c3d4",
    "username": "john_doe",
    "display_name": "John Doe",
    "bio": "Photography enthusiast 📸",
    "profile_pic_url": "https://cdn.example.com/profiles/usr_a1b2c3d4.jpg",
    "follower_count": 1250,
    "following_count": 340,
    "post_count": 87,
    "is_verified": false,
    "is_private": false,
    "is_following": true,
    "is_followed_by": false
  }
}
```

### GET /api/v1/users/{user_id}/posts — Get User's Posts

```
GET /api/v1/users/{user_id}/posts?cursor={cursor}&limit=12
```

### GET /api/v1/users/{user_id}/followers — Get Followers

```
GET /api/v1/users/{user_id}/followers?cursor={cursor}&limit=50
```

### GET /api/v1/users/{user_id}/following — Get Following

```
GET /api/v1/users/{user_id}/following?cursor={cursor}&limit=50
```

---

## 7. Media Upload APIs

### POST /api/v1/media/upload — Upload Media

```
┌─────────────────────────────────────────────────────────────────┐
│  POST /api/v1/media/upload                                       │
│  Auth: Required (Bearer Token)                                   │
│  Content-Type: multipart/form-data                               │
└─────────────────────────────────────────────────────────────────┘
```

**Request:** Multipart form with `file` field.

**Response (202 Accepted):**

```json
{
  "success": true,
  "data": {
    "media_id": "med_upload_abc123",
    "status": "PROCESSING",
    "upload_url": "https://upload.example.com/presigned/med_upload_abc123"
  }
}
```

### GET /api/v1/media/{media_id}/status — Check Upload Status

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "media_id": "med_upload_abc123",
    "status": "READY",
    "urls": {
      "thumbnail": "https://cdn.example.com/media/thumb/med_abc123.jpg",
      "standard": "https://cdn.example.com/media/std/med_abc123.jpg",
      "high_res": "https://cdn.example.com/media/hires/med_abc123.jpg"
    }
  }
}
```

---

## 8. Search APIs

### GET /api/v1/search/users — Search Users

```
GET /api/v1/search/users?q=john&limit=20
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "user_id": "usr_a1b2c3d4",
      "username": "john_doe",
      "display_name": "John Doe",
      "profile_pic_url": "https://cdn.example.com/profiles/usr_a1b2c3d4.jpg",
      "is_verified": false,
      "follower_count": 1250
    }
  ]
}
```

### GET /api/v1/search/hashtags — Search Hashtags

```
GET /api/v1/search/hashtags?q=sunset&limit=20
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "hashtag_id": "tag_h1i2j3",
      "tag": "sunset",
      "post_count": 15420000
    },
    {
      "hashtag_id": "tag_k4l5m6",
      "tag": "sunsetlovers",
      "post_count": 2340000
    }
  ]
}
```

### GET /api/v1/search/hashtags/{tag}/posts — Get Posts by Hashtag

```
GET /api/v1/search/hashtags/sunset/posts?cursor={cursor}&limit=20
```

---

## 9. Notification APIs

### GET /api/v1/notifications — Get Notifications

```
GET /api/v1/notifications?cursor={cursor}&limit=20
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "notification_id": "notif_001",
      "type": "LIKE",
      "actor": {
        "user_id": "usr_f9e8d7c6",
        "username": "jane_smith",
        "profile_pic_url": "https://cdn.example.com/profiles/usr_f9e8d7c6.jpg"
      },
      "target": {
        "type": "POST",
        "post_id": "post_x1y2z3",
        "thumbnail_url": "https://cdn.example.com/media/thumb/med_abc123.jpg"
      },
      "is_read": false,
      "created_at": "2024-06-20T19:00:00Z"
    }
  ]
}
```

---

## 10. Rate Limiting

| API Category | Rate Limit | Window |
|-------------|------------|--------|
| Feed reads | 100 req | 1 minute |
| Post creation | 10 req | 1 hour |
| Likes | 200 req | 1 hour |
| Comments | 60 req | 1 hour |
| Follow actions | 60 req | 1 hour |
| Search | 30 req | 1 minute |
| Media upload | 20 req | 1 hour |

Rate limit headers included in every response:

```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 87
X-RateLimit-Reset: 1718870960
```

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
