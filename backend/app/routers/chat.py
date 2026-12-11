"""
Router Chatbox Tư vấn Pháp luật Thông minh (Dynamic PostgreSQL RAG + Gemini Flagship Model)
kết hợp Kênh Nhắn tin Trực tiếp 2 Chiều với Chuyên gia (Live Expert Handover Console).

Đảm bảo 3 nguyên tắc cốt lõi:
1. Grounding 100% theo thời gian thực trên PostgreSQL (`legal_documents` + `legal_clauses`) và thông tin thực tế của Web:
   - Mọi văn bản mới nạp vào PostgreSQL (từ 52.000+ tiến tới toàn bộ kho 170.824+ văn bản) đều được truy xuất tức thời
     mà không cần huấn luyện lại thủ công.
   - Trả lời đầy đủ mọi câu hỏi về cả nội dung pháp luật lẫn tính năng, số liệu, cách sử dụng website SmartLegal VN (`tracuuvbpl.id.vn`).
2. Giới hạn ở phạm vi tư vấn pháp lý sơ bộ / tra cứu tham khảo:
   - Với tình huống chuyên sâu (tranh chấp, khởi kiện, thẩm định hợp đồng/hồ sơ riêng), tự động gợi ý chuyển sang Chuyên gia.
   - Hỗ trợ nhắn tin trực tiếp 2 chiều ngay trong khung chat giữa Khách truy cập và Chuyên gia (chủ website).
3. Sử dụng Gemini API với cơ chế tự động chọn Model cao nhất khả dụng trên API Key
   (`gemini-4-carbon` -> `gemini-4-neon` -> `gemini-4-hydrogen` -> `gemini-3.1-pro-preview` -> `gemini-3.8-flash` -> `gemini-2.5-pro` -> `gemini-2.5-flash`)
   kèm cơ chế tự chuyển dự phòng tức thì khi chạm giới hạn quota để luôn trả lời nhanh và chính xác.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import asyncpg
from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.database import db_manager, get_db_connection
from app.ingest_scheduler import TOTAL_TARGET_VBQPPL, ingest_scheduler
from app.routers.search import hybrid_search
from app.schemas import (
    ChatCitation,
    ChatMessageOut,
    ChatSessionDetailOut,
    ChatSessionSummary,
    ExpertAuthRequest,
    ExpertConfigUpdateRequest,
    ExpertHandoverRequest,
    ExpertModeSwitchRequest,
    ExpertReplyRequest,
    VisitorMessageRequest,
)

logger = logging.getLogger("smart_legal.routers.chat")

router = APIRouter()

CHAT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "chat_config.json"
TOKEN_SALT = "smartlegal_tracuuvbpl_expert_v1"

# Thứ tự ưu tiên từ Model Gemini cao nhất xuống các bản tốc độ cao / dự phòng quota
GEMINI_MODEL_PRIORITY: List[str] = [
    "gemini-4-carbon",
    "gemini-4-neon",
    "gemini-4-hydrogen",
    "gemini-4-argon",
    "gemini-3.1-pro-preview",
    "gemini-3.1-pro",
    "gemini-3.8-flash",
    "gemini-2.5-pro",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
]

DEEP_CASE_KEYWORDS: Tuple[str, ...] = (
    "khởi kiện",
    "kiện ra tòa",
    "đơn kiện",
    "tố tụng",
    "bào chữa",
    "luật sư",
    "kháng cáo",
    "giám đốc thẩm",
    "bị khởi tố",
    "tạm giam",
    "soạn hợp đồng",
    "soạn thảo hợp đồng",
    "thẩm định hợp đồng",
    "rà soát hợp đồng",
    "tranh chấp đất",
    "tranh chấp thừa kế",
    "chia tài sản",
    "hồ sơ của tôi",
    "tư vấn chuyên sâu",
    "gặp chuyên gia",
    "liên hệ chuyên gia",
    "chat với chuyên gia",
    "nhắn tin với chuyên gia",
)

DIRECT_HANDOVER_PHRASES: Tuple[str, ...] = (
    "gặp chuyên gia",
    "liên hệ chuyên gia",
    "kết nối chuyên gia",
    "nhắn tin với chuyên gia",
    "chat với chuyên gia",
    "nói chuyện với chuyên gia",
    "tư vấn trực tiếp với chuyên gia",
)

WEB_META_KEYWORDS: Tuple[str, ...] = (
    "trang web",
    "website",
    "web này",
    "hệ thống này",
    "smartlegal",
    "tracuuvbpl",
    "bao nhiêu văn bản",
    "bao nhiêu điều khoản",
    "tổng số văn bản",
    "có những chức năng",
    "có tính năng gì",
    "cách sử dụng",
    "hướng dẫn sử dụng",
    "sửa đổi bổ sung ở đâu",
    "nạp dữ liệu",
    "tiến độ nạp",
    "loại văn bản nào",
)

DOC_NUMBER_REGEX = re.compile(
    r"\b(\d{1,5}\/\d{4}\/[A-ZĐa-zđ0-9\-–]+|\d{1,4}\/[A-ZĐa-zđ0-9\-–]+\d{1,2})\b"
)
ARTICLE_NUM_REGEX = re.compile(r"\bđiều\s+(\d{1,4})\b", re.IGNORECASE)
CLAUSE_NUM_REGEX = re.compile(r"\bkhoản\s+(\d{1,3})\b", re.IGNORECASE)

# Ánh xạ câu hỏi đời thường sang đúng thuật ngữ pháp lý chuẩn trong Luật / Nghị định Việt Nam
COLLOQUIAL_TO_STATUTORY_EXPANSIONS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bvượt\s+đèn\s+(?:đỏ|vàng)\b", re.IGNORECASE), "không chấp hành hiệu lệnh của đèn tín hiệu giao thông"),
    (re.compile(r"\bxe\s+máy\b", re.IGNORECASE), "xe mô tô xe gắn máy"),
    (re.compile(r"\b(?:uống\s+rượu\s+bia|nồng\s+độ\s+cồn)\b", re.IGNORECASE), "trong máu hoặc hơi thở có nồng độ cồn"),
    (re.compile(r"\bquá\s+tốc\s+độ\b", re.IGNORECASE), "chạy quá tốc độ quy định"),
    (re.compile(r"\bkhông\s+đội\s+mũ\s+bảo\s+hiểm\b", re.IGNORECASE), "không đội mũ bảo hiểm cho người đi mô tô xe máy"),
    (re.compile(r"\bnghỉ\s+việc\s+không\s+(?:cần\s+)?báo\s+trước\b", re.IGNORECASE), "quyền đơn phương chấm dứt hợp đồng lao động của người lao động không cần báo trước"),
    (re.compile(r"\bđuổi\s+việc\b", re.IGNORECASE), "đơn phương chấm dứt hợp đồng lao động trái pháp luật sa thải"),
    (re.compile(r"\b(?:nợ|chậm)\s+lương\b", re.IGNORECASE), "không được trả đủ lương hoặc trả lương không đúng thời hạn"),
    (re.compile(r"\b(?:sổ\s+đỏ|sổ\s+hồng)\b", re.IGNORECASE), "giấy chứng nhận quyền sử dụng đất"),
    (re.compile(r"\bly\s+hôn\s+đơn\s+phương\b", re.IGNORECASE), "ly hôn theo yêu cầu của một bên"),
]

PROVINCE_MENTION_REGEX = re.compile(
    r"\b(?:tỉnh|ubnd\s+tỉnh|hđnd\s+tỉnh|thành\s+phố|tp\.?\s*hcm|hà\s+nội|đà\s+nẵng|hải\s+phòng|cần\s+thơ)\b",
    re.IGNORECASE,
)

_SCHEMA_READY = False
_WEB_STATS_CACHE: Tuple[float, Dict[str, Any]] = (0.0, {})
_DISCOVERED_MODELS_CACHE: Dict[str, Tuple[float, List[str]]] = {}


# ==============================================================================
# 1. QUẢN LÝ CẤU HÌNH GEMINI API & XÁC THỰC CHUYÊN GIA
# ==============================================================================
def _load_chat_config() -> Dict[str, str]:
    cfg: Dict[str, str] = {
        "gemini_api_key": os.getenv("GEMINI_API_KEY", "").strip(),
        "gemini_model": os.getenv("GEMINI_MODEL", "auto").strip() or "auto",
        "expert_password": os.getenv("EXPERT_PASSWORD", "tracuuvbpl2026").strip() or "tracuuvbpl2026",
    }
    if CHAT_CONFIG_PATH.is_file():
        try:
            saved = json.loads(CHAT_CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                if str(saved.get("gemini_api_key", "")).strip():
                    cfg["gemini_api_key"] = str(saved["gemini_api_key"]).strip()
                if str(saved.get("gemini_model", "")).strip():
                    cfg["gemini_model"] = str(saved["gemini_model"]).strip()
                if str(saved.get("expert_password", "")).strip():
                    cfg["expert_password"] = str(saved["expert_password"]).strip()
        except Exception as exc:
            logger.warning("Không thể đọc chat_config.json: %s", exc)
    return cfg


def _save_chat_config(updates: Dict[str, str]) -> Dict[str, str]:
    current = _load_chat_config()
    current.update({k: v for k, v in updates.items() if v is not None})
    CHAT_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CHAT_CONFIG_PATH.write_text(
        json.dumps(current, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return current


def _make_expert_token(password: str) -> str:
    return hmac.new(
        TOKEN_SALT.encode("utf-8"),
        password.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _verify_expert_token(x_expert_token: Optional[str]) -> None:
    cfg = _load_chat_config()
    expected = _make_expert_token(cfg["expert_password"])
    if not x_expert_token or not hmac.compare_digest(x_expert_token.strip(), expected):
        raise HTTPException(
            status_code=401,
            detail="Mã xác thực Chuyên gia không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.",
        )


# ==============================================================================
# 2. KHỞI TẠO BẢNG POSTGRESQL TỰ ĐỘNG (KHÔNG CẦN CHẠY MIGRATION THỦ CÔNG)
# ==============================================================================
async def ensure_chat_tables(conn: Optional[asyncpg.Connection] = None) -> None:
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return

    ddl = """
    CREATE TABLE IF NOT EXISTS chat_sessions (
        session_id VARCHAR(64) PRIMARY KEY,
        visitor_name VARCHAR(120) NOT NULL DEFAULT 'Khách truy cập',
        visitor_contact VARCHAR(160),
        mode VARCHAR(24) NOT NULL DEFAULT 'ai',
        unread_for_expert INTEGER NOT NULL DEFAULT 0,
        unread_for_visitor INTEGER NOT NULL DEFAULT 0,
        last_message_preview TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE INDEX IF NOT EXISTS idx_chat_sessions_updated_at
        ON chat_sessions (updated_at DESC);

    CREATE TABLE IF NOT EXISTS chat_messages (
        id SERIAL PRIMARY KEY,
        session_id VARCHAR(64) NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
        sender_role VARCHAR(24) NOT NULL,
        content TEXT NOT NULL,
        citations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
        suggest_expert BOOLEAN NOT NULL DEFAULT FALSE,
        model_used VARCHAR(80),
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id
        ON chat_messages (session_id, id ASC);
    """
    if conn is not None:
        await conn.execute(ddl)
    elif db_manager.pool is not None:
        async with db_manager.pool.acquire() as pool_conn:
            await pool_conn.execute(ddl)
    _SCHEMA_READY = True


def _row_to_session_summary(row: asyncpg.Record) -> ChatSessionSummary:
    return ChatSessionSummary(
        session_id=str(row["session_id"]),
        visitor_name=str(row["visitor_name"] or "Khách truy cập"),
        visitor_contact=row["visitor_contact"],
        mode=str(row["mode"] or "ai"),
        unread_for_expert=int(row["unread_for_expert"] or 0),
        unread_for_visitor=int(row["unread_for_visitor"] or 0),
        last_message_preview=row["last_message_preview"],
        created_at=row["created_at"].isoformat(),
        updated_at=row["updated_at"].isoformat(),
    )


def _row_to_message_out(row: asyncpg.Record) -> ChatMessageOut:
    raw_citations = row["citations_json"]
    if isinstance(raw_citations, str):
        try:
            parsed_list = json.loads(raw_citations)
        except Exception:
            parsed_list = []
    elif isinstance(raw_citations, list):
        parsed_list = raw_citations
    else:
        parsed_list = []

    citations = [ChatCitation(**c) for c in parsed_list if isinstance(c, dict)]
    return ChatMessageOut(
        id=int(row["id"]),
        session_id=str(row["session_id"]),
        sender_role=str(row["sender_role"]),
        content=str(row["content"]),
        citations=citations,
        suggest_expert=bool(row["suggest_expert"]),
        model_used=row["model_used"],
        created_at=row["created_at"].isoformat(),
    )


# ==============================================================================
# 3. BỘ TRUY XUẤT TRI THỨC THỜI GIAN THỰC TỪ POSTGRESQL & WEBSITE (DYNAMIC RAG)
# ==============================================================================
async def _get_live_web_and_db_snapshot(conn: asyncpg.Connection) -> Dict[str, Any]:
    """Lấy số liệu thực tế từ PostgreSQL (cache ngắn 20 giây) để AI luôn nắm chính xác dữ liệu mới nhất."""
    global _WEB_STATS_CACHE
    now = time.monotonic()
    if _WEB_STATS_CACHE[1] and (now - _WEB_STATS_CACHE[0] < 20.0):
        return _WEB_STATS_CACHE[1]

    doc_count = int(await conn.fetchval("SELECT COUNT(*) FROM legal_documents;") or 0)
    clause_count = int(await conn.fetchval("SELECT COUNT(*) FROM legal_clauses;") or 0)
    amendment_clause_count = int(
        await conn.fetchval(
            "SELECT COUNT(*) FROM legal_clauses WHERE previous_version_text IS NOT NULL AND btrim(previous_version_text) <> '';"
        )
        or 0
    )
    type_rows = await conn.fetch(
        """
        SELECT doc_type, COUNT(*)::int AS cnt
        FROM legal_documents
        GROUP BY doc_type
        ORDER BY cnt DESC;
        """
    )
    status_rows = await conn.fetch(
        """
        SELECT status, COUNT(*)::int AS cnt
        FROM legal_documents
        GROUP BY status
        ORDER BY cnt DESC;
        """
    )
    recent_docs = await conn.fetch(
        """
        SELECT doc_number, title, doc_type, issuing_body, issued_date, effective_date, status
        FROM legal_documents
        ORDER BY issued_date DESC NULLS LAST, id DESC
        LIMIT 6;
        """
    )

    snapshot: Dict[str, Any] = {
        "doc_count": doc_count,
        "clause_count": clause_count,
        "amendment_clause_count": amendment_clause_count,
        "target_total_docs": TOTAL_TARGET_VBQPPL,
        "scheduler_active": ingest_scheduler.scheduler_active,
        "interval_minutes": max(1, ingest_scheduler.interval_seconds // 60),
        "by_type": [f"{r['doc_type']}: {int(r['cnt']):,}".replace(",", ".") for r in type_rows],
        "by_status": [f"{r['status']}: {int(r['cnt']):,}".replace(",", ".") for r in status_rows],
        "recent_docs": [
            f"[{r['doc_number']}] {r['title']} ({r['doc_type']} - {r['issuing_body']}, hiệu lực: {r['effective_date']}, {r['status']})"
            for r in recent_docs
        ],
    }
    _WEB_STATS_CACHE = (now, snapshot)
    return snapshot


def _build_contextual_search_query(current_msg: str, recent_history: List[Dict[str, str]]) -> str:
    """Kết hợp ngữ cảnh câu hỏi trước nếu người dùng hỏi nối tiếp ngắn (VD: 'còn ô tô thì sao?', 'mức phạt bao nhiêu?')."""
    clean = current_msg.strip()
    words = clean.split()
    follow_up_markers = (
        "còn ",
        "thế còn",
        "vậy còn",
        "điều đó",
        "điều này",
        "văn bản đó",
        "văn bản này",
        "luật đó",
        "nghị định đó",
        "trường hợp đó",
        "ở trên",
        "như trên",
        "sửa đổi gì",
        "còn hiệu lực không",
    )
    is_short_followup = len(words) <= 8 or any(m in clean.lower() for m in follow_up_markers)
    if not is_short_followup or not recent_history:
        return clean

    prev_user_msgs = [
        h["content"].strip()
        for h in recent_history[-4:]
        if h.get("role") == "user" and h.get("content")
    ]
    if not prev_user_msgs:
        return clean
    last_topic = prev_user_msgs[-1][:140]
    return f"{last_topic} {clean}"


async def retrieve_postgresql_rag_context(
    conn: asyncpg.Connection,
    user_message: str,
    recent_history: List[Dict[str, str]],
) -> Tuple[str, List[ChatCitation]]:
    """
    Truy xuất đa tầng trực tiếp trên PostgreSQL:
    1. Số liệu thống kê thực tế & hướng dẫn đầy đủ các tính năng của website SmartLegal VN (`tracuuvbpl.id.vn`).
    2. Tra cứu đích danh Số hiệu văn bản + Điều + Khoản nếu người dùng nêu cụ thể.
    3. Tra cứu danh mục văn bản trong DB nếu người dùng hỏi theo Cơ quan ban hành / Tỉnh thành / Loại văn bản / Văn bản sắp có hiệu lực.
    4. Hybrid Search (Vector AI `BAAI/bge-m3` + Full-Text Search RRF + Dẫn truyền điều khoản + Cặp khung tiền phạt VPHC).
    """
    snapshot = await _get_live_web_and_db_snapshot(conn)
    contextual_q = _build_contextual_search_query(user_message, recent_history)

    collected_clauses: List[Dict[str, Any]] = []
    seen_clause_ids: set[int] = set()
    extra_db_facts: List[str] = []

    # Tầng A: Bắt chính xác Số ký hiệu văn bản / Điều / Khoản trong câu hỏi hoặc ngữ cảnh liền trước
    doc_num_matches = DOC_NUMBER_REGEX.findall(contextual_q)
    art_match = ARTICLE_NUM_REGEX.search(user_message) or ARTICLE_NUM_REGEX.search(contextual_q)
    clause_match = CLAUSE_NUM_REGEX.search(user_message)

    if doc_num_matches:
        target_doc_num = doc_num_matches[-1].strip()
        params: List[Any] = [f"%{target_doc_num}%"]
        art_sql = ""
        if art_match:
            params.append(int(art_match.group(1)))
            art_sql += f" AND c.article_number = ${len(params)}"
        if clause_match:
            params.append(int(clause_match.group(1)))
            art_sql += f" AND c.clause_number = ${len(params)}"

        exact_rows = await conn.fetch(
            f"""
            SELECT
                c.id AS clause_id,
                c.document_id,
                d.doc_number,
                d.title AS doc_title,
                d.doc_type,
                d.issuing_body,
                d.field_sector,
                d.issued_date,
                d.effective_date,
                d.status,
                c.article_number,
                c.article_title,
                c.clause_number,
                c.content_raw,
                c.previous_version_text
            FROM legal_clauses c
            JOIN legal_documents d ON d.id = c.document_id
            WHERE d.doc_number ILIKE $1 {art_sql}
            ORDER BY c.article_number ASC, c.clause_number ASC
            LIMIT 6;
            """,
            *params,
        )
        for r in exact_rows:
            cid = int(r["clause_id"])
            if cid not in seen_clause_ids:
                seen_clause_ids.add(cid)
                collected_clauses.append(dict(r))

    # Tầng B: Nếu người dùng hỏi thống kê cụ thể về văn bản của một cơ quan / lĩnh vực / hiệu lực trong web
    msg_lower = user_message.lower()
    if any(
        kw in msg_lower
        for kw in (
            "có văn bản nào",
            "những văn bản nào",
            "danh sách văn bản",
            "sắp có hiệu lực",
            "chưa có hiệu lực",
            "hết hiệu lực",
            "mới nhất",
            "của bộ ",
            "của ubnd ",
            "của chính phủ",
            "của quốc hội",
        )
    ):
        status_filter: Optional[str] = None
        if "sắp có hiệu lực" in msg_lower or "chưa có hiệu lực" in msg_lower:
            status_filter = "Chưa có hiệu lực"
        elif "hết hiệu lực" in msg_lower:
            status_filter = "Hết hiệu lực"

        if status_filter:
            stat_docs = await conn.fetch(
                """
                SELECT doc_number, title, doc_type, issuing_body, issued_date, effective_date, status
                FROM legal_documents
                WHERE status ILIKE $1
                ORDER BY effective_date DESC NULLS LAST
                LIMIT 8;
                """,
                f"%{status_filter}%",
            )
            if stat_docs:
                extra_db_facts.append(
                    f"Các văn bản trạng thái '{status_filter}' tiêu biểu trong CSDL: "
                    + "; ".join(
                        f"[{d['doc_number']}] {d['title']} ({d['issuing_body']}, hiệu lực {d['effective_date']})"
                        for d in stat_docs
                    )
                )

    # Tầng C: Hybrid Search (Vector BAAI/bge-m3 + PostgreSQL FTS RRF + Cross-Reference + Khung mức phạt)
    expanded_q = contextual_q
    for pat, statutory_phrase in COLLOQUIAL_TO_STATUTORY_EXPANSIONS:
        if pat.search(expanded_q):
            expanded_q = pat.sub(statutory_phrase, expanded_q)

    asks_local = bool(PROVINCE_MENTION_REGEX.search(contextual_q))

    try:
        # Ưu tiên tìm văn bản cấp Trung ương trước (search.py đã tự xếp văn bản 'Còn hiệu lực' và Luật/Nghị định lên đầu)
        primary_res = await hybrid_search(
            q=expanded_q[:280],
            doc_type=None,
            issuing_body=None,
            status=None,
            field_sector=None,
            db_level=None if asks_local else "central",
            province=None,
            issued_from=None,
            issued_to=None,
            effective_from=None,
            effective_to=None,
            expired_from=None,
            expired_to=None,
            search_in="all",
            match_mode="ai_hybrid",
            sort_by="relevance",
            limit=20,
            conn=conn,
        )
        candidate_items = list(primary_res.results)

        # Nếu kho Trung ương có ít hơn 3 điều khoản khớp thì mở rộng toàn bộ CSDL (cả Địa phương)
        if len(candidate_items) < 3:
            broad_res = await hybrid_search(
                q=expanded_q[:280],
                doc_type=None,
                issuing_body=None,
                status=None,
                field_sector=None,
                db_level=None,
                province=None,
                issued_from=None,
                issued_to=None,
                effective_from=None,
                effective_to=None,
                expired_from=None,
                expired_to=None,
                search_in="all",
                match_mode="ai_hybrid",
                sort_by="relevance",
                limit=15,
                conn=conn,
            )
            candidate_items.extend(broad_res.results)

        # Ưu tiên pháp lý thông minh: Văn bản Còn hiệu lực & Mới ban hành xếp trên các văn bản đời cũ đã bị thay thế
        superseded_nums = {
            rep.strip().upper()
            for it in candidate_items
            for rep in (it.replaced_documents or [])
            if rep and rep.strip()
        }

        def _legal_recency_priority(it: Any) -> float:
            eff_year = it.effective_date.year if getattr(it, "effective_date", None) else 2010
            valid_bonus = 0.045 if str(it.status) == "Còn hiệu lực" else 0.0
            year_bonus = min(0.036, max(0, eff_year - 2006) * 0.0018)
            superseded_penalty = -0.055 if str(it.doc_number).strip().upper() in superseded_nums else 0.0
            return float(it.rrf_score) + valid_bonus + year_bonus + superseded_penalty

        candidate_items.sort(key=_legal_recency_priority, reverse=True)

        for item in candidate_items:
            if item.clause_id not in seen_clause_ids:
                seen_clause_ids.add(item.clause_id)
                collected_clauses.append(
                    {
                        "clause_id": item.clause_id,
                        "document_id": item.document_id,
                        "doc_number": item.doc_number,
                        "doc_title": item.doc_title,
                        "doc_type": item.doc_type,
                        "issuing_body": item.issuing_body,
                        "field_sector": item.field_sector,
                        "issued_date": item.issued_date,
                        "effective_date": item.effective_date,
                        "status": item.status,
                        "article_number": item.article_number,
                        "article_title": item.article_title,
                        "clause_number": item.clause_number,
                        "content_raw": item.content_raw,
                        "previous_version_text": item.previous_version_text,
                    }
                )
    except Exception as exc:
        logger.warning("Hybrid RAG search cảnh báo: %s", exc)

    top_clauses = collected_clauses[:7]

    # Tạo danh sách Citation gọn đẹp để người dùng bấm mở thẳng văn bản trên giao diện Web
    is_pure_web_greeting = (
        len(user_message.strip().split()) <= 4
        and any(g in msg_lower for g in ("xin chào", "chào bạn", "hello", "hi", "alo"))
    ) or (
        any(wk in msg_lower for wk in WEB_META_KEYWORDS)
        and not doc_num_matches
        and not any(lk in msg_lower for lk in ("điều ", "phạt", "luật ", "nghị định", "thông tư"))
    )

    citations: List[ChatCitation] = []
    if not is_pure_web_greeting:
        for c in top_clauses[:4]:
            raw_txt = str(c.get("content_raw") or "").strip()
            excerpt = raw_txt[:220] + ("..." if len(raw_txt) > 220 else "")
            citations.append(
                ChatCitation(
                    clause_id=int(c["clause_id"]),
                    document_id=int(c["document_id"]),
                    doc_number=str(c["doc_number"]),
                    doc_title=str(c["doc_title"]),
                    doc_type=str(c["doc_type"]),
                    status=str(c["status"]),
                    article_number=int(c["article_number"]),
                    article_title=str(c["article_title"]),
                    clause_number=int(c["clause_number"]),
                    excerpt=excerpt,
                    has_amendment=bool(
                        c.get("previous_version_text") and str(c["previous_version_text"]).strip()
                    ),
                )
            )

    # Xây dựng khối ngữ cảnh RAG chuẩn xác để truyền vào Gemini
    clauses_context_lines: List[str] = []
    for idx, c in enumerate(top_clauses, start=1):
        prev_note = ""
        if c.get("previous_version_text") and str(c["previous_version_text"]).strip():
            prev_short = str(c["previous_version_text"]).strip()[:350]
            prev_note = f"\n   - Nội dung bản TRƯỚC sửa đổi: {prev_short}"
        clauses_context_lines.append(
            f"[{idx}] Văn bản: {c['doc_title']} | Số hiệu: {c['doc_number']} | Loại: {c['doc_type']} | "
            f"Cơ quan ban hành: {c.get('issuing_body') or 'N/A'} | Hiệu lực từ: {c.get('effective_date')} | "
            f"Tình trạng: {c['status']}\n"
            f"   - Vị trí: Điều {c['article_number']} ({c['article_title']}) - Khoản {c['clause_number']}\n"
            f"   - Nội dung điều khoản: {str(c['content_raw'])[:950]}"
            f"{prev_note}"
        )

    doc_count_fmt = f"{snapshot['doc_count']:,}".replace(",", ".")
    clause_count_fmt = f"{snapshot['clause_count']:,}".replace(",", ".")
    target_fmt = f"{snapshot['target_total_docs']:,}".replace(",", ".")
    amend_fmt = f"{snapshot['amendment_clause_count']:,}".replace(",", ".")

    rag_context = (
        "=== THÔNG TIN & SỐ LIỆU THỰC TẾ CỦA WEBSITE SMARTLEGAL VN (https://tracuuvbpl.id.vn) ===\n"
        f"- Tên nền tảng: SmartLegal VN (Tên miền: https://tracuuvbpl.id.vn)\n"
        f"- Dữ liệu hiện có trực tiếp trong PostgreSQL: {doc_count_fmt} văn bản pháp luật với {clause_count_fmt} điều khoản toàn văn "
        f"(và đang tự động nạp nền liên tục {snapshot['interval_minutes']} phút/lần hướng tới trọn bộ {target_fmt} văn bản của kho dữ liệu).\n"
        f"- Số điều khoản có dữ liệu đối chiếu Sửa đổi bổ sung: {amend_fmt} điều khoản.\n"
        f"- Phân bổ theo 12 loại văn bản hiện có trong DB: {', '.join(snapshot['by_type'])}.\n"
        f"- Phân bổ theo tình trạng hiệu lực: {', '.join(snapshot['by_status'])}.\n"
        f"- Các văn bản mới cập nhật gần đây: {'; '.join(snapshot['recent_docs'][:4])}.\n"
        "- Các chức năng chính trên website SmartLegal VN:\n"
        "  1. Tab 'Tra cứu': Tìm kiếm thông minh kết hợp Từ khóa chính xác, Chứa các từ và AI Ngữ nghĩa (BAAI/bge-m3 + PostgreSQL FTS RRF); "
        "Bộ lọc nâng cao theo đúng 12 Loại văn bản gắn với Cơ quan có thẩm quyền ban hành theo pháp luật Việt Nam, lọc cấp Trung ương / Địa phương (63 tỉnh thành), Lĩnh vực, Tình trạng hiệu lực và Khoảng ngày ban hành/hiệu lực.\n"
        "  2. Tab 'Đọc văn bản': Đọc toàn văn theo Cây mục lục Chương -> Điều -> Khoản; bấm trực tiếp vào điều khoản viện dẫn (tô nổi) để xem nhanh nội dung dẫn chiếu chéo ngay tại chỗ.\n"
        "  3. Tab 'Sửa đổi bổ sung': So sánh song song Bản trước sửa đổi và Bản hiện hành, tô nổi từng từ thay đổi, có bộ lọc cơ bản và chế độ 'Chỉ hiện đoạn có thay đổi'.\n"
        "  4. Khung 'Tư vấn AI & Chuyên gia': Tư vấn sơ bộ bám sát dữ liệu PostgreSQL và hỗ trợ bấm 'Liên hệ Chuyên gia' để nhắn tin trực tiếp với chuyên gia ngay trong khung chat.\n"
    )
    if extra_db_facts:
        rag_context += "\n=== TRUY VẤN THỐNG KÊ BỔ SUNG TỪ POSTGRESQL ===\n" + "\n".join(extra_db_facts) + "\n"

    rag_context += "\n=== CÁC ĐIỀU KHOẢN PHÁP LUẬT TRÍCH XUẤT TỪ POSTGRESQL ===\n"
    if clauses_context_lines:
        rag_context += "\n\n".join(clauses_context_lines)
    else:
        rag_context += "(Không tìm thấy điều khoản khớp trực tiếp từ khóa này trong các văn bản đã nạp hiện tại.)"

    return rag_context, citations


# ==============================================================================
# 4. TÍCH HỢP GEMINI API VỚI MODEL CAO NHẤT + TỰ ĐỘNG DỰ PHÒNG QUOTA
# ==============================================================================
def _discover_ranked_gemini_models_sync(api_key: str, preferred_model: str) -> List[str]:
    """Tự động kiểm tra danh sách model mở trên API Key và xếp hạng từ cao nhất xuống."""
    now = time.monotonic()
    key_fingerprint = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]
    cached = _DISCOVERED_MODELS_CACHE.get(key_fingerprint)

    discovered: List[str] = []
    if cached and (now - cached[0] < 1800.0):
        discovered = list(cached[1])
    else:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={urllib.parse.quote(api_key)}"
        req = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                available_names: List[str] = []
                for m in data.get("models", []):
                    methods = m.get("supportedGenerationMethods") or []
                    if "generateContent" not in methods:
                        continue
                    name = str(m.get("name") or "").replace("models/", "").strip()
                    low = name.lower()
                    if any(skip in low for skip in ("tts", "image", "imagen", "embedding", "aqa", "audio", "robotics", "computer-use")):
                        continue
                    if name.startswith("gemini-"):
                        available_names.append(name)

                # Xếp hạng theo bảng ưu tiên cao nhất trước
                ranked: List[str] = []
                for target in GEMINI_MODEL_PRIORITY:
                    for avail in available_names:
                        if avail == target and avail not in ranked:
                            ranked.append(avail)
                    for avail in available_names:
                        if avail.startswith(target) and avail not in ranked:
                            ranked.append(avail)

                # Bổ sung các model pro/flash mới khác nếu Google vừa phát hành thêm
                for avail in sorted(available_names, reverse=True):
                    if avail not in ranked and ("pro" in avail or "carbon" in avail or "neon" in avail or "hydrogen" in avail or "flash" in avail):
                        ranked.append(avail)

                if ranked:
                    discovered = ranked
                    _DISCOVERED_MODELS_CACHE[key_fingerprint] = (now, discovered)
        except Exception as exc:
            logger.warning("Không thể truy vấn danh sách model Gemini (dùng bảng mặc định): %s", exc)

    base_chain = discovered if discovered else list(GEMINI_MODEL_PRIORITY)
    if preferred_model and preferred_model.lower() != "auto":
        clean_pref = preferred_model.replace("models/", "").strip()
        return [clean_pref] + [m for m in base_chain if m != clean_pref]
    return base_chain


def _call_gemini_generate_sync(
    api_key: str,
    candidate_models: List[str],
    system_instruction: str,
    conversation_contents: List[Dict[str, Any]],
) -> Tuple[str, str]:
    """Gọi Gemini REST API v1beta, tự động thử model cao nhất và chuyển tiếp mượt nếu model preview hết quota."""
    last_error = ""
    for model_name in candidate_models[:6]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model_name)}:generateContent?key={urllib.parse.quote(api_key)}"
        )
        payload = {
            "systemInstruction": {
                "parts": [{"text": system_instruction}],
            },
            "contents": conversation_contents,
            "generationConfig": {
                "temperature": 0.15,
                "topP": 0.9,
                "maxOutputTokens": 1500,
            },
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=35) as resp:
                resp_json = json.loads(resp.read().decode("utf-8"))
                candidates = resp_json.get("candidates") or []
                if not candidates:
                    last_error = f"Model {model_name} không trả về nội dung."
                    continue
                parts = (candidates[0].get("content") or {}).get("parts") or []
                texts = [str(p.get("text") or "") for p in parts if "text" in p and not p.get("thought")]
                if not texts:
                    texts = [str(p.get("text") or "") for p in parts if "text" in p]
                final_text = "\n".join(t for t in texts if t).strip()
                if final_text:
                    return final_text, model_name
        except urllib.error.HTTPError as http_err:
            err_body = ""
            try:
                err_body = http_err.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                pass
            last_error = f"HTTP {http_err.code} ({model_name}): {err_body}"
            # Nếu key sai hoàn toàn (400 API_KEY_INVALID) thì dừng ngay không thử lại vô ích
            if http_err.code == 400 and "API_KEY_INVALID" in err_body:
                raise RuntimeError("GEMINI_API_KEY không hợp lệ. Vui lòng kiểm tra lại khóa API trong mục Cấu hình Chuyên gia.")
            logger.info("Chuyển model Gemini kế tiếp do %s", last_error)
            continue
        except Exception as exc:
            last_error = f"{model_name}: {exc}"
            continue

    raise RuntimeError(f"Không thể gọi Gemini API ({last_error})")


def _build_local_rag_fallback_answer(
    user_message: str,
    citations: List[ChatCitation],
    rag_context: str,
    needs_expert: bool,
) -> str:
    """Trả lời dự phòng trực tiếp từ PostgreSQL RAG khi chủ web chưa nhập GEMINI_API_KEY."""
    msg_lower = user_message.lower().strip()

    if any(wk in msg_lower for wk in WEB_META_KEYWORDS):
        lines = [line for line in rag_context.splitlines() if line.startswith("- ") or line.startswith("  ")]
        summary_block = "\n".join(lines[:10])
        return (
            "Dưới đây là thông tin thực tế trực tiếp từ hệ thống **SmartLegal VN (`tracuuvbpl.id.vn`)**:\n\n"
            f"{summary_block}\n\n"
            "Bạn có thể hỏi bất kỳ tình huống pháp luật nào hoặc bấm **Liên hệ Chuyên gia** ngay trên khung chat nếu cần hỗ trợ chuyên sâu."
        )

    if not citations:
        return (
            "Hiện tại trong các văn bản đã nạp vào CSDL PostgreSQL chưa tìm thấy điều khoản khớp trực tiếp với câu hỏi này "
            "(hệ thống vẫn đang tiếp tục nạp tự động hướng tới 170.824 văn bản).\n\n"
            "Để được giải đáp chính xác cho trường hợp của bạn, bạn hãy bấm nút **Liên hệ Chuyên gia** bên dưới để nhắn tin trực tiếp với chuyên gia ngay trên khung chat này nhé!"
        )

    top = citations[0]
    bullet_lines = [
        f"- **Điều {c.article_number} ({c.article_title}) – Khoản {c.clause_number}**, văn bản **{c.doc_number}** (*{c.status}*): {c.excerpt}"
        for c in citations[:3]
    ]
    advice_tail = (
        "\n\n*Lưu ý: Thông tin trên ở phạm vi tra cứu & tư vấn sơ bộ từ kho dữ liệu pháp luật trên hệ thống. "
        "Nếu hồ sơ/tình huống của bạn cần phân tích chuyên sâu, hãy bấm **Liên hệ Chuyên gia** bên dưới để trao đổi trực tiếp.*"
    )
    if needs_expert:
        advice_tail = (
            "\n\n👉 **Khuyến nghị:** Vấn đề bạn nêu mang tính chất chuyên sâu/hồ sơ cụ thể. "
            "Bạn hãy bấm nút **Liên hệ Chuyên gia** ngay bên dưới để nhắn tin trực tiếp với chuyên gia trên khung chat này!"
        )

    return (
        f"Theo dữ liệu pháp luật hiện có trong hệ thống (trọng tâm tại **Điều {top.article_number} Khoản {top.clause_number} – {top.doc_number}**):\n\n"
        + "\n".join(bullet_lines)
        + advice_tail
    )


async def generate_legal_advisor_reply(
    conn: asyncpg.Connection,
    user_message: str,
    recent_history: List[Dict[str, str]],
) -> Tuple[str, List[ChatCitation], bool, str]:
    """Sinh câu trả lời tư vấn chuẩn trọng tâm bằng Gemini Model cao nhất + dữ liệu PostgreSQL."""
    msg_lower = user_message.lower()
    needs_expert = any(kw in msg_lower for kw in DEEP_CASE_KEYWORDS)

    if any(p in msg_lower for p in DIRECT_HANDOVER_PHRASES):
        return (
            "Mình sẵn sàng kết nối bạn với **Chuyên gia Pháp lý** ngay tại khung chat này!\n\n"
            "Bạn hãy bấm nút **\"👨‍⚖️ Nhắn tin trực tiếp với Chuyên gia\"** ngay bên dưới (có thể để lại Tên/SĐT nếu muốn), "
            "sau đó gõ nội dung cần tư vấn — chuyên gia sẽ phản hồi trực tiếp cho bạn ngay tại đây.",
            [],
            True,
            "system-handover",
        )

    rag_context, citations = await retrieve_postgresql_rag_context(conn, user_message, recent_history)
    cfg = _load_chat_config()
    api_key = cfg["gemini_api_key"]

    if not api_key:
        fallback_text = _build_local_rag_fallback_answer(user_message, citations, rag_context, needs_expert)
        return fallback_text, citations, needs_expert or (len(citations) == 0), "postgresql-rag-direct"

    system_instruction = (
        "Bạn là Trợ lý Tư vấn Pháp luật AI chính thức của nền tảng SmartLegal VN (https://tracuuvbpl.id.vn).\n"
        "NHIỆM VỤ & NGUYÊN TẮC BẮT BUỘC:\n"
        "1. BÁM SÁT DỮ LIỆU THỰC TẾ 100%:\n"
        "   - Chỉ trả lời dựa trên [THÔNG TIN & SỐ LIỆU THỰC TẾ CỦA WEBSITE] và [CÁC ĐIỀU KHOẢN PHÁP LUẬT TRÍCH XUẤT TỪ POSTGRESQL] được đính kèm.\n"
        "   - Tuyệt đối KHÔNG tự bịa số hiệu văn bản, số Điều, số Khoản hay mức tiền phạt không nằm trong ngữ cảnh trích xuất.\n"
        "   - Nếu câu hỏi về một văn bản/quy định chưa có trong kết quả trích xuất hiện tại, hãy nói rõ trong kho dữ liệu đã nạp hiện chưa có điều khoản khớp trực tiếp (hệ thống đang tiếp tục nạp tự động tới 170.824 văn bản) và mời người dùng kết nối Chuyên gia.\n"
        "   - Nếu người dùng hỏi về trang web (có bao nhiêu văn bản, gồm những loại văn bản nào, tính năng gì, cách dùng Tra cứu / Đọc văn bản / Sửa đổi bổ sung / Chat chuyên gia), hãy trả lời đầy đủ, chính xác theo đúng số liệu thời gian thực được cung cấp.\n"
        "2. HIỂU CÂU HỎI ĐỜI THƯỜNG & TRẢ LỜI ĐÚNG TRỌNG TÂM:\n"
        "   - Đi thẳng vào kết luận/câu trả lời cốt lõi ngay 1-2 câu đầu tiên (mức phạt cụ thể, được hay không được, điều kiện cần thiết).\n"
        "   - Trình bày ngắn gọn, súc tích bằng gạch đầu dòng, in đậm (**...**) các mức phạt, thời hạn và căn cứ pháp lý (Khoản, Điều, Số hiệu văn bản, Tình trạng hiệu lực).\n"
        "   - Nếu điều khoản trích xuất có 'Nội dung bản TRƯỚC sửa đổi', hãy nêu ngắn gọn điểm thay đổi mới đáng chú ý.\n"
        "3. PHẠM VI TƯ VẤN SƠ BỘ & CHUYỂN GIAO CHUYÊN GIA:\n"
        "   - Bạn CHỈ thực hiện tư vấn pháp lý sơ bộ / cung cấp quy định tham khảo.\n"
        "   - Nếu người dùng hỏi tình huống tranh chấp thực tế phức tạp, khởi kiện/tố tụng, bào chữa, soạn thảo/rà soát hợp đồng riêng, chia thừa kế/đất đai phức tạp hoặc muốn tư vấn sâu hơn: sau khi nêu khung quy định cơ bản, hãy mời họ bấm nút 'Liên hệ Chuyên gia' để nhắn tin trực tiếp với chuyên gia ngay trên khung chat này, và đặt thẻ [GOI_Y_CHUYEN_GIA] ở cuối câu trả lời.\n"
    )

    contents: List[Dict[str, Any]] = []
    for h in recent_history[-6:]:
        role = "model" if h.get("role") in ("ai", "expert") else "user"
        txt = str(h.get("content") or "").strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt[:1200]}]})

    grounded_user_prompt = (
        f"{rag_context}\n\n"
        f"=== CÂU HỎI HIỆN TẠI CỦA NGƯỜI DÙNG ===\n{user_message.strip()}"
    )
    contents.append({"role": "user", "parts": [{"text": grounded_user_prompt}]})

    try:
        candidates = await asyncio.to_thread(
            _discover_ranked_gemini_models_sync,
            api_key,
            cfg["gemini_model"],
        )
        answer_text, used_model = await asyncio.to_thread(
            _call_gemini_generate_sync,
            api_key,
            candidates,
            system_instruction,
            contents,
        )
        if "[GOI_Y_CHUYEN_GIA]" in answer_text:
            needs_expert = True
            answer_text = answer_text.replace("[GOI_Y_CHUYEN_GIA]", "").strip()
        return answer_text, citations, needs_expert, used_model
    except Exception as exc:
        logger.warning("Gemini API gặp lỗi, chuyển sang tổng hợp trực tiếp PostgreSQL RAG: %s", exc)
        fallback_text = _build_local_rag_fallback_answer(user_message, citations, rag_context, needs_expert)
        return fallback_text, citations, needs_expert, "postgresql-rag-fallback"


# ==============================================================================
# 5. API DÀNH CHO KHÁCH TRUY CẬP WEBSITE (AI TƯ VẤN + CHAT TRỰC TIẾP CHUYÊN GIA)
# ==============================================================================
async def _get_or_create_session(
    conn: asyncpg.Connection,
    session_id: str,
    visitor_name: Optional[str] = None,
    visitor_contact: Optional[str] = None,
) -> asyncpg.Record:
    await ensure_chat_tables(conn)
    row = await conn.fetchrow(
        "SELECT * FROM chat_sessions WHERE session_id = $1;",
        session_id,
    )
    if row is None:
        clean_name = (visitor_name or "").strip() or f"Khách #{session_id[:6].upper()}"
        clean_contact = (visitor_contact or "").strip() or None
        row = await conn.fetchrow(
            """
            INSERT INTO chat_sessions (session_id, visitor_name, visitor_contact, mode)
            VALUES ($1, $2, $3, 'ai')
            RETURNING *;
            """,
            session_id,
            clean_name,
            clean_contact,
        )
        # Tin nhắn chào mừng mặc định
        welcome_text = (
            "Xin chào! Mình là **Trợ lý Pháp lý AI của SmartLegal VN**.\n\n"
            "- Mình hỗ trợ **tra cứu & tư vấn sơ bộ** dựa trực tiếp trên kho dữ liệu văn bản pháp luật trong hệ thống và hướng dẫn sử dụng mọi tính năng của website.\n"
            "- Nếu bạn cần **tư vấn chuyên sâu**, bạn có thể bấm nút **\"Liên hệ Chuyên gia\"** bất cứ lúc nào để nhắn tin trực tiếp với chuyên gia ngay trên khung chat này!"
        )
        await conn.execute(
            """
            INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert, model_used)
            VALUES ($1, 'ai', $2, '[]'::jsonb, FALSE, 'welcome');
            """,
            session_id,
            welcome_text,
        )
    else:
        updates: List[str] = []
        args: List[Any] = [session_id]
        if visitor_name and visitor_name.strip():
            args.append(visitor_name.strip())
            updates.append(f"visitor_name = ${len(args)}")
        if visitor_contact and visitor_contact.strip():
            args.append(visitor_contact.strip())
            updates.append(f"visitor_contact = ${len(args)}")
        if updates:
            row = await conn.fetchrow(
                f"UPDATE chat_sessions SET {', '.join(updates)} WHERE session_id = $1 RETURNING *;",
                *args,
            )
    return row


@router.get("/chat/session/{session_id}", response_model=ChatSessionDetailOut)
async def get_visitor_chat_session(
    session_id: str,
    mark_read: bool = Query(True, description="Đánh dấu khách đã đọc tin nhắn mới từ Chuyên gia"),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ChatSessionDetailOut:
    """Lấy trạng thái phiên chat và toàn bộ lịch sử tin nhắn (phục vụ đồng bộ thời gian thực cho khách)."""
    clean_id = session_id.strip()[:64]
    session_row = await _get_or_create_session(conn, clean_id)
    if mark_read and int(session_row["unread_for_visitor"] or 0) > 0:
        session_row = await conn.fetchrow(
            "UPDATE chat_sessions SET unread_for_visitor = 0 WHERE session_id = $1 RETURNING *;",
            clean_id,
        )

    msg_rows = await conn.fetch(
        """
        SELECT id, session_id, sender_role, content, citations_json, suggest_expert, model_used, created_at
        FROM chat_messages
        WHERE session_id = $1
        ORDER BY id ASC
        LIMIT 200;
        """,
        clean_id,
    )
    cfg = _load_chat_config()
    ai_ready = bool(cfg["gemini_api_key"])
    active_model = cfg["gemini_model"] if ai_ready else "postgresql-rag-direct"
    if ai_ready and active_model == "auto":
        cached = next(iter(_DISCOVERED_MODELS_CACHE.values()), None)
        active_model = cached[1][0] if (cached and cached[1]) else GEMINI_MODEL_PRIORITY[0]

    return ChatSessionDetailOut(
        session=_row_to_session_summary(session_row),
        messages=[_row_to_message_out(r) for r in msg_rows],
        ai_ready=ai_ready,
        active_model=active_model,
    )


@router.post("/chat/message", response_model=ChatSessionDetailOut)
async def send_visitor_message(
    payload: VisitorMessageRequest,
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ChatSessionDetailOut:
    """
    Khách gửi tin nhắn trong khung Chatbox:
    - Nếu phiên đang ở chế độ 'ai': Truy xuất PostgreSQL RAG + gọi Gemini Model cao nhất trả lời tức thì.
    - Nếu phiên đang ở chế độ 'waiting_expert' hoặc 'expert_active': Chuyển thẳng tin nhắn tới hộp thư trực tiếp của Chuyên gia!
    """
    clean_id = payload.session_id.strip()[:64]
    user_text = payload.message.strip()
    session_row = await _get_or_create_session(
        conn,
        clean_id,
        visitor_name=payload.visitor_name,
        visitor_contact=payload.visitor_contact,
    )
    current_mode = str(session_row["mode"] or "ai")

    # Lấy lịch sử gần nhất trước khi thêm tin nhắn mới để giữ mạch hội thoại
    history_rows = await conn.fetch(
        """
        SELECT sender_role, content
        FROM chat_messages
        WHERE session_id = $1 AND sender_role IN ('user', 'ai', 'expert')
        ORDER BY id DESC
        LIMIT 8;
        """,
        clean_id,
    )
    recent_history = [
        {"role": str(r["sender_role"]), "content": str(r["content"])}
        for r in reversed(history_rows)
    ]

    # Ghi tin nhắn của khách vào PostgreSQL
    await conn.execute(
        """
        INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert)
        VALUES ($1, 'user', $2, '[]'::jsonb, FALSE);
        """,
        clean_id,
        user_text,
    )

    if current_mode in ("waiting_expert", "expert_active"):
        # Đang trong phiên chat trực tiếp với Chuyên gia -> đẩy thông báo chưa đọc cho Chuyên gia
        await conn.execute(
            """
            UPDATE chat_sessions
            SET unread_for_expert = unread_for_expert + 1,
                unread_for_visitor = 0,
                last_message_preview = $2,
                updated_at = CURRENT_TIMESTAMP
            WHERE session_id = $1;
            """,
            clean_id,
            user_text[:160],
        )
    else:
        # Đang ở chế độ Tư vấn AI
        ai_text, citations, suggest_expert, used_model = await generate_legal_advisor_reply(
            conn,
            user_text,
            recent_history,
        )
        citations_payload = json.dumps(
            [c.model_dump() for c in citations],
            ensure_ascii=False,
        )
        await conn.execute(
            """
            INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert, model_used)
            VALUES ($1, 'ai', $2, ($3::text)::jsonb, $4, $5);
            """,
            clean_id,
            ai_text,
            citations_payload,
            suggest_expert,
            used_model,
        )
        await conn.execute(
            """
            UPDATE chat_sessions
            SET last_message_preview = $2,
                unread_for_visitor = 0,
                updated_at = CURRENT_TIMESTAMP
            WHERE session_id = $1;
            """,
            clean_id,
            user_text[:160],
        )

    return await get_visitor_chat_session(clean_id, mark_read=True, conn=conn)


@router.post("/chat/handover", response_model=ChatSessionDetailOut)
async def request_or_cancel_expert_handover(
    payload: ExpertHandoverRequest,
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ChatSessionDetailOut:
    """Khách bấm chuyển sang 'Liên hệ Chuyên gia trực tiếp' ngay trên khung chat (hoặc quay về hỏi AI)."""
    clean_id = payload.session_id.strip()[:64]
    await _get_or_create_session(
        conn,
        clean_id,
        visitor_name=payload.visitor_name,
        visitor_contact=payload.visitor_contact,
    )

    if payload.action == "return_to_ai":
        sys_msg = "Đã chuyển cuộc trò chuyện về lại chế độ **Trợ lý AI Tư vấn Tự động**. Bạn có thể tiếp tục đặt câu hỏi tra cứu ngay!"
        await conn.execute(
            """
            INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert, model_used)
            VALUES ($1, 'system', $2, '[]'::jsonb, FALSE, 'system');
            """,
            clean_id,
            sys_msg,
        )
        await conn.execute(
            """
            UPDATE chat_sessions
            SET mode = 'ai',
                updated_at = CURRENT_TIMESTAMP
            WHERE session_id = $1;
            """,
            clean_id,
        )
    else:
        contact_info = ""
        if payload.visitor_name or payload.visitor_contact:
            parts = [p.strip() for p in (payload.visitor_name, payload.visitor_contact) if p and p.strip()]
            if parts:
                contact_info = f" (Thông tin liên hệ: {' • '.join(parts)})"

        if payload.note and payload.note.strip():
            await conn.execute(
                """
                INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert)
                VALUES ($1, 'user', $2, '[]'::jsonb, FALSE);
                """,
                clean_id,
                payload.note.strip(),
            )

        sys_msg = (
            f"Đã kết nối tới **Hộp thư Chuyên gia Pháp lý**{contact_info}. "
            "Bạn hãy nhắn chi tiết tình huống/hồ sơ cần tư vấn chuyên sâu ngay bên dưới — Chuyên gia sẽ trực tiếp phản hồi cho bạn tại khung chat này!"
        )
        await conn.execute(
            """
            INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert, model_used)
            VALUES ($1, 'system', $2, '[]'::jsonb, FALSE, 'system');
            """,
            clean_id,
            sys_msg,
        )
        preview = (payload.note or "Khách yêu cầu tư vấn trực tiếp với Chuyên gia").strip()[:160]
        await conn.execute(
            """
            UPDATE chat_sessions
            SET mode = CASE WHEN mode = 'expert_active' THEN 'expert_active' ELSE 'waiting_expert' END,
                unread_for_expert = unread_for_expert + 1,
                last_message_preview = $2,
                updated_at = CURRENT_TIMESTAMP
            WHERE session_id = $1;
            """,
            clean_id,
            preview,
        )

    return await get_visitor_chat_session(clean_id, mark_read=True, conn=conn)


# ==============================================================================
# 6. API DÀNH CHO CHUYÊN GIA (CHỦ WEB NHẮN TIN TRỰC TIẾP NGAY TRONG KHUNG CHAT)
# ==============================================================================
@router.post("/chat/expert/login")
async def expert_login(payload: ExpertAuthRequest) -> Dict[str, Any]:
    """Đăng nhập mở Bàn tư vấn trực tiếp Chuyên gia ngay trong khung Chatbox."""
    cfg = _load_chat_config()
    if not hmac.compare_digest(payload.password.strip(), cfg["expert_password"]):
        raise HTTPException(status_code=401, detail="Mật khẩu Chuyên gia không chính xác.")

    has_key = bool(cfg["gemini_api_key"])
    masked_key = (
        f"{cfg['gemini_api_key'][:6]}...{cfg['gemini_api_key'][-4:]}"
        if len(cfg["gemini_api_key"]) > 12
        else ("Đã cấu hình" if has_key else "")
    )
    return {
        "authenticated": True,
        "token": _make_expert_token(cfg["expert_password"]),
        "ai_ready": has_key,
        "masked_api_key": masked_key,
        "gemini_model": cfg["gemini_model"],
    }


@router.get("/chat/expert/config")
async def get_expert_config(
    x_expert_token: Optional[str] = Header(None),
) -> Dict[str, Any]:
    """Lấy trạng thái cấu hình Gemini API và danh sách model ưu tiên."""
    _verify_expert_token(x_expert_token)
    cfg = _load_chat_config()
    has_key = bool(cfg["gemini_api_key"])
    masked_key = (
        f"{cfg['gemini_api_key'][:6]}...{cfg['gemini_api_key'][-4:]}"
        if len(cfg["gemini_api_key"]) > 12
        else ("Đã cấu hình" if has_key else "")
    )
    resolved_top = ""
    if has_key:
        try:
            ranked = await asyncio.to_thread(
                _discover_ranked_gemini_models_sync,
                cfg["gemini_api_key"],
                cfg["gemini_model"],
            )
            resolved_top = ranked[0] if ranked else GEMINI_MODEL_PRIORITY[0]
        except Exception:
            resolved_top = GEMINI_MODEL_PRIORITY[0]

    return {
        "ai_ready": has_key,
        "masked_api_key": masked_key,
        "gemini_model": cfg["gemini_model"],
        "resolved_top_model": resolved_top,
        "supported_models": ["auto"] + GEMINI_MODEL_PRIORITY,
    }


@router.post("/chat/expert/config")
async def update_expert_config(
    payload: ExpertConfigUpdateRequest,
    x_expert_token: Optional[str] = Header(None),
) -> Dict[str, Any]:
    """Cập nhật GEMINI_API_KEY, chế độ chọn Model Gemini và mật khẩu Chuyên gia ngay trên giao diện."""
    _verify_expert_token(x_expert_token)
    updates: Dict[str, str] = {}

    if payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        clean_key = payload.gemini_api_key.strip()
        # Kiểm tra nhanh API key và tự khám phá model cao nhất
        ranked = await asyncio.to_thread(
            _discover_ranked_gemini_models_sync,
            clean_key,
            payload.gemini_model or "auto",
        )
        updates["gemini_api_key"] = clean_key
        logger.info("Đã cập nhật GEMINI_API_KEY. Model ưu tiên số 1: %s", ranked[0] if ranked else "auto")

    if payload.gemini_model is not None and payload.gemini_model.strip():
        updates["gemini_model"] = payload.gemini_model.strip()

    if payload.new_expert_password is not None and payload.new_expert_password.strip():
        if len(payload.new_expert_password.strip()) < 4:
            raise HTTPException(status_code=400, detail="Mật khẩu Chuyên gia cần ít nhất 4 ký tự.")
        updates["expert_password"] = payload.new_expert_password.strip()

    new_cfg = _save_chat_config(updates)
    has_key = bool(new_cfg["gemini_api_key"])
    resolved_top = ""
    if has_key:
        ranked_now = await asyncio.to_thread(
            _discover_ranked_gemini_models_sync,
            new_cfg["gemini_api_key"],
            new_cfg["gemini_model"],
        )
        resolved_top = ranked_now[0] if ranked_now else GEMINI_MODEL_PRIORITY[0]

    return {
        "status": "updated",
        "token": _make_expert_token(new_cfg["expert_password"]),
        "ai_ready": has_key,
        "masked_api_key": (
            f"{new_cfg['gemini_api_key'][:6]}...{new_cfg['gemini_api_key'][-4:]}"
            if len(new_cfg["gemini_api_key"]) > 12
            else ("Đã cấu hình" if has_key else "")
        ),
        "gemini_model": new_cfg["gemini_model"],
        "resolved_top_model": resolved_top,
        "message": (
            f"Đã lưu cấu hình thành công! Model Gemini hoạt động: {resolved_top}"
            if has_key
            else "Đã lưu cấu hình Chuyên gia thành công."
        ),
    }


@router.get("/chat/expert/sessions", response_model=List[ChatSessionSummary])
async def list_expert_sessions(
    filter_mode: str = Query("all", description="'all' | 'needs_expert' | 'ai'"),
    x_expert_token: Optional[str] = Header(None),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> List[ChatSessionSummary]:
    """Lấy danh sách các phiên hội thoại của khách (ưu tiên phiên đang chờ Chuyên gia lên đầu)."""
    _verify_expert_token(x_expert_token)
    await ensure_chat_tables(conn)

    where_sql = "WHERE last_message_preview IS NOT NULL"
    if filter_mode == "needs_expert":
        where_sql += " AND (mode IN ('waiting_expert', 'expert_active') OR unread_for_expert > 0)"
    elif filter_mode == "ai":
        where_sql += " AND mode = 'ai'"

    rows = await conn.fetch(
        f"""
        SELECT *
        FROM chat_sessions
        {where_sql}
        ORDER BY
            CASE
                WHEN mode = 'waiting_expert' THEN 0
                WHEN unread_for_expert > 0 THEN 1
                WHEN mode = 'expert_active' THEN 2
                ELSE 3
            END ASC,
            updated_at DESC
        LIMIT 100;
        """
    )
    return [_row_to_session_summary(r) for r in rows]


@router.get("/chat/expert/session/{session_id}", response_model=ChatSessionDetailOut)
async def get_expert_session_detail(
    session_id: str,
    x_expert_token: Optional[str] = Header(None),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ChatSessionDetailOut:
    """Chuyên gia mở xem chi tiết một cuộc hội thoại của khách và xóa bộ đếm chưa đọc phía Chuyên gia."""
    _verify_expert_token(x_expert_token)
    await ensure_chat_tables(conn)
    clean_id = session_id.strip()[:64]

    session_row = await conn.fetchrow(
        """
        UPDATE chat_sessions
        SET unread_for_expert = 0
        WHERE session_id = $1
        RETURNING *;
        """,
        clean_id,
    )
    if session_row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên hội thoại này.")

    msg_rows = await conn.fetch(
        """
        SELECT id, session_id, sender_role, content, citations_json, suggest_expert, model_used, created_at
        FROM chat_messages
        WHERE session_id = $1
        ORDER BY id ASC
        LIMIT 250;
        """,
        clean_id,
    )
    cfg = _load_chat_config()
    return ChatSessionDetailOut(
        session=_row_to_session_summary(session_row),
        messages=[_row_to_message_out(r) for r in msg_rows],
        ai_ready=bool(cfg["gemini_api_key"]),
        active_model=cfg["gemini_model"],
    )


@router.post("/chat/expert/reply", response_model=ChatSessionDetailOut)
async def send_expert_direct_reply(
    payload: ExpertReplyRequest,
    x_expert_token: Optional[str] = Header(None),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ChatSessionDetailOut:
    """Chuyên gia gửi tin nhắn trả lời trực tiếp cho khách ngay trong khung chat."""
    _verify_expert_token(x_expert_token)
    await ensure_chat_tables(conn)
    clean_id = payload.session_id.strip()[:64]
    reply_text = payload.message.strip()

    exists = await conn.fetchval(
        "SELECT EXISTS(SELECT 1 FROM chat_sessions WHERE session_id = $1);",
        clean_id,
    )
    if not exists:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên hội thoại này.")

    await conn.execute(
        """
        INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert, model_used)
        VALUES ($1, 'expert', $2, '[]'::jsonb, FALSE, 'expert-live');
        """,
        clean_id,
        reply_text,
    )
    await conn.execute(
        """
        UPDATE chat_sessions
        SET mode = 'expert_active',
            unread_for_expert = 0,
            unread_for_visitor = unread_for_visitor + 1,
            last_message_preview = $2,
            updated_at = CURRENT_TIMESTAMP
        WHERE session_id = $1;
        """,
        clean_id,
        f"Chuyên gia: {reply_text[:140]}",
    )
    return await get_expert_session_detail(clean_id, x_expert_token=x_expert_token, conn=conn)


@router.post("/chat/expert/mode", response_model=ChatSessionDetailOut)
async def switch_session_mode_by_expert(
    payload: ExpertModeSwitchRequest,
    x_expert_token: Optional[str] = Header(None),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ChatSessionDetailOut:
    """Chuyên gia kết thúc phiên tư vấn chuyên sâu và chuyển khách về lại chế độ AI tự động (hoặc ngược lại)."""
    _verify_expert_token(x_expert_token)
    await ensure_chat_tables(conn)
    clean_id = payload.session_id.strip()[:64]

    if payload.mode == "ai":
        sys_msg = "Chuyên gia đã hoàn tất phiên tư vấn trực tiếp và chuyển khung chat về lại chế độ **Trợ lý AI tự động**. Cảm ơn bạn đã sử dụng SmartLegal VN!"
    else:
        sys_msg = "**Chuyên gia Pháp lý** đã tham gia trực tiếp vào cuộc trò chuyện này."

    await conn.execute(
        """
        INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert, model_used)
        VALUES ($1, 'system', $2, '[]'::jsonb, FALSE, 'system');
        """,
        clean_id,
        sys_msg,
    )
    await conn.execute(
        """
        UPDATE chat_sessions
        SET mode = $2,
            unread_for_expert = 0,
            unread_for_visitor = unread_for_visitor + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE session_id = $1;
        """,
        clean_id,
        payload.mode,
    )
    return await get_expert_session_detail(clean_id, x_expert_token=x_expert_token, conn=conn)
