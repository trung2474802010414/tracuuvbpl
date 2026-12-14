"""Định nghĩa Pydantic Schemas cho Request/Response của toàn bộ hệ thống."""

from __future__ import annotations

from datetime import date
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


class ChatCitation(BaseModel):
    """Căn cứ pháp lý trích xuất trực tiếp từ PostgreSQL đính kèm trong câu trả lời của Chatbox."""

    clause_id: int
    document_id: int
    doc_number: str
    doc_title: str
    doc_type: str
    status: str
    article_number: int
    article_title: str
    clause_number: int
    excerpt: str
    has_amendment: bool = False


class ChatMessageOut(BaseModel):
    """Một tin nhắn trong phiên chat (từ người dùng, AI tư vấn hoặc Luật sư trực tiếp)."""

    id: int
    session_id: str
    sender_role: str
    sender_name: Optional[str] = None
    content: str
    citations: List[ChatCitation] = Field(default_factory=list)
    suggest_expert: bool = False
    model_used: Optional[str] = None
    created_at: str


class ChatSessionSummary(BaseModel):
    """Thông tin tóm tắt một phiên hội thoại phục vụ khách và hộp thư Luật sư."""

    session_id: str
    visitor_name: str
    visitor_contact: Optional[str] = None
    assigned_lawyer_name: Optional[str] = None
    mode: str
    unread_for_expert: int = 0
    unread_for_visitor: int = 0
    last_message_preview: Optional[str] = None
    created_at: str
    updated_at: str


class ChatSessionDetailOut(BaseModel):
    """Chi tiết toàn bộ lịch sử tin nhắn của một phiên chat."""

    session: ChatSessionSummary
    messages: List[ChatMessageOut] = Field(default_factory=list)
    ai_ready: bool = False
    active_model: str = ""


class VisitorMessageRequest(BaseModel):
    """Payload người dùng gửi câu hỏi vào Chatbox."""

    session_id: str = Field(..., min_length=4, max_length=64)
    message: str = Field(..., min_length=1, max_length=4000)
    visitor_name: Optional[str] = Field(None, max_length=120)
    visitor_contact: Optional[str] = Field(None, max_length=160)


class ExpertHandoverRequest(BaseModel):
    """Payload người dùng yêu cầu chuyển sang chat trực tiếp với Chuyên gia (hoặc quay lại AI)."""

    session_id: str = Field(..., min_length=4, max_length=64)
    action: str = Field("request_expert", description="'request_expert' | 'return_to_ai'")
    visitor_name: Optional[str] = Field(None, max_length=120)
    visitor_contact: Optional[str] = Field(None, max_length=160)
    note: Optional[str] = Field(None, max_length=2000)


class ExpertAuthRequest(BaseModel):
    """Payload xác thực đăng nhập Chế độ Chuyên gia."""

    password: str = Field(..., min_length=1, max_length=128)


class ExpertReplyRequest(BaseModel):
    """Payload Luật sư gửi tin nhắn trả lời trực tiếp cho khách ngay trong khung chat."""

    session_id: str = Field(..., min_length=4, max_length=64)
    message: str = Field(..., min_length=1, max_length=6000)
    lawyer_name: Optional[str] = Field(None, max_length=120)


class ExpertRenameSessionRequest(BaseModel):
    """Payload đặt tên cho khách hàng đang trao đổi và/hoặc tên Luật sư phụ trách phiên chat."""

    session_id: str = Field(..., min_length=4, max_length=64)
    visitor_name: Optional[str] = Field(None, max_length=120)
    visitor_contact: Optional[str] = Field(None, max_length=160)
    assigned_lawyer_name: Optional[str] = Field(None, max_length=120)


class ExpertModeSwitchRequest(BaseModel):
    """Payload Luật sư đổi trạng thái phiên chat (VD: trả phiên chat về lại AI tự động)."""

    session_id: str = Field(..., min_length=4, max_length=64)
    mode: str = Field(..., pattern="^(ai|waiting_expert|expert_active)$")
    lawyer_name: Optional[str] = Field(None, max_length=120)


class ExpertConfigUpdateRequest(BaseModel):
    """Payload cập nhật GEMINI_API_KEY, Model Gemini, Tên Luật sư mặc định và Mật khẩu."""

    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None
    default_lawyer_name: Optional[str] = Field(None, max_length=120)
    new_expert_password: Optional[str] = None
