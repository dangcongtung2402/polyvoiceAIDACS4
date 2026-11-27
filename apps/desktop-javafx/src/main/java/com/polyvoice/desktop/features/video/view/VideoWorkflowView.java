package com.polyvoice.desktop.features.video.view;

import com.polyvoice.desktop.features.video.service.VideoApiClient.Draft;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Job;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Output;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Results;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Video;
import com.polyvoice.desktop.features.video.viewmodel.VideoViewModel;
import com.polyvoice.desktop.shared.ui.Lucide;
import javafx.application.Platform;
import javafx.beans.binding.Bindings;
import javafx.geometry.Pos;
import javafx.scene.Node;
import javafx.scene.control.Button;
import javafx.scene.control.CheckBox;
import javafx.scene.control.ComboBox;
import javafx.scene.control.ContentDisplay;
import javafx.scene.control.Label;
import javafx.scene.control.ProgressBar;
import javafx.scene.control.TextField;
import javafx.scene.image.Image;
import javafx.scene.image.ImageView;
import javafx.scene.layout.HBox;
import javafx.scene.layout.Priority;
import javafx.scene.layout.StackPane;
import javafx.scene.layout.VBox;
import javafx.stage.FileChooser;
import javafx.stage.Window;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.stream.Collectors;

public final class VideoWorkflowView extends VBox {
    private enum Mode { CREATE, LIBRARY, RESULT }
    private record Language(String code, String label) {
        @Override public String toString() { return label; }
    }

    private static final List<Language> LANGUAGES = List.of(
            new Language("vi", "Tiếng Việt"), new Language("en", "Tiếng Anh"),
            new Language("ja", "Tiếng Nhật"), new Language("ko", "Tiếng Hàn"),
            new Language("zh-Hans", "Tiếng Trung giản thể"), new Language("zh-Hant", "Tiếng Trung phồn thể"),
            new Language("fr", "Tiếng Pháp"), new Language("de", "Tiếng Đức"),
            new Language("es", "Tiếng Tây Ban Nha"), new Language("pt", "Tiếng Bồ Đào Nha"),
            new Language("it", "Tiếng Ý"), new Language("ru", "Tiếng Nga"),
            new Language("th", "Tiếng Thái"), new Language("id", "Tiếng Indonesia"),
            new Language("ms", "Tiếng Mã Lai"), new Language("fil", "Tiếng Filipino"),
            new Language("ar", "Tiếng Ả Rập"), new Language("hi", "Tiếng Hindi"),
            new Language("nl", "Tiếng Hà Lan"), new Language("tr", "Tiếng Thổ Nhĩ Kỳ"));
    private static final Language AUTO = new Language("auto", "Tự phát hiện");

    private final VideoViewModel viewModel;
    private final Consumer<Output> openResult;
    private final Label signInHint = label("Đăng nhập ở góc trên bên phải để tạo video hoặc xem thư viện.", "page-note");
    private final VBox createForm = new VBox(10);
    private final VBox libraryPanel = new VBox(9);
    private final VBox libraryRows = new VBox(6);
    private final List<Image> thumbnails = new ArrayList<>();
    private final VBox jobPanel = new VBox(8);
    private final HBox playbackChoices = new HBox(8);
    private final VBox outputRows = new VBox(7);
    private final TextField url = field("Dán link YouTube công khai", "youtube-url");
    private final TextField title = field("Tên hiển thị của video", "video-title");
    private final TextField search = field("Tìm trong thư viện của bạn", "video-search");
    private final ComboBox<Language> sourceLanguage = new ComboBox<>();
    private final ComboBox<Language> targetLanguage = new ComboBox<>();
    private final CheckBox rights = new CheckBox("Tôi có quyền sử dụng video này.");
    private final CheckBox subtitles = new CheckBox("Tạo phụ đề");
    private final Label fileLabel = label("", "page-note");
    private final Label metadata = label("", "page-note");
    private final Label jobTitle = label("", "panel-heading");
    private final Label jobStep = label("", "page-description");
    private final Label jobError = label("", "error-copy");
    private final ProgressBar progress = new ProgressBar();
    private final VideoPlayerView player = new VideoPlayerView();
    private final VideoInsightsView insights;
    private final HBox pipelineSteps = new HBox(6);
    private final List<Label> stepLabels = new ArrayList<>();
    private final Label playbackTitle = label("", "page-note");
    private final Button refresh;
    private final Button backToLibrary;
    private final Button retry;
    private final Button refreshResults;
    private File file;
    private Mode mode = Mode.CREATE;
    private long playbackRequest;
    private UUID watchRequest;
    private UUID playbackVideoId;

