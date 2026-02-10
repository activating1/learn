# 📋 Requirements & Entities

> Defining what we're building and the data that powers it

[← Back to README](../README.md) | [Next: API Design →](./02-api-design.md)

---

## 🎯 Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Camera Registration | Register cameras with connection details, location, and configuration |
| FR-02 | Video Ingestion | Ingest live video streams from multiple protocols (RTSP, RTMP, HLS) |
| FR-03 | Real-time Processing | Process video frames through ML models with <100ms latency |
| FR-04 | Object Detection | Detect and track objects (people, vehicles, faces) in video |
| FR-05 | Event Detection | Identify events (intrusion, loitering, crowd gathering) |
| FR-06 | Alert Generation | Generate real-time alerts based on configured rules |
| FR-07 | Video Storage | Store video with configurable retention policies |
| FR-08 | Video Playback | Stream historical video with seeking capability |
| FR-09 | Video Search | Search video by time, camera, events, or visual similarity |
| FR-10 | Zone Configuration | Define detection zones and rules per camera |
| FR-11 | User Management | Manage users, roles, and permissions |
| FR-12 | Dashboard & Analytics | View real-time stats and historical analytics |

---

## ⚡ Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Ingestion Latency** | < 500ms end-to-end | Real-time monitoring requires live feeds |
| **Processing Latency** | < 100ms per frame | Alerts must be timely for security response |
| **Alert Delivery** | < 2 seconds | Security teams need immediate notification |
| **System Availability** | 99.95% uptime | Security systems can't have downtime |
| **Video Storage Retention** | 30 days default | Compliance and investigation needs |
| **Playback Start Time** | < 3 seconds | Quick access during incidents |
| **Concurrent Cameras** | 100,000+ | Enterprise scale deployment |
| **Search Latency** | < 5 seconds | Fast incident investigation |
| **GPU Utilization** | > 80% | Cost efficiency on expensive hardware |
| **Storage Cost** | < $15/camera/month | Economic viability at scale |

---

## 📊 Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              ENTITY RELATIONSHIPS                                │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌──────────────┐         ┌──────────────┐         ┌──────────────┐           │
│   │  Organization│◄────────┤    Site      │◄────────┤   Camera     │           │
│   │              │ 1    N  │              │ 1    N  │              │           │
│   └──────────────┘         └──────────────┘         └──────┬───────┘           │
│          │                        │                        │                    │
│          │                        │                        │ 1                  │
│          │                        │                        │                    │
│          │                        │                        ▼ N                  │
│          │                        │               ┌──────────────┐              │
│          │                        │               │ VideoSegment │              │
│          │                        │               │              │              │
│          │                        │               └──────┬───────┘              │
│          │                        │                      │                      │
│          │                        │                      │ 1                    │
│          │                        │                      │                      │
│          │                        │                      ▼ N                    │
│          │                        │               ┌──────────────┐              │
│          │                        │               │    Frame     │              │
│          │                        │               │              │              │
│          │                        │               └──────┬───────┘              │
│          │                        │                      │                      │
│          │                        │                      │ 1                    │
│          │                        │                      │                      │
│          │                        │                      ▼ N                    │
│          │                        │               ┌──────────────┐              │
│          │                        │               │  Detection   │              │
│          │                        │               │              │              │
│          │                        │               └──────┬───────┘              │
│          │                        │                      │                      │
│          │                        │                      │ N                    │
│          │                        │                      │                      │
│          │                        │                      ▼ 1                    │
│          │                        │               ┌──────────────┐              │
│          │                        └──────────────▶│    Event     │              │
│          │                          triggers      │              │              │
│          │                                        └──────┬───────┘              │
│          │                                               │                      │
│          │                                               │ 1                    │
│          │                                               │                      │
│          │                                               ▼ N                    │
│          │                                        ┌──────────────┐              │
│          └───────────────────────────────────────▶│    Alert     │              │
│                         receives                  │              │              │
│                                                   └──────────────┘              │
│                                                                                  │
│                                                                                  │
│   ┌──────────────┐         ┌──────────────┐         ┌──────────────┐           │
│   │     User     │◄────────┤   AlertRule  │─────────▶│DetectionZone│           │
│   │              │ creates │              │ applies  │              │           │
│   └──────────────┘         └──────────────┘         └──────────────┘           │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📝 Entity Schemas

### 1. Organization

> Top-level tenant that owns all resources

