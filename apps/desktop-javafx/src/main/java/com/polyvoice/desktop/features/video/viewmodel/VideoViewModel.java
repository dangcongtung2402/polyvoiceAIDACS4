package com.polyvoice.desktop.features.video.viewmodel;

import com.polyvoice.desktop.features.video.service.VideoApiClient;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Account;
import com.polyvoice.desktop.features.video.service.VideoApiClient.ApiError;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Draft;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Job;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Output;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Results;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Source;
import com.polyvoice.desktop.features.video.service.VideoApiClient.Video;
import javafx.animation.KeyFrame;
import javafx.animation.Timeline;
import javafx.beans.property.ReadOnlyBooleanProperty;
import javafx.beans.property.ReadOnlyBooleanWrapper;
import javafx.beans.property.ReadOnlyObjectProperty;
import javafx.beans.property.ReadOnlyObjectWrapper;
import javafx.beans.property.ReadOnlyStringProperty;
import javafx.beans.property.ReadOnlyStringWrapper;
import javafx.concurrent.Task;
import javafx.util.Duration;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpTimeoutException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import java.util.regex.Pattern;

public final class VideoViewModel implements AutoCloseable {
    public static final List<String> FILE_TYPES = List.of("*.mp4", "*.mov", "*.mkv", "*.avi");
    private static final Set<String> FILE_EXTENSIONS = Set.of(".mp4", ".mov", ".mkv", ".avi");
    private static final Pattern REGISTRATION_EMAIL = Pattern.compile("[^\\s@]+@[^\\s@]+\\.[^\\s@]+", Pattern.UNICODE_CHARACTER_CLASS);
    private final ReadOnlyStringWrapper name = new ReadOnlyStringWrapper("");
    private final ReadOnlyStringWrapper message = new ReadOnlyStringWrapper("");
    private final ReadOnlyStringWrapper authenticationMessage = new ReadOnlyStringWrapper("");
    private final ReadOnlyBooleanWrapper busy = new ReadOnlyBooleanWrapper(false);
    private final ReadOnlyObjectWrapper<Source> source = new ReadOnlyObjectWrapper<>();
    private final ReadOnlyObjectWrapper<Job> job = new ReadOnlyObjectWrapper<>();
    private final ReadOnlyObjectWrapper<Results> results = new ReadOnlyObjectWrapper<>();
    private final ReadOnlyObjectWrapper<List<Video>> library = new ReadOnlyObjectWrapper<>(List.of());

    private final ExecutorService executor = Executors.newFixedThreadPool(3, action -> {
        Thread thread = new Thread(action, "polyvoice-video");
        thread.setDaemon(true);
        return thread;
    });
    private final Timeline poller = new Timeline(new KeyFrame(Duration.seconds(2), event -> refreshJob()));
    private URI address;
    private VideoApiClient api;
    private Account account;
    private long sessionVersion;
    private long jobVersion;
    private boolean polling;

    public VideoViewModel() {
        poller.setCycleCount(Timeline.INDEFINITE);
    }

    public void useBackend(URI value) {
        if (!Objects.equals(address, value)) {
            address = value;
            api = value == null ? null : new VideoApiClient(value);
            signOut();
        }
    }

    public void signOut() {
        sessionVersion++;
        account = null;
        poller.stop();
        polling = false;
        busy.set(false);
        source.set(null);
        job.set(null);
        results.set(null);
        library.set(List.of());
        message.set("");
        authenticationMessage.set("");
        name.set("");
    }

