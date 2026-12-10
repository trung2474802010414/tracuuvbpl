"""Quản lý kết nối bất đồng bộ (asyncpg connection pool) tới PostgreSQL + pgvector."""

from __future__ import annotations

import logging
import os
from typing import AsyncGenerator, Optional, Sequence

import asyncpg
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("smart_legal.database")

DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "postgresql://legal_admin:legal_password_123@localhost:5432/legal_db",
)


class DatabaseManager:
    """Singleton quản lý asyncpg Pool cho toàn bộ vòng đời ứng dụng FastAPI."""

    def __init__(self) -> None:
        self._pool: Optional[asyncpg.Pool] = None

    @property
    def pool(self) -> asyncpg.Pool:
        if self._pool is None:
            raise RuntimeError(
                "Kết nối cơ sở dữ liệu chưa được khởi tạo. Hãy gọi db_manager.connect() trước."
            )
        return self._pool

    async def connect(self) -> None:
        """Khởi tạo connection pool tới PostgreSQL."""
        if self._pool is not None:
            return
        try:
            logger.info("Đang kết nối tới PostgreSQL...")
            self._pool = await asyncpg.create_pool(
                dsn=DATABASE_URL,
                min_size=2,
                max_size=15,
                command_timeout=60.0,
            )
            async with self._pool.acquire() as conn:
                version = await conn.fetchval("SELECT version();")
                logger.info("Kết nối PostgreSQL thành công: %s", version)
                # Tự động đồng bộ các cột thuộc tính văn bản (chuẩn Thư Viện Pháp Luật) cho DB đang chạy
                await conn.execute(
                    """
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS field_sector VARCHAR(150) DEFAULT 'Tổng hợp';
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS signer_name VARCHAR(150);
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS signer_title VARCHAR(150);
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS expiration_date DATE;
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS gazette_number VARCHAR(100);
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS gazette_date DATE;
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS replaced_documents TEXT[] NOT NULL DEFAULT '{}';
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS related_documents TEXT[] NOT NULL DEFAULT '{}';
                    ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS source_url TEXT;
                    """
                )
        except Exception as exc:
            logger.error("Lỗi kết nối PostgreSQL (%s): %s", DATABASE_URL, exc)
            raise RuntimeError(
                f"Không thể kết nối tới cơ sở dữ liệu PostgreSQL. Vui lòng kiểm tra container Docker: {exc}"
            ) from exc

    async def disconnect(self) -> None:
        """Đóng connection pool khi tắt ứng dụng."""
        if self._pool is not None:
            await self._pool.close()
            self._pool = None
            logger.info("Đã đóng kết nối PostgreSQL pool.")


db_manager = DatabaseManager()


async def get_db_connection() -> AsyncGenerator[asyncpg.Connection, None]:
    """Dependency cung cấp một kết nối asyncpg từ pool cho FastAPI endpoint."""
    if db_manager._pool is None:
        await db_manager.connect()
    async with db_manager.pool.acquire() as connection:
        yield connection


def vector_to_pg_literal(vector: Sequence[float]) -> str:
    """Chuyển danh sách số thực sang chuỗi literal chuẩn của pgvector '[v1,v2,...]'."""
    formatted = ",".join(f"{float(val):.8f}" for val in vector)
    return f"[{formatted}]"
