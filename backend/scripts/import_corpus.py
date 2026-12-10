r"""
Công cụ nạp hàng loạt văn bản pháp luật toàn văn (Bulk Corpus Importer) từ file .json / .jsonl / .txt
vào PostgreSQL + pgvector (tự động bóc tách Chương -> Điều -> Khoản, gắn thẻ dẫn chiếu .legal-ref và sinh vector BAAI/bge-m3).

Cách sử dụng:
    .\.venv\Scripts\python.exe -m scripts.import_corpus --input data/legal_corpus.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List

import asyncpg

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import DATABASE_URL
from app.embedder import get_embedder
from app.issuing_body_normalizer import normalize_doc_number, normalize_issuing_body
from app.parser import parse_legal_document_text
from scripts.seed_data import ensure_tvpl_schema_columns, insert_document_and_clauses

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
)
logger = logging.getLogger("smart_legal.import_corpus")


def _parse_date(val: Any, fallback: date) -> date:
    if isinstance(val, date):
        return val
    if not val:
        return fallback
    val_str = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(val_str, fmt).date()
        except ValueError:
            continue
    return fallback


async def import_from_json_file(file_path: Path) -> None:
    if not file_path.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp dữ liệu: {file_path}")

    raw_content = file_path.read_text(encoding="utf-8").strip()
    if file_path.suffix.lower() == ".jsonl":
        items: List[Dict[str, Any]] = [
            json.loads(line) for line in raw_content.splitlines() if line.strip()
        ]
    else:
        loaded = json.loads(raw_content)
        items = loaded if isinstance(loaded, list) else [loaded]

    embedder = get_embedder()
    conn = await asyncpg.connect(dsn=DATABASE_URL)
    try:
        await ensure_tvpl_schema_columns(conn)
        total_docs = 0
        total_clauses = 0

        for item in items:
            doc_number = str(item.get("doc_number") or item.get("so_hieu") or "").strip()
            title = str(item.get("title") or item.get("ten_van_ban") or "").strip()
            raw_text = str(item.get("raw_text") or item.get("noi_dung") or item.get("content") or "").strip()

            if not doc_number or not title or not raw_text:
                logger.warning("Bỏ qua bản ghi thiếu doc_number / title / raw_text: %s", doc_number)
                continue

            raw_doc_type = str(item.get("doc_type") or item.get("loai_van_ban") or "Luật").strip()
            clean_ib = normalize_issuing_body(
                str(item.get("issuing_body") or item.get("co_quan_ban_hanh") or "Quốc hội").strip(),
                doc_type=raw_doc_type,
                doc_number=doc_number,
                title=title,
                content_head=raw_text[:1000],
            )
            doc_number = normalize_doc_number(doc_number, normalized_issuing_body=clean_ib)

            doc_meta: Dict[str, object] = {
                "doc_number": doc_number,
                "title": title,
                "doc_type": raw_doc_type,
                "field_sector": str(item.get("field_sector") or item.get("linh_vuc") or "Tổng hợp").strip(),
                "issuing_body": clean_ib,
                "signer_name": item.get("signer_name") or item.get("nguoi_ky"),
                "signer_title": item.get("signer_title") or item.get("chuc_vu"),
                "issued_date": _parse_date(item.get("issued_date") or item.get("ngay_ban_hanh"), date(2020, 1, 1)),
                "effective_date": _parse_date(item.get("effective_date") or item.get("ngay_hieu_luc"), date(2021, 1, 1)),
                "expiration_date": (
                    _parse_date(item.get("expiration_date"), date(2099, 1, 1))
                    if item.get("expiration_date")
                    else None
                ),
                "gazette_number": item.get("gazette_number") or item.get("so_cong_bao"),
                "gazette_date": (
                    _parse_date(item.get("gazette_date"), date(2020, 1, 1))
                    if item.get("gazette_date")
                    else None
                ),
                "status": str(item.get("status") or item.get("tinh_trang") or "Còn hiệu lực").strip(),
                "replaced_documents": list(item.get("replaced_documents") or []),
                "related_documents": list(item.get("related_documents") or []),
                "source_url": item.get("source_url") or item.get("url"),
                "summary": item.get("summary") or item.get("tom_tat") or title,
            }

            parsed_clauses = parse_legal_document_text(
                raw_document_text=raw_text,
                doc_number=doc_number,
            )
            if not parsed_clauses:
                logger.warning("Không bóc tách được Điều/Khoản nào từ văn bản %s", doc_number)
                continue

            texts_for_embed = [
                f"{title} ({doc_number}) - {c.chapter_number} {c.chapter_title} - "
                f"Điều {c.article_number}. {c.article_title} - Khoản {c.clause_number}: {c.content_raw}"
                for c in parsed_clauses
            ]
            embeddings = embedder.encode_batch(texts_for_embed)

            async with conn.transaction():
                await insert_document_and_clauses(conn, doc_meta, parsed_clauses, embeddings)

            total_docs += 1
            total_clauses += len(parsed_clauses)
            logger.info(
                "Đã nạp [%s] %s (%d điều khoản)",
                doc_number,
                title,
                len(parsed_clauses),
            )

        logger.info(
            "HOÀN TẤT IMPORT! Đã nạp thành công %d văn bản với tổng cộng %d điều khoản.",
            total_docs,
            total_clauses,
        )
    finally:
        await conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import toàn văn văn bản pháp luật vào PostgreSQL + pgvector")
    parser.add_argument("--input", required=True, help="Đường dẫn tới file .json hoặc .jsonl chứa dữ liệu văn bản luật")
    args = parser.parse_args()
    asyncio.run(import_from_json_file(Path(args.input)))