    public void signIn(String email, String password, String displayName) {
        if (busy.get() || account != null) {
            return;
        }
        if (api == null) {
            authenticationMessage.set("Kiểm tra địa chỉ backend trong Cài đặt trước khi đăng nhập.");
            return;
        }
        String normalizedEmail = email.strip();
        boolean registering = displayName != null;
        if (normalizedEmail.isEmpty()) {
            authenticationMessage.set("Nhập email của bạn.");
            return;
        }
        int emailLength = normalizedEmail.codePointCount(0, normalizedEmail.length());
        if (emailLength < 5 || emailLength > 320 || (registering && !REGISTRATION_EMAIL.matcher(normalizedEmail).matches())) {
            authenticationMessage.set("Nhập email đúng định dạng, ví dụ tenban@example.com.");
            return;
        }
        int passwordLength = password.codePointCount(0, password.length());
        if (passwordLength < (registering ? 8 : 1) || passwordLength > 128) {
            authenticationMessage.set(registering ? "Mật khẩu phải dài từ 8 đến 128 ký tự." : "Mật khẩu phải dài từ 1 đến 128 ký tự.");
            return;
        }
        String normalizedName = registering ? displayName.strip() : null;
        if (registering && (normalizedName.isEmpty() || normalizedName.codePointCount(0, normalizedName.length()) > 100)) {
            authenticationMessage.set("Nhập tên hiển thị dài từ 1 đến 100 ký tự.");
            return;
        }
        VideoApiClient server = api;
        perform(authenticationMessage, "Đang kết nối tài khoản…",
                () -> server.signIn(normalizedEmail, password, normalizedName), value -> {
                    account = value;
                    authenticationMessage.set("");
                    message.set("");
                    name.set(value.displayName());
                }, error -> authenticationMessage.set(error instanceof HttpTimeoutException
                        ? "Backend phản hồi quá lâu. Kiểm tra kết nối rồi thử lại."
                        : errorMessage(error)));
    }

    public void clearAuthenticationMessage() {
        if (!busy.get()) {
            authenticationMessage.set("");
        }
    }

    public void analyze(String text) {
        String url = text.strip();
        if (!signedIn() || url.isEmpty()) {
            if (signedIn()) {
                message.set("Dán link video YouTube để kiểm tra.");
            }
            return;
        }
        VideoApiClient server = api;
        Account user = account;
        perform("Đang kiểm tra link YouTube…", () -> server.analyze(user, url), value -> {
            source.set(value);
            message.set("Link hợp lệ. Chọn ngôn ngữ đích và xác nhận quyền sử dụng video.");
        }, this::showError);
    }

    public void clearAnalysis() {
        source.set(null);
    }

    public void submit(Draft draft, boolean rightsConfirmed) {
        if (!signedIn()) {
            return;
        }
        String title = draft.title().strip();
        if (title.isEmpty() || title.codePointCount(0, title.length()) > 255) {
            message.set("Nhập tên video dài từ 1 đến 255 ký tự.");
            return;
        }
        if (draft.target() == null || draft.target().equals(draft.source())) {
            message.set("Chọn ngôn ngữ đích khác ngôn ngữ gốc.");
            return;
        }
        if (draft.file() == null) {
            if (draft.url().isBlank() || !rightsConfirmed) {
                message.set("Dán link YouTube và xác nhận bạn có quyền sử dụng video.");
                return;
            }
        } else if (!Files.isRegularFile(draft.file())
                || !FILE_EXTENSIONS.contains(VideoApiClient.extensionOf(draft.file().getFileName().toString()))) {
            message.set("Chọn một tệp MP4, MOV, MKV hoặc AVI hợp lệ.");
            return;
        }
        Source checked = source.get();
        String url = checked == null ? draft.url().strip() : checked.url();
        Draft normalized = new Draft(draft.file(), url, title, draft.source(), draft.target(), draft.subtitles());
        VideoApiClient server = api;
        Account user = account;
        perform(draft.file() == null ? "Đang tạo dự án từ YouTube…" : "Đang tải tệp video lên…",
                () -> server.create(user, normalized), video -> {
                    select(video);
                    start(false);
                }, this::showError);
    }

