# PolyVoice LAN client

This standard-library client uses real framed TCP and signed UDP discovery/playback. The browser remains HTTPS/WebSocket-only and connects to the same TCP room hub through the backend gateway.

Run from lan-client with Python 3.12+:

```powershell
python -m polyvoice_client.client --email YOUR_EMAIL --ca-file C:\path\polyvoice.crt
```

Without --host it discovers all servers, displays their actual IP/ports and honors tcpTls. Select with --server-index. It prompts for a password and obtains a two-minute ticket via certificate-validated HTTPS (no insecure TLS bypass).

Manual fallback:

```powershell
python -m polyvoice_client.client --host SERVER_IP --tls --api-url https://SERVER_IP:8443/api/v1 --email YOUR_EMAIL --ca-file C:\path\polyvoice.crt
```

For trusted HTTP-only development, obtain a ticket through the API and provide POLYVOICE_NETWORK_TICKET in the process environment; --token is supported but may expose the ticket in process history. Login passwords/access tokens are never sent to the raw socket.

Commands:

- CREATE_ROOM Study room
- JOIN_ROOM ROOMCODE
- VIDEO_SELECTED VIDEO_UUID (host's owned video only)
- CHAT Hello
- PLAY 12.5 / PAUSE 15 / SEEK 24 (signed UDP; host only)
- SUBTITLE_SELECTED vi
- ROOM_USERS / LEAVE_ROOM / LOGOUT / quit

All connected clients, including passive viewers, register for UDP updates. Keys are supplied over TCP/TLS; packet signatures, timestamps and replay counters are checked. The CLI displays timestamp/state notifications; it is a network demonstration client, not a desktop video player. Browser playback uses the same authoritative events through the gateway.
