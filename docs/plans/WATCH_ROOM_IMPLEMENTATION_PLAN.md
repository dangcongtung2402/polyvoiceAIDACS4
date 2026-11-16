# PolyVoice AI Watch Room Implementation Plan

Historical web-phase plan. [Current architecture](../architecture/03_System_Architecture.md)

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thiện mô-đun Watch Room trên dự án PolyVoice AI hiện có để nhiều người dùng đã đăng nhập xem cùng một video, đồng bộ Play/Pause/Seek, chat thời gian thực, chọn phụ đề cá nhân và xem danh sách người đang online.

**Architecture:** Tái sử dụng `Video`, `VideoService.result_response()`, `VideoPlayer`, luồng xác thực JWT và các subtitle track hiện có. REST quản lý vòng đời phòng và dữ liệu bền vững; WebSocket FastAPI trực tiếp quản lý playback/chat/presence trong một backend replica, PostgreSQL lưu phòng, thành viên, tin nhắn và trạng thái phát chuẩn. Không sửa pipeline AI/video và không dùng raw TCP/UDP trong trình duyệt.

**Tech Stack:** React 19, TypeScript 6, React Router 7, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, native WebSocket, pytest/unittest, Node test runner, oxlint, Vite.

**Spec:** `C:\Users\ADMIN\.codex\attachments\919f0b9d-2e33-4451-82b0-46a1d55a7e2f\Pasted text.txt` (yêu cầu do người dùng cung cấp, chỉ đọc).

## Global Constraints

- Chỉ triển khai 6 chức năng: nhiều người vào một phòng, cùng video, Play/Pause/Seek đồng bộ, chat, phụ đề cá nhân và danh sách online.
- Không thêm vocabulary, quiz, flashcard, reaction, thống kê học tập, tìm phòng công khai, voice chat, video call hoặc tính năng xã hội khác.
- Không xây lại dự án, không xóa tính năng đang có, không thay đổi pipeline AI/video và không tạo hệ thống video thứ hai.
- Browser chỉ dùng REST và WebSocket; không mở raw TCP/UDP từ JavaScript.
- Host là bộ điều khiển Play/Pause/Seek duy nhất trong V1.
- Phụ đề là trạng thái cục bộ của từng trình duyệt; tuyệt đối không phát WebSocket khi đổi phụ đề.
- Mọi REST/WebSocket đều yêu cầu đăng nhập; server lấy `user_id` từ access token và không tin `userId` do client gửi.
- Migration mới phải giữ nguyên dữ liệu hiện có và nối sau Alembic head `d4e9b2a7c1f6`.
- Giữ nguyên các thay đổi chưa commit của người dùng; không ghi đè hay hoàn tác tệp ngoài phạm vi Watch Room.
- Một backend replica là giới hạn V1; mở rộng nhiều replica cần broker/presence phân tán và không thuộc kế hoạch này.

## Review Focus

- Một tài khoản mở nhiều tab: chỉ rời trạng thái online khi kết nối cuối cùng đóng; có test connection-count theo `room_id/user_id`.
- Host mất mạng rồi kết nối lại trong thời gian grace: không kết thúc phòng hoặc chuyển host sớm; có test reconnect trước/sau timeout.
- Lệnh playback cũ, trùng hoặc đến sai thứ tự: bị bỏ qua bằng sequence; có test stale sequence và room isolation.
- URL media ký số hết hạn trong phòng dài: reload dữ liệu video lấy URL mới mà không mất playback/phụ đề cá nhân; có test REST refresh và browser acceptance.
- Autoplay bị trình duyệt chặn: client báo trạng thái cần tương tác, không phát sinh vòng lặp PLAY; có test pure playback state và demo trình duyệt.

---

## 0. Kết quả phân tích repository hiện tại

### Thành phần có thể tái sử dụng

