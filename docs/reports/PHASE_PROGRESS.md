# Nhật ký Phase 0–12 — PolyVoice AI

Nhật ký lịch sử của phiên bản web. [Kiến trúc hiện tại](../architecture/03_System_Architecture.md)

Cập nhật: 02/10/2026. Theo yêu cầu mới, triển khai liên tục tất cả phase và ghi kết quả tại đây, không dừng để xin xác nhận sau mỗi phase.

**Kết luận:** Đã triển khai phạm vi mã nguồn/tài liệu của Phase 0–12. Kiểm thử cục bộ đã qua; nghiệm thu triển khai thực tế chưa hoàn tất. “Hoàn tất triển khai” không có nghĩa mọi kiểm tra trên ba máy, Docker hoặc LLM thật đã PASS. Xem [TESTING_REPORT.md](TESTING_REPORT.md) và [DEMO_GUIDE.md](DEMO_GUIDE.md).

Giữ kiến trúc React/FastAPI/PostgreSQL, các chỉnh sửa có sẵn của người dùng và quy tắc một ngôn ngữ đích mỗi lượt xử lý. Không commit/push, không thay database thật, không đưa khóa vào Git.

## Phase 0 — Đọc và phân tích project

Trạng thái: Hoàn tất.

- Đọc kiến trúc, API, dữ liệu, pipeline, UI và yêu cầu đính kèm; lập bản đồ tái sử dụng, phần thiếu, giao thức và kế hoạch.
- File: `PROJECT_ANALYSIS.md`, `docs/superpowers/plans/2026-10-02-polyvoice-all-phases.md`.
- Kiểm chứng: kiểm tra mã nguồn/build nền; Python hệ thống hỏng đã được xử lý bằng runtime đi kèm và môi trường `backend/.venv`.

## Phase 1 — Ổn định hệ thống video/phụ đề

Trạng thái: Hoàn tất triển khai và kiểm thử cục bộ.

- Giữ upload/library/player/audio switching; thêm bộ đọc WebVTT, hai bộ chọn phụ đề độc lập, overlay theo timestamp và fullscreen chứa cả phụ đề.
- File: `frontend/src/utils/subtitles.ts`, `components/video/VideoPlayer.tsx`, `SubtitleLanguageSelector.tsx`, `pages/VideoPlayerPage.tsx`.
- Kiểm chứng: parser/cue tests, build/lint, FFmpeg và API regression PASS; trình duyệt hiển thị đồng thời tiếng Nhật/Việt trên video tổng hợp dành riêng cho QA.
- Xem ảnh `docs/screenshots/dual-subtitles.jpg`; nội dung ảnh không phải kết quả AI thật.

## Phase 2 — Pipeline AI và hiệu chỉnh transcript

Trạng thái: Hoàn tất triển khai; kiểm thử dịch/TTS thật phạm vi nhỏ PASS.

- Giữ Whisper → Azure Translator → Azure Speech → FFmpeg; thêm hiệu chỉnh tùy chọn trước xuất phụ đề/dịch qua `SUBTITLE_CORRECTION_ENABLED`.
- Lưu `corrected_text` riêng, giữ văn bản nhận dạng/timestamp. Hiệu chỉnh thủ công cập nhật phụ đề nguồn; tái tạo bản dịch/lồng tiếng dùng transcript đã sửa, không chạy lại STT.
- File: `backend/app/ai/`, `api/v1/endpoints/ai.py`, `services/dubbing/`, `services/processing_service.py`, `models/transcript.py`, migration `f1a7b4c2d9e0`.
- Bản tái tạo dùng đường dẫn phiên bản riêng; chỉ thay rows sau khi TTS/FFmpeg thành công. Thất bại giữ rows và bytes của bản dịch/lồng tiếng trước; file phiên bản cũ còn tồn tại để link đã cấp không hỏng và được dọn khi xóa video.
- Kiểm chứng: correction ordering và regeneration-failure preservation tests PASS. Một lượt Azure thật English → Vietnamese → WAV đã qua; chưa nghiệm thu toàn bộ STT/cloud workflow trên video người dùng.

## Phase 3 — AI Video Assistant

Trạng thái: Hoàn tất triển khai; kiểm thử hợp đồng PASS; LLM thật NOT RUN.

