"""
Router Chatbox Tư vấn Pháp luật Thông minh (High-Speed Dynamic RAG + Gemini 4)
kết hợp Bàn Trực Tư vấn Luật sư 2 Chiều (hiển thị Tên Luật sư & Đặt tên người đang trao đổi).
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
from app.ingest_scheduler import TOTAL_TARGET_VBQPPL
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
    ExpertRenameSessionRequest,
    ExpertReplyRequest,
    VisitorMessageRequest,
)

logger = logging.getLogger("smart_legal.routers.chat")

router = APIRouter()

CHAT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "chat_config.json"
TOKEN_SALT = "smartlegal_tracuuvbpl_expert_v1"

OFFICIAL_12_DOC_TYPES: Tuple[str, ...] = (
    "Hiến pháp",
    "Bộ luật",
    "Luật",
    "Nghị định",
    "Nghị quyết",
    "Nghị quyết liên tịch",
    "Quyết định",
    "Thông tư",
    "Thông tư liên tịch",
    "Thông tư liên bộ",
    "Chỉ thị",
    "Công văn",
)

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
    "gặp luật sư",
    "liên hệ chuyên gia",
    "liên hệ luật sư",
)

DIRECT_HANDOVER_PHRASES: Tuple[str, ...] = (
    "gặp chuyên gia",
    "gặp luật sư",
    "liên hệ chuyên gia",
    "liên hệ luật sư",
    "kết nối chuyên gia",
    "kết nối luật sư",
    "nhắn tin với chuyên gia",
    "nhắn tin với luật sư",
    "nhắn tin trực tiếp với chuyên gia",
    "nhắn tin trực tiếp với luật sư",
    "chat với chuyên gia",
    "chat với luật sư",
    "tư vấn trực tiếp với luật sư",
)

WEB_OVERVIEW_FAST_UNACCENTED_REGEX = re.compile(
    r"^[\s,.!?~]*(?:website|trang\s+web|web|he\s+thong|nen\s+tang|smartlegal(?:\s+vn)?|tracuuvbpl)"
    r"(?:\s+(?:nay|cua\s+ban|cua\s+minh))?"
    r"\s+(?:la\s+gi|dung\s+de\s+lam\s+gi|co\s+(?:nhung\s+)?(?:tinh\s+nang|chuc\s+nang)\s+gi|hoat\s+dong\s+nhu\s+the\s+nao|gioi\s+thieu)[\s,.!?~]*$"
    r"|^[\s,.!?~]*gioi\s+thieu\s+(?:ve\s+)?(?:website|trang\s+web|web|he\s+thong|smartlegal(?:\s+vn)?|tracuuvbpl)(?:\s+nay)?[\s,.!?~]*$",
    re.IGNORECASE,
)

WEB_META_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:trang\s+web|website|web\s+này|hệ\s+thống\s+này|smartlegal|tracuuvbpl)\b", re.IGNORECASE),
    re.compile(r"\b(?:bao\s+nhiêu\s+văn\s+bản|bao\s+nhiêu\s+điều\s+khoản|tổng\s+số\s+văn\s+bản|kho\s+dữ\s+liệu)\b", re.IGNORECASE),
    re.compile(r"\b(?:có\s+những\s+chức\s+năng|có\s+tính\s+năng\s+gì|hướng\s+dẫn\s+sử\s+dụng|cách\s+dùng\s+web)\b", re.IGNORECASE),
)

EXACT_GREETING_UNACCENTED_REGEX = re.compile(
    r"^[\s,.!?~]*(?:xin\s+chao|chao\s+ban|chao\s+ad|chao\s+admin|chao\s+ai|chao\s+luat\s+su|chao\s+em|chao\s+anh|chao\s+chi|chao|hello|hi|hey|alo|a\s*lo|good\s+morning|good\s+afternoon|good\s+evening)(?:\s+(?:ban|ad|ai|smartlegal|tro\s+ly|nhe|nha|a|oi))*[\s,.!?~]*$",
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

COLLOQUIAL_TO_STATUTORY_EXPANSIONS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bvượt\s+đèn\s+(?:đỏ|vàng)\b", re.IGNORECASE), "không chấp hành hiệu lệnh của đèn tín hiệu giao thông"),
    (re.compile(r"\bxe\s+máy\b", re.IGNORECASE), "xe mô tô xe gắn máy"),
    (re.compile(r"\b(?:uống\s+rượu\s+bia|thổi\s+nồng\s+độ\s+cồn|nồng\s+độ\s+cồn)\b", re.IGNORECASE), "trong máu hoặc hơi thở có nồng độ cồn"),
    (re.compile(r"\b(?:chạy\s+)?quá\s+tốc\s+độ\b", re.IGNORECASE), "điều khiển xe chạy quá tốc độ quy định"),
    (re.compile(r"\bđi\s+ngược\s+chiều\b", re.IGNORECASE), "đi ngược chiều của đường một chiều đi ngược chiều trên đường có biển cấm"),
    (re.compile(r"\bkhông\s+đội\s+mũ\s+bảo\s+hiểm\b", re.IGNORECASE), "không đội mũ bảo hiểm cho người đi mô tô xe máy"),
    (re.compile(r"\b(?:không\s+có\s+bằng\s+lái|quên\s+mang\s+bằng\s+lái)\b", re.IGNORECASE), "không có giấy phép lái xe không mang theo giấy phép lái xe"),
    (re.compile(r"\btrừ\s+điểm\s+bằng\s+lái\b", re.IGNORECASE), "trừ điểm giấy phép lái xe phục hồi điểm giấy phép lái xe"),
    (re.compile(r"\bnghỉ\s+việc\s+không\s+(?:cần\s+)?báo\s+trước\b", re.IGNORECASE), "quyền đơn phương chấm dứt hợp đồng lao động của người lao động không cần báo trước"),
    (re.compile(r"\b(?:đuổi\s+việc|bị\s+cho\s+nghỉ\s+việc)\b", re.IGNORECASE), "đơn phương chấm dứt hợp đồng lao động trái pháp luật xử lý kỷ luật sa thải"),
    (re.compile(r"\b(?:nợ|chậm)\s+lương\b", re.IGNORECASE), "không được trả đủ lương hoặc trả lương không đúng thời hạn"),
    (re.compile(r"\b(?:tăng\s+ca|OT)\b", re.IGNORECASE), "làm thêm giờ tiền lương làm thêm giờ"),
    (re.compile(r"\brút\s+bhxh\s+1\s+lần\b", re.IGNORECASE), "hưởng bảo hiểm xã hội một lần"),
    (re.compile(r"\bnghỉ\s+thai\s+sản\b", re.IGNORECASE), "thời gian hưởng chế độ khi sinh con chế độ thai sản"),
    (re.compile(r"\b(?:sổ\s+đỏ|sổ\s+hồng)\b", re.IGNORECASE), "giấy chứng nhận quyền sử dụng đất quyền sở hữu tài sản gắn liền với đất"),
    (re.compile(r"\bsang\s+tên\s+(?:sổ\s+đỏ|đất)\b", re.IGNORECASE), "đăng ký biến động đất đai chuyển nhượng quyền sử dụng đất"),
    (re.compile(r"\bđền\s+bù\s+(?:đất|giải\s+tỏa)\b", re.IGNORECASE), "bồi thường hỗ trợ tái định cư khi nhà nước thu hồi đất"),
    (re.compile(r"\bđất\s+không\s+giấy\s+tờ\b", re.IGNORECASE), "cấp giấy chứng nhận quyền sử dụng đất đối với hộ gia đình cá nhân đang sử dụng đất không có giấy tờ"),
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
_TEMP_BLOCKED_MODELS: Dict[str, float] = {}


def _strip_accents(s: str) -> str:
    nfd = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


# ==============================================================================
# 1. QUẢN LÝ CẤU HÌNH GEMINI API, TÊN LUẬT SƯ & XÁC THỰC
# ==============================================================================
def _load_chat_config() -> Dict[str, str]:
    cfg: Dict[str, str] = {
        "gemini_api_key": os.getenv("GEMINI_API_KEY", "").strip(),
        "gemini_model": os.getenv("GEMINI_MODEL", "auto").strip() or "auto",
        "default_lawyer_name": os.getenv("DEFAULT_LAWYER_NAME", "Luật sư Tư vấn").strip() or "Luật sư Tư vấn",
        "expert_password": os.getenv("EXPERT_PASSWORD", "tracuuvbpl2026").strip() or "tracuuvbpl2026",
    }
    if CHAT_CONFIG_PATH.is_file():
        try:
            saved = json.loads(CHAT_CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                for key in ("gemini_api_key", "gemini_model", "default_lawyer_name", "expert_password"):
                    if str(saved.get(key, "")).strip():
                        cfg[key] = str(saved[key]).strip()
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
            detail="Mã xác thực không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.",
        )


# ==============================================================================
# 2. KHỞI TẠO & NÂNG CẤP BẢNG POSTGRESQL TỰ ĐỘNG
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
        assigned_lawyer_name VARCHAR(120),
        mode VARCHAR(24) NOT NULL DEFAULT 'ai',
        unread_for_expert INTEGER NOT NULL DEFAULT 0,
        unread_for_visitor INTEGER NOT NULL DEFAULT 0,
        last_message_preview TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS assigned_lawyer_name VARCHAR(120);

    CREATE INDEX IF NOT EXISTS idx_chat_sessions_updated_at
        ON chat_sessions (updated_at DESC);

    CREATE TABLE IF NOT EXISTS chat_messages (
        id SERIAL PRIMARY KEY,
        session_id VARCHAR(64) NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
        sender_role VARCHAR(24) NOT NULL,
        sender_name VARCHAR(120),
        content TEXT NOT NULL,
        citations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
        suggest_expert BOOLEAN NOT NULL DEFAULT FALSE,
        model_used VARCHAR(80),
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS sender_name VARCHAR(120);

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
    cfg = _load_chat_config()
    lawyer_name = (
        row["assigned_lawyer_name"]
        if "assigned_lawyer_name" in row and row["assigned_lawyer_name"]
        else cfg["default_lawyer_name"]
    )
    return ChatSessionSummary(
        session_id=str(row["session_id"]),
        visitor_name=str(row["visitor_name"] or "Khách truy cập"),
        visitor_contact=row["visitor_contact"],
        assigned_lawyer_name=lawyer_name,
        mode=str(row["mode"] or "ai"),
        unread_for_expert=int(row["unread_for_expert"] or 0),
        unread_for_visitor=int(row["unread_for_visitor"] or 0),
        last_message_preview=row["last_message_preview"],
        created_at=row["created_at"].isoformat(),
        updated_at=row["updated_at"].isoformat(),
    )


def _row_to_message_out(row: asyncpg.Record, fallback_lawyer_name: str = "Luật sư Tư vấn") -> ChatMessageOut:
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
    role = str(row["sender_role"])
    s_name = row["sender_name"] if "sender_name" in row else None
    if role == "expert" and not s_name:
        s_name = fallback_lawyer_name

    return ChatMessageOut(
        id=int(row["id"]),
        session_id=str(row["session_id"]),
        sender_role=role,
        sender_name=s_name,
        content=str(row["content"]),
        citations=citations,
        suggest_expert=bool(row["suggest_expert"]),
        model_used=row["model_used"],
        created_at=row["created_at"].isoformat(),
    )


# ==============================================================================
# 3. SỐ LIỆU HỆ THỐNG SẠCH GỌN (CHỈ 12 LOẠI VĂN BẢN CHUẨN, KHÔNG THUẬT NGỮ KỸ THUẬT)
# ==============================================================================
async def _get_live_web_and_db_snapshot(conn: asyncpg.Connection) -> Dict[str, Any]:
    global _WEB_STATS_CACHE
    now = time.monotonic()
    if _WEB_STATS_CACHE[1] and (now - _WEB_STATS_CACHE[0] < 300.0):
        return _WEB_STATS_CACHE[1]

    doc_count = int(
        await conn.fetchval(
            "SELECT COUNT(*) FROM legal_documents WHERE doc_type = ANY($1::text[]);",
            list(OFFICIAL_12_DOC_TYPES),
        )
        or 0
    )
    approx_clauses = int(
        await conn.fetchval(
            "SELECT GREATEST(reltuples::bigint, 0) FROM pg_class WHERE relname = 'legal_clauses';"
        )
        or 0
    )
    type_rows = await conn.fetch(
        """
        SELECT doc_type, COUNT(*)::int AS cnt
        FROM legal_documents
        WHERE doc_type = ANY($1::text[])
        GROUP BY doc_type
        ORDER BY cnt DESC;
        """,
        list(OFFICIAL_12_DOC_TYPES),
    )
    status_rows = await conn.fetch(
        """
        SELECT status, COUNT(*)::int AS cnt
        FROM legal_documents
        WHERE doc_type = ANY($1::text[])
        GROUP BY status
        ORDER BY cnt DESC;
        """,
        list(OFFICIAL_12_DOC_TYPES),
    )

    snapshot: Dict[str, Any] = {
        "doc_count": doc_count,
        "clause_count": approx_clauses,
        "target_total_docs": TOTAL_TARGET_VBQPPL,
        "by_type": [f"{r['doc_type']}: {int(r['cnt']):,}".replace(",", ".") for r in type_rows],
        "by_status": [f"{r['status']}: {int(r['cnt']):,}".replace(",", ".") for r in status_rows],
    }
    _WEB_STATS_CACHE = (now, snapshot)
    return snapshot


def _build_concise_website_overview(snapshot: Dict[str, Any]) -> str:
    """Câu trả lời súc tích, thân thiện, đầy đủ ý khi khách hỏi 'website của bạn là gì' (0 thuật ngữ kỹ thuật thừa)."""
    doc_fmt = f"{snapshot['doc_count']:,}".replace(",", ".")
    return (
        "**SmartLegal VN (`tracuuvbpl.id.vn`)** là nền tảng tra cứu, đối chiếu và tư vấn Văn bản Pháp luật Việt Nam trực tuyến.\n\n"
        f"- **Kho văn bản:** Hiện có **{doc_fmt} văn bản** thuộc 12 loại văn bản pháp luật từ Trung ương đến địa phương và vẫn đang tự động cập nhật liên tục.\n"
        "- **Tra cứu thông minh:** Tìm nhanh theo từ khóa hoặc câu hỏi tình huống, lọc chính xác theo loại văn bản, cơ quan ban hành, lĩnh vực và hiệu lực.\n"
        "- **Đọc & Dẫn chiếu:** Đọc toàn văn theo mục lục *Chương → Điều → Khoản*, bấm xem nhanh điều khoản được viện dẫn ngay tại chỗ.\n"
        "- **Sửa đổi bổ sung:** So sánh song song điểm mới giữa bản trước sửa đổi và bản hiện hành.\n"
        "- **Tư vấn & Luật sư:** Giải đáp sơ bộ quy định pháp luật và kết nối nhắn tin trực tiếp với Luật sư ngay trên khung chat."
    )


def _format_platform_info_block(snapshot: Dict[str, Any]) -> str:
    doc_fmt = f"{snapshot['doc_count']:,}".replace(",", ".")
    target_fmt = f"{snapshot['target_total_docs']:,}".replace(",", ".")
    return (
        "=== THÔNG TIN WEBSITE SMARTLEGAL VN (https://tracuuvbpl.id.vn) ===\n"
        f"- Quy mô hiện có: {doc_fmt} văn bản pháp luật (đang cập nhật tự động hướng tới {target_fmt} văn bản).\n"
        f"- Thống kê theo 12 loại văn bản chính thức: {', '.join(snapshot['by_type'])}.\n"
        f"- Tình trạng hiệu lực: {', '.join(snapshot['by_status'])}.\n"
        "- 4 tính năng cốt lõi: (1) Tra cứu pháp luật theo từ khóa & tình huống kèm bộ lọc 12 loại văn bản chuẩn cơ quan ban hành; "
        "(2) Đọc văn bản theo mục lục Chương-Điều-Khoản kèm xem nhanh dẫn chiếu chéo; "
        "(3) Sửa đổi bổ sung đối chiếu bản cũ và bản mới; "
        "(4) Trợ lý tư vấn sơ bộ và nhắn tin trực tiếp với Luật sư.\n"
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
    snapshot = await _get_live_web_and_db_snapshot(conn)
    core_query = _build_contextual_search_query(user_message, recent_history)

    collected_clauses: List[Dict[str, Any]] = []
    seen_clause_ids: set[int] = set()
    matched_doc_summaries: List[str] = []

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
            LIMIT 4;
            """,
            *params,
        )
        for r in exact_rows:
            cid = int(r["clause_id"])
            if cid not in seen_clause_ids:
                seen_clause_ids.add(cid)
                collected_clauses.append(dict(r))

    named_law_match = NAMED_LAW_TITLE_REGEX.search(core_query)
    if named_law_match:
        law_phrase = re.sub(r"\s+", " ", named_law_match.group(1)).strip()
        short_law_title = " ".join(law_phrase.split()[:6])
        doc_rows = await conn.fetch(
            """
            SELECT
                id, doc_number, title, doc_type, issuing_body, issued_date, effective_date, status, summary
            FROM legal_documents
            WHERE title ILIKE $1
              AND doc_type = ANY($3::text[])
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
            LIMIT 4;
            """,
            f"%{short_law_title}%",
            short_law_title,
            list(OFFICIAL_12_DOC_TYPES),
        )
        if doc_rows:
            for dr in doc_rows:
                sum_txt = f" — Tóm tắt: {str(dr['summary'])[:200]}" if dr["summary"] else ""
                matched_doc_summaries.append(
                    f"- [{dr['doc_number']}] {dr['title']} ({dr['doc_type']} - {dr['issuing_body']}, "
                    f"hiệu lực {dr['effective_date']}, {dr['status']}){sum_txt}"
                )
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
            hierarchy_bonus = 0.025 if str(it.doc_type) in ("Hiến pháp", "Bộ luật", "Luật", "Nghị định") else 0.0
            year_bonus = min(0.036, max(0, eff_year - 2006) * 0.0018)
            superseded_penalty = -0.060 if str(it.doc_number).strip().upper() in superseded_nums else 0.0
            return float(it.rrf_score) + valid_bonus + hierarchy_bonus + year_bonus + superseded_penalty

        candidate_items.sort(key=_legal_recency_priority, reverse=True)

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
            if len(collected_clauses) >= 6:
                break
    except Exception as exc:
        logger.warning("Hybrid RAG search cảnh báo: %s", exc)

    top_clauses = collected_clauses[:5]

    citations: List[ChatCitation] = []
    for c in top_clauses[:3]:
        raw_txt = str(c.get("content_raw") or "").strip()
        excerpt = raw_txt[:180] + ("..." if len(raw_txt) > 180 else "")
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
            prev_short = str(c["previous_version_text"]).strip()[:240]
            prev_note = f"\n   - Bản trước sửa đổi: {prev_short}"
        clauses_context_lines.append(
            f"[{idx}] {c['doc_title']} ({c['doc_number']} | {c['doc_type']} | {c.get('issuing_body') or 'N/A'} | "
            f"Hiệu lực: {c.get('effective_date')} | {c['status']})\n"
            f"   - Điều {c['article_number']} ({c['article_title']}) - Khoản {c['clause_number']}: {str(c['content_raw'])[:700]}"
            f"{prev_note}"
        )

    also_asks_web = any(pat.search(user_message) for pat in WEB_META_PATTERNS)
    if also_asks_web:
        rag_context = _format_platform_info_block(snapshot)
    else:
        doc_fmt = f"{snapshot['doc_count']:,}".replace(",", ".")
        rag_context = f"Hệ thống SmartLegal VN (tracuuvbpl.id.vn) — Kho văn bản hiện có {doc_fmt} văn bản.\n"

    if matched_doc_summaries:
        rag_context += "\n=== VĂN BẢN KHỚP TÊN TRỰC TIẾP ===\n" + "\n".join(matched_doc_summaries) + "\n"

    rag_context += "\n=== ĐIỀU KHOẢN TRÍCH XUẤT ===\n"
    if clauses_context_lines:
        rag_context += "\n\n".join(clauses_context_lines)
    else:
        rag_context += "(Chưa có điều khoản khớp trực tiếp từ khóa này trong kho hiện tại.)"

    return rag_context, citations