- Video player: `frontend/src/components/video/VideoPlayer.tsx` đã hỗ trợ video, seek, remote playback, chặn phản hồi sự kiện từ lệnh remote và hai lớp phụ đề.
- Trang kết quả: `frontend/src/pages/VideoPlayerPage.tsx` đã có nút **Xem cùng nhau** và dữ liệu `ApiVideoResult` đầy đủ.
- Phụ đề: `SubtitleLanguageSelector.tsx`, `ApiVideoResult.subtitle_tracks`, `SubtitleTrack.language_code/vtt_path` và parser VTT hiện có đủ cho Off/Original/Translated/Dual.
- Routing/auth/API: `AppRoutes.tsx`, `AuthProvider.tsx`, `authContext.ts`, `api/client.ts` và JWT Bearer hiện có được giữ nguyên.
- Backend: `User`, `Video`, `VideoService.result_response()`, signed media URL và ownership tại `videos.py` được tái sử dụng.
- Dữ liệu phòng: đã có `WatchRoom`, `RoomMember`, `ChatMessage`, `RoomService` và migration `a2b8c5d3e1f4_add_watch_rooms.py`.
- Kiểm thử: đã có room service/API/network integration và các pure frontend tests cho playback/subtitle.

### Khoảng lệch cần xử lý, không tạo mô-đun trùng lặp

- Room code hiện sinh 8 ký tự hex; yêu cầu V1 dùng mã 6 ký tự kiểu `ABCD12`.
- API hiện điều hướng và lấy phòng bằng `code`; yêu cầu điều hướng `/rooms/{roomId}` và WebSocket `/api/v1/ws/rooms/{room_id}`.
- Thiếu REST `GET members` và `POST leave`; lịch sử chat đang lấy 200 thay vì 50.
- Presence hiện chỉ broadcast danh sách `userId`, chưa có `displayName`, role và grace period.
- Phụ đề host hiện được lưu trong `playback_state` rồi phát `SUBTITLE_SELECTED`; điều này trái yêu cầu phụ đề hoàn toàn cá nhân.
- WebSocket browser hiện là gateway sang tiến trình raw TCP riêng. Mô-đun V1 sẽ chuyển browser Watch Room sang connection manager WebSocket trực tiếp trong FastAPI; raw TCP/UDP và LAN client hiện có được giữ nguyên nhưng không còn là phụ thuộc bắt buộc của browser room.
- Chưa có host transfer/kết thúc phòng, `ended_at`, `last_seen_at` và trạng thái `ACTIVE/ENDED` nhất quán.
- `VideoPlayer` gửi `SEEK` mỗi 5 giây; cần tách thao tác seek của host khỏi `SYNC` định kỳ và áp dụng ngưỡng drift 0,5/2 giây.
- Thành viên vẫn có thể bấm điều khiển player cục bộ; UI cần chế độ guest chỉ xem, chat và chọn phụ đề.

### Baseline đã kiểm tra trong Phase 0

- `backend/tests/test_room_service.py`, `test_room_api.py`, `test_network_rooms_integration.py`: **9 passed**.
- `frontend/src/network/playbackSync.test.ts`, `roomSubtitles.test.ts`: **2 passed**.
- `npm run lint`: **passed**.
- Backend test phải chạy từ thư mục `backend`; chạy từ repository root không tìm thấy package `app`.

## 1. Existing components to reuse

| Trách nhiệm | Tệp hiện có | Cách dùng trong Watch Room V1 |
|---|---|---|
| Video và ownership | `backend/app/models/video.py`, `backend/app/api/v1/endpoints/videos.py` | Room tham chiếu đúng `Video.id`; host phải sở hữu video và video phải có kết quả phát được. |
| Tạo response phát video | `backend/app/services/video_service.py` | `GET /rooms/{room_id}/video` gọi lại `result_response()` để nhận audio/subtitle URL ký số mới. |
| Xác thực | `backend/app/api/dependencies.py`, `backend/app/core/security.py` | REST dùng `get_current_user`; WebSocket nhận token ở frame `AUTH` đầu tiên rồi decode server-side. |
| Player | `frontend/src/components/video/VideoPlayer.tsx` | Dùng cùng component ở trang kết quả và Watch Room; chỉ bổ sung mode host/guest, SYNC và drift policy. |
| Subtitle UI | `SubtitleLanguageSelector.tsx`, `utils/subtitles.ts` | Lựa chọn primary/secondary nằm trong state/local storage của từng client, không vào room state. |
| API client | `frontend/src/api/client.ts` | REST tiếp tục tự gắn Bearer token; helper WebSocket chỉ xây URL, token không nằm trong query string. |
| Route bảo vệ | `frontend/src/routes/AppRoutes.tsx`, `ProtectedRoute.tsx` | `/join-room` và `/rooms/:roomId` nằm dưới route đã xác thực. |
| UI nguồn | `VideoPlayerPage.tsx`, `RoomsPage.tsx`, `WatchRoomPage.tsx` | Tách create/join rõ ràng, giữ phong cách giao diện hiện tại và không tạo player khác. |