    public void loadLibrary(String query) {
        if (account == null) {
            return;
        }
        String search = query.strip();
        if (search.codePointCount(0, search.length()) > 255) {
            message.set("Từ khóa tìm kiếm tối đa 255 ký tự.");
            return;
        }
        VideoApiClient server = api;
        Account user = account;
        perform("Đang tải thư viện…", () -> server.library(user, search), videos -> {
            library.set(videos);
            message.set(videos.isEmpty() ? "Không tìm thấy video." : "");
        }, this::showError);
    }

    public void open(Video video) {
        select(video);
        refreshJob();
    }

    private void select(Video video) {
        jobVersion++;
        poller.stop();
        results.set(null);
        job.set(new Job(video.id(), video.title(), video.status(), video.progress(), "", "", false));
    }

    public void start(boolean reuseTranscript) {
        Job current = job.get();
        if (!signedIn() || busy.get() || current == null || current.running() || "completed".equals(current.status())) {
            return;
        }
        jobVersion++;
        VideoApiClient server = api;
        Account user = account;
        perform("Đang gửi tác vụ dịch…", () -> {
            if ("failed".equals(current.status()) || "partially_completed".equals(current.status())) {
                server.post(user, "/videos/" + current.id() + "/resume", java.util.Map.of());
            } else {
                server.queue(user, current.id(), reuseTranscript);
            }
            return null;
        }, ignored -> {
            results.set(null);
            job.set(new Job(current.id(), current.title(), "queued", current.progress(), "Đang chờ xử lý", "", false));
            message.set("Đã gửi tác vụ. Bạn có thể mở lại video trong Thư viện.");
            poller.play();
            refreshJob();
        }, error -> {
            showError(error);
            refreshJob();
        });
    }

    public void refreshJob() {
        Job current = job.get();
        if (account == null || current == null || polling || busy.get()) {
            return;
        }
        long revision = jobVersion;
        polling = true;
        VideoApiClient server = api;
        Account user = account;
        run(() -> server.status(user, current.id()), value -> {
            polling = false;
            if (revision != jobVersion) {
                refreshJob();
                return;
            }
            job.set(value);
            if (value.running()) {
                poller.play();
            } else {
                poller.stop();
                if (value.hasResult() && results.get() == null && !busy.get()) {
                    loadResults();
                }
            }
        }, error -> {
            polling = false;
            if (revision != jobVersion) {
                refreshJob();
                return;
            }
            poller.stop();
            showError(error);
        });
    }

    public void loadResults() {
        Job current = job.get();
        if (!signedIn() || current == null || !current.hasResult()) {
            return;
        }
        VideoApiClient server = api;
        Account user = account;
        perform("Đang lấy tệp kết quả…", () -> server.results(user, current.id()), value -> {
            if (hasJob(current)) {
                results.set(value);
                message.set(value.outputs().isEmpty() ? "Backend chưa có tệp kết quả." : "");
            }
        }, this::showError);
    }

    public void save(Output output, Path path) {
        if (!signedIn()) {
            return;
        }
        VideoApiClient server = api;
        perform("Đang lưu tệp kết quả…", () -> {
            server.save(output, path);
            return null;
        }, ignored -> message.set("Đã lưu " + path.getFileName() + "."), this::showError);
    }

    public void openPlayback(Output output, Consumer<URI> onReady, Runnable onUnavailable) {
        Job current = job.get();
        if (!signedIn() || current == null || !current.hasResult()) {
            return;
        }
        VideoApiClient server = api;
        Account user = account;
        perform("Đang mở video…", () -> {
            Output fresh = server.results(user, current.id()).outputs().stream()
                    .filter(item -> item.original() == output.original() && item.language().equals(output.language())
                            && !java.util.Set.of(".vtt", ".srt").contains(item.extension()))
                    .findFirst().orElseThrow(() -> new IOException("Bản video này chưa sẵn sàng để xem."));
            return server.mediaUri(fresh.path());
        }, uri -> {
            message.set("");
            if (hasJob(current)) {
                onReady.accept(uri);
            }
        }, error -> {
            showError(error);
            onUnavailable.run();
        });
    }

