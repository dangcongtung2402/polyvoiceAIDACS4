package com.polyvoice.desktop.features.video.view;

import javafx.application.ConditionalFeature;
import javafx.application.Platform;
import javafx.geometry.Pos;
import javafx.scene.control.Button;
import javafx.scene.control.Label;
import javafx.scene.control.Slider;
import javafx.scene.layout.HBox;
import javafx.scene.layout.Priority;
import javafx.scene.layout.Region;
import javafx.scene.layout.StackPane;
import javafx.scene.layout.VBox;
import javafx.scene.media.Media;
import javafx.scene.media.MediaException;
import javafx.scene.media.MediaPlayer;
import javafx.scene.media.MediaView;
import javafx.util.Duration;

import java.net.URI;
import java.util.Locale;
import java.util.List;
import java.util.ArrayList;
import java.util.function.BiConsumer;
import javafx.scene.control.CheckBox;

public final class VideoPlayerView extends VBox {
    private final MediaView video = new MediaView();
    private final Label status = new Label("Đang mở video…");
    private final Label time = new Label("0:00 / --:--");
    private final Button play = new Button("Phát");
    private final Slider seek = new Slider(0, 1, 0);
    private final Slider volume = new Slider(0, 1, 0.8);
    private MediaPlayer player;
    private final Label caption = new Label();
    private final CheckBox captionsEnabled = new CheckBox("Phụ đề WebVTT");
    private List<Cue> cues = List.of();
    private double pendingPosition;
    private boolean pendingPlaying;
    private BiConsumer<String, Double> control = (action, position) -> { };
    private record Cue(double start, double end, String text) { }

    public VideoPlayerView() {
        super(9);
        getStyleClass().add("video-player");
        getStylesheets().add(VideoPlayerView.class.getResource("video-player.css").toExternalForm());
        StackPane screen = new StackPane(video, status, caption);
        StackPane.setAlignment(caption, Pos.BOTTOM_CENTER);
        StackPane.setMargin(caption, new javafx.geometry.Insets(0, 15, 22, 15));
        caption.setWrapText(true);
        caption.setMaxWidth(650);
        caption.setMouseTransparent(true);
        caption.setStyle("-fx-background-color: #000000bb; -fx-text-fill: white; -fx-padding: 6 12; -fx-font-size: 17;");
        caption.visibleProperty().bind(caption.textProperty().isNotEmpty().and(captionsEnabled.selectedProperty()));
        captionsEnabled.setSelected(true);
        screen.getStyleClass().add("player-screen");
        screen.setMinSize(0, 200);
        screen.prefHeightProperty().bind(widthProperty().subtract(24).multiply(9.0 / 16.0));
        status.getStyleClass().add("player-status");
        status.setMaxWidth(380);
        status.setWrapText(true);
        status.visibleProperty().bind(status.textProperty().isNotEmpty());
        video.setId("playback-video");
        video.setPreserveRatio(true);
        video.fitWidthProperty().bind(screen.widthProperty());
        video.fitHeightProperty().bind(screen.heightProperty());

        play.setDisable(true);
        play.setOnAction(event -> {
            if (player != null && player.getStatus() == MediaPlayer.Status.PLAYING) {
                player.pause();
                control.accept("PAUSE", position());
            } else if (player != null) {
                player.play();
                control.accept("PLAY", position());
            }
        });
        seek.setAccessibleText("Vị trí phát");
        seek.setDisable(true);
        seek.setOnMouseReleased(event -> seekToValue());
        seek.setOnKeyReleased(event -> {
            switch (event.getCode()) {
                case LEFT, RIGHT, UP, DOWN, HOME, END -> seekToValue();
                default -> { }
            }
        });
        volume.setAccessibleText("Âm lượng");
        volume.setPrefWidth(106);
        Region spare = new Region();
        HBox.setHgrow(spare, Priority.ALWAYS);
        HBox controls = new HBox(12, play, time, spare, captionsEnabled, new Label("Âm lượng"), volume);
        controls.setAlignment(Pos.CENTER_LEFT);
        getChildren().addAll(screen, seek, controls);
    }

    void prepare() {
        release();
        time.setText("0:00 / --:--");
        seek.setValue(0);
        status.setText("Đang mở video…");
    }

    public void open(URI source, boolean autoplay) {
        open(source, autoplay, 0);
    }