## 2. Database changes

### Mô hình giữ lại và điều chỉnh

- `WatchRoom`: giữ `id`, `code`, `owner_id`, `video_id`, `title`, `playback_state`, `created_at`; chuẩn hóa status thành `ACTIVE|ENDED`; thêm `ended_at` nullable.
- `RoomMember`: giữ unique `(room_id, user_id)`, `role`, `joined_at`, `left_at`; thêm `last_seen_at` nullable. `is_online` giữ lại để tương thích migration cũ nhưng không dùng làm nguồn presence chính và không cập nhật theo heartbeat.
- `ChatMessage`: giữ `room_id`, `user_id`, `content`, `created_at`; không ghi `shared_subtitle` mới. Cột cũ giữ nullable để không làm mất dữ liệu.
- `playback_state` chỉ chứa `playing`, `position`, `sequence`, `updatedAt`; xóa khỏi luồng mới các khóa subtitle.

### Migration an toàn

- Create: `backend/alembic/versions/e8f4c6a1b3d2_align_watch_room_v1.py`.
- `down_revision = "d4e9b2a7c1f6"`.
- Thêm `watch_rooms.ended_at` và `room_members.last_seen_at` nullable.
- Chuyển `active/ended` cũ sang `ACTIVE/ENDED`, đặt server default `ACTIVE` và thêm check constraint `status IN ('ACTIVE','ENDED')` bằng Alembic batch operations để chạy được trên PostgreSQL lẫn SQLite test fixture.
- Không sửa migration `a2b8c5d3e1f4`; migration đó có thể đã chạy trên dữ liệu người dùng.
- Mã phòng mới dài 6 từ alphabet `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`, nhưng schema `String(8)` được giữ để room cũ 8 ký tự vẫn đọc được. Join chấp nhận 6–8 ký tự trong giai đoạn tương thích; create chỉ sinh 6.

## 3. REST endpoints

Tất cả dưới `/api/v1`, có `Depends(get_current_user)`:

| Method | Route | Mục đích và kiểm tra |
|---|---|---|
| POST | `/rooms` | `{video_id,name}`; host sở hữu video, video có audio/video ready; tạo host membership và trả room. |
| POST | `/rooms/join` | `{code}`; room không tồn tại trả 404, room `ENDED` trả 409, video khả dụng; upsert membership, không nhân đôi. |
| GET | `/rooms/{room_id}` | Chỉ active member; trả metadata và playback state, không trả trạng thái subtitle chung. |
| GET | `/rooms/{room_id}/members` | Chỉ member; trả danh sách membership; online flag được merge từ connection manager. |
| GET | `/rooms/{room_id}/messages?limit=50` | Chỉ member; limit mặc định/tối đa 50, sắp tăng dần theo thời gian. |
| GET | `/rooms/{room_id}/video` | Chỉ member; trả đúng video của phòng bằng `VideoService.result_response()`. |
| POST | `/rooms/{room_id}/leave` | Đánh dấu `left_at`; chuyển host hoặc `ENDED` theo quy tắc mục 7. |

Response công khai dùng `name` và `host_user_id` theo spec; model DB vẫn dùng `title/owner_id` để tránh migration rename không cần thiết.

## 4. WebSocket event protocol

### Endpoint và xác thực

