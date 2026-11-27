package com.polyvoice.desktop.features.rooms;

import com.fasterxml.jackson.databind.JsonNode;
import com.polyvoice.desktop.features.video.view.VideoPlayerView;
import com.polyvoice.desktop.features.video.viewmodel.VideoViewModel;
import javafx.animation.*;
import javafx.scene.control.*;
import javafx.scene.layout.*;
import javafx.util.Duration;
import java.util.Map;
import java.util.UUID;

public final class WatchRoomView extends VBox implements AutoCloseable {
    private final VideoViewModel model;
    private final VideoPlayerView player = new VideoPlayerView();
    private final RoomClient socket = new RoomClient();
    private final Label state = new Label("Đăng nhập và chọn video trong thư viện trước khi tạo phòng.");
    private final Label identity = new Label();
    private final TextArea history = new TextArea();
    private final ComboBox<RoomClient.DiscoveredRoom> discovered = new ComboBox<>();
    private final Timeline heartbeat;
    private String roomId;
    private String hostUserId;
    private long sequence = -1;
    private long revision;

    public WatchRoomView(VideoViewModel model) {
        super(10); this.model = model;
        TextField name = new TextField("Phòng xem PolyVoice");
        TextField pin = new TextField(); pin.setPromptText("PIN 6 ký tự"); pin.setPrefColumnCount(8);
        Button create = new Button("Tạo phòng từ video đang chọn");
        create.setOnAction(event -> {
            var job = model.jobProperty().get();
            if (job == null) { state.setText("Chọn video trong Thư viện trước."); return; }
            var server = model.api(); var account = model.account();
            model.request("Đang tạo phòng…", () -> server.post(account, "/rooms", Map.of("name", name.getText(), "video_id", job.id().toString())), this::joined);
        });
        Button join = new Button("Vào phòng");
        join.setOnAction(event -> {
            var server = model.api(); var account = model.account();
            String code = pin.getText().strip().toUpperCase(java.util.Locale.ROOT);
            if (!code.matches("[A-Z0-9]{6}")) { state.setText("Nhập PIN 6 ký tự."); return; }
            model.request("Đang vào phòng…", () -> server.post(account, "/rooms/join", Map.of("code", code)), this::joined);
        });
        Button scan = new Button("Quét phòng LAN · UDP 41234");
        for (Button action : java.util.List.of(create, join, scan)) action.disableProperty().bind(model.busyProperty());
        scan.setOnAction(event -> {
            if (model.api() == null) return;
            String host = model.api().backend().getHost();
            model.request("Đang quét phòng trong LAN…", () -> RoomClient.discover(host), rooms -> {
                discovered.getItems().setAll(rooms);
                state.setText("Tìm thấy " + rooms.size() + " phòng. Chọn phòng trên cùng máy chủ đã đăng nhập.");
            });
        });
        discovered.setPromptText("Phòng tìm thấy trong mạng LAN"); discovered.setMaxWidth(Double.MAX_VALUE);
        discovered.setOnAction(event -> {
            var room = discovered.getValue();
            if (room == null) return;
            pin.setText(room.code());
            state.setText("Máy chủ: http://" + room.host() + ":" + room.httpPort() + ". Cấu hình địa chỉ này và đăng nhập trước khi vào phòng.");
        });
        TextField chat = new TextField(); chat.setPromptText("Nhắn tin trong phòng…"); HBox.setHgrow(chat, Priority.ALWAYS);
        Button send = new Button("Gửi");
        send.setOnAction(event -> { if (!chat.getText().isBlank()) { socket.send("CHAT", Map.of("message", chat.getText())); chat.clear(); } });
        chat.setOnAction(event -> send.fire());
        Button leave = new Button("Rời phòng"); leave.setOnAction(event -> leave());
        Button reconnect = new Button("Kết nối lại"); reconnect.setOnAction(event -> connect());
        create.getStyleClass().add("primary-button");
        for (Button button : java.util.List.of(join, scan, send, leave, reconnect)) button.getStyleClass().add("paper-button");
        history.setEditable(false); history.setWrapText(true); history.setPrefRowCount(5);
        history.setPromptText("Tin nhắn trong phòng sẽ xuất hiện tại đây.");
        player.setVisible(false); player.setManaged(false); player.setMaxWidth(900);
        state.setWrapText(true);
        identity.setWrapText(true);
        Label feedback = new Label();
        feedback.textProperty().bind(model.messageProperty()); feedback.setWrapText(true);
        feedback.getStyleClass().add("workflow-message");
        player.onControl((action, position) -> { if (roomId != null) socket.send(action, Map.of("position", position)); });
        heartbeat = new Timeline(new KeyFrame(Duration.seconds(3), event -> {
            if (roomId != null) {
                socket.send("PING", Map.of());
                if (model.account() != null && model.account().userId().equals(hostUserId) && player.playing()) {
                    socket.send("SYNC", Map.of("position", player.position()));
                }
            }
        })); heartbeat.setCycleCount(Timeline.INDEFINITE);
        getChildren().addAll(new Label("Phòng Xem Chung · đồng bộ Play / Pause / Tua / Chat"),
                name, create, new HBox(8, pin, join, reconnect, leave), scan, discovered, identity, state, feedback, player, history, new HBox(8, chat, send));
        model.nameProperty().addListener((observable, oldName, newName) -> { if (newName.isEmpty()) close(); });
    }

