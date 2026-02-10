# 🔌 API Design

> RESTful & Streaming APIs for the Video Processing Platform

[← Previous: Requirements & Entities](./01-requirements-and-entities.md) | [Next: Basic HLD →](./03-basic-hld-v1.md)

---

## 📋 API Overview

The platform exposes APIs across multiple domains:

```
┌─────────────────────────────────────────────────────────────────────┐
│                         API DOMAINS                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌────────────────┐  ┌────────────────┐  ┌────────────────┐       │
│   │   MANAGEMENT   │  │    INGESTION   │  │   STREAMING    │       │
│   ├────────────────┤  ├────────────────┤  ├────────────────┤       │
│   │ • Organizations│  │ • Camera RTSP  │  │ • Live View    │       │
│   │ • Sites        │  │ • Frame Upload │  │ • Playback     │       │
│   │ • Cameras      │  │ • Batch Import │  │ • WebSocket    │       │
│   │ • Users        │  │                │  │                │       │
│   └────────────────┘  └────────────────┘  └────────────────┘       │
│                                                                      │
│   ┌────────────────┐  ┌────────────────┐  ┌────────────────┐       │
│   │    DETECTION   │  │    ALERTING    │  │   ANALYTICS    │       │
│   ├────────────────┤  ├────────────────┤  ├────────────────┤       │
│   │ • Zones        │  │ • Alert Rules  │  │ • Dashboard    │       │
│   │ • Events       │  │ • Alerts       │  │ • Reports      │       │
│   │ • Search       │  │ • Webhooks     │  │ • Metrics      │       │
│   └────────────────┘  └────────────────┘  └────────────────┘       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔐 Authentication

All API requests require authentication via JWT Bearer token.

### Authentication Flow

```
┌─────────┐                          ┌─────────┐                    ┌─────────┐
│ Client  │                          │   API   │                    │  Auth   │
│         │                          │ Gateway │                    │ Service │
└────┬────┘                          └────┬────┘                    └────┬────┘
     │                                    │                              │
     │  POST /auth/login                  │                              │
     │  {email, password}                 │                              │
     │───────────────────────────────────▶│                              │
     │                                    │  Validate credentials        │
     │                                    │─────────────────────────────▶│
     │                                    │                              │
     │                                    │  {user, permissions}         │
     │                                    │◀─────────────────────────────│
     │                                    │                              │
     │  {access_token, refresh_token}     │                              │
     │◀───────────────────────────────────│                              │
     │                                    │                              │
     │  GET /api/v1/cameras               │                              │
     │  Authorization: Bearer <token>     │                              │
     │───────────────────────────────────▶│                              │
     │                                    │  Verify token                │
     │                                    │─────────────────────────────▶│
     │                                    │                              │
     │  {cameras: [...]}                  │  OK + permissions            │
     │◀───────────────────────────────────│◀─────────────────────────────│
     │                                    │                              │