- Endpoint: `/api/v1/ws/rooms/{room_id}`.
- Client gửi frame đầu `{type:"AUTH", roomId, payload:{token}, sentAt}` trong 10 giây.
- Server decode access token, kiểm tra user active, room `ACTIVE`, membership active và video còn truy cập được.
- Server bỏ qua mọi `userId` từ client; outbound event tự điền user hiện tại khi cần.

### Envelope chuẩn

```json
{
  "type": "PLAY",
  "roomId": "uuid",
  "userId": "uuid-do-server-gan",
  "payload": { "position": 125.4, "sequence": 7 },
  "sentAt": 1791100000000
}
```

### Event client → server

- `AUTH`, `PLAY`, `PAUSE`, `SEEK`, `SYNC`, `CHAT`, `LEAVE`, `PING`.
- Host-only: `PLAY`, `PAUSE`, `SEEK`, `SYNC`.
- Member: `CHAT`, `LEAVE`, `PING`.
- Không có event đổi subtitle hoặc audio trong V1.

### Event server → client

- `JOIN`, `ROOM_STATE`, `PLAY`, `PAUSE`, `SEEK`, `SYNC`, `CHAT`, `MEMBERS`, `PONG`, `ERROR`, `ROOM_ENDED`, `HOST_CHANGED`.
- `ROOM_STATE.payload`: `videoId`, `playing`, `position`, `sequence`, `updatedAt`, `serverNow`.
- `MEMBERS.payload.members`: `{userId,displayName,role}` cho các user có ít nhất một socket đang hoạt động.
- Chat message: tối đa 500 ký tự, trim, không rỗng; lưu DB trước rồi broadcast.

## 5. Frontend components

### Tệp sửa

- `frontend/src/pages/VideoPlayerPage.tsx`: nút **Watch Together** mở form tạo phòng đã gắn sẵn video hiện tại.
- `frontend/src/components/video/VideoPlayer.tsx`: tái sử dụng player, thêm `controllerMode`, `onSync`, autoplay-blocked state và drift correction; không đổi luồng phát bình thường.
- `frontend/src/pages/WatchRoomPage.tsx`: dùng `roomId`, hook socket, chat, members và subtitle state cá nhân.
- `frontend/src/routes/AppRoutes.tsx`: thêm `/join-room`, đổi room route thành `/rooms/:roomId`.
- `frontend/src/api/rooms.ts`: cập nhật contract REST/WebSocket mới.
- `frontend/src/components/common/Header.tsx`: link **Tham gia phòng** nếu hiện có vị trí phù hợp; không thêm khu khám phá phòng.
- `frontend/nginx.conf`: proxy `/api/v1/ws/rooms/` với Upgrade headers.

### Tệp tạo

- `frontend/src/components/rooms/CreateWatchRoomDialog.tsx`: name + video read-only + create.
- `frontend/src/pages/JoinRoomPage.tsx`: nhập mã 6 ký tự, join và navigate bằng room ID.
- `frontend/src/components/rooms/RoomChat.tsx`: danh sách 50 tin gần nhất và composer.
- `frontend/src/components/rooms/OnlineMembers.tsx`: số online và popover “Watching Now”.
- `frontend/src/rooms/protocol.ts`: discriminated unions + parse/validate envelope.
- `frontend/src/rooms/useWatchRoomSocket.ts`: auth, reconnect, heartbeat, event dispatch và cleanup.
- `frontend/src/network/playbackSync.ts`: mở rộng pure functions cho late join, soft drift/hard seek.
- `frontend/src/network/personalSubtitles.ts`: chọn Off/Original/Translated/Dual hoàn toàn local.

`RoomsPage.tsx` không tiếp tục làm trang tạo + join gộp. Nó được giữ làm redirect tương thích tới `/join-room` hoặc bỏ route sau khi mọi liên kết đã chuyển, nhưng không xóa tệp trong cùng task nếu còn nơi sử dụng.

## 6. Playback sync strategy

