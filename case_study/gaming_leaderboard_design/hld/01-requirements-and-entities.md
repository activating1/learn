# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](./02-api-design.md)

---

## 🎯 Functional Requirements

| ID | Requirement | Description | Priority |
|----|-------------|-------------|----------|
| FR-01 | **Submit Score** | Players can submit scores after completing a game | P0 |
| FR-02 | **Get Global Leaderboard** | Retrieve top-N players globally (default: top 100) | P0 |
| FR-03 | **Get Player Rank** | Get exact rank and surrounding players (±5) for any player | P0 |
| FR-04 | **Regional Leaderboards** | Filter leaderboard by geographic region | P0 |
| FR-05 | **Game Mode Leaderboards** | Separate rankings per game mode (Solo, Duo, Squad, etc.) | P0 |
| FR-06 | **Time-windowed Leaderboards** | Daily, Weekly, Monthly, Seasonal, All-time boards | P1 |
| FR-07 | **Friends Leaderboard** | Rank player among their connected friends | P1 |
| FR-08 | **Clan Leaderboard** | Aggregate clan scores and rank clans | P1 |
| FR-09 | **Player Statistics** | View detailed stats (kills, wins, play time, etc.) | P1 |
| FR-10 | **Real-time Updates** | Stream live score updates during active games | P1 |
| FR-11 | **Rank Change Notifications** | Notify players when their rank changes significantly | P2 |
| FR-12 | **Historical Rankings** | View player's rank history over time | P2 |
| FR-13 | **Search Players** | Find players by username or ID | P2 |
| FR-14 | **Anti-Cheat Validation** | Validate scores against expected ranges | P1 |

---

## ⚡ Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Latency - Top-N Query** | < 50ms (p99) | Players expect instant leaderboard loads |
| **Latency - Score Update** | < 100ms (p99) | Real-time feel during gameplay |
| **Latency - Rank Query** | < 100ms (p99) | "Around me" queries must be fast |
| **Throughput - Writes** | 100K updates/sec | Peak gaming hours, events |
| **Throughput - Reads** | 200K queries/sec | Leaderboard is read-heavy |
| **Availability** | 99.9% | Gaming is 24/7, global |
| **Consistency** | Eventually consistent (5s window) | Slight delay acceptable, no stale data |
| **Rank Accuracy - Top 1000** | 100% accurate | Top players expect exact ranks |
| **Rank Accuracy - Others** | ±0.1% approximate | Acceptable for percentile display |
| **Data Freshness** | < 5 seconds | Recent games reflected quickly |
| **Scalability** | 100M players, 500+ boards | Support growth without redesign |
| **Data Retention** | 2 years stats, 7 days detailed | Compliance and analytics |

---

## 📊 Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    ENTITY RELATIONSHIP DIAGRAM                                  │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────┐          ┌──────────────┐         ┌──────────────────┐
│    PLAYER    │          │    FRIEND    │         │      CLAN        │
├──────────────┤          ├──────────────┤         ├──────────────────┤
│ player_id    │◄─────────┤ player_id    │         │ clan_id          │
│ username     │          │ friend_id    │         │ name             │
│ region       │          │ status       │         │ region           │
│ clan_id ─────┼──────────┼──────────────┼─────────┼─►               │
│ created_at   │          │ created_at   │         │ created_at       │
└──────┬───────┘          └──────────────┘         └────────┬─────────┘
       │                                                     │
       │ 1:N                                                 │ 1:N
       ▼                                                     ▼
