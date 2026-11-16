package com.polyvoice.desktop.features.dashboard.viewmodel;

import com.polyvoice.desktop.core.backend.BackendHealthService;
import com.polyvoice.desktop.features.dashboard.model.DemoVideo;
import javafx.beans.property.ReadOnlyBooleanProperty;
import javafx.beans.property.ReadOnlyObjectProperty;
import javafx.beans.property.ReadOnlyObjectWrapper;
import javafx.beans.property.ReadOnlyStringProperty;
import javafx.beans.property.ReadOnlyStringWrapper;

import java.io.File;
import java.net.URI;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class DashboardViewModel {
    private static final String NO_FILE = "Chưa chọn tệp video.";
    private static final String NO_URL = "Chưa lưu liên kết.";
    private static final Set<String> YOUTUBE_HOSTS = Set.of("youtube.com", "www.youtube.com",
            "m.youtube.com", "music.youtube.com", "youtu.be");
    private static final Pattern VIDEO_ID = Pattern.compile("[A-Za-z0-9_-]{6,64}");
    private static final List<DemoVideo> VIDEOS = List.of(
            new DemoVideo("Khám phá Phố cổ Hội An", "VI → EN", "04:28", "2 giờ trước", "hoi-an"),
            new DemoVideo("Giới thiệu du lịch Việt Nam", "VI → JP", "07:15", "Hôm qua", "travel"),
            new DemoVideo("Công nghệ AI trong giáo dục", "VI → EN", "03:40", "2 ngày trước", "education"));

    public enum Page {
        DASHBOARD("Tổng quan", "layout-dashboard"),
        CREATE("Tạo video", "clapperboard"),
        LIBRARY("Thư viện video", "folder-kanban"),
        ROOMS("Tham gia phòng", "users"),
        TRANSLATION("Dịch đa ngôn ngữ", "languages"),
        VOICE("Giọng nói AI", "mic"),
        SUBTITLES("Phụ đề thông minh", "captions"),
        PROCESSING("Xử lý và nâng cao", "sparkles"),
        SETTINGS("Cài đặt", "settings");

        private final String title;
        private final String icon;

        Page(String title, String icon) {
            this.title = title;
            this.icon = icon;
        }

        public String title() {
            return title;
        }

        public String icon() {
            return icon;
        }
    }

    public enum ConnectionState { CHECKING, READY, DEGRADED, OFFLINE }

    public record ConnectionStatus(String title, String details, ConnectionState state) { }

    private final BackendHealthService health;
    private final ReadOnlyObjectWrapper<Page> selectedPage = new ReadOnlyObjectWrapper<>();
    private final ReadOnlyStringWrapper videoSelection = new ReadOnlyStringWrapper(NO_FILE);
    private final ReadOnlyStringWrapper urlSelection = new ReadOnlyStringWrapper(NO_URL);
    private final ReadOnlyObjectWrapper<ConnectionStatus> connection = new ReadOnlyObjectWrapper<>(
            new ConnectionStatus("Đang kiểm tra backend…", "", ConnectionState.CHECKING));
    private String backendUrl;

    public DashboardViewModel(BackendHealthService health) {
        this.health = health;
        health.setOnRunning(event -> connection.set(new ConnectionStatus("Đang kiểm tra backend…",
                "Đang kiểm tra kết nối với Python.", ConnectionState.CHECKING)));
        health.setOnSucceeded(event -> updateHealth(health.getValue()));
        health.setOnFailed(event -> connection.set(new ConnectionStatus("Mất kết nối backend",
                "Kiểm tra địa chỉ và trạng thái của dịch vụ Python, sau đó thử lại.", ConnectionState.OFFLINE)));
    }

    public void selectPage(Page page) {
        selectedPage.set(page);
    }

    public ReadOnlyObjectProperty<Page> selectedPageProperty() {
        return selectedPage.getReadOnlyProperty();
    }

    public List<DemoVideo> recentVideos() {
        return VIDEOS;
    }

    public List<DemoVideo> searchVideos(String query) {
        String keyword = searchKey(query);
        return VIDEOS.stream().filter(video -> searchKey(video.title()).contains(keyword)).toList();
    }

    public void selectVideo(File file) {
        videoSelection.set("%s  ·  %.1f MB".formatted(file.getName(), file.length() / 1_000_000.0));
        urlSelection.set(NO_URL);
    }

    public boolean selectUrl(String input) {
        String value = input.strip();
        if (!isYoutubeAddress(value)) {
            return false;
        }
        urlSelection.set(value);
        videoSelection.set(NO_FILE);
        return true;
    }

    public ReadOnlyStringProperty videoSelectionProperty() {
        return videoSelection.getReadOnlyProperty();
    }

    public ReadOnlyStringProperty urlSelectionProperty() {
        return urlSelection.getReadOnlyProperty();
    }

    public void refreshHealth(String address) {
        backendUrl = address.strip();
        try {
            health.check(backendUrl);
        } catch (IllegalArgumentException invalid) {
            health.cancel();
            connection.set(new ConnectionStatus("Địa chỉ backend sai",
                    "Nhập địa chỉ backend HTTP hoặc HTTPS hợp lệ.", ConnectionState.OFFLINE));
        }
    }

    public String backendUrl() {
        return backendUrl;
    }

    public ReadOnlyObjectProperty<ConnectionStatus> connectionProperty() {
        return connection.getReadOnlyProperty();
    }

    public ReadOnlyBooleanProperty checkingConnectionProperty() {
        return health.runningProperty();
    }

    private void updateHealth(BackendHealthService.Health result) {
        String details = "FastAPI đang chạy · PostgreSQL " + (result.database() ? "đã kết nối" : "lỗi")
                + " · FFmpeg " + (result.ffmpeg() ? "sẵn sàng" : "thiếu")
                + " · ffprobe " + (result.ffprobe() ? "sẵn sàng" : "thiếu");
        connection.set(new ConnectionStatus(result.ready() ? "Backend sẵn sàng" : "Backend thiếu thành phần",
                details, result.ready() ? ConnectionState.READY : ConnectionState.DEGRADED));
    }

    private static boolean isYoutubeAddress(String value) {
        if (value.length() > 2048) {
            return false;
        }
        try {
            URI uri = URI.create(value);
            String scheme = uri.getScheme();
            int port = uri.getPort();
            if ((!"https".equalsIgnoreCase(scheme) && !"http".equalsIgnoreCase(scheme))
                    || uri.getHost() == null || uri.getUserInfo() != null
                    || (port != -1 && port != 80 && port != 443)) {
                return false;
            }
            String host = uri.getHost().toLowerCase(Locale.ROOT);
            if (!YOUTUBE_HOSTS.contains(host)) {
                return false;
            }
            String path = uri.getPath();
            if (host.equals("youtu.be")) {
                return path.startsWith("/") && VIDEO_ID.matcher(path.substring(1)).matches();
            }
            if (path.equals("/watch") && uri.getRawQuery() != null) {
                List<String> ids = Arrays.stream(uri.getRawQuery().split("&"))
                        .filter(parameter -> parameter.startsWith("v="))
                        .map(parameter -> parameter.substring(2))
                        .toList();
                return ids.size() == 1 && VIDEO_ID.matcher(ids.get(0)).matches();
            }
            return path.matches("/(?:shorts|embed)/" + VIDEO_ID.pattern() + "/?");
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static String searchKey(String text) {
        return Normalizer.normalize(text.toLowerCase(Locale.ROOT), Normalizer.Form.NFD)
                .replaceAll("\\p{M}+", "").replace('đ', 'd');
    }
}
