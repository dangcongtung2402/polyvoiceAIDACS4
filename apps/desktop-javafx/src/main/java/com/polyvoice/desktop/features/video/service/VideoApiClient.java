package com.polyvoice.desktop.features.video.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.polyvoice.desktop.core.backend.BackendAddress;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

public final class VideoApiClient {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final HttpClient HTTP = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(5))
            .build();
    private static final Duration BASIC = Duration.ofSeconds(15);
    private static final Duration VIDEO = Duration.ofMinutes(3);
    private static final Duration TRANSFER = Duration.ofMinutes(30);
    private static final Set<String> VIDEO_EXTENSIONS = Set.of(".mp4", ".mov", ".mkv", ".avi");
    private final URI backend;

    public VideoApiClient(URI backend) {
        this.backend = backend;
    }

    public record Account(String accessToken, String displayName, String userId) { }
    public record Source(String url, String title, double durationSeconds) { }
    public record Draft(Path file, String url, String title, String source, String target, boolean subtitles) { }
    public record Video(UUID id, String title, String status, int progress, URI thumbnail, List<String> targets) {
        public boolean completed() {
            return "completed".equals(status);
        }
    }
    public record Job(UUID id, String title, String status, int progress, String step, String error, boolean canResume) {
        public boolean running() {
            return "queued".equals(status) || "processing".equals(status);
        }

        public boolean hasResult() {
            return "completed".equals(status) || "partially_completed".equals(status);
        }
    }
    public record Output(String language, boolean original, String path, String extension) { }
    public record Results(List<Output> outputs) { }

    public static final class ApiError extends IOException {
        private final int status;

        ApiError(int status, String message) {
            super(message);
            this.status = status;
        }

        public int status() {
            return status;
        }
    }

    public Account signIn(String email, String password, String displayName) throws IOException, InterruptedException {
        boolean registering = displayName != null;
        var request = registering
                ? Map.of("email", email, "password", password, "display_name", displayName)
                : Map.of("email", email, "password", password);
        JsonNode reply = post(registering ? "/auth/register" : "/auth/login", null, request, BASIC);
        String token = reply.path("access_token").asText();
        if (token.isBlank()) {
            throw new IOException("Backend không trả về phiên đăng nhập.");
        }
        return new Account(token, reply.path("user").path("display_name").asText(email), reply.path("user").path("id").asText());
    }

    public Source analyze(Account account, String url) throws IOException, InterruptedException {
        JsonNode reply = post("/videos/url/analyze", account, Map.of("url", url), VIDEO);
        return new Source(reply.path("source_url").asText(url), reply.path("title").asText(),
                reply.path("duration_seconds").asDouble(-1));
    }

    public Video create(Account account, Draft draft) throws IOException, InterruptedException {
        var targets = List.of(Map.of("language_code", draft.target(), "generate_subtitle", draft.subtitles()));
        JsonNode reply;
        if (draft.file() == null) {
            reply = post("/videos/url", account, Map.of("url", draft.url(), "title", draft.title(),
                    "source_language", draft.source(), "targets", targets, "generate_subtitles", draft.subtitles(),
                    "rights_confirmed", true), VIDEO);
        } else {
            String boundary = "polyvoice-" + UUID.randomUUID();
            String fields = field(boundary, "title", draft.title())
                    + field(boundary, "source_language", draft.source())
                    + field(boundary, "generate_subtitles", Boolean.toString(draft.subtitles()))
                    + field(boundary, "targets", JSON.writeValueAsString(targets));
            String extension = extensionOf(draft.file().getFileName().toString());
            String header = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\"video"
                    + extension + "\"\r\nContent-Type: application/octet-stream\r\n\r\n";
            var body = HttpRequest.BodyPublishers.concat(HttpRequest.BodyPublishers.ofString(fields + header),
                    HttpRequest.BodyPublishers.ofFile(draft.file()),
                    HttpRequest.BodyPublishers.ofString("\r\n--" + boundary + "--\r\n"));
            reply = send(request("/videos", account, TRANSFER)
                    .header("Content-Type", "multipart/form-data; boundary=" + boundary).POST(body).build());
        }
        return video(reply);
    }

    public void queue(Account account, UUID id, boolean reuseTranscript) throws IOException, InterruptedException {
        send(request(videoRoute(id, "/process" + (reuseTranscript ? "?reuse_transcript=true" : "")), account, BASIC)
                .POST(HttpRequest.BodyPublishers.noBody()).build());
    }

    public Job status(Account account, UUID id) throws IOException, InterruptedException {
        var reply = send(request(videoRoute(id, "/processing"), account, BASIC).GET().build());
        return new Job(id, reply.path("title").asText(), reply.path("status").asText(),
                reply.path("overall_progress").asInt(), reply.path("current_step").asText(""),
                reply.path("error_message").asText(""), reply.path("can_resume").asBoolean());
    }

    public List<Video> library(Account account, String search) throws IOException, InterruptedException {
        String suffix = search.isBlank() ? "" : "?search=" + URLEncoder.encode(search, StandardCharsets.UTF_8);
        JsonNode reply = send(request("/videos" + suffix, account, BASIC).GET().build());
        if (!reply.isArray()) {
            throw new IOException("Phản hồi thư viện video không hợp lệ.");
        }
        List<Video> videos = new ArrayList<>();
        for (JsonNode item : reply) {
            videos.add(video(item));
        }
        return List.copyOf(videos);
    }

    public Results results(Account account, UUID id) throws IOException, InterruptedException {
        JsonNode reply = send(request(videoRoute(id, "/result"), account, BASIC).GET().build());
        List<Output> items = new ArrayList<>();
        addOutputs(items, reply.path("audio_tracks"), "video_url", false);
        addOutputs(items, reply.path("subtitle_tracks"), "url", true);
        addOutputs(items, reply.path("subtitle_tracks"), "srt_url", true);
        return new Results(List.copyOf(items));
    }

    public URI mediaUri(String location) throws IOException {
        URI path;
        try {
            path = URI.create(location);
        } catch (IllegalArgumentException invalid) {
            throw new IOException("Địa chỉ tệp kết quả không hợp lệ.", invalid);
        }
        if (path.isAbsolute() || path.getRawAuthority() != null || path.getFragment() != null
                || path.getRawPath() == null || !path.normalize().getRawPath().startsWith("/media/")) {
            throw new IOException("Địa chỉ tệp kết quả không hợp lệ.");
        }
        return BackendAddress.route(backend, path.toASCIIString());
    }

    public void save(Output output, Path target) throws IOException, InterruptedException {
        URI source = mediaUri(output.path());
        Path absolute = target.toAbsolutePath();
        Path partial = Files.createTempFile(absolute.getParent(), ".polyvoice-", ".part");
        try {
            var request = HttpRequest.newBuilder(source).timeout(TRANSFER).GET().build();
            var response = HTTP.send(request, HttpResponse.BodyHandlers.ofFile(partial,
                    StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING));
            if (response.statusCode() != 200 || Files.size(partial) == 0) {
                throw new IOException("Không tải được tệp. Bấm Làm mới kết quả rồi thử lại.");
            }
            try {
                Files.move(partial, absolute, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException unsupported) {
                Files.move(partial, absolute, StandardCopyOption.REPLACE_EXISTING);
            }
        } finally {
            Files.deleteIfExists(partial);
        }
    }

    private static String field(String boundary, String name, String value) {
        return "--" + boundary + "\r\nContent-Disposition: form-data; name=\"" + name + "\"\r\n\r\n" + value + "\r\n";
    }

    public static String extensionOf(String filename) {
        int dot = filename.lastIndexOf('.');
        return dot < 0 ? "" : filename.substring(dot).toLowerCase(java.util.Locale.ROOT);
    }

    private Video video(JsonNode node) throws IOException {
        UUID id;
        try {
            id = UUID.fromString(node.path("id").asText());
        } catch (IllegalArgumentException badId) {
            throw new IOException("Backend không trả về mã video hợp lệ.", badId);
        }
        URI thumbnail = null;
        String location = node.path("thumbnail_url").asText();
        if (!location.isBlank()) {
            try {
                thumbnail = mediaUri(location);
            } catch (IOException ignored) {
                // A missing or invalid preview should not block access to the video.
            }
        }
        List<String> targets = new ArrayList<>();
        for (JsonNode language : node.path("target_languages")) {
            if (language.isTextual() && !language.asText().isBlank()) {
                targets.add(language.asText());
            }
        }
        return new Video(id, node.path("title").asText(), node.path("status").asText(),
                node.path("overall_progress").asInt(), thumbnail, List.copyOf(targets));
    }

    private static void addOutputs(List<Output> items, JsonNode tracks, String urlField, boolean subtitle) {
        for (JsonNode track : tracks) {
            String path = track.path(urlField).asText();
            if (!path.isBlank()) {
                String suffix = extensionOf(path.split("\\?", 2)[0]);
                String extension = subtitle ? ("srt_url".equals(urlField) ? ".srt" : ".vtt") : VIDEO_EXTENSIONS.contains(suffix) ? suffix : ".mp4";
                items.add(new Output(track.path("language_code").asText(), track.path("is_original").asBoolean(),
                        path, extension));
            }
        }
    }

    private static String videoRoute(UUID id, String suffix) {
        return "/videos/" + id + suffix;
    }

    public JsonNode get(Account account, String route) throws IOException, InterruptedException {
        return send(request(route, account, VIDEO).GET().build());
    }

    public JsonNode post(Account account, String route, Object body) throws IOException, InterruptedException {
        return post(route, account, body, VIDEO);
    }

    public URI backend() { return backend; }

    public String readMedia(String path) throws IOException, InterruptedException {
        var response = HTTP.send(HttpRequest.newBuilder(mediaUri(path)).timeout(BASIC).GET().build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (response.statusCode() != 200) throw new IOException("Không đọc được phụ đề. Làm mới kết quả để lấy URL mới.");
        return response.body();
    }

    public String transcriptText(Account account, UUID id) throws IOException, InterruptedException {
        var response = HTTP.send(request(videoRoute(id, "/transcript.txt"), account, BASIC).GET().build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (response.statusCode() != 200) throw new ApiError(response.statusCode(), errorMessage(response.body(), response.statusCode()));
        return response.body();
    }

    private JsonNode post(String route, Account account, Object payload, Duration timeout)
            throws IOException, InterruptedException {
        return send(request(route, account, timeout).header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(payload))).build());
    }

    private HttpRequest.Builder request(String route, Account account, Duration timeout) {
        var builder = HttpRequest.newBuilder(BackendAddress.route(backend, "/api/v1" + route))
                .timeout(timeout).header("Accept", "application/json");
        if (account != null) {
            builder.header("Authorization", "Bearer " + account.accessToken());
        }
        return builder;
    }

    private static JsonNode send(HttpRequest request) throws IOException, InterruptedException {
        var response = HTTP.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        int status = response.statusCode();
        if (status < 200 || status >= 300) {
            throw new ApiError(status, errorMessage(response.body(), status));
        }
        JsonNode reply = JSON.readTree(response.body());
        if (reply == null || reply.isNull()) {
            throw new IOException("Backend trả về phản hồi trống.");
        }
        return reply;
    }

    private static String errorMessage(String body, int status) {
        try {
            JsonNode response = JSON.readTree(body);
            if (response == null) {
                return "Backend trả về HTTP " + status + ".";
            }
            JsonNode detail = response.path("detail");
            if (detail.isTextual()) {
                return detail.asText();
            }
            if (detail.isArray() && detail.size() > 0) {
                return validationMessage(detail.get(0));
            }
        } catch (IOException ignored) {
            // Proxies can return HTML instead of the API error schema.
        }
        return "Backend trả về HTTP " + status + ".";
    }

    private static String validationMessage(JsonNode error) {
        JsonNode location = error.path("loc");
        String key = location.isArray() && !location.isEmpty() ? location.get(location.size() - 1).asText() : "";
        String field = switch (key) {
            case "email" -> "Email";
            case "password" -> "Mật khẩu";
            case "display_name" -> "Tên hiển thị";
            default -> "";
        };
        String type = error.path("type").asText();
        return switch (type) {
            case "missing" -> {
                if (key.equals("body")) {
                    yield "Backend không nhận được dữ liệu gửi lên. Vui lòng thử lại.";
                }
                yield field.isEmpty() ? "Thiếu thông tin bắt buộc." : field + " là trường bắt buộc.";
            }
            case "string_too_short" -> field.isEmpty()
                    ? "Thông tin nhập quá ngắn." : field + " cần ít nhất " + error.path("ctx").path("min_length").asInt() + " ký tự.";
            case "string_too_long" -> field.isEmpty()
                    ? "Thông tin nhập quá dài." : field + " chỉ được tối đa " + error.path("ctx").path("max_length").asInt() + " ký tự.";
            default -> error.path("msg").asText("Thông tin gửi lên không hợp lệ.").replaceFirst("^Value error, ", "");
        };
    }
}