┌──────────────────┐                               ┌──────────────────┐
│   GAME_SESSION   │                               │  CLAN_STATS      │
├──────────────────┤                               ├──────────────────┤
│ session_id       │                               │ clan_id          │
│ player_id        │                               │ leaderboard_id   │
│ game_mode        │                               │ total_score      │
│ score            │                               │ member_count     │
│ kills, deaths    │                               │ updated_at       │
│ duration         │                               └──────────────────┘
│ region           │
│ started_at       │
│ ended_at         │
└────────┬─────────┘
         │
         │ Aggregates to
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│                         PLAYER_STATS                                  │
├──────────────────────────────────────────────────────────────────────┤
│ player_id (FK)    │ leaderboard_id (FK)    │ score (aggregated)      │
│ games_played      │ wins                    │ kills                   │
│ deaths            │ kd_ratio                │ avg_score               │
│ highest_score     │ play_time_minutes       │ rank (denormalized)     │
│ last_game_at      │ updated_at              │                         │
└──────────────────────────────────────────────────────────────────────┘
         │
         │ N:1
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│                         LEADERBOARD                                   │
├──────────────────────────────────────────────────────────────────────┤
│ leaderboard_id    │ type (global/regional/mode/time)                 │
│ region            │ game_mode                                         │
│ time_window       │ start_time        │ end_time                      │
│ status (active/archived)              │ player_count                  │
└──────────────────────────────────────────────────────────────────────┘
         │
         │ 1:N
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│                      LEADERBOARD_ENTRY                                │
├──────────────────────────────────────────────────────────────────────┤
│ leaderboard_id (FK)   │ player_id (FK)   │ rank                      │
│ score                 │ updated_at        │                           │
└──────────────────────────────────────────────────────────────────────┘


┌──────────────────┐       ┌──────────────────┐
│  SCORE_EVENT     │       │  RANK_HISTORY    │
├──────────────────┤       ├──────────────────┤
│ event_id         │       │ player_id        │
│ player_id        │       │ leaderboard_id   │
│ session_id       │       │ rank             │
│ score_delta      │       │ score            │
│ event_type       │       │ recorded_at      │
│ timestamp        │       └──────────────────┘
│ validated        │
└──────────────────┘

```

---

## 📝 Entity Schemas

### 1. Player

The core user entity representing a game player.

```sql
CREATE TABLE player (
    player_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username        VARCHAR(50) UNIQUE NOT NULL,
    email           VARCHAR(255) UNIQUE NOT NULL,
    display_name    VARCHAR(100),
    avatar_url      VARCHAR(500),
    region          VARCHAR(10) NOT NULL,  -- NA, EU, APAC, LATAM, etc.
    country_code    CHAR(2),               -- ISO 3166-1 alpha-2
    clan_id         UUID REFERENCES clan(clan_id),
    account_status  VARCHAR(20) DEFAULT 'active',  -- active, suspended, banned
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login_at   TIMESTAMP
);

CREATE INDEX idx_player_region ON player(region);
CREATE INDEX idx_player_clan ON player(clan_id);
CREATE INDEX idx_player_username ON player(username);
```

**Example JSON:**
```json
{
  "player_id": "550e8400-e29b-41d4-a716-446655440000",
  "username": "ProGamer2024",
  "email": "progamer@example.com",
  "display_name": "🎮 Pro Gamer",
  "avatar_url": "https://cdn.game.com/avatars/550e8400.png",
  "region": "NA",
  "country_code": "US",
  "clan_id": "660e8400-e29b-41d4-a716-446655440001",
  "account_status": "active",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2026-01-18T14:22:00Z",
  "last_login_at": "2026-01-18T14:22:00Z"
}
```

---

### 2. Leaderboard

Defines a specific leaderboard instance with its scope and time window.

```sql
CREATE TABLE leaderboard (
    leaderboard_id  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(100) NOT NULL,
    type            VARCHAR(20) NOT NULL,   -- global, regional, mode, time
    region          VARCHAR(10),            -- NULL for global
    game_mode       VARCHAR(30) NOT NULL,   -- solo, duo, squad, ranked, casual
    time_window     VARCHAR(20) NOT NULL,   -- daily, weekly, monthly, seasonal, alltime
    start_time      TIMESTAMP,              -- NULL for alltime
    end_time        TIMESTAMP,              -- NULL for alltime/ongoing
    status          VARCHAR(15) DEFAULT 'active',  -- active, archived, pending
    player_count    BIGINT DEFAULT 0,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(region, game_mode, time_window, start_time)
);

