"""FastAPI Main Application cho Nền tảng Tra cứu & Nghiên cứu Văn bản Pháp luật Thông minh."""

from __future__ import annotations

import asyncio
import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator, Dict

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import db_manager
from app.embedder import get_embedder
from app.ingest_scheduler import ingest_scheduler
from app.routers import chat, documents, search

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("smart_legal.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Quản lý vòng đời kết nối PostgreSQL và khởi chạy bộ nạp dữ liệu tự động 30 phút/lần."""
    logger.info("Khởi động Smart Legal Search & Research Platform API...")
    await db_manager.connect()
    try:
        async with db_manager.pool.acquire() as init_conn:
            await init_conn.execute("DROP INDEX IF EXISTS idx_clauses_doc_arttitle_clause;")
            await init_conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_clauses_doc_arttitle_md5_clause
                ON legal_clauses (document_id, md5(LOWER(TRIM(article_title))), clause_number);
                """
            )
    except Exception as idx_exc:
        logger.warning("Không thể chuẩn hóa chỉ mục article_title khi khởi động: %s", idx_exc)
    await chat.ensure_chat_tables()
    asyncio.create_task(chat.warmup_chat_engine())
    asyncio.create_task(documents.warmup_documents_catalog_cache())
    # Tải trước mô hình BAAI/bge-m3 ở luồng nền để truy vấn AI đầu tiên không phải chờ nạp trọng số
    threading.Thread(target=lambda: get_embedder()._load_model(), daemon=True).start()
    ingest_scheduler.start()
    yield
    await ingest_scheduler.stop()
    await db_manager.disconnect()
    logger.info("Đã tắt Smart Legal Search & Research Platform API.")


app = FastAPI(
    title="Smart Legal Search & Research Platform API",
    description=(
        "Hệ thống Tra cứu và Nghiên cứu Văn bản Pháp luật Thông minh: "
        "Hybrid Search (pgvector BAAI/bge-m3 + PostgreSQL FTS RRF), "
        "Cây mục lục & Xem trước dẫn chiếu chéo và Sửa đổi bổ sung (Diff Viewer)."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Cấu hình CORS
cors_origins_env = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
)
allowed_origins = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

# Nén GZip tự động cho các payload JSON lớn (giảm ~12-15 lần dung lượng danh mục 90.000+ văn bản qua Cloudflare Tunnel)
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins or ["*"],
    allow_origin_regex=r"https://(.*\.trycloudflare\.com|(www\.)?tracuuvbpl\.id\.vn)",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đăng ký các Routers
app.include_router(search.router, prefix="/api", tags=["Hybrid Search"])
app.include_router(documents.router, prefix="/api", tags=["Legal Documents & Clauses"])
app.include_router(chat.router, prefix="/api", tags=["AI Advisor & Live Expert Chat"])


@app.get("/api/health", tags=["System"])
async def health_check() -> Dict[str, object]:
    """Kiểm tra trạng thái hoạt động của API và kết nối PostgreSQL."""
    try:
        async with db_manager.pool.acquire() as conn:
            doc_count = await conn.fetchval("SELECT COUNT(*) FROM legal_documents;")
            clause_count = await conn.fetchval("SELECT COUNT(*) FROM legal_clauses;")
        return {
            "status": "healthy",
            "database": "connected",
            "documents_count": doc_count,
            "clauses_count": clause_count,
        }
    except Exception as exc:
        return {
            "status": "degraded",
            "database": "error",
            "detail": str(exc),
        }


# Phục vụ trực tiếp bản build Frontend (frontend/dist) trên cùng Port 8000
# để chỉ cần mở 1 đường hầm Cloudflare Tunnel duy nhất (`http://localhost:8000`) cho cả Web + API.
FRONTEND_DIST_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
FRONTEND_ASSETS_DIR = FRONTEND_DIST_DIR / "assets"
FRONTEND_INDEX_FILE = FRONTEND_DIST_DIR / "index.html"

if FRONTEND_ASSETS_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_ASSETS_DIR)), name="frontend-assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend_spa(full_path: str) -> FileResponse:
    """Phục vụ giao diện React SPA cho mọi đường dẫn ngoài /api, /docs, /openapi.json."""
    if full_path.startswith(("api/", "api", "docs", "redoc", "openapi.json")):
        raise HTTPException(status_code=404, detail="Not Found")
    if FRONTEND_INDEX_FILE.is_file():
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if (
            full_path
            and candidate.is_file()
            and str(candidate).startswith(str(FRONTEND_DIST_DIR.resolve()))
        ):
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_INDEX_FILE))
    raise HTTPException(
        status_code=404,
        detail="Chưa có bản build Frontend (hãy chạy `npm run build` trong thư mục frontend).",
    )
