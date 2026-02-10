# 🔌 API Design

[← Previous: Requirements & Entities](./01-requirements-and-entities.md) | [Next: Basic HLD →](./03-basic-hld.md)

---

## 📋 API Overview

| Domain | Base Path | Description |
|--------|-----------|-------------|
| **Scores** | `/api/v1/scores` | Submit and query scores |
| **Leaderboards** | `/api/v1/leaderboards` | Leaderboard queries |
| **Players** | `/api/v1/players` | Player profiles and stats |
| **Friends** | `/api/v1/friends` | Friend relationships |
| **Clans** | `/api/v1/clans` | Clan management |
| **Real-time** | `wss://game.com/ws` | WebSocket for live updates |

---

## 🔐 Authentication

All APIs require authentication via JWT Bearer token:

```http
Authorization: Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...
```

**JWT Claims:**
```json
{
  "sub": "550e8400-e29b-41d4-a716-446655440000",
  "username": "ProGamer2024",
  "region": "NA",
  "clan_id": "660e8400-e29b-41d4-a716-446655440001",
  "roles": ["player"],
  "iat": 1737209400,
  "exp": 1737295800
}
```

---

## 📊 Common Response Format

### Success Response
```json
{
  "success": true,
  "data": { ... },
  "meta": {
    "request_id": "req-abc123",
    "timestamp": "2026-01-18T14:30:00Z",
    "latency_ms": 12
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
    "page_size": 100,
    "total_items": 2847293,
    "total_pages": 28473,
    "has_next": true,
    "has_prev": false
  },
  "meta": { ... }
}
```

### Error Response
```json
{
  "success": false,
  "error": {
    "code": "PLAYER_NOT_FOUND",
    "message": "Player with ID 550e8400-xxxx not found",
    "details": {
      "player_id": "550e8400-xxxx"
    }
  },
  "meta": {
    "request_id": "req-abc123",
    "timestamp": "2026-01-18T14:30:00Z"
  }
}
```

---

## 🎯 Error Codes

| HTTP Status | Error Code | Description |
|-------------|------------|-------------|
| 400 | `INVALID_REQUEST` | Malformed request body |
| 400 | `INVALID_SCORE` | Score value out of valid range |
| 400 | `INVALID_GAME_MODE` | Unsupported game mode |
| 401 | `UNAUTHORIZED` | Missing or invalid auth token |
| 403 | `FORBIDDEN` | Insufficient permissions |
| 404 | `PLAYER_NOT_FOUND` | Player does not exist |
| 404 | `LEADERBOARD_NOT_FOUND` | Leaderboard does not exist |
| 409 | `DUPLICATE_SCORE` | Score already submitted for session |
| 422 | `SCORE_FLAGGED` | Score failed anti-cheat validation |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Server error |
| 503 | `SERVICE_UNAVAILABLE` | Service temporarily down |

---

## 📤 Scores API

### Submit Score

Submits a game score after completing a match.

```
POST /api/v1/scores
```

**Request:**
```json
{
  "session_id": "sess-770e8400-e29b-41d4-a716-446655440002",
  "game_mode": "solo",
  "score": {
    "base_score": 2450,
    "bonus_score": 350,
    "breakdown": {
      "kills": 12,
      "damage": 2847,
      "placement": 1,
      "survival_time": 1823
    }
  },
  "game_data": {
    "kills": 12,
    "deaths": 1,
    "assists": 3,
    "damage_dealt": 2847,
    "placement": 1,
    "duration_secs": 1823
  },
  "client_timestamp": "2026-01-18T14:30:23Z",
  "checksum": "sha256:abc123..."
}
```

**Response (201 Created):**
```json
{
  "success": true,
  "data": {
    "event_id": "evt-880e8400-e29b-41d4-a716-446655440003",
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "score_delta": 2800,
    "new_total_score": 45280,
    "previous_rank": 1289,
    "new_rank": 1247,
    "rank_change": 42,
    "validation_status": "pending",
    "leaderboards_updated": [
      "global:solo:weekly",
      "global:solo:alltime",
      "na:solo:weekly"
    ]
  },
  "meta": {
    "request_id": "req-score-001",
    "timestamp": "2026-01-18T14:30:24Z",
    "latency_ms": 45
  }
}
```