    public void open(URI source, boolean autoplay, double position) {
        prepare();
        pendingPosition = position;
        pendingPlaying = autoplay;
        if (!Platform.isSupported(ConditionalFeature.MEDIA)) {
            showFailure();
            return;
        }
        try {
            Media media = new Media(source.toASCIIString());
            player = new MediaPlayer(media);
            MediaPlayer active = player;
            media.setOnError(() -> {
                if (player == active) {
                    showFailure();
                }
            });
            video.setMediaPlayer(player);
            player.volumeProperty().bind(volume.valueProperty());
            player.setOnReady(() -> {
                if (player != active) {
                    return;
                }
                double duration = player.getTotalDuration().toSeconds();
                if (Double.isFinite(duration) && duration > 0) {
                    seek.setMax(duration);
                    seek.setDisable(false);
                }
                updateTime(player.getCurrentTime());
                play.setDisable(false);
                status.setText("");
                player.seek(Duration.seconds(pendingPosition));
                if (pendingPlaying) {
                    player.play();
                }
            });
            player.setOnError(() -> {
                if (player == active) {
                    showFailure();
                }
            });
            player.setOnStalled(() -> {
                if (player == active) {
                    status.setText("Đang tải thêm video…");
                }
            });
            player.statusProperty().addListener((observable, previous, next) -> {
                if (player != active) {
                    return;
                }
                if (next == MediaPlayer.Status.PLAYING) {
                    status.setText("");
                }
                play.setText(next == MediaPlayer.Status.PLAYING ? "Tạm dừng" : "Phát");
            });
            player.setOnEndOfMedia(() -> {
                if (player == active) {
                    active.stop();
                    control.accept("PAUSE", 0.0);
                }
            });
            player.currentTimeProperty().addListener((observable, previous, current) -> {
                if (player == active) {
                    updateTime(current);
                }
            });
        } catch (MediaException | IllegalArgumentException unsupported) {
            showFailure();
        }
    }

    private void updateTime(Duration current) {
        if (player == null) {
            return;
        }
        time.setText(timestamp(current) + " / " + timestamp(player.getTotalDuration()));
        double seconds = current.toSeconds();
        caption.setText(cues.stream().filter(cue -> seconds >= cue.start() && seconds < cue.end())
                .map(Cue::text).findFirst().orElse(""));
        if (!seek.isValueChanging() && !seek.isPressed() && !seek.isDisabled()) {
            seek.setValue(current.toSeconds());
        }
    }

    private void seekToValue() {
        if (player != null && !seek.isDisabled()) {
            seekTo(seek.getValue());
        }
    }

    void showFailure() {
        release();
        status.setText("Không phát được video này. Thử mở lại hoặc dùng nút Lưu video.");
    }

    public void release() {
        MediaPlayer active = player;
        player = null;
        if (active != null) {
            active.volumeProperty().unbind();
            video.setMediaPlayer(null);
            active.dispose();
        }
        play.setDisable(true);
        seek.setDisable(true);
        caption.setText("");
    }

    public double position() { return player == null ? pendingPosition : player.getCurrentTime().toSeconds(); }
    public boolean playing() { return player != null && player.getStatus() == MediaPlayer.Status.PLAYING; }
    public void onControl(BiConsumer<String, Double> listener) { control = listener; }
    public void seekTo(double seconds) {
        if (!Double.isFinite(seconds)) return;
        pendingPosition = Math.max(0, seconds);
        if (player != null) player.seek(Duration.seconds(pendingPosition));
        control.accept("SEEK", pendingPosition);
    }
    public void applyRemote(double seconds, boolean playing) {
        pendingPosition = Math.max(0, seconds);
        pendingPlaying = playing;
        if (player == null || player.getStatus() == MediaPlayer.Status.UNKNOWN) return;
        if (Math.abs(position() - pendingPosition) > 0.35) player.seek(Duration.seconds(pendingPosition));
        if (playing) player.play(); else player.pause();
    }
    public void setWebVtt(String text) {
        List<Cue> parsed = new ArrayList<>();
        if (text != null && !text.isBlank()) {
            for (String block : text.replace("\r", "").split("\n\\s*\n")) {
                String[] lines = block.split("\n");
                for (int index = 0; index < lines.length; index++) {
                    if (!lines[index].contains(" --> ")) continue;
                    String[] timing = lines[index].split(" --> ", 2);
                    try {
                        double start = cueTime(timing[0]);
                        double end = cueTime(timing[1].split("\\s+")[0]);
                        String value = String.join("\n", java.util.Arrays.copyOfRange(lines, index + 1, lines.length))
                                .replaceAll("<[^>]+>", "").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">");
                        if (end > start) parsed.add(new Cue(start, end, value));
                    } catch (NumberFormatException ignored) { /* Ignore malformed cues, keep valid ones. */ }
                    break;
                }
            }
        }
        cues = List.copyOf(parsed);
        caption.setText("");
    }
    private static double cueTime(String value) {
        double seconds = 0;
        for (String part : value.strip().split(":")) seconds = seconds * 60 + Double.parseDouble(part.replace(',', '.'));
        return seconds;
    }

    private static String timestamp(Duration value) {
        if (value == null || !Double.isFinite(value.toSeconds())) {
            return "--:--";
        }
        long seconds = Math.max(0, (long) value.toSeconds());
        return String.format(Locale.ROOT, "%d:%02d", seconds / 60, seconds % 60);
    }
}
