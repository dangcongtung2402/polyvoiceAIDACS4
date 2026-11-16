# Hướng dẫn demo PolyVoice AI — Phase 12

Tài liệu lưu trữ cho bản web Phase 12. Xem [hướng dẫn chạy JavaFX](apps/desktop-javafx/README.md) và [triển khai backend](docs/10_Deployment.md) cho cấu hình hiện tại.

Phạm vi: mã và kịch bản đã chuẩn bị; rehearsal ba máy chưa được thực hiện. Xem TESTING_REPORT.md để phân biệt PASS local và gate ngoài môi trường.

## 1. Chuẩn bị PC A/B/C

- PC A: Docker Desktop/Compose, repo và storage/database đã backup.
- PC B: tài khoản host, trình duyệt; Python 3.12+ nếu dùng LAN client.
- PC C: tài khoản guest khác host, trình duyệt; cùng subnet LAN.
- Chọn video có tiếng nói ngắn, ít nhiễu để demo; không dùng video QA tổng hợp để chứng minh STT/AI.
- Điền Azure Translator/Speech thật và LLM thật trong môi trường. Chi phí gọi cloud có thể phát sinh.

Từ thư mục project trên PC A, chỉ copy khi chưa có cấu hình:

```powershell
if (-not (Test-Path .env.docker)) { Copy-Item .env.example .env.docker }
```

Điền POSTGRES_PASSWORD và SECRET_KEY riêng, random tối thiểu 32 ký tự (hex thuận tiện cho database URL). Không commit .env.docker, cert/private key, JWT/ticket. NETWORK_ADVERTISED_HOST là IP LAN của PC A; CORS_ORIGINS phải gồm chính xác origin trình duyệt, ví dụ https://192.168.1.10:8443. APP_ENV=production cho secure demo. LLM_BASE_URL/MODEL phải tương thích hợp đồng JSON; bật SUBTITLE_CORRECTION_ENABLED=true chỉ khi LLM đã hoạt động.

## 2. Chạy HTTP development

Chỉ dùng trên LAN phát triển tin cậy, không trình bày đây là kết nối được mã hóa:

```powershell
docker compose --env-file .env.docker up --build -d
docker compose --env-file .env.docker ps
```

Backend entrypoint tự chạy migration một lần trước health ready; network chờ backend. Nếu cần kiểm tra:

```powershell
docker compose --env-file .env.docker exec backend alembic current
docker compose --env-file .env.docker logs --tail 100 backend network
```

Mở http://PC_A_IP:5173. Không xóa volume database để “sửa” migration/password; dữ liệu cũ phải backup và thay password có kiểm soát.

## 3. HTTPS và TCP TLS

Ưu tiên certificate của CA tin cậy. Demo tự ký cần SAN cho **IP LAN/hostname dùng từ PC B/C**, **localhost**, và **network** (tên xác minh mặc định của gateway nội bộ Compose). Chứng chỉ chỉ có localhost hoặc CN không đủ.

Ví dụ PowerShell; thay IP thực tế trước khi chạy, không ghi đè chứng chỉ đang sử dụng:

```powershell
$polyvoiceLanIp = '192.168.1.10'
New-Item -ItemType Directory -Force deploy/certs
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -keyout deploy/certs/polyvoice.key -out deploy/certs/polyvoice.crt -subj '/CN=PolyVoice LAN Demo' -addext "subjectAltName=DNS:network,DNS:localhost,IP:127.0.0.1,IP:$polyvoiceLanIp"
docker compose --env-file .env.docker -f docker-compose.yml -f docker-compose.https.yml up --build -d
```

Nếu Windows không có openssl trong PATH, dùng bản từ cài đặt Git như C:/Program Files/Git/usr/bin/openssl.exe. Các dấu xuống dòng trong ví dụ không phải command continuation.

