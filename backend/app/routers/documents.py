"""Router quản lý danh sách văn bản pháp luật, cây mục lục Chương/Điều/Khoản và tra cứu dẫn chiếu chéo (Tooltip)."""

from __future__ import annotations

import logging
from collections import OrderedDict
from typing import List, Optional

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import get_db_connection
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


@router.get("/documents", response_model=List[LegalDocumentOut])
async def list_legal_documents(
    doc_type: Optional[str] = Query(None, description="Lọc theo loại văn bản"),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> List[LegalDocumentOut]:
    """Lấy danh sách toàn bộ văn bản quy phạm pháp luật trong hệ thống (tối ưu CTE tốc độ cao cho kho lớn)."""
    query = """
    WITH clause_counts AS (
        SELECT document_id, COUNT(*)::int AS cnt
        FROM legal_clauses
        GROUP BY document_id
    )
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
        COALESCE(cc.cnt, 0)::int AS clause_count
    FROM legal_documents d
    LEFT JOIN clause_counts cc ON cc.document_id = d.id
    WHERE NOT (d.doc_type = ANY($2::text[]))
      AND ($1::text IS NULL OR d.doc_type = $1)
    ORDER BY d.effective_date DESC, d.id ASC;
    """
    filter_type = (
        doc_type.strip()
        if doc_type and doc_type.strip() and doc_type.strip().upper() != "ALL"
        else None
    )
    rows = await conn.fetch(query, filter_type, EXCLUDED_DOC_TYPES)
    return [
        LegalDocumentOut(
            id=r["id"],
            doc_number=r["doc_number"],
            title=r["title"],
            doc_type=r["doc_type"],
            field_sector=r["field_sector"],
            issuing_body=r["issuing_body"],
            signer_name=r["signer_name"],
            signer_title=r["signer_title"],
            issued_date=r["issued_date"],
            effective_date=r["effective_date"],
            expiration_date=r["expiration_date"],
            gazette_number=r["gazette_number"],
            gazette_date=r["gazette_date"],
            status=r["status"],
            replaced_documents=list(r["replaced_documents"] or []),
            related_documents=list(r["related_documents"] or []),
            source_url=r["source_url"],
            summary=r["summary"],
            clause_count=r["clause_count"],
        )
        for r in rows
    ]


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