- Provider HTTP tương thích JSON Chat Completions, cấu hình qua môi trường, timeout và giới hạn context; chia transcript dài thành phần nhỏ.
- Summary/topics/keywords và lịch sử Q&A lưu DB. Chỉ dùng transcript; kiểm tra segment ID/citation/timestamp, từ chối câu trả lời không có chứng cứ.
- File: `backend/app/ai/provider.py`, `service.py`, AI models/schemas/endpoints; `frontend/src/api/ai.ts`, `components/ai/VideoAssistant.tsx`.
- Kiểm chứng: cấu trúc sai, citation giả, transcript rỗng, quyền sở hữu và cấu hình thiếu đều có test. Không dùng provider giả trong ứng dụng; stub chỉ trong test. Chưa có cấu hình LLM thật.

## Phase 4 — TCP client-server đa client

Trạng thái: Hoàn tất triển khai và loopback integration.

- Server asyncio, JSON UTF-8 prefix độ dài 4 byte, frame tối đa 1 MiB; AUTH/LOGIN, CREATE/JOIN/LEAVE, CHAT, VIDEO/SUBTITLE_SELECTED, PING/LOGOUT.
- Ticket mạng tách scope JWT và hết hạn ngắn; timeout auth/idle/send, khóa ghi theo client, cleanup toàn bộ kết nối.
- Browser WebSocket là gateway vào chính TCP hub, không có phòng độc lập hoặc raw socket giả trong browser.
- File: `backend/app/network/protocol.py`, `tcp_server.py`, `application.py`, `network_server.py`, `lan-client/polyvoice_client/`.
- Kiểm chứng: framing phân mảnh/gộp, auth, đa kết nối, chat giữa TCP/WebSocket, presence và cleanup PASS.

## Phase 5 — UDP LAN discovery

Trạng thái: Hoàn tất triển khai và kiểm thử giao thức; broadcast nhiều máy NOT RUN.

- Broadcast request/reply, actual advertised IP/TCP/HTTPS/UDP ports/TLS flag; timeout, nhiều kết quả, chọn server và manual-IP fallback.
- File: `backend/app/network/udp_discovery.py`, LAN client và environment/Compose.
- Kiểm chứng: response/probe cục bộ PASS. Manual IP không được coi là bằng chứng broadcast hoạt động qua router/firewall.

## Phase 6 — Watch Together

Trạng thái: Hoàn tất triển khai và kiểm thử cục bộ; drift ba máy NOT RUN.

- Phòng/member/progress lưu DB; host điều khiển video/play/pause/seek, server cấp revision tăng dần.
- UDP REGISTER cho client thụ động, HMAC khóa riêng từng TCP session, endpoint binding, expiry/freshness/counter/replay checks. Không gửi JWT trong UDP.
- Browser nhận snapshot/events qua gateway TCP; chống vòng phản hồi, bỏ revision cũ, sửa lệch vượt 0,75s và host gửi vị trí định kỳ.
- File: room models/service/API, `udp_sync.py`, migration `a2b8c5d3e1f4`, `WatchRoomPage.tsx`, `playbackSync.ts`.
- Kiểm chứng: TCP + UDP client thật trên loopback và hai tài khoản browser PASS; khi dừng đo 12,378607s/12,645499s (lệch 0,267s), khi tua cả hai về 1s. Đây là hai tab cùng máy, không phải kết quả LAN ba máy.

## Phase 7 — Room chat và chia sẻ phụ đề

Trạng thái: Hoàn tất triển khai và kiểm thử cục bộ.

- Tin nhắn bền vững với tên/thời gian, nạp lại 200 tin gần nhất, tránh trùng và hiển thị online từ session thật.
- Phụ đề kép trong phòng; host chia sẻ lựa chọn chính/phụ qua TCP, lưu snapshot để reconnect; guest có thể theo host hoặc chọn riêng.
- Mất kết nối không thu hồi membership; presence chỉ offline khi kết nối cuối cùng của cùng user rời.
- File: `chat_message.py`, `room_service.py`, `application.py`, `WatchRoomPage.tsx`, `roomSubtitles.ts`.
- Kiểm chứng: authorization, persistence, mixed-transport chat, browser guest → host và phụ đề chung PASS.