- PostgreSQL `playback_state` là trạng thái bền vững; connection manager giữ socket/presence trong RAM.
- Host gửi `PLAY`, `PAUSE`, `SEEK` ngay khi người dùng thao tác; gửi `SYNC` mỗi 5 giây khi đang phát.
- Server khóa hàng room khi cập nhật, tăng `sequence` server-side, ghi `position/playing/updatedAt`, rồi broadcast event chuẩn.
- Client không tự quyết sequence và bỏ event có sequence nhỏ hơn hoặc bằng sequence cuối đã áp dụng.
- Late join: server đọc state và gửi `ROOM_STATE`; nếu `playing=true`, expected position = `position + (serverNow-updatedAt)/1000`.
- Drift `<=0,5s`: không làm gì; `>0,5s` và `<=2s`: hiệu chỉnh một lần bằng currentTime theo expected position; `>2s`: seek ngay. Không tăng/giảm playbackRate trong V1.
- `isApplyingRemoteState`/suppression token bao quanh `video.play()`, `pause()` và gán `currentTime`; event DOM phát sinh từ remote không được gửi ngược lại.
- Guest không gửi playback event. Nút play/pause/seek bị disabled; volume, fullscreen và subtitle vẫn local.

## 7. Reconnect, leave and host lifecycle

- Reconnect: backoff 1s, 2s, 4s, 8s, tối đa 10s kèm jitter; dừng khi unmount, logout, 4401 hoặc 4403.
- Mỗi reconnect gửi lại `AUTH`; server tự gửi `ROOM_STATE` và `MEMBERS`; client nạp lại tối đa 50 tin để lấp khoảng mất kết nối.
- Presence theo connection count; một user nhiều tab vẫn là một member online.
- Disconnect tạo grace timer 10 giây. Reconnect trước timeout hủy timer và giữ host.
- Explicit leave: đóng socket sau khi nhận/đã gửi `LEAVE`, gọi REST leave idempotent để bảo đảm DB được cập nhật.
- Khi host rời hoặc quá grace: chuyển host cho member online có `joined_at` sớm nhất, đổi role và broadcast `HOST_CHANGED`.
- Nếu không còn member online: set `status=ENDED`, `ended_at=now`, broadcast `ROOM_ENDED`; room không join lại được.
- Subtitle primary/secondary được giữ trong state hoặc `sessionStorage` theo `roomId`; reconnect không lấy subtitle từ server.

## 8. Security

- Create room: chỉ video do host sở hữu và có ít nhất một audio/video track ready; không chấp nhận video ID ngẫu nhiên.
- Join: không trả dữ liệu video trước khi membership được tạo; ended room trả 409/404 thống nhất theo API tests.
- GET video: active membership đủ để xem đúng video phòng nhưng không cấp quyền tới thư viện video khác của host.
- WebSocket kiểm tra Origin theo `CORS_ORIGINS`; token nằm trong frame đầu, không nằm trong URL/log.
- Mỗi event kiểm tra socket đã auth, room ID khớp path, membership active và quyền host khi điều khiển.
- `position` phải finite, `0 <= position <= duration + 1 giây`; message trim, 1–500 ký tự. Không thêm rate limiter/hạ tầng mới trong V1.
- Broadcast chỉ tới socket trong cùng room; test hai room để ngăn rò chat/playback/presence.
- Media tiếp tục dùng signed URL hiện có; frontend reload room video khi URL hết hạn.

## 9. Tests

### Backend

- Modify `backend/tests/test_room_service.py`: mã 6 ký tự, status, duplicate join, host-only playback, host transfer, end room, chat length 500, stale sequence.
- Modify `backend/tests/test_room_api.py`: create với video sở hữu/không sở hữu/chưa sẵn sàng; join sai code/ended/duplicate; fetch room/members/messages/video; leave idempotent.
- Create `backend/tests/test_watch_room_websocket.py`: auth required, inactive/non-member denied, ROOM_STATE late join, Play/Pause/Seek/SYNC, chat persistence, MEMBERS payload, room isolation, reconnect grace và host transfer.
- Preserve `backend/tests/test_network_rooms_integration.py`: raw TCP/UDP hiện có không bị xóa; nếu contract room dùng chung thay đổi thì cập nhật adapter nhưng browser V1 tests không phụ thuộc network service.
- Create migration test hoặc extend `backend/tests/test_api.py`: Alembic head, columns mới, dữ liệu room/chat cũ còn nguyên.

