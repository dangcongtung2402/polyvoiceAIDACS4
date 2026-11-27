# PolyVoice AI Desktop Studio

Đồ án: **Hệ thống PolyVoice AI tạo thuyết minh và phụ đề đa ngôn ngữ cho video sử dụng trí tuệ nhân tạo**.

Tác giả: **Đặng Công Tùng – 24IT300** và **Nguyễn Phú Anh – 24IT006**, Trường CNTT&TT Việt – Hàn (VKU).

## Kiến trúc và hai cấu hình chạy

JavaFX 17/FXML dùng HTTP để đăng nhập, nhập nguồn, theo dõi tác vụ, đọc transcript và gọi trợ lý. FastAPI sở hữu CSDL, provider, FFmpeg và kho media. n8n điều phối các bước ngôn ngữ bằng capability JWT riêng cho từng tác vụ. Desktop không cần biết khóa Azure hoặc LLM.

| Dịch vụ Studio | Địa chỉ mặc định | Vai trò |
|---|---|---|
| FastAPI | TCP 8000 | REST, signed media, health |
| n8n | TCP 5678 | Workflow 7 node, retry tối đa 3 lần/node |
| Watch Room | TCP 8765 | WebSocket xác thực, phát/dừng/tua/chat |
| LAN Discovery | UDP 41234 | Broadcast tìm phòng, unicast phản hồi |
| SQLite | `backend/polyvoice.db` | Tự tạo bảng cho CSDL mới khi khởi động |

`backend/.env.studio` là cấu hình riêng cho Studio, không thay `backend/.env` đang có. `N8N_ENABLED=false` giữ pipeline Python trực tiếp của dự án; `true` chọn pipeline checkpoint qua n8n. PostgreSQL vẫn được hỗ trợ qua `DATABASE_URL`. Dịch vụ TCP/UDP cũ 5000/5001/5002 dành cho LAN CLI vẫn chạy bằng `network_server.py`, độc lập với Studio.

Studio chạy **một process, một worker** bằng `studio_server.py` để REST và WS chia sẻ cùng danh sách kết nối. Không chạy nhiều launcher trên cùng CSDL. Sau restart, tác vụ đang chạy được đánh dấu gián đoạn; người dùng chọn Retry / Resume để tiếp tục bằng artifact đã lưu.

## Chuẩn bị trên Windows

Cần JDK 17, Python 3.12+, FFmpeg/ffprobe trong PATH, Docker Desktop đang chạy để mở n8n. Node dùng cho yt-dlp khi nguồn YouTube yêu cầu JavaScript runtime.

Từ thư mục gốc:

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
if (-not (Test-Path backend/.env.studio)) {
    Copy-Item backend/.env.studio.example backend/.env.studio
}
docker compose -f docker-compose.studio.yml up -d
```

Điền `AZURE_TRANSLATOR_KEY`, `AZURE_TRANSLATOR_REGION`, `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` vào `backend/.env.studio`. Đặt `SECRET_KEY` riêng trước khi chia sẻ backend trong LAN. Để trống `DATABASE_URL` dùng SQLite trong thư mục backend. Không commit tệp cấu hình có khóa.

STT sử dụng **faster-whisper/CTranslate2**, CPU `int8`, model `tiny` trong cấu hình Studio; không có dependency PyTorch. Lần đầu nhận dạng cần tải model nếu chưa cache. Có thể chuyển sang `base`/`small` để tăng độ chính xác theo tài nguyên máy.

Tóm tắt AI và Q&A dùng provider tương thích OpenAI qua `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`. Nếu không cấu hình LLM, workflow tạo **bản trích đoạn transcript theo chương**, gắn `summary_method=extractive_transcript`; chức năng Q&A và nút tạo tóm tắt LLM trả lỗi cấu hình rõ ràng. STT/dịch/TTS không tạo lời thoại giả khi provider thất bại.

## Import và bật workflow

1. Mở [n8n cục bộ](http://127.0.0.1:5678), thiết lập tài khoản quản trị nếu là lần đầu.
2. Import `n8n/polyvoice_n8n_workflow.json` từ tệp. Bật/Publish workflow để đăng ký webhook production.
3. Giữ `POLYVOICE_BACKEND_INTERNAL_URL=http://host.docker.internal:8000` trong Compose nếu FastAPI chạy native trên Windows. n8n chạy native dùng `http://127.0.0.1:8000`.
4. Workflow nhận **POST `/webhook/polyvoice-process`**, không dùng `/webhook-test/` trong cấu hình backend.

