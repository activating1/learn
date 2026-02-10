# 🔄 API Design

[← Previous: Requirements & Entities](01-requirements-entities.md) | [Next: Basic HLD →](03-basic-hld.md)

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
│  │   🔐 AUTH       │    │   👤 USERS      │    │   📝 TWEETS     │         │
│  │                 │    │                 │    │                 │         │
│  │ • Login         │    │ • Get Profile   │    │ • Post Tweet    │         │
│  │ • Register      │    │ • Update Profile│    │ • Delete Tweet  │         │
│  │ • Logout        │    │ • Get Followers │    │ • Get Tweet     │         │
│  │ • Refresh Token │    │ • Get Following │    │ • Get Replies   │         │
│  │                 │    │ • Search Users  │    │                 │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │                 │    │                 │    │                 │         │
│  │   📰 TIMELINE   │    │   👥 SOCIAL     │    │   🔍 SEARCH     │         │
│  │                 │    │                 │    │                 │         │
│  │ • Home Timeline │    │ • Follow        │    │ • Search Tweets │         │
│  │ • User Timeline │    │ • Unfollow      │    │ • Trending      │         │
│  │                 │    │ • Like          │    │ • Suggestions   │         │
│  │                 │    │ • Unlike        │    │                 │         │
│  │                 │    │ • Retweet       │    │                 │         │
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
        "code": "TWEET_NOT_FOUND",
        "message": "The requested tweet does not exist or has been deleted",
        "details": {
            "tweet_id": "1456789012345678901"
        }
    },
    "meta": {
        "request_id": "req_abc123xyz",
        "timestamp": "2024-06-20T16:45:00Z"
    }
}
```

---

## 3. Error Codes

| HTTP Status | Error Code | Description |
|-------------|------------|-------------|
| 400 | INVALID_REQUEST | Malformed request body or parameters |
| 400 | TWEET_TOO_LONG | Tweet exceeds 280 characters |
| 400 | INVALID_MEDIA | Unsupported media type or corrupt file |
| 401 | UNAUTHORIZED | Missing or invalid authentication |
| 401 | TOKEN_EXPIRED | Access token has expired |
| 403 | FORBIDDEN | User lacks permission for this action |
| 403 | BLOCKED_USER | Cannot interact with blocked user |
| 403 | PROTECTED_ACCOUNT | Cannot view protected account tweets |
| 404 | USER_NOT_FOUND | User does not exist |
| 404 | TWEET_NOT_FOUND | Tweet does not exist or was deleted |
| 409 | ALREADY_FOLLOWING | Already following this user |
| 409 | ALREADY_LIKED | Already liked this tweet |
| 429 | RATE_LIMITED | Too many requests, try again later |
| 500 | INTERNAL_ERROR | Server error, try again |
| 503 | SERVICE_UNAVAILABLE | Service temporarily unavailable |

---

## 4. Authentication Headers

All authenticated requests require:

```http
Authorization: Bearer <access_token>
X-Request-ID: <client_generated_uuid>
Content-Type: application/json
```

---

## 5. API Endpoints

### 5.1 🔐 Authentication APIs

#### POST /api/v1/auth/register

Register a new user account.

**Request:**

```json
{
    "username": "johndoe",
    "email": "john@example.com",
    "password": "SecureP@ss123",
    "display_name": "John Doe",
    "birth_date": "1990-05-15"
}
```

**Response (201 Created):**

```json
{
    "success": true,
    "data": {
        "user": {
            "user_id": "1234567890123456789",
            "username": "johndoe",
            "display_name": "John Doe",
            "email": "john@example.com",
            "created_at": "2024-06-20T16:45:00Z"
        },
        "tokens": {
            "access_token": "eyJhbGciOiJSUzI1NiIs...",
            "refresh_token": "dGhpcyBpcyBhIHJlZnJl...",
            "expires_in": 3600
        }
    }
}
```

#### POST /api/v1/auth/login

Authenticate user and get tokens.

**Request:**

```json
{
    "email": "john@example.com",
    "password": "SecureP@ss123"
}
```

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "user": {
            "user_id": "1234567890123456789",
            "username": "johndoe",
            "display_name": "John Doe"
        },
        "tokens": {
            "access_token": "eyJhbGciOiJSUzI1NiIs...",
            "refresh_token": "dGhpcyBpcyBhIHJlZnJl...",
            "expires_in": 3600
        }
    }
}
```

#### POST /api/v1/auth/refresh

Refresh access token.

**Request:**