Overlay bật HTTPS 8443 và TCP TLS 5000, mount certificate read-only; gateway API → TCP xác minh CA và NETWORK_TLS_SERVER_NAME (default network). Nếu dùng tên khác, set biến này và bảo đảm SAN khớp. TLS test loopback đã PASS; không thay thế nghiệm thu container thật.

PC B/C cần người vận hành tự cài/trust demo certificate phù hợp vào trust store và copy **chỉ** polyvoice.crt làm CA file cho CLI. Không copy private key. Không vượt qua cảnh báo trình duyệt hoặc tắt certificate validation. Mở https://PC_A_IP:8443.

Firewall/subnet: TCP 8443/5000, UDP 5001/5002; HTTP development dùng thêm 5173 nếu cần. Người vận hành quyết định rule giới hạn trusted subnet. Chương docs/10_Deployment.md có fallback cho Docker Desktop chặn UDP broadcast.

## 4. Demo video và AI thật

1. Host đăng nhập, upload video English/Japanese có lời nói.
2. Chọn Vietnamese và giọng Azure hợp lệ; ứng dụng hiện hỗ trợ **một ngôn ngữ đích mỗi lượt**.
3. Theo dõi STT → optional correction → translation → TTS → FFmpeg.
4. Mở kết quả, chuyển audio gốc/lồng tiếng; chọn hai phụ đề và tua để kiểm tra timestamp.
5. “Sửa transcript” giữ raw recognized text, cập nhật corrected_text và source subtitle. Dùng “Tái tạo bản dịch và thuyết minh” để áp dụng vào bản dịch/dub, không chạy lại STT.
6. Tạo summary/topics/keywords; hỏi một nội dung có trong video, kiểm tra timestamp/citation.
7. Hỏi điều không có trong transcript, xác nhận không có câu trả lời bịa chứng cứ.
8. Nếu provider chưa cấu hình/thất bại, ghi error thực tế, không thay bằng nội dung soạn tay.

Ảnh cần ghi: upload, processing, dual subtitles, summary, Q&A có bằng chứng. Live Azure smoke local đã PASS; live LLM và toàn pipeline vẫn cần thực hiện tại demo.

## 5. Watch Room trên PC B/C

1. Host mở video đã xử lý, bấm “Xem cùng nhau”, đặt tên phòng; copy mã 6 ký tự.
2. Guest đăng nhập tài khoản khác trên PC C, nhập mã phòng. Guest không cần sở hữu video.
3. Cả hai thấy kết nối WebSocket trực tiếp và danh sách “Watching Now”.
4. Guest có thể phải bấm phát một lần để mở khóa autoplay/audio.
5. Host play/pause/seek; đo vị trí PC C. Drift đến 0,5 giây được bỏ qua, trên 0,5 giây được hiệu chỉnh và trên 2 giây được seek; host gửi SYNC mỗi 5 giây khi đang phát.
6. Host và guest chọn phụ đề chính/phụ đề thứ hai/Off độc lập; đổi phụ đề trên một máy không được làm máy khác thay đổi.
7. Guest gửi chat; host thấy tên/timestamp. Reload guest: video/snapshot/phụ đề cá nhân/history 50 tin gần nhất phải khôi phục, online count không bị cộng trùng.
8. Host rớt mạng dưới 10 giây rồi vào lại: vẫn là host. Host rời hẳn: quyền host chuyển cho thành viên online lâu nhất; không còn ai thì phòng kết thúc.

Không dùng hai tab cùng account để chứng minh phân quyền hai người. Ảnh local trong docs/screenshots chỉ minh họa browser QA bằng video tổng hợp.

## 6. Discovery, raw TCP và signed UDP

Trên PC B/C, từ `apps/lan-client`, dùng login HTTPS tương tác (mật khẩu không xuất hiện trong command history):

```powershell
python -m polyvoice_client.client --email host@example.com --ca-file C:/certs/polyvoice.crt
```