    public VideoWorkflowView(VideoViewModel viewModel, Consumer<Output> openResult, Runnable openLibrary) {
        super(14);
        this.viewModel = viewModel;
        this.insights = new VideoInsightsView(viewModel, player);
        this.openResult = openResult;
        refresh = button("Làm mới tiến trình", "paper-button", viewModel::refreshJob);
        backToLibrary = button("Về thư viện", "paper-button", openLibrary);
        retry = button("", "primary-button", () -> {
            Job job = viewModel.jobProperty().get();
            viewModel.start(job != null && job.canResume());
        });
        refreshResults = button("Làm mới kết quả", "paper-button", viewModel::loadResults);
        setMaxWidth(760);
        setId("video-workflow");
        buildCreateForm();
        buildLibrary();
        buildJob();
        Label message = label("", "workflow-message");
        message.setId("video-message");
        message.textProperty().bind(viewModel.messageProperty());
        message.visibleProperty().bind(message.textProperty().isNotEmpty());
        message.managedProperty().bind(message.visibleProperty());
        bindVisibility(signInHint, viewModel.nameProperty().isEmpty());
        getChildren().addAll(signInHint, message, createForm, libraryPanel, jobPanel);
        viewModel.nameProperty().addListener((observable, oldName, name) -> {
            updatePanels();
            if (mode == Mode.LIBRARY && !name.isEmpty()) {
                viewModel.loadLibrary(search.getText());
            }
        });
        viewModel.sourceProperty().addListener((observable, previous, source) -> {
            metadata.setText(source == null ? "" : source.title() + duration(source.durationSeconds()));
            if (source != null && title.getText().isBlank()) {
                title.setText(source.title());
            }
        });
        viewModel.jobProperty().addListener((observable, previous, job) -> {
            if (previous != null && (job == null || !previous.id().equals(job.id()))) {
                stopPlayback();
            }
            renderJob(job);
        });
        viewModel.resultsProperty().addListener((observable, previous, results) -> renderResults(results));
        viewModel.libraryProperty().addListener((observable, previous, videos) -> renderLibrary(videos));
        updatePanels();
    }

    public void showCreate(boolean focusUrl) {
        stopPlayback();
        mode = Mode.CREATE;
        updatePanels();
        if (focusUrl) {
            Platform.runLater(url::requestFocus);
        }
    }

    public void showLibrary(String query) {
        stopPlayback();
        mode = Mode.LIBRARY;
        search.setText(query);
        updatePanels();
        if (viewModel.account() != null) {
            viewModel.loadLibrary(query);
        }
    }

    public boolean showingResult() {
        return mode == Mode.RESULT;
    }

    public void showResult(Output output, boolean autoplay) {
        mode = Mode.RESULT;
        updatePanels();
        startPlayback(output, autoplay);
    }

    public void stopPlayback() {
        playbackRequest++;
        watchRequest = null;
        player.release();
        playbackVideoId = null;
        insights.clear();
    }

    public boolean consumeWatchRequest(UUID videoId) {
        if (!videoId.equals(watchRequest)) {
            return false;
        }
        watchRequest = null;
        return true;
    }

    private void startPlayback(Output output, boolean autoplay) {
        UUID id = viewModel.jobProperty().get().id();
        double position = id.equals(playbackVideoId) ? player.position() : 0;
        boolean wasPlaying = player.playing();
        playbackVideoId = id;
        long request = ++playbackRequest;
        playbackTitle.setText((output.original() ? "Bản gốc" : "Bản lồng tiếng") + " · " + languageName(output.language()));
        player.prepare();
        viewModel.openPlayback(output, uri -> {
            if (request == playbackRequest) {
                player.open(uri, autoplay || wasPlaying, position);
                loadPlaybackContext(output);
            }
        }, () -> {
            if (request == playbackRequest) {
                player.showFailure();
            }
        });
    }