```
┌─────────────────────────────────────────────────────────┐
│                     Organization                         │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ name          │ VARCHAR(255) │ NOT NULL                 │
│ plan          │ ENUM         │ FREE, PRO, ENTERPRISE    │
│ settings      │ JSONB        │ org-level config         │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
│ updated_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
{
  "id": "org_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "name": "Acme Security Corp",
  "plan": "ENTERPRISE",
  "settings": {
    "retention_days": 30,
    "max_cameras": 10000,
    "features": ["face_recognition", "license_plate", "analytics"],
    "alert_channels": ["email", "sms", "webhook"]
  },
  "created_at": "2024-01-15T08:00:00Z",
  "updated_at": "2024-06-20T14:30:00Z"
}
```

---

### 2. Site

> Physical location containing cameras

```
┌─────────────────────────────────────────────────────────┐
│                         Site                             │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ org_id        │ UUID         │ FK → Organization        │
│ name          │ VARCHAR(255) │ NOT NULL                 │
│ address       │ TEXT         │ physical location        │
│ timezone      │ VARCHAR(50)  │ e.g., America/New_York   │
│ geo_location  │ POINT        │ lat/long coordinates     │
│ metadata      │ JSONB        │ custom attributes        │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
{
  "id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
  "org_id": "org_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "name": "Downtown Office - Building A",
  "address": "123 Main Street, San Francisco, CA 94102",
  "timezone": "America/Los_Angeles",
  "geo_location": {
    "latitude": 37.7749,
    "longitude": -122.4194
  },
  "metadata": {
    "floors": 5,
    "security_level": "high",
    "contact": "john.doe@acme.com"
  },
  "created_at": "2024-02-01T10:00:00Z"
}
```

---

### 3. Camera

> Video capture device with connection and configuration details

```
┌─────────────────────────────────────────────────────────┐
│                        Camera                            │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ site_id       │ UUID         │ FK → Site                │
│ name          │ VARCHAR(255) │ NOT NULL                 │
│ stream_url    │ TEXT         │ RTSP/RTMP URL            │
│ protocol      │ ENUM         │ RTSP, RTMP, HLS, WEBRTC  │
│ status        │ ENUM         │ ONLINE, OFFLINE, ERROR   │
│ resolution    │ VARCHAR(20)  │ e.g., 1920x1080          │
│ fps           │ INTEGER      │ frames per second        │
│ codec         │ VARCHAR(20)  │ H.264, H.265, VP9        │
│ credentials   │ JSONB        │ encrypted auth info      │
│ config        │ JSONB        │ camera-specific config   │
│ last_seen     │ TIMESTAMP    │ last successful frame    │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
{
  "id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
  "site_id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
  "name": "Lobby Entrance - Camera 1",
  "stream_url": "rtsp://192.168.1.100:554/stream1",
  "protocol": "RTSP",
  "status": "ONLINE",
  "resolution": "1920x1080",
  "fps": 15,
  "codec": "H.264",
  "credentials": {
    "username": "admin",
    "password_encrypted": "enc_xxxxxxxxxxxxx"
  },
  "config": {
    "bitrate_kbps": 4000,
    "night_mode": "auto",
    "ptz_enabled": false,
    "audio_enabled": true
  },
  "last_seen": "2024-06-20T15:45:32Z",
  "created_at": "2024-02-01T10:30:00Z"
}
```

---

### 4. VideoSegment

> Chunk of recorded video (typically 1-5 minutes)

```
┌─────────────────────────────────────────────────────────┐
│                     VideoSegment                         │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ camera_id     │ UUID         │ FK → Camera              │
│ start_time    │ TIMESTAMP    │ segment start            │
│ end_time      │ TIMESTAMP    │ segment end              │
│ duration_ms   │ INTEGER      │ length in milliseconds   │
│ storage_path  │ TEXT         │ S3/MinIO path            │
│ storage_tier  │ ENUM         │ HOT, WARM, COLD          │
│ size_bytes    │ BIGINT       │ file size                │
│ frame_count   │ INTEGER      │ total frames             │
│ thumbnail_url │ TEXT         │ preview image            │
│ metadata      │ JSONB        │ encoding info            │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
{
  "id": "seg_d4e5f6a7-b8c9-0123-def4-567890123456",
  "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
  "start_time": "2024-06-20T15:00:00Z",
  "end_time": "2024-06-20T15:05:00Z",
  "duration_ms": 300000,
  "storage_path": "s3://video-hot/2024/06/20/cam_c3d4/1718895600.mp4",
  "storage_tier": "HOT",
  "size_bytes": 150000000,
  "frame_count": 4500,
  "thumbnail_url": "https://cdn.example.com/thumbs/seg_d4e5f6a7.jpg",
  "metadata": {
    "codec": "H.264",
    "bitrate_kbps": 4000,
    "resolution": "1920x1080",
    "has_audio": true,
    "keyframe_interval": 30
  },
  "created_at": "2024-06-20T15:05:01Z"
}
```

