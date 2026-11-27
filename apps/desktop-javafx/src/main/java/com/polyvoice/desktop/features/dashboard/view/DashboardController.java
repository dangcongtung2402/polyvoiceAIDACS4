package com.polyvoice.desktop.features.dashboard.view;

import com.polyvoice.desktop.features.dashboard.viewmodel.DashboardViewModel;
import com.polyvoice.desktop.features.dashboard.viewmodel.DashboardViewModel.ConnectionState;
import com.polyvoice.desktop.features.dashboard.viewmodel.DashboardViewModel.Page;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Output;
import com.polyvoice.desktop.features.video.view.VideoWorkflowView;
import com.polyvoice.desktop.features.video.viewmodel.VideoViewModel;
import com.polyvoice.desktop.shared.ui.Lucide;
import com.polyvoice.desktop.features.rooms.WatchRoomView;
import com.polyvoice.desktop.core.backend.SystemStatusBar;
import javafx.beans.binding.Bindings;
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
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

public final class DashboardController {
    private static final PseudoClass SELECTED = PseudoClass.getPseudoClass("selected");
    private static final PseudoClass READY = PseudoClass.getPseudoClass("ready");
    private static final PseudoClass DEGRADED = PseudoClass.getPseudoClass("degraded");
    private static final PseudoClass OFFLINE = PseudoClass.getPseudoClass("offline");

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
    @FXML private HBox componentStates;
    @FXML private Button accountButton;
    @FXML private Label accountName;
    @FXML private Label accountCaption;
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
    @FXML private Label sourceStorageValue;
    @FXML private ScrollPane workspaceScroll;
    @FXML private HBox dashboard;
    @FXML private VBox detailPage;
    @FXML private Label pageTitle;
    @FXML private VBox pageContent;

    private final DashboardViewModel viewModel;
    private final VideoViewModel videoViewModel;
    private final VideoWorkflowView videoWorkflow;
    private final WatchRoomView watchRoom;
    private final Map<Page, Button> navigation = new EnumMap<>(Page.class);
    private final java.util.List<Label> statisticValues = new java.util.ArrayList<>();
    private AccountDialog accountDialog;

    public DashboardController(DashboardViewModel viewModel, VideoViewModel videoViewModel) {
        this.viewModel = viewModel;
        this.videoViewModel = videoViewModel;
        this.videoWorkflow = new VideoWorkflowView(videoViewModel, this::showVideoResult, this::showLibrary);
        this.watchRoom = new WatchRoomView(videoViewModel);
    }