```

### Login API

```http
POST /api/v1/auth/login
Content-Type: application/json
```

**Request:**
```json
{
  "email": "john.doe@acme.com",
  "password": "secure_password_123",
  "mfa_code": "123456"
}
```

**Response (200 OK):**
```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expires_in": 3600,
  "token_type": "Bearer",
  "user": {
    "id": "user_001",
    "email": "john.doe@acme.com",
    "name": "John Doe",
    "role": "ADMIN",
    "org_id": "org_a1b2c3d4-e5f6-7890-abcd-ef1234567890"
  }
}
```

---

## 📦 Standard Response Format

### Success Response

```json
{
  "success": true,
  "data": { ... },
  "meta": {
    "request_id": "req_abc123",
    "timestamp": "2024-06-20T15:30:00Z"
  }
}
```

### Paginated Response

```json
{
  "success": true,
  "data": [ ... ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 150,
    "total_pages": 8,
    "has_next": true,
    "has_prev": false,
    "next_cursor": "eyJsYXN0X2lkIjoiY2FtXzEyMyJ9"
  },
  "meta": {
    "request_id": "req_abc123",
    "timestamp": "2024-06-20T15:30:00Z"
  }
}
```

### Error Response

```json
{
  "success": false,
  "error": {
    "code": "CAMERA_NOT_FOUND",
    "message": "Camera with ID 'cam_xyz' does not exist",
    "details": {
      "camera_id": "cam_xyz"
    }
  },
  "meta": {
    "request_id": "req_abc123",
    "timestamp": "2024-06-20T15:30:00Z"
  }
}
```

---

## 🚨 Error Codes

| HTTP Status | Error Code | Description |
|-------------|------------|-------------|
| 400 | INVALID_REQUEST | Malformed request body |
| 400 | VALIDATION_FAILED | Field validation failed |
| 401 | UNAUTHORIZED | Missing or invalid token |
| 401 | TOKEN_EXPIRED | Access token expired |
| 403 | FORBIDDEN | Insufficient permissions |
| 404 | NOT_FOUND | Resource not found |
| 404 | CAMERA_NOT_FOUND | Camera doesn't exist |
| 404 | SITE_NOT_FOUND | Site doesn't exist |
| 409 | CONFLICT | Resource already exists |
| 409 | CAMERA_OFFLINE | Camera is not connected |
| 422 | UNPROCESSABLE | Business logic error |
| 429 | RATE_LIMITED | Too many requests |
| 500 | INTERNAL_ERROR | Server error |
| 503 | SERVICE_UNAVAILABLE | Service temporarily down |

---

## 📷 Camera Management APIs

### List Cameras

```http
GET /api/v1/cameras
Authorization: Bearer <token>
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| site_id | UUID | Filter by site |
| status | string | ONLINE, OFFLINE, ERROR |
| page | int | Page number (default: 1) |
| page_size | int | Items per page (default: 20, max: 100) |
| sort | string | Field to sort by |
| order | string | asc or desc |

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
      "site_id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
      "name": "Lobby Entrance - Camera 1",
      "status": "ONLINE",
      "resolution": "1920x1080",
      "fps": 15,
      "last_seen": "2024-06-20T15:45:32Z",
      "thumbnail_url": "https://cdn.example.com/live/cam_c3d4e5f6.jpg"
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 45,
    "total_pages": 3
  }
}
```

### Create Camera

```http
POST /api/v1/cameras
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "site_id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
  "name": "Parking Lot - Camera 5",
  "stream_url": "rtsp://192.168.1.105:554/stream1",
  "protocol": "RTSP",
  "credentials": {
    "username": "admin",
    "password": "camera_pass_123"
  },
  "config": {
    "fps": 15,
    "bitrate_kbps": 4000
  }
}
```

**Response (201 Created):**
```json
{
  "success": true,
  "data": {
    "id": "cam_new12345-a7b8-9012-cdef-345678901234",
    "site_id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
    "name": "Parking Lot - Camera 5",
    "stream_url": "rtsp://192.168.1.105:554/stream1",
    "protocol": "RTSP",
    "status": "CONNECTING",
    "created_at": "2024-06-20T16:00:00Z"
  }
}
```

### Get Camera Details

```http
GET /api/v1/cameras/{camera_id}
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
    "site_id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
    "site": {
      "id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
      "name": "Downtown Office - Building A"
    },
    "name": "Lobby Entrance - Camera 1",
    "stream_url": "rtsp://192.168.1.100:554/stream1",
    "protocol": "RTSP",
    "status": "ONLINE",
    "resolution": "1920x1080",
    "fps": 15,
    "codec": "H.264",
    "config": {
      "bitrate_kbps": 4000,
      "night_mode": "auto"
    },
    "stats": {
      "uptime_percent": 99.8,
      "avg_latency_ms": 45,
      "frames_processed_24h": 1296000,
      "events_24h": 23
    },
    "last_seen": "2024-06-20T15:45:32Z",
    "created_at": "2024-02-01T10:30:00Z"
  }
}
```

### Update Camera

```http
PATCH /api/v1/cameras/{camera_id}
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "name": "Lobby Entrance - Main Camera",
  "config": {
    "fps": 20
  }
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
    "name": "Lobby Entrance - Main Camera",
    "config": {
      "bitrate_kbps": 4000,
      "night_mode": "auto",
      "fps": 20
    },
    "updated_at": "2024-06-20T16:05:00Z"
  }
}
```

### Delete Camera

```http
DELETE /api/v1/cameras/{camera_id}
Authorization: Bearer <token>
```

**Response (204 No Content)**

---

## 🎥 Video Streaming APIs

### Get Live Stream URL

```http
GET /api/v1/cameras/{camera_id}/live
Authorization: Bearer <token>
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| quality | string | high, medium, low |
| protocol | string | hls, webrtc, rtsp |

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
    "stream_type": "HLS",
    "stream_url": "https://stream.example.com/live/cam_c3d4/playlist.m3u8",
    "quality": "high",
    "expires_at": "2024-06-20T16:30:00Z",
    "token": "stream_token_xyz123"
  }
}
```

### Get Video Playback

```http
GET /api/v1/cameras/{camera_id}/playback
Authorization: Bearer <token>
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| start_time | ISO8601 | Playback start time |
| end_time | ISO8601 | Playback end time (optional) |
| quality | string | high, medium, low |

