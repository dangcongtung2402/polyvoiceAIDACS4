package com.polyvoice.desktop.features.dashboard.viewmodel;

import com.polyvoice.desktop.core.backend.BackendAddress;
import com.polyvoice.desktop.core.backend.BackendHealthService;
import javafx.beans.property.ReadOnlyBooleanProperty;
import javafx.beans.property.ReadOnlyObjectProperty;
import javafx.beans.property.ReadOnlyObjectWrapper;

import java.net.URI;
import java.util.List;

public final class DashboardViewModel {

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
    private final ReadOnlyObjectWrapper<URI> backendAddress = new ReadOnlyObjectWrapper<>();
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

    public void refreshHealth(String address) {
        backendUrl = address.strip();
        try {
            URI parsed = BackendAddress.parse(backendUrl);
            backendAddress.set(parsed);
            health.check(parsed);
        } catch (IllegalArgumentException invalid) {
            health.cancel();
            backendAddress.set(null);
            connection.set(new ConnectionStatus("Địa chỉ backend sai",
                    "Nhập địa chỉ backend HTTP hoặc HTTPS hợp lệ.", ConnectionState.OFFLINE));
        }
    }

    public String backendUrl() {
        return backendUrl;
    }

    public ReadOnlyObjectProperty<URI> backendAddressProperty() {
        return backendAddress.getReadOnlyProperty();
    }

    public ReadOnlyObjectProperty<ConnectionStatus> connectionProperty() {
        return connection.getReadOnlyProperty();
    }

    public ReadOnlyBooleanProperty checkingConnectionProperty() {
        return health.runningProperty();
    }

    private void updateHealth(BackendHealthService.Health result) {
        String details = "FastAPI đang chạy · Database " + (result.database() ? "đã kết nối" : "lỗi")
                + " · FFmpeg " + (result.ffmpeg() ? "sẵn sàng" : "thiếu")
                + " · ffprobe " + (result.ffprobe() ? "sẵn sàng" : "thiếu");
        connection.set(new ConnectionStatus(result.ready() ? "Backend sẵn sàng" : "Backend thiếu thành phần",
                details, result.ready() ? ConnectionState.READY : ConnectionState.DEGRADED));
    }

}
