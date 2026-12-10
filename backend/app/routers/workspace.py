"""Router quản lý Workspace nghiên cứu cá nhân: CRUD ghi chú điều luật & Xuất báo cáo Word (.docx)."""

from __future__ import annotations

import io
import logging
from datetime import datetime
from typing import Dict, List

import asyncpg
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.database import get_db_connection
from app.schemas import WorkspaceNoteCreate, WorkspaceNoteOut, WorkspaceNoteUpdate

logger = logging.getLogger("smart_legal.routers.workspace")

router = APIRouter()

DEFAULT_USER_ID = 1


@router.get("/workspace", response_model=List[WorkspaceNoteOut])
async def list_workspace_notes(
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> List[WorkspaceNoteOut]:
    """Lấy danh sách toàn bộ ghi chú điều luật đã lưu trong Workspace của người dùng."""
    rows = await conn.fetch(
        """
        SELECT
            id,
            user_id,
            clause_id,
            doc_number,
            article_label,
            clause_excerpt,
            user_note,
            tags,
            created_at,
            updated_at
        FROM workspace_notes
        WHERE user_id = $1
        ORDER BY created_at DESC, id DESC;
        """,
        DEFAULT_USER_ID,
    )
    return [
        WorkspaceNoteOut(
            id=r["id"],
            user_id=r["user_id"],
            clause_id=r["clause_id"],
            doc_number=r["doc_number"],
            article_label=r["article_label"],
            clause_excerpt=r["clause_excerpt"],
            user_note=r["user_note"],
            tags=list(r["tags"] or []),
            created_at=r["created_at"],
            updated_at=r["updated_at"],
        )
        for r in rows
    ]


@router.post("/workspace", response_model=WorkspaceNoteOut, status_code=201)
async def create_workspace_note(
    payload: WorkspaceNoteCreate,
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> WorkspaceNoteOut:
    """Lưu một điều khoản pháp luật kèm ghi chú phân tích cá nhân vào Workspace."""
    cleaned_tags = [t.strip() for t in payload.tags if t and t.strip()]
    row = await conn.fetchrow(
        """
        INSERT INTO workspace_notes (
            user_id,
            clause_id,
            doc_number,
            article_label,
            clause_excerpt,
            user_note,
            tags
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        RETURNING
            id,
            user_id,
            clause_id,
            doc_number,
            article_label,
            clause_excerpt,
            user_note,
            tags,
            created_at,
            updated_at;
        """,
        DEFAULT_USER_ID,
        payload.clause_id,
        payload.doc_number.strip(),
        payload.article_label.strip(),
        payload.clause_excerpt.strip(),
        payload.user_note.strip(),
        cleaned_tags,
    )
    if not row:
        raise HTTPException(status_code=500, detail="Không thể lưu ghi chú vào cơ sở dữ liệu.")

    return WorkspaceNoteOut(
        id=row["id"],
        user_id=row["user_id"],
        clause_id=row["clause_id"],
        doc_number=row["doc_number"],
        article_label=row["article_label"],
        clause_excerpt=row["clause_excerpt"],
        user_note=row["user_note"],
        tags=list(row["tags"] or []),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.put("/workspace/{note_id}", response_model=WorkspaceNoteOut)
async def update_workspace_note(
    note_id: int,
    payload: WorkspaceNoteUpdate,
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> WorkspaceNoteOut:
    """Cập nhật nội dung ghi chú hoặc nhãn phân loại (tags) trong Workspace."""
    existing = await conn.fetchrow(
        "SELECT id, tags FROM workspace_notes WHERE id = $1 AND user_id = $2;",
        note_id,
        DEFAULT_USER_ID,
    )
    if not existing:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy ghi chú ID={note_id}.")

    updated_tags = (
        [t.strip() for t in payload.tags if t and t.strip()]
        if payload.tags is not None
        else list(existing["tags"] or [])
    )

    row = await conn.fetchrow(
        """
        UPDATE workspace_notes
        SET user_note = $1,
            tags = $2,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = $3 AND user_id = $4
        RETURNING
            id,
            user_id,
            clause_id,
            doc_number,
            article_label,
            clause_excerpt,
            user_note,
            tags,
            created_at,
            updated_at;
        """,
        payload.user_note.strip(),
        updated_tags,
        note_id,
        DEFAULT_USER_ID,
    )
    assert row is not None
    return WorkspaceNoteOut(
        id=row["id"],
        user_id=row["user_id"],
        clause_id=row["clause_id"],
        doc_number=row["doc_number"],
        article_label=row["article_label"],
        clause_excerpt=row["clause_excerpt"],
        user_note=row["user_note"],
        tags=list(row["tags"] or []),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.delete("/workspace/{note_id}")
async def delete_workspace_note(
    note_id: int,
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> Dict[str, object]:
    """Xóa một ghi chú nghiên cứu khỏi Workspace."""
    deleted_id = await conn.fetchval(
        "DELETE FROM workspace_notes WHERE id = $1 AND user_id = $2 RETURNING id;",
        note_id,
        DEFAULT_USER_ID,
    )
    if not deleted_id:
        raise HTTPException(
            status_code=404,
            detail=f"Không tìm thấy ghi chú với ID={note_id} để xóa.",
        )
    return {"deleted": True, "id": deleted_id}


@router.get("/workspace/export-docx")
async def export_workspace_to_docx(
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> StreamingResponse:
    """
    Xuất toàn bộ danh sách điều luật và ghi chú phân tích trong Workspace
    ra tệp Microsoft Word (.docx) được trình bày chuẩn hồ sơ tư vấn pháp lý.
    """
    rows = await conn.fetch(
        """
        SELECT
            id,
            doc_number,
            article_label,
            clause_excerpt,
            user_note,
            tags,
            created_at
        FROM workspace_notes
        WHERE user_id = $1
        ORDER BY created_at ASC, id ASC;
        """,
        DEFAULT_USER_ID,
    )

    doc = Document()

    # Thiết lập lề trang văn bản
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(0.8)

    # Tiêu đề báo cáo
    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.add_run("HỒ SƠ TỔNG HỢP & NGHIÊN CỨU VĂN BẢN PHÁP LUẬT")
    title_run.bold = True
    title_run.font.size = Pt(16)
    title_run.font.color.rgb = RGBColor(30, 58, 138)

    subtitle_para = doc.add_paragraph()
    subtitle_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    subtitle_run = subtitle_para.add_run(
        f"Kết xuất từ Smart Legal Search & Research Platform • Ngày xuất: {now_str} • Tổng số mục: {len(rows)}"
    )
    subtitle_run.italic = True
    subtitle_run.font.size = Pt(10)
    subtitle_run.font.color.rgb = RGBColor(100, 116, 139)

    doc.add_paragraph()

    if not rows:
        empty_para = doc.add_paragraph(
            "Hiện chưa có điều khoản hoặc ghi chú nào được lưu trong Workspace."
        )
        empty_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        for idx, row in enumerate(rows, start=1):
            heading = doc.add_heading(level=2)
            h_run = heading.add_run(
                f"{idx}. [{row['doc_number']}] {row['article_label']}"
            )
            h_run.font.color.rgb = RGBColor(15, 23, 42)
            h_run.font.size = Pt(13)

            # Trích dẫn nội dung điều khoản gốc
            excerpt_para = doc.add_paragraph()
            excerpt_label = excerpt_para.add_run("Trích dẫn quy định gốc:\n")
            excerpt_label.bold = True
            excerpt_label.font.size = Pt(10.5)
            excerpt_label.font.color.rgb = RGBColor(71, 85, 105)

            excerpt_body = excerpt_para.add_run(row["clause_excerpt"])
            excerpt_body.italic = True
            excerpt_body.font.size = Pt(11)

            # Ghi chú phân tích của chuyên viên
            note_para = doc.add_paragraph()
            note_label = note_para.add_run("Ghi chú & Nhận định pháp lý:\n")
            note_label.bold = True
            note_label.font.size = Pt(10.5)
            note_label.font.color.rgb = RGBColor(30, 64, 175)

            note_body = note_para.add_run(row["user_note"])
            note_body.font.size = Pt(11)

            # Tags & Thời gian lưu
            meta_para = doc.add_paragraph()
            tags_list = list(row["tags"] or [])
            tags_str = ", ".join(tags_list) if tags_list else "Không có thẻ"
            created_str = row["created_at"].strftime("%d/%m/%Y %H:%M")
            meta_run = meta_para.add_run(
                f"Nhãn phân loại: {tags_str}  |  Thời điểm lưu: {created_str}"
            )
            meta_run.font.size = Pt(9.5)
            meta_run.font.color.rgb = RGBColor(100, 116, 139)

            divider = doc.add_paragraph("─" * 65)
            divider.alignment = WD_ALIGN_PARAGRAPH.CENTER

    file_stream = io.BytesIO()
    doc.save(file_stream)
    file_stream.seek(0)

    filename = f"Bao_Cao_Nghien_Cuu_Phap_Luat_{datetime.now().strftime('%Y%m%d_%H%M')}.docx"
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
    }
    return StreamingResponse(
        file_stream,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
    )
