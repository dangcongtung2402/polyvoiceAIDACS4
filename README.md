# PolyVoice AI

PolyVoice AI là hệ thống hỗ trợ tạo thuyết minh và phụ đề đa ngôn ngữ cho video bằng AI.

## Chức năng chính

- Upload video
- Chọn ngôn ngữ gốc
- Chọn nhiều ngôn ngữ đầu ra
- Nhận dạng giọng nói bằng faster-whisper
- Dịch nội dung bằng Azure AI Translator
- Chọn giọng thuyết minh và nghe thử
- Tạo giọng nói bằng Azure AI Speech
- Tạo phụ đề SRT/VTT
- Xử lý video/audio bằng FFmpeg
- Theo dõi tiến trình xử lý
- Xem video và chuyển đổi audio/subtitle theo ngôn ngữ

## Công nghệ

- Frontend: React, TypeScript, Vite
- Backend: Python, FastAPI
- Database: PostgreSQL
- AI: faster-whisper, Azure AI Translator, Azure AI Speech
- Media: FFmpeg, ffprobe

## Kiến trúc

```text
React
  ↓
FastAPI
  ↓
Whisper → Translation → TTS → Subtitle
  ↓
FFmpeg
  ↓
PostgreSQL + File Storage





# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev



Tạo file:


backend/.env
dựa trên:


backend/.env.example
Ví dụ:

env

DATABASE_URL=postgresql+psycopg://polyvoice_user:YOUR_PASSWORD@localhost:5432/polyvoice

AZURE_TRANSLATOR_KEY=
AZURE_TRANSLATOR_REGION=
AZURE_TRANSLATOR_ENDPOINT=https://api.cognitive.microsofttranslator.com

AZURE_SPEECH_KEY=
AZURE_SPEECH_REGION=

WHISPER_MODEL=small
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8

FFMPEG_PATH=ffmpeg
FFPROBE_PATH=ffprobe

CORS_ORIGINS=http://localhost:5173
3. Tạo PostgreSQL Database
Tạo database:

SQL

CREATE DATABASE polyvoice;
Sau đó cấu hình DATABASE_URL trong .env.

Chạy migration:

Bash

alembic upgrade head
4. Lấy Azure AI Translator Key
Đăng nhập Azure Portal.

Tạo resource Translator.

Sau khi tạo xong, mở resource.

Vào Keys and Endpoint.

Copy:

Key 1 hoặc Key 2

Region

Endpoint

Điền vào:

env

AZURE_TRANSLATOR_KEY=
AZURE_TRANSLATOR_REGION=
AZURE_TRANSLATOR_ENDPOINT=
REGION phải đúng với region của resource đã tạo.

5. Lấy Azure Speech Key
Trong Azure Portal, tạo resource Speech Service.

Mở resource.

Vào Keys and Endpoint.

Copy:

Key 1 hoặc Key 2

Region

Điền vào:

env

AZURE_SPEECH_KEY=
AZURE_SPEECH_REGION=
Không commit file .env lên GitHub vì file này chứa API Key và thông tin database.

6. Chạy Backend
Bash

cd backend
venv\Scripts\activate
uvicorn app.main:app --reload
Backend:


http://127.0.0.1:8000
Swagger:


http://127.0.0.1:8000/docs
7. Cài và chạy Frontend
Mở terminal khác:

Bash

cd frontend
npm install
npm run dev
Frontend:


http://localhost:5173










git clone https://github.com/dangcongtung2402/polyvoiceAIDACS4.git
cd polyvoiceAIDACS4
Copy-Item .env.docker.example .env.docker
Họ mở .env.docker và điền:
AZURE_TRANSLATOR_KEY=key_thật
AZURE_TRANSLATOR_REGION=region_thật
AZURE_TRANSLATOR_ENDPOINT=https://api.cognitive.microsofttranslator.com

AZURE_SPEECH_KEY=key_thật
AZURE_SPEECH_REGION=region_thật

WHISPER_MODEL=small
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8


docker compose up --build -d