# ==============================================================================
# 4. GEMINI 4 TỐC ĐỘ CAO + CHUẨN HÓA HỘI THOẠI NHIỀU LƯỢT (KHÔNG BAO GIỜ LỖI 400)
# ==============================================================================
def _is_model_temporarily_blocked(model_name: str) -> bool:
    until = _TEMP_BLOCKED_MODELS.get(model_name)
    if until is None:
        return False
    if time.monotonic() >= until:
        _TEMP_BLOCKED_MODELS.pop(model_name, None)
        return False
    return True


def _normalize_gemini_contents(
    recent_history: List[Dict[str, str]],
    grounded_user_prompt: str,
) -> List[Dict[str, Any]]:
    """
    Đảm bảo mảng `contents` gửi lên Gemini REST API luôn:
    1. Bắt đầu bằng `role == 'user'` (loại bỏ các lượt `model` lẻ ở đầu khi cắt LIMIT).
    2. Luân phiên chặt chẽ `user <-> model` (gộp các tin nhắn cùng role liên tiếp) để không bao giờ bị lỗi HTTP 400!
    """
    merged: List[Dict[str, str]] = []
    for h in recent_history[-6:]:
        role = "model" if h.get("role") in ("ai", "expert") else "user"
        txt = str(h.get("content") or "").strip()
        if not txt:
            continue
        if not merged and role == "model":
            continue
        if merged and merged[-1]["role"] == role:
            merged[-1]["text"] = f"{merged[-1]['text']}\n{txt[:700]}"
        else:
            merged.append({"role": role, "text": txt[:700]})

    if merged and merged[-1]["role"] == "user":
        merged[-1]["text"] = f"{merged[-1]['text']}\n\n{grounded_user_prompt}"
    else:
        merged.append({"role": "user", "text": grounded_user_prompt})

    return [{"role": item["role"], "parts": [{"text": item["text"]}]} for item in merged]


