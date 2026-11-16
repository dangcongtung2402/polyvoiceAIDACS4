package com.polyvoice.desktop.core.backend;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import javafx.concurrent.Service;
import javafx.concurrent.Task;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class BackendHealthService extends Service<BackendHealthService.Health> {
    private static final String DEFAULT_BASE_URL = "http://127.0.0.1:8000";
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
    private final ObjectMapper json = new ObjectMapper();
    private URI endpoint;

    public record Health(boolean ready, boolean database, boolean ffmpeg, boolean ffprobe) { }

    public static String defaultBaseUrl() {
        String configured = System.getenv("POLYVOICE_BACKEND_URL");
        return configured == null || configured.isBlank() ? DEFAULT_BASE_URL : configured;
    }

    public void check(String address) {
        URI base = URI.create(address.strip());
        String scheme = base.getScheme();
        if ((!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme))
                || base.getHost() == null || base.getUserInfo() != null
                || base.getQuery() != null || base.getFragment() != null) {
            throw new IllegalArgumentException("Nhập địa chỉ backend HTTP hoặc HTTPS hợp lệ.");
        }
        endpoint = URI.create(base.toASCIIString().replaceFirst("/+$", "") + "/api/health");
        restart();
    }

    @Override
    protected Task<Health> createTask() {
        URI requestUri = endpoint;
        return new Task<>() {
            @Override
            protected Health call() throws Exception {
                HttpRequest request = HttpRequest.newBuilder(requestUri)
                        .timeout(Duration.ofSeconds(8))
                        .header("Accept", "application/json")
                        .GET()
                        .build();
                HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
                if (response.statusCode() != 200) {
                    throw new IOException("Backend trả về HTTP " + response.statusCode() + ".");
                }
                JsonNode body = json.readTree(response.body());
                if (body == null || !"running".equals(body.path("fastapi").path("status").asText())) {
                    throw new IOException("Phản hồi health check không hợp lệ.");
                }
                return new Health("ok".equals(body.path("status").asText()),
                        componentIs(body, "database", "connected"),
                        componentIs(body, "ffmpeg", "available"),
                        componentIs(body, "ffprobe", "available"));
            }
        };
    }

    private static boolean componentIs(JsonNode body, String component, String expected) {
        return expected.equals(body.path(component).path("status").asText());
    }
}
