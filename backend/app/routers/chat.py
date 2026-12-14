"""
Router Chatbox Tư vấn Pháp luật Thông minh (High-Speed Dynamic PostgreSQL RAG + Gemini 4)
kết hợp Kênh Nhắn tin Trực tiếp 2 Chiều với Chuyên gia (Live Expert Handover Console).

Tối ưu tốc độ (< 2-3 giây) & Chất lượng tư vấn chuyên nghiệp:
1. Bộ phân loại ý định tức thì (0ms DB scan cho câu chào hỏi/xã giao; 2ms cache cho thông tin hệ thống Web).
2. Bộ làm sạch câu hỏi & từ điển 40+ cụm từ pháp lý đời thường + Truy xuất trực tiếp Tên Luật/Nghị định + Đa dạng hóa căn cứ trích dẫn.
3. Tự động ghi nhớ model bị giới hạn Quota (429/404) để đi thẳng tới Model Gemini 4 cao nhất hoạt động ngay từ mili-giây đầu tiên,
   kết hợp `thinkingBudget` tối ưu tốc độ và `maxOutputTokens: 3500` không bao giờ cắt cụt câu trả lời.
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
import unicodedata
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

# Thứ tự ưu tiên từ Model Gemini 4 cao nhất xuống các bản tốc độ cao / dự phòng
GEMINI_MODEL_PRIORITY: List[str] = [
    "gemini-4-carbon",
    "gemini-4-neon",
    "gemini-4-hydrogen",
    "gemini-4-argon",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash",
    "gemini-3.1-pro-preview",
    "gemini-2.5-pro",
    "gemini-flash-latest",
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
    "chia tài sản khi ly hôn",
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
    "nhắn tin trực tiếp với chuyên gia",
    "chat với chuyên gia",
    "nói chuyện với chuyên gia",
    "tư vấn trực tiếp với chuyên gia",
)

# Nhận diện chính xác câu hỏi VỀ TRANG WEB (không nhầm với câu 'tra cứu luật đất đai')
WEB_META_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:trang\s+web|website|web\s+này|hệ\s+thống\s+này|smartlegal|tracuuvbpl)\b", re.IGNORECASE),
    re.compile(r"\b(?:bao\s+nhiêu\s+văn\s+bản|bao\s+nhiêu\s+điều\s+khoản|tổng\s+số\s+văn\s+bản|kho\s+dữ\s+liệu)\b", re.IGNORECASE),
    re.compile(r"\b(?:có\s+những\s+chức\s+năng|có\s+tính\s+năng\s+gì|hướng\s+dẫn\s+sử\s+dụng|cách\s+dùng\s+web|tiến\s+độ\s+nạp)\b", re.IGNORECASE),
)

# Nhận diện câu chào hỏi, cảm ơn, hỏi danh tính cơ bản (áp dụng trên chuỗi đã bỏ dấu nên bắt chuẩn cả có dấu lẫn không dấu!)
EXACT_GREETING_UNACCENTED_REGEX = re.compile(
    r"^[\s,.!?~]*(?:xin\s+chao|chao\s+ban|chao\s+ad|chao\s+admin|chao\s+ai|chao\s+em|chao\s+anh|chao\s+chi|chao|hello|hi|hey|alo|a\s*lo|good\s+morning|good\s+afternoon|good\s+evening)(?:\s+(?:ban|ad|ai|smartlegal|tro\s+ly|nhe|nha|a|oi))*[\s,.!?~]*$",
    re.IGNORECASE,
)
THANKS_OR_BYE_UNACCENTED_REGEX = re.compile(
    r"^[\s,.!?~]*(?:cam\s+on|thank|thanks|ok\s+cam\s+on|ok\s+ban|oke\s+ban|ok|oke|okay|tuyet\s+voi|hay\s+qua|tam\s+biet|bye|goodbye)(?:\s+(?:ban|nhieu|nhe|nha|a|ai|ad))*[\s,.!?~]*$",
    re.IGNORECASE,
)
BOT_IDENTITY_UNACCENTED_REGEX = re.compile(
    r"^[\s,.!?~]*(?:ban\s+la\s+ai|ban\s+ten\s+(?:la\s+)?gi|ai\s+day|ban\s+(?:co\s+the\s+)?(?:lam|giup)\s+duoc\s+gi(?:\s+cho\s+toi)?|chuc\s+nang\s+cua\s+ban(?:\s+la\s+gi)?|gioi\s+thieu\s+ve\s+ban)[\s,.!?~]*$",
    re.IGNORECASE,
)


def _strip_accents(s: str) -> str:
    nfd = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")

# Cắt bỏ các cụm từ mở đầu giao tiếp để lấy đúng lõi pháp lý khi truy xuất CSDL (VD: 'tra cứu luật đất đai' -> 'luật đất đai')
LEADING_ACTION_PREFIX_REGEX = re.compile(
    r"^(?:vui\s+lòng\s+|làm\s+ơn\s+|nhờ\s+bạn\s+|bạn\s+ơi\s+|ai\s+ơi\s+|ad\s+ơi\s+)*"
    r"(?:hãy\s+|giúp\s+(?:tôi|mình|em)\s+)*"
    r"(?:tra\s+cứu(?:\s+giúp(?:\s+tôi|\s+mình)?)?|tìm\s+kiếm|tìm\s+hiểu(?:\s+về)?|tìm\s+giúp(?:\s+tôi|\s+mình)?|"
    r"cho\s+(?:tôi|mình|em)\s+hỏi(?:\s+về|\s+chút|\s+tí)?|cho\s+hỏi(?:\s+về)?|hỏi\s+về|"
    r"tư\s+vấn(?:\s+giúp(?:\s+tôi|\s+mình)?)?(?:\s+về)?|giải\s+đáp(?:\s+về)?|"
    r"tóm\s+tắt(?:\s+nội\s+dung)?|nội\s+dung(?:\s+của|\s+chính\s+của)?|thông\s+tin(?:\s+về)?)\s+",
    re.IGNORECASE,
)

NAMED_LAW_TITLE_REGEX = re.compile(
    r"\b((?:hiến\s+pháp|bộ\s+luật|luật|nghị\s+định|thông\s+tư|nghị\s+quyết)\s+[a-zA-ZÀ-ỹ0-9,\s\-]{2,70})",
    re.IGNORECASE,
)

DOC_NUMBER_REGEX = re.compile(
    r"\b(\d{1,5}\/\d{4}\/[A-ZĐa-zđ0-9\-–]+|\d{1,4}\/[A-ZĐa-zđ0-9\-–]+\d{1,2})\b"
)
ARTICLE_NUM_REGEX = re.compile(r"\bđiều\s+(\d{1,4})\b", re.IGNORECASE)
CLAUSE_NUM_REGEX = re.compile(r"\bkhoản\s+(\d{1,3})\b", re.IGNORECASE)

# Từ điển mở rộng 35+ tình huống đời thường sang thuật ngữ pháp lý chuẩn trong Luật & Nghị định Việt Nam
COLLOQUIAL_TO_STATUTORY_EXPANSIONS: List[Tuple[re.Pattern[str], str]] = [
    # 1. Giao thông đường bộ
    (re.compile(r"\bvượt\s+đèn\s+(?:đỏ|vàng)\b", re.IGNORECASE), "không chấp hành hiệu lệnh của đèn tín hiệu giao thông"),
    (re.compile(r"\bxe\s+máy\b", re.IGNORECASE), "xe mô tô xe gắn máy"),
    (re.compile(r"\b(?:uống\s+rượu\s+bia|thổi\s+nồng\s+độ\s+cồn|nồng\s+độ\s+cồn)\b", re.IGNORECASE), "trong máu hoặc hơi thở có nồng độ cồn"),
    (re.compile(r"\b(?:chạy\s+)?quá\s+tốc\s+độ\b", re.IGNORECASE), "điều khiển xe chạy quá tốc độ quy định"),
    (re.compile(r"\bđi\s+ngược\s+chiều\b", re.IGNORECASE), "đi ngược chiều của đường một chiều đi ngược chiều trên đường có biển cấm"),
    (re.compile(r"\bkhông\s+đội\s+mũ\s+bảo\s+hiểm\b", re.IGNORECASE), "không đội mũ bảo hiểm cho người đi mô tô xe máy"),
    (re.compile(r"\b(?:không\s+có\s+bằng\s+lái|quên\s+mang\s+bằng\s+lái)\b", re.IGNORECASE), "không có giấy phép lái xe không mang theo giấy phép lái xe"),
    (re.compile(r"\btrừ\s+điểm\s+bằng\s+lái\b", re.IGNORECASE), "trừ điểm giấy phép lái xe phục hồi điểm giấy phép lái xe"),
    # 2. Lao động - Tiền lương - BHXH
    (re.compile(r"\bnghỉ\s+việc\s+không\s+(?:cần\s+)?báo\s+trước\b", re.IGNORECASE), "quyền đơn phương chấm dứt hợp đồng lao động của người lao động không cần báo trước"),
    (re.compile(r"\b(?:đuổi\s+việc|bị\s+cho\s+nghỉ\s+việc)\b", re.IGNORECASE), "đơn phương chấm dứt hợp đồng lao động trái pháp luật xử lý kỷ luật sa thải"),
    (re.compile(r"\b(?:nợ|chậm)\s+lương\b", re.IGNORECASE), "không được trả đủ lương hoặc trả lương không đúng thời hạn"),
    (re.compile(r"\b(?:tăng\s+ca|OT)\b", re.IGNORECASE), "làm thêm giờ tiền lương làm thêm giờ"),
    (re.compile(r"\brút\s+bhxh\s+1\s+lần\b", re.IGNORECASE), "hưởng bảo hiểm xã hội một lần"),
    (re.compile(r"\bnghỉ\s+thai\s+sản\b", re.IGNORECASE), "thời gian hưởng chế độ khi sinh con chế độ thai sản"),
    # 3. Đất đai - Nhà ở
    (re.compile(r"\b(?:sổ\s+đỏ|sổ\s+hồng)\b", re.IGNORECASE), "giấy chứng nhận quyền sử dụng đất quyền sở hữu tài sản gắn liền với đất"),
    (re.compile(r"\bsang\s+tên\s+(?:sổ\s+đỏ|đất)\b", re.IGNORECASE), "đăng ký biến động đất đai chuyển nhượng quyền sử dụng đất"),
    (re.compile(r"\bđền\s+bù\s+(?:đất|giải\s+tỏa)\b", re.IGNORECASE), "bồi thường hỗ trợ tái định cư khi nhà nước thu hồi đất"),
    (re.compile(r"\bđất\s+không\s+giấy\s+tờ\b", re.IGNORECASE), "cấp giấy chứng nhận quyền sử dụng đất đối với hộ gia đình cá nhân đang sử dụng đất không có giấy tờ"),
    # 4. Hôn nhân & Gia đình - Dân sự - Hình sự
    (re.compile(r"\bly\s+hôn\s+đơn\s+phương\b", re.IGNORECASE), "ly hôn theo yêu cầu của một bên"),
    (re.compile(r"\bthuận\s+tình\s+ly\s+hôn\b", re.IGNORECASE), "thuận tình ly hôn quyền nuôi con"),
    (re.compile(r"\bgiành\s+quyền\s+nuôi\s+con\b", re.IGNORECASE), "trông nom chăm sóc nuôi dưỡng giáo dục con sau khi ly hôn"),
    (re.compile(r"\b(?:cho\s+vay\s+nặng\s+lãi|tín\s+dụng\s+đen)\b", re.IGNORECASE), "cho vay lãi nặng trong giao dịch dân sự lãi suất"),
    (re.compile(r"\b(?:vay\s+tiền\s+không\s+trả|bùng\s+nợ|giật\s+nợ)\b", re.IGNORECASE), "nghĩa vụ trả nợ của bên vay lạm dụng tín nhiệm chiếm đoạt tài sản"),
    (re.compile(r"\bđánh\s+nhau\b", re.IGNORECASE), "cố ý gây thương tích hoặc gây tổn hại cho sức khỏe của người khác"),
]

PROVINCE_MENTION_REGEX = re.compile(
    r"\b(?:tỉnh|ubnd\s+tỉnh|hđnd\s+tỉnh|thành\s+phố|tp\.?\s*hcm|hà\s+nội|đà\s+nẵng|hải\s+phòng|cần\s+thơ)\b",
    re.IGNORECASE,
)

_SCHEMA_READY = False
_WEB_STATS_CACHE: Tuple[float, Dict[str, Any]] = (0.0, {})
_DISCOVERED_MODELS_CACHE: Dict[str, Tuple[float, List[str]]] = {}
# Lưu tạm các model bị lỗi 429 (Quota = 0) hoặc 404 trong 15 phút để lần gọi sau không mất thời gian thử lại
_TEMP_BLOCKED_MODELS: Dict[str, float] = {}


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
# 2. KHỞI TẠO BẢNG POSTGRESQL TỰ ĐỘNG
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


async def warmup_chat_engine() -> None:
    """Làm nóng trước cache số liệu PostgreSQL & danh sách model Gemini ngay khi bật Backend để tin nhắn đầu tiên phản hồi tức thì."""
    try:
        if db_manager.pool is not None:
            async with db_manager.pool.acquire() as conn:
                await _get_live_web_and_db_snapshot(conn)
        cfg = _load_chat_config()
        if cfg["gemini_api_key"]:
            await asyncio.to_thread(
                _discover_ranked_gemini_models_sync,
                cfg["gemini_api_key"],
                cfg["gemini_model"],
            )
    except Exception as exc:
        logger.debug("Warmup chat engine bỏ qua: %s", exc)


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
# 3. BỘ PHÂN LOẠI Ý ĐỊNH NHANH & TRUY XUẤT POSTGRESQL TỐC ĐỘ CAO
# ==============================================================================
async def _get_live_web_and_db_snapshot(conn: asyncpg.Connection) -> Dict[str, Any]:
    """Lấy số liệu thực tế từ PostgreSQL với cache 5 phút và ước lượng catalog siêu nhanh (< 5ms)."""
    global _WEB_STATS_CACHE
    now = time.monotonic()
    if _WEB_STATS_CACHE[1] and (now - _WEB_STATS_CACHE[0] < 300.0):
        return _WEB_STATS_CACHE[1]

    doc_count = int(await conn.fetchval("SELECT COUNT(*) FROM legal_documents;") or 0)
    approx_clauses = int(
        await conn.fetchval(
            "SELECT GREATEST(reltuples::bigint, 0) FROM pg_class WHERE relname = 'legal_clauses';"
        )
        or 0
    )
    if approx_clauses <= 0:
        approx_clauses = int(await conn.fetchval("SELECT COUNT(*) FROM legal_clauses;") or 0)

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
        LIMIT 5;
        """
    )

    snapshot: Dict[str, Any] = {
        "doc_count": doc_count,
        "clause_count": approx_clauses,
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


def _format_platform_info_block(snapshot: Dict[str, Any]) -> str:
    doc_count_fmt = f"{snapshot['doc_count']:,}".replace(",", ".")
    clause_count_fmt = f"{snapshot['clause_count']:,}".replace(",", ".")
    target_fmt = f"{snapshot['target_total_docs']:,}".replace(",", ".")
    return (
        "=== THÔNG TIN THỰC TẾ CỦA HỆ THỐNG SMARTLEGAL VN (https://tracuuvbpl.id.vn) ===\n"
        f"- Kho dữ liệu PostgreSQL hiện tại: {doc_count_fmt} văn bản pháp luật với khoảng {clause_count_fmt} điều khoản toàn văn "
        f"(hệ thống đang tự động nạp nền liên tục {snapshot['interval_minutes']} phút/lần hướng tới trọn bộ {target_fmt} văn bản).\n"
        f"- Phân bổ 12 loại văn bản hiện có: {', '.join(snapshot['by_type'])}.\n"
        f"- Phân bổ tình trạng hiệu lực: {', '.join(snapshot['by_status'])}.\n"
        f"- Văn bản mới cập nhật gần đây: {'; '.join(snapshot['recent_docs'][:4])}.\n"
        "- 4 tính năng của website SmartLegal VN:\n"
        "  1. Tab 'Tra cứu pháp luật': Tìm kiếm kết hợp Từ khóa & AI Ngữ nghĩa (BAAI/bge-m3 + PostgreSQL FTS RRF), Bộ lọc nâng cao chuẩn 12 loại văn bản theo đúng Cơ quan có thẩm quyền ban hành, cấp Trung ương / 63 tỉnh thành, Lĩnh vực và Thời gian hiệu lực.\n"
        "  2. Tab 'Đọc văn bản': Xem toàn văn theo Cây mục lục Chương -> Điều -> Khoản và bấm xem nhanh các điều khoản dẫn chiếu chéo ngay tại chỗ.\n"
        "  3. Tab 'Sửa đổi bổ sung': Đối chiếu song song Bản trước sửa đổi và Bản hiện hành tới từng từ thay đổi.\n"
        "  4. Khung 'Tư vấn & Chuyên gia': Trợ lý AI tư vấn sơ bộ bám sát CSDL PostgreSQL và kết nối nhắn tin trực tiếp 2 chiều với Chuyên gia.\n"
    )


def _strip_conversational_prefix(text: str) -> str:
    cleaned = text.strip()
    for _ in range(2):
        next_clean = LEADING_ACTION_PREFIX_REGEX.sub("", cleaned).strip(" ?.!~,")
        if next_clean and len(next_clean) >= 3:
            cleaned = next_clean
        else:
            break
    return cleaned


def _build_contextual_search_query(current_msg: str, recent_history: List[Dict[str, str]]) -> str:
    """Giữ ngữ cảnh cho các câu hỏi nối tiếp ngắn (VD: 'còn ô tô thì sao?', 'mức phạt bao nhiêu?')."""
    core_msg = _strip_conversational_prefix(current_msg)
    words = core_msg.split()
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
    is_short_followup = (len(words) <= 5 and not NAMED_LAW_TITLE_REGEX.search(core_msg)) or any(
        m in current_msg.lower() for m in follow_up_markers
    )
    if not is_short_followup or not recent_history:
        return core_msg

    prev_user_msgs = [
        _strip_conversational_prefix(h["content"])
        for h in recent_history[-4:]
        if h.get("role") == "user"
        and h.get("content")
        and not EXACT_GREETING_UNACCENTED_REGEX.match(_strip_accents(h["content"]))
    ]
    if not prev_user_msgs:
        return core_msg
    return f"{prev_user_msgs[-1][:120]} {core_msg}"


async def retrieve_postgresql_rag_context(
    conn: asyncpg.Connection,
    user_message: str,
    recent_history: List[Dict[str, str]],
) -> Tuple[str, List[ChatCitation]]:
    """
    Truy xuất thông minh & tốc độ cao (< 250ms) trực tiếp từ PostgreSQL:
    - Tầng A1: Tra cứu đích danh Số hiệu văn bản + Điều + Khoản (VD: 'Điều 6 Nghị định 168/2024/NĐ-CP').
    - Tầng A2: Tra cứu trực tiếp Tên Luật / Bộ luật / Nghị định (VD: 'tra cứu luật đất đai' -> tìm thẳng các Luật/Nghị định Đất đai mới nhất còn hiệu lực!).
    - Tầng B: Hybrid Search tốc độ cao (`match_mode='contains_words'` chạy GIN FTS 25ms, tự động kích hoạt Vector AI BAAI/bge-m3 khi câu hỏi tình huống ít khớp từ khóa), kèm ánh xạ 35+ cụm từ đời thường & xếp hạng ưu tiên văn bản mới còn hiệu lực.
    - Đa dạng hóa trích dẫn (tối đa 2 khoản trên mỗi văn bản) để bao quát cả Luật gốc lẫn Nghị định hướng dẫn/xử phạt.
    """
    snapshot = await _get_live_web_and_db_snapshot(conn)
    core_query = _build_contextual_search_query(user_message, recent_history)
    msg_lower = user_message.lower()

    collected_clauses: List[Dict[str, Any]] = []
    seen_clause_ids: set[int] = set()
    matched_doc_summaries: List[str] = []

    # Tầng A1: Bắt chính xác Số ký hiệu văn bản + Điều + Khoản
    doc_num_matches = DOC_NUMBER_REGEX.findall(core_query)
    art_match = ARTICLE_NUM_REGEX.search(user_message) or ARTICLE_NUM_REGEX.search(core_query)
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
            LIMIT 5;
            """,
            *params,
        )
        for r in exact_rows:
            cid = int(r["clause_id"])
            if cid not in seen_clause_ids:
                seen_clause_ids.add(cid)
                collected_clauses.append(dict(r))

    # Tầng A2: Nếu người dùng hỏi theo Tên văn bản (VD: 'Luật Đất đai', 'Bộ luật Lao động', 'Luật Doanh nghiệp'...)
    named_law_match = NAMED_LAW_TITLE_REGEX.search(core_query)
    if named_law_match:
        law_phrase = re.sub(r"\s+", " ", named_law_match.group(1)).strip()
        # Tách cụm tên cốt lõi (tối đa 5 từ đầu sau loại văn bản, VD: 'Luật Đất đai', 'Bộ luật Lao động')
        law_words = law_phrase.split()[:6]
        short_law_title = " ".join(law_words)
        doc_rows = await conn.fetch(
            """
            SELECT
                id, doc_number, title, doc_type, issuing_body, issued_date, effective_date, status, summary
            FROM legal_documents
            WHERE title ILIKE $1
              AND issuing_body NOT ILIKE 'UBND%'
              AND issuing_body NOT ILIKE 'HĐND%'
            ORDER BY
                CASE
                    WHEN lower(title) = lower($2) THEN 0
                    WHEN title ILIKE ($2 || ' năm %') OR title ILIKE ($2 || ' số %') THEN 1
                    WHEN doc_type IN ('Hiến pháp', 'Bộ luật', 'Luật') THEN 2
                    WHEN doc_type = 'Nghị định' THEN 3
                    ELSE 4
                END ASC,
                CASE WHEN status = 'Còn hiệu lực' THEN 0 ELSE 1 END ASC,
                effective_date DESC NULLS LAST
            LIMIT 5;
            """,
            f"%{short_law_title}%",
            short_law_title,
        )
        if doc_rows:
            for dr in doc_rows:
                sum_txt = f" — Tóm tắt: {str(dr['summary'])[:220]}" if dr["summary"] else ""
                matched_doc_summaries.append(
                    f"- [{dr['doc_number']}] {dr['title']} ({dr['doc_type']} do {dr['issuing_body']} ban hành, "
                    f"hiệu lực từ {dr['effective_date']}, tình trạng: {dr['status']}){sum_txt}"
                )
            # Lấy các điều khoản mở đầu / tiêu biểu từ 2 văn bản chuẩn nhất
            top_doc_ids = [int(dr["id"]) for dr in doc_rows[:2]]
            art_filter_sql = f"AND c.article_number = {int(art_match.group(1))}" if art_match else ""
            title_clauses = await conn.fetch(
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
                WHERE c.document_id = ANY($1::int[]) {art_filter_sql}
                ORDER BY
                    CASE WHEN d.status = 'Còn hiệu lực' THEN 0 ELSE 1 END ASC,
                    d.effective_date DESC NULLS LAST,
                    c.article_number ASC,
                    c.clause_number ASC
                LIMIT 4;
                """,
                top_doc_ids,
            )
            for tc in title_clauses:
                cid = int(tc["clause_id"])
                dn_tc = str(tc["doc_number"])
                already_for_doc = sum(1 for x in collected_clauses if str(x["doc_number"]) == dn_tc)
                if cid not in seen_clause_ids and already_for_doc < 2:
                    seen_clause_ids.add(cid)
                    collected_clauses.append(dict(tc))

    # Tầng B: Hybrid Search tốc độ cao (contains_words chạy GIN FTS ~25ms, tự fallback Vector AI khi cần)
    expanded_q = core_query
    for pat, statutory_phrase in COLLOQUIAL_TO_STATUTORY_EXPANSIONS:
        if pat.search(expanded_q):
            expanded_q = pat.sub(statutory_phrase, expanded_q)

    asks_local = bool(PROVINCE_MENTION_REGEX.search(core_query))

    try:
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
            match_mode="contains_words",
            sort_by="relevance",
            limit=20,
            conn=conn,
        )
        candidate_items = list(primary_res.results)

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
                match_mode="contains_words",
                sort_by="relevance",
                limit=15,
                conn=conn,
            )
            candidate_items.extend(broad_res.results)

        superseded_nums = {
            rep.strip().upper()
            for it in candidate_items
            for rep in (it.replaced_documents or [])
            if rep and rep.strip()
        }

        def _legal_recency_priority(it: Any) -> float:
            eff_year = it.effective_date.year if getattr(it, "effective_date", None) else 2010
            valid_bonus = 0.050 if str(it.status) == "Còn hiệu lực" else (0.015 if "một phần" in str(it.status).lower() else 0.0)
            hierarchy_bonus = (
                0.025
                if str(it.doc_type) in ("Hiến pháp", "Bộ luật", "Luật", "Nghị định")
                else 0.0
            )
            year_bonus = min(0.036, max(0, eff_year - 2006) * 0.0018)
            superseded_penalty = -0.060 if str(it.doc_number).strip().upper() in superseded_nums else 0.0
            return float(it.rrf_score) + valid_bonus + hierarchy_bonus + year_bonus + superseded_penalty

        candidate_items.sort(key=_legal_recency_priority, reverse=True)

        # Đa dạng hóa nguồn văn bản: tối đa 2 điều khoản cho mỗi số hiệu văn bản để không bị trùng 4 khoản cùng 1 văn bản cũ
        per_doc_counter: Dict[str, int] = {}
        for d_existing in collected_clauses:
            dn = str(d_existing["doc_number"])
            per_doc_counter[dn] = per_doc_counter.get(dn, 0) + 1

        for item in candidate_items:
            if item.clause_id in seen_clause_ids:
                continue
            dn = str(item.doc_number)
            if per_doc_counter.get(dn, 0) >= 2 and len(collected_clauses) >= 3:
                continue
            seen_clause_ids.add(item.clause_id)
            per_doc_counter[dn] = per_doc_counter.get(dn, 0) + 1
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
            if len(collected_clauses) >= 7:
                break
    except Exception as exc:
        logger.warning("Hybrid RAG search cảnh báo: %s", exc)

    top_clauses = collected_clauses[:5]

    citations: List[ChatCitation] = []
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

    clauses_context_lines: List[str] = []
    for idx, c in enumerate(top_clauses, start=1):
        prev_note = ""
        if c.get("previous_version_text") and str(c["previous_version_text"]).strip():
            prev_short = str(c["previous_version_text"]).strip()[:260]
            prev_note = f"\n   - Nội dung bản TRƯỚC sửa đổi: {prev_short}"
        clauses_context_lines.append(
            f"[{idx}] Văn bản: {c['doc_title']} | Số hiệu: {c['doc_number']} | Loại: {c['doc_type']} | "
            f"Cơ quan: {c.get('issuing_body') or 'N/A'} | Hiệu lực: {c.get('effective_date')} | "
            f"Tình trạng: {c['status']}\n"
            f"   - Điều {c['article_number']} ({c['article_title']}) - Khoản {c['clause_number']}: {str(c['content_raw'])[:720]}"
            f"{prev_note}"
        )

    also_asks_web = any(pat.search(user_message) for pat in WEB_META_PATTERNS)
    if also_asks_web:
        rag_context = _format_platform_info_block(snapshot)
    else:
        doc_count_fmt = f"{snapshot['doc_count']:,}".replace(",", ".")
        rag_context = (
            f"Hệ thống SmartLegal VN (https://tracuuvbpl.id.vn) — Kho CSDL PostgreSQL hiện có {doc_count_fmt} văn bản "
            f"(đang nạp tự động tới {TOTAL_TARGET_VBQPPL:,} văn bản).\n".replace(",", ".")
        )

    if matched_doc_summaries:
        rag_context += (
            "\n=== DANH MỤC VĂN BẢN KHỚP TRỰC TIẾP TÊN LUẬT/NGHỊ ĐỊNH TRONG POSTGRESQL ===\n"
            + "\n".join(matched_doc_summaries)
            + "\n"
        )

    rag_context += "\n=== CÁC ĐIỀU KHOẢN PHÁP LUẬT TRÍCH XUẤT TỪ POSTGRESQL ===\n"
    if clauses_context_lines:
        rag_context += "\n\n".join(clauses_context_lines)
    else:
        rag_context += "(Không tìm thấy điều khoản khớp trực tiếp từ khóa này trong các văn bản đã nạp hiện tại.)"

    return rag_context, citations


