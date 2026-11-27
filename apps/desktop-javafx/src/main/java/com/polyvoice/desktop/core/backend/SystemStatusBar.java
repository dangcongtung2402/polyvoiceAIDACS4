package com.polyvoice.desktop.core.backend;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import javafx.animation.*;
import javafx.application.Platform;
import javafx.beans.value.ObservableValue;
import javafx.scene.control.Label;
import javafx.scene.layout.HBox;
import javafx.util.Duration;
import java.net.URI;
import java.net.http.*;
import java.util.LinkedHashMap;
import java.util.Map;

public final class SystemStatusBar extends HBox {
    private final Map<String, Label> lights = new LinkedHashMap<>();
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(java.time.Duration.ofSeconds(2)).build();
    private final Timeline poll;
    private URI backend;
    private long revision;
    private boolean running;

    public SystemStatusBar(ObservableValue<URI> address) {
        super(13);
        for (String[] entry : new String[][]{{"fastapi", "FastAPI :8000"}, {"n8n", "n8n :5678"}, {"database", "Database"},
                {"websocket", "WS :8765"}, {"udp", "LAN :41234"}}) {
            Label light = new Label("● " + entry[1]);
            light.setStyle("-fx-text-fill: #fb7185; -fx-font-size: 11;");
            lights.put(entry[0], light); getChildren().add(light);
        }
        address.addListener((observable, previous, current) -> { backend = current; revision++; check(); });
        backend = address.getValue();
        poll = new Timeline(new KeyFrame(Duration.seconds(8), event -> check()));
        poll.setCycleCount(Timeline.INDEFINITE);
        sceneProperty().addListener((observable, previous, current) -> {
            if (current == null) poll.stop(); else { poll.play(); check(); }
        });
    }

    private void check() {
        if (backend == null || running) return;
        running = true; long version = revision;
        HttpRequest request = HttpRequest.newBuilder(BackendAddress.route(backend, "/api/health"))
                .timeout(java.time.Duration.ofSeconds(5)).GET().build();
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString()).whenComplete((response, error) -> {
            JsonNode health = null;
            try { if (error == null && response.statusCode() == 200) health = new ObjectMapper().readTree(response.body()); }
            catch (Exception ignored) { }
            JsonNode value = health;
            Platform.runLater(() -> {
                running = false;
                if (version != revision) { check(); return; }
                lights.forEach((component, label) -> {
                    String state = value == null ? "offline" : value.path(component).path("status").asText();
                    boolean ready = state.equals("running") || state.equals("connected");
                    label.setStyle("-fx-text-fill: " + (ready ? "#34d399" : "#fb7185") + "; -fx-font-size: 11;");
                    if (component.equals("database") && value != null) label.setText("● " + value.path("database").path("engine").asText("Database"));
                });
            });
        });
    }
}