**Request Example:**
```http
GET /api/v1/cameras/cam_c3d4e5f6/playback?start_time=2024-06-20T14:00:00Z&end_time=2024-06-20T14:30:00Z
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
    "stream_url": "https://stream.example.com/playback/cam_c3d4/1718888400-1718890200.m3u8",
    "start_time": "2024-06-20T14:00:00Z",
    "end_time": "2024-06-20T14:30:00Z",
    "duration_seconds": 1800,
    "segments": [
      {
        "id": "seg_001",
        "start_time": "2024-06-20T14:00:00Z",
        "duration_ms": 300000
      },
      {
        "id": "seg_002",
        "start_time": "2024-06-20T14:05:00Z",
        "duration_ms": 300000
      }
    ],
    "events_in_range": 5,
    "expires_at": "2024-06-20T17:00:00Z"
  }
}
```

### List Video Segments

```http
GET /api/v1/cameras/{camera_id}/segments
Authorization: Bearer <token>
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| start_time | ISO8601 | Range start |
| end_time | ISO8601 | Range end |
| has_events | boolean | Only segments with events |
| page | int | Page number |

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": "seg_d4e5f6a7-b8c9-0123-def4-567890123456",
      "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
      "start_time": "2024-06-20T15:00:00Z",
      "end_time": "2024-06-20T15:05:00Z",
      "duration_ms": 300000,
      "storage_tier": "HOT",
      "size_bytes": 150000000,
      "thumbnail_url": "https://cdn.example.com/thumbs/seg_d4e5f6a7.jpg",
      "event_count": 2
    }
  ],
  "pagination": {
    "page": 1,
    "total_items": 288
  }
}
```

---

## 🎯 Detection Zone APIs

### List Zones for Camera

```http
GET /api/v1/cameras/{camera_id}/zones
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": "zone_001",
      "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
      "name": "Restricted Area A",
      "zone_type": "POLYGON",
      "coordinates": [
        {"x": 100, "y": 200},
        {"x": 500, "y": 200},
        {"x": 500, "y": 600},
        {"x": 100, "y": 600}
      ],
      "detection_cfg": {
        "detect_types": ["PERSON"],
        "trigger_on": "ENTER"
      },
      "color": "#FF5733",
      "enabled": true
    }
  ]
}
```

### Create Detection Zone

```http
POST /api/v1/cameras/{camera_id}/zones
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "name": "Exit Door Zone",
  "zone_type": "LINE",
  "coordinates": [
    {"x": 800, "y": 100},
    {"x": 800, "y": 700}
  ],
  "detection_cfg": {
    "detect_types": ["PERSON"],
    "trigger_on": "CROSS",
    "direction": "LEFT_TO_RIGHT"
  },
  "color": "#3498DB",
  "enabled": true
}
```

**Response (201 Created):**
```json
{
  "success": true,
  "data": {
    "id": "zone_002",
    "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
    "name": "Exit Door Zone",
    "zone_type": "LINE",
    "coordinates": [
      {"x": 800, "y": 100},
      {"x": 800, "y": 700}
    ],
    "detection_cfg": {
      "detect_types": ["PERSON"],
      "trigger_on": "CROSS",
      "direction": "LEFT_TO_RIGHT"
    },
    "color": "#3498DB",
    "enabled": true,
    "created_at": "2024-06-20T16:10:00Z"
  }
}
```

---

## ⚡ Event APIs

### List Events