```json
{
    "refresh_token": "dGhpcyBpcyBhIHJlZnJl..."
}
```

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "access_token": "eyJhbGciOiJSUzI1NiIs...",
        "expires_in": 3600
    }
}
```

---

### 5.2 👤 User APIs

#### GET /api/v1/users/{username}

Get user profile by username.

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "user_id": "1234567890123456789",
        "username": "johndoe",
        "display_name": "John Doe",
        "bio": "Software engineer | Coffee enthusiast",
        "profile_image": "https://cdn.twitter.com/profiles/abc123.jpg",
        "header_image": "https://cdn.twitter.com/headers/def456.jpg",
        "location": "San Francisco, CA",
        "website": "https://johndoe.dev",
        "is_verified": false,
        "is_protected": false,
        "follower_count": 1234,
        "following_count": 567,
        "tweet_count": 890,
        "is_following": false,
        "is_followed_by": true,
        "created_at": "2024-01-15T10:30:00Z"
    }
}
```

#### PATCH /api/v1/users/me

Update current user's profile.

**Request:**

```json
{
    "display_name": "John D.",
    "bio": "Updated bio here",
    "location": "New York, NY",
    "website": "https://newsite.com"
}
```

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "user_id": "1234567890123456789",
        "username": "johndoe",
        "display_name": "John D.",
        "bio": "Updated bio here",
        "location": "New York, NY",
        "website": "https://newsite.com"
    }
}
```

#### GET /api/v1/users/{user_id}/followers

Get list of users who follow this user.

**Query Parameters:**
- `cursor`: Pagination cursor (optional)
- `count`: Number of results (default 20, max 100)

**Response (200 OK):**

```json
{
    "success": true,
    "data": [
        {
            "user_id": "9876543210987654321",
            "username": "janedoe",
            "display_name": "Jane Doe",
            "profile_image": "https://cdn.twitter.com/profiles/xyz789.jpg",
            "is_verified": true,
            "is_following": true,
            "bio": "Designer & maker of things"
        }
    ],
    "pagination": {
        "next_cursor": "eyJpZCI6OTg3NjU0MzIxMH0=",
        "has_more": true,
        "count": 20
    }
}
```

#### GET /api/v1/users/{user_id}/following

Get list of users this user follows.

**Response:** Same format as `/followers`

---

### 5.3 📝 Tweet APIs

#### POST /api/v1/tweets

Create a new tweet.

**Request:**

```json
{
    "content": "Just shipped a new feature! 🚀 #programming #startup",
    "media_ids": ["9876543210987654321"],
    "reply_to_id": null,
    "quote_tweet_id": null
}
```

**Response (201 Created):**

```json
{
    "success": true,
    "data": {
        "tweet_id": "1456789012345678901",
        "author": {
            "user_id": "1234567890123456789",
            "username": "johndoe",
            "display_name": "John Doe",
            "profile_image": "https://cdn.twitter.com/profiles/abc123.jpg",
            "is_verified": false
        },
        "content": "Just shipped a new feature! 🚀 #programming #startup",
        "media": [
            {
                "media_id": "9876543210987654321",
                "type": "image",
                "url": "https://cdn.twitter.com/media/xyz789.jpg",
                "thumbnail_url": "https://cdn.twitter.com/media/xyz789_thumb.jpg"
            }
        ],
        "hashtags": ["programming", "startup"],
        "like_count": 0,
        "retweet_count": 0,
        "reply_count": 0,
        "created_at": "2024-06-20T16:45:00Z"
    }
}
```

#### GET /api/v1/tweets/{tweet_id}

Get a single tweet by ID.

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "tweet_id": "1456789012345678901",
        "author": {
            "user_id": "1234567890123456789",
            "username": "johndoe",
            "display_name": "John Doe",
            "profile_image": "https://cdn.twitter.com/profiles/abc123.jpg",
            "is_verified": false
        },
        "content": "Just shipped a new feature! 🚀 #programming #startup",
        "media": [],
        "reply_to": null,
        "quoted_tweet": null,
        "like_count": 42,
        "retweet_count": 12,
        "reply_count": 5,
        "view_count": 1500,
        "is_liked": false,
        "is_retweeted": false,
        "created_at": "2024-06-20T16:45:00Z"
    }
}
```

#### DELETE /api/v1/tweets/{tweet_id}