    @FXML
    private void initialize() {
        componentStates.getChildren().add(new SystemStatusBar(viewModel.backendAddressProperty()));
        brandMark.getChildren().add(Lucide.icon("mic", 24));
        searchIcon.getChildren().add(Lucide.icon("search", 17));
        iconButton(notificationsButton, "bell", "Thông báo", 18);
        iconButton(helpButton, "circle-help", "Trợ giúp", 18);
        settingsButton.setGraphic(Lucide.icon(Page.SETTINGS.icon(), 17));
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

        addStat("clapperboard", "—", "Video của bạn");
        addStat("users", "—", "Phòng bạn đang mở");
        addStat("languages", "—", "Ngôn ngữ đã sử dụng");
        addStat("cloud-upload", "—", "Dung lượng video nguồn");
        addFeature("mic", "Tạo video đa ngôn ngữ", "Tải video, chọn các ngôn ngữ và giọng đọc.", Page.CREATE);
        addFeature("languages", "Dịch & lồng tiếng AI", "Dịch lời thoại và tổng hợp giọng đọc tự nhiên.", Page.TRANSLATION);
        addFeature("captions", "Phụ đề thông minh", "Tạo phụ đề theo lời thoại và mốc thời gian.", Page.SUBTITLES);
        addFeature("users", "Watch Together", "Xem video và trò chuyện cùng nhau trong phòng.", Page.ROOMS);

        quickActions.getChildren().addAll(
                quickAction("cloud-upload", "Tải video lên", "MP4, MOV, AVI, MKV…", this::chooseVideo),
                quickAction("mic", "Tạo giọng nói AI", "Chọn giọng và ngôn ngữ", () -> navigate(Page.VOICE)),
                quickAction("link-2", "Nhập URL video", "Tạo video từ liên kết YouTube", this::showUrlForm));
        videoViewModel.nameProperty().addListener((observable, previous, current) -> {
            refreshStatistics();
            if (current.isEmpty() && detailPage.isVisible() && videoWorkflow.showingResult()
                    && pageContent.getChildren().contains(videoWorkflow)) {
                showLibrary();
            }
        });
        viewModel.selectedPageProperty().addListener((observable, previous, current) -> selectNavigation(current));
        var connection = viewModel.connectionProperty();
        healthButton.textProperty().bind(Bindings.createStringBinding(() -> connection.get().title(), connection));
        connection.addListener((observable, previous, current) -> renderConnection(current.state()));
        var signedOut = videoViewModel.nameProperty().isEmpty();
        accountName.textProperty().bind(Bindings.when(signedOut)
                .then("Đăng nhập").otherwise(videoViewModel.nameProperty()));
        accountCaption.textProperty().bind(Bindings.when(signedOut)
                .then("Đăng ký tài khoản").otherwise("Tài khoản"));
        accountButton.accessibleTextProperty().bind(Bindings.when(signedOut)
                .then("Đăng nhập hoặc đăng ký").otherwise(videoViewModel.nameProperty().concat(" · Tài khoản")));
        videoViewModel.resultsProperty().addListener((observable, previous, results) -> {
            var job = videoViewModel.jobProperty().get();
            if (results != null && job != null && "completed".equals(job.status())
                    && detailPage.isVisible() && pageContent.getChildren().contains(videoWorkflow)
                    && !videoWorkflow.showingResult()) {
                showVideoResult(null);
            }
        });
        showDashboard();
    }

    @FXML
    private void showAccount() {
        if (accountDialog == null) {
            accountDialog = new AccountDialog(accountButton.getScene(), videoViewModel);
        }
        accountDialog.show();
    }

    public void attach(Scene scene) {
        scene.getAccelerators().put(new KeyCodeCombination(KeyCode.K, KeyCombination.SHORTCUT_DOWN), () -> {
            searchField.requestFocus();
            searchField.selectAll();
        });
    }

    private void renderConnection(ConnectionState state) {
        healthButton.pseudoClassStateChanged(READY, state == ConnectionState.READY);
        healthButton.pseudoClassStateChanged(DEGRADED, state == ConnectionState.DEGRADED);
        healthButton.pseudoClassStateChanged(OFFLINE, state == ConnectionState.OFFLINE);
    }

    private void addNav(VBox container, Page... pages) {
        for (Page page : pages) {
            Button button = button(page.title(), "nav-button", () -> navigate(page));
            button.setGraphic(Lucide.icon(page.icon(), 17));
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
            case TRANSLATION -> showCreateVideo();
            case VOICE -> showTool(page, "Backend tự chọn giọng cho ngôn ngữ đích khi dịch video.");
            case SUBTITLES -> showCreateVideo();
            case PROCESSING -> showLibrary();
        }
    }

    @FXML
    private void showDashboard() {
        refreshStatistics();
        stopPlayback();
        viewModel.selectPage(Page.DASHBOARD);
        detailPage.setVisible(false);
        detailPage.setManaged(false);
        dashboard.setManaged(true);
        dashboard.setVisible(true);
        workspaceScroll.setVvalue(0);
    }

    private void showPage(Page selected, String title, Node... content) {
        if (content.length != 1 || content[0] != videoWorkflow) {
            stopPlayback();
        }
        viewModel.selectPage(selected);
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
        videoWorkflow.showCreate(false);
        showPage(Page.CREATE, Page.CREATE.title(), videoWorkflow);
    }

    private void chooseVideo() {
        showCreateVideo();
        videoWorkflow.chooseFile(searchField.getScene().getWindow());
    }

    private void showUrlForm() {
        showCreateVideo();
        videoWorkflow.showCreate(true);
    }

    @FXML private void search() { showLibrary(searchField.getText().strip()); }
    @FXML private void showLibrary() { showLibrary(""); }

    private void showLibrary(String query) {
        videoWorkflow.showLibrary(query);
        showPage(Page.LIBRARY, Page.LIBRARY.title(), videoWorkflow);
    }

