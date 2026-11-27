# Workflow PolyVoice AI

Import `polyvoice_n8n_workflow.json` vào n8n và Activate/Publish. Workflow có đúng 7 node nối tuần tự, dùng response mode `responseNode`, retry mỗi node tối đa 3 lần, chờ 2 giây giữa các lần thử.

| Node | Chức năng |
|---|---|
| Webhook Trigger | POST `polyvoice-process` |
| Input Validation & Guardrail | UUID, thời lượng hữu hạn/dương, ngôn ngữ, capability; cấp TRANSID/TIMESTAMP |
| Speech-to-Text & Segmentation | Gọi FastAPI `stt`: faster-whisper/CTranslate2, chặn segment ngoài video |
| Translation & Subtitle Builder | Gọi `translate`: Azure Translator; SRT dùng dấu phẩy, WebVTT header và dấu chấm |
| Summary & Timestamped Q&A Index | Gọi `summary`: chương có timestamp, summary LLM hoặc trích đoạn có nhãn, index transcript |
| TTS Dubbing Payload & Logger | Gọi `payload`: đóng gói TTS theo đoạn, log giao dịch, bỏ capability khỏi response |
| Respond to Webhook | Trả JSON object và HTTP 200 khi thành công |

HTTP Request nodes gọi **một địa chỉ backend cố định do operator cấu hình**:

```text
POLYVOICE_BACKEND_INTERNAL_URL=http://127.0.0.1:8000
```

Compose Studio đặt `http://host.docker.internal:8000`. Expression dùng `$env`, vì vậy Compose bật `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`; chỉ quản trị viên tin cậy được sửa workflow trên engine này. Không nhận callback URL hoặc đường dẫn media tùy ý từ request.

## Input

FastAPI tự gửi hợp đồng sau; Desktop dùng API `/videos/{id}/process` thay vì tự lưu khóa điều phối:

```json
{
  "video_id": "00000000-0000-4000-8000-000000000001",
  "task_id": "00000000-0000-4000-8000-000000000002",
  "duration_sec": 120.5,
  "source_lang": "auto",
  "target_lang": "vi",
  "pipeline_token": "<capability-JWT-do-FastAPI-cap>"
}
```

`Authorization: Bearer <pipeline_token>` được chuyển giữa các HTTP node. Token có scope riêng, giới hạn thời gian và job. Các endpoint xác thực lại video/job hiện tại trong DB. Không đưa secret vào JSON workflow. Execution lỗi của n8n có thể chứa capability tạm thời trong input; bảo vệ quyền truy cập engine và bật pruning. Execution thành công không lưu dữ liệu đầy đủ theo settings workflow.

## Output và Retry / Resume

Kết quả gồm `video_id`, `task_id`, `duration_sec`, ngôn ngữ, `TRANSID`, `TIMESTAMP`, `segments`, `translations` (segments/SRT/VTT theo ngôn ngữ), `summary`, `summary_method`, `chapters`, `qa_index`, `tts_payload`, `status=ready_for_dubbing`. Không chứa `pipeline_token`.

Sau response, FastAPI tiếp tục tổng hợp audio, đồng bộ timeline và mux MP4. Webhook HTTP 200 xác nhận các stage ngôn ngữ và payload đã hoàn thành; Desktop theo dõi `/videos/{id}/processing` đến `completed` để biết video đã sẵn sàng.

Mỗi callback đọc checkpoint để retry không lặp lại stage thành công. Nếu node vẫn lỗi sau 3 lần, workflow dừng và backend đánh dấu tác vụ thất bại; không trả JSON thành công giả. Bấm Retry / Resume trên Desktop để tạo job mới và dùng lại artifact hợp lệ. Giả lập lỗi bước 3 tồn tại qua cả 3 lần retry, được xóa khi gọi `/videos/{id}/resume`.

Workflow được xây theo hợp đồng chính thức của [Webhook](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/), [HTTP Request](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.httprequest/) và [Respond to Webhook](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.respondtowebhook/). Sau khi nâng phiên bản engine, import và kiểm tra lại trước buổi demo.