Delete a tweet (soft delete).

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "tweet_id": "1456789012345678901",
        "deleted": true
    }
}
```

#### GET /api/v1/tweets/{tweet_id}/replies

Get replies to a tweet (threaded conversation).

**Query Parameters:**
- `cursor`: Pagination cursor
- `count`: Number of results (default 20, max 100)

**Response (200 OK):**

```json
{
    "success": true,
    "data": [
        {
            "tweet_id": "1456789012345678902",
            "author": {
                "user_id": "9876543210987654321",
                "username": "janedoe",
                "display_name": "Jane Doe"
            },
            "content": "This is amazing! Congrats 🎉",
            "reply_to_id": "1456789012345678901",
            "like_count": 5,
            "reply_count": 2,
            "created_at": "2024-06-20T16:50:00Z",
            "replies": [
                {
                    "tweet_id": "1456789012345678903",
                    "content": "Thank you!",
                    "reply_to_id": "1456789012345678902"
                }
            ]
        }
    ],
    "pagination": {
        "next_cursor": "eyJpZCI6MTQ1Njc4OTAxMn0=",
        "has_more": true
    }
}
```

---

### 5.4 📰 Timeline APIs

#### GET /api/v1/timeline/home

Get home timeline (tweets from followed users).

**Query Parameters:**
- `cursor`: Pagination cursor (optional, defaults to latest)
- `count`: Number of tweets (default 20, max 100)

**Request Headers:**

```http
Authorization: Bearer <access_token>
```

**Response (200 OK):**

```json
{
    "success": true,
    "data": [
        {
            "tweet_id": "1456789012345678901",
            "author": {
                "user_id": "9876543210987654321",
                "username": "janedoe",
                "display_name": "Jane Doe",
                "profile_image": "https://cdn.twitter.com/profiles/xyz789.jpg",
                "is_verified": true
            },
            "content": "Beautiful sunset today! 🌅",
            "media": [
                {
                    "media_id": "1111111111111111111",
                    "type": "image",
                    "url": "https://cdn.twitter.com/media/sunset.jpg"
                }
            ],
            "like_count": 156,
            "retweet_count": 23,
            "reply_count": 12,
            "is_liked": true,
            "is_retweeted": false,
            "created_at": "2024-06-20T19:30:00Z"
        },
        {
            "tweet_id": "1456789012345678900",
            "is_retweet": true,
            "retweeted_by": {
                "user_id": "5555555555555555555",
                "username": "bobsmith"
            },
            "original_tweet": {
                "tweet_id": "1456789012345678800",
                "author": {
                    "user_id": "6666666666666666666",
                    "username": "techcrunch"
                },
                "content": "Breaking: Major acquisition announced..."
            }
        }
    ],
    "pagination": {
        "next_cursor": "eyJ0aW1lIjoxNzE4OTAxODAwLCJpZCI6MTQ1Njc4OTAxMjM0NTY3ODkwMH0=",
        "has_more": true,
        "count": 20
    }
}
```

#### GET /api/v1/timeline/user/{user_id}

Get a specific user's tweets (their profile timeline).

**Query Parameters:**
- `cursor`: Pagination cursor
- `count`: Number of tweets (default 20, max 100)
- `include_replies`: Include replies (default false)
- `include_retweets`: Include retweets (default true)

**Response:** Same format as home timeline.

---

### 5.5 👥 Social APIs

#### POST /api/v1/users/{user_id}/follow

Follow a user.

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "following": true,
        "user": {
            "user_id": "9876543210987654321",
            "username": "janedoe",
            "follower_count": 1235
        }
    }
}
```

#### DELETE /api/v1/users/{user_id}/follow

Unfollow a user.

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "following": false,
        "user": {
            "user_id": "9876543210987654321",
            "username": "janedoe",
            "follower_count": 1234
        }
    }
}
```

#### POST /api/v1/tweets/{tweet_id}/like

Like a tweet.

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "liked": true,
        "tweet_id": "1456789012345678901",
        "like_count": 43
    }
}
```

#### DELETE /api/v1/tweets/{tweet_id}/like

Unlike a tweet.

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "liked": false,
        "tweet_id": "1456789012345678901",
        "like_count": 42
    }
}
```

#### POST /api/v1/tweets/{tweet_id}/retweet

Retweet a tweet.

**Response (201 Created):**

```json
{
    "success": true,
    "data": {
        "retweet_id": "1456789012345678999",
        "original_tweet_id": "1456789012345678901",
        "retweet_count": 13
    }
}
```

#### DELETE /api/v1/tweets/{tweet_id}/retweet

Undo retweet.

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "retweeted": false,
        "tweet_id": "1456789012345678901",
        "retweet_count": 12
    }
}
```

---

### 5.6 🔍 Search APIs

#### GET /api/v1/search/tweets

Search tweets by content.

**Query Parameters:**
- `q`: Search query (required)
- `cursor`: Pagination cursor
- `count`: Number of results (default 20, max 100)
- `result_type`: "recent", "popular", or "mixed" (default "mixed")
- `since`: ISO date filter (optional)
- `until`: ISO date filter (optional)