---

### 5. Detection

> Individual object detected in a frame

```
┌─────────────────────────────────────────────────────────┐
│                       Detection                          │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ camera_id     │ UUID         │ FK → Camera              │
│ segment_id    │ UUID         │ FK → VideoSegment        │
│ timestamp     │ TIMESTAMP    │ frame time (ms precision)│
│ frame_number  │ INTEGER      │ frame index in segment   │
│ object_type   │ ENUM         │ PERSON, VEHICLE, FACE... │
│ confidence    │ FLOAT        │ 0.0 - 1.0                │
│ bounding_box  │ JSONB        │ {x, y, width, height}    │
│ track_id      │ UUID         │ object tracking ID       │
│ embedding     │ VECTOR(512)  │ visual embedding         │
│ attributes    │ JSONB        │ object attributes        │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘

Partitioned by: timestamp (daily partitions)
Index: (camera_id, timestamp), (track_id), GIN(attributes)
```

**Example JSON:**
```json
{
  "id": "det_e5f6a7b8-c9d0-1234-ef56-789012345678",
  "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
  "segment_id": "seg_d4e5f6a7-b8c9-0123-def4-567890123456",
  "timestamp": "2024-06-20T15:02:34.567Z",
  "frame_number": 2284,
  "object_type": "PERSON",
  "confidence": 0.94,
  "bounding_box": {
    "x": 450,
    "y": 200,
    "width": 120,
    "height": 280
  },
  "track_id": "trk_f6a7b8c9-d0e1-2345-f678-901234567890",
  "embedding": [0.123, -0.456, 0.789, ...],
  "attributes": {
    "gender": "male",
    "age_range": "30-40",
    "clothing_color": "blue",
    "carrying_bag": true
  },
  "created_at": "2024-06-20T15:02:34.600Z"
}
```

---

### 6. Event

> Significant occurrence detected from one or more detections

