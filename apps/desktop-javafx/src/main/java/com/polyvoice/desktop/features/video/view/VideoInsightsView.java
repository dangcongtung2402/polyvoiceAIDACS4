package com.polyvoice.desktop.features.video.view;

import com.fasterxml.jackson.databind.JsonNode;
import com.polyvoice.desktop.features.video.viewmodel.VideoViewModel;
import javafx.scene.control.*;
import javafx.scene.layout.*;
import javafx.stage.FileChooser;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Pattern;

/** Every timestamp comes from the server transcript and seeks the same player. */
final class VideoInsightsView extends VBox {
    private final VideoViewModel model;
    private final VideoPlayerView player;
    private final VBox transcript = new VBox(6);
    private final VBox summary = new VBox(6);
    private final VBox answers = new VBox(7);
    private UUID videoId;
    private String conversationId;
    private long revision;

    VideoInsightsView(VideoViewModel model, VideoPlayerView player) {
        super(8);
        this.model = model;
        this.player = player;
        Button load = new Button("Tải transcript & tóm tắt");
        load.setOnAction(event -> load());
        Button generate = new Button("Tạo tóm tắt AI");
        generate.setOnAction(event -> {
            if (videoId == null) return;
            var server = model.api(); var account = model.account(); var id = videoId; long version = revision;
            model.request("Đang tóm tắt nội dung video…", () -> server.post(account, "/videos/" + id + "/ai/summary", Map.of()),
                    data -> { if (version == revision) renderSummary(data); });
        });
        Button export = new Button("Xuất Transcript .TXT");
        export.setOnAction(event -> exportText());
        TextField question = new TextField();
        question.setPromptText("Đặt câu hỏi trong phạm vi nội dung video…");
        HBox.setHgrow(question, Priority.ALWAYS);
        Button ask = new Button("Hỏi AI");
        for (Button button : java.util.List.of(load, generate, export)) button.getStyleClass().add("paper-button");
        ask.getStyleClass().add("primary-button");
        ask.setOnAction(event -> {
            if (videoId == null || question.getText().isBlank()) return;
            var server = model.api(); var account = model.account(); var id = videoId; long version = revision;
            String prompt = question.getText().strip();
            var body = new java.util.HashMap<String, String>();
            body.put("question", prompt);
            if (conversationId != null) body.put("conversation_id", conversationId);
            model.request("Đang tìm dẫn chứng trong video…", () -> server.post(account, "/videos/" + id + "/ai/ask", body), data -> {
                if (version != revision) return;
                conversationId = data.path("conversation_id").asText();
                answers.getChildren().addAll(wrapped("Bạn: " + prompt), wrapped("PolyVoice: " + data.path("answer").asText()));
                for (JsonNode evidence : data.path("evidence")) {
                    answers.getChildren().add(jump(evidence.path("start_time").asDouble(), evidence.path("text").asText()));
                }
                question.clear();
            });
        });
        question.setOnAction(event -> ask.fire());
        TabPane tabs = new TabPane(tab("Transcript", scroll(transcript)), tab("Tóm tắt theo chương", scroll(summary)),
                tab("Q&A · dẫn chứng", new VBox(8, scroll(answers), new HBox(8, question, ask))));
        getChildren().addAll(new HBox(8, load, generate, export), tabs);
    }

    void select(UUID id) {
        if (!id.equals(videoId)) {
            revision++;
            videoId = id; conversationId = null;
            transcript.getChildren().clear(); summary.getChildren().clear(); answers.getChildren().clear();
            player.setWebVtt("");
        }
        load();
    }

    void clear() {
        revision++;
        videoId = null; conversationId = null;
        transcript.getChildren().clear(); summary.getChildren().clear(); answers.getChildren().clear();
        player.setWebVtt("");
    }

    private void load() {
        if (videoId == null) return;
        var server = model.api(); var account = model.account(); var id = videoId; long version = revision;
        model.fetch(() -> {
            JsonNode words = server.get(account, "/videos/" + id + "/transcript");
            JsonNode chapters = null;
            try { chapters = server.get(account, "/videos/" + id + "/ai/summary"); }
            catch (com.polyvoice.desktop.features.video.service.VideoApiClient.ApiError error) {
                if (error.status() != 404) throw error;
            }
            return new JsonNode[]{words, chapters};
        }, data -> {
            if (version != revision) return;
            transcript.getChildren().clear();
            for (JsonNode sentence : data[0]) transcript.getChildren().add(jump(sentence.path("start_time").asDouble(), sentence.path("text").asText()));
            if (data[1] != null) renderSummary(data[1]);
            else summary.getChildren().setAll(wrapped("Chưa có tóm tắt. Bấm Tạo tóm tắt AI sau khi cấu hình dịch vụ LLM."));
        });
    }

    private void renderSummary(JsonNode data) {
        summary.getChildren().setAll(wrapped(data.path("summary").asText()));
        if ("extractive_transcript".equals(data.path("method").asText())) {
            summary.getChildren().add(0, wrapped("Bản trích đoạn transcript theo chương · chưa cấu hình LLM."));
        }
        Pattern timestamp = Pattern.compile("\\[(\\d+):(\\d{2})(?:\\.\\d+)?]");
        for (JsonNode topic : data.path("topics")) {
            var match = timestamp.matcher(topic.asText());
            if (match.find()) summary.getChildren().add(jump(Integer.parseInt(match.group(1)) * 60 + Integer.parseInt(match.group(2)), topic.asText()));
            else summary.getChildren().add(wrapped(topic.asText()));
        }
    }

    private Button jump(double seconds, String text) {
        Button button = new Button(String.format(java.util.Locale.ROOT, "[%02d:%02d] %s", (int)seconds / 60, (int)seconds % 60, text));
        button.setWrapText(true); button.setMaxWidth(Double.MAX_VALUE);
        button.getStyleClass().add("transcript-row");
        button.setOnAction(event -> player.seekTo(seconds));
        return button;
    }

    private void exportText() {
        if (videoId == null) return;
        FileChooser chooser = new FileChooser();
        chooser.setInitialFileName("PolyVoice-transcript.txt");
        chooser.getExtensionFilters().add(new FileChooser.ExtensionFilter("Transcript TXT", "*.txt"));
        var target = chooser.showSaveDialog(getScene().getWindow());
        if (target == null) return;
        var server = model.api(); var account = model.account(); var id = videoId;
        model.request("Đang xuất transcript…", () -> {
            Files.writeString(target.toPath(), server.transcriptText(account, id), StandardCharsets.UTF_8);
            return true;
        }, ignored -> { });
    }

    private static Label wrapped(String text) { Label label = new Label(text); label.setWrapText(true); return label; }
    private static ScrollPane scroll(VBox content) { ScrollPane pane = new ScrollPane(content); pane.setFitToWidth(true); pane.setPrefHeight(235); return pane; }
    private static Tab tab(String title, javafx.scene.Node content) { Tab tab = new Tab(title, content); tab.setClosable(false); return tab; }
}