### Frontend

- Modify `frontend/src/network/playbackSync.test.ts`: stale sequence, `<=0,5`, soft correction, `>2`, late-join timestamp và loop suppression.
- Replace host-shared subtitle expectations in `roomSubtitles.test.ts` with `personalSubtitles.test.ts`: A đổi subtitle không tạo outbound event và không đổi state B.
- Create `frontend/src/rooms/protocol.test.ts`: validate từng envelope và reject malformed payload/user spoof.
- Create `frontend/src/rooms/reconnect.test.ts`: backoff cap, auth frame after reconnect, ROOM_STATE restore.
- `npm run lint`, `npm run build` và browser acceptance bằng 3 phiên đăng nhập.

### Full regression commands

```powershell
cd C:\Code\polyvoiceAI\backend
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider

cd C:\Code\polyvoiceAI\frontend
node --test src/network/*.test.ts src/rooms/*.test.ts src/utils/*.test.ts
npm run lint
npm run build
```

## 10. Exact implementation order

### Task 1: Freeze the room contract with failing tests

**Files:**
- Modify: `backend/tests/test_room_service.py`
- Modify: `backend/tests/test_room_api.py`
- Create: `backend/tests/test_watch_room_websocket.py`
- Modify: `frontend/src/network/playbackSync.test.ts`
- Create: `frontend/src/network/personalSubtitles.test.ts`
- Create: `frontend/src/rooms/protocol.test.ts`

**Interfaces:**
- Produces the exact REST/event/status/code/limit behavior used by every later task.

- [ ] Add tests for six-character room codes, ACTIVE/ENDED, REST room ID routes, 50-message history, personal subtitles and typed WebSocket events.
- [ ] Run only these tests and confirm failures name the missing contract rather than import/config errors.
- [ ] Commit tests separately: `test: define watch room v1 contract`.

### Task 2: Align persistence without data loss

**Files:**
- Create: `backend/alembic/versions/e8f4c6a1b3d2_align_watch_room_v1.py`
- Modify: `backend/app/models/watch_room.py`
- Modify: `backend/app/models/chat_message.py` only to mark legacy subtitle field unused in new code, not drop it.

**Interfaces:**
- Produces `WatchRoom.ended_at`, `RoomMember.last_seen_at`, status constants and backward-compatible schema.

- [ ] Add a migration test that inserts legacy lowercase room/member/chat data before upgrade.
- [ ] Run the migration test and verify it fails before the revision exists.
- [ ] Implement the additive migration and model fields; normalize statuses without dropping rows/columns.
- [ ] Run upgrade/downgrade/upgrade on a temporary database and verify row counts/content survive.
- [ ] Commit: `feat: align watch room persistence`.

### Task 3: Refactor room service and REST API

**Files:**
- Modify: `backend/app/services/room_service.py`
- Modify: `backend/app/schemas/room.py`
- Modify: `backend/app/api/v1/endpoints/rooms.py`
- Modify: `backend/app/api/v1/router.py`
- Modify: `backend/tests/test_room_service.py`
- Modify: `backend/tests/test_room_api.py`

**Interfaces:**
- Produces `create_room`, `join_room`, `get_room`, `list_members`, `list_recent_messages`, `leave_room`, `transfer_host`, `end_room` service behavior and the REST routes in section 3.

- [ ] Make service/API tests cover ownership, video readiness, duplicate join, ended room, membership, 50 messages and leave.
- [ ] Run focused tests and confirm red state.
- [ ] Generate 6-character codes with collision retry; map DB `title/owner_id` to API `name/host_user_id`.
- [ ] Implement room-ID GET/members/messages/video/leave endpoints and idempotent transitions.
- [ ] Run focused tests until green.
- [ ] Commit: `feat: add watch room lifecycle api`.

