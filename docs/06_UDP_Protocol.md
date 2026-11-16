# 06 — UDP Protocol

## Discovery

Broadcast VIDEO_AI_SERVER_DISCOVERY to UDP 5001. Replies include service, version, ip, tcpPort, httpsPort, udpPort and tcpTls. The client deduplicates multiple replies, supports --server-index, observes a finite timeout and supports --host as fallback. Docker Desktop/NAT or Wi-Fi isolation may prevent broadcast delivery even when manual IP works.

```mermaid
sequenceDiagram
  participant C as LAN client
  participant LAN as Broadcast network
  participant S as Discovery service
  C->>LAN: UDP 5001 broadcast
  LAN->>S: VIDEO_AI_SERVER_DISCOVERY
  S-->>C: Server IP / ports / tcpTls
  alt timeout or isolated subnet
    C->>C: Report unavailable; use manual IP
  end
```

## Playback

After TCP/TLS authentication and room join, every client, including passive viewers, sends REGISTER to UDP 5002. Repeat registration every 20 seconds. Keys are session-specific and last only while the authenticated TCP session exists.

```json
{"version":1,"sessionId":"uuid","roomId":"uuid","action":"PLAY","position":12.5,"sequence":2,"sentAt":1790000000,"signature":"HMAC-SHA256"}
```

Signature: HMAC-SHA256 of sorted-key compact UTF-8 JSON excluding signature, using udpSecret from AUTH_OK. No login/access/network bearer token is sent in UDP or broadcast to other clients. Reject timestamps outside ±30 seconds, nonfinite/invalid positions, wrong sessions/rooms, invalid signatures, duplicate or decreasing per-session sequence, and unregistered endpoints. Clients need reasonably synchronized clocks.

Only the host's valid PLAY/PAUSE/SEEK commands update the database. The server allocates a separate room revision. Passive clients receive individually signed notifications; stale room revisions are ignored. TCP delivers the same authoritative state to browser gateways. TCP host commands also notify registered UDP clients.

UDP is lossy. Rejoin through TCP to obtain a current snapshot; the browser reconnects automatically and hosts send a position correction every five seconds. Registration expires after 45 seconds without activity. HMAC authenticates but does not encrypt timestamps; protecting the key exchange requires TCP TLS (enabled by the HTTPS overlay).