## Phase 8 — HTTPS/REST và bảo mật

Trạng thái: Hoàn tất mã/config; TLS loopback PASS; deploy/certificate trust NOT RUN.

- HTTPS Nginx 8443, raw TCP TLS tùy chọn; xác minh CA/SAN cho LAN client và gateway nội bộ, không có bypass chứng chỉ.
- WebSocket auth ở frame đầu, kiểm tra Origin, scope ticket riêng; secret/CORS production validators.
- Media có URL HMAC hết hạn, chặn unsigned/private paths, hỗ trợ Range; guest chỉ xem video đã chọn trong phòng có membership.
- File: `deploy/nginx/https.conf`, `docker-compose.https.yml`, `network/tls.py`, `services/media_access.py`, security/config/media helpers.
- Kiểm chứng: TLS AUTH và WS → TCP TLS với SAN `DNS:network`, unsigned/tamper/expired media, Range 206 và cross-user tests PASS; YAML parse PASS. Docker không có trên máy nên không nhận là deploy PASS.

## Phase 9 — UI/UX

Trạng thái: Hoàn tất triển khai; kiểm tra desktop cục bộ PASS.

- Home, Profile, Rooms/WatchRoom, AI panel, Network Status, navigation responsive; giữ upload/library/result.
- Hiển thị trạng thái từ probe/kết nối thật, clear trạng thái cũ khi lỗi; loading/error/disabled, reconnect/heartbeat và xử lý autoplay.
- File: frontend pages/APIs/components/routes, `Header.tsx`, `vite.config.ts` (WebSocket proxy).
- Kiểm chứng: frontend tests/lint/build PASS; desktop browser guest-owned sharing/chat/playback/dual subtitles và viewport 390×844 kiểm tra trực tiếp, không tràn ngang. Không khẳng định đã kiểm thử mọi thiết bị/điện thoại thật.

## Phase 10 — Kiểm thử

Trạng thái: Hoàn tất vòng local; nghiệm thu bên ngoài còn mở.

- Backend: **71 passed, 1 skipped, 11 subtests passed**. Live Azure opt-in: **1 passed** riêng.
- Frontend: **4 passed**, lint và production build PASS, 1.869 modules.
- Python compile, migration graph một head `a2b8c5d3e1f4`, Compose YAML và diff whitespace checks.
- File: `backend/tests/`, frontend logic tests, `TESTING_REPORT.md`, ảnh QA.
- Còn mở: Docker/PostgreSQL migration thực tế, LLM thật, pipeline STT/cloud toàn lượt, chứng chỉ tin cậy và broadcast/drift trên PC A/B/C.

## Phase 11 — Tài liệu

Trạng thái: Hoàn tất.

- Mười chương `docs/01_Project_Overview.md` đến `10_Deployment.md`; Mermaid overview/client-server/use case/activity/sequence/ERD/TCP/UDP/AI/watch-sync.
- API, frame/datagram contracts, security, migration, cấu hình, test và vận hành; README được sửa định dạng và đồng bộ với code.
- Kiểm chứng: đối chiếu tên file/route/port với code; sơ đồ nguồn hiện diện, không coi việc tồn tại Mermaid là đã render nghiệm thu ở mọi trình đọc.

## Phase 12 — Demo mode/handoff

Trạng thái: Chuẩn bị xong mã/tài liệu; rehearsal ba máy còn chờ.

- `DEMO_GUIDE.md` có startup HTTP/HTTPS, SAN certificate, interactive HTTPS login, manual-IP TLS flags, TCP chat/UDP playback, Watch Room, AI, failure và bảng evidence.
- Bộ fixture riêng cho browser QA dùng video tổng hợp và SQLite tạm; không thay DB/video thật hoặc tạo AI giả.
- Mọi gate ngoài môi trường được ghi rõ trong báo cáo. Không đưa project lên Internet, không thay firewall/trust store, không tạo PR/commit.

## Cách chạy/test theo nhóm phase

Chạy lệnh pytest từ backend bằng `.venv/Scripts/python.exe -m pytest <files> -q -p no:cacheprovider`; Node/npm từ frontend. Startup và cấu hình theo README/DEMO_GUIDE, không áp dụng migration vào DB thật nếu chưa backup.