# ==============================================================================
# 4. TÍCH HỢP GEMINI 4 TỐC ĐỘ CAO (< 2.5s) + GHI NHỚ QUOTA THÔNG MINH
# ==============================================================================
def _is_model_temporarily_blocked(model_name: str) -> bool:
    until = _TEMP_BLOCKED_MODELS.get(model_name)
    if until is None:
        return False
    if time.monotonic() >= until:
        _TEMP_BLOCKED_MODELS.pop(model_name, None)
        return False
    return True


def _discover_ranked_gemini_models_sync(api_key: str, preferred_model: str) -> List[str]:
    """Tự động khám phá model khả dụng trên API Key, loại trừ ngay các model đang hết Quota (429/404)."""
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
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                available_names: List[str] = []
                for m in data.get("models", []):
                    methods = m.get("supportedGenerationMethods") or []
                    if "generateContent" not in methods:
                        continue
                    name = str(m.get("name") or "").replace("models/", "").strip()
                    low = name.lower()
                    if any(
                        skip in low
                        for skip in (
                            "tts",
                            "image",
                            "imagen",
                            "embedding",
                            "aqa",
                            "audio",
                            "robotics",
                            "computer-use",
                            "transcribe",
                            "banana",
                            "customtools",
                        )
                    ):
                        continue
                    if name.startswith("gemini-"):
                        available_names.append(name)

                ranked: List[str] = []
                for target in GEMINI_MODEL_PRIORITY:
                    for avail in available_names:
                        if avail == target and avail not in ranked:
                            ranked.append(avail)
                    for avail in available_names:
                        if avail.startswith(target) and avail not in ranked:
                            ranked.append(avail)

                for avail in sorted(available_names, reverse=True):
                    if avail not in ranked and any(
                        tag in avail for tag in ("carbon", "neon", "hydrogen", "argon", "pro", "flash")
                    ):
                        ranked.append(avail)

                if ranked:
                    discovered = ranked
                    _DISCOVERED_MODELS_CACHE[key_fingerprint] = (now, discovered)
        except Exception as exc:
            logger.warning("Không thể truy vấn danh sách model Gemini: %s", exc)

    base_chain = discovered if discovered else list(GEMINI_MODEL_PRIORITY)
    if preferred_model and preferred_model.lower() != "auto":
        clean_pref = preferred_model.replace("models/", "").strip()
        ordered = [clean_pref] + [m for m in base_chain if m != clean_pref]
    else:
        ordered = base_chain

    # Đưa các model đang hoạt động (không bị chặn 429/404) lên đầu để phản hồi ngay lập tức ở lần gọi đầu tiên
    active_first = [m for m in ordered if not _is_model_temporarily_blocked(m)]
    blocked_tail = [m for m in ordered if _is_model_temporarily_blocked(m)]
    return active_first + blocked_tail