    private boolean hasJob(Job expected) {
        return job.get() != null && expected.id().equals(job.get().id());
    }

    private boolean signedIn() {
        if (account == null) {
            message.set("Đăng nhập để gửi tác vụ lên backend.");
            return false;
        }
        return true;
    }

    private void showError(Throwable error) {
        if (error instanceof ApiError apiError && apiError.status() == 401 && account != null) {
            signOut();
            message.set("Phiên đã hết hạn. Đăng nhập lại để mở video từ Thư viện.");
            return;
        }
        message.set(errorMessage(error));
    }

    private static String errorMessage(Throwable error) {
        if (error instanceof HttpTimeoutException) {
            return "Backend phản hồi quá lâu. Kiểm tra Thư viện hoặc làm mới tiến trình trước khi gửi lại.";
        }
        if (error instanceof java.net.ConnectException) {
            return "Không kết nối được backend. Kiểm tra địa chỉ trong Cài đặt.";
        }
        String description = error.getMessage();
        return description == null || description.isBlank() ? "Yêu cầu không thực hiện được." : description;
    }

    private <T> void perform(String start, Callable<T> action, Consumer<T> success, Consumer<Throwable> failure) {
        perform(message, start, action, success, failure);
    }

    private <T> void perform(ReadOnlyStringWrapper feedback, String start, Callable<T> action,
                             Consumer<T> success, Consumer<Throwable> failure) {
        if (busy.get()) {
            return;
        }
        busy.set(true);
        feedback.set(start);
        run(action, value -> {
            busy.set(false);
            success.accept(value);
        }, error -> {
            busy.set(false);
            failure.accept(error);
        });
    }

    private <T> void run(Callable<T> action, Consumer<T> success, Consumer<Throwable> failure) {
        long version = sessionVersion;
        Task<T> task = new Task<>() {
            @Override
            protected T call() throws Exception {
                return action.call();
            }
        };
        task.setOnSucceeded(event -> {
            if (version == sessionVersion) {
                success.accept(task.getValue());
            }
        });
        task.setOnFailed(event -> {
            if (version == sessionVersion) {
                failure.accept(task.getException());
            }
        });
        executor.execute(task);
    }

    public ReadOnlyStringProperty nameProperty() { return name.getReadOnlyProperty(); }
    public ReadOnlyStringProperty authenticationMessageProperty() { return authenticationMessage.getReadOnlyProperty(); }
    public VideoApiClient api() { return api; }
    public Account account() { return account; }
    public <T> void request(String label, Callable<T> action, Consumer<T> success) {
        if (signedIn()) perform(label, action, success, this::showError);
    }
    public <T> void fetch(Callable<T> action, Consumer<T> success) {
        if (signedIn()) run(action, success, this::showError);
    }
    public void simulateStepThreeFailure() {
        Job current = job.get();
        if (current == null) return;
        VideoApiClient server = api;
        Account user = account;
        request("Đang bật giả lập lỗi…", () -> server.post(user, "/videos/" + current.id() + "/simulate-error", java.util.Map.of()),
                value -> message.set(value.path("message").asText()));
    }
    public ReadOnlyStringProperty messageProperty() { return message.getReadOnlyProperty(); }
    public ReadOnlyBooleanProperty busyProperty() { return busy.getReadOnlyProperty(); }
    public ReadOnlyObjectProperty<Source> sourceProperty() { return source.getReadOnlyProperty(); }
    public ReadOnlyObjectProperty<Job> jobProperty() { return job.getReadOnlyProperty(); }
    public ReadOnlyObjectProperty<Results> resultsProperty() { return results.getReadOnlyProperty(); }
    public ReadOnlyObjectProperty<List<Video>> libraryProperty() { return library.getReadOnlyProperty(); }

    @Override
    public void close() {
        poller.stop();
        sessionVersion++;
        executor.shutdownNow();
    }
}