```http
GET /api/v1/events
Authorization: Bearer <token>
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| camera_id | UUID | Filter by camera |
| site_id | UUID | Filter by site |
| event_type | string | Event type filter |
| severity | string | LOW, MEDIUM, HIGH, CRITICAL |
| status | string | ACTIVE, RESOLVED, FALSE_POSITIVE |
| start_time | ISO8601 | Time range start |
| end_time | ISO8601 | Time range end |
| page | int | Page number |
| page_size | int | Items per page |

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
      "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
      "camera": {
        "id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
        "name": "Lobby Entrance - Camera 1"
      },
      "site_id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
      "event_type": "INTRUSION",
      "severity": "HIGH",
      "start_time": "2024-06-20T15:02:30Z",
      "end_time": "2024-06-20T15:02:45Z",
      "status": "ACTIVE",
      "clip_url": "https://cdn.example.com/clips/evt_f6a7b8c9.mp4",
      "thumbnail_url": "https://cdn.example.com/thumbs/evt_f6a7b8c9.jpg",
      "metadata": {
        "zone_name": "Restricted Area A",
        "person_count": 1
      },
      "created_at": "2024-06-20T15:02:31Z"
    }
  ],
  "pagination": {
    "page": 1,
    "total_items": 156
  }
}
```

### Get Event Details

```http
GET /api/v1/events/{event_id}
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
    "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
    "camera": {
      "id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
      "name": "Lobby Entrance - Camera 1",
      "site": {
        "id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
        "name": "Downtown Office - Building A"
      }
    },
    "event_type": "INTRUSION",
    "severity": "HIGH",
    "start_time": "2024-06-20T15:02:30Z",
    "end_time": "2024-06-20T15:02:45Z",
    "status": "ACTIVE",
    "detections": [
      {
        "id": "det_e5f6a7b8-c9d0-1234-ef56-789012345678",
        "timestamp": "2024-06-20T15:02:34.567Z",
        "object_type": "PERSON",
        "confidence": 0.94,
        "bounding_box": {"x": 450, "y": 200, "width": 120, "height": 280}
      }
    ],
    "clip_url": "https://cdn.example.com/clips/evt_f6a7b8c9.mp4",
    "thumbnail_url": "https://cdn.example.com/thumbs/evt_f6a7b8c9.jpg",
    "related_events": [
      {
        "id": "evt_previous123",
        "event_type": "LOITERING",
        "start_time": "2024-06-20T15:00:00Z"
      }
    ],
    "alerts": [
      {
        "id": "alert_a7b8c9d0-e1f2-3456-7890-123456789012",
        "status": "SENT",
        "acknowledged": true
      }
    ],
    "created_at": "2024-06-20T15:02:31Z"
  }
}
```

### Update Event Status

```http
PATCH /api/v1/events/{event_id}
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "status": "RESOLVED",
  "resolution_notes": "Authorized maintenance personnel"
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
    "status": "RESOLVED",
    "resolution_notes": "Authorized maintenance personnel",
    "resolved_by": "user_001",
    "resolved_at": "2024-06-20T15:10:00Z"
  }
}
```

---

## 🔔 Alert APIs

### List Alerts

```http
GET /api/v1/alerts
Authorization: Bearer <token>
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| status | string | PENDING, SENT, FAILED |
| acknowledged | boolean | Filter by ack status |
| start_time | ISO8601 | Time range start |
| end_time | ISO8601 | Time range end |

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": "alert_a7b8c9d0-e1f2-3456-7890-123456789012",
      "event_id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
      "event": {
        "id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
        "event_type": "INTRUSION",
        "severity": "HIGH"
      },
      "rule_id": "rule_12345678-abcd-ef12-3456-789012345678",
      "channels": ["EMAIL", "SMS", "PUSH"],
      "status": "SENT",
      "sent_at": "2024-06-20T15:02:33Z",
      "acknowledged": true,
      "ack_by": "user_001",
      "ack_at": "2024-06-20T15:03:15Z",
      "message": "INTRUSION ALERT: Unauthorized person detected",
      "created_at": "2024-06-20T15:02:32Z"
    }
  ]
}
```

### Acknowledge Alert

```http
POST /api/v1/alerts/{alert_id}/acknowledge
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "notes": "Investigating the incident"
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "id": "alert_a7b8c9d0-e1f2-3456-7890-123456789012",
    "acknowledged": true,
    "ack_by": "user_001",
    "ack_at": "2024-06-20T15:03:15Z",
    "ack_notes": "Investigating the incident"
  }
}
```

---

## 📜 Alert Rule APIs

### List Alert Rules

```http
GET /api/v1/alert-rules
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": [
    {
      "id": "rule_12345678-abcd-ef12-3456-789012345678",
      "name": "After-hours Intrusion Detection",
      "description": "Alert on any person detected in restricted areas after business hours",
      "event_types": ["INTRUSION", "PERIMETER_BREACH"],
      "cameras": ["cam_c3d4e5f6-a7b8-9012-cdef-345678901234"],
      "enabled": true,
      "alert_count_24h": 3,
      "created_at": "2024-03-01T09:00:00Z"
    }
  ]
}
```

