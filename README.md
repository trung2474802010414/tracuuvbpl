# ⚖️ Nền tảng Tra cứu và Nghiên cứu Văn bản Pháp luật Thông minh (Smart Legal Search & Research Platform)

Hệ thống Full-stack hỗ trợ tra cứu văn bản quy phạm pháp luật Việt Nam theo **ngữ nghĩa tình huống đời thường kết hợp từ khóa chính xác (Hybrid Search RRF)**, đọc văn bản theo **cây mục lục kèm xem trước dẫn chiếu chéo (Cross-Reference Tooltip)**, **so sánh phiên bản điều luật (Diff Viewer)** và **quản lý ghi chú nghiên cứu xuất báo cáo Word (`.docx`)**.

---

## 🏗️ Kiến trúc Hệ thống

- **Database:** PostgreSQL 16 + `pgvector` (HNSW 1024 chiều) + `unaccent` (`tsvector` GIN index, Trigger tự động đánh trọng số `setweight` mức `A` cho tiêu đề Điều và `B` cho nội dung Khoản).
- **Backend:** Python 3.11+, FastAPI, `asyncpg`, `pgvector`, `sentence-transformers` (`BAAI/bge-m3`), `python-docx`.
  - **Parser (`app/parser.py`):** Bóc tách văn bản pháp luật theo phân cấp `Chương` → `Điều` → `Khoản` và tự động nhận diện dẫn chiếu chéo (`Khoản X Điều Y`, `Điều Y`) để gắn thẻ `<span class="legal-ref" ...>`.
  - **Hybrid Search (`app/routers/search.py`):** Thuật toán **Reciprocal Rank Fusion (RRF)** kết hợp khoảng cách vector Cosine (`embedding <=> query_vector`) và Full-Text Search tiếng Việt không dấu (`search_tsv @@ plainto_tsquery('simple', unaccent(q))`).
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, `lucide-react`, `diff-match-patch`.

---

## 🚀 Hướng dẫn Khởi chạy Nhanh

### Bước 1: Khởi động PostgreSQL (pgvector) & Adminer
```bash
cd smart-legal-platform
docker compose up -d
```
- PostgreSQL chạy tại `localhost:5432` (User: `legal_admin`, Pass: `legal_password_123`, DB: `legal_db`).
- Adminer chạy tại `http://localhost:8080`.

### Bước 2: Cài đặt môi trường Backend & Nạp dữ liệu mẫu (`seed_data.py`)
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

# Chạy script nạp Bộ luật Lao động 2019 (45/2019/QH14) & Nghị định 168/2024/NĐ-CP kèm sinh vector BAAI/bge-m3
python -m scripts.seed_data
```

### Bước 3: Khởi động Backend FastAPI
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Swagger UI: `http://localhost:8000/docs`

### Bước 4: Khởi động Frontend React + Vite
```bash
cd ../frontend
npm install
npm run dev
```
- Truy cập giao diện tại: `http://localhost:5173`