**Error Response (422 - Flagged):**
```json
{
  "success": false,
  "error": {
    "code": "SCORE_FLAGGED",
    "message": "Score flagged for review - unusual performance detected",
    "details": {
      "flags": ["kills_per_minute_exceeded", "damage_anomaly"],
      "session_id": "sess-770e8400-e29b-41d4-a716-446655440002",
      "review_eta": "30 minutes"
    }
  }
}
```

---

### Get Score Events

Get player's recent score events.

```
GET /api/v1/scores/events?player_id={player_id}&limit=20
```

**Response:**
```json
{
  "success": true,
  "data": {
    "events": [
      {
        "event_id": "evt-880e8400-e29b-41d4-a716-446655440003",
        "event_type": "game_complete",
        "score_delta": 2800,
        "score_after": 45280,
        "game_mode": "solo",
        "session": {
          "session_id": "sess-770e8400-e29b-41d4-a716-446655440002",
          "placement": 1,
          "kills": 12
        },
        "created_at": "2026-01-18T14:30:24Z"
      }
    ]
  },
  "pagination": {
    "cursor": "evt-880e8400...",
    "has_more": true
  }
}
```

---

## 🏆 Leaderboards API

### Get Leaderboard (Top-N)

Retrieve top players for a leaderboard.

```
GET /api/v1/leaderboards/{leaderboard_id}/top?limit=100
```

**Path Parameters:**
- `leaderboard_id`: Leaderboard identifier (e.g., `global:solo:weekly`)

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | int | 100 | Number of entries (max 1000) |
| `offset` | int | 0 | Pagination offset |
| `include_stats` | bool | false | Include detailed player stats |

**Response:**
```json
{
  "success": true,
  "data": {
    "leaderboard": {
      "id": "global:solo:weekly:2026w03",
      "name": "Global Solo Weekly",
      "type": "global",
      "game_mode": "solo",
      "time_window": "weekly",
      "period": {
        "start": "2026-01-13T00:00:00Z",
        "end": "2026-01-20T00:00:00Z"
      },
      "total_players": 2847293,
      "last_updated": "2026-01-18T14:31:00Z"
    },
    "entries": [
      {
        "rank": 1,
        "player": {
          "player_id": "p-001",
          "username": "LegendKiller",
          "display_name": "🏆 Legend Killer",
          "avatar_url": "https://cdn.game.com/avatars/p-001.png",
          "region": "EU",
          "clan": {
            "clan_id": "c-001",
            "tag": "PRO"
          }
        },
        "score": 128450,
        "stats": {
          "games_played": 67,
          "wins": 42,
          "kd_ratio": 12.5
        }
      },
      {
        "rank": 2,
        "player": {
          "player_id": "p-002",
          "username": "SniperElite",
          "display_name": "Sniper Elite",
          "avatar_url": "https://cdn.game.com/avatars/p-002.png",
          "region": "NA",
          "clan": null
        },
        "score": 125890,
        "stats": {
          "games_played": 72,
          "wins": 38,
          "kd_ratio": 10.2
        }
      }
    ]
  },
  "pagination": {
    "offset": 0,
    "limit": 100,
    "total": 2847293
  },
  "meta": {
    "request_id": "req-lb-001",
    "timestamp": "2026-01-18T14:32:00Z",
    "latency_ms": 8,
    "cache_hit": true
  }
}
```

---

### Get Player Rank ("Around Me")

Get player's rank and surrounding players.

```
GET /api/v1/leaderboards/{leaderboard_id}/rank/{player_id}?neighbors=5
```

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `neighbors` | int | 5 | Players above and below (max 25) |

**Response:**
```json
{
  "success": true,
  "data": {
    "leaderboard_id": "global:solo:weekly:2026w03",
    "player": {
      "player_id": "550e8400-e29b-41d4-a716-446655440000",
      "username": "ProGamer2024",
      "rank": 1247,
      "score": 45280,
      "percentile": 0.04,
      "stats": {
        "games_played": 23,
        "wins": 8,
        "kd_ratio": 6.68
      }
    },
    "neighbors": {
      "above": [
        { "rank": 1242, "player_id": "p-1242", "username": "Striker99", "score": 45410 },
        { "rank": 1243, "player_id": "p-1243", "username": "NightOwl", "score": 45380 },
        { "rank": 1244, "player_id": "p-1244", "username": "BlazeRunner", "score": 45350 },
        { "rank": 1245, "player_id": "p-1245", "username": "IronFist", "score": 45320 },
        { "rank": 1246, "player_id": "p-1246", "username": "StormBringer", "score": 45290 }
      ],
      "below": [
        { "rank": 1248, "player_id": "p-1248", "username": "PhantomX", "score": 45260 },
        { "rank": 1249, "player_id": "p-1249", "username": "DragonSlayer", "score": 45230 },
        { "rank": 1250, "player_id": "p-1250", "username": "ShadowWolf", "score": 45200 },
        { "rank": 1251, "player_id": "p-1251", "username": "TacticalGod", "score": 45150 },
        { "rank": 1252, "player_id": "p-1252", "username": "QuickScope", "score": 45100 }
      ]
    },
    "total_players": 2847293
  },
  "meta": {
    "latency_ms": 15
  }
}
```

