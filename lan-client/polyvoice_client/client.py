"""Standard-library LAN client. Browsers use the API's WebSocket-to-TCP gateway."""
import argparse
import getpass
import hashlib
import hmac
import json
import os
import socket
import ssl
import struct
import threading
import time
import urllib.request

DISCOVERY_REQUEST = b"VIDEO_AI_SERVER_DISCOVERY"


def discover(port=5001, timeout=2.0):
    results = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        client.bind(("", 0))
        client.sendto(DISCOVERY_REQUEST, ("255.255.255.255", port))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            client.settimeout(max(.01, deadline - time.monotonic()))
            try:
                payload, address = client.recvfrom(8192)
                item = json.loads(payload)
                if item.get("service") == "VIDEO_AI_SERVER":
                    # Prefer the actual responder address over an unusable advertised loopback.
                    if item.get("ip") in {"127.0.0.1", "0.0.0.0", ""}:
                        item["ip"] = address[0]
                    results[(item["ip"], item["tcpPort"])] = item
            except socket.timeout:
                break
            except (ValueError, KeyError):
                continue
    return list(results.values())


def signed_packet(value, secret):
    unsigned = {key: item for key, item in value.items() if key != "signature"}
    body = json.dumps(unsigned, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return {**unsigned, "signature": hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()}


def login_ticket(api_url, email, password, ca_file=None):
    if not api_url.startswith("https://"):
        raise ValueError("Login requires an HTTPS API URL")
    context = ssl.create_default_context(cafile=ca_file)
    def request(path, data=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(api_url.rstrip("/") + path,
                                     data=json.dumps(data).encode() if data is not None else None,
                                     headers=headers, method="POST")
        with urllib.request.urlopen(req, context=context, timeout=20) as response:
            return json.load(response)
    auth = request("/auth/login", {"email": email, "password": password})
    return request("/network/ticket", token=auth["access_token"])["ticket"]


class TCPClient:
    def __init__(self, host, port, token, *, tls=False, ca_file=None, server_name=None):
        self.socket = socket.create_connection((host, port), timeout=10)
        if tls:
            context = ssl.create_default_context(cafile=ca_file)
            self.socket = context.wrap_socket(self.socket, server_hostname=server_name or host)
        self.socket.settimeout(None)
        self._send_lock = threading.Lock()
        self.send("AUTH", {"token": token})
        auth = self.receive()
        if auth["type"] != "AUTH_OK":
            self.close()
            raise PermissionError("Network authentication failed")
        self.session_id = auth["payload"]["sessionId"]
        self.udp_secret = auth["payload"]["udpSecret"]

    def send(self, message_type, payload):
        body = json.dumps({"version": 1, "type": message_type, "payload": payload},
                          separators=(",", ":")).encode()
        with self._send_lock:
            self.socket.sendall(struct.pack(">I", len(body)) + body)

    def receive(self):
        size = struct.unpack(">I", self._exact(4))[0]
        if not 0 < size <= 1048576:
            raise ValueError("Invalid TCP frame size")
        return json.loads(self._exact(size))

    def _exact(self, size):
        data = bytearray()
        while len(data) < size:
            chunk = self.socket.recv(size - len(data))
            if not chunk:
                raise ConnectionError("Server disconnected")
            data.extend(chunk)
        return bytes(data)

    def close(self):
        self.socket.close()


class UDPPlaybackClient:
    def __init__(self, host, port, session_id, secret, on_state=print):
        self.address = (socket.gethostbyname(host), port)
        self.session_id, self.secret = session_id, secret
        self.room_id = None
        self.sequence = 0
        self.last_revision = 0
        self._lock = threading.Lock()
        self._stopped = threading.Event()
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("", 0))
        self.socket.settimeout(1)
        self.on_state = on_state
        self.thread = threading.Thread(target=self._receive, daemon=True)
        self.thread.start()

    def join(self, room_id):
        with self._lock:
            self.room_id = room_id
            self.last_revision = 0
        self.send("REGISTER")

    def send(self, action, position=0):
        with self._lock:
            if not self.room_id:
                return
            self.sequence += 1
            value = signed_packet({"version": 1, "sessionId": self.session_id,
                "roomId": self.room_id, "action": action, "position": position,
                "sequence": self.sequence, "sentAt": time.time()}, self.secret)
            self.socket.sendto(json.dumps(value, separators=(",", ":")).encode(), self.address)

    def _receive(self):
        while not self._stopped.is_set():
            try:
                data, address = self.socket.recvfrom(4096)
                value = json.loads(data)
                if address != self.address or value.get("sessionId") != self.session_id:
                    continue
                if value.get("roomId") != self.room_id or abs(time.time() - value["sentAt"]) > 30:
                    continue
                expected = signed_packet(value, self.secret)["signature"]
                if not hmac.compare_digest(expected, value.get("signature", "")):
                    continue
                if value["action"] == "REGISTERED":
                    continue
                revision = value["sequence"]
                if revision <= self.last_revision:
                    continue
                self.last_revision = revision
                self.on_state(value)
            except socket.timeout:
                continue
            except (OSError, ValueError, KeyError, TypeError):
                if self._stopped.is_set():
                    return

    def close(self):
        self._stopped.set()
        self.socket.close()
        self.thread.join(timeout=2)


def main():
    parser = argparse.ArgumentParser(description="PolyVoice authenticated TCP + signed UDP LAN client")
    parser.add_argument("--host", help="Manual IP fallback; otherwise use discovery")
    parser.add_argument("--tcp-port", type=int, default=5000)
    parser.add_argument("--sync-port", type=int, default=5002)
    parser.add_argument("--discovery-port", type=int, default=5001)
    parser.add_argument("--server-index", type=int, default=0, help="Select among discovered servers")
    parser.add_argument("--api-url", help="HTTPS URL ending in /api/v1; inferred from discovery")
    parser.add_argument("--email")
    parser.add_argument("--ca-file", help="Trusted CA/certificate PEM for the demo HTTPS server")
    parser.add_argument("--tls", action="store_true", help="Use TLS on the raw TCP connection")
    parser.add_argument("--tls-server-name", help="Certificate DNS name; defaults to server IP")
    parser.add_argument("--token", default=os.environ.get("POLYVOICE_NETWORK_TICKET"),
                        help="Short-lived ticket; prefer interactive HTTPS login or environment variable")
    args = parser.parse_args()
    servers = discover(args.discovery_port) if not args.host else []
    if args.host:
        server = {"ip": args.host, "tcpPort": args.tcp_port, "udpPort": args.sync_port, "httpsPort": 8443}
    elif not servers:
        raise SystemExit("No server discovered. Check firewall/subnet or use --host.")
    else:
        for index, found in enumerate(servers):
            print(index, json.dumps(found, ensure_ascii=False))
        if not 0 <= args.server_index < len(servers):
            raise SystemExit("Invalid --server-index")
        server = servers[args.server_index]
    token = args.token
    if not token:
        url = args.api_url or f'https://{server["ip"]}:{server["httpsPort"]}/api/v1'
        token = login_ticket(url, args.email or input("Email: "), getpass.getpass("Password: "), args.ca_file)
    client = TCPClient(server["ip"], server["tcpPort"], token,
                       tls=args.tls or server.get("tcpTls", False),
                       ca_file=args.ca_file, server_name=args.tls_server_name)
    stopped = threading.Event()
    udp = UDPPlaybackClient(server["ip"], server.get("udpPort", args.sync_port),
                            client.session_id, client.udp_secret,
                            lambda state: print("\nUDP PLAYBACK", json.dumps(state, ensure_ascii=False)))

    def reader():
        try:
            while not stopped.is_set():
                envelope = client.receive()
                if envelope["type"] in {"ROOM_JOINED", "ROOM_CREATED"}:
                    payload = envelope["payload"]
                    udp.join(payload.get("id") or payload["roomId"])
                elif envelope["type"] == "ROOM_LEFT":
                    udp.room_id = None
                if envelope["type"] != "PONG":
                    print("\nTCP", json.dumps(envelope, ensure_ascii=False))
        except (OSError, ValueError, ConnectionError) as error:
            stopped.set()
            print("\nDisconnected:", error)

    def heartbeat():
        while not stopped.wait(20):
            try:
                client.send("PING", {})
                udp.send("REGISTER")
            except OSError:
                stopped.set()

    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(target=heartbeat, daemon=True).start()
    print("CREATE_ROOM title | JOIN_ROOM code | CHAT text | PLAY/PAUSE/SEEK seconds (UDP)")
    print("VIDEO_SELECTED video-uuid | SUBTITLE_SELECTED language | LEAVE_ROOM | quit")
    try:
        while not stopped.is_set():
            line = input("> ").strip()
            command, _, text = line.partition(" ")
            command = command.upper()
            if command == "QUIT":
                break
            if command in {"PLAY", "PAUSE", "SEEK"}:
                udp.send(command, float(text))
                continue
            payload = {}
            if command == "CREATE_ROOM": payload = {"title": text}
            elif command == "JOIN_ROOM": payload = {"code": text}
            elif command == "CHAT": payload = {"message": text}
            elif command == "VIDEO_SELECTED": payload = {"videoId": text}
            elif command == "SUBTITLE_SELECTED": payload = {"languageCode": text}
            client.send(command, payload)
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        stopped.set()
        udp.close()
        client.close()


if __name__ == "__main__":
    main()
