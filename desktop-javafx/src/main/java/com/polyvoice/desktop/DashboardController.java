package com.polyvoice.desktop;

import javafx.beans.binding.Bindings;
import javafx.beans.property.SimpleStringProperty;
import javafx.beans.property.StringProperty;
import javafx.css.PseudoClass;
import javafx.fxml.FXML;
import javafx.geometry.Pos;
import javafx.scene.Node;
import javafx.scene.Scene;
import javafx.scene.control.Button;
import javafx.scene.control.ContentDisplay;
import javafx.scene.control.Label;
import javafx.scene.control.ScrollPane;
import javafx.scene.control.TextField;
import javafx.scene.control.Tooltip;
import javafx.scene.input.KeyCode;
import javafx.scene.input.KeyCodeCombination;
import javafx.scene.input.KeyCombination;
import javafx.scene.layout.HBox;
import javafx.scene.layout.Priority;
import javafx.scene.layout.Region;
import javafx.scene.layout.StackPane;
import javafx.scene.layout.VBox;
import javafx.stage.FileChooser;

import java.io.File;
import java.net.URI;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class DashboardController {
    private static final PseudoClass SELECTED = PseudoClass.getPseudoClass("selected");
    private static final PseudoClass READY = PseudoClass.getPseudoClass("ready");
    private static final PseudoClass DEGRADED = PseudoClass.getPseudoClass("degraded");
    private static final PseudoClass OFFLINE = PseudoClass.getPseudoClass("offline");
    private static final Set<String> YOUTUBE_HOSTS = Set.of("youtube.com", "www.youtube.com",
            "m.youtube.com", "music.youtube.com", "youtu.be");
    private static final Pattern VIDEO_ID = Pattern.compile("[A-Za-z0-9_-]{6,64}");
    private static final List<DemoVideo> VIDEOS = List.of(
            new DemoVideo("Khám phá Phố cổ Hội An", "VI → EN", "04:28", "2 giờ trước", "hoi-an"),
            new DemoVideo("Giới thiệu du lịch Việt Nam", "VI → JP", "07:15", "Hôm qua", "travel"),
            new DemoVideo("Công nghệ AI trong giáo dục", "VI → EN", "03:40", "2 ngày trước", "education"));

    @FXML private StackPane brandMark;
    @FXML private StackPane searchIcon;
    @FXML private TextField searchField;
    @FXML private Button notificationsButton;
    @FXML private Button helpButton;
    @FXML private Button upgradeButton;
    @FXML private Button settingsButton;
    @FXML private Button newVideoButton;
    @FXML private Button watchRoomButton;
    @FXML private Button healthButton;
    @FXML private VBox mainNav;
    @FXML private VBox toolsNav;
    @FXML private HBox promoHeading;
    @FXML private VBox promoFeatures;
    @FXML private HBox statistics;
    @FXML private HBox featuresHeading;
    @FXML private HBox features;
    @FXML private HBox quickHeading;
    @FXML private HBox recentHeading;
    @FXML private HBox storageHeading;
    @FXML private VBox quickActions;
    @FXML private VBox recentVideos;
    @FXML private ScrollPane workspaceScroll;
    @FXML private HBox dashboard;
    @FXML private VBox detailPage;
    @FXML private Label pageTitle;
    @FXML private VBox pageContent;

    private final BackendHealthService health = new BackendHealthService();
    private final StringProperty healthDetails = new SimpleStringProperty();
    private final Map<Page, Button> navigation = new EnumMap<>(Page.class);
    private final StringProperty videoSelection = new SimpleStringProperty("Chưa chọn tệp video.");
    private final StringProperty urlSelection = new SimpleStringProperty("Chưa lưu liên kết.");
    private String backendUrl;

    private enum Page {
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
    }

    private record DemoVideo(String title, String languages, String duration, String age, String style) { }

    @FXML
    private void initialize() {
        brandMark.getChildren().add(Lucide.icon("mic", 24));
        searchIcon.getChildren().add(Lucide.icon("search", 17));
        iconButton(notificationsButton, "bell", "Thông báo", 18);
        iconButton(helpButton, "circle-help", "Trợ giúp", 18);
        settingsButton.setGraphic(Lucide.icon(Page.SETTINGS.icon, 17));
        newVideoButton.setGraphic(Lucide.icon("play", 15));
        watchRoomButton.setGraphic(Lucide.icon("users", 17));
        upgradeButton.setGraphic(Lucide.icon("arrow-right", 14));
        upgradeButton.setContentDisplay(ContentDisplay.RIGHT);

        addNav(mainNav, Page.DASHBOARD, Page.CREATE, Page.LIBRARY, Page.ROOMS);
        addNav(toolsNav, Page.TRANSLATION, Page.VOICE, Page.SUBTITLES, Page.PROCESSING);
        navigation.put(Page.SETTINGS, settingsButton);
        insertIcon(promoHeading, "crown", 17);
        for (String benefit : List.of("Tạo video không giới hạn", "Ưu tiên xử lý", "Thêm nhiều giọng AI")) {
            Label line = label(benefit, "promo-feature");
            line.setGraphic(Lucide.icon("check", 12));
            promoFeatures.getChildren().add(line);
        }
        insertIcon(featuresHeading, "sparkles", 18);
        insertIcon(quickHeading, "zap", 18);
        insertIcon(recentHeading, "clock", 17);
        insertIcon(storageHeading, "database", 16);

        addStat("clapperboard", "12", "Video đã tạo");
        addStat("users", "3", "Phòng đang hoạt động");
        addStat("languages", "5", "Ngôn ngữ đã sử dụng");
        addStat("cloud-upload", "2.4 GB", "Dung lượng đã dùng");
        addFeature("mic", "Tạo video đa ngôn ngữ", "Tải video, chọn các ngôn ngữ và giọng đọc.", Page.CREATE);
        addFeature("languages", "Dịch & lồng tiếng AI", "Dịch lời thoại và tổng hợp giọng đọc tự nhiên.", Page.TRANSLATION);
        addFeature("captions", "Phụ đề thông minh", "Tạo phụ đề theo lời thoại và mốc thời gian.", Page.SUBTITLES);
        addFeature("users", "Watch Together", "Xem video và trò chuyện cùng nhau trong phòng.", Page.ROOMS);

        quickActions.getChildren().addAll(
                quickAction("cloud-upload", "Tải video lên", "MP4, MOV, AVI, MKV…", this::chooseVideo),
                quickAction("mic", "Tạo giọng nói AI", "Chọn giọng và ngôn ngữ", () -> navigate(Page.VOICE)),
                quickAction("link-2", "Nhập URL video", "Tạo video từ liên kết YouTube", this::showUrlForm));
        VIDEOS.forEach(video -> recentVideos.getChildren().add(videoRow(video)));
        showDashboard();
    }

    void attach(Scene scene, String address) {
        scene.getAccelerators().put(new KeyCodeCombination(KeyCode.K, KeyCombination.SHORTCUT_DOWN), () -> {
            searchField.requestFocus();
            searchField.selectAll();
        });
        health.setOnRunning(event -> showHealth("Đang kiểm tra backend…", "Đang kiểm tra kết nối với Python.", null));
        health.setOnSucceeded(event -> {
            BackendHealthService.Health result = health.getValue();
            String details = "FastAPI đang chạy · PostgreSQL " + (result.database() ? "đã kết nối" : "lỗi")
                    + " · FFmpeg " + (result.ffmpeg() ? "sẵn sàng" : "thiếu")
                    + " · ffprobe " + (result.ffprobe() ? "sẵn sàng" : "thiếu");
            showHealth(result.ready() ? "Backend sẵn sàng" : "Backend thiếu thành phần",
                    details, result.ready() ? READY : DEGRADED);
        });
        health.setOnFailed(event -> showHealth("Mất kết nối backend",
                "Kiểm tra địa chỉ và trạng thái của dịch vụ Python, sau đó thử lại.", OFFLINE));
        refreshHealth(address);
    }

    private void refreshHealth(String address) {
        backendUrl = address.strip();
        try {
            health.check(backendUrl);
        } catch (IllegalArgumentException invalid) {
            health.cancel();
            showHealth("Địa chỉ backend sai", "Nhập địa chỉ backend HTTP hoặc HTTPS hợp lệ.", OFFLINE);
        }
    }

    private void showHealth(String title, String details, PseudoClass state) {
        healthButton.setText(title);
        healthButton.pseudoClassStateChanged(READY, state == READY);
        healthButton.pseudoClassStateChanged(DEGRADED, state == DEGRADED);
        healthButton.pseudoClassStateChanged(OFFLINE, state == OFFLINE);
        healthDetails.set(details);
    }

    private void addNav(VBox container, Page... pages) {
        for (Page page : pages) {
            Button button = button(page.title, "nav-button", () -> navigate(page));
            button.setGraphic(Lucide.icon(page.icon, 17));
            button.setMaxWidth(Double.MAX_VALUE);
            navigation.put(page, button);
            container.getChildren().add(button);
        }
    }

    private void navigate(Page page) {
        switch (page) {
            case DASHBOARD -> showDashboard();
            case CREATE -> showCreateVideo();
            case LIBRARY -> showLibrary();
            case ROOMS -> showRooms();
            case SETTINGS -> showSettings();
            case TRANSLATION -> showTool(page, "Chọn ngôn ngữ và giọng đọc trong quy trình tạo video.");
            case VOICE -> showTool(page, "Danh mục giọng và nghe thử sẽ có khi tích hợp API giọng nói.");
            case SUBTITLES -> showTool(page, "Phụ đề sẽ xuất hiện cùng kết quả sau khi tích hợp pipeline xử lý.");
            case PROCESSING -> showTool(page, "Bản này đã kết nối kiểm tra sức khỏe backend. Theo dõi tác vụ sẽ được tích hợp ở bước tiếp theo.");
        }
    }

    @FXML
    private void showDashboard() {
        selectNavigation(Page.DASHBOARD);
        detailPage.setVisible(false);
        detailPage.setManaged(false);
        dashboard.setManaged(true);
        dashboard.setVisible(true);
        workspaceScroll.setVvalue(0);
    }

    private void showPage(Page selected, String title, Node... content) {
        selectNavigation(selected);
        pageTitle.setText(title);
        pageContent.getChildren().setAll(content);
        dashboard.setVisible(false);
        dashboard.setManaged(false);
        detailPage.setManaged(true);
        detailPage.setVisible(true);
        workspaceScroll.setVvalue(0);
    }

    private void selectNavigation(Page selected) {
        navigation.forEach((page, button) -> button.pseudoClassStateChanged(SELECTED, page == selected));
    }

    @FXML
    private void showCreateVideo() {
        Label file = label("", "page-description");
        file.textProperty().bind(videoSelection);
        Label url = label("", "page-description");
        url.textProperty().bind(urlSelection);
        HBox actions = new HBox(10,
                button("Chọn tệp video", "primary-button", this::chooseVideo),
                button("Nhập URL video", "paper-button", this::showUrlForm));
        showPage(Page.CREATE, Page.CREATE.title, actions, file, url,
                label("Tải lên và gửi tác vụ vào pipeline sẽ được tích hợp ở bước tiếp theo.", "page-note"));
    }

    private void chooseVideo() {
        FileChooser chooser = new FileChooser();
        chooser.setTitle("Chọn tệp video");
        chooser.getExtensionFilters().add(new FileChooser.ExtensionFilter("Tệp video", "*.mp4", "*.mov", "*.mkv", "*.avi", "*.webm"));
        File file = chooser.showOpenDialog(searchField.getScene().getWindow());
        if (file != null) {
            videoSelection.set("%s  ·  %.1f MB".formatted(file.getName(), file.length() / 1_000_000.0));
            urlSelection.set("Chưa lưu liên kết.");
            showCreateVideo();
        }
    }

    private void showUrlForm() {
        TextField input = new TextField();
        input.setPromptText("https://www.youtube.com/watch?v=…");
        input.setAccessibleText("URL video YouTube");
        input.setMaxWidth(520);
        Label validation = label("", "page-note");
        Button accept = button("Dùng liên kết", "primary-button", () -> {
            String value = input.getText().strip();
            if (!isYoutubeAddress(value)) {
                validation.setText("Nhập liên kết video YouTube hợp lệ.");
                return;
            }
            urlSelection.set(value);
            videoSelection.set("Chưa chọn tệp video.");
            showCreateVideo();
        });
        input.setOnAction(event -> accept.fire());
        showPage(Page.CREATE, "Nhập URL video", label("Liên kết video YouTube", "page-description"),
                input, accept, validation);
        input.requestFocus();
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

    @FXML private void search() { showLibrary(searchField.getText().strip()); }
    @FXML private void showLibrary() { showLibrary(""); }

    private void showLibrary(String query) {
        VBox results = new VBox(7);
        results.setMaxWidth(510);
        String keyword = searchKey(query);
        VIDEOS.stream().filter(video -> searchKey(video.title()).contains(keyword))
                .map(this::videoRow).forEach(results.getChildren()::add);
        if (results.getChildren().isEmpty()) {
            results.getChildren().add(label("Không tìm thấy video mẫu phù hợp.", "page-description"));
        }
        showPage(Page.LIBRARY, Page.LIBRARY.title, label("Video minh họa", "page-note"), results);
    }

    private static String searchKey(String text) {
        return Normalizer.normalize(text.toLowerCase(Locale.ROOT), Normalizer.Form.NFD)
                .replaceAll("\\p{M}+", "").replace('đ', 'd');
    }

    @FXML
    private void showRooms() {
        showPage(Page.ROOMS, "Watch Room", label("Tạo phòng, mời bạn bằng mã phòng và xem video cùng nhau.", "page-description"),
                label("Kết nối phòng và đồng bộ phát sẽ được tích hợp ở bước tiếp theo.", "page-note"));
    }

    private void showTool(Page page, String description) {
        showPage(page, page.title, label(description, "page-description"),
                button("Tạo video", "primary-button", this::showCreateVideo));
    }

    @FXML
    private void showSettings() {
        TextField url = new TextField(backendUrl);
        url.setPromptText("http://127.0.0.1:8000");
        url.setAccessibleText("Địa chỉ backend Python");
        url.setMaxWidth(520);
        Button check = button("Kiểm tra kết nối", "primary-button", () -> refreshHealth(url.getText()));
        check.disableProperty().bind(health.runningProperty());
        url.setOnAction(event -> check.fire());
        showPage(Page.SETTINGS, "Cài đặt kết nối",
                label("Địa chỉ backend Python", "page-description"), url, check, healthDetailsLabel());
    }

    @FXML
    private void showNotifications() {
        showPage(null, "Thông báo", healthDetailsLabel(),
                button("Mở cài đặt kết nối", "paper-button", this::showSettings));
    }

    @FXML
    private void showHelp() {
        showPage(null, "Trợ giúp", label("Nhấn Ctrl + K để tìm nhanh trong thư viện mẫu.", "page-description"),
                button("Kiểm tra kết nối Python", "paper-button", this::showSettings));
    }

    @FXML
    private void showUpgrade() {
        showPage(null, "Nâng cấp PolyVoice AI",
                label("Các quyền lợi gói nâng cấp trên Dashboard là nội dung minh họa.", "page-description"));
    }

    private Label healthDetailsLabel() {
        Label details = label("", "page-note");
        details.textProperty().bind(healthDetails);
        return details;
    }

    private void addStat(String icon, String value, String caption) {
        VBox copy = new VBox(2, label(value, "stat-value"), label(caption, "stat-caption"));
        HBox stat = new HBox(9, Lucide.icon(icon, 20), copy);
        stat.setAlignment(Pos.CENTER_LEFT);
        stat.getStyleClass().addAll("parchment", "stat");
        equallySized(stat, statistics);
    }

    private void addFeature(String icon, String title, String description, Page target) {
        Label arrow = label("", "feature-arrow");
        arrow.setGraphic(Lucide.icon("arrow-right", 13));
        HBox arrowRow = new HBox(arrow);
        arrowRow.setAlignment(Pos.CENTER_RIGHT);
        Region spacer = new Region();
        VBox.setVgrow(spacer, Priority.ALWAYS);
        VBox content = new VBox(6, Lucide.icon(icon, 25), label(title, "feature-name"),
                label(description, "feature-copy"), spacer, arrowRow);
        content.getStyleClass().add("feature-content");
        Button card = graphicButton(content, "feature-card", title, () -> navigate(target));
        card.getStyleClass().add("parchment");
        equallySized(card, features);
    }

    private static void equallySized(Region child, HBox container) {
        child.setMinWidth(0);
        child.setPrefWidth(0);
        child.setMaxWidth(Double.MAX_VALUE);
        HBox.setHgrow(child, Priority.ALWAYS);
        container.getChildren().add(child);
    }

    private Button quickAction(String icon, String title, String subtitle, Runnable action) {
        StackPane stamp = new StackPane(Lucide.icon(icon, 18));
        stamp.getStyleClass().add("quick-stamp");
        Label caption = label(subtitle, "action-caption");
        caption.setWrapText(false);
        VBox copy = new VBox(2, label(title, "action-title"), caption);
        copy.setAlignment(Pos.CENTER_LEFT);
        HBox.setHgrow(copy, Priority.ALWAYS);
        HBox item = new HBox(9, stamp, copy, Lucide.icon("chevron-right", 14));
        item.setAlignment(Pos.CENTER_LEFT);
        return graphicButton(item, "quick-action", title, action);
    }

    private Button videoRow(DemoVideo video) {
        Label duration = label(video.duration(), "video-duration");
        StackPane thumbnail = new StackPane(duration);
        thumbnail.getStyleClass().addAll("video-thumbnail", video.style());
        StackPane.setAlignment(duration, Pos.BOTTOM_RIGHT);
        Label title = label(video.title(), "video-title");
        title.setWrapText(false);
        VBox copy = new VBox(2, title, label(video.languages() + "  ·  " + video.age(), "action-caption"));
        copy.setAlignment(Pos.CENTER_LEFT);
        HBox.setHgrow(copy, Priority.ALWAYS);
        HBox row = new HBox(9, thumbnail, copy);
        row.setAlignment(Pos.CENTER_LEFT);
        Button button = graphicButton(row, "video-row", video.title(), () -> showPage(Page.LIBRARY, video.title(),
                label(video.languages() + "  ·  " + video.duration(), "page-description"),
                label("Đây là video minh họa trong thư viện mẫu.", "page-note")));
        button.setTooltip(new Tooltip(video.title()));
        return button;
    }

    private static void insertIcon(HBox row, String icon, int size) {
        row.getChildren().add(0, Lucide.icon(icon, size));
    }

    private static Label label(String text, String style) {
        Label label = new Label(text);
        label.getStyleClass().add(style);
        label.setWrapText(true);
        return label;
    }

    private static Button button(String text, String style, Runnable action) {
        Button button = new Button(text);
        button.getStyleClass().add(style);
        button.setOnAction(event -> action.run());
        return button;
    }

    private static Button graphicButton(Region graphic, String style, String accessibleText, Runnable action) {
        Button button = button("", style, action);
        button.setGraphic(graphic);
        button.setContentDisplay(ContentDisplay.GRAPHIC_ONLY);
        button.setAccessibleText(accessibleText);
        button.setMaxWidth(Double.MAX_VALUE);
        graphic.prefWidthProperty().bind(Bindings.max(90, button.widthProperty().subtract(20)));
        return button;
    }

    private static void iconButton(Button button, String icon, String text, int size) {
        button.setGraphic(Lucide.icon(icon, size));
        button.setAccessibleText(text);
        button.setTooltip(new Tooltip(text));
    }
}