**Request:**

```
GET /api/v1/search/tweets?q=%23programming&result_type=popular&count=20
```

**Response (200 OK):**

```json
{
    "success": true,
    "data": [
        {
            "tweet_id": "1456789012345678901",
            "author": {
                "user_id": "1234567890123456789",
                "username": "johndoe",
                "display_name": "John Doe",
                "is_verified": false
            },
            "content": "Learning #programming is so rewarding!",
            "like_count": 245,
            "retweet_count": 56,
            "created_at": "2024-06-20T15:00:00Z"
        }
    ],
    "pagination": {
        "next_cursor": "eyJzY29yZSI6MC44NSwiaWQiOjE0NTY3ODl9",
        "has_more": true
    }
}
```

#### GET /api/v1/search/users

Search users by name or username.

**Query Parameters:**
- `q`: Search query (required)
- `cursor`: Pagination cursor
- `count`: Number of results (default 20, max 100)

**Response (200 OK):**

```json
{
    "success": true,
    "data": [
        {
            "user_id": "1234567890123456789",
            "username": "johndoe",
            "display_name": "John Doe",
            "profile_image": "https://cdn.twitter.com/profiles/abc123.jpg",
            "is_verified": false,
            "bio": "Software engineer",
            "follower_count": 1234
        }
    ],
    "pagination": {
        "next_cursor": "eyJpZCI6MTIzNDU2Nzg5fQ==",
        "has_more": false
    }
}
```

#### GET /api/v1/trends

Get trending topics/hashtags.

**Query Parameters:**
- `location`: Location code (optional, e.g., "us", "global")
- `count`: Number of trends (default 10, max 50)

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "location": "global",
        "as_of": "2024-06-20T17:00:00Z",
        "trends": [
            {
                "name": "#WorldCup",
                "tweet_volume": 2456789,
                "category": "Sports"
            },
            {
                "name": "#Programming",
                "tweet_volume": 156234,
                "category": "Technology"
            },
            {
                "name": "iPhone 16",
                "tweet_volume": 89456,
                "category": "Technology"
            }
        ]
    }
}
```

---

### 5.7 📸 Media APIs

#### POST /api/v1/media/upload

Upload media (image, video, GIF). Uses chunked upload for large files.

**Step 1: Initialize Upload**

```http
POST /api/v1/media/upload
Content-Type: application/json

{
    "command": "INIT",
    "total_bytes": 2048576,
    "media_type": "image/jpeg"
}
```

**Response:**

```json
{
    "success": true,
    "data": {
        "media_id": "9876543210987654321",
        "expires_at": "2024-06-20T17:45:00Z"
    }
}
```

**Step 2: Append Chunks**

```http
POST /api/v1/media/upload
Content-Type: multipart/form-data

command=APPEND
media_id=9876543210987654321
segment_index=0
media=<binary_data>
```

**Response:**

```json
{
    "success": true,
    "data": {
        "segment_index": 0,
        "bytes_received": 524288
    }
}
```

**Step 3: Finalize**

```http
POST /api/v1/media/upload

{
    "command": "FINALIZE",
    "media_id": "9876543210987654321"
}
```

**Response:**

```json
{
    "success": true,
    "data": {
        "media_id": "9876543210987654321",
        "type": "image",
        "url": "https://cdn.twitter.com/media/xyz789.jpg",
        "thumbnail_url": "https://cdn.twitter.com/media/xyz789_thumb.jpg",
        "width": 1200,
        "height": 800,
        "status": "ready"
    }
}
```

#### GET /api/v1/media/{media_id}/status

Check media processing status (for videos).

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "media_id": "9876543210987654321",
        "status": "processing",
        "progress_percent": 65,
        "estimated_completion": "2024-06-20T17:47:00Z"
    }
}
```

---

### 5.8 🔔 Notification APIs

#### GET /api/v1/notifications

Get user's notifications.

**Query Parameters:**
- `cursor`: Pagination cursor
- `count`: Number of notifications (default 20, max 100)
- `types`: Filter by type (comma-separated: "like", "retweet", "follow", "mention", "reply")

**Response (200 OK):**

