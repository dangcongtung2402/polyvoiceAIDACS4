package com.polyvoice.desktop.features.rooms;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import javafx.application.Platform;
import java.net.*;
import java.net.http.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;
import java.util.function.Consumer;

public final class RoomClient implements AutoCloseable {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    private volatile WebSocket socket;
    private String roomId;
    private volatile long revision;
    private CompletableFuture<Void> outgoing = CompletableFuture.completedFuture(null);

    public void connect(URI backend, String room, String token, Consumer<JsonNode> receive, Consumer<String> failure) {
        close(); roomId = room; long version = revision;
        try {
            boolean secure = "https".equals(backend.getScheme());
            URI endpoint = new URI(secure ? "wss" : "ws", null, backend.getHost(), secure ? backend.getPort() : 8765,
                    "/api/v1/ws/rooms/" + room, null, null);
            HTTP.newWebSocketBuilder().connectTimeout(Duration.ofSeconds(8)).buildAsync(endpoint, new WebSocket.Listener() {
                private final StringBuilder message = new StringBuilder();
                @Override public void onOpen(WebSocket webSocket) {
                    if (version != revision) { webSocket.abort(); return; }
                    socket = webSocket;
                    send("AUTH", Map.of("token", token));
                    webSocket.request(1);
                }
                @Override public CompletionStage<?> onText(WebSocket webSocket, CharSequence data, boolean last) {
                    if (message.length() + data.length() > 131072) { webSocket.abort(); return null; }
                    message.append(data);
                    if (last) {
                        try {
                            JsonNode event = JSON.readTree(message.toString());
                            Platform.runLater(() -> { if (version == revision) receive.accept(event); });
                        } catch (Exception error) {
                            Platform.runLater(() -> { if (version == revision) failure.accept("Thông điệp phòng không hợp lệ."); });
                        }
                        message.setLength(0);
                    }
                    webSocket.request(1);
                    return null;
                }
                @Override public CompletionStage<?> onPing(WebSocket webSocket, ByteBuffer message) {
                    webSocket.request(1); return webSocket.sendPong(message);
                }
                @Override public CompletionStage<?> onClose(WebSocket webSocket, int status, String reason) {
                    Platform.runLater(() -> { if (version == revision) failure.accept("Đã ngắt kết nối phòng (" + status + "). " + reason); });
                    return null;
                }
                @Override public void onError(WebSocket webSocket, Throwable error) {
                    Platform.runLater(() -> { if (version == revision) failure.accept("Mất kết nối Watch Room. Bấm Kết nối lại."); });
                }
            }).exceptionally(error -> {
                Platform.runLater(() -> { if (version == revision) failure.accept("Không kết nối được WebSocket 8765. Kiểm tra studio_server.py và tường lửa."); });
                return null;
            });
        } catch (URISyntaxException invalid) { failure.accept("Địa chỉ WebSocket không hợp lệ."); }
    }

    public synchronized void send(String type, Map<String, ?> payload) {
        WebSocket active = socket;
        if (active == null) return;
        try {
            String frame = JSON.writeValueAsString(Map.of("type", type, "roomId", roomId, "payload", payload, "sentAt", System.currentTimeMillis()));
            outgoing = outgoing.handle((ignored, failure) -> null)
                    .thenCompose(ignored -> active.sendText(frame, true)).thenApply(ignored -> null);
        }
        catch (Exception ignored) { /* Socket close callback reports connection loss. */ }
    }

    public record DiscoveredRoom(String host, int httpPort, String code, String name) {
        @Override public String toString() { return name + " · " + code + " · " + host; }
    }

    public static List<DiscoveredRoom> discover(String configuredHost) throws Exception {
        Map<String, DiscoveredRoom> rooms = new LinkedHashMap<>();
        try (DatagramSocket datagram = new DatagramSocket()) {
            datagram.setBroadcast(true); datagram.setSoTimeout(250);
            byte[] query = "POLYVOICE_DISCOVER_V1".getBytes(StandardCharsets.US_ASCII);
            Set<InetAddress> destinations = new HashSet<>();
            destinations.add(InetAddress.getByName("255.255.255.255"));
            destinations.add(InetAddress.getByName(configuredHost));
            for (NetworkInterface network : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (network.isUp() && !network.isLoopback()) for (InterfaceAddress address : network.getInterfaceAddresses()) {
                    if (address.getBroadcast() != null) destinations.add(address.getBroadcast());
                }
            }
            for (InetAddress address : destinations) {
                try { datagram.send(new DatagramPacket(query, query.length, address, 41234)); }
                catch (java.io.IOException ignored) { /* Other LAN interfaces can still respond. */ }
            }
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);
            while (System.nanoTime() < deadline) {
                DatagramPacket packet = new DatagramPacket(new byte[8192], 8192);
                try {
                    datagram.receive(packet);
                    JsonNode data = JSON.readTree(new String(packet.getData(), 0, packet.getLength(), StandardCharsets.UTF_8));
                    if (!"polyvoice-lan-v1".equals(data.path("protocol").asText())) continue;
                    int port = data.path("http_port").asInt(8000);
                    if (port < 1 || port > 65535) continue;
                    for (JsonNode room : data.path("rooms")) {
                        if (!room.path("code").asText().matches("[A-Z0-9]{6}")) continue;
                        String host = packet.getAddress().getHostAddress();
                        var found = new DiscoveredRoom(host, port, room.path("code").asText(), room.path("name").asText());
                        rooms.put(host + found.code(), found);
                    }
                } catch (SocketTimeoutException timeout) { /* Continue until the bounded deadline. */ }
                catch (com.fasterxml.jackson.core.JsonProcessingException invalid) { /* Ignore unrelated UDP data. */ }
            }
        }
        return List.copyOf(rooms.values());
    }

    @Override public synchronized void close() {
        revision++;
        WebSocket active = socket; socket = null;
        if (active != null) outgoing.whenComplete((ignored, failure) -> active.sendClose(WebSocket.NORMAL_CLOSURE, "Leaving room"));
        outgoing = CompletableFuture.completedFuture(null);
    }
}