    private void loadPlaybackContext(Output output) {
        Job job = viewModel.jobProperty().get();
        if (job == null) return;
        insights.select(job.id());
        var results = viewModel.resultsProperty().get();
        if (results == null) return;
        var subtitle = results.outputs().stream().filter(item -> ".vtt".equals(item.extension())
                && item.original() == output.original() && item.language().equals(output.language())).findFirst();
        player.setWebVtt("");
        long revision = playbackRequest;
        subtitle.ifPresent(item -> Platform.runLater(() -> {
            if (revision != playbackRequest) return;
            var server = viewModel.api();
            viewModel.fetch(() -> server.readMedia(item.path()), text -> {
                if (revision == playbackRequest) player.setWebVtt(text);
            });
        }));
    }

    public void chooseFile(Window owner) {
        FileChooser chooser = new FileChooser();
        chooser.setTitle("Chọn tệp video");
        chooser.getExtensionFilters().add(new FileChooser.ExtensionFilter("MP4, MOV, MKV, AVI", VideoViewModel.FILE_TYPES));
        File selected = chooser.showOpenDialog(owner);
        if (selected == null) {
            return;
        }
        url.clear();
        file = selected;
        fileLabel.setText(selected.getName());
        rights.setSelected(false);
        if (title.getText().isBlank()) {
            title.setText(selected.getName());
        }
        showCreate(false);
    }

    private void buildCreateForm() {
        Button analyze = button("Kiểm tra link", "paper-button", () -> viewModel.analyze(url.getText()));
        analyze.setId("youtube-analyze");
        analyze.disableProperty().bind(viewModel.nameProperty().isEmpty().or(url.textProperty().isEmpty()));
        url.setOnAction(event -> analyze.fire());
        url.textProperty().addListener((observable, previous, current) -> {
            var oldSource = viewModel.sourceProperty().get();
            if (oldSource != null && title.getText().equals(oldSource.title())) {
                title.clear();
            }
            if (file != null && title.getText().equals(file.getName())) {
                title.clear();
            }
            file = null;
            fileLabel.setText("");
            rights.setSelected(false);
            viewModel.clearAnalysis();
        });
        HBox sourceRow = new HBox(8, url, analyze, button("Chọn tệp video", "paper-button", () -> chooseFile(getScene().getWindow())));
        sourceRow.setAlignment(Pos.CENTER_LEFT);
        HBox.setHgrow(url, Priority.ALWAYS);
        sourceLanguage.setId("source-language");
        sourceLanguage.getItems().add(AUTO);
        sourceLanguage.getItems().addAll(LANGUAGES);
        sourceLanguage.setValue(AUTO);
        targetLanguage.setId("target-language");
        targetLanguage.getItems().addAll(LANGUAGES);
        targetLanguage.setValue(LANGUAGES.get(0));
        subtitles.setSelected(true);
        rights.setId("video-rights");
        bindVisibility(rights, url.textProperty().isNotEmpty());
        for (Label detail : List.of(fileLabel, metadata)) {
            bindVisibility(detail, detail.textProperty().isNotEmpty());
        }
        Button submit = button("Bắt đầu dịch", "primary-button", () -> viewModel.submit(
                new Draft(file == null ? null : file.toPath(), url.getText(), title.getText(),
                        sourceLanguage.getValue().code(), targetLanguage.getValue().code(), subtitles.isSelected()),
                rights.isSelected()));
        submit.setId("video-submit");
        submit.disableProperty().bind(viewModel.nameProperty().isEmpty());
        createForm.disableProperty().bind(viewModel.busyProperty());
        createForm.getChildren().addAll(label("Nguồn video", "panel-heading"), sourceRow, fileLabel, metadata,
                labeled("Tên video", title), new HBox(15, labeled("Ngôn ngữ gốc", sourceLanguage),
                        labeled("Dịch sang", targetLanguage)), subtitles, rights, submit);
    }

    private void buildLibrary() {
        Button reload = button("Tải thư viện", "paper-button", () -> viewModel.loadLibrary(search.getText()));
        search.setOnAction(event -> reload.fire());
        HBox row = new HBox(8, search, reload);
        row.setAlignment(Pos.CENTER_LEFT);
        HBox.setHgrow(search, Priority.ALWAYS);
        libraryPanel.getChildren().addAll(row, libraryRows);
        libraryPanel.disableProperty().bind(viewModel.busyProperty());
    }