| Phase | Files/lệnh kiểm tra |
|---|---|
| 0–1 | `tests/test_api.py tests/test_media_pipeline_e2e.py`; `node --test src/utils/subtitles.test.ts`; `npm run lint`, `npm run build`; mở player chọn hai phụ đề |
| 2 | `tests/test_pipeline.py tests/test_media_pipeline_e2e.py tests/test_processing_service.py tests/test_ai_api.py`; cấu hình Azure/optional LLM và chạy video hoặc regenerate |
| 3 | `tests/test_ai_service.py tests/test_ai_api.py`; cấu hình LLM rồi tạo summary/ask trên video có transcript |
| 4 | `tests/test_network_protocol.py tests/test_network_transport.py tests/test_network_rooms_integration.py`; `python network_server.py` và CLI theo DEMO_GUIDE |
| 5–6 | `tests/test_udp_session_sync.py tests/test_network_protocol.py tests/test_room_service.py tests/test_network_rooms_integration.py`; `node --test src/network/playbackSync.test.ts`; JOIN hai tài khoản và play/pause/seek |
| 7 | `tests/test_room_api.py tests/test_room_service.py tests/test_network_rooms_integration.py`; `node --test src/network/roomSubtitles.test.ts`; chat/chọn phụ đề/reload guest |
| 8 | `tests/test_security_config.py tests/test_media_access.py tests/test_network_tls.py tests/test_network_rooms_integration.py`; secure startup/SAN/trust theo DEMO_GUIDE |
| 9 | `npm run lint`, `npm run build`; duyệt Home/Profile/Upload/Library/Player/Room/Network, ảnh desktop/mobile trong docs/screenshots |
| 10 | Full suite và live opt-in theo TESTING_REPORT, docs/09_Testing.md |
| 11 | Đọc mười chương docs bằng trình hỗ trợ Mermaid; kiểm tra route/ports; 10 Mermaid source diagrams hiện diện |
| 12 | Thực hiện từng bước DEMO_GUIDE trên PC A/B/C; cập nhật evidence/PASS/FAIL, không tự đổi NOT RUN thành PASS |

## Sửa lỗi STT sau handoff — 02/10/2026

- Ảnh ban đầu: `metadata_errors` với faster-whisper 1.2.1 / PyAV 19. Sau khi hạ PyAV, `.venv` thực tế là 18.0.0; WAV decoder thật đã PASS. Ghim `av>=11,<19` trong requirements để tránh tái cài bản không tương thích.
- Truy vấn chỉ đọc DB native xác nhận lỗi gần nhất lúc 15:40:02 +07:00 là thiếu `cublas64_12.dll`, không còn `metadata_errors`. Cấu hình native: model small / cuda / float16; GPU RTX 3050 Ti, chưa có gói NVIDIA trong `.venv`.
- Cài trong `.venv`: cuBLAS 12.9.2.10, cuDNN 9.27.0.42, NVRTC 12.9.86. Ràng buộc cuDNN `>=9,<10` trong requirements-gpu; giữ nguyên lựa chọn GPU và file `.env`.
- Kiểm chứng: WAV decoder thật (16.000 samples, float32, giá trị 0,25); GPU STT thật trên 10 giây đầu của video lỗi trả 2 segments, ngôn ngữ vi. Không in transcript, không cập nhật DB hoặc chạy lại dịch/TTS có tính phí.
- Full backend lần cuối: 72 passed, 1 skipped, 11 subtests passed. Vòng đầu có timeout teardown test phòng xem; chạy lại toàn bộ PASS, không sửa logic mạng trong lượt này. `pip check`, compile và diff check PASS.
- Có cả Docker và native đang chạy. Docker kiểm tra chỉ đọc: PyAV 18.1.0 / CPU int8, WAV decoder PASS, DB Docker không có video FAILED; không rebuild/restart container hoặc áp migration. Không coi kiểm tra này là nghiệm thu toàn deployment Phase 0–12.
- Backend native đang mở phải dừng/khởi động lại để nạp DLL mới; trang FAILED lưu lỗi cũ, cần lượt xử lý mới. Hướng dẫn thêm tại README. Chưa xác nhận pipeline đầy đủ trên video người dùng sau restart.

## Sửa lỗi dịch tiếng Trung / tăng tốc sau handoff — 02/10/2026