CREATE INDEX idx_leaderboard_lookup ON leaderboard(region, game_mode, time_window, status);
```

**Example JSON:**
```json
{
  "leaderboard_id": "lb-global-solo-weekly-2026w03",
  "name": "Global Solo Weekly - Week 3",
  "type": "global",
  "region": null,
  "game_mode": "solo",
  "time_window": "weekly",
  "start_time": "2026-01-13T00:00:00Z",
  "end_time": "2026-01-20T00:00:00Z",
  "status": "active",
  "player_count": 2847293,
  "created_at": "2026-01-13T00:00:00Z",
  "updated_at": "2026-01-18T14:30:00Z"
}
```

---

### 3. Game Session

Records individual game sessions for score calculation and audit.

```sql
CREATE TABLE game_session (
    session_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id       UUID NOT NULL REFERENCES player(player_id),
    game_mode       VARCHAR(30) NOT NULL,
    region          VARCHAR(10) NOT NULL,
    
    -- Score components
    base_score      INTEGER NOT NULL DEFAULT 0,
    bonus_score     INTEGER DEFAULT 0,
    final_score     INTEGER GENERATED ALWAYS AS (base_score + bonus_score) STORED,
    
    -- Performance metrics
    kills           INTEGER DEFAULT 0,
    deaths          INTEGER DEFAULT 0,
    assists         INTEGER DEFAULT 0,
    damage_dealt    INTEGER DEFAULT 0,
    placement       INTEGER,                -- 1st, 2nd, etc.
    
    -- Timing
    duration_secs   INTEGER NOT NULL,
    started_at      TIMESTAMP NOT NULL,
    ended_at        TIMESTAMP NOT NULL,
    
    -- Validation
    validation_status VARCHAR(20) DEFAULT 'pending', -- pending, valid, flagged, rejected
    flagged_reason  TEXT,
    
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_session_player ON game_session(player_id, ended_at DESC);
CREATE INDEX idx_session_mode ON game_session(game_mode, ended_at DESC);
CREATE INDEX idx_session_validation ON game_session(validation_status) WHERE validation_status != 'valid';
```

**Example JSON:**
```json
{
  "session_id": "sess-770e8400-e29b-41d4-a716-446655440002",
  "player_id": "550e8400-e29b-41d4-a716-446655440000",
  "game_mode": "solo",
  "region": "NA",
  "base_score": 2450,
  "bonus_score": 350,
  "final_score": 2800,
  "kills": 12,
  "deaths": 1,
  "assists": 3,
  "damage_dealt": 2847,
  "placement": 1,
  "duration_secs": 1823,
  "started_at": "2026-01-18T14:00:00Z",
  "ended_at": "2026-01-18T14:30:23Z",
  "validation_status": "valid",
  "flagged_reason": null,
  "created_at": "2026-01-18T14:30:24Z"
}
```

---

### 4. Player Stats (Aggregated)

Pre-aggregated player statistics per leaderboard for fast queries.

```sql
CREATE TABLE player_stats (
    player_id       UUID NOT NULL REFERENCES player(player_id),
    leaderboard_id  UUID NOT NULL REFERENCES leaderboard(leaderboard_id),
    
    -- Aggregated scores
    total_score     BIGINT NOT NULL DEFAULT 0,
    games_played    INTEGER NOT NULL DEFAULT 0,
    
    -- Performance aggregates
    total_kills     INTEGER DEFAULT 0,
    total_deaths    INTEGER DEFAULT 0,
    total_wins      INTEGER DEFAULT 0,
    total_top10     INTEGER DEFAULT 0,
    highest_score   INTEGER DEFAULT 0,
    avg_score       DECIMAL(10,2) DEFAULT 0,
    kd_ratio        DECIMAL(5,2) GENERATED ALWAYS AS (
                      CASE WHEN total_deaths = 0 THEN total_kills::DECIMAL 
                      ELSE total_kills::DECIMAL / total_deaths END
                    ) STORED,
    
    -- Timing
    play_time_mins  INTEGER DEFAULT 0,
    last_game_at    TIMESTAMP,
    
    -- Denormalized rank (updated by background job)
    cached_rank     BIGINT,
    rank_updated_at TIMESTAMP,
    
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    PRIMARY KEY (player_id, leaderboard_id)
);

CREATE INDEX idx_player_stats_score ON player_stats(leaderboard_id, total_score DESC);
CREATE INDEX idx_player_stats_rank ON player_stats(leaderboard_id, cached_rank);
```

**Example JSON:**
```json
{
  "player_id": "550e8400-e29b-41d4-a716-446655440000",
  "leaderboard_id": "lb-global-solo-weekly-2026w03",
  "total_score": 45280,
  "games_played": 23,
  "total_kills": 187,
  "total_deaths": 28,
  "total_wins": 8,
  "total_top10": 19,
  "highest_score": 3420,
  "avg_score": 1968.70,
  "kd_ratio": 6.68,
  "play_time_mins": 584,
  "last_game_at": "2026-01-18T14:30:23Z",
  "cached_rank": 1247,
  "rank_updated_at": "2026-01-18T14:31:00Z",
  "updated_at": "2026-01-18T14:30:25Z"
}
```

---

### 5. Clan

Team/guild entity for clan-based leaderboards.

```sql
CREATE TABLE clan (
    clan_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(50) UNIQUE NOT NULL,
    tag             VARCHAR(10) UNIQUE NOT NULL,  -- Clan tag like [PRO]
    description     TEXT,
    logo_url        VARCHAR(500),
    region          VARCHAR(10),
    owner_id        UUID REFERENCES player(player_id),
    member_count    INTEGER DEFAULT 1,
    max_members     INTEGER DEFAULT 50,
    status          VARCHAR(15) DEFAULT 'active',
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_clan_region ON clan(region);
CREATE INDEX idx_clan_name ON clan(name);
```

**Example JSON:**
```json
{
  "clan_id": "660e8400-e29b-41d4-a716-446655440001",
  "name": "Elite Gamers",
  "tag": "ELITE",
  "description": "Top competitive gaming clan",
  "logo_url": "https://cdn.game.com/clans/elite.png",
  "region": "NA",
  "owner_id": "550e8400-e29b-41d4-a716-446655440000",
  "member_count": 47,
  "max_members": 50,
  "status": "active",
  "created_at": "2024-06-01T12:00:00Z",
  "updated_at": "2026-01-18T10:00:00Z"
}
```

---

### 6. Clan Stats

Aggregated clan statistics for clan leaderboards.

```sql
CREATE TABLE clan_stats (
    clan_id         UUID NOT NULL REFERENCES clan(clan_id),
    leaderboard_id  UUID NOT NULL REFERENCES leaderboard(leaderboard_id),
    
    total_score     BIGINT NOT NULL DEFAULT 0,
    total_games     INTEGER DEFAULT 0,
    total_wins      INTEGER DEFAULT 0,
    avg_member_score DECIMAL(10,2) DEFAULT 0,
    active_members  INTEGER DEFAULT 0,
    
    cached_rank     BIGINT,
    rank_updated_at TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    PRIMARY KEY (clan_id, leaderboard_id)
);

CREATE INDEX idx_clan_stats_score ON clan_stats(leaderboard_id, total_score DESC);
```

**Example JSON:**
```json
{
  "clan_id": "660e8400-e29b-41d4-a716-446655440001",
  "leaderboard_id": "lb-global-squad-weekly-2026w03",
  "total_score": 1842750,
  "total_games": 892,
  "total_wins": 234,
  "avg_member_score": 41019.68,
  "active_members": 45,
  "cached_rank": 23,
  "rank_updated_at": "2026-01-18T14:31:00Z",
  "updated_at": "2026-01-18T14:30:45Z"
}
```

---

### 7. Friend Relationship

Models friend connections for friends leaderboard.

```sql
CREATE TABLE friend (
    player_id       UUID NOT NULL REFERENCES player(player_id),
    friend_id       UUID NOT NULL REFERENCES player(player_id),
    status          VARCHAR(15) NOT NULL DEFAULT 'pending',  -- pending, accepted, blocked
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    accepted_at     TIMESTAMP,
    
    PRIMARY KEY (player_id, friend_id),
    CHECK (player_id != friend_id)
);

CREATE INDEX idx_friend_lookup ON friend(player_id, status) WHERE status = 'accepted';
CREATE INDEX idx_friend_reverse ON friend(friend_id, status) WHERE status = 'accepted';
```

**Example JSON:**
```json
{
  "player_id": "550e8400-e29b-41d4-a716-446655440000",
  "friend_id": "550e8400-e29b-41d4-a716-446655440099",
  "status": "accepted",
  "created_at": "2025-03-15T08:00:00Z",
  "accepted_at": "2025-03-15T08:05:00Z"
}
```

---

### 8. Score Event

Event sourcing for score changes - enables audit and replay.

```sql
CREATE TABLE score_event (
    event_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id       UUID NOT NULL REFERENCES player(player_id),
    session_id      UUID REFERENCES game_session(session_id),
    leaderboard_id  UUID NOT NULL REFERENCES leaderboard(leaderboard_id),
    
    event_type      VARCHAR(20) NOT NULL,  -- game_complete, bonus, penalty, adjustment
    score_delta     INTEGER NOT NULL,      -- Can be negative for penalties
    score_before    BIGINT,
    score_after     BIGINT,
    
    metadata        JSONB,                 -- Additional event context
    validated       BOOLEAN DEFAULT FALSE,
    processed       BOOLEAN DEFAULT FALSE,
    
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_score_event_player ON score_event(player_id, created_at DESC);
CREATE INDEX idx_score_event_unprocessed ON score_event(processed, created_at) WHERE processed = FALSE;
CREATE INDEX idx_score_event_leaderboard ON score_event(leaderboard_id, created_at DESC);
```

**Example JSON:**
```json
{
  "event_id": "evt-880e8400-e29b-41d4-a716-446655440003",
  "player_id": "550e8400-e29b-41d4-a716-446655440000",
  "session_id": "sess-770e8400-e29b-41d4-a716-446655440002",
  "leaderboard_id": "lb-global-solo-weekly-2026w03",
  "event_type": "game_complete",
  "score_delta": 2800,
  "score_before": 42480,
  "score_after": 45280,
  "metadata": {
    "placement": 1,
    "kills": 12,
    "game_duration": 1823,
    "multiplier": 1.15
  },
  "validated": true,
  "processed": true,
  "created_at": "2026-01-18T14:30:24Z"
}
```

---

### 9. Rank History

Daily snapshots of player ranks for historical tracking.

```sql
CREATE TABLE rank_history (
    id              BIGSERIAL PRIMARY KEY,
    player_id       UUID NOT NULL REFERENCES player(player_id),
    leaderboard_id  UUID NOT NULL REFERENCES leaderboard(leaderboard_id),
    
    rank            BIGINT NOT NULL,
    score           BIGINT NOT NULL,
    percentile      DECIMAL(5,2),          -- Top X%
    
    recorded_at     DATE NOT NULL,
    
    UNIQUE(player_id, leaderboard_id, recorded_at)
);

CREATE INDEX idx_rank_history_lookup ON rank_history(player_id, leaderboard_id, recorded_at DESC);
```

**Example JSON:**
```json
{
  "id": 99847283,
  "player_id": "550e8400-e29b-41d4-a716-446655440000",
  "leaderboard_id": "lb-global-solo-weekly-2026w03",
  "rank": 1247,
  "score": 45280,
  "percentile": 0.04,
  "recorded_at": "2026-01-18"
}
```

---

## 🔗 Entity Relationships Summary

| Relationship | Cardinality | Description |
|--------------|-------------|-------------|
| Player → Game Session | 1:N | Player has many game sessions |
| Player → Player Stats | 1:N | One stats entry per leaderboard |
| Player → Friend | N:M | Many-to-many via friend table |
| Player → Clan | N:1 | Player belongs to one clan |
| Clan → Clan Stats | 1:N | One stats entry per leaderboard |
| Leaderboard → Player Stats | 1:N | Board has many player entries |
| Leaderboard → Clan Stats | 1:N | Board has many clan entries |
| Game Session → Score Event | 1:N | Session generates score events |
| Player → Rank History | 1:N | Historical rank snapshots |

---

## 📐 Redis Data Structures (Preview)

For real-time leaderboard operations, we'll use Redis Sorted Sets:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     REDIS SORTED SET STRUCTURE                       │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Key Pattern:  leaderboard:{region}:{game_mode}:{time_window}       │
│                                                                      │
│  Example Key:  leaderboard:global:solo:weekly:2026w03               │
│                                                                      │
│  Structure:                                                          │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │  ZADD leaderboard:global:solo:weekly:2026w03 45280 player_id   │ │
│  │       └── score (used for ranking) ──┘        └── member       │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                      │
│  Operations:                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │ ZADD     - O(log N) - Add/update score                          ││
│  │ ZRANK    - O(log N) - Get player's rank                         ││
│  │ ZREVRANK - O(log N) - Get rank (high score = rank 0)            ││
│  │ ZRANGE   - O(log N + M) - Get top-N players                     ││
│  │ ZRANGEBYSCORE - O(log N + M) - Get players in score range       ││
│  │ ZSCORE   - O(1) - Get player's score                            ││
│  │ ZCOUNT   - O(log N) - Count players in score range              ││
│  │ ZCARD    - O(1) - Total players in leaderboard                  ││
│  └─────────────────────────────────────────────────────────────────┘│
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Data Volume Estimation

| Entity | Size per Record | Daily Records | Monthly Storage |
|--------|----------------|---------------|-----------------|
| Player | ~500 bytes | 50K new | 75 MB |
| Game Session | ~400 bytes | 50M | 600 GB |
| Player Stats | ~200 bytes | 100M updates | 20 GB (with upserts) |
| Score Event | ~350 bytes | 50M | 525 GB |
| Rank History | ~100 bytes | 10M snapshots | 30 GB |
| **Redis Sorted Sets** | ~50 bytes/entry | 100M entries | 5 GB RAM |

**Total PostgreSQL Storage**: ~1.2 TB/month before compression  
**Redis Memory**: ~10 GB (with replicas: 20 GB)

---

## 🔍 Query Patterns

| Query | Frequency | Expected Latency | Data Source |
|-------|-----------|------------------|-------------|
| Get Top 100 | 100K/sec | < 10ms | Redis |
| Get Player Rank | 80K/sec | < 20ms | Redis |
| Get Around Me (±5) | 20K/sec | < 50ms | Redis |
| Submit Score | 100K/sec | < 100ms | Redis + Kafka |
| Get Player Stats | 50K/sec | < 50ms | Redis Cache + DB |
| Get Friends Leaderboard | 10K/sec | < 200ms | Redis + DB |
| Search Players | 5K/sec | < 100ms | Elasticsearch |

---

## ✅ What's Next

With entities defined, we'll design the RESTful APIs in the next section.

[Next: API Design →](./02-api-design.md)