Discovery thu nhiều server; chọn bằng --server-index 0 hoặc chỉ số in ra. Dùng account guest ở PC C. CLI lấy ticket mạng ngắn hạn qua HTTPS; TCP xác thực rồi cấp session/key riêng cho UDP REGISTER. Không dán ACCESS_TOKEN thông thường vào --token.

Nếu broadcast bị chặn, manual-IP **phải bật TLS** khi dùng overlay:

```powershell
python -m polyvoice_client.client --host 192.168.1.10 --tls --ca-file C:/certs/polyvoice.crt --api-url https://192.168.1.10:8443/api/v1 --email host@example.com
```

Với hostname certificate, thêm --tls-server-name tên-trong-SAN và dùng hostname HTTPS tương ứng. Với certificate ví dụ phía trên, SAN IP đã đủ cho manual-IP. Không coi fallback manual-IP là broadcast PASS.

CLI không phải desktop player; nó hiển thị gói/trạng thái thật, browser là nơi phát video. Để chứng minh chung hub, host CLI và browser dùng cùng tài khoản host/mã phòng:

```text
JOIN_ROOM ROOM_CODE
CHAT Tin nhan tu raw TCP
SUBTITLE_SELECTED vi
PLAY 10
PAUSE 12
SEEK 20
LEAVE_ROOM
quit
```

JOIN/CHAT/SUBTITLE đi TCP; PLAY/PAUSE/SEEK từ CLI đi UDP có HMAC và revision authoritative, đồng thời server đẩy tới browser qua TCP. Host mới được điều khiển/chia sẻ subtitle; guest thử PLAY phải không đổi phòng. Có thể CREATE_ROOM tên-phòng rồi JOIN bằng mã phản hồi; VIDEO_SELECTED UUID phải là video host sở hữu.

Nếu dùng ticket sẵn, lấy POST /api/v1/network/ticket qua authenticated HTTPS ngay trước kết nối và truyền POLYVOICE_NETWORK_TICKET tạm. Không ghi ticket vào ảnh/log/report.

## 7. Demo lỗi có kiểm soát

Chỉ làm trên môi trường demo, không phá dữ liệu thật:

- Mã phòng sai: error rõ ràng, không giả online.
- Guest điều khiển room/video/host subtitle: bị từ chối.
- Mất network service: room disconnected; khởi động lại và chờ reconnect/snapshot.
- LLM không có cấu hình: unavailable, không AI giả.
- TTS/FFmpeg tái tạo thất bại: báo job thất bại, bản tracks/files đã hoàn tất trước vẫn còn.
- Chứng chỉ sai/không trust: CLI/gateway từ chối, không bypass.
- Tắt PC C: online count giảm sau disconnect/idle timeout, membership vẫn dùng được để reconnect.

## 8. Ghi evidence và nghiệm thu

Cập nhật TESTING_REPORT.md: thời gian, IP PC A/B/C, browser/OS, video/duration, Azure regions/LLM model (không keys), certificate SAN/trust, firewall/subnet, discovery results, drift đo được và ảnh/log đã redacted. Đánh PASS/FAIL từng gate theo kết quả thực tế, không theo “expected”.

Không được coi local automated tests hoặc các ảnh video QA tổng hợp là nghiệm thu ba máy/AI thật. Backup DB+storage, kiểm tra migrations/container health trước buổi trình bày.

## 9. Chạy lại bộ browser QA cục bộ

Không cần Docker/DB thật; FFmpeg cần trong PATH. Từ backend:

```powershell
.venv/Scripts/python.exe -m tests.serve_browser_fixture
```

Terminal khác, từ frontend:

```powershell
npm run dev -- --host 127.0.0.1 --port 5174
```

Fixture chỉ bind loopback. Host: host@browser.test tại http://127.0.0.1:5174; guest: guest@browser.test tại http://localhost:5174. Mật khẩu **chỉ dành cho fixture**: UI-test-password-2026. Video/subtitles tổng hợp ghi rõ không phải AI. Ctrl+C dừng fixture và dọn database/media tạm; không dùng fixture làm production hoặc demo khả năng cloud.