---

### Get Regional Leaderboard

```
GET /api/v1/leaderboards/regional/{region}/{game_mode}/{time_window}?limit=100
```

**Example:**
```
GET /api/v1/leaderboards/regional/NA/solo/weekly?limit=100
```

**Response:** Same format as Get Leaderboard with region-specific data.

---

### Get Friends Leaderboard

Get leaderboard among player's friends.

```
GET /api/v1/leaderboards/friends?game_mode=solo&time_window=weekly
```

**Response:**
```json
{
  "success": true,
  "data": {
    "leaderboard_type": "friends",
    "game_mode": "solo",
    "time_window": "weekly",
    "player_rank": 3,
    "total_friends": 47,
    "entries": [
      {
        "rank": 1,
        "player": {
          "player_id": "friend-001",
          "username": "BestFriend123",
          "avatar_url": "https://cdn.game.com/avatars/friend-001.png"
        },
        "score": 67890,
        "is_self": false
      },
      {
        "rank": 2,
        "player": {
          "player_id": "friend-002",
          "username": "GameBuddy",
          "avatar_url": "https://cdn.game.com/avatars/friend-002.png"
        },
        "score": 52340,
        "is_self": false
      },
      {
        "rank": 3,
        "player": {
          "player_id": "550e8400-e29b-41d4-a716-446655440000",
          "username": "ProGamer2024",
          "avatar_url": "https://cdn.game.com/avatars/550e8400.png"
        },
        "score": 45280,
        "is_self": true
      }
    ]
  },
  "meta": {
    "latency_ms": 45
  }
}
```

---

### List Available Leaderboards

```
GET /api/v1/leaderboards?status=active
```

**Response:**
```json
{
  "success": true,
  "data": {
    "leaderboards": [
      {
        "id": "global:solo:weekly:2026w03",
        "name": "Global Solo Weekly",
        "type": "global",
        "game_mode": "solo",
        "time_window": "weekly",
        "status": "active",
        "player_count": 2847293
      },
      {
        "id": "global:solo:alltime",
        "name": "Global Solo All-Time",
        "type": "global",
        "game_mode": "solo",
        "time_window": "alltime",
        "status": "active",
        "player_count": 98472834
      }
    ]
  }
}
```

---

## 👤 Players API

### Get Player Profile

```
GET /api/v1/players/{player_id}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "username": "ProGamer2024",
    "display_name": "🎮 Pro Gamer",
    "avatar_url": "https://cdn.game.com/avatars/550e8400.png",
    "region": "NA",
    "country_code": "US",
    "clan": {
      "clan_id": "660e8400-e29b-41d4-a716-446655440001",
      "name": "Elite Gamers",
      "tag": "ELITE"
    },
    "account_status": "active",
    "member_since": "2024-01-15T10:30:00Z",
    "last_active": "2026-01-18T14:30:00Z"
  }
}
```

---

### Get Player Stats

```
GET /api/v1/players/{player_id}/stats?game_mode=solo&time_window=weekly
```

**Response:**
```json
{
  "success": true,
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "game_mode": "solo",
    "time_window": "weekly",
    "period": {
      "start": "2026-01-13T00:00:00Z",
      "end": "2026-01-20T00:00:00Z"
    },
    "stats": {
      "total_score": 45280,
      "games_played": 23,
      "wins": 8,
      "win_rate": 34.78,
      "top_10_rate": 82.61,
      "total_kills": 187,
      "total_deaths": 28,
      "kd_ratio": 6.68,
      "avg_kills_per_game": 8.13,
      "avg_score_per_game": 1968.70,
      "highest_score": 3420,
      "play_time_hours": 9.73,
      "avg_game_duration_mins": 25.4
    },
    "rankings": {
      "global_rank": 1247,
      "global_percentile": 0.04,
      "regional_rank": 312,
      "regional_percentile": 0.08
    }
  }
}
```

