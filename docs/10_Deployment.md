# 10 — Deployment

## Preparation

Copy `.env.example` to `.env.docker` to create the configuration. Fill POSTGRES_PASSWORD and SECRET_KEY with separate random 32+ character values (hex avoids database URL escaping issues). Add real Azure credentials and configure the LLM separately. Use the server's LAN IP in NETWORK_ADVERTISED_HOST. Set CORS_ORIGINS only for browser clients calling the API from another origin.

## HTTP development

```powershell
docker compose --env-file .env.docker up --build -d
docker compose --env-file .env.docker ps
```

Backend startup applies Alembic before the API reports readiness. The network process waits for the backend health check. In JavaFX **Settings**, set the backend address to `http://SERVER_IP:8000`. HTTP and raw TCP are suitable for a trusted development LAN.

For native execution, install Python 3.12+, FFmpeg/ffprobe and PostgreSQL. Node 24 is the JavaScript runtime for yt-dlp YouTube acquisition. Install `backend/requirements.txt`, configure `backend/.env`, apply migrations, then run the API and `network_server.py`. Launch the Windows app separately with JDK 17 and Maven Wrapper. The backend host or container needs outbound HTTPS and DNS access to YouTube for URL analysis and acquisition. [Desktop setup](../apps/desktop-javafx/README.md)

## HTTPS + TCP TLS demo

Use a trusted certificate or generate a demo certificate with SANs for the LAN IP, localhost and `network`, the Compose DNS name. Place `polyvoice.crt` and `polyvoice.key` in the locally ignored `deploy/certs/`. [OpenSSL example](reports/DEMO_GUIDE.md#3-https-và-tcp-tls)

```powershell
docker compose --env-file .env.docker -f docker-compose.yml -f docker-compose.https.yml up --build -d
```

The overlay enables the HTTPS API and WebSocket gateway on 8443 and TCP TLS on 5000. In JavaFX **Settings**, set the backend address to `https://SERVER_HOST:8443`. LAN CLI clients can pass `--ca-file` and detect TLS through discovery. With a manual address, pass `--tls`.

NETWORK_TLS_SERVER_NAME defaults to `network` in the overlay and can be overridden through the Compose env file. That name and the IP or hostname used by desktop and CLI clients must appear in the applicable certificate SANs. Gateway-to-TLS-TCP with DNS:network has a passing loopback integration test. Verify certificate routing and trust in Docker during deployment.

Trust the certificate issuer in the Java runtime used by the desktop app. Set APP_ENV=production and a unique secret for secure mode.

Allow TCP 8443/5000 and UDP 5001/5002 on the intended trusted subnet. PostgreSQL host mapping is loopback-only. Docker Desktop can filter UDP broadcasts; if necessary run network_server.py natively with DATABASE_URL pointing to the host's published 5433 port, stop the container network service to avoid port collisions, and set the API's NETWORK_STATUS_HOST to host.docker.internal. Manual IP does not prove broadcast discovery passed.

## Operational limitations

One network replica is supported. Scaling requires shared event distribution and presence. Restarts can interrupt FastAPI background processing. Back up the database and storage together and run migrations on a staging copy first. Request a fresh media URL after expiration.

Regeneration stages versioned files and swaps target rows only after full validation; failures preserve prior translated/dubbed results. Superseded public files remain until video deletion so issued URLs continue to work. Monitor storage/quota and design expiry-aware garbage collection before prolonged production use.