Chi tiết hợp đồng, quyền gọi và retry nằm trong [n8n/README.md](../n8n/README.md). Cổng n8n chỉ bind loopback; Desktop gọi FastAPI, backend tự cấp capability tác vụ và gửi request n8n.

## Chạy backend và Desktop

Terminal thứ nhất, từ thư mục gốc:

```powershell
./scripts/start-studio.ps1
```

Terminal thứ hai:

```powershell
Set-Location apps/desktop-javafx
./mvnw.cmd javafx:run
```

FastAPI docs tại [localhost:8000/docs](http://127.0.0.1:8000/docs). Footer tự kiểm tra FastAPI, n8n, engine CSDL, WS và UDP mỗi 8 giây. Màu xanh phản ánh phản hồi kiểm tra thật; n8n tắt sẽ có đèn đỏ dù REST còn phục vụ được thư viện.

CSDL PostgreSQL hiện hữu cần migration trước launcher, với đúng cấu hình môi trường:

```powershell
$env:POLYVOICE_ENV_FILE = (Resolve-Path backend/.env.studio).Path
Set-Location backend
./.venv/Scripts/python.exe -m alembic upgrade head
```

SQLite mới được tạo trực tiếp từ metadata khi startup. Không chạy lại toàn bộ migration gốc lên một SQLite đã được tự tạo schema mà chưa chuẩn bị baseline phù hợp.

## Kịch bản đồ án

1. Chọn **Đăng nhập** ở góc trên bên phải. Nhập email và mật khẩu hoặc chọn **Tạo tài khoản mới**. Khi đã đăng nhập, bấm tên tài khoản để đăng xuất. Trong môi trường phát triển có bật `DEMO_ACCOUNTS_ENABLED`, vẫn có thể nhập email và mật khẩu của tài khoản thử nghiệm trong hộp thoại này.
2. Chọn MP4/MKV/AVI/MOV hoặc kiểm tra URL YouTube. URL playlist, livestream, riêng tư/xóa, DRM và nguồn không được hỗ trợ bị từ chối. Chọn tiếng Việt/Anh/Nhật/Hàn hoặc ngôn ngữ khác đã được backend hỗ trợ.
3. Bắt đầu xử lý và theo dõi 5 bước. Trong lúc nhận dạng, bấm **Giả lập lỗi bước 3**. Đợi tác vụ thất bại rồi bấm **Retry / Resume**. Không chạy lại STT nếu checkpoint hợp lệ còn tồn tại.
4. Trang kết quả có lựa chọn video gốc/AI, giữ vị trí khi chuyển luồng. Nguồn không tương thích được chuẩn hóa H.264/yuv420p/AAC trong MP4 để JavaFX phát được. File AI có hậu tố `_dubbed.mp4`.
5. Bật/tắt WebVTT trong player. Click câu transcript hoặc chương có `[MM:SS]` để tua. Đặt câu hỏi trong tab Q&A; dẫn chứng trả về từ transcript có nút tua. Câu hỏi không có bằng chứng bị từ chối; không hiển thị câu trả lời thiếu citation như một sự thật.
6. Dùng các nút lưu `.srt`, `.vtt`, video; **Xuất Transcript .TXT** mở Save Dialog native.
7. Chọn video trong thư viện rồi mở **Phòng Xem Chung** để tạo PIN 6 ký tự. Máy thứ hai cấu hình cùng địa chỉ backend, đăng nhập tài khoản khác và quét LAN hoặc nhập PIN. Cả hai máy điều khiển Play/Pause/Tua và chat. Nút Kết nối lại lấy lại trạng thái canonical của server.

## LAN

Trên cả hai Desktop, đặt backend `http://<IP máy chủ>:8000`. Không dùng `127.0.0.1` trên máy thứ hai. Hai tài khoản và video phải thuộc cùng backend/CSDL. Danh sách UDP hiển thị IP máy chủ; chọn phòng điền PIN, không âm thầm gửi token của backend hiện tại sang máy chủ tìm được.

Mạng cần cho phép TCP 8000/8765 và UDP 41234 trên máy chủ. VPN, guest Wi-Fi và client isolation có thể chặn broadcast; khi đó nhập PIN trực tiếp và vẫn dùng cùng backend. Không tự thay đổi tường lửa hệ điều hành.

Mặc định `WATCH_ROOM_SHARED_CONTROLS=true`. Đặt `false` để chỉ host được điều khiển. Server kiểm tra thành viên và tự cấp sequence; client không tự quyết định thứ tự sự kiện. Đồng bộ theo sự kiện, hiệu chỉnh từ host mỗi 3 giây khi đang phát và lấy lại trạng thái khi kết nối lại; không cam kết frame lock trên mạng có độ trễ bất thường.

## Checkpoint và bảo vệ media

`pipeline_checkpoints` lưu fingerprint cấu hình/nguồn, transcript, bản dịch, chương, manifest TTS và artifact đã hoàn thành. Audio/video được kiểm tra lại trước khi dùng. Thay cấu hình nguồn/giọng/tốc độ hoặc sửa transcript làm mất hiệu lực checkpoint phụ thuộc. Retry dùng lại từng đoạn TTS thành công, giới hạn concurrency theo `TTS_CONCURRENCY`; FFmpeg khớp thời lượng từng đoạn để tránh tràn sang câu kế tiếp.

Work directory được giữ để phục hồi. Khi xóa video, thư mục work/output/subtitle được dọn theo cơ chế kho hiện có, checkpoint bị xóa theo khóa ngoại. Cần cấp dung lượng đĩa tương ứng số video; không có bộ dọn theo quota tự động.

Media không mở công khai theo đường dẫn. REST kiểm tra JWT và quyền sở hữu/thành viên phòng; các URL media đã ký có hạn dùng, hỗ trợ HTTP Range để phát/tua. URL hết hạn được lấy mới qua REST. Capability n8n có scope `pipeline`, chỉ dùng cho job hiện tại của đúng video; access token thông thường không gọi được endpoint nội bộ này.

## Kiểm thử

```powershell
Set-Location backend
./.venv/Scripts/python.exe -B -m pytest tests/ -q -p no:cacheprovider
$env:POLYVOICE_RUN_STUDIO_SMOKE = '1'
./.venv/Scripts/python.exe -B -m pytest tests/test_studio_runtime.py -q -p no:cacheprovider
Remove-Item Env:POLYVOICE_RUN_STUDIO_SMOKE
Set-Location ../apps/desktop-javafx
./mvnw.cmd package
```

Smoke test chạy process Studio thật trên 8000/8765/41234 với SQLite, tài khoản và media tạm; bỏ qua nếu cổng đang bị sử dụng. Kiểm thử n8n pipeline dùng provider/HTTP transport thay thế để không gọi cloud, nhưng chạy FFmpeg thật và các callback REST có xác thực. Kiểm thử engine n8n và chất lượng dịch/STT/TTS trên video thật cần workflow đã bật cùng model/khóa dịch vụ hợp lệ.

Xem [báo cáo kiểm chứng Studio](reports/STUDIO_VERIFICATION.md) để biết kết quả thực thi và giới hạn đã kiểm tra.