---

### Get Player Stats Summary (All Modes)

```
GET /api/v1/players/{player_id}/stats/summary
```

**Response:**
```json
{
  "success": true,
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "career_stats": {
      "total_games": 2847,
      "total_wins": 412,
      "overall_win_rate": 14.47,
      "total_kills": 28472,
      "total_play_time_hours": 847
    },
    "mode_breakdown": {
      "solo": {
        "games": 1523,
        "wins": 298,
        "best_rank_weekly": 89,
        "current_rank_weekly": 1247
      },
      "duo": {
        "games": 824,
        "wins": 87,
        "best_rank_weekly": 234,
        "current_rank_weekly": 3421
      },
      "squad": {
        "games": 500,
        "wins": 27,
        "best_rank_weekly": 567,
        "current_rank_weekly": 8734
      }
    }
  }
}
```

---

### Get Rank History

```
GET /api/v1/players/{player_id}/rank-history?game_mode=solo&days=30
```

**Response:**
```json
{
  "success": true,
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "game_mode": "solo",
    "history": [
      { "date": "2026-01-18", "rank": 1247, "score": 45280 },
      { "date": "2026-01-17", "rank": 1289, "score": 42480 },
      { "date": "2026-01-16", "rank": 1456, "score": 38210 },
      { "date": "2026-01-15", "rank": 1823, "score": 32100 }
    ]
  }
}
```

---

### Search Players

```
GET /api/v1/players/search?q=ProGamer&limit=10
```

**Response:**
```json
{
  "success": true,
  "data": {
    "players": [
      {
        "player_id": "550e8400-e29b-41d4-a716-446655440000",
        "username": "ProGamer2024",
        "display_name": "🎮 Pro Gamer",
        "avatar_url": "https://cdn.game.com/avatars/550e8400.png",
        "region": "NA",
        "clan_tag": "ELITE"
      },
      {
        "player_id": "550e8400-e29b-41d4-a716-446655440099",
        "username": "ProGamerLite",
        "display_name": "Pro Gamer Lite",
        "avatar_url": "https://cdn.game.com/avatars/default.png",
        "region": "EU",
        "clan_tag": null
      }
    ],
    "total_results": 47
  }
}
```

---

## 👥 Friends API

### Get Friends List

```
GET /api/v1/friends
```

**Response:**
```json
{
  "success": true,
  "data": {
    "friends": [
      {
        "player_id": "friend-001",
        "username": "BestFriend123",
        "display_name": "Best Friend",
        "avatar_url": "https://cdn.game.com/avatars/friend-001.png",
        "status": "online",
        "current_game_mode": "solo",
        "friendship_since": "2024-03-15T08:05:00Z"
      },
      {
        "player_id": "friend-002",
        "username": "GameBuddy",
        "display_name": "Game Buddy",
        "avatar_url": "https://cdn.game.com/avatars/friend-002.png",
        "status": "offline",
        "last_seen": "2026-01-18T10:00:00Z",
        "friendship_since": "2024-06-20T14:30:00Z"
      }
    ],
    "total_friends": 47,
    "online_count": 12
  }
}
```

---

### Add Friend

```
POST /api/v1/friends
```

**Request:**
```json
{
  "player_id": "550e8400-e29b-41d4-a716-446655440099"
}
```

**Response (201 Created):**
```json
{
  "success": true,
  "data": {
    "friend_request_id": "fr-001",
    "to_player_id": "550e8400-e29b-41d4-a716-446655440099",
    "status": "pending",
    "created_at": "2026-01-18T15:00:00Z"
  }
}
```

---

### Accept/Reject Friend Request

```
PATCH /api/v1/friends/requests/{request_id}
```

**Request:**
```json
{
  "action": "accept"  // or "reject"
}
```

---

## 🏰 Clans API

### Get Clan Details

```
GET /api/v1/clans/{clan_id}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "clan_id": "660e8400-e29b-41d4-a716-446655440001",
    "name": "Elite Gamers",
    "tag": "ELITE",
    "description": "Top competitive gaming clan",
    "logo_url": "https://cdn.game.com/clans/elite.png",
    "region": "NA",
    "owner": {
      "player_id": "550e8400-e29b-41d4-a716-446655440000",
      "username": "ProGamer2024"
    },
    "member_count": 47,
    "max_members": 50,
    "created_at": "2024-06-01T12:00:00Z",
    "rankings": {
      "weekly_rank": 23,
      "weekly_score": 1842750,
      "alltime_rank": 156
    }
  }
}
```