    private void showVideoResult(Output requested) {
        var job = videoViewModel.jobProperty().get();
        var results = videoViewModel.resultsProperty().get();
        if (job == null || results == null) {
            return;
        }
        var videos = results.outputs().stream().filter(output -> !List.of(".vtt", ".srt").contains(output.extension())).toList();
        if (videos.isEmpty()) {
            return;
        }
        Output selected = requested == null
                ? videos.stream().filter(output -> !output.original()).findFirst().orElse(videos.get(0))
                : requested;
        boolean autoplay = requested != null || videoWorkflow.consumeWatchRequest(job.id());
        showPage(Page.LIBRARY, "Kết quả video", videoWorkflow);
        videoWorkflow.showResult(selected, autoplay);
    }

    public void stopPlayback() {
        videoWorkflow.stopPlayback();
        watchRoom.close();
    }

    @FXML
    private void showRooms() {
        showPage(Page.ROOMS, "Phòng Xem Chung", watchRoom);
    }

    private void showTool(Page page, String description) {
        showPage(page, page.title(), label(description, "page-description"),
                button("Tạo video", "primary-button", this::showCreateVideo));
    }

    @FXML
    private void showSettings() {
        TextField url = new TextField(viewModel.backendUrl());
        url.setPromptText("http://127.0.0.1:8000");
        url.setAccessibleText("Địa chỉ backend Python");
        url.setMaxWidth(520);
        Button check = button("Kiểm tra kết nối", "primary-button", () -> viewModel.refreshHealth(url.getText()));
        check.disableProperty().bind(viewModel.checkingConnectionProperty());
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
        showPage(null, "Trợ giúp", label("Nhấn Ctrl + K để tìm nhanh trong thư viện video của bạn.", "page-description"),
                label("PolyVoice AI · Đặng Công Tùng – 24IT300 & Nguyễn Phú Anh – 24IT006 · Trường CNTT&TT Việt – Hàn (VKU).", "page-description"),
                button("Kiểm tra kết nối Python", "paper-button", this::showSettings));
    }

    @FXML
    private void showUpgrade() {
        showPage(null, "Nâng cấp PolyVoice AI",
                label("Các quyền lợi gói nâng cấp trên Dashboard là nội dung minh họa.", "page-description"));
    }

    private Label healthDetailsLabel() {
        Label details = label("", "page-note");
        var connection = viewModel.connectionProperty();
        details.textProperty().bind(Bindings.createStringBinding(() -> connection.get().details(), connection));
        return details;
    }

    private void addStat(String icon, String value, String caption) {
        Label number = label(value, "stat-value");
        statisticValues.add(number);
        VBox copy = new VBox(2, number, label(caption, "stat-caption"));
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

    private void refreshStatistics() {
        if (videoViewModel.account() == null) {
            statisticValues.forEach(value -> value.setText("—"));
            sourceStorageValue.setText("Đăng nhập để xem dữ liệu của bạn");
            recentVideos.getChildren().setAll(label("Chưa đăng nhập", "page-note"));
            return;
        }
        var server = videoViewModel.api(); var account = videoViewModel.account();
        videoViewModel.fetch(() -> server.get(account, "/users/me/statistics"), data -> {
            statisticValues.get(0).setText(data.path("video_count").asText("0"));
            statisticValues.get(1).setText(data.path("active_rooms").asText("0"));
            statisticValues.get(2).setText(data.path("language_count").asText("0"));
            String storage = String.format(java.util.Locale.ROOT, "%.1f MB", data.path("source_bytes").asDouble() / 1048576);
            statisticValues.get(3).setText(storage); sourceStorageValue.setText("Video nguồn đã tải: " + storage);
            recentVideos.getChildren().clear();
            for (var item : data.path("recent_videos")) {
                String title = item.path("title").asText();
                Button row = button(title, "video-row", () -> showLibrary(title));
                row.setWrapText(true); row.setMaxWidth(Double.MAX_VALUE);
                recentVideos.getChildren().add(row);
            }
            if (recentVideos.getChildren().isEmpty()) recentVideos.getChildren().add(label("Chưa có video", "page-note"));
        });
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