### Create Alert Rule

```http
POST /api/v1/alert-rules
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "name": "Weekend Perimeter Alert",
  "description": "Alert on perimeter breach during weekends",
  "event_types": ["PERIMETER_BREACH"],
  "cameras": ["cam_c3d4e5f6-a7b8-9012-cdef-345678901234"],
  "zones": ["zone_001"],
  "schedule": {
    "type": "recurring",
    "days": ["SAT", "SUN"],
    "start_time": "00:00",
    "end_time": "23:59",
    "timezone": "America/Los_Angeles"
  },
  "conditions": {
    "min_confidence": 0.80
  },
  "actions": {
    "notify": {
      "users": ["user_001"],
      "channels": ["EMAIL", "PUSH"]
    }
  },
  "enabled": true,
  "cooldown_sec": 600
}
```

**Response (201 Created):**
```json
{
  "success": true,
  "data": {
    "id": "rule_newrule12-abcd-ef12-3456-789012345678",
    "name": "Weekend Perimeter Alert",
    "enabled": true,
    "created_at": "2024-06-20T16:30:00Z"
  }
}
```

---

## 🔍 Search APIs

### Search Events (Text/Filter)

```http
POST /api/v1/search/events
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "query": "person near entrance",
  "filters": {
    "camera_ids": ["cam_c3d4e5f6-a7b8-9012-cdef-345678901234"],
    "event_types": ["INTRUSION", "LOITERING"],
    "time_range": {
      "start": "2024-06-19T00:00:00Z",
      "end": "2024-06-20T23:59:59Z"
    },
    "severity": ["HIGH", "CRITICAL"]
  },
  "page": 1,
  "page_size": 20
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "results": [
      {
        "id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
        "score": 0.95,
        "highlights": ["<em>person</em> detected near <em>entrance</em>"],
        "event_type": "INTRUSION",
        "camera_name": "Lobby Entrance - Camera 1",
        "timestamp": "2024-06-20T15:02:30Z",
        "thumbnail_url": "https://cdn.example.com/thumbs/evt_f6a7b8c9.jpg"
      }
    ],
    "facets": {
      "event_types": {
        "INTRUSION": 45,
        "LOITERING": 23,
        "CROWD_GATHERING": 8
      },
      "cameras": {
        "cam_c3d4e5f6": 30,
        "cam_other123": 46
      }
    }
  },
  "pagination": {
    "page": 1,
    "total_items": 76
  }
}
```

### Visual Similarity Search

```http
POST /api/v1/search/visual
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "reference_type": "detection",
  "reference_id": "det_e5f6a7b8-c9d0-1234-ef56-789012345678",
  "object_type": "PERSON",
  "time_range": {
    "start": "2024-06-20T00:00:00Z",
    "end": "2024-06-20T23:59:59Z"
  },
  "camera_ids": null,
  "threshold": 0.75,
  "limit": 50
}
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "reference": {
      "id": "det_e5f6a7b8-c9d0-1234-ef56-789012345678",
      "thumbnail_url": "https://cdn.example.com/dets/det_e5f6a7b8.jpg"
    },
    "matches": [
      {
        "detection_id": "det_match001",
        "similarity_score": 0.92,
        "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
        "camera_name": "Lobby Entrance - Camera 1",
        "timestamp": "2024-06-20T14:45:00Z",
        "thumbnail_url": "https://cdn.example.com/dets/det_match001.jpg",
        "event_id": "evt_related001"
      },
      {
        "detection_id": "det_match002",
        "similarity_score": 0.88,
        "camera_id": "cam_parking01",
        "camera_name": "Parking Lot - Camera 2",
        "timestamp": "2024-06-20T14:30:00Z",
        "thumbnail_url": "https://cdn.example.com/dets/det_match002.jpg",
        "event_id": null
      }
    ]
  }
}
```

---

## 📊 Analytics APIs

### Get Dashboard Stats

