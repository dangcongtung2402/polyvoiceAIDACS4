# PolyVoice AI

Bản **Desktop Studio + n8n + SQLite + Watch Room LAN**: xem [hướng dẫn cài đặt và demo đầy đủ](docs/STUDIO_SETUP.md). Launcher `scripts/start-studio.ps1` chạy REST 8000, WS 8765 và UDP 41234; workflow 7 node nằm ở `n8n/polyvoice_n8n_workflow.json`. Cấu hình Studio tách riêng, giữ nguyên cấu hình PostgreSQL/pipeline trực tiếp bên dưới.

PolyVoice AI dùng **JavaFX 17 trên JDK 17** cho ứng dụng Windows và **Python FastAPI + PostgreSQL** cho backend. Bản desktop hỗ trợ đăng nhập, gửi video hoặc link YouTube vào pipeline dịch, xem tiến trình và lưu kết quả. [Chạy bản desktop bằng Maven Wrapper hoặc IntelliJ IDEA](apps/desktop-javafx/README.md)

## Chức năng backend

- Tải tệp hoặc dán link video YouTube công khai, kiểm tra video, thư viện theo tài khoản, xử lý và theo dõi tiến trình.
- faster-whisper STT → hiệu chỉnh transcript tùy chọn → Azure Translator → Azure Speech → FFmpeg.
- Một ngôn ngữ đích mỗi lượt, lựa chọn giọng/tốc độ, audio switching và hai phụ đề SRT/VTT độc lập.
- AI summary/chủ đề/từ khóa và Q&A có citation/timestamp dựa trên transcript.
- Watch Room: nhiều tài khoản xem cùng một video; host điều khiển phát/dừng/tua, chat bền vững, danh sách online và phụ đề cá nhân.
- REST và WebSocket cho ứng dụng khách, cùng giao thức TCP/UDP có HMAC cho Python LAN client.
- HTTPS + TCP TLS tùy chọn, signed media URL, auth/ownership/origin và cấu hình production.

AI thật cần khóa/provider thật. Cấu hình thiếu trả lỗi, không tạo nội dung giả. LAN client là terminal kiểm thử giao thức, không phải desktop video player.

## Chạy với Docker

Cần Docker Desktop/Compose. Không ghi đè cấu hình đang có:

```powershell
if (-not (Test-Path .env.docker)) { Copy-Item .env.example .env.docker }
docker compose --env-file .env.docker up --build -d
docker compose --env-file .env.docker ps
```

Trước startup, điền POSTGRES_PASSWORD và SECRET_KEY riêng, random 32+ ký tự; Azure Translator/Speech key+region. LLM_API_KEY/BASE_URL/MODEL cho trợ lý; bật SUBTITLE_CORRECTION_ENABLED chỉ khi provider JSON đã sẵn sàng. NETWORK_ADVERTISED_HOST là IP server.

Kết nối desktop tới `http://127.0.0.1:8000` trong **Cài đặt**. FastAPI có tài liệu tại `http://127.0.0.1:8000/docs`. Backend áp dụng Alembic khi khởi động và dịch vụ network chờ backend sẵn sàng.

HTTPS demo cần certificate SAN/trust và cả hai Compose files:

```powershell
docker compose --env-file .env.docker -f docker-compose.yml -f docker-compose.https.yml up --build -d
```

Đặt địa chỉ backend trong desktop thành `https://localhost:8443` nếu dùng gateway HTTPS. Xem [cấu hình chứng chỉ](docs/10_Deployment.md).

## Chạy native

Backend cần FFmpeg/ffprobe, Node 24 và các gói trong `backend/requirements.txt` (bao gồm `yt-dlp[default]`). Tính năng URL chỉ hỗ trợ video YouTube công khai; không dùng cookie, đăng nhập, playlist, livestream, video giới hạn tuổi/DRM hoặc phụ đề YouTube làm transcript. Người dùng phải xác nhận quyền sử dụng; hệ thống tải một bản media hợp lệ về kho nội bộ rồi chạy đúng pipeline Whisper → dịch → TTS → phụ đề → mux hiện có.

Cần Python 3.12+, PostgreSQL và FFmpeg/ffprobe. Node 24 cung cấp runtime cho yt-dlp khi xử lý URL YouTube. Tạo DB polyvoice và user/password, cấu hình DATABASE_URL trong backend/.env từ backend/.env.example. Không commit file này.