    private void buildJob() {
        jobPanel.setId("video-job");
        jobPanel.getStyleClass().add("workflow-job");
        progress.setId("job-progress");
        progress.setMaxWidth(Double.MAX_VALUE);
        Button simulate = button("Giả lập lỗi bước 3", "paper-button", viewModel::simulateStepThreeFailure);
        simulate.disableProperty().bind(viewModel.busyProperty());
        HBox controls = new HBox(8, backToLibrary, refresh, retry, refreshResults, simulate);
        for (String name : List.of("1. Tách audio", "2. n8n STT", "3. Dịch & Sub", "4. TTS", "5. Ghép video")) {
            Label step = label(name, "pipeline-step");
            stepLabels.add(step); pipelineSteps.getChildren().add(step);
            HBox.setHgrow(step, Priority.ALWAYS); step.setMaxWidth(Double.MAX_VALUE);
        }
        for (Button control : List.of(refresh, retry, refreshResults)) {
            control.disableProperty().bind(viewModel.busyProperty());
        }
        jobPanel.getChildren().addAll(jobTitle, jobStep, pipelineSteps, progress, jobError, controls, playbackChoices, playbackTitle, player, insights, outputRows);
        show(playbackChoices, false);
        bindVisibility(jobError, jobError.textProperty().isNotEmpty());
        renderJob(null);
    }

    private void renderJob(Job job) {
        show(jobPanel, job != null);
        if (job == null) {
            return;
        }
        jobTitle.setText(job.title());
        jobStep.setText(status(job.status()) + " · " + job.progress() + "%"
                + (job.step().isBlank() ? "" : " · " + job.step()));
        progress.setProgress(Math.max(0, Math.min(100, job.progress())) / 100.0);
        jobError.setText(job.error());
        retry.setText(job.canResume() ? "Retry / Resume"
                : "pending".equals(job.status()) || "uploaded".equals(job.status()) ? "Gửi tác vụ dịch" : "Thử lại");
        show(retry, !showingResult() && !job.running() && !"completed".equals(job.status()));
        show(refreshResults, job.hasResult());
        int active = job.progress() < 15 ? 0 : job.progress() < 40 ? 1 : job.progress() < 58 ? 2 : job.progress() < 90 ? 3 : 4;
        for (int index = 0; index < stepLabels.size(); index++) {
            String color = index < active || "completed".equals(job.status()) ? "#416b32"
                    : index == active && "failed".equals(job.status()) ? "#a1261b" : index == active ? "#8f2619" : "#806347";
            stepLabels.get(index).setStyle("-fx-text-fill: " + color + "; -fx-padding: 8; -fx-background-color: #efdab3; -fx-background-radius: 7;");
        }
    }

    private void renderLibrary(List<Video> videos) {
        thumbnails.forEach(Image::cancel);
        thumbnails.clear();
        libraryRows.getChildren().clear();
        for (Video video : videos) {
            String action = video.completed() ? "Xem video" : "Xem tiến trình";
            Button row = button("", "library-card", () -> {
                viewModel.open(video);
                watchRequest = video.completed() ? video.id() : null;
            });
            row.setAccessibleText(action + " " + video.title());
            row.setContentDisplay(ContentDisplay.GRAPHIC_ONLY);
            row.setMaxWidth(Double.MAX_VALUE);
            String description = video.completed() ? status(video.status()) : status(video.status()) + " · " + video.progress() + "%";
            if (!video.targets().isEmpty()) {
                description += " · " + video.targets().stream().map(VideoWorkflowView::languageName).collect(Collectors.joining(", "));
            }
            VBox text = new VBox(4, label(video.title(), "library-title"), label(description, "page-note"));
            HBox.setHgrow(text, Priority.ALWAYS);
            Label cta = label(action, video.completed() ? "library-watch" : "library-progress");
            cta.setMinWidth(USE_PREF_SIZE);
            HBox card = new HBox(12, thumbnail(video), text, cta);
            card.setAlignment(Pos.CENTER_LEFT);
            card.prefWidthProperty().bind(Bindings.max(300, row.widthProperty().subtract(20)));
            row.setGraphic(card);
            libraryRows.getChildren().add(row);
        }
    }

    private StackPane thumbnail(Video video) {
        StackPane preview = new StackPane(Lucide.icon("clapperboard", 22));
        preview.getStyleClass().add("library-thumbnail");
        if (video.thumbnail() != null) {
            Image image = new Image(video.thumbnail().toASCIIString(), 108, 62, true, true, true);
            thumbnails.add(image);
            ImageView photo = new ImageView(image);
            photo.visibleProperty().bind(image.progressProperty().isEqualTo(1).and(image.errorProperty().not()));
            preview.getChildren().add(photo);
        }
        return preview;
    }