def _discover_ranked_gemini_models_sync(api_key: str, preferred_model: str) -> List[str]:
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

    active_first = [m for m in ordered if not _is_model_temporarily_blocked(m)]
    blocked_tail = [m for m in ordered if _is_model_temporarily_blocked(m)]
    return active_first + blocked_tail


def _call_gemini_generate_sync(
    api_key: str,
    candidate_models: List[str],
    system_instruction: str,
    conversation_contents: List[Dict[str, Any]],
) -> Tuple[str, str]:
    last_error = ""
    for model_name in candidate_models[:5]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model_name)}:generateContent?key={urllib.parse.quote(api_key)}"
        )
        payload: Dict[str, Any] = {
            "systemInstruction": {
                "parts": [{"text": system_instruction}],
            },
            "contents": conversation_contents,
            "generationConfig": {
                "temperature": 0.15,
                "topP": 0.9,
                "maxOutputTokens": 2500,
                "thinkingConfig": {"thinkingBudget": 0},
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
            with urllib.request.urlopen(req, timeout=16) as resp:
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

            if http_err.code == 400 and "thinking" in err_body.lower():
                payload["generationConfig"].pop("thinkingConfig", None)
                retry_req = urllib.request.Request(
                    url,
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json; charset=utf-8"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(retry_req, timeout=16) as retry_resp:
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

            if http_err.code in (429, 404, 403):
                _TEMP_BLOCKED_MODELS[model_name] = time.monotonic() + 900.0
            continue
        except Exception as exc:
            last_error = f"{model_name}: {exc}"
            continue

    raise RuntimeError(f"Không thể gọi Gemini API ({last_error})")


def _build_instant_social_or_web_reply(user_message: str, snapshot: Dict[str, Any]) -> Optional[str]:
    """Phản hồi tức thì (< 5ms), ngắn gọn, tự nhiên, không thuật ngữ kỹ thuật cho câu chào hỏi & giới thiệu web."""
    clean = user_message.strip()
    unaccented = _strip_accents(clean).lower()
    doc_count = int(snapshot.get("doc_count", 0))
    doc_fmt = f"{doc_count:,}".replace(",", ".") if doc_count > 0 else "77.700+"

    if EXACT_GREETING_UNACCENTED_REGEX.match(unaccented):
        return (
            f"Xin chào bạn! Mình là **Trợ lý Pháp lý của SmartLegal VN** (hiện kết nối hơn **{doc_fmt} văn bản pháp luật**).\n\n"
            "Bạn hãy nhập **câu hỏi tình huống**, **mức phạt** hoặc **tên văn bản** cần tra cứu; hoặc bấm **Gặp Luật sư** ở góc trên nếu cần tư vấn hồ sơ chuyên sâu nhé!"
        )

    if THANKS_OR_BYE_UNACCENTED_REGEX.match(unaccented):
        if any(b in unaccented for b in ("tam biet", "bye", "goodbye")):
            return "Chào tạm biệt bạn! Khi nào cần tra cứu quy định hoặc trao đổi cùng Luật sư, bạn cứ mở khung chat nhắn mình nhé."
        return "Rất vui vì đã hỗ trợ được bạn! Nếu cần hỏi thêm điều khoản nào khác hoặc kết nối Luật sư, bạn cứ nhắn tiếp nhé."

    if BOT_IDENTITY_UNACCENTED_REGEX.match(unaccented):
        return (
            f"Mình là **Trợ lý Pháp lý AI của SmartLegal VN (`tracuuvbpl.id.vn`)**.\n\n"
            f"- Tra cứu nhanh quy định, điều khoản và mức phạt từ kho **{doc_fmt} văn bản pháp luật**.\n"
            "- Giải đáp thông tin và tính năng trên hệ thống.\n"
            "- Kết nối để bạn nhắn tin trực tiếp với **Luật sư** ngay trên khung chat khi cần tư vấn chuyên sâu."
        )

    if WEB_OVERVIEW_FAST_UNACCENTED_REGEX.match(unaccented):
        return _build_concise_website_overview(snapshot)

    return None


def _build_local_rag_fallback_answer(
    user_message: str,
    citations: List[ChatCitation],
    snapshot: Dict[str, Any],
    needs_expert: bool,
) -> str:
    if any(pat.search(user_message) for pat in WEB_META_PATTERNS):
        return _build_concise_website_overview(snapshot)

    if not citations:
        return (
            "Hiện chưa tìm thấy điều khoản khớp trực tiếp với câu hỏi này trong kho dữ liệu đã nạp.\n\n"
            "Bạn có thể nhập rõ hơn tên văn bản/hành vi cụ thể, hoặc bấm **Gặp Luật sư** để được tư vấn trực tiếp ngay trên khung chat nhé!"
        )

    top = citations[0]
    bullet_lines = [
        f"- **Điều {c.article_number} Khoản {c.clause_number} ({c.doc_number} – {c.status}):** {c.excerpt}"
        for c in citations[:3]
    ]
    tail = (
        "\n\n*Nếu vụ việc của bạn cần phân tích hồ sơ chuyên sâu, hãy bấm **Gặp Luật sư** để trao đổi trực tiếp.*"
        if not needs_expert
        else "\n\n👉 **Gợi ý:** Tình huống này cần xem xét hồ sơ chi tiết, bạn hãy bấm nút **Gặp Luật sư** bên dưới để nhắn tin trực tiếp nhé!"
    )
    return (
        f"Căn cứ quy định tại **Điều {top.article_number} Khoản {top.clause_number} ({top.doc_number})**:\n\n"
        + "\n".join(bullet_lines)
        + tail
    )


async def generate_legal_advisor_reply(
    conn: asyncpg.Connection,
    user_message: str,
    recent_history: List[Dict[str, str]],
) -> Tuple[str, List[ChatCitation], bool, str]:
    msg_lower = user_message.lower().strip()

    if any(p in msg_lower for p in DIRECT_HANDOVER_PHRASES):
        return (
            "Bạn hãy bấm nút **\"Nhắn tin trực tiếp với Luật sư\"** ngay bên dưới để bắt đầu cuộc trò chuyện trực tiếp tại khung chat này nhé!",
            [],
            True,
            "system-handover",
        )

    snapshot = await _get_live_web_and_db_snapshot(conn)
    instant_reply = _build_instant_social_or_web_reply(user_message, snapshot)
    if instant_reply is not None:
        return instant_reply, [], False, "instant-fastpath"

    needs_expert = any(kw in msg_lower for kw in DEEP_CASE_KEYWORDS)
    cfg = _load_chat_config()
    api_key = cfg["gemini_api_key"]

    is_pure_web_question = any(pat.search(user_message) for pat in WEB_META_PATTERNS) and not NAMED_LAW_TITLE_REGEX.search(
        _strip_conversational_prefix(user_message)
    )
    if is_pure_web_question:
        rag_context = _format_platform_info_block(snapshot)
        citations: List[ChatCitation] = []
    else:
        rag_context, citations = await retrieve_postgresql_rag_context(conn, user_message, recent_history)

    if not api_key:
        fallback_text = _build_local_rag_fallback_answer(user_message, citations, snapshot, needs_expert)
        return fallback_text, citations, needs_expert or (len(citations) == 0 and not is_pure_web_question), "rag-direct"

    system_instruction = (
        "Bạn là Trợ lý Pháp lý AI của nền tảng SmartLegal VN (tracuuvbpl.id.vn).\n"
        "QUY TẮC TRẢ LỜI BẮT BUỘC:\n"
        "1. NGẮN GỌN, DỄ ĐỌC, ĐẦY ĐỦ Ý CỐT LÕI:\n"
        "   - Trả lời thẳng vào trọng tâm ngay câu đầu tiên. Độ dài vừa vặn khoảng 4 - 8 dòng gạch đầu dòng súc tích, không viết lan man dài dòng.\n"
        "   - TUYỆT ĐỐI KHÔNG nhắc tới các thuật ngữ kỹ thuật hệ thống (như PostgreSQL, CSDL, BAAI/bge-m3, FTS RRF, vector, chu kỳ nạp 1 phút/lần) và không liệt kê các văn bản ví dụ không liên quan tới câu hỏi.\n"
        "   - Khi người dùng hỏi tra cứu một Luật/Nghị định hoặc tình huống pháp lý, hãy tóm tắt trực tiếp quy định, mức phạt/điều kiện và nêu rõ căn cứ (Điều, Khoản, Số hiệu văn bản, Tình trạng hiệu lực).\n"
        "2. CHÍNH XÁC THEO DỮ LIỆU ĐÍNH KÈM:\n"
        "   - Chỉ sử dụng các văn bản, Điều, Khoản có trong ngữ cảnh đính kèm (ưu tiên văn bản Còn hiệu lực và mới nhất). Không tự bịa số Điều/Khoản.\n"
        "3. PHẠM VI TƯ VẤN SƠ BỘ:\n"
        "   - Chỉ tư vấn sơ bộ quy định pháp luật. Nếu câu hỏi thuộc dạng tranh chấp thực tế phức tạp, khởi kiện/tố tụng hoặc soạn thảo/thẩm định hồ sơ riêng, hãy nêu quy định khung ngắn gọn rồi mời người dùng bấm kết nối Luật sư và đặt thẻ [GOI_Y_CHUYEN_GIA] ở cuối.\n"
    )

    grounded_user_prompt = (
        f"{rag_context}\n\n"
        f"=== CÂU HỎI CỦA NGƯỜI DÙNG ===\n{user_message.strip()}"
    )
    contents = _normalize_gemini_contents(recent_history, grounded_user_prompt)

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
        logger.warning("Gemini API gặp lỗi, dùng bản tóm tắt trực tiếp: %s", exc)
        fallback_text = _build_local_rag_fallback_answer(user_message, citations, snapshot, needs_expert)
        return fallback_text, citations, needs_expert, "rag-fallback"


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
        clean_name = (visitor_name or "").strip() or f"Khách #{session_id[:5].upper()}"
        clean_contact = (visitor_contact or "").strip() or None
        cfg = _load_chat_config()
        row = await conn.fetchrow(
            """
            INSERT INTO chat_sessions (session_id, visitor_name, visitor_contact, assigned_lawyer_name, mode)
            VALUES ($1, $2, $3, $4, 'ai')
            RETURNING *;
            """,
            session_id,
            clean_name,
            clean_contact,
            cfg["default_lawyer_name"],
        )
        welcome_text = (
            "Xin chào! Mình là **Trợ lý Pháp lý SmartLegal VN**.\n"
            "Bạn có thể hỏi nhanh quy định pháp luật, mức phạt, hoặc bấm **Gặp Luật sư** ở góc trên nếu cần tư vấn chuyên sâu."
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
    mark_read: bool = Query(True),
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
        SELECT id, session_id, sender_role, sender_name, content, citations_json, suggest_expert, model_used, created_at
        FROM chat_messages
        WHERE session_id = $1
        ORDER BY id ASC
        LIMIT 200;
        """,
        clean_id,
    )
    cfg = _load_chat_config()
    summary = _row_to_session_summary(session_row)
    lawyer_display = summary.assigned_lawyer_name or cfg["default_lawyer_name"]

    ai_ready = bool(cfg["gemini_api_key"])
    active_model = "rag-direct"
    if ai_ready:
        ranked = _discover_ranked_gemini_models_sync(cfg["gemini_api_key"], cfg["gemini_model"])
        active_model = ranked[0] if ranked else cfg["gemini_model"]

    return ChatSessionDetailOut(
        session=summary,
        messages=[_row_to_message_out(r, fallback_lawyer_name=lawyer_display) for r in msg_rows],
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
        sys_msg = "Đã chuyển về chế độ **Trợ lý AI**. Bạn có thể tiếp tục đặt câu hỏi tra cứu ngay!"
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
        if payload.note and payload.note.strip():
            await conn.execute(
                """
                INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert)
                VALUES ($1, 'user', $2, '[]'::jsonb, FALSE);
                """,
                clean_id,
                payload.note.strip(),
            )

        sys_msg = "Đã kết nối tới **Luật sư tư vấn**. Bạn hãy nhắn nội dung cần hỗ trợ ngay bên dưới, Luật sư sẽ phản hồi trực tiếp tại đây."
        await conn.execute(
            """
            INSERT INTO chat_messages (session_id, sender_role, content, citations_json, suggest_expert, model_used)
            VALUES ($1, 'system', $2, '[]'::jsonb, FALSE, 'system');
            """,
            clean_id,
            sys_msg,
        )
        preview = (payload.note or "Khách yêu cầu tư vấn trực tiếp cùng Luật sư").strip()[:160]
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
# 6. API DÀNH CHO LUẬT SƯ / QUẢN TRỊ (NHẮN TIN, ĐẶT TÊN LUẬT SƯ & ĐẶT TÊN KHÁCH)
# ==============================================================================
@router.post("/chat/expert/login")
async def expert_login(payload: ExpertAuthRequest) -> Dict[str, Any]:
    cfg = _load_chat_config()
    if not hmac.compare_digest(payload.password.strip(), cfg["expert_password"]):
        raise HTTPException(status_code=401, detail="Mật khẩu không chính xác.")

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
        "default_lawyer_name": cfg["default_lawyer_name"],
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
        "default_lawyer_name": cfg["default_lawyer_name"],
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

    if payload.default_lawyer_name is not None and payload.default_lawyer_name.strip():
        updates["default_lawyer_name"] = payload.default_lawyer_name.strip()

    if payload.new_expert_password is not None and payload.new_expert_password.strip():
        if len(payload.new_expert_password.strip()) < 4:
            raise HTTPException(status_code=400, detail="Mật khẩu cần ít nhất 4 ký tự.")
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
        "default_lawyer_name": new_cfg["default_lawyer_name"],
        "resolved_top_model": resolved_top,
        "message": "Đã lưu cài đặt thành công!",
    }


@router.get("/chat/expert/sessions", response_model=List[ChatSessionSummary])
async def list_expert_sessions(
    filter_mode: str = Query("all"),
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
        SELECT id, session_id, sender_role, sender_name, content, citations_json, suggest_expert, model_used, created_at
        FROM chat_messages
        WHERE session_id = $1
        ORDER BY id ASC
        LIMIT 250;
        """,
        clean_id,
    )
    cfg = _load_chat_config()
    summary = _row_to_session_summary(session_row)
    lawyer_display = summary.assigned_lawyer_name or cfg["default_lawyer_name"]
    return ChatSessionDetailOut(
        session=summary,
        messages=[_row_to_message_out(r, fallback_lawyer_name=lawyer_display) for r in msg_rows],
        ai_ready=bool(cfg["gemini_api_key"]),
        active_model=cfg["gemini_model"],
    )


@router.post("/chat/expert/session/rename", response_model=ChatSessionDetailOut)
async def rename_session_by_expert(
    payload: ExpertRenameSessionRequest,
    x_expert_token: Optional[str] = Header(None),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> ChatSessionDetailOut:
    """Đặt tên / đổi tên cho khách hàng đang trả lời và tên Luật sư phụ trách phiên chat."""
    _verify_expert_token(x_expert_token)
    await ensure_chat_tables(conn)
    clean_id = payload.session_id.strip()[:64]

    updates: List[str] = []
    args: List[Any] = [clean_id]

    if payload.visitor_name is not None and payload.visitor_name.strip():
        args.append(payload.visitor_name.strip())
        updates.append(f"visitor_name = ${len(args)}")
    if payload.visitor_contact is not None:
        args.append(payload.visitor_contact.strip() or None)
        updates.append(f"visitor_contact = ${len(args)}")
    old_row = await conn.fetchrow(
        "SELECT assigned_lawyer_name FROM chat_sessions WHERE session_id = $1;",
        clean_id,
    )
    old_lawyer = (
        str(old_row["assigned_lawyer_name"]).strip()
        if old_row and old_row["assigned_lawyer_name"]
        else _load_chat_config()["default_lawyer_name"]
    )

    if payload.assigned_lawyer_name is not None and payload.assigned_lawyer_name.strip():
        clean_lawyer = payload.assigned_lawyer_name.strip()
        args.append(clean_lawyer)
        updates.append(f"assigned_lawyer_name = ${len(args)}")
        _save_chat_config({"default_lawyer_name": clean_lawyer})
        # Cập nhật luôn tên Luật sư cho các tin nhắn Luật sư & dòng thông báo hệ thống trong phiên này
        await conn.execute(
            "UPDATE chat_messages SET sender_name = $2 WHERE session_id = $1 AND sender_role = 'expert';",
            clean_id,
            clean_lawyer,
        )
        if old_lawyer and old_lawyer != clean_lawyer:
            await conn.execute(
                """
                UPDATE chat_messages
                SET content = replace(content, $2, $3)
                WHERE session_id = $1 AND sender_role = 'system';
                """,
                clean_id,
                old_lawyer,
                clean_lawyer,
            )

    if updates:
        await conn.execute(
            f"UPDATE chat_sessions SET {', '.join(updates)} WHERE session_id = $1;",
            *args,
        )

    return await get_expert_session_detail(clean_id, x_expert_token=x_expert_token, conn=conn)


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

    sess = await conn.fetchrow(
        "SELECT assigned_lawyer_name FROM chat_sessions WHERE session_id = $1;",
        clean_id,
    )
    if sess is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên hội thoại này.")

    cfg = _load_chat_config()
    chosen_lawyer_name = (
        payload.lawyer_name.strip()
        if payload.lawyer_name and payload.lawyer_name.strip()
        else (sess["assigned_lawyer_name"] or cfg["default_lawyer_name"])
    )
    if payload.lawyer_name and payload.lawyer_name.strip():
        _save_chat_config({"default_lawyer_name": chosen_lawyer_name})

    await conn.execute(
        """
        INSERT INTO chat_messages (session_id, sender_role, sender_name, content, citations_json, suggest_expert, model_used)
        VALUES ($1, 'expert', $2, $3, '[]'::jsonb, FALSE, 'expert-live');
        """,
        clean_id,
        chosen_lawyer_name,
        reply_text,
    )
    await conn.execute(
        """
        UPDATE chat_sessions
        SET mode = 'expert_active',
            assigned_lawyer_name = $2,
            unread_for_expert = 0,
            unread_for_visitor = unread_for_visitor + 1,
            last_message_preview = $3,
            updated_at = CURRENT_TIMESTAMP
        WHERE session_id = $1;
        """,
        clean_id,
        chosen_lawyer_name,
        f"{chosen_lawyer_name}: {reply_text[:130]}",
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
    cfg = _load_chat_config()
    lawyer_label = (payload.lawyer_name or "").strip() or cfg["default_lawyer_name"]

    if payload.mode == "ai":
        sys_msg = f"**{lawyer_label}** đã hoàn tất phiên tư vấn trực tiếp và chuyển khung chat về lại **Trợ lý AI**."
    else:
        sys_msg = f"**{lawyer_label}** đã tham gia tư vấn trực tiếp trong cuộc trò chuyện này."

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
            assigned_lawyer_name = $3,
            unread_for_expert = 0,
            unread_for_visitor = unread_for_visitor + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE session_id = $1;
        """,
        clean_id,
        payload.mode,
        lawyer_label,
    )
    return await get_expert_session_detail(clean_id, x_expert_token=x_expert_token, conn=conn)