### Task 4: Add direct FastAPI WebSocket room manager

**Files:**
- Create: `backend/app/realtime/room_protocol.py`
- Create: `backend/app/realtime/room_manager.py`
- Create: `backend/app/api/v1/endpoints/watch_room_ws.py`
- Create: `backend/app/realtime/__init__.py`
- Modify: `backend/app/api/v1/router.py`
- Modify: `backend/tests/test_watch_room_websocket.py`

**Interfaces:**
- Produces `RoomConnectionManager.connect/disconnect/broadcast/members/schedule_grace_cancel`, event validation and `/ws/rooms/{room_id}`.
- Consumes room lifecycle/service methods from Task 3.

- [ ] Write WebSocket tests for first-frame auth, membership, room isolation and MEMBERS with display names.
- [ ] Run tests and confirm the endpoint/manager is missing.
- [ ] Implement strict envelope parser and in-memory multi-connection registry.
- [ ] Implement direct FastAPI endpoint, PING/PONG, CHAT persistence and server-derived identity.
- [ ] Run tests until green.
- [ ] Commit: `feat: add authenticated watch room websocket`.

### Task 5: Implement authoritative playback, late join and drift state

**Files:**
- Modify: `backend/app/services/room_service.py`
- Modify: `backend/app/realtime/room_manager.py`
- Modify: `backend/app/api/v1/endpoints/watch_room_ws.py`
- Modify: `backend/tests/test_watch_room_websocket.py`
- Modify: `frontend/src/network/playbackSync.ts`
- Modify: `frontend/src/network/playbackSync.test.ts`

**Interfaces:**
- Produces server-owned sequence/state and `expectedPosition()`/`driftDecision()` pure frontend helpers.

- [ ] Add failing tests for host-only PLAY/PAUSE/SEEK/SYNC, stale sequence, late join and thresholds 0,5/2 seconds.
- [ ] Implement row-locked state update with server timestamp and sequence.
- [ ] Broadcast canonical event and ROOM_STATE; never trust client userId/sequence as authority.
- [ ] Implement pure client calculations.
- [ ] Run backend/frontend focused tests until green.
- [ ] Commit: `feat: synchronize watch room playback`.

### Task 6: Implement create/join navigation on existing UX

**Files:**
- Create: `frontend/src/components/rooms/CreateWatchRoomDialog.tsx`
- Create: `frontend/src/pages/JoinRoomPage.tsx`
- Create: `frontend/src/rooms/roomCode.ts`
- Create: `frontend/src/rooms/roomCode.test.ts`
- Modify: `frontend/src/pages/VideoPlayerPage.tsx`
- Modify: `frontend/src/pages/RoomsPage.tsx`
- Modify: `frontend/src/routes/AppRoutes.tsx`
- Modify: `frontend/src/api/rooms.ts`

**Interfaces:**
- Produces navigation to `/rooms/{roomId}` after create/join and typed `WatchRoom` REST client.

- [ ] Add `roomCode.test.ts` for trim/uppercase, 6-character validation and backward-compatible 8-character join validation.
- [ ] Implement create dialog with locked current video and room name.
- [ ] Implement `/join-room` with uppercase 6-character input and clear wrong/ended-room errors.
- [ ] Convert `/rooms` to compatibility redirect and update all links.
- [ ] Run typecheck/build/lint.
- [ ] Commit: `feat: add watch room create and join flows`.

### Task 7: Extract socket hook and reuse VideoPlayer safely

**Files:**
- Create: `frontend/src/rooms/protocol.ts`
- Create: `frontend/src/rooms/useWatchRoomSocket.ts`
- Create: `frontend/src/rooms/reconnect.ts`
- Create: `frontend/src/rooms/reconnect.test.ts`
- Modify: `frontend/src/components/video/VideoPlayer.tsx`
- Modify: `frontend/src/network/playbackSync.ts`

**Interfaces:**
- Produces `useWatchRoomSocket(roomId)` and `VideoPlayer` controller mode without changing standalone player defaults.

