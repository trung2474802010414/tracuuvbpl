r"""
Script kiểm tra nhanh toàn bộ danh sách Văn bản Pháp luật & Điều khoản đã được nạp trong PostgreSQL.
Chạy lệnh:
    .\.venv\Scripts\python.exe -m scripts.check_data
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import asyncpg

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import DATABASE_URL


async def inspect_database_inventory() -> None:
    conn = await asyncpg.connect(dsn=DATABASE_URL)
    try:
        docs = await conn.fetch(
            """
            SELECT
                d.id,
                d.doc_number,
                d.doc_type,
                d.issuing_body,
                d.field_sector,
                d.status,
                d.title,
                COUNT(c.id)::int AS clause_count,
                STRING_AGG(DISTINCT 'Điều ' || c.article_number::text, ', ' ORDER BY 'Điều ' || c.article_number::text) AS articles_list
            FROM legal_documents d
            LEFT JOIN legal_clauses c ON c.document_id = d.id
            GROUP BY d.id
            ORDER BY d.id ASC;
            """
        )
        total_clauses = sum(int(r["clause_count"]) for r in docs)
        print("=" * 95)
        print(f"THỐNG KÊ KHO DỮ LIỆU PHÁP LUẬT ĐÃ NẠP TRONG POSTGRESQL: {len(docs)} Văn bản | {total_clauses} Điều khoản")
        print("=" * 95)
        for idx, r in enumerate(docs, start=1):
            print(
                f"{idx:02d}. [{r['doc_number']}] ({r['doc_type']} - {r['issuing_body']}) | Lĩnh vực: {r['field_sector']}"
            )
            print(f"    Tên: {r['title']}")
            print(f"    Số khoản đã nạp: {r['clause_count']} khoản ({r['articles_list']})")
            print("-" * 95)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(inspect_database_inventory())
