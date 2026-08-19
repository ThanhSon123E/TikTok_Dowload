# TikTok Video & Audio Downloader Không Logo Đa Định Dạng

Một ứng dụng Web cao cấp giúp trích xuất và tải video TikTok không logo, tùy chọn độ phân giải (**1080p, 720p, 480p**) và chuyển đổi định dạng MP3 (**320k, 192k, 128k**). Hỗ trợ **transcoding trực tiếp theo luồng (Streaming Pipe)** thông qua **FFmpeg** mà **KHÔNG lưu file tạm** vào ổ cứng máy chủ.

---

## 🌟 Tính Năng Nổi Bật

- 🚀 **Trích xuất link gốc & rút gọn**: Tự động xử lý cả link đầy đủ (`tiktok.com/@user/video/...`) và link rút gọn (`vt.tiktok.com/...`, `vm.tiktok.com/...`).
- 🎬 **Tải Video MP4 Đa Độ Phân Giải**:
  - `1080p` (Full HD - `libx264, crf=22, scale=-2:1080`)
  - `720p` (HD - `libx264, crf=24, scale=-2:720`)
  - `480p` (Standard - `libx264, crf=26, scale=-2:480`)
- 🎵 **Tải Âm Thanh MP3 Chất Lượng Cao**:
  - `320k` (High Quality)
  - `192k` (Standard)
  - `128k` (Economy)
- ⚡ **Real-time FFmpeg Streaming**: Stream trực tiếp byte dữ liệu về trình duyệt người dùng thông qua `asyncio.subprocess` và `StreamingResponse`, bảo vệ ổ cứng server.
- 🎨 **Giao diện Glassmorphism / Dark UI**: Thiệt kế hiện đại, mượt mà, hiệu ứng kính mờ, tương thích hoàn hảo trên Mobile và Desktop.

---

## 🛠️ Yêu Cầu Hệ Thống

1. **Python 3.10+**
2. **FFmpeg** (Yêu cầu bắt buộc để chuyển đổi độ phân giải/bitrate)

---

## 📥 Hướng Dẫn Cài Đặt FFmpeg

### trên Windows:
- **Cách 1 (Khuyên dùng với Winget):**
  ```powershell
  winget install FFmpeg
  ```
- **Cách 2 (Chocolaty):**
  ```powershell
  choco install ffmpeg
  ```
- Sau khi cài đặt, hãy khởi động lại Terminal để hệ thống nhận diện câu lệnh `ffmpeg`.

### trên Ubuntu / Debian:
```bash
sudo apt update
sudo apt install -y ffmpeg
```

### trên macOS:
```bash
brew install ffmpeg
```

---

## 🚀 Hướng Dẫn Khởi Chạy Ứng Dụng

### 1. Cài đặt các thư viện Python
```bash
pip install -r requirements.txt
```

### 2. Khởi chạy Server Uvicorn
```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Hoặc:
```bash
uvicorn app.main:app --reload
```

### 3. Truy cập ứng dụng
Mở trình duyệt web và truy cập: **`http://127.0.0.1:8000`**

---

## 📁 Cấu Trúc Thư Mục Project

```text
tiktok-downloader/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI, CORS, static/template routes & streaming endpoint
│   ├── services/
│   │   ├── __init__.py
│   │   ├── tiktok_service.py    # Service bóc tách link gốc & metadata
│   │   └── transcode_service.py # Service FFmpeg async generator streaming
│   ├── static/
│   │   ├── css/
│   │   │   └── style.css        # CSS Glassmorphism Dark Theme
│   │   └── js/
│   │       └── main.js          # Logic tương tác UI, gọi API, trigger download
│   └── templates/
│       └── index.html           # Template giao diện HTML5
├── requirements.txt             # Danh sách dependencies
└── README.md                    # Hướng dẫn chạy và cài đặt
```
