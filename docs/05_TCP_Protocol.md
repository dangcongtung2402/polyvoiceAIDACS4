# 05 — TCP Protocol

Persistent TCP on port 5000 carries four-byte unsigned big-endian length-prefixed UTF-8 JSON. Maximum frame size: 1 MiB. Do not treat one socket receive as a complete frame.

```json
{"version":1,"type":"CHAT","payload":{"message":"Hello"}}
```

The first frame is AUTH (LOGIN is an alias) with a two-minute network-scoped ticket obtained through authenticated HTTPS POST /api/v1/network/ticket. CONNECT means establishing the socket. AUTH_OK contains userId, sessionId and a random per-session udpSecret; clients must not log that key. Regular access JWTs cannot authenticate raw sockets. LOGOUT closes the connection after LOGOUT_OK.

Commands: PING, CREATE_ROOM, JOIN_ROOM, LEAVE_ROOM, CHAT, ROOM_USERS, PLAY, PAUSE, SEEK, VIDEO_SELECTED, SUBTITLE_SELECTED, LOGOUT. Chat events include message ID, user ID, displayName, message, sharedSubtitle, and sentAt.

```mermaid
sequenceDiagram
  participant C as TCP client
  participant S as Room hub
  participant DB as PostgreSQL
  C->>S: TCP/TLS CONNECT
  C->>S: AUTH(ticket)
  S->>DB: Check active user
  S-->>C: AUTH_OK(sessionId, udpSecret)
  C->>S: JOIN_ROOM(code)
  S->>DB: Membership
  S-->>C: ROOM_JOINED(snapshot), ROOM_USERS
  C->>S: CHAT(message)
  S->>DB: Persist
  S-->>C: CHAT broadcast
  C->>S: PING every 20s
  S-->>C: PONG
  C->>S: LOGOUT
  S-->>C: LOGOUT_OK and close
```

The host alone controls shared playback/video. The server allocates playback revisions; client counters do not overwrite authoritative state. Invalid commands produce ERROR without disconnecting an otherwise valid session. Authentication times out after 10 seconds, idle connections after 90 seconds, and stalled sends after 5 seconds.

SUBTITLE_SELECTED is host-only with payload {languageCode, slot}, where slot is primary or secondary. The server validates the selected video track, persists primaryLanguageCode/secondaryLanguageCode in the snapshot and broadcasts them. Browser guests follow this selection by default and may choose a local override; their local preference does not mutate the room.

Presence is deduplicated by user and counted across connections. Disconnecting one tab does not mark another tab offline. Transport loss preserves membership; explicit LEAVE_ROOM revokes that connection's membership when the user's last room connection leaves.

The HTTPS overlay enables TLS on raw TCP as well as HTTPS. In HTTP development mode TCP is plaintext: use only on a trusted local network. Never publish this mode to the Internet.
