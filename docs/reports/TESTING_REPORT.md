# Báo cáo kiểm thử PolyVoice AI

Kết quả lịch sử của phiên bản web. [Kiểm thử JavaFX và backend sau refactor](../09_Testing.md)

Ngày cập nhật gần nhất: 04/10/2026. Môi trường: Windows, Node 24, Python 3.12 trong `backend/.venv`, FFmpeg/ffprobe. Tất cả kết quả dưới đây là kết quả đã chạy, không phải kỳ vọng.

## Kết quả tự động

| Nhóm | Lệnh/phạm vi | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| Backend | Từ backend: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` | 115 passed, 3 skipped, 54 subtests passed; vòng 04/10: 15,26s | PASS |
| Azure thật, chạy riêng | `POLYVOICE_RUN_LIVE=1`, test_live_azure.py | 3 passed; 6,97s; lô 119 đoạn / 8.113 ký tự qua API v3 (0,544s), English → Vietnamese và Vietnamese → zh-Hans, Xiaoxiao thật, WAV kiểm tra bằng FFmpeg | PASS |
| Frontend logic | `node --test src/network/*.test.ts src/rooms/*.test.ts src/utils/*.test.ts` | 18 passed | PASS |
| Lint | `npm run lint` | Exit 0 | PASS |
| Production build | `npm run build` | 1.870 modules; bundle tạo thành công | PASS |
| Python compile | `python -m compileall -q app network_server.py` | Exit 0 | PASS |
| Alembic graph | `python -m alembic heads` | Một head: e8f4c6a1b3d2 | PASS |
| Compose YAML | Parse hai file bằng PyYAML | Cả hai parse thành công | PASS |
| Docker/Compose runtime | Build/up/config thực tế của bản sửa hiện tại | Chưa rebuild/up; kiểm tra decoder container riêng không thay thế gate này | NOT RUN |
| Watch Room migration | SQLite fixture chứa dữ liệu legacy, upgrade → downgrade → upgrade | Giữ nguyên room/member/chat; chuẩn hóa ACTIVE và trường lifecycle | PASS |
| PostgreSQL migrations thực tế | upgrade head trên DB deployment | Chưa chạy trên database deployment thật | NOT RUN |

Suite mặc định skip ba test Azure có tính phí; chạy opt-in riêng đã PASS. Ban đầu sandbox chặn Azure bằng WinError 10013; chạy lại với quyền mạng được duyệt đã thành công. Không in API keys/token vào báo cáo. Một cảnh báo không làm fail: Starlette TestClient báo deprecation cho bridge httpx hiện tại.

## Ma trận hành vi cục bộ

| ID | Input/ca kiểm thử | Expected | Actual | Trạng thái |
|---|---|---|---|---|
| VIDEO-01 | Upload sai MIME/hỏng, lifecycle và ownership | 422 sai file; cô lập owner/cleanup | API tests xác nhận validation và cleanup | PASS |
| VIDEO-02 | Pipeline tạo timeline audio/video | Playable H.264/AAC và timeline đúng | FFmpeg thật, H.264/AAC playable, duration và output validation | PASS |
| SUB-01 | WebVTT multiline/cue settings/timestamp | Cue/time chính xác | Parser và active-cue tests | PASS |
| SUB-02 | Hai phụ đề trong player/phòng | Hai dòng đồng bộ, không tràn ngang | Browser Nhật + Việt, desktop và viewport 390px | PASS local |
| AI-01 | Không có cấu hình/rỗng/sai cấu trúc | Error rõ, không fake output | Error thật, không tạo nội dung giả | PASS |
| AI-02 | Summary/Q&A/correction contracts | JSON đúng và evidence hợp lệ | Test provider riêng, citation/segment ID/timestamp được validate | PASS contract |
| AI-03 | Correction trước source export/translation | Raw giữ nguyên; downstream dùng corrected text | Pipeline test giữ raw text và truyền corrected_text | PASS |
| AI-04 | Tái tạo thất bại ở TTS | Bản hoàn tất trước không bị mất | Rows và bytes bản dịch/subtitle/dub trước vẫn nguyên; staging không được publish | PASS |
| AI-05 | Summary/correction/Q&A với LLM thật | Provider thật tạo nội dung grounded | Chưa cấu hình LLM_API_KEY/MODEL | NOT RUN |
| TCP-01 | Split/coalesced/oversize frames, auth/ping/cleanup | Giải mã an toàn; reject frame/auth sai | Socket loopback thật | PASS |
| TCP-02 | Raw TCP/UDP regression sau khi thêm browser WebSocket trực tiếp | Mô-đun LAN cũ không bị phá | 4 integration tests loopback PASS | PASS |
| ROOM-01 | Guest xem video thuộc host | Chỉ member đọc video được host chọn | Route share chỉ trong membership; endpoint owner vẫn không mở rộng quyền | PASS |
| ROOM-02 | Hai socket cùng user, disconnect/reconnect grace | Chỉ tính một người; socket cuối mới offline; reconnect hủy grace | Registry connection-count và grace-cancel tests PASS | PASS |
| ROOM-03 | Subtitle host/guest | Mỗi trình duyệt chọn riêng, không phát event | Pure tests xác nhận state tách biệt và outbound event luôn null | PASS |
| ROOM-04 | Direct WebSocket auth/playback/chat/host transfer | AUTH frame đầu, host-only, identity server, room isolation | Contract tests PASS; chat lưu DB, late join nhận ROOM_STATE, host transfer đúng | PASS |
| UDP-01 | Discovery response/probe | IP/port đúng server thật | Actual configured service/ports | PASS local |
| UDP-02 | Passive receive và replay protection | Passive nhận; giả/replay/stale bị bỏ | LAN TCP+UDP client thật loopback, HMAC, freshness, endpoint/counter và stale revision | PASS |
| TLS-01 | TCP AUTH qua TLS/trust | CA/name đúng mới AUTH | Cert fixture tạm: untrusted bị từ chối, trusted AUTH_OK | PASS loopback |
| TLS-02 | Browser gateway → TCP TLS | SAN network được gateway xác minh | WS gateway dùng SAN DNS:network và CA đúng, ROOM_JOINED thành công | PASS loopback |
| SEC-01 | Secret/CORS production | Config thiếu an toàn bị chặn | Default/placeholder/short secret và wildcard bị reject | PASS |
| SEC-02 | Media URL | 403 sai chữ ký/hết hạn; 206 khi Range đúng | unsigned/tampered/expired bị chặn, Range 206, private paths không được cấp link | PASS |

## Kiểm thử trình duyệt lịch sử (trước Watch Room V1 trực tiếp)

Dữ liệu dưới đây thuộc giao thức gateway cũ ngày 02/10 và không được dùng làm bằng chứng nghiệm thu cho Watch Room V1 vừa đổi sang WebSocket trực tiếp. V1 ba phiên đăng nhập/ba máy vẫn **NOT RUN**.

- Host trên 127.0.0.1:5174; guest trên localhost:5174 để tách phiên đăng nhập.
- Host mở video, tạo phòng; guest khác tài khoản join và nhận video/subtitle qua quyền chia sẻ.
- Kết nối TCP qua WebSocket thật, hai người online.
- Guest bấm phát một lần mở khóa autoplay; host play/pause/seek truyền sang guest.
- Khi pause: host 12,378607s, guest 12,645499s, lệch 0,266892s (dưới ngưỡng sửa 0,75s). Đây không phải benchmark/network SLA.
- Seek: cả hai về 1s. Guest chat tới host với tên/thời gian.
- Host tắt/bật phụ đề thứ hai; guest theo lựa chọn host cập nhật. Guest reload nhận lại video, trạng thái paused tại 1s, phụ đề kép, history chat và hai online.
- Bố cục 390×844 kiểm tra trực tiếp; clientWidth = scrollWidth = 385, không có tràn ngang ở phòng xem. Không thay thế kiểm thử điện thoại thật.
- Network Status trong fixture báo HTTP development (TLS Offline đúng thực tế), API/TCP/UDP discovery Online sau probe; UDP sync chỉ hiển thị cổng 5010, không tự coi là Active.

Ảnh chứng cứ (local QA, không phải video dịch bởi AI):

- [Dual subtitles](../screenshots/dual-subtitles.jpg)
- [Host room](../screenshots/watch-room-host.jpg)
- [Guest room](../screenshots/watch-room-guest.jpg)
- [Viewport 390px](../screenshots/watch-room-mobile.jpg)
- [Network probes](../screenshots/network-status.jpg)

## Nghiệm thu bên ngoài còn mở

| Gate | Thiếu bằng chứng | Trạng thái |
|---|---|---|
| PC B/C broadcast tìm PC A | Ba máy/subnet/router/firewall thật | NOT RUN |
| HTTPS trust và TCP TLS ngoài máy | Cert có SAN LAN IP/hostname, trust store trên PC B/C, Docker runtime | NOT RUN |
| Play/pause/seek/drift ba máy | Đo trên mạng thật, ghi IP/browser/latency/video | PARTIAL — local PASS |
| Mixed browser/raw TCP chat nhiều PC | Local hub đã PASS; đường mạng deployment chưa chạy | PARTIAL |
| STT → correction → translate → TTS trên video thật | Azure smoke đã PASS; chưa chạy toàn lượt với Whisper và LLM thật | PARTIAL |
| Live LLM grounded summary/Q&A | Provider credentials/model chưa có | NOT RUN |
| Docker build/start/migrations/health | Chưa rebuild/start và chạy migrations của bản sửa hiện tại | NOT RUN |

## Rà soát và kết luận

Rà soát độc lập cuối không còn lỗi mức nghiêm trọng/cao trong các phần đã sửa; focused regression 24 tests + 3 subtests PASS. Đã sửa destructive regeneration, mixed-transport room delivery, guest-video authorization, replay/auth, dual/shared subtitles, reconnect metadata và internal TLS name.

Mã/tài liệu sẵn sàng cho rehearsal có kiểm soát; chưa chứng nhận production hoặc nghiệm thu ba máy. Rủi ro vận hành ghi trong chương deployment: phiên bản media cũ chiếm storage tới khi xóa video, queue nền chưa durable, một network replica, media URLs hết hạn và chưa có threat review/rate limiting cho Internet. Thực hiện các gate trên theo DEMO_GUIDE.md và ghi kết quả mới tại đây.

## Bổ sung kiểm chứng lỗi Whisper — 02/10/2026

- Regression `test_installed_whisper_decoder_reads_pcm_wav_without_metadata_api_error`: chạy decoder PyAV/faster-whisper thật trên WAV mono 16 kHz; không mock decoder, không tải model. 16.000 samples float32, giá trị 0,25: PASS với PyAV 18.0.0 native; smoke riêng trong container PyAV 18.1.0 cũng PASS.
- Lỗi mới nhất ở DB native là thiếu cuBLAS DLL khi bật CUDA. Cài thư viện NVIDIA vào đúng `.venv`, `pip check`: No broken requirements found.
- GPU smoke: dùng FFmpeg trích 10 giây từ video lỗi vào thư mục tạm, gọi TranscriptionService thật với model small đã cache, cuda/float16, không tải model mới. Kết quả: vi, 2 segments, không gặp metadata/CUDA DLL error. Không in nội dung transcript; không sửa video/job hoặc gọi dịch/TTS.
- Vòng full suite đầu: 71 passed, 1 skipped, 1 timeout ở teardown test WebSocket/TCP. Vòng toàn bộ tiếp theo: 72 passed, 1 skipped, 11 subtests passed, 15,20s. Không thay mã network để che timeout.
- Python compile và diff check PASS. Bộ test frontend không chạy lại vì chỉ sửa requirements, backend test và tài liệu.
- Docker hiện có ba container db/backend/frontend; chỉ đọc phiên bản/decoder, không build/up/migration, không coi toàn bộ gate deployment đã PASS. Backend native cần restart và xử lý lượt mới; toàn pipeline video sau restart vẫn chưa nghiệm thu.

## Sửa lỗi dịch tiếng Trung và tối ưu — 02/10/2026

- Chỉ đọc PostgreSQL native: video khoảng 8 phút 27 giây đã có 119 transcript segments. Target zh-Hans / zh-CN-XiaoxiaoNeural thất bại do Azure Translator `Bad Gateway`, kèm upstream protocol error; job kéo dài khoảng 85,45 giây rồi dừng trước TTS. Không phải lỗi metadata/CUDA và không phải một benchmark hoàn tất pipeline.
- Test thực HTTP với SDK Azure: một 502 rồi phục hồi gửi 2 requests và PASS; 503 liên tục trước sửa tạo 12 wire requests do SDK/application retries lồng nhau, sau sửa còn 3. Không nói lỗi POST 502 cụ thể đã tạo 12 requests. Read timeout 0,2 giây trong test buộc retry khi server trì hoãn, sau đó phục hồi. Mặc định production kết nối 5 giây/đọc socket 20 giây mỗi attempt; không phải hard deadline toàn job.
- Cached retry API thật với SQLite tạm: bỏ qua extraction/STT, giữ raw/corrected transcript và ghi job mới; thiếu transcript 409, user khác 404. Frontend hiển thị lỗi target, nút thử lại, can_resume và điều chỉnh trường hợp legacy FAILED 100%.
- WAV PCM benchmark cùng process, 30 lần: ffprobe 1,2261s so với đọc header 0,0159s (khoảng 77 lần ở riêng thao tác này). Không suy ra toàn pipeline nhanh hơn 77 lần. Unsupported WAV vẫn dùng ffprobe; output vẫn được kiểm tra media thật.
- Real FFmpeg fixture với hai đoạn TTS vượt nhẹ: 3 lần synthesis trước sửa → 2 lần sau sửa; timeline hoàn tất 3,1 giây. Dùng ngưỡng đồng bộ tối đa 20% hiện có; overrun lớn vẫn giữ nhánh xử lý trước đó. Bản output thành công trước vẫn được bảo toàn khi regeneration thất bại.
- Browser QA tại 8007/5176, SQLite tạm: legacy FAILED 100% hiển thị 48% cùng lỗi Azure target; POST thử lại lần đầu bị từ chối và lỗi này không bị GET trạng thái xóa; lần hai cached retry hoàn tất 100%, lỗi biến mất và có nút Xem kết quả. Dữ liệu tổng hợp, không phải đầu ra AI của video người dùng. Một lần tải danh sách voice trước khi fixture bổ sung override bị sandbox chặn; fixture hiện vô hiệu hóa cả voice/preview cloud calls.
- Rà soát độc lập phát hiện lỗi thông báo POST bị polling xóa; đã sửa state riêng, thêm regression và kiểm tra lại 4/4 focused frontend tests. Reviewer xác nhận không còn vấn đề ưu tiên cao trong bản sửa giới hạn này. TDD cho retry HTTP, cached retry, WAV duration, TTS overrun và UI errors có vòng RED → GREEN.
- Full suite: 83 passed, 2 skipped, 11 subtests passed; frontend 8 tests/lint/build PASS. Hai Azure smoke thật PASS, gồm ngôn ngữ/giọng video bị lỗi. Không thay .env, không migration, không chạy lại job video thật, không xác nhận tốc độ toàn video hoặc mọi outage Azure đã hết.

## Điều tra lỗi tái diễn và chuyển API v3 — 02/10/2026

- Đọc DB với transaction READ ONLY: cùng video lỗi thêm hai lượt retry lúc 16:56 và 16:57 +07, mỗi lượt khoảng 40 giây và cùng Translator 502; 119 đoạn / 8.113 ký tự vẫn nguyên. Không gửi transcript thật trong bước chẩn đoán; đề nghị gửi lại toàn bộ payload riêng tư bị kiểm soát an toàn chặn, sau đó chỉ dùng văn bản mẫu.
- Cấu hình native: endpoint global Microsoft, region southeastasia, không có HTTP/HTTPS/ALL proxy environment. Khóa hiện chấp nhận yêu cầu nhỏ ở cả SDK và REST v3 (200, metered usage 9 ký tự). Chưa đọc số quota/credit còn lại từ tài khoản Azure; lỗi 502 không chứng minh hết quota. Theo [mã lỗi chính thức](https://learn.microsoft.com/en-us/azure/ai-services/translator/text-translation/reference/status-response-codes), hết free quota có mã 403001.
- Tái hiện trước sửa bằng lô mẫu 119 đoạn / 8.093 ký tự: SDK 2.0.0 gửi API 2026-06-06, HTTP 502 sau 13,103s, không có X-RequestId; cùng lô bằng REST v3 HTTP 200 sau 1,429s, đủ 119 outputs, metered usage 8.093. Câu ngắn từng PASS không đủ để nghiệm thu lô video. Bằng chứng chỉ xác định lỗi trên đường SDK/API mới ở môi trường này, không kết luận toàn bộ dịch vụ Azure hoặc mọi SDK 2.x đều hỏng.
- Người dùng đồng ý chuyển API v3. Ghim azure-ai-translation-text==1.0.1 trong requirements và cài vào đúng native .venv; pip check PASS. Public client của 1.0.1 chọn v3 mặc định; truyền api_version tường minh gây duplicate-argument TypeError từ SDK, nên không dùng tham số này và không sửa site-packages.
- Regression real HTTP/production client: RED khi API gửi 2026-06-06 thay vì 3.0; GREEN sau đổi SDK, kiểm tra from/to, list payload, đủ 119 results. Các ca retry 502/503, socket timeout vẫn PASS (20 focused tests + 3 subtests). Rà soát độc lập xác nhận pin và wire contract, không có finding trong phạm vi đổi API.
- Live kiểm tra lại toàn bộ ba ca opt-in: 3 passed / 6,97s; lô mẫu mới 119 đoạn / 8.113 ký tự qua provider production dịch đủ trong 0,544s. Hai ca nhỏ translation/TTS thật vẫn PASS. Không gửi lời thoại người dùng, không ghi video/job thật, không đo pipeline đầy đủ và không suy ra một cam kết latency từ lần đo này.
- Full backend 84 passed, 3 skipped, 11 subtests passed / 12,54s; frontend 8 tests/lint/build, compile, pip check và diff check PASS. Frontend không thay đổi trong lượt chuyển API. Backend đang chạy cần restart để nạp dependency mới; Docker chưa rebuild. Các gate nghiệm thu bên ngoài vẫn mở.
