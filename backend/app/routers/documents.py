"""Router quản lý danh sách văn bản pháp luật, cây mục lục Chương/Điều/Khoản và tra cứu dẫn chiếu chéo (Tooltip)."""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
from collections import OrderedDict
from typing import Dict, List, Optional, Tuple

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.database import db_manager, get_db_connection
from app.schemas import (
    ArticleNode,
    ChapterNode,
    ClauseLookupOut,
    LegalClauseOut,
    LegalDocumentDetailOut,
    LegalDocumentOut,
)

logger = logging.getLogger("smart_legal.routers.documents")

router = APIRouter()

EXCLUDED_DOC_TYPES: List[str] = [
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


# Bộ nhớ đệm JSON + GZip cho danh mục toàn bộ văn bản (90.000 -> 170.824+ văn bản)
# Tự động làm mới ngay khi số lượng văn bản hoặc MAX(id) trong bảng legal_documents thay đổi.
_CATALOG_CACHE_LOCK = asyncio.Lock()
_CATALOG_CACHE: Dict[str, Tuple[Tuple[int, int], bytes, bytes]] = {}


def _serialize_documents_payload(rows: list) -> Tuple[bytes, bytes]:
    """Chuyển danh sách bản ghi asyncpg sang JSON & GZip tốc độ cao trong worker thread (không khóa event loop)."""
    payload = [
        {
            "id": r["id"],
            "doc_number": r["doc_number"] or "",
            "title": r["title"] or "",
            "doc_type": r["doc_type"] or "Văn bản khác",
            "field_sector": r["field_sector"] or "Tổng hợp",
            "issuing_body": r["issuing_body"] or "",
            "signer_name": r["signer_name"],
            "signer_title": r["signer_title"],
            "issued_date": r["issued_date"].isoformat() if r["issued_date"] else "1945-09-02",
            "effective_date": r["effective_date"].isoformat() if r["effective_date"] else "1945-09-02",
            "expiration_date": r["expiration_date"].isoformat() if r["expiration_date"] else None,
            "gazette_number": r["gazette_number"],
            "gazette_date": r["gazette_date"].isoformat() if r["gazette_date"] else None,
            "status": r["status"] or "Còn hiệu lực",
            "replaced_documents": list(r["replaced_documents"]) if r["replaced_documents"] else [],
            "related_documents": list(r["related_documents"]) if r["related_documents"] else [],
            "source_url": r["source_url"],
            "summary": r["short_summary"],
            "clause_count": 0,
        }
        for r in rows
    ]
    raw_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    gzip_bytes = gzip.compress(raw_bytes, compresslevel=5)
    return raw_bytes, gzip_bytes


async def _build_or_get_full_catalog(
    conn: asyncpg.Connection,
    filter_type: Optional[str],
) -> Tuple[bytes, bytes]:
    """Lấy hoặc dựng cache JSON + GZip cho toàn bộ kho văn bản (tự mất hiệu lực khi có văn bản mới nạp vào)."""
    cache_key = filter_type or "__ALL__"
    sig_row = await conn.fetchrow(
        "SELECT COUNT(*)::int AS cnt, COALESCE(MAX(id), 0)::int AS max_id FROM legal_documents;"
    )
    signature = (int(sig_row["cnt"]), int(sig_row["max_id"]))

    cached = _CATALOG_CACHE.get(cache_key)
    if cached and cached[0] == signature:
        return cached[1], cached[2]

    async with _CATALOG_CACHE_LOCK:
        cached = _CATALOG_CACHE.get(cache_key)
        if cached and cached[0] == signature:
            return cached[1], cached[2]

        rows = await conn.fetch(
            """
            SELECT
                d.id,
                d.doc_number,
                d.title,
                d.doc_type,
                d.field_sector,
                d.issuing_body,
                d.signer_name,
                d.signer_title,
                d.issued_date,
                d.effective_date,
                d.expiration_date,
                d.gazette_number,
                d.gazette_date,
                d.status,
                d.replaced_documents,
                d.related_documents,
                d.source_url,
                CASE
                    WHEN d.summary IS NULL OR d.summary = d.title THEN NULL
                    ELSE LEFT(d.summary, 160)
                END AS short_summary
            FROM legal_documents d
            WHERE NOT (d.doc_type = ANY($2::text[]))
              AND ($1::text IS NULL OR d.doc_type = $1)
            ORDER BY d.effective_date DESC NULLS LAST, d.id ASC;
            """,
            filter_type,
            EXCLUDED_DOC_TYPES,
        )
        raw_bytes, gzip_bytes = await asyncio.to_thread(_serialize_documents_payload, rows)
        _CATALOG_CACHE[cache_key] = (signature, raw_bytes, gzip_bytes)
        logger.info(
            "Đã dựng cache danh mục %s văn bản (%s KB GZip / %s KB JSON).",
            len(rows),
            len(gzip_bytes) // 1024,
            len(raw_bytes) // 1024,
        )
        return raw_bytes, gzip_bytes


async def warmup_documents_catalog_cache() -> None:
    """Làm nóng cache danh mục toàn bộ văn bản ngay khi khởi động Backend."""
    try:
        if not db_manager.pool:
            return
        async with db_manager.pool.acquire() as conn:
            await _build_or_get_full_catalog(conn, None)
    except Exception as exc:
        logger.warning("Không thể warmup cache danh mục văn bản: %s", exc)


@router.get("/documents")
async def list_legal_documents(
    request: Request,
    doc_type: Optional[str] = Query(None, description="Lọc theo loại văn bản"),
    limit: Optional[int] = Query(
        None,
        ge=1,
        le=200000,
        description="Giới hạn số văn bản trả về nhanh cho lần vẽ giao diện đầu tiên",
    ),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> Response:
    """Lấy danh sách văn bản quy phạm pháp luật (phản hồi <10ms từ cache GZip cho kho 90.000 - 170.824 văn bản)."""
    filter_type = (
        doc_type.strip()
        if doc_type and doc_type.strip() and doc_type.strip().upper() != "ALL"
        else None
    )

    if limit is not None:
        rows = await conn.fetch(
            """
            SELECT
                d.id,
                d.doc_number,
                d.title,
                d.doc_type,
                d.field_sector,
                d.issuing_body,
                d.signer_name,
                d.signer_title,
                d.issued_date,
                d.effective_date,
                d.expiration_date,
                d.gazette_number,
                d.gazette_date,
                d.status,
                d.replaced_documents,
                d.related_documents,
                d.source_url,
                CASE
                    WHEN d.summary IS NULL OR d.summary = d.title THEN NULL
                    ELSE LEFT(d.summary, 160)
                END AS short_summary
            FROM legal_documents d
            WHERE NOT (d.doc_type = ANY($2::text[]))
              AND ($1::text IS NULL OR d.doc_type = $1)
            ORDER BY
                CASE
                    WHEN d.doc_type IN ('Hiến pháp', 'Bộ luật', 'Luật') THEN 0
                    ELSE 1
                END ASC,
                d.issued_date DESC NULLS LAST,
                d.effective_date DESC NULLS LAST,
                d.id DESC
            LIMIT $3;
            """,
            filter_type,
            EXCLUDED_DOC_TYPES,
            limit,
        )
        raw_bytes, gzip_bytes = await asyncio.to_thread(_serialize_documents_payload, rows)
    else:
        raw_bytes, gzip_bytes = await _build_or_get_full_catalog(conn, filter_type)

    accept_encoding = request.headers.get("accept-encoding", "")
    if "gzip" in accept_encoding.lower():
        return Response(
            content=gzip_bytes,
            media_type="application/json",
            headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"},
        )
    return Response(content=raw_bytes, media_type="application/json")


@router.get("/clauses/diff-presets", response_model=List[LegalClauseOut])
async def list_diff_preset_clauses(
    limit: int = Query(120, ge=10, le=300),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> List[LegalClauseOut]:
    """
    Trả về danh sách đa dạng các điều khoản có lịch sử sửa đổi (previous_version_text IS NOT NULL)
    — tối đa 2 điều khoản tiêu biểu mỗi văn bản để người dùng dễ thấy nhiều văn bản khác nhau —
    cùng một số điều khoản tiêu biểu để khởi tạo nhanh DiffViewer.
    """
    rows = await conn.fetch(
        """
        WITH ranked_history AS (
            SELECT
                c.id,
                c.document_id,
                d.doc_number,
                d.title AS doc_title,
                d.effective_date,
                c.chapter_number,
                c.chapter_title,
                c.article_number,
                c.article_title,
                c.clause_number,
                c.content_raw,
                c.content_html,
                c.previous_version_text,
                ROW_NUMBER() OVER (
                    PARTITION BY c.document_id
                    ORDER BY c.article_number ASC, c.clause_number ASC
                ) AS rn
            FROM legal_clauses c
            JOIN legal_documents d ON d.id = c.document_id
            WHERE c.previous_version_text IS NOT NULL
              AND TRIM(c.previous_version_text) != ''
              AND NOT (d.doc_type = ANY($2::text[]))
        )
        SELECT
            id,
            document_id,
            doc_number,
            doc_title,
            chapter_number,
            chapter_title,
            article_number,
            article_title,
            clause_number,
            content_raw,
            content_html,
            previous_version_text
        FROM ranked_history
        WHERE rn <= 2
        ORDER BY effective_date DESC NULLS LAST, id ASC
        LIMIT $1;
        """,
        limit,
        EXCLUDED_DOC_TYPES,
    )
    if len(rows) < limit:
        existing_ids = [r["id"] for r in rows]
        extra_rows = await conn.fetch(
            """
            SELECT
                c.id,
                c.document_id,
                d.doc_number,
                d.title AS doc_title,
                c.chapter_number,
                c.chapter_title,
                c.article_number,
                c.article_title,
                c.clause_number,
                c.content_raw,
                c.content_html,
                c.previous_version_text
            FROM legal_clauses c
            JOIN legal_documents d ON d.id = c.document_id
            WHERE NOT (d.doc_type = ANY($2::text[]))
              AND NOT (c.id = ANY($3::int[]))
            ORDER BY d.effective_date DESC NULLS LAST, c.id ASC
            LIMIT $1;
            """,
            limit - len(rows),
            EXCLUDED_DOC_TYPES,
            existing_ids or [0],
        )
        rows = list(rows) + list(extra_rows)

    return [
        LegalClauseOut(
            id=r["id"],
            document_id=r["document_id"],
            doc_number=r["doc_number"],
            doc_title=r["doc_title"],
            chapter_number=r["chapter_number"],
            chapter_title=r["chapter_title"],
            article_number=r["article_number"],
            article_title=r["article_title"],
            clause_number=r["clause_number"],
            content_raw=r["content_raw"],
            content_html=r["content_html"],
            previous_version_text=r["previous_version_text"],
        )
        for r in rows
    ]


@router.get("/documents/diff-history-ids")
async def list_diff_history_document_ids(
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> dict[str, object]:
    """Trả về toàn bộ danh sách document_id có ít nhất 1 điều khoản lưu `previous_version_text`."""
    rows = await conn.fetch(
        """
        SELECT c.document_id, COUNT(*)::int AS cnt
        FROM legal_clauses c
        JOIN legal_documents d ON d.id = c.document_id
        WHERE c.previous_version_text IS NOT NULL
          AND TRIM(c.previous_version_text) != ''
          AND NOT (d.doc_type = ANY($1::text[]))
        GROUP BY c.document_id;
        """,
        EXCLUDED_DOC_TYPES,
    )
    doc_ids = [int(r["document_id"]) for r in rows]
    total_clauses = sum(int(r["cnt"]) for r in rows)
    return {
        "document_ids": doc_ids,
        "total_docs": len(doc_ids),
        "total_clauses": total_clauses,
    }


@router.get("/documents/{doc_id}", response_model=LegalDocumentDetailOut)
async def get_document_structure(
    doc_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> LegalDocumentDetailOut:
    """
    Lấy toàn bộ cấu trúc phân cấp Chương -> Điều -> Khoản của một văn bản pháp luật
    để hiển thị trên Trình đọc văn bản (DocumentReader) và So sánh phiên bản (DiffViewer).
    """
    doc_row = await conn.fetchrow(
        """
        SELECT
            d.id,
            d.doc_number,
            d.title,
            d.doc_type,
            d.field_sector,
            d.issuing_body,
            d.signer_name,
            d.signer_title,
            d.issued_date,
            d.effective_date,
            d.expiration_date,
            d.gazette_number,
            d.gazette_date,
            d.status,
            d.replaced_documents,
            d.related_documents,
            d.source_url,
            d.summary,
            (SELECT COUNT(*)::int FROM legal_clauses WHERE document_id = d.id) AS clause_count
        FROM legal_documents d
        WHERE d.id = $1;
        """,
        doc_id,
    )
    if not doc_row:
        raise HTTPException(
            status_code=404,
            detail=f"Không tìm thấy văn bản pháp luật với ID={doc_id}.",
        )

    document_out = LegalDocumentOut(
        id=doc_row["id"],
        doc_number=doc_row["doc_number"],
        title=doc_row["title"],
        doc_type=doc_row["doc_type"],
        field_sector=doc_row["field_sector"],
        issuing_body=doc_row["issuing_body"],
        signer_name=doc_row["signer_name"],
        signer_title=doc_row["signer_title"],
        issued_date=doc_row["issued_date"],
        effective_date=doc_row["effective_date"],
        expiration_date=doc_row["expiration_date"],
        gazette_number=doc_row["gazette_number"],
        gazette_date=doc_row["gazette_date"],
        status=doc_row["status"],
        replaced_documents=list(doc_row["replaced_documents"] or []),
        related_documents=list(doc_row["related_documents"] or []),
        source_url=doc_row["source_url"],
        summary=doc_row["summary"],
        clause_count=doc_row["clause_count"],
    )

    clause_rows = await conn.fetch(
        """
        SELECT
            c.id,
            c.document_id,
            d.doc_number,
            d.title AS doc_title,
            c.chapter_number,
            c.chapter_title,
            c.article_number,
            c.article_title,
            c.clause_number,
            c.content_raw,
            c.content_html,
            c.previous_version_text
        FROM legal_clauses c
        JOIN legal_documents d ON d.id = c.document_id
        WHERE c.document_id = $1
        ORDER BY c.article_number ASC, c.clause_number ASC;
        """,
        doc_id,
    )

    chapters_map: "OrderedDict[str, ChapterNode]" = OrderedDict()
    articles_map: "OrderedDict[tuple[str, int], ArticleNode]" = OrderedDict()
    flat_clauses: List[LegalClauseOut] = []

    for row in clause_rows:
        ch_num = row["chapter_number"] or "Chương I"
        ch_title = row["chapter_title"] or "Quy định chung"
        art_num = int(row["article_number"])
        art_title = row["article_title"]

        clause_item = LegalClauseOut(
            id=row["id"],
            document_id=row["document_id"],
            doc_number=row["doc_number"],
            doc_title=row["doc_title"],
            chapter_number=ch_num,
            chapter_title=ch_title,
            article_number=art_num,
            article_title=art_title,
            clause_number=row["clause_number"],
            content_raw=row["content_raw"],
            content_html=row["content_html"],
            previous_version_text=row["previous_version_text"],
        )
        flat_clauses.append(clause_item)

        if ch_num not in chapters_map:
            chapters_map[ch_num] = ChapterNode(
                chapter_number=ch_num,
                chapter_title=ch_title,
                articles=[],
            )

        art_key = (ch_num, art_num)
        if art_key not in articles_map:
            art_node = ArticleNode(
                article_number=art_num,
                article_title=art_title,
                chapter_number=ch_num,
                chapter_title=ch_title,
                clauses=[],
            )
            articles_map[art_key] = art_node
            chapters_map[ch_num].articles.append(art_node)

        articles_map[art_key].clauses.append(clause_item)

    return LegalDocumentDetailOut(
        document=document_out,
        chapters=list(chapters_map.values()),
        flat_clauses=flat_clauses,
    )


@router.get("/clauses/lookup", response_model=ClauseLookupOut)
async def lookup_referenced_clause(
    doc_number: str = Query(..., description="Số hiệu văn bản được dẫn chiếu, ví dụ: 45/2019/QH14"),
    article: int = Query(..., ge=1, description="Số thứ tự Điều được dẫn chiếu"),
    clause: Optional[int] = Query(None, ge=1, description="Số thứ tự Khoản được dẫn chiếu (tùy chọn)"),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ClauseLookupOut:
    """
    Trả về nội dung chi tiết của Điều/Khoản được dẫn chiếu chéo khi người dùng
    di chuột (hover) hoặc bấm (click) vào thẻ `<span class="legal-ref">` trên trình đọc.
    """
    normalized_doc = doc_number.strip()

    if clause is not None:
        rows = await conn.fetch(
            """
            SELECT
                c.id,
                c.document_id,
                d.doc_number,
                d.title AS doc_title,
                d.status AS doc_status,
                c.chapter_number,
                c.chapter_title,
                c.article_number,
                c.article_title,
                c.clause_number,
                c.content_raw,
                c.content_html,
                c.previous_version_text
            FROM legal_clauses c
            JOIN legal_documents d ON d.id = c.document_id
            WHERE LOWER(d.doc_number) = LOWER($1)
              AND c.article_number = $2
              AND c.clause_number = $3
            ORDER BY c.clause_number ASC;
            """,
            normalized_doc,
            article,
            clause,
        )
        # Nếu Khoản cụ thể chưa có trong bản trích lục, fallback lấy toàn bộ các Khoản của Điều đó
        if not rows:
            rows = await conn.fetch(
                """
                SELECT
                    c.id,
                    c.document_id,
                    d.doc_number,
                    d.title AS doc_title,
                    d.status AS doc_status,
                    c.chapter_number,
                    c.chapter_title,
                    c.article_number,
                    c.article_title,
                    c.clause_number,
                    c.content_raw,
                    c.content_html,
                    c.previous_version_text
                FROM legal_clauses c
                JOIN legal_documents d ON d.id = c.document_id
                WHERE LOWER(d.doc_number) = LOWER($1)
                  AND c.article_number = $2
                ORDER BY c.clause_number ASC;
                """,
                normalized_doc,
                article,
            )
    else:
        rows = await conn.fetch(
            """
            SELECT
                c.id,
                c.document_id,
                d.doc_number,
                d.title AS doc_title,
                d.status AS doc_status,
                c.chapter_number,
                c.chapter_title,
                c.article_number,
                c.article_title,
                c.clause_number,
                c.content_raw,
                c.content_html,
                c.previous_version_text
            FROM legal_clauses c
            JOIN legal_documents d ON d.id = c.document_id
            WHERE LOWER(d.doc_number) = LOWER($1)
              AND c.article_number = $2
            ORDER BY c.clause_number ASC;
            """,
            normalized_doc,
            article,
        )

    if not rows:
        return ClauseLookupOut(
            found=False,
            doc_number=normalized_doc,
            article_number=article,
            clause_number=clause,
            clauses=[],
            message=(
                f"Không tìm thấy dữ liệu cho "
                f"{f'Khoản {clause} ' if clause else ''}Điều {article} ({normalized_doc}) trong cơ sở dữ liệu."
            ),
        )

    first = rows[0]
    clauses_out = [
        LegalClauseOut(
            id=r["id"],
            document_id=r["document_id"],
            doc_number=r["doc_number"],
            doc_title=r["doc_title"],
            chapter_number=r["chapter_number"],
            chapter_title=r["chapter_title"],
            article_number=r["article_number"],
            article_title=r["article_title"],
            clause_number=r["clause_number"],
            content_raw=r["content_raw"],
            content_html=r["content_html"],
            previous_version_text=r["previous_version_text"],
        )
        for r in rows
    ]

    return ClauseLookupOut(
        found=True,
        doc_number=first["doc_number"],
        doc_title=first["doc_title"],
        doc_status=first["doc_status"],
        article_number=first["article_number"],
        article_title=first["article_title"],
        clause_number=clause,
        clauses=clauses_out,
        message=None,
    )


@router.post("/documents/auto-sync")
async def trigger_auto_sync_documents(
    source: str = Query("vbpl", description="Nguồn thu thập tự động: 'vbpl' (CSDL Quốc gia) hoặc 'hf' (HuggingFace)"),
    max_docs: int = Query(3, ge=1, le=20, description="Số văn bản tối đa cần tải tự động trong phiên này"),
    custom_url: Optional[str] = Query(None, description="URL trực tiếp của văn bản pháp luật cần thu thập tự động"),
) -> dict[str, object]:
    """
    Endpoint kích hoạt tiến trình tự động thu thập (crawl) văn bản pháp luật toàn văn từ Internet,
    bóc tách Chương -> Điều -> Khoản, gắn thẻ dẫn chiếu .legal-ref, sinh vector BAAI/bge-m3 và nạp vào PostgreSQL.
    """
    import asyncio
    from scripts.auto_ingest import (
        crawl_from_vbpl,
        crawl_single_url,
        fetch_from_huggingface_api,
        ingest_documents_batch,
    )

    if custom_url and custom_url.strip():
        docs = await asyncio.to_thread(crawl_single_url, custom_url.strip())
    elif source == "hf":
        docs = await asyncio.to_thread(fetch_from_huggingface_api, max_docs)
    else:
        docs, _ = await asyncio.to_thread(crawl_from_vbpl, max_docs)

    stats = await ingest_documents_batch(docs)
    return {
        "status": "completed",
        "source": custom_url or source,
        **stats,
    }


@router.get("/ingest/status")
async def get_auto_ingest_status() -> dict[str, object]:
    """Lấy bảng theo dõi tiến độ nạp dữ liệu tự động 30 phút/lần và thống kê kho văn bản trong PostgreSQL."""
    from app.ingest_scheduler import ingest_scheduler

    return await ingest_scheduler.get_status_report()


@router.post("/ingest/trigger")
async def trigger_immediate_ingest_cycle(
    max_docs: int = Query(30, ge=1, le=500, description="Số văn bản cần quét và nạp thêm ngay"),
) -> dict[str, object]:
    """Kích hoạt chạy ngay lập tức 1 đợt quét và nạp nhanh văn bản mới từ vbpl.vn."""
    import asyncio
    from app.ingest_scheduler import ingest_scheduler

    if ingest_scheduler.is_syncing:
        return {
            "status": "busy",
            "message": "Hệ thống đang thực hiện nạp dữ liệu, vui lòng xem nhật ký tiến độ.",
        }

    asyncio.create_task(ingest_scheduler.run_turbo_cycle(max_docs=max_docs, priority_penalties=False))
    return {
        "status": "started",
        "message": f"Đã kích hoạt quét và nạp nhanh tối đa {max_docs} văn bản toàn văn từ CSDL Quốc gia.",
    }


@router.post("/ingest/turbo")
async def trigger_turbo_bulk_ingest(
    max_docs: int = Query(150, ge=20, le=1000, description="Số văn bản nạp siêu tốc trong đợt chạy"),
    priority_penalties: bool = Query(True, description="Ưu tiên nâng cấp toàn văn Luật & nạp bộ Nghị định xử phạt VPHC"),
) -> dict[str, object]:
    """
    Kích hoạt chế độ Nạp Siêu Tốc 2 Pha (Turbo Bulk Ingest):
    Tải song song 16 luồng toàn văn Luật, Nghị định xử phạt vi phạm hành chính & văn bản mới,
    ghi hàng loạt vào PostgreSQL để tra cứu được ngay và đồng bộ Vector AI ở chế độ nền.
    """
    import asyncio
    from app.ingest_scheduler import ingest_scheduler

    ingest_scheduler.batch_size = max(20, min(1000, int(max_docs)))

    if ingest_scheduler.is_syncing:
        return {
            "status": "busy",
            "message": f"Hệ thống đang nạp dữ liệu; đã lưu quy mô {ingest_scheduler.batch_size} văn bản cho đợt kế tiếp.",
        }

    asyncio.create_task(
        ingest_scheduler.run_turbo_cycle(
            max_docs=max_docs,
            priority_penalties=priority_penalties,
        )
    )
    return {
        "status": "started",
        "message": (
            f"⚡ Đã kích hoạt Nạp Siêu Tốc 2 Pha (tối đa {max_docs} văn bản toàn văn, "
            "ưu tiên Luật & Nghị định xử phạt vi phạm hành chính)!"
        ),
    }


@router.post("/ingest/batch-size")
async def update_ingest_batch_size(
    batch_size: int = Query(..., ge=20, le=1000, description="Số văn bản mỗi lần tự động nạp (20-1000)"),
) -> dict[str, object]:
    """Lưu quy mô gói văn bản nạp tự động định kỳ & Nạp Siêu Tốc."""
    from app.ingest_scheduler import ingest_scheduler

    applied = ingest_scheduler.set_batch_size(batch_size)
    return {
        "status": "updated",
        "batch_size": applied,
        "message": f"Đã đặt gói nạp dữ liệu thành {applied} văn bản/lần!",
    }


@router.post("/ingest/interval")
async def update_auto_ingest_interval(
    minutes: int = Query(..., ge=1, le=120, description="Chu kỳ tự động nạp mới (tính bằng phút, từ 1 đến 120 phút)"),
) -> dict[str, object]:
    """Thay đổi số phút giữa mỗi lần tự động quét và nạp dữ liệu ngay lập tức."""
    from app.ingest_scheduler import ingest_scheduler

    applied = ingest_scheduler.set_interval_minutes(minutes)
    return {
        "status": "updated",
        "interval_minutes": applied,
        "next_sync_at": ingest_scheduler.next_sync_at,
        "message": f"Đã đổi chu kỳ tự động nạp thành {applied} phút/lần!",
    }
