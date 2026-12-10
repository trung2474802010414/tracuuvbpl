"""FastAPI Main Application cho Nền tảng Tra cứu & Nghiên cứu Văn bản Pháp luật Thông minh."""

from __future__ import annotations

import logging
import os
import threading
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Dict

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import db_manager
from app.embedder import get_embedder
from app.ingest_scheduler import ingest_scheduler
from app.routers import documents, search, workspace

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
        "Cây mục lục & Xem trước dẫn chiếu chéo, Diff Viewer và Workspace xuất báo cáo Word (.docx)."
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đăng ký các Routers
app.include_router(search.router, prefix="/api", tags=["Hybrid Search"])
app.include_router(documents.router, prefix="/api", tags=["Legal Documents & Clauses"])
app.include_router(workspace.router, prefix="/api", tags=["Research Workspace"])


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