```http
GET /api/v1/analytics/dashboard
Authorization: Bearer <token>
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| site_id | UUID | Filter by site |
| period | string | today, week, month |

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "period": "today",
    "cameras": {
      "total": 45,
      "online": 43,
      "offline": 2
    },
    "events": {
      "total": 156,
      "by_severity": {
        "CRITICAL": 2,
        "HIGH": 15,
        "MEDIUM": 45,
        "LOW": 94
      },
      "by_type": {
        "INTRUSION": 12,
        "LOITERING": 34,
        "CROWD_GATHERING": 8,
        "PERIMETER_BREACH": 5
      }
    },
    "alerts": {
      "total": 23,
      "acknowledged": 20,
      "pending": 3
    },
    "storage": {
      "used_tb": 12.5,
      "available_tb": 87.5,
      "hot_tier_gb": 2500,
      "warm_tier_gb": 10000
    },
    "trends": {
      "events_hourly": [
        {"hour": "00:00", "count": 5},
        {"hour": "01:00", "count": 3}
      ]
    }
  }
}
```

### Get Camera Analytics

```http
GET /api/v1/analytics/cameras/{camera_id}
Authorization: Bearer <token>
```

**Query Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| period | string | hour, day, week, month |
| metrics | string[] | events, detections, uptime |

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
    "period": "day",
    "metrics": {
      "uptime_percent": 99.8,
      "total_frames_processed": 1296000,
      "avg_processing_latency_ms": 42,
      "events_generated": 23,
      "detections_count": 45678
    },
    "timeseries": {
      "hourly_detections": [
        {"timestamp": "2024-06-20T00:00:00Z", "count": 1234},
        {"timestamp": "2024-06-20T01:00:00Z", "count": 890}
      ],
      "hourly_events": [
        {"timestamp": "2024-06-20T00:00:00Z", "count": 1},
        {"timestamp": "2024-06-20T01:00:00Z", "count": 0}
      ]
    },
    "heatmap": {
      "resolution": {"width": 192, "height": 108},
      "data": [[0, 0, 1, 2, ...], ...]
    }
  }
}
```

---

## 🔄 WebSocket APIs

### Real-time Event Stream

```
WebSocket: wss://api.example.com/ws/events
```

**Connection with Auth:**
```javascript
const ws = new WebSocket('wss://api.example.com/ws/events', {
  headers: {
    'Authorization': 'Bearer <token>'
  }
});
```

**Subscribe to Events:**
```json
{
  "action": "subscribe",
  "channels": ["events", "alerts"],
  "filters": {
    "site_ids": ["site_b2c3d4e5-f6a7-8901-bcde-f23456789012"],
    "severity": ["HIGH", "CRITICAL"]
  }
}
```

**Event Message:**
```json
{
  "type": "event",
  "timestamp": "2024-06-20T15:02:31Z",
  "data": {
    "id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
    "event_type": "INTRUSION",
    "severity": "HIGH",
    "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
    "camera_name": "Lobby Entrance - Camera 1",
    "thumbnail_url": "https://cdn.example.com/thumbs/evt_f6a7b8c9.jpg"
  }
}
```

**Alert Message:**
```json
{
  "type": "alert",
  "timestamp": "2024-06-20T15:02:33Z",
  "data": {
    "id": "alert_a7b8c9d0-e1f2-3456-7890-123456789012",
    "event_id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
    "severity": "HIGH",
    "message": "INTRUSION ALERT: Unauthorized person detected"
  }
}
```

### Live Detection Stream

```
WebSocket: wss://api.example.com/ws/cameras/{camera_id}/detections
```

**Detection Message (sent per frame with detections):**
```json
{
  "type": "detections",
  "timestamp": "2024-06-20T15:02:34.567Z",
  "frame_number": 2284,
  "detections": [
    {
      "id": "det_temp_001",
      "object_type": "PERSON",
      "confidence": 0.94,
      "bounding_box": {"x": 450, "y": 200, "width": 120, "height": 280},
      "track_id": "trk_f6a7b8c9"
    }
  ]
}
```

---

## 📈 Rate Limiting

| Endpoint Category | Rate Limit | Window |
|-------------------|------------|--------|
| Authentication | 10 req | per minute |
| Read Operations | 1000 req | per minute |
| Write Operations | 100 req | per minute |
| Search Operations | 60 req | per minute |
| Streaming URLs | 100 req | per minute |
| Analytics | 30 req | per minute |

**Rate Limit Headers:**
```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 950
X-RateLimit-Reset: 1718895600
```

---

## 📍 Navigation

| Previous | Up | Next |
|----------|-----|------|
| [← Requirements & Entities](./01-requirements-and-entities.md) | [README](../README.md) | [Basic HLD →](./03-basic-hld-v1.md) |