- [ ] Write failing protocol/reconnect/suppression tests.
- [ ] Implement first-frame AUTH, heartbeat, backoff, cleanup and typed event parsing.
- [ ] Replace periodic SEEK with SYNC and add remote-action suppression token.
- [ ] Disable guest playback controls while retaining volume/fullscreen/autoplay consent.
- [ ] Run unit tests, lint and build.
- [ ] Commit: `feat: connect reusable player to watch room`.

### Task 8: Build focused room UI, chat, members and personal subtitles

**Files:**
- Modify: `frontend/src/pages/WatchRoomPage.tsx`
- Create: `frontend/src/components/rooms/RoomChat.tsx`
- Create: `frontend/src/components/rooms/OnlineMembers.tsx`
- Create: `frontend/src/network/personalSubtitles.ts`
- Modify: `frontend/src/network/personalSubtitles.test.ts`
- Delete only after all imports are removed: `frontend/src/network/roomSubtitles.ts`, `frontend/src/network/roomSubtitles.test.ts`

**Interfaces:**
- Consumes Tasks 3–7; produces final six-feature UI.

- [ ] Add failing tests proving subtitle selection emits no room event and state is per client.
- [ ] Render title/back/online count, reused player, chat panel and member popover.
- [ ] Load latest 50 chat messages, append deduplicated realtime messages and enforce 500-character UI limit.
- [ ] Keep Off/Original/Translated/Dual in local state/sessionStorage only; remove host-follow UI and `SUBTITLE_SELECTED`.
- [ ] Run tests, lint and build.
- [ ] Commit: `feat: complete watch room interface`.

### Task 9: Complete disconnect, leave, host transfer and end-room rules

**Files:**
- Modify: `backend/app/realtime/room_manager.py`
- Modify: `backend/app/services/room_service.py`
- Modify: `backend/app/api/v1/endpoints/watch_room_ws.py`
- Modify: `backend/app/api/v1/endpoints/rooms.py`
- Modify: `frontend/src/rooms/useWatchRoomSocket.ts`
- Modify: `frontend/src/pages/WatchRoomPage.tsx`
- Modify: backend and frontend reconnect/lifecycle tests.

**Interfaces:**
- Produces 10-second grace, oldest-connected host transfer, `HOST_CHANGED`, `ROOM_ENDED` and idempotent leave.

- [ ] Add failing multi-tab, reconnect-grace, explicit leave, transfer and empty-room tests.
- [ ] Implement connection-count presence and cancellable grace tasks.
- [ ] Implement Leave Room UI and redirects on leave/end.
- [ ] Run lifecycle tests until green.
- [ ] Commit: `feat: handle watch room reconnect and leave`.

### Task 10: Regression, deployment path and three-client demo

**Files:**
- Modify: `frontend/nginx.conf`
- Modify: `README.md`
- Modify: `docs/03_System_Architecture.md`
- Modify: `docs/04_Database_Design.md`
- Modify: `docs/07_HTTPS_API.md`
- Modify: `docs/09_Testing.md`
- Modify: `DEMO_GUIDE.md`
- Modify tests only for verified regressions found during this task.

**Interfaces:**
- Produces deployable proxy config, verified full regression and exact PC A/B/C demo record.

- [ ] Run Alembic upgrade on a backup/test database and verify legacy room/chat rows.
- [ ] Run the complete backend test suite.
- [ ] Run all frontend tests, lint and production build.
- [ ] Run a browser test with three authenticated sessions: online=3; host play/pause/seek; chat visible; subtitle choices Japan+Vietnam/Vietnam/Off remain independent.
- [ ] Verify reconnect, host grace/transfer, room isolation and signed media URL refresh.
- [ ] Update docs with actual commands/results; do not claim unrun Docker/LAN/cloud checks.
- [ ] Commit: `docs: document watch room v1 verification`.

## Stop gate

Không thực hiện bất kỳ task triển khai nào trong tài liệu này cho đến khi người dùng gửi đúng ý tiếp tục, ví dụ: **“Implement Watch Room Phase 1.”**
