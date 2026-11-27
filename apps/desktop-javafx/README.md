# PolyVoice AI Desktop

**Dark Studio:** đã nối phụ đề WebVTT, transcript/tóm tắt có nút tua, Q&A có dẫn chứng, xuất SRT/VTT/TXT/MP4, Retry / Resume, đăng nhập demo và Phòng Xem Chung. Xem [hướng dẫn Studio](../../docs/STUDIO_SETUP.md) để chạy backend + n8n + SQLite và các cổng LAN 8765/41234. Dashboard đọc thống kê và video gần đây theo tài khoản đã đăng nhập.

## Chạy trên Windows

Cần JDK 17. Maven Wrapper tải Maven và thư viện khi chạy lần đầu. Từ thư mục gốc của repository, chạy:

```powershell
cd apps/desktop-javafx
.\mvnw.cmd javafx:run
```

Dashboard mở ngay khi chạy ứng dụng. Đăng nhập để xem thống kê thật, tạo và tìm video trong thư viện của bạn. Dung lượng hiển thị là tổng kích thước video nguồn, không phải quota lưu trữ.

### Dịch và lồng tiếng video

1. Vào **Tạo video** và đăng nhập bằng tài khoản PolyVoice. Có thể tạo tài khoản mới trên cùng màn hình.
2. Dán link YouTube rồi bấm **Kiểm tra link** để lấy tiêu đề, hoặc chọn tệp MP4, MOV, MKV hoặc AVI.
3. Giữ **Tự phát hiện** cho ngôn ngữ gốc nếu chưa biết, chọn **Dịch sang** và đánh dấu quyền sử dụng nếu dùng link. Backend tự chọn giọng mặc định cho ngôn ngữ đích.
4. Bấm **Bắt đầu dịch** và theo dõi tiến trình. Khi hoàn tất, ứng dụng mở trang **Kết quả video**. Bấm **Phát**, hoặc chọn **Xem video gốc** và **Xem video lồng tiếng** để đổi bản phát. Các nút **Lưu** dùng để tải video và phụ đề.

Mở **Thư viện video** để xem các video đã tạo bằng tài khoản của bạn. Bấm **Xem video** trên thẻ đã hoàn tất để phát ngay trong trang kết quả.

Link cần trỏ đến video YouTube mà backend có thể truy cập. Nếu video đã tạo và bước gửi tác vụ trả lỗi, dùng nút **Gửi tác vụ dịch** hoặc **Thử lại** trong phần tiến trình để tiếp tục trên dự án đó.

### IntelliJ IDEA

1. Mở `apps/desktop-javafx/pom.xml` dưới dạng dự án Maven.
2. Chọn JDK 17 cho **Project SDK** và **Maven Runner JRE**.
3. Từ cửa sổ **Maven**, chọn **Execute Maven Goal** và chạy `javafx:run`. [Hướng dẫn chạy Maven goal trong IntelliJ IDEA](https://www.jetbrains.com/help/idea/work-with-maven-goals.html)

## Nối Python

Từ thư mục `backend`, khởi động FastAPI sau khi chuẩn bị Python, PostgreSQL và FFmpeg. [Hướng dẫn chạy native](../../README.md#chạy-native)

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Desktop gọi `GET /api/health` và hiển thị trạng thái của FastAPI, PostgreSQL, FFmpeg và ffprobe. Địa chỉ mặc định là `http://127.0.0.1:8000`. Mở **Cài đặt** để đổi địa chỉ trong phiên hiện tại, hoặc đặt `POLYVOICE_BACKEND_URL` trước khi khởi động.

```powershell
$env:POLYVOICE_BACKEND_URL = 'http://127.0.0.1:8000'
.\mvnw.cmd javafx:run
```

## Tài nguyên

- Icon từ [lucide-static 1.38.0](https://www.npmjs.com/package/lucide-static/v/1.38.0). Font và giấy phép trong [thư mục icons](src/main/resources/com/polyvoice/desktop/icons).
- Ba ảnh minh họa được tạo bằng ImageGen tích hợp. [Banner thư viện](src/main/resources/com/polyvoice/desktop/features/dashboard/view/images/library.png) · [Bàn gỗ](src/main/resources/com/polyvoice/desktop/features/dashboard/view/images/desk.png) · [Thumbnail video mẫu](src/main/resources/com/polyvoice/desktop/features/dashboard/view/images/video-thumbnails.png)

<details>
<summary>Prompt ImageGen</summary>

**Banner thư viện**

> Use case: illustration-story. Asset type: production hero background artwork. The provided first dashboard screenshot is a style and composition reference only. Create a single environment illustration of a grand antique European library at dusk, walnut shelving and leather-bound books, a luminous arched Gothic window with tracery and a distant castle, a large white quill in an inkwell, a folded blank parchment on an ornate old desk, and a subtle old brass broadcast microphone among the objects. Aged gold, warm amber, brown-black mahogany, realistic cinematic painterly render. Very wide horizontal composition, to be cropped to a 2.8:1 banner around center height. Keep the entire left 51% deep dark brown with subtle bookshelf and low contrast, for separately added overlay text. Arrange the window, candlelight and still life in the right half, near center height so they survive the crop. No letters, words, labels, symbols, UI, borders, watermark, or collage.

**Bàn gỗ**

> Use case: historical-scene. Asset type: decorative native desktop dashboard footer backdrop. A continuous ultra-wide horizontal still life across an old dark mahogany library desk with a wax-sealed parchment envelope on the left, a polished brass magnifier around the center-left, a large open antique book to the right of center, leatherbound books at the far right and a quill in its inkwell. Front-facing low angle, the edges of the objects project upward just a little from under the lower edge of the image. Upper half solid deep walnut brown with an unobtrusive gradient and shadow. Quiet warm amber glints, realistic painterly texture in the style of a vintage royal library UI. Very wide 5:1 aspect ratio. No text, letters, labels, UI, people, marks or watermarks.

**Thumbnail video mẫu**

> Use case: photorealistic-natural. Asset type: three thumbnail images in a single horizontal atlas for three demo videos in a Vietnamese JavaFX app. Compose exactly three equal-width, landscape 16:9 photos laid side-by-side, no gutters, no gradients between photos, with hard transitions at precisely one third and two thirds of the canvas. The left image is the riverside historic town of Hội An at blue hour with old gold houses and warm lantern reflections. The middle image is a panoramic green Vietnamese mountain valley with a winding river and blue sky. The right image is a modern university skyline with a violet blue dusk sky and softly lit windows. Strong very small thumbnail readability. No words, numbers, interface, borders, frames, or logos.

</details>