Trạng thái: Hoàn tất bản sửa và kiểm chứng cục bộ; video thật chưa xử lý lại.

- Nguyên nhân mới xác nhận từ DB: Azure Translator Bad Gateway/upstream protocol error, sau khi đã lưu 119 đoạn lời nói; không phải Whisper. Chi tiết lỗi target được hiển thị thay thông báo chung; FAILED không hiển thị hoàn tất 100%.
- Thử lại nhanh từ transcript lưu giữ nguyên model/voice/corrected text, bỏ extraction/STT. API thêm reuse_transcript và can_resume, vẫn kiểm tra ownership và xung đột job.
- Tắt retry lồng nhau trong SDK Translator; mặc định 3 application attempts/batch, socket connect/read timeout 5/20 giây. PCM WAV đọc header; overrun giọng nhẹ dùng time-fit hiện có, tránh thêm lần gọi Azure Speech.
- Kiểm chứng: SDK với HTTP loopback phục hồi 502, 503 giảm wire requests 12 → 3, read-timeout retry; cached retry API, media validation và atomic regeneration PASS. 30 WAV duration reads giảm 1,2261s → 0,0159s, chỉ là benchmark thành phần. Fixture TTS overrun giảm 3 → 2 synthesis calls.
- Full backend 83 passed, 2 skipped, 11 subtests; frontend 8 tests/lint/build PASS. Live Azure 2 smoke PASS: có vi → zh-Hans và Xiaoxiao thật. Browser QA kiểm tra retry rejection vẫn hiện qua GET, lần sau dùng transcript hoàn tất; không thay dữ liệu người dùng. Rà soát độc lập lại không còn lỗi ưu tiên cao trong phạm vi sửa.
- File chính: config/azure_translator, process endpoint/schema/service, pipeline/target processing/FFmpeg, frontend ProcessingPage/API/types/utils, regression tests, env templates và README/TESTING_REPORT/docs 07/09.
- Bước dùng bản sửa: restart backend/frontend đang dùng, tải lại trang tiến trình video cũ và bấm Thử lại nhanh. Không cần upload lại hoặc migration ở lượt này. Chưa đo tốc độ toàn video sau sửa; outage Azure vẫn có thể xảy ra. Các gate Phase 10/12 bên ngoài giữ nguyên.

## Chuyển Translator sang API v3 sau lỗi tái diễn — 02/10/2026

Trạng thái: Hoàn tất đổi dependency và kiểm chứng API v3; chưa xử lý lại video thật.

- Câu ngắn dịch được nhưng lô 119 đoạn mẫu qua SDK 2.0.0/API 2026-06-06 bị 502 (13,103s); cùng lô REST v3 trả 200 đủ outputs (1,429s). Không có bằng chứng hết quota; không biết số quota còn lại trong Portal. Không gửi transcript riêng tư để thử lại.
- Theo đồng ý của người dùng, ghim azure-ai-translation-text==1.0.1 và cài vào native .venv. Giữ khóa/region, retry một lớp, timeout và fast retry. SDK chọn v3 mặc định; không truyền api_version vì constructor public 1.0.1 bị duplicate kwargs, không sửa package nội bộ.
- Test mới real HTTP/production constructor bảo vệ v3 query/list body/119 outputs, RED → GREEN. Live ba ca PASS: lô mẫu 119 đoạn / 8.113 ký tự hoàn tất bước dịch trong 0,544s, hai ca translation/TTS nhỏ vẫn PASS. Đây không phải thời gian toàn video hoặc chứng nhận mọi outage đã hết.
- Full backend 84 passed, 3 skipped, 11 subtests; frontend 8 tests/lint/build PASS; compile/pip check/diff PASS. Reviewer độc lập không có finding trong phạm vi pin/API contract.
- Files: backend/requirements.txt, azure_translator.py, test_translation_resilience.py, test_live_azure.py; README, TESTING_REPORT, docs/09_Testing và nhật ký này. Không migration, không .env changes hoặc video/job DB writes.
- Người dùng dừng/chạy lại backend native, tải lại trang video lỗi rồi bấm Thử lại nhanh; không upload lại. Docker phải rebuild để nhận pin; gate runtime hiện chưa nghiệm thu. Hướng dẫn restart tại README.

