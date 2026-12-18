"""Tự động liên kết lịch sử sửa đổi, thay thế (`previous_version_text`) giữa văn bản mới và văn bản cũ bị thay thế.

Khớp chính xác theo:
- Quan hệ `replaced_documents` giữa `d_new` và `d_old` (cùng `doc_type`, `d_old.effective_date <= d_new.effective_date`).
- Khớp chính xác tiêu đề Điều (`LOWER(TRIM(article_title))`, độ dài >= 5) và số Khoản (`clause_number`).
- Chỉ điền khi nội dung thực sự có thay đổi (`TRIM(c_old.content_raw) != TRIM(c_new.content_raw)`)
  và bảo toàn các `previous_version_text` đã có sẵn.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Callable, Optional

import asyncpg
from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

load_dotenv(BACKEND_ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/smart_legal")

EXCLUDED_DOC_TYPES = [
    "Pháp lệnh",
    "Lệnh",
    "Sắc lệnh",
    "Nghị định thư",
    "Công ước",
    "Hiệp định",
    "Chương trình",
    "Văn bản liên quan",
    "Văn bản hợp nhất",
]


async def ensure_diff_history_indexes(conn: asyncpg.Connection) -> None:
    # Xóa chỉ mục B-tree trực tiếp trên TEXT `article_title` cũ vì điều khoản Quyết định/Thông tư
    # có dòng tiêu đề dài > 8.191 bytes sẽ gây lỗi `index row requires ... bytes, maximum size is 8191`.
    await conn.execute("DROP INDEX IF EXISTS idx_clauses_doc_arttitle_clause;")
    await conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_clauses_doc_arttitle_md5_clause
        ON legal_clauses (document_id, md5(LOWER(TRIM(article_title))), clause_number);
        """
    )
    await conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_clauses_has_prev_version
        ON legal_clauses (document_id)
        WHERE previous_version_text IS NOT NULL;
        """
    )


async def backfill_amendment_history(
    conn: asyncpg.Connection,
    log_fn: Optional[Callable[[str], None]] = None,
) -> dict[str, int]:
    """Liên kết và điền `previous_version_text` cho các điều khoản mới có văn bản bị thay thế trong DB."""
    await ensure_diff_history_indexes(conn)

    updated_count = await conn.fetchval(
        """
        WITH matched_pairs AS (
            SELECT DISTINCT ON (c_new.id)
                c_new.id AS new_clause_id,
                c_old.content_raw AS old_text
            FROM legal_documents d_new
            JOIN legal_documents d_old
              ON d_old.doc_number = ANY(d_new.replaced_documents)
             AND d_old.id != d_new.id
             AND d_old.doc_type = d_new.doc_type
             AND (d_old.effective_date IS NULL OR d_new.effective_date IS NULL OR d_old.effective_date <= d_new.effective_date)
            JOIN legal_clauses c_new
              ON c_new.document_id = d_new.id
             AND (c_new.previous_version_text IS NULL OR TRIM(c_new.previous_version_text) = '')
             AND LENGTH(TRIM(COALESCE(c_new.article_title, ''))) >= 5
            JOIN legal_clauses c_old
              ON c_old.document_id = d_old.id
             AND c_old.clause_number = c_new.clause_number
             AND md5(LOWER(TRIM(c_old.article_title))) = md5(LOWER(TRIM(c_new.article_title)))
             AND LOWER(TRIM(c_old.article_title)) = LOWER(TRIM(c_new.article_title))
            WHERE NOT (d_new.doc_type = ANY($1::text[]))
              AND cardinality(d_new.replaced_documents) > 0
              AND LENGTH(TRIM(COALESCE(c_old.content_raw, ''))) >= 15
              AND TRIM(c_old.content_raw) != TRIM(c_new.content_raw)
            ORDER BY
                c_new.id,
                CASE WHEN d_old.title ILIKE '%sửa đổi, bổ sung%' THEN 1 ELSE 0 END ASC,
                d_old.effective_date DESC NULLS LAST,
                c_old.id ASC
        ),
        updated AS (
            UPDATE legal_clauses c
            SET previous_version_text = mp.old_text
            FROM matched_pairs mp
            WHERE c.id = mp.new_clause_id
            RETURNING c.id
        )
        SELECT COUNT(*)::int FROM updated;
        """,
        EXCLUDED_DOC_TYPES,
    )

    total_clauses = int(
        await conn.fetchval(
            """
            SELECT COUNT(*)::int
            FROM legal_clauses c
            JOIN legal_documents d ON d.id = c.document_id
            WHERE c.previous_version_text IS NOT NULL
              AND TRIM(c.previous_version_text) != ''
              AND NOT (d.doc_type = ANY($1::text[]));
            """,
            EXCLUDED_DOC_TYPES,
        )
        or 0
    )
    total_docs = int(
        await conn.fetchval(
            """
            SELECT COUNT(DISTINCT c.document_id)::int
            FROM legal_clauses c
            JOIN legal_documents d ON d.id = c.document_id
            WHERE c.previous_version_text IS NOT NULL
              AND TRIM(c.previous_version_text) != ''
              AND NOT (d.doc_type = ANY($1::text[]));
            """,
            EXCLUDED_DOC_TYPES,
        )
        or 0
    )

    if log_fn and updated_count:
        log_fn(
            f"🔗 Đã liên kết thêm {updated_count} điều khoản có bản trước sửa đổi "
            f"(Tổng kho đối chiếu: {total_docs} văn bản / {total_clauses} điều khoản)."
        )

    return {
        "newly_linked_clauses": int(updated_count or 0),
        "total_history_docs": total_docs,
        "total_history_clauses": total_clauses,
    }


async def _main() -> None:
    conn = await asyncpg.connect(dsn=DATABASE_URL)
    try:
        res = await backfill_amendment_history(conn, log_fn=print)
        print("Kết quả:", res)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(_main())