Từ backend:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m uvicorn app.main:app --reload
```

Terminal khác từ backend:

```powershell
.venv/Scripts/python.exe network_server.py
```

Đặt `NETWORK_STATUS_HOST=127.0.0.1` khi chạy native. Mở ứng dụng từ thư mục `apps/desktop-javafx` bằng Maven Wrapper.

```powershell
.\mvnw.cmd javafx:run
```

Translator và Speech keys lấy từ resource tương ứng trong Azure Portal, region phải khớp; không in keys trong log/ảnh.

### Lỗi Whisper khi chạy native

- `open() got an unexpected keyword argument 'metadata_errors'`: faster-whisper 1.2.x không tương thích PyAV 19. `requirements.txt` ghim `av>=11,<19`; cài lại dependencies trong đúng môi trường chạy backend, không sửa gói trong `site-packages`.
- `Library cublas64_12.dll is not found or cannot be loaded`: đã bật GPU nhưng thiếu thư viện CUDA. Từ thư mục backend, chạy `.venv/Scripts/python.exe -m pip install -r requirements-gpu.txt`. Cấu hình GPU dùng `WHISPER_DEVICE=cuda`, `WHISPER_COMPUTE_TYPE=float16`; CPU dùng `cpu` và `int8`, không cần CUDA.
- Sau khi cài thư viện, dừng backend bằng Ctrl+C và khởi động lại. Refresh trang FAILED chỉ đọc kết quả cũ, không tự xử lý lại: mở tiến trình và bấm nút thử lại. Nếu đã có lời thoại lưu, nút **Thử lại nhanh** bỏ qua nhận dạng; nếu chưa có, chạy lại toàn lượt.
- Chạy một backend trên cổng 8000. Thay thư viện trong `.venv` không thay thư viện trong container; khi sửa Docker cần build lại đúng image (backup DB trước startup có migration).

Kiểm tra bước đọc âm thanh thật, không tải model hoặc gọi cloud:

```powershell
.venv/Scripts/python.exe -m pytest tests/test_speech_and_subtitles.py -q -p no:cacheprovider
```

### Lỗi dịch/thuyết minh và thử lại nhanh

Lỗi ở video tiếng Trung ngày 02/10 là Azure Translator trả `502 Bad Gateway` sau khi nhận dạng đã lưu 119 đoạn lời nói. Sau khi khởi động lại backend, có thể dùng API thử lại nhanh trên cùng video để dùng lại lời thoại hiệu chỉnh, model và giọng đã chọn.

Điều tra tiếp đã tái hiện lỗi với văn bản mẫu: SDK 2.0.0 mặc định API `2026-06-06` dịch câu ngắn được nhưng lô 119 đoạn bị 502; cùng lô qua API v3 dịch thành công. Bản sửa ghim `azure-ai-translation-text==1.0.1` để dùng đúng hợp đồng API v3, không thay khóa/region. Đã cài bản này vào `.venv` native. Nếu dùng môi trường khác, cài requirements cập nhật; Docker cần rebuild image, không chỉ refresh trình duyệt.

Dừng backend native đang mở bằng Ctrl+C, rồi khởi động lại để nạp SDK mới:

```powershell
cd C:\Code\polyvoiceAI\backend
.venv/Scripts/python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Kiểm thử thật sau sửa: 119 đoạn mẫu / 8.113 ký tự dịch đủ trong 0,544 giây. Translator tính usage theo ký tự. Khi hết quota miễn phí, API trả mã `403001`. [Bảng mã lỗi Microsoft](https://learn.microsoft.com/en-us/azure/ai-services/translator/text-translation/reference/status-response-codes)

API tương đương: POST `/api/v1/videos/{id}/process?reuse_transcript=true` bằng tài khoản sở hữu. `can_resume` trong trạng thái xử lý cho biết video lỗi/hoàn tất một phần có lời thoại để thử lại nhanh. Thiếu lời thoại trả 409; không truyền query vẫn chạy đầy đủ như trước.

Translator chỉ dùng một lớp retry: mặc định tối đa 3 lần gửi mỗi batch; timeout kết nối 5 giây, đọc socket 20 giây mỗi lần. Có thể cấu hình `AZURE_TRANSLATOR_CONNECTION_TIMEOUT_SECONDS` và `AZURE_TRANSLATOR_READ_TIMEOUT_SECONDS`. Đây không phải giới hạn thời gian toàn job; Azure vẫn có thể gặp sự cố. WAV PCM đọc thời lượng trực tiếp và đoạn giọng vượt tối đa 20% dùng bước đồng bộ cục bộ hiện có, tránh một lần gọi TTS bổ sung không cần thiết.

## Giao thức và bảo mật

| Thành phần | Cổng mặc định | Công dụng |
|---|---|---|
| Backend HTTP | TCP 8000 | REST/media/WS |
| HTTPS gateway | TCP 8443 | REST/media/WSS |
| Raw TCP/TLS | TCP 5000 | Auth/room/chat/control |
| UDP discovery | UDP 5001 | Tìm server LAN |
| Signed UDP sync | UDP 5002 | Playback realtime cho LAN client |

WebSocket gateway chuyển các sự kiện mạng tới TCP hub. CLI đăng nhập qua HTTPS và lấy network ticket riêng. UDP dùng khóa session/counter. Ứng dụng khách có thể yêu cầu lại URL media khi hết hạn.

Chỉ một network replica; queue video nền chưa durable. Bản media phiên bản cũ được giữ để tránh hỏng link đã cấp và dọn khi xóa video; cần quản lý quota/storage khi vận hành lâu dài. Không tuyên bố Internet-production ready.

## Test và tài liệu

```powershell
cd backend
.venv/Scripts/python.exe -B -m pytest tests/ -q -p no:cacheprovider
cd ../apps/desktop-javafx
.\mvnw.cmd package
```

- [Cấu trúc và ranh giới các module](docs/architecture/03_System_Architecture.md)
- [Triển khai backend và gateway](docs/10_Deployment.md)
- [API Python](docs/07_HTTPS_API.md)
- [Kiểm thử và kết quả refactor](docs/09_Testing.md)
- [LAN client](apps/lan-client/README.md)

Các tài liệu lịch sử của bản web nằm trong [docs/plans](docs/plans/) và [docs/reports](docs/reports/).
