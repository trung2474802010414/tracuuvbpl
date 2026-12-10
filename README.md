# ⚖️ SmartLegal VN — Nền tảng Tra cứu & Nghiên cứu Văn bản Pháp luật Việt Nam (`tracuuvbpl`)

Hệ thống Full-stack tra cứu Văn bản Pháp luật Việt Nam theo **Hybrid Search RRF (`BAAI/bge-m3` + PostgreSQL Full-Text Search)**, đọc toàn văn phân cấp **Chương → Điều → Khoản kèm xem trước dẫn chiếu chéo**, đối chiếu **Sửa đổi bổ sung (Diff Viewer)** và **tự động nạp dữ liệu ngầm 24/7 (`AutoIngestScheduler`)**.

---

## 🏗️ Kiến trúc Hệ thống

- **Database:** PostgreSQL 16 + `pgvector` (HNSW 1024 chiều) + `unaccent` (`tsvector` GIN index).
- **Backend (`backend/`):** Python 3.11+, FastAPI, `asyncpg`, `pgvector`, `sentence-transformers` (`BAAI/bge-m3`), `AutoIngestScheduler` (phục vụ luôn bản build SPA Frontend trên Port `8000`).
- **Frontend (`frontend/`):** React 18, TypeScript, Vite, Tailwind CSS, `lucide-react`, `diff-match-patch`.
- **Triển khai công khai:** Cloudflare Named Tunnel (`https://tracuuvbpl.id.vn`).

---

## 🚀 Chạy trên máy Windows (1 Click)

Bấm đúp **`start_tracuuvbpl.bat`** để tự động khởi động toàn bộ:
1. PostgreSQL (`pgvector`) qua Docker.
2. Backend FastAPI + Giao diện Web + Bộ tự động nạp dữ liệu (`http://localhost:8000`).
3. Cloudflare Tunnel công khai (`https://tracuuvbpl.id.vn`).

---

## ☁️ Triển khai 24/7 trên VPS Ubuntu Linux

1. Trên máy Windows, chạy **`export_db.bat`** để xuất kho dữ liệu hiện có ra file nén `legal_db.dump`.
2. Trên VPS Ubuntu (4 vCPU / 8 GB RAM / 80+ GB SSD), kéo repo về, đặt file `legal_db.dump` và `cloudflared/tunnel.json`, sau đó chạy:
   ```bash
   docker compose -f docker-compose.prod.yml up -d postgres
   docker cp legal_db.dump smart_legal_postgres:/tmp/legal_db.dump
   docker exec smart_legal_postgres pg_restore -U legal_admin -d legal_db --clean --if-exists --no-owner /tmp/legal_db.dump
   docker exec smart_legal_postgres rm -f /tmp/legal_db.dump
   docker compose -f docker-compose.prod.yml up -d --build
   ```