```
┌─────────────────────────────────────────────────────────┐
│                         Event                            │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ camera_id     │ UUID         │ FK → Camera              │
│ site_id       │ UUID         │ FK → Site                │
│ event_type    │ ENUM         │ see event types below    │
│ severity      │ ENUM         │ LOW, MEDIUM, HIGH, CRIT  │
│ start_time    │ TIMESTAMP    │ event start              │
│ end_time      │ TIMESTAMP    │ event end (nullable)     │
│ status        │ ENUM         │ ACTIVE, RESOLVED, FALSE  │
│ detections    │ UUID[]       │ related detection IDs    │
│ clip_url      │ TEXT         │ event video clip         │
│ thumbnail_url │ TEXT         │ event snapshot           │
│ metadata      │ JSONB        │ event-specific data      │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Event Types:**
```
┌────────────────────────────────────────────────────────┐
│ Event Type          │ Description                      │
├────────────────────────────────────────────────────────┤
│ INTRUSION           │ Unauthorized zone entry          │
│ LOITERING           │ Person lingering in area         │
│ CROWD_GATHERING     │ Unusual crowd formation          │
│ PERIMETER_BREACH    │ Boundary crossing detected       │
│ OBJECT_LEFT_BEHIND  │ Unattended object                │
│ VEHICLE_WRONG_WAY   │ Vehicle moving wrong direction   │
│ FALL_DETECTED       │ Person fall detected             │
│ FIRE_SMOKE          │ Fire or smoke detected           │
│ VANDALISM           │ Suspicious activity              │
│ FACE_RECOGNIZED     │ Known face detected              │
│ LICENSE_PLATE       │ Vehicle plate recognized         │
└────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
{
  "id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
  "camera_id": "cam_c3d4e5f6-a7b8-9012-cdef-345678901234",
  "site_id": "site_b2c3d4e5-f6a7-8901-bcde-f23456789012",
  "event_type": "INTRUSION",
  "severity": "HIGH",
  "start_time": "2024-06-20T15:02:30Z",
  "end_time": "2024-06-20T15:02:45Z",
  "status": "ACTIVE",
  "detections": [
    "det_e5f6a7b8-c9d0-1234-ef56-789012345678",
    "det_e5f6a7b8-c9d0-1234-ef56-789012345679"
  ],
  "clip_url": "https://cdn.example.com/clips/evt_f6a7b8c9.mp4",
  "thumbnail_url": "https://cdn.example.com/thumbs/evt_f6a7b8c9.jpg",
  "metadata": {
    "zone_name": "Restricted Area A",
    "person_count": 1,
    "duration_seconds": 15,
    "triggered_rule_id": "rule_xyz123"
  },
  "created_at": "2024-06-20T15:02:31Z"
}
```

---

### 7. Alert

> Notification sent to users about an event

```
┌─────────────────────────────────────────────────────────┐
│                         Alert                            │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ event_id      │ UUID         │ FK → Event               │
│ rule_id       │ UUID         │ FK → AlertRule           │
│ recipients    │ JSONB        │ list of recipients       │
│ channels      │ TEXT[]       │ EMAIL, SMS, PUSH, WEBHOOK│
│ status        │ ENUM         │ PENDING, SENT, FAILED    │
│ sent_at       │ TIMESTAMP    │ when delivered           │
│ acknowledged  │ BOOLEAN      │ user acknowledged        │
│ ack_by        │ UUID         │ FK → User                │
│ ack_at        │ TIMESTAMP    │ acknowledgment time      │
│ message       │ TEXT         │ alert message content    │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
{
  "id": "alert_a7b8c9d0-e1f2-3456-7890-123456789012",
  "event_id": "evt_f6a7b8c9-d0e1-2345-f678-901234567890",
  "rule_id": "rule_12345678-abcd-ef12-3456-789012345678",
  "recipients": [
    {"user_id": "user_001", "email": "security@acme.com"},
    {"user_id": "user_002", "phone": "+1-555-0100"}
  ],
  "channels": ["EMAIL", "SMS", "PUSH"],
  "status": "SENT",
  "sent_at": "2024-06-20T15:02:33Z",
  "acknowledged": true,
  "ack_by": "user_001",
  "ack_at": "2024-06-20T15:03:15Z",
  "message": "INTRUSION ALERT: Unauthorized person detected in Restricted Area A at Downtown Office - Building A",
  "created_at": "2024-06-20T15:02:32Z"
}
```

---

### 8. AlertRule

> Configuration for when and how to generate alerts

```
┌─────────────────────────────────────────────────────────┐
│                       AlertRule                          │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ org_id        │ UUID         │ FK → Organization        │
│ name          │ VARCHAR(255) │ NOT NULL                 │
│ description   │ TEXT         │ rule description         │
│ event_types   │ TEXT[]       │ triggering event types   │
│ cameras       │ UUID[]       │ applicable cameras       │
│ zones         │ UUID[]       │ applicable zones         │
│ schedule      │ JSONB        │ when rule is active      │
│ conditions    │ JSONB        │ additional conditions    │
│ actions       │ JSONB        │ what to do when triggered│
│ enabled       │ BOOLEAN      │ is rule active           │
│ cooldown_sec  │ INTEGER      │ min time between alerts  │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
│ updated_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
{
  "id": "rule_12345678-abcd-ef12-3456-789012345678",
  "org_id": "org_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "name": "After-hours Intrusion Detection",
  "description": "Alert on any person detected in restricted areas after business hours",
  "event_types": ["INTRUSION", "PERIMETER_BREACH"],
  "cameras": ["cam_c3d4e5f6-a7b8-9012-cdef-345678901234"],
  "zones": ["zone_001", "zone_002"],
  "schedule": {
    "type": "recurring",
    "days": ["MON", "TUE", "WED", "THU", "FRI"],
    "start_time": "18:00",
    "end_time": "08:00",
    "timezone": "America/Los_Angeles"
  },
  "conditions": {
    "min_confidence": 0.85,
    "min_duration_seconds": 5,
    "exclude_staff": true
  },
  "actions": {
    "notify": {
      "users": ["user_001", "user_002"],
      "channels": ["EMAIL", "SMS", "PUSH"]
    },
    "record_clip": {
      "pre_seconds": 10,
      "post_seconds": 30
    },
    "webhook": {
      "url": "https://api.acme.com/security/alerts",
      "headers": {"Authorization": "Bearer xxx"}
    }
  },
  "enabled": true,
  "cooldown_sec": 300,
  "created_at": "2024-03-01T09:00:00Z",
  "updated_at": "2024-06-15T11:30:00Z"
}
```

---

### 9. DetectionZone

> Defined area within a camera view for event detection

```
┌─────────────────────────────────────────────────────────┐
│                     DetectionZone                        │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ camera_id     │ UUID         │ FK → Camera              │
│ name          │ VARCHAR(255) │ NOT NULL                 │
│ zone_type     │ ENUM         │ POLYGON, LINE, FULL_FRAME│
│ coordinates   │ JSONB        │ polygon points           │
│ detection_cfg │ JSONB        │ what to detect           │
│ color         │ VARCHAR(7)   │ hex color for UI         │
│ enabled       │ BOOLEAN      │ is zone active           │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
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
    "detect_types": ["PERSON", "VEHICLE"],
    "trigger_on": "ENTER",
    "min_dwell_seconds": 3,
    "direction": "ANY"
  },
  "color": "#FF5733",
  "enabled": true,
  "created_at": "2024-02-15T14:00:00Z"
}
```

---

### 10. User

> System user with authentication and authorization

```
┌─────────────────────────────────────────────────────────┐
│                         User                             │
├─────────────────────────────────────────────────────────┤
│ id            │ UUID         │ PK                       │
│ org_id        │ UUID         │ FK → Organization        │
│ email         │ VARCHAR(255) │ UNIQUE, NOT NULL         │
│ password_hash │ VARCHAR(255) │ bcrypt hash              │
│ name          │ VARCHAR(255) │ display name             │
│ role          │ ENUM         │ ADMIN, OPERATOR, VIEWER  │
│ permissions   │ JSONB        │ fine-grained perms       │
│ sites         │ UUID[]       │ accessible sites         │
│ mfa_enabled   │ BOOLEAN      │ 2FA enabled              │
│ last_login    │ TIMESTAMP    │ last login time          │
│ created_at    │ TIMESTAMP    │ NOT NULL                 │
└─────────────────────────────────────────────────────────┘
```

**Example JSON:**
```json
{
  "id": "user_001",
  "org_id": "org_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "email": "john.doe@acme.com",
  "name": "John Doe",
  "role": "ADMIN",
  "permissions": {
    "cameras": ["create", "read", "update", "delete"],
    "alerts": ["read", "acknowledge"],
    "users": ["create", "read", "update", "delete"],
    "analytics": ["read"]
  },
  "sites": ["site_b2c3d4e5-f6a7-8901-bcde-f23456789012"],
  "mfa_enabled": true,
  "last_login": "2024-06-20T08:00:00Z",
  "created_at": "2024-01-20T10:00:00Z"
}
```

---

## 🔗 Relationships Summary

| Parent Entity | Relationship | Child Entity | Cardinality |
|---------------|--------------|--------------|-------------|
| Organization | contains | Site | 1:N |
| Organization | has | User | 1:N |
| Organization | owns | AlertRule | 1:N |
| Site | contains | Camera | 1:N |
| Site | receives | Event | 1:N |
| Camera | produces | VideoSegment | 1:N |
| Camera | has | DetectionZone | 1:N |
| Camera | generates | Detection | 1:N |
| VideoSegment | contains | Detection | 1:N |
| Detection | triggers | Event | N:1 |
| Event | generates | Alert | 1:N |
| AlertRule | triggers | Alert | 1:N |
| User | creates | AlertRule | 1:N |
| User | acknowledges | Alert | N:N |

---

## 📈 Data Volume Estimates

| Entity | Growth Rate | 30-day Volume | Storage |
|--------|-------------|---------------|---------|
| Detection | 750K/sec | 1.9 trillion | 190 TB |
| Event | 5K/sec | 13 billion | 1.3 TB |
| Alert | 100/min | 4.3 million | 430 GB |
| VideoSegment | 50K/min | 2.1 billion | 65 PB (video) |
| Camera | Slow | 100K | 10 MB |
| User | Slow | 50K | 5 MB |

---

## 📍 Navigation

| Previous | Up | Next |
|----------|-----|------|
| [README](../README.md) | [README](../README.md) | [API Design →](./02-api-design.md) |