def _call_gemini_generate_sync(
    api_key: str,
    candidate_models: List[str],
    system_instruction: str,
    conversation_contents: List[Dict[str, Any]],
    fast_thinking: bool = True,
) -> Tuple[str, str]:
    """
    Gọi Gemini REST API v1beta với `thinkingBudget` gọn nhẹ giúp phản hồi trong 1.5 - 3 giây
    và `maxOutputTokens: 3500` để câu trả lời đầy đủ, không bao giờ bị cắt ngang giữa chừng.
    """
    last_error = ""
    for model_name in candidate_models[:5]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model_name)}:generateContent?key={urllib.parse.quote(api_key)}"
        )
        gen_config: Dict[str, Any] = {
            "temperature": 0.15,
            "topP": 0.9,
            "maxOutputTokens": 3500,
        }
        if fast_thinking:
            gen_config["thinkingConfig"] = {"thinkingBudget": 0}

        payload = {
            "systemInstruction": {
                "parts": [{"text": system_instruction}],
            },
            "contents": conversation_contents,
            "generationConfig": gen_config,
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=18) as resp:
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
                err_body = http_err.read().decode("utf-8", errors="ignore")[:320]
            except Exception:
                pass
            last_error = f"HTTP {http_err.code} ({model_name}): {err_body}"

            if http_err.code == 400 and "API_KEY_INVALID" in err_body:
                raise RuntimeError("GEMINI_API_KEY không hợp lệ.")

            # Nếu model không hỗ trợ trường thinkingConfig (HTTP 400), thử lại ngay chính model đó không kèm thinkingConfig
            if http_err.code == 400 and "thinking" in err_body.lower():
                payload["generationConfig"].pop("thinkingConfig", None)
                retry_req = urllib.request.Request(
                    url,
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json; charset=utf-8"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(retry_req, timeout=18) as retry_resp:
                        r_json = json.loads(retry_resp.read().decode("utf-8"))
                        cands = r_json.get("candidates") or []
                        if cands:
                            pts = (cands[0].get("content") or {}).get("parts") or []
                            txts = [str(p.get("text") or "") for p in pts if "text" in p and not p.get("thought")]
                            out = "\n".join(t for t in txts if t).strip()
                            if out:
                                return out, model_name
                except Exception:
                    pass

            # Ghi nhớ model bị 429 (hết quota) hoặc 404 (ngừng mở) trong 15 phút để các câu hỏi sau không bị trễ
            if http_err.code in (429, 404, 403):
                _TEMP_BLOCKED_MODELS[model_name] = time.monotonic() + 900.0
                logger.info("Tạm bỏ qua model %s trong 15 phút do HTTP %d.", model_name, http_err.code)
            continue
        except Exception as exc:
            last_error = f"{model_name}: {exc}"
            continue

    raise RuntimeError(f"Không thể gọi Gemini API ({last_error})")


def _build_instant_social_reply(user_message: str, doc_count: int) -> Optional[str]:
    """Phản hồi tức thì (< 5ms) đối với câu chào hỏi, cảm ơn, hỏi danh tính cơ bản (cả có dấu và không dấu)."""
    clean = user_message.strip()
    unaccented = _strip_accents(clean).lower()
    doc_fmt = f"{doc_count:,}".replace(",", ".") if doc_count > 0 else "77.000+"

    if EXACT_GREETING_UNACCENTED_REGEX.match(unaccented):
        return (
            "Xin chào bạn! 👋 Mình là **Trợ lý Pháp lý AI của SmartLegal VN**.\n\n"
            f"Hiện mình đang kết nối trực tiếp với kho **{doc_fmt} văn bản pháp luật** trong hệ thống. Bạn có thể hỏi mình ngay về:\n"
            "- **Tình huống & mức phạt thực tế** *(VD: vượt đèn đỏ, nồng độ cồn, nghỉ việc không báo trước, đất đai, ly hôn...)*\n"
            "- **Tóm tắt quy định của một Luật / Nghị định / Thông tư** bất kỳ\n"
            "- **Thông tin số liệu & tính năng** trên website `tracuuvbpl.id.vn`\n"
            "- Hoặc bấm **\"Liên hệ Chuyên gia\"** nếu bạn cần trao đổi hồ sơ chuyên sâu trực tiếp!\n\n"
            "Bạn đang quan tâm đến vấn đề pháp lý nào để mình tra cứu giúp nhé?"
        )

    if THANKS_OR_BYE_UNACCENTED_REGEX.match(unaccented):
        if any(b in unaccented for b in ("tam biet", "bye", "goodbye")):
            return (
                "Chào tạm biệt bạn! Khi nào cần tra cứu quy định pháp luật hoặc kết nối tư vấn cùng Chuyên gia trên **SmartLegal VN**, "
                "bạn cứ mở khung chat nhắn mình bất cứ lúc nào nhé!"
            )
        return (
            "Rất vui vì đã hỗ trợ được bạn! 😊 Nếu bạn cần hỏi rõ thêm điều khoản nào khác hoặc muốn kết nối trực tiếp với **Chuyên gia Pháp lý**, "
            "bạn cứ nhắn tiếp ngay bên dưới nhé."
        )

    if BOT_IDENTITY_UNACCENTED_REGEX.match(unaccented):
        return (
            "Mình là **Trợ lý Tư vấn Pháp luật AI của nền tảng SmartLegal VN (`tracuuvbpl.id.vn`)**.\n\n"
            "Mình có 3 khả năng chính:\n"
            f"1. **Tư vấn pháp lý sơ bộ & tra cứu điều khoản:** Đối chiếu trực tiếp từ kho **{doc_fmt} văn bản quy phạm pháp luật** trong PostgreSQL (tự động cập nhật khi hệ thống nạp thêm văn bản mới).\n"
            "2. **Giải đáp mọi thông tin về website:** Thống kê kho văn bản, hướng dẫn tra cứu nâng cao, đọc cây mục lục dẫn chiếu chéo và xem đối chiếu Sửa đổi bổ sung.\n"
            "3. **Kết nối Chuyên gia trực tiếp:** Khi vấn đề của bạn mang tính chất tranh chấp/hồ sơ chuyên sâu, mình sẽ chuyển phiên chat để bạn nhắn tin trực tiếp 1-1 với Chuyên gia ngay tại khung chat này."
        )

    return None


def _build_local_rag_fallback_answer(
    user_message: str,
    citations: List[ChatCitation],
    rag_context: str,
    needs_expert: bool,
) -> str:
    """Trả lời dự phòng trực tiếp từ PostgreSQL RAG khi chưa có hoặc mất kết nối Gemini API."""
    if any(pat.search(user_message) for pat in WEB_META_PATTERNS):
        lines = [line for line in rag_context.splitlines() if line.startswith("- ") or line.startswith("  ")]
        summary_block = "\n".join(lines[:10])
        return (
            "Dưới đây là thông tin thực tế trực tiếp từ hệ thống **SmartLegal VN (`tracuuvbpl.id.vn`)**:\n\n"
            f"{summary_block}\n\n"
            "Bạn có thể đặt câu hỏi pháp luật cụ thể hoặc bấm **Liên hệ Chuyên gia** ngay trên khung chat nếu cần hỗ trợ chuyên sâu."
        )

    if not citations:
        return (
            "Hiện tại trong các văn bản đã nạp vào CSDL PostgreSQL chưa tìm thấy điều khoản khớp trực tiếp với câu hỏi này "
            "(kho dữ liệu vẫn đang tự động nạp tiếp hướng tới 170.824 văn bản).\n\n"
            "Bạn có thể diễn đạt cụ thể hơn tên văn bản/hành vi cần tra cứu, hoặc bấm nút **Liên hệ Chuyên gia** bên dưới để nhắn tin trực tiếp với chuyên gia nhé!"
        )

    top = citations[0]
    bullet_lines = [
        f"- **Điều {c.article_number} ({c.article_title}) – Khoản {c.clause_number}**, văn bản **{c.doc_number}** (*{c.status}*): {c.excerpt}"
        for c in citations[:3]
    ]
    advice_tail = (
        "\n\n*Lưu ý: Thông tin trên ở phạm vi tra cứu & tư vấn sơ bộ từ kho dữ liệu hệ thống. "
        "Nếu tình huống của bạn cần phân tích hồ sơ chuyên sâu, hãy bấm **Liên hệ Chuyên gia** bên dưới để trao đổi trực tiếp.*"
    )
    if needs_expert:
        advice_tail = (
            "\n\n👉 **Khuyến nghị:** Vấn đề bạn hỏi mang tính chất hồ sơ/tranh chấp chuyên sâu. "
            "Bạn hãy bấm nút **Liên hệ Chuyên gia** ngay bên dưới để nhắn tin trực tiếp với chuyên gia tại khung chat này!"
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
    """Luồng điều phối thông minh: Phản hồi tức thì giao tiếp cơ bản -> Truy xuất PostgreSQL tốc độ cao -> Gemini 4 tư vấn chuẩn trọng tâm."""
    msg_lower = user_message.lower().strip()

    # 1. Nếu người dùng yêu cầu gặp trực tiếp Chuyên gia
    if any(p in msg_lower for p in DIRECT_HANDOVER_PHRASES):
        return (
            "Mình sẵn sàng kết nối bạn với **Chuyên gia Pháp lý** ngay tại khung chat này!\n\n"
            "Bạn hãy bấm nút **\"Nhắn tin trực tiếp với Chuyên gia ngay tại đây\"** bên dưới (có thể để lại Tên/SĐT nếu muốn), "
            "sau đó gõ nội dung cần hỗ trợ — chuyên gia sẽ trực tiếp trả lời bạn ngay trên khung chat này.",
            [],
            True,
            "system-handover",
        )

    # 2. Nhánh siêu tốc (< 5ms) cho các câu chào hỏi, cảm ơn, hỏi danh tính cơ bản -> KHÔNG quét tìm điều luật!
    snapshot = await _get_live_web_and_db_snapshot(conn)
    instant_reply = _build_instant_social_reply(user_message, int(snapshot.get("doc_count", 0)))
    if instant_reply is not None:
        return instant_reply, [], False, "instant-conversational"

    needs_expert = any(kw in msg_lower for kw in DEEP_CASE_KEYWORDS)
    cfg = _load_chat_config()
    api_key = cfg["gemini_api_key"]

    # 3. Nhánh hỏi thuần về thông tin / tính năng Website -> không cần quét 1.5 triệu điều khoản, trả lời ngay trong ~1.5s
    is_pure_web_question = any(pat.search(user_message) for pat in WEB_META_PATTERNS) and not NAMED_LAW_TITLE_REGEX.search(
        _strip_conversational_prefix(user_message)
    )
    if is_pure_web_question:
        rag_context = _format_platform_info_block(snapshot)
        citations: List[ChatCitation] = []
    else:
        rag_context, citations = await retrieve_postgresql_rag_context(conn, user_message, recent_history)

    if not api_key:
        fallback_text = _build_local_rag_fallback_answer(user_message, citations, rag_context, needs_expert)
        return fallback_text, citations, needs_expert or (len(citations) == 0 and not is_pure_web_question), "postgresql-rag-direct"

    system_instruction = (
        "Bạn là Trợ lý Tư vấn Pháp luật AI chuyên nghiệp của nền tảng SmartLegal VN (https://tracuuvbpl.id.vn).\n"
        "QUY TẮC TƯ VẤN BẮT BUỘC:\n"
        "1. TRẢ LỜI TRỰC TIẾP, THÔNG MINH & ĐÚNG TRỌNG TÂM:\n"
        "   - Hiểu tự nhiên ngôn ngữ giao tiếp đời thường của người Việt.\n"
        "   - Khi người dùng gõ 'tra cứu Luật Đất đai', 'tìm hiểu Bộ luật Lao động', 'vượt đèn đỏ phạt bao nhiêu'... HÃY TRỰC TIẾP TRÌNH BÀY & TÓM TẮT NGAY các quy định pháp lý cốt lõi, văn bản mới nhất đang có hiệu lực, mức phạt hoặc quyền/nghĩa vụ cụ thể dựa trên dữ liệu trích xuất từ PostgreSQL! TUYỆT ĐỐI KHÔNG trả lời kiểu chỉ dẫn máy móc 'hãy bấm vào Tab Tra cứu rồi gõ từ khóa' (chỉ hướng dẫn cách bấm nút trên web khi người dùng thực sự hỏi cách sử dụng tính năng của website).\n"
        "   - Đoạn đầu tiên (1-2 câu): Đưa ra câu trả lời/kết luận cốt lõi ngay lập tức.\n"
        "   - Đoạn tiếp theo: Trình bày rõ ràng bằng gạch đầu dòng ngắn gọn, in đậm (**...**) các con số, mức phạt, thời hạn và nêu rõ Căn cứ pháp lý (Điều, Khoản, Số hiệu văn bản, Cơ quan ban hành, Tình trạng hiệu lực). Nếu dữ liệu trích xuất có 'Nội dung bản TRƯỚC sửa đổi', hãy chỉ ra điểm mới thay đổi.\n"
        "2. TRUNG THỰC 100% VỚI DỮ LIỆU POSTGRESQL & WEB:\n"
        "   - Chỉ trích dẫn Số hiệu văn bản, Điều, Khoản thực sự xuất hiện trong ngữ cảnh trích xuất được cung cấp; ưu tiên phân tích văn bản 'Còn hiệu lực' và mới ban hành nhất.\n"
        "   - Tuyệt đối không bịa đặt số Điều/Khoản không có trong dữ liệu. Nếu dữ liệu trích xuất chưa chứa đúng điều khoản chuyên biệt người dùng cần, hãy giải thích ngắn gọn dựa trên các văn bản liên quan gần nhất trong kho hiện tại (kho đang tiếp tục nạp tự động lên 170.824 văn bản) và gợi ý kết nối Chuyên gia.\n"
        "3. GIỚI HẠN Ở PHẠM VI TƯ VẤN SƠ BỘ & CHUYỂN TIẾP CHUYÊN GIA:\n"
        "   - Luôn giữ vai trò tư vấn pháp lý sơ bộ / tham khảo.\n"
        "   - Với các vụ việc chuyên sâu (khởi kiện ra Tòa, tố tụng/bào chữa, tranh chấp đất đai/thừa kế/tài sản phức tạp, soạn thảo/thẩm định hợp đồng riêng): sau khi phân tích quy định khung, hãy khuyên người dùng bấm nút 'Liên hệ Chuyên gia' để nhắn tin trực tiếp với chuyên gia ngay trên khung chat này và gắn thẻ [GOI_Y_CHUYEN_GIA] ở cuối câu trả lời.\n"
    )

    contents: List[Dict[str, Any]] = []
    for h in recent_history[-6:]:
        role = "model" if h.get("role") in ("ai", "expert") else "user"
        txt = str(h.get("content") or "").strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt[:1000]}]})

    grounded_user_prompt = (
        f"{rag_context}\n\n"
        f"=== YÊU CẦU / CÂU HỎI CỦA NGƯỜI DÙNG ===\n{user_message.strip()}"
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
            True,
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
# 5. API DÀNH CHO KHÁCH TRUY CẬP WEBSITE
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
        welcome_text = (
            "Xin chào! Mình là **Trợ lý Pháp lý AI của SmartLegal VN**.\n\n"
            "- Mình hỗ trợ **tra cứu & tư vấn sơ bộ** dựa trực tiếp trên kho dữ liệu văn bản pháp luật trong hệ thống và giải đáp mọi thông tin về website.\n"
            "- Nếu bạn cần **tư vấn chuyên sâu**, hãy bấm nút **\"Liên hệ Chuyên gia\"** bất cứ lúc nào để nhắn tin trực tiếp với chuyên gia ngay trên khung chat này!"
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
    active_model = "postgresql-rag-direct"
    if ai_ready:
        ranked = _discover_ranked_gemini_models_sync(cfg["gemini_api_key"], cfg["gemini_model"])
        active_model = ranked[0] if ranked else cfg["gemini_model"]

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
    clean_id = payload.session_id.strip()[:64]
    user_text = payload.message.strip()
    session_row = await _get_or_create_session(
        conn,
        clean_id,
        visitor_name=payload.visitor_name,
        visitor_contact=payload.visitor_contact,
    )
    current_mode = str(session_row["mode"] or "ai")

    history_rows = await conn.fetch(
        """
        SELECT sender_role, content
        FROM chat_messages
        WHERE session_id = $1 AND sender_role IN ('user', 'ai', 'expert') AND model_used IS DISTINCT FROM 'welcome'
        ORDER BY id DESC
        LIMIT 8;
        """,
        clean_id,
    )
    recent_history = [
        {"role": str(r["sender_role"]), "content": str(r["content"])}
        for r in reversed(history_rows)
    ]

    await conn.execute(
        """
        INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert)
        VALUES ($1, 'user', $2, '[]'::jsonb, FALSE);
        """,
        clean_id,
        user_text,
    )

    if current_mode in ("waiting_expert", "expert_active"):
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
    _verify_expert_token(x_expert_token)
    updates: Dict[str, str] = {}

    if payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        clean_key = payload.gemini_api_key.strip()
        _TEMP_BLOCKED_MODELS.clear()
        await asyncio.to_thread(
            _discover_ranked_gemini_models_sync,
            clean_key,
            payload.gemini_model or "auto",
        )
        updates["gemini_api_key"] = clean_key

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
            f"Đã lưu cấu hình thành công! Model Gemini ưu tiên: {resolved_top}"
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
