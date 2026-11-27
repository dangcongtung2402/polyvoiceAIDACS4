# Kiểm chứng Desktop Studio · 17/11/2026

## Kết quả thực thi

| Kiểm tra | Kết quả |
|---|---|
| Backend, toàn bộ `tests/`, bật `POLYVOICE_RUN_STUDIO_SMOKE=1` | **127 passed, 3 skipped; 56 subtests passed** |
| JavaFX `mvnw.cmd -q package` trên JDK 17 | Thành công |
| Docker Compose Studio `config --quiet` | Hợp lệ |
| `git diff --check` | Không có lỗi whitespace |
| JavaFX mở FXML và kiểm tra giao diện bằng computer-use | Dashboard, form đăng nhập/nhập nguồn, Phòng Xem Chung hiển thị được |

Bộ test đầy đủ chạy khoảng 24 giây trên môi trường kiểm tra. Ba test Azure live không chạy vì `POLYVOICE_RUN_LIVE` không bật. Có một cảnh báo deprecation của Starlette về `httpx` trong TestClient, không phải lỗi chức năng.

## Các luồng được kiểm chứng

- Launcher `studio_server.py` chạy thật với SQLite tạm trên TCP 8000, TCP 8765 và UDP 41234. Không dùng hay thay đổi CSDL tài khoản/video hiện có.
- Hai tài khoản demo đăng nhập JWT, thống kê chỉ chứa video của chủ tài khoản. Production chặn demo accounts và secret mẫu.
- Hai WebSocket client đã xác thực nhận và gửi Play/Pause/Seek/Chat qua listener 8765; server cấp sequence và kiểm tra tư cách thành viên.
- UDP discovery trả phòng đang ACTIVE và mã PIN 6 ký tự.
- Thành viên phòng lấy signed URL, HTTP Range trả 206 với đúng số byte. Bỏ chữ ký trả 403; người không sở hữu không đọc được transcript riêng qua API video.
- Giả lập lỗi bước 3 giữ transcript; resume dùng lại STT/audio đã tách. Các callback nội bộ từ chối access token thông thường hoặc capability sai job.
- TTS xử lý đồng thời có giới hạn; nếu một đoạn thất bại, đoạn thành công đang chạy vẫn được lưu checkpoint trước khi báo lỗi. Resume không gọi lại đoạn đã hợp lệ.
- Transcript hiệu chỉnh làm mất hiệu lực bản dịch cũ nhưng giữ STT. Video artifact hỏng được mux lại mà không lặp STT/dịch/TTS.
- FFmpeg thật tạo video `_dubbed.mp4`, SRT dấu phẩy, WebVTT header/dấu chấm; chuẩn hóa nguồn MKV thành luồng MP4 H.264/yuv420p/AAC cho JavaFX. Đoạn TTS vượt nhiều lần thời lượng được khớp timeline bằng chuỗi atempo.
- JavaScript của Code node được chạy bằng Node để kiểm tra UUID, thời lượng, ngôn ngữ, capability, TRANSID/TIMESTAMP và việc bỏ callback URL không được tin cậy. Kiểm tra graph có đúng 7 node, một đường tới response 200 và maxTries=3.
- Các kiểm thử cũ về URL YouTube, signed media, translation retry, AI evidence, network TLS/TCP/UDP và migration tiếp tục chạy trong bộ kiểm thử đầy đủ.

## Phạm vi chưa kiểm chứng trực tiếp

Docker Desktop có CLI nhưng daemon chưa chạy trong phiên kiểm tra. **Chưa import/execute workflow trên n8n engine thật**; HTTP điều phối trong kiểm thử pipeline dùng transport fixture qua callback REST thật. Không gọi Azure/LLM hoặc tải model Whisper mới trong lần kiểm chứng này.

Hai peer mạng được kiểm tra trên loopback của cùng máy. Giao diện JavaFX đã được mở và quan sát, nhưng chưa kiểm tra đồng thời hai Desktop trên hai máy LAN, chất lượng nhận dạng/dịch/giọng trên video thực, hoặc đồng bộ nghe nhìn trong mạng có jitter. Cần thực hiện kịch bản trong [STUDIO_SETUP.md](../STUDIO_SETUP.md) sau khi khởi động Docker/n8n và điền provider keys.

## Lệnh tái hiện

```powershell
Set-Location backend
$env:POLYVOICE_RUN_STUDIO_SMOKE = '1'
./.venv/Scripts/python.exe -u -B -m pytest tests/ -q -p no:cacheprovider --tb=short
Remove-Item Env:POLYVOICE_RUN_STUDIO_SMOKE
Set-Location ../apps/desktop-javafx
./mvnw.cmd -q package
Set-Location ../..
docker compose -f docker-compose.studio.yml config --quiet
git diff --check
```

Smoke test kiểm tra cổng trống trước khi khởi động và bỏ qua nếu dịch vụ khác đã dùng cổng; khi đó cần chạy lại sau khi chủ dịch vụ giải phóng cổng. Trên sandbox Windows chặn socket loopback, asyncio/Java HttpClient có thể treo hoặc báo lỗi tạo loopback; các kiểm thử mạng trong phiên này được chạy ngoài sandbox với quyền đã được cấp.