    private void joined(JsonNode room) {
        close();
        roomId = room.path("id").asText(); sequence = -1;
        hostUserId = room.path("host_user_id").asText();
        identity.setText("PIN: " + room.path("code").asText() + " · " + room.path("name").asText());
        var server = model.api(); var account = model.account(); String id = roomId; long version = revision;
        model.request("Đang mở video phòng…", () -> server.get(account, "/rooms/" + id + "/video"), data -> {
            if (version != revision) return;
            JsonNode choice = null;
            for (JsonNode track : data.path("audio_tracks")) {
                if (!track.path("video_url").asText().isBlank()) {
                    choice = track; if (!track.path("is_original").asBoolean()) break;
                }
            }
            if (choice == null) { state.setText("Video phòng chưa có luồng phát."); return; }
            try {
                player.setVisible(true); player.setManaged(true);
                player.open(server.mediaUri(choice.path("video_url").asText()), false); connect();
            }
            catch (Exception error) { state.setText(error.getMessage()); }
        });
    }

    private void connect() {
        if (roomId == null || model.account() == null) return;
        sequence = -1;
        socket.connect(model.api().backend(), roomId, model.account().accessToken(), this::receive, state::setText);
        heartbeat.play();
    }

    private void receive(JsonNode event) {
        JsonNode payload = event.path("payload");
        switch (event.path("type").asText()) {
            case "ROOM_STATE", "PLAY", "PAUSE", "SEEK", "SYNC" -> {
                long next = payload.path("sequence").asLong();
                if (next <= sequence) return;
                sequence = next;
                boolean playing = payload.path("playing").asBoolean();
                // Server timestamp difference avoids requiring synchronized client clocks.
                double elapsed = Math.max(0, payload.path("serverNow").asLong(event.path("sentAt").asLong())
                        - payload.path("updatedAt").asLong()) / 1000.0;
                player.applyRemote(payload.path("position").asDouble() + (playing ? elapsed : 0), playing);
            }
            case "CHAT" -> { history.appendText(payload.path("displayName").asText() + ": " + payload.path("message").asText() + "\n"); }
            case "MEMBERS" -> state.setText("Đã kết nối · " + payload.path("members").size() + " người trực tuyến");
            case "HOST_CHANGED" -> hostUserId = payload.path("hostUserId").asText();
            case "ERROR" -> state.setText(payload.path("message").asText());
            case "ROOM_ENDED" -> { close(); state.setText("Phòng đã kết thúc."); }
            default -> { }
        }
    }

    private void leave() { socket.send("LEAVE", Map.of()); close(); state.setText("Đã rời phòng."); }
    @Override public void close() {
        revision++; heartbeat.stop(); socket.close(); player.release(); player.setVisible(false); player.setManaged(false);
        roomId = null; hostUserId = null; history.clear(); identity.setText("");
    }
}