---

### Get Clan Leaderboard

```
GET /api/v1/clans/leaderboard?game_mode=squad&time_window=weekly&limit=100
```

**Response:**
```json
{
  "success": true,
  "data": {
    "leaderboard_type": "clan",
    "game_mode": "squad",
    "time_window": "weekly",
    "entries": [
      {
        "rank": 1,
        "clan": {
          "clan_id": "c-001",
          "name": "World Champions",
          "tag": "WC",
          "logo_url": "https://cdn.game.com/clans/wc.png",
          "region": "EU",
          "member_count": 50
        },
        "total_score": 2847293,
        "total_games": 1523,
        "total_wins": 487,
        "active_members": 48
      },
      {
        "rank": 23,
        "clan": {
          "clan_id": "660e8400-e29b-41d4-a716-446655440001",
          "name": "Elite Gamers",
          "tag": "ELITE",
          "logo_url": "https://cdn.game.com/clans/elite.png",
          "region": "NA",
          "member_count": 47
        },
        "total_score": 1842750,
        "total_games": 892,
        "total_wins": 234,
        "active_members": 45
      }
    ]
  }
}
```

---

### Get Clan Members

```
GET /api/v1/clans/{clan_id}/members?sort=score&order=desc
```

**Response:**
```json
{
  "success": true,
  "data": {
    "clan_id": "660e8400-e29b-41d4-a716-446655440001",
    "members": [
      {
        "player_id": "550e8400-e29b-41d4-a716-446655440000",
        "username": "ProGamer2024",
        "role": "owner",
        "weekly_score": 45280,
        "weekly_games": 23,
        "joined_at": "2024-06-01T12:00:00Z"
      }
    ],
    "total_members": 47
  }
}
```

---

## 📡 WebSocket API (Real-time)

### Connection

```
wss://game.com/ws/v1/leaderboard?token={jwt_token}
```

### Subscribe to Leaderboard Updates

**Client → Server:**
```json
{
  "type": "subscribe",
  "channel": "leaderboard:global:solo:weekly",
  "options": {
    "top_n": 100,
    "include_player_updates": true
  }
}
```

**Server → Client (Acknowledgment):**
```json
{
  "type": "subscribed",
  "channel": "leaderboard:global:solo:weekly",
  "snapshot": {
    "top_entries": [...],
    "your_rank": 1247,
    "your_score": 45280
  }
}
```

### Score Update Event

**Server → Client:**
```json
{
  "type": "score_update",
  "channel": "leaderboard:global:solo:weekly",
  "data": {
    "player_id": "p-001",
    "username": "LegendKiller",
    "old_rank": 2,
    "new_rank": 1,
    "old_score": 125890,
    "new_score": 128450,
    "timestamp": "2026-01-18T14:35:00Z"
  }
}
```

### Your Rank Changed

**Server → Client:**
```json
{
  "type": "your_rank_changed",
  "data": {
    "leaderboard": "global:solo:weekly",
    "old_rank": 1247,
    "new_rank": 1189,
    "score": 45280,
    "passed_players": ["DragonSlayer", "ShadowWolf"]
  }
}
```

### Heartbeat

**Client → Server (every 30s):**
```json
{
  "type": "ping"
}
```

**Server → Client:**
```json
{
  "type": "pong",
  "server_time": "2026-01-18T14:35:30Z"
}
```

---

## 📊 Rate Limits

| Endpoint Category | Rate Limit | Window |
|-------------------|------------|--------|
| Score Submission | 10 req/min | Per player |
| Leaderboard Queries | 100 req/min | Per player |
| Player Stats | 60 req/min | Per player |
| Search | 30 req/min | Per player |
| WebSocket Subscriptions | 10 channels | Per connection |

**Rate Limit Headers:**
```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 87
X-RateLimit-Reset: 1737209460
```

---

## 🔄 API Versioning

- Current Version: `v1`
- Version specified in URL path: `/api/v1/...`
- Deprecated versions supported for 6 months with `Sunset` header

```http
Sunset: Sat, 01 Jul 2026 00:00:00 GMT
Deprecation: true
Link: </api/v2/scores>; rel="successor-version"
```

---

## ✅ What's Next

With APIs designed, we'll create the initial naive architecture in the next section.

[Next: Basic HLD →](./03-basic-hld.md)












