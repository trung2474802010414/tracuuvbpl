"""Định nghĩa Pydantic Schemas cho Request/Response của toàn bộ hệ thống."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class LegalDocumentOut(BaseModel):
    """Thông tin thuộc tính văn bản quy phạm pháp luật (theo chuẩn lược đồ Thư Viện Pháp Luật)."""

    id: int
    doc_number: str
    title: str
    doc_type: str
    field_sector: Optional[str] = "Tổng hợp"
    issuing_body: str
    signer_name: Optional[str] = None
    signer_title: Optional[str] = None
    issued_date: date
    effective_date: date
    expiration_date: Optional[date] = None
    gazette_number: Optional[str] = None
    gazette_date: Optional[date] = None
    status: str
    replaced_documents: List[str] = Field(default_factory=list)
    related_documents: List[str] = Field(default_factory=list)
    source_url: Optional[str] = None
    summary: Optional[str] = None
    clause_count: int = 0


class LegalClauseOut(BaseModel):
    """Thông tin chi tiết của một Khoản thuộc Điều luật."""

    id: int
    document_id: int
    doc_number: str
    doc_title: str
    chapter_number: Optional[str] = None
    chapter_title: Optional[str] = None
    article_number: int
    article_title: str
    clause_number: int
    content_raw: str
    content_html: str
    previous_version_text: Optional[str] = None


class ArticleNode(BaseModel):
    """Nút Điều luật trong cây mục lục và trình đọc văn bản."""

    article_number: int
    article_title: str
    chapter_number: Optional[str] = None
    chapter_title: Optional[str] = None
    clauses: List[LegalClauseOut] = Field(default_factory=list)


class ChapterNode(BaseModel):
    """Nút Chương trong cây mục lục văn bản pháp luật."""

    chapter_number: str
    chapter_title: str
    articles: List[ArticleNode] = Field(default_factory=list)


class LegalDocumentDetailOut(BaseModel):
    """Cấu trúc toàn văn của một văn bản pháp luật phân cấp Chương -> Điều -> Khoản."""

    document: LegalDocumentOut
    chapters: List[ChapterNode] = Field(default_factory=list)
    flat_clauses: List[LegalClauseOut] = Field(default_factory=list)


class ClauseLookupOut(BaseModel):
    """Dữ liệu trả về khi tra cứu nhanh điều khoản dẫn chiếu chéo (Tooltip/Popover)."""

    found: bool
    doc_number: str
    doc_title: Optional[str] = None
    doc_status: Optional[str] = None
    article_number: int
    article_title: Optional[str] = None
    clause_number: Optional[int] = None
    clauses: List[LegalClauseOut] = Field(default_factory=list)
    message: Optional[str] = None


class SearchResultItem(BaseModel):
    """Một kết quả tìm kiếm Hybrid Search (Vector + Full-Text RRF) chuẩn CSDL Quốc gia vbpl.vn."""

    clause_id: int
    document_id: int
    doc_number: str
    doc_title: str
    doc_type: str
    field_sector: Optional[str] = None
    issuing_body: Optional[str] = None
    signer_name: Optional[str] = None
    signer_title: Optional[str] = None
    status: str
    issued_date: Optional[date] = None
    effective_date: date
    expiration_date: Optional[date] = None
    gazette_number: Optional[str] = None
    source_url: Optional[str] = None
    doc_summary: Optional[str] = None
    replaced_documents: List[str] = Field(default_factory=list)
    related_documents: List[str] = Field(default_factory=list)
    chapter_number: Optional[str] = None
    chapter_title: Optional[str] = None
    article_number: int
    article_title: str
    clause_number: int
    content_raw: str
    content_html: str
    previous_version_text: Optional[str] = None
    vector_similarity: float = Field(
        description="Điểm tương đồng ngữ nghĩa Cosine (0 -> 1)"
    )
    fts_score: float = Field(description="Điểm khớp từ khóa Full-Text Search")
    rrf_score: float = Field(description="Điểm tổng hợp Reciprocal Rank Fusion")
    match_type: str = Field(
        description="Nguồn khớp: 'hybrid' | 'semantic' | 'keyword'"
    )


class SearchResponse(BaseModel):
    """Phản hồi API tìm kiếm thông minh."""

    query: str
    doc_type_filter: Optional[str] = None
    issuing_body_filter: Optional[str] = None
    total: int
    results: List[SearchResultItem]


class WorkspaceNoteCreate(BaseModel):
    """Payload tạo mới một ghi chú điều khoản trong Workspace."""

    clause_id: Optional[int] = None
    doc_number: str = Field(..., min_length=1, max_length=100)
    article_label: str = Field(..., min_length=1, max_length=255)
    clause_excerpt: str = Field(..., min_length=1)
    user_note: str = Field(..., min_length=1)
    tags: List[str] = Field(default_factory=list)


class WorkspaceNoteUpdate(BaseModel):
    """Payload cập nhật ghi chú trong Workspace."""

    user_note: str = Field(..., min_length=1)
    tags: Optional[List[str]] = None


class WorkspaceNoteOut(BaseModel):
    """Thông tin một ghi chú nghiên cứu đã lưu trong Workspace."""

    id: int
    user_id: int
    clause_id: Optional[int] = None
    doc_number: str
    article_label: str
    clause_excerpt: str
    user_note: str
    tags: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