    private void renderResults(Results results) {
        outputRows.getChildren().clear();
        playbackChoices.getChildren().clear();
        show(playbackChoices, false);
        if (results == null) {
            return;
        }
        for (Output output : results.outputs()) {
            boolean subtitle = List.of(".vtt", ".srt").contains(output.extension());
            String kind = subtitle ? "phụ đề " + output.extension() : output.original() ? "video gốc" : "video lồng tiếng";
            Label name = label((output.original() ? "Bản gốc" : "Bản dịch") + " · " + languageName(output.language()),
                    "page-description");
            Button save = button("Lưu " + kind, "paper-button", () -> save(output));
            save.disableProperty().bind(viewModel.busyProperty());
            HBox row = new HBox(10);
            if (!subtitle) {
                Button watch = button("Xem " + kind, "primary-button", () -> {
                    if (showingResult()) {
                        startPlayback(output, true);
                    } else {
                        openResult.accept(output);
                    }
                });
                watch.disableProperty().bind(viewModel.busyProperty());
                playbackChoices.getChildren().add(watch);
            }
            row.getChildren().addAll(save, name);
            row.setAlignment(Pos.CENTER_LEFT);
            outputRows.getChildren().add(row);
        }
        show(playbackChoices, !playbackChoices.getChildren().isEmpty());
    }

    private void save(Output output) {
        FileChooser chooser = new FileChooser();
        chooser.setTitle("Lưu tệp kết quả");
        chooser.getExtensionFilters().add(new FileChooser.ExtensionFilter("Tệp " + output.extension(), "*" + output.extension()));
        Job job = viewModel.jobProperty().get();
        String base = job.title().replaceAll("[^\\p{L}\\p{N} _-]", "_").strip();
        if (base.length() > 80) {
            base = base.substring(0, 80);
        }
        String language = output.original() ? "goc" : output.language().replaceAll("[^a-zA-Z0-9-]", "_");
        chooser.setInitialFileName("PolyVoice-" + base + "-" + language + output.extension());
        File target = chooser.showSaveDialog(getScene().getWindow());
        if (target != null) {
            viewModel.save(output, target.toPath());
        }
    }

    private void updatePanels() {
        show(createForm, mode == Mode.CREATE);
        show(libraryPanel, mode == Mode.LIBRARY && !viewModel.nameProperty().get().isEmpty());
        show(backToLibrary, showingResult());
        show(refresh, !showingResult());
        show(jobStep, !showingResult());
        show(progress, !showingResult());
        show(playbackTitle, showingResult());
        show(player, showingResult());
        show(insights, showingResult());
        renderJob(viewModel.jobProperty().get());
    }

    private static String status(String value) {
        return switch (value) {
            case "pending", "uploaded" -> "Chưa xử lý";
            case "queued" -> "Đang chờ";
            case "processing" -> "Đang dịch";
            case "completed" -> "Hoàn tất";
            case "partially_completed" -> "Hoàn tất một phần";
            case "failed" -> "Xử lý thất bại";
            default -> value;
        };
    }

    private static String languageName(String value) {
        return LANGUAGES.stream().filter(item -> item.code().equals(value)).map(Language::label).findFirst().orElse(value);
    }

    private static String duration(double value) {
        if (value < 0) {
            return "";
        }
        long seconds = (long) value;
        return String.format(Locale.ROOT, " · %d:%02d", seconds / 60, seconds % 60);
    }

    private static void bindVisibility(Node node, javafx.beans.value.ObservableBooleanValue visible) {
        node.visibleProperty().bind(visible);
        node.managedProperty().bind(node.visibleProperty());
    }

    private static void show(Node node, boolean visible) {
        node.setVisible(visible);
        node.setManaged(visible);
    }

    private static TextField field(String prompt, String id) {
        TextField field = new TextField();
        field.setPromptText(prompt);
        field.setAccessibleText(prompt);
        field.setId(id);
        return field;
    }

    private static VBox labeled(String text, Node control) {
        return new VBox(4, label(text, "page-note"), control);
    }

    private static Label label(String text, String style) {
        Label label = new Label(text);
        label.setWrapText(true);
        label.getStyleClass().add(style);
        return label;
    }

    private static Button button(String text, String style, Runnable action) {
        Button button = new Button(text);
        button.getStyleClass().add(style);
        button.setOnAction(event -> action.run());
        return button;
    }
}