```json
{
    "success": true,
    "data": [
        {
            "notification_id": "notif_123456",
            "type": "like",
            "actor": {
                "user_id": "9876543210987654321",
                "username": "janedoe",
                "display_name": "Jane Doe",
                "profile_image": "https://cdn.twitter.com/profiles/xyz789.jpg"
            },
            "target_tweet": {
                "tweet_id": "1456789012345678901",
                "content": "Just shipped a new feature! 🚀"
            },
            "is_read": false,
            "created_at": "2024-06-20T17:00:00Z"
        },
        {
            "notification_id": "notif_123457",
            "type": "follow",
            "actor": {
                "user_id": "5555555555555555555",
                "username": "bobsmith",
                "display_name": "Bob Smith"
            },
            "is_read": true,
            "created_at": "2024-06-20T16:45:00Z"
        }
    ],
    "pagination": {
        "next_cursor": "eyJpZCI6Im5vdGlmXzEyMzQ1NiJ9",
        "has_more": true
    },
    "unread_count": 5
}
```

#### POST /api/v1/notifications/mark-read

Mark notifications as read.

**Request:**

```json
{
    "notification_ids": ["notif_123456", "notif_123457"],
    "mark_all": false
}
```

**Response (200 OK):**

```json
{
    "success": true,
    "data": {
        "marked_count": 2,
        "unread_count": 3
    }
}
```

---

## 6. Rate Limiting

### Rate Limits by Endpoint

| Endpoint Category | Limit | Window |
|-------------------|-------|--------|
| Timeline reads | 900 requests | 15 min |
| Tweet posts | 300 tweets | 3 hours |
| Likes | 1000 actions | 24 hours |
| Follows | 400 actions | 24 hours |
| Search | 450 requests | 15 min |
| Media upload | 30 uploads | 15 min |

### Rate Limit Headers

```http
X-Rate-Limit-Limit: 900
X-Rate-Limit-Remaining: 842
X-Rate-Limit-Reset: 1718905200
```

### Rate Limit Exceeded Response (429)

```json
{
    "success": false,
    "error": {
        "code": "RATE_LIMITED",
        "message": "Rate limit exceeded. Please wait before retrying.",
        "details": {
            "limit": 900,
            "remaining": 0,
            "reset_at": "2024-06-20T17:15:00Z",
            "retry_after": 300
        }
    }
}
```

---

## 7. Pagination Strategy

We use **cursor-based pagination** instead of offset-based for:
1. **Performance**: No counting required
2. **Consistency**: New items don't shift pages
3. **Efficiency**: Can use index seeks

### Cursor Structure (Base64 encoded)

```json
{
    "id": "1456789012345678901",
    "time": 1718901900,
    "score": 0.85
}
```

### Pagination Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         CURSOR-BASED PAGINATION                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Request 1: GET /timeline/home?count=20                                     │
│  Response: [tweet_20, tweet_19, ..., tweet_1]                               │
│            next_cursor: "eyJpZCI6InR3ZWV0XzEifQ=="                          │
│                                                                              │
│  Request 2: GET /timeline/home?count=20&cursor=eyJpZCI6InR3ZWV0XzEifQ==     │
│  Response: [tweet_40, tweet_39, ..., tweet_21]                              │
│            next_cursor: "eyJpZCI6InR3ZWV0XzIxIn0="                          │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  Why not offset-based?                                               │    │
│  │                                                                       │    │
│  │  OFFSET 0, LIMIT 20  →  [tweet_20 ... tweet_1]                       │    │
│  │  *new tweet posted*                                                   │    │
│  │  OFFSET 20, LIMIT 20 →  [tweet_20 ... tweet_1]  ← DUPLICATE!         │    │
│  │                                                                       │    │
│  │  With cursor:                                                         │    │
│  │  cursor=tweet_1       →  [tweet_40 ... tweet_21]  ← CORRECT!         │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 8. API Versioning

- **URL-based versioning**: `/api/v1/`, `/api/v2/`
- **Deprecation policy**: 12 months notice before removing version
- **Version header**: `X-API-Version: 2024-06-20` (for breaking changes within v1)

---

## 9. Summary

### API Count by Domain

| Domain | Endpoints | Most Called |
|--------|-----------|-------------|
| Auth | 3 | POST /login |
| Users | 5 | GET /users/{username} |
| Tweets | 4 | POST /tweets |
| Timeline | 2 | GET /timeline/home (highest traffic) |
| Social | 5 | POST /like |
| Search | 3 | GET /search/tweets |
| Media | 2 | POST /media/upload |
| Notifications | 2 | GET /notifications |

### Critical Path Latency Targets

| API | Target P50 | Target P99 |
|-----|------------|------------|
| GET /timeline/home | 30ms | 100ms |
| POST /tweets | 50ms | 200ms |
| POST /like | 30ms | 100ms |
| GET /search/tweets | 100ms | 300ms |

---

## What's Next?

Now that we have defined our APIs, let's build the initial (naive) system architecture and identify its problems.

**[Next: Basic HLD (V1) →](03-basic-hld.md)**












