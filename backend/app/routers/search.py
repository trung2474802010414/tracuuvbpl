"""
Router tìm kiếm thông minh Hybrid Search kết hợp pgvector (Cosine), PostgreSQL FTS (tsvector),
và Cơ chế Dẫn truyền Pháp lý (Cross-Reference Graph Propagation):
1. Chuẩn hóa dấu thanh tiếng Việt ('ma tuý' -> 'ma túy') & chuẩn hóa chữ số pháp lý ('1 vợ 1 chồng' -> 'một vợ một chồng').
2. Khớp hai chiều Tiêu đề Điều luật (Bidirectional Title Matching): Nhận diện chính xác điều luật định nghĩa gốc
   (ví dụ: Điều 39 'Đơn phương chấm dứt hợp đồng lao động trái pháp luật') ngay cả khi câu hỏi của người dùng dài hơn tiêu đề điều luật.
3. Tính dẫn truyền pháp lý (Cross-Reference Propagation): Khi một điều luật gốc (như Điều 39) dẫn chiếu tới các điều khác
   (như 'các điều 35, 36 và 37'), hệ thống tự động đối chiếu chủ thể/ngữ cảnh trong câu hỏi của người dùng
   (ví dụ: 'người sử dụng lao động' vs 'người lao động') với các điều được dẫn chiếu, tự động tô sáng (highlight màu vàng)
   đúng số Điều được dẫn truyền (ví dụ: tô vàng 'Điều 36' và 'Điều 37' nếu hỏi về người sử dụng lao động; tô vàng 'Điều 35' nếu hỏi về người lao động)
   và kéo các điều luật được dẫn truyền đó lên ngay bên dưới điều luật gốc.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
import unicodedata
from collections import OrderedDict
from datetime import date
from typing import Any, Dict, List, Optional, Set, Tuple

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import get_db_connection, vector_to_pg_literal
from app.embedder import get_embedder
from app.schemas import SearchResponse, SearchResultItem

logger = logging.getLogger("smart_legal.routers.search")

router = APIRouter()

RRF_K = 60

# Bộ nhớ đệm kết quả tìm kiếm ngắn hạn (TTL 45s) giúp lọc/phân trang/tìm lại gần như tức thì (< 2ms)
_SEARCH_CACHE: "OrderedDict[Tuple[Any, ...], Tuple[float, SearchResponse]]" = OrderedDict()
_SEARCH_CACHE_TTL_SECONDS = 45.0
_SEARCH_CACHE_MAX_SIZE = 128

# Bảng chuẩn hóa vị trí đặt dấu thanh tiếng Việt
VIETNAMESE_TONE_NORMALIZATION_MAP = {
    "oà": "òa",
    "oá": "óa",
    "oả": "ỏa",
    "oã": "õa",
    "oạ": "ọa",
    "oè": "òe",
    "oé": "óe",
    "oẻ": "ỏe",
    "oẽ": "õe",
    "oẹ": "ọe",
    "uỳ": "ùy",
    "uý": "úy",
    "uỷ": "ủy",
    "uỹ": "ũy",
    "uỵ": "ụy",
    "Oà": "Òa",
    "Oá": "Óa",
    "Oả": "Ỏa",
    "Oã": "Õa",
    "Oạ": "Ọa",
    "Uỳ": "Ùy",
    "Uý": "Úy",
    "Uỷ": "Ủy",
    "Uỹ": "Ũy",
    "Uỵ": "Ụy",
}

COMMON_LEGAL_PHRASE_ALIASES: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b1\s+vợ\s*[,\/]?\s*1\s+chồng\b", re.IGNORECASE), "một vợ một chồng"),
    (re.compile(r"\bmột\s+vợ\s*,\s*một\s+chồng\b", re.IGNORECASE), "một vợ một chồng"),
    (re.compile(r"\btrái\s+quy\s+định\s+(?:của\s+)?pháp\s+luật\b", re.IGNORECASE), "trái pháp luật"),
    (re.compile(r"\btrái\s+luật\b", re.IGNORECASE), "trái pháp luật"),
    (re.compile(r"\bsổ\s+đỏ\b", re.IGNORECASE), "giấy chứng nhận quyền sử dụng đất sổ đỏ"),
    (re.compile(r"\bbằng\s+lái\b", re.IGNORECASE), "giấy phép lái xe"),
]

GENERIC_STOPWORDS_AND_LEGAL_BOILERPLATE = {
    "tôi", "mình", "em", "anh", "chị", "bạn", "cho", "hỏi", "về", "là", "thì",
    "mà", "có", "được", "không", "bị", "như", "thế", "nào", "sao", "tại", "vì",
    "khi", "nếu", "với", "của", "trong", "ngoài", "trên", "dưới", "hay", "hoặc",
    "và", "các", "những", "một", "bao", "nhiêu", "mấy", "luôn", "ngay", "vậy",
    "ạ", "nhé", "đang", "đã", "sẽ", "phải", "cần", "muốn", "làm", "đi",
    "vi", "phạm", "chế", "độ", "quy", "định", "xử", "phạt", "lý", "hành",
    "chính", "trường", "hợp", "áp", "dụng", "luật", "bộ", "nghị", "điều",
    "khoản", "điểm", "người", "cá", "nhân", "cơ", "quan", "nhà", "nước",
    "trách", "nhiệm", "quyền", "nghĩa", "vụ", "theo", "đối", "tượng", "mức",
    "hình", "thức",
}

# Regex trích xuất các thẻ dẫn chiếu chéo trong content_html
LEGAL_REF_SPAN_RE = re.compile(
    r'(<span\s+class="legal-ref"\s+data-doc="([^"]+)"\s+data-article="(\d+)"\s+data-clause="(\d*)">)(.*?)(</span>)',
    re.IGNORECASE | re.DOTALL,
)


def normalize_vietnamese_query(text: str) -> str:
    """Đồng bộ quy tắc bỏ dấu tiếng Việt và chuyển đổi các cụm từ đời thường sang thuật ngữ pháp luật chuẩn."""
    normalized = text.strip()
    for old_seq, new_seq in VIETNAMESE_TONE_NORMALIZATION_MAP.items():
        normalized = normalized.replace(old_seq, new_seq)
    for pattern, replacement in COMMON_LEGAL_PHRASE_ALIASES:
        normalized = pattern.sub(replacement, normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def _has_vietnamese_diacritics(text: str) -> bool:
    """Kiểm tra xem truy vấn của người dùng có gõ dấu tiếng Việt hay không."""
    return bool(re.search(r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", text.lower()))


_PUNCT_WS_RE = re.compile(r'[.,;:!?"\'()\[\]{}/\\\-–—\s]+')
_TOKEN_SPLIT_RE = re.compile(r"[^\w\s]+", flags=re.UNICODE)


def _unaccent_text(text: str) -> str:
    """Bỏ dấu tiếng Việt tương đương hàm unaccent() của PostgreSQL."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", text.lower())
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d")


def _norm_for_phrase(text: Optional[str]) -> str:
    """Chuẩn hóa dấu câu & khoảng trắng một lần duy nhất để so cụm từ có dấu ở tốc độ O(n)."""
    if not text:
        return " "
    return " " + _PUNCT_WS_RE.sub(" ", text.lower()) + " "


def build_subject_phrases_and_tsquery(query: str) -> Tuple[str, str, str, str, str, List[str]]:
    """
    Phân tích câu truy vấn tiếng Việt (dù là từ khóa ngắn 1-2 chữ hay đoạn văn tình huống dài):
    - Trả về `(core_query_str, strict_tsquery, broad_tsquery, title_strict_tsquery, title_broad_tsquery, accented_match_terms)`.
    - Ưu tiên nối bằng `&` cho cụm từ 2-5 chữ để GIN index chọn lọc chính xác (< 20ms), tránh Seq Scan khi gõ cụm từ nhiều chữ như 'thuế thu nhập cá nhân'.
    - Tuyệt đối không tách từ ghép 2 âm tiết thành từ đơn không dấu nối bằng `|` (tránh lỗi 'dâm' khớp nhầm 'bảo đảm').
    """
    cleaned = re.sub(r"[^\w\s]", " ", query.lower(), flags=re.UNICODE)
    all_tokens = [tok.strip("_") for tok in cleaned.split() if tok.strip("_")]

    conversational_only = {
        "tôi", "mình", "em", "anh", "chị", "bạn", "cho", "hỏi", "là", "thì",
        "mà", "có", "được", "không", "như", "thế", "nào", "sao", "bao", "nhiêu",
        "mấy", "vậy", "ạ", "nhé", "luôn", "ngay", "nếu", "khi", "bị", "về",
    }
    # Chỉ tạo bigram từ các cặp từ THỰC SỰ LIỀN KỀ nhau trong câu gốc (không nối bắc cầu qua từ đệm đã bị loại như "bị", "về", "khi")
    token_slots: List[Optional[str]] = [
        None if t in conversational_only else t for t in all_tokens
    ]
    meaningful_tokens = [t for t in all_tokens if t not in conversational_only]

    generic_bigrams = {
        "vi phạm", "chế độ", "quy định", "xử phạt", "xử lý", "hành vi",
        "hành chính", "trường hợp", "áp dụng", "trách nhiệm", "nghĩa vụ",
        "nhà nước", "pháp luật", "bộ luật", "nghị định", "thông tư",
        "bao nhiêu", "thế nào",
    }
    if len(meaningful_tokens) >= 6:
        generic_bigrams = generic_bigrams | {"cá nhân", "tổ chức", "cơ quan"}

    subject_bigrams: List[str] = []
    tsquery_parts: List[str] = []
    title_tsquery_parts: List[str] = []

    for i in range(len(token_slots) - 1):
        w1, w2 = token_slots[i], token_slots[i + 1]
        if w1 is None or w2 is None:
            continue
        bg = f"{w1} {w2}"
        if bg not in generic_bigrams:
            subject_bigrams.append(bg)
            tsquery_parts.append(f"({w1} <-> {w2})")
            title_tsquery_parts.append(f"({w1}:A <-> {w2}:A)")

    specific_unigrams = [
        t
        for t in meaningful_tokens
        if len(t) >= 2 and t not in GENERIC_STOPWORDS_AND_LEGAL_BOILERPLATE
    ]

    if not tsquery_parts:
        for uni in specific_unigrams:
            tsquery_parts.append(uni)
            title_tsquery_parts.append(f"{uni}:A")

    core_query_str = " ".join(meaningful_tokens) if meaningful_tokens else query
    if tsquery_parts:
        unique_parts = list(dict.fromkeys(tsquery_parts))
        unique_title_parts = list(dict.fromkeys(title_tsquery_parts))
        broad_tsquery = " | ".join(unique_parts)
        title_broad_tsquery = " | ".join(unique_title_parts)
        if 2 <= len(meaningful_tokens) <= 5:
            strict_tsquery = " & ".join(unique_parts)
            title_strict_tsquery = " & ".join(unique_title_parts)
        elif len(meaningful_tokens) >= 6 and len(unique_parts) >= 2:
            # Với câu hỏi tình huống dài, ưu tiên bigram hành vi/nội dung đặc thù thay vì bigram chủ thể chung ("người lao", "hợp đồng")
            generic_ctx_bigrams = {"(người <-> lao)", "(lao <-> động)", "(người <-> sử)", "(sử <-> dụng)", "(hợp <-> đồng)", "(pháp <-> luật)"}
            distinctive = [p for p in unique_parts if p not in generic_ctx_bigrams]
            distinctive_title = [p for p, orig in zip(unique_title_parts, unique_parts) if orig not in generic_ctx_bigrams]
            chosen_parts = distinctive if len(distinctive) >= 2 else unique_parts
            chosen_title = distinctive_title if len(distinctive_title) >= 2 else unique_title_parts
            strict_tsquery = " & ".join(chosen_parts[:2])
            title_strict_tsquery = " & ".join(chosen_title[:2])
        else:
            strict_tsquery = broad_tsquery
            title_strict_tsquery = title_broad_tsquery
    elif meaningful_tokens:
        strict_tsquery = " & ".join(meaningful_tokens)
        broad_tsquery = strict_tsquery
        title_strict_tsquery = " & ".join(f"{t}:A" for t in meaningful_tokens)
        title_broad_tsquery = title_strict_tsquery
    else:
        strict_tsquery = broad_tsquery = "phap_luat"
        title_strict_tsquery = title_broad_tsquery = "phap_luat:A"

    if subject_bigrams:
        accented_match_terms: List[str] = list(dict.fromkeys(subject_bigrams))
    else:
        accented_match_terms = list(dict.fromkeys(specific_unigrams))
    if not accented_match_terms and meaningful_tokens:
        if len(meaningful_tokens) >= 2:
            accented_match_terms = [" ".join(meaningful_tokens)]
        else:
            accented_match_terms = list(dict.fromkeys(meaningful_tokens))

    return (
        core_query_str,
        strict_tsquery,
        broad_tsquery,
        title_strict_tsquery,
        title_broad_tsquery,
        accented_match_terms,
    )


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

_DOC_TYPE_WEIGHTS: Dict[str, float] = {
    "Hiến pháp": 2.0,
    "Bộ luật": 1.8,
    "Luật": 1.5,
    "Nghị định": 1.1,
}


def _doc_filter_sql(start_idx: int) -> str:
    """Sinh đoạn điều kiện WHERE chuẩn trên bảng legal_documents (alias d) dùng chung cho GIN, HNSW và Khung phạt."""
    p_dt = start_idx
    p_ib = start_idx + 1
    p_st = start_idx + 2
    p_ex = start_idx + 3
    p_sec = start_idx + 4
    p_lvl = start_idx + 5
    p_prv = start_idx + 6
    p_if = start_idx + 7
    p_it = start_idx + 8
    p_ef = start_idx + 9
    p_et = start_idx + 10
    p_xf = start_idx + 11
    p_xt = start_idx + 12
    return f"""
        NOT (d.doc_type = ANY(${p_ex}::text[]))
        AND (${p_dt}::text[] IS NULL OR d.doc_type = ANY(${p_dt}::text[]))
        AND (
            ${p_ib}::text[] IS NULL
            OR EXISTS (
                SELECT 1
                FROM unnest(string_to_array(COALESCE(d.issuing_body, ''), ',')) AS part
                CROSS JOIN unnest(${p_ib}::text[]) AS ib
                WHERE unaccent(LOWER(TRIM(part))) = unaccent(LOWER(ib))
                   OR (
                       POSITION(',' IN ib) > 0
                       AND unaccent(LOWER(COALESCE(d.issuing_body, ''))) LIKE '%' || unaccent(LOWER(ib)) || '%'
                   )
                   OR (
                       unaccent(LOWER(ib)) NOT IN ('chinh phu', 'quoc hoi', 'uy ban nhan dan', 'hoi dong nhan dan', 'chu tich nuoc')
                       AND unaccent(LOWER(TRIM(part))) LIKE '%' || unaccent(LOWER(ib)) || '%'
                   )
            )
        )
        AND (
            ${p_st}::text[] IS NULL
            OR d.status = ANY(${p_st}::text[])
            OR EXISTS (SELECT 1 FROM unnest(${p_st}::text[]) AS st WHERE d.status ILIKE '%' || st || '%')
        )
        AND (${p_sec}::text IS NULL OR COALESCE(d.field_sector, '') ILIKE '%' || ${p_sec} || '%')
        AND (
            ${p_lvl}::text IS NULL
            OR (
                ${p_lvl}::text = 'central'
                AND NOT (
                    COALESCE(d.issuing_body, '') ILIKE '%ủy ban nhân dân%'
                    OR COALESCE(d.issuing_body, '') ILIKE '%hội đồng nhân dân%'
                    OR COALESCE(d.issuing_body, '') ILIKE '%ubnd%'
                    OR COALESCE(d.issuing_body, '') ILIKE '%hđnd%'
                )
            )
            OR (
                ${p_lvl}::text = 'local'
                AND (
                    COALESCE(d.issuing_body, '') ILIKE '%ủy ban nhân dân%'
                    OR COALESCE(d.issuing_body, '') ILIKE '%hội đồng nhân dân%'
                    OR COALESCE(d.issuing_body, '') ILIKE '%ubnd%'
                    OR COALESCE(d.issuing_body, '') ILIKE '%hđnd%'
                    OR COALESCE(d.issuing_body, '') ILIKE '%tỉnh%'
                    OR COALESCE(d.issuing_body, '') ILIKE '%thành phố%'
                )
            )
        )
        AND (${p_prv}::text IS NULL OR COALESCE(d.issuing_body, '') ILIKE '%' || ${p_prv} || '%')
        AND (${p_if}::date IS NULL OR d.issued_date >= ${p_if}::date)
        AND (${p_it}::date IS NULL OR d.issued_date <= ${p_it}::date)
        AND (${p_ef}::date IS NULL OR d.effective_date >= ${p_ef}::date)
        AND (${p_et}::date IS NULL OR d.effective_date <= ${p_et}::date)
        AND (${p_xf}::date IS NULL OR (d.expiration_date IS NOT NULL AND d.expiration_date >= ${p_xf}::date))
        AND (${p_xt}::date IS NULL OR (d.expiration_date IS NOT NULL AND d.expiration_date <= ${p_xt}::date))
    """


def _score_gin_candidates_py(
    raw_rows: List[Any],
    cleaned_query: str,
    core_query_str: str,
    accented_match_terms: List[str],
    query_has_diacritics: bool,
    normalized_match_mode: str,
    normalized_sort_by: str,
    limit: int,
) -> List[Dict[str, Any]]:
    """
    Chấm điểm khớp cụm từ có dấu & độ ưu tiên tiêu đề trong Python (< 5ms cho ~250 ứng viên),
    thay thế hoàn toàn 17 SubPlan `regexp_replace` + `unnest` vốn gây nghẽn CPU trong PostgreSQL.
    """
    cleaned_lower = cleaned_query.lower()
    core_lower = core_query_str.lower()
    cleaned_pad = f" {cleaned_lower} "
    core_pad = f" {core_lower} "
    term_pads = [f" {t.lower()} " for t in accented_match_terms if t]

    unaccent_core_str = _unaccent_text(core_query_str)
    unaccent_core_words = {w for w in _TOKEN_SPLIT_RE.sub(" ", unaccent_core_str).split() if w}
    unaccent_cleaned_words = {w for w in _TOKEN_SPLIT_RE.sub(" ", _unaccent_text(cleaned_query)).split() if w}

    scored_rows: List[Dict[str, Any]] = []
    for rec in raw_rows:
        row = dict(rec)
        doc_title = str(row.get("doc_title") or "")
        art_title = str(row.get("article_title") or "")
        content_raw = str(row.get("content_raw") or "")
        doc_num_lower = str(row.get("doc_number") or "").lower()

        doc_title_norm = _norm_for_phrase(doc_title)
        art_title_norm = _norm_for_phrase(art_title)
        content_norm = _norm_for_phrase(content_raw)

        doc_title_hits = sum(1 for tp in term_pads if tp in doc_title_norm)
        art_title_hits = sum(1 for tp in term_pads if tp in art_title_norm)
        content_hits = sum(1 for tp in term_pads if tp in content_norm)

        has_exact_doc_number = cleaned_lower in doc_num_lower
        has_exact_accented_doc_title = (cleaned_pad in doc_title_norm) or (core_pad in doc_title_norm)
        has_exact_accented_title = (cleaned_pad in art_title_norm) or (core_pad in art_title_norm)
        has_exact_accented_content = (cleaned_pad in content_norm) or (core_pad in content_norm)

        if normalized_match_mode == "exact_phrase":
            if not (has_exact_doc_number or has_exact_accented_title or has_exact_accented_doc_title or has_exact_accented_content):
                continue
        elif query_has_diacritics:
            if (doc_title_hits + art_title_hits + content_hits) == 0 and not has_exact_doc_number:
                continue

        art_unaccent_str = _unaccent_text(art_title)
        art_words = {w for w in _TOKEN_SPLIT_RE.sub(" ", art_unaccent_str).split() if w}
        art_has_all_core = bool(unaccent_core_words) and unaccent_core_words.issubset(art_words)
        cleaned_has_all_art = bool(art_words) and art_words.issubset(unaccent_cleaned_words)

        is_title_match = (
            has_exact_accented_title
            or has_exact_accented_doc_title
            or has_exact_doc_number
            or (art_title_hits > 0 and (art_has_all_core or cleaned_has_all_art))
            or ((not query_has_diacritics) and (unaccent_core_str in f"{_unaccent_text(doc_title)} {art_unaccent_str}"))
        )
        is_primary_definition_title = (
            has_exact_accented_title
            or has_exact_doc_number
            or (art_title_hits >= 1 and cleaned_has_all_art)
        )

        ts_rank_val = float(row.pop("ts_rank", 0.0) or 0.0)
        doc_weight = _DOC_TYPE_WEIGHTS.get(str(row.get("doc_type") or ""), 0.3)

        fts_score = (
            (20.0 if has_exact_doc_number else 0.0)
            + (14.0 if has_exact_accented_title else 0.0)
            + (10.0 if has_exact_accented_doc_title else 0.0)
            + (doc_title_hits * 3.0)
            + (art_title_hits * 4.5)
            + (7.0 if has_exact_accented_content else 0.0)
            + (content_hits * 2.0)
            + doc_weight
            + (ts_rank_val * 1.5)
        )
        if fts_score <= 0:
            continue

        is_exact_match = (
            has_exact_doc_number
            or has_exact_accented_title
            or has_exact_accented_doc_title
            or has_exact_accented_content
            or (normalized_match_mode != "exact_phrase" and (doc_title_hits + art_title_hits + content_hits) >= 1)
            or (not query_has_diacritics)
        )
        rrf_score = (
            (0.1400 if is_primary_definition_title else 0.0)
            + (0.0900 if is_title_match else 0.0)
            + (0.0550 if is_exact_match else 0.0)
            + (min(fts_score, 30.0) * 0.0025)
        )

        row["vector_similarity"] = 0.0
        row["fts_score"] = fts_score
        row["rrf_score"] = rrf_score
        row["match_type"] = "keyword"
        row["is_primary_definition_title"] = is_primary_definition_title
        row["is_title_match"] = is_title_match
        row["is_exact_match"] = is_exact_match
        scored_rows.append(row)

    if normalized_sort_by == "issued_desc":
        scored_rows.sort(
            key=lambda x: (
                x.get("issued_date") is None,
                -(x["issued_date"].toordinal()) if x.get("issued_date") else 0,
                -float(x["fts_score"]),
            )
        )
    elif normalized_sort_by == "issued_asc":
        scored_rows.sort(
            key=lambda x: (
                x.get("issued_date") is None,
                x["issued_date"].toordinal() if x.get("issued_date") else 0,
                -float(x["fts_score"]),
            )
        )
    elif normalized_sort_by == "effective_desc":
        scored_rows.sort(
            key=lambda x: (
                x.get("effective_date") is None,
                -(x["effective_date"].toordinal()) if x.get("effective_date") else 0,
                -float(x["fts_score"]),
            )
        )
    else:
        scored_rows.sort(
            key=lambda x: (
                bool(x["is_primary_definition_title"]),
                bool(x["is_title_match"]),
                bool(x["is_exact_match"]),
                float(x["fts_score"]),
                -int(x.get("article_number") or 0),
                -int(x.get("clause_number") or 0),
            ),
            reverse=True,
        )

    return scored_rows[: (limit * 2)]


# Bảng nhận diện Đề tài / Lĩnh vực pháp luật theo từ khóa truy vấn của người dùng
LEGAL_TOPIC_RULES: List[Dict[str, Any]] = [
    {
        "topic_name": "Lao động - Tiền lương",
        "trigger_phrases": [
            "sa thải", "kỷ luật lao động", "hợp đồng lao động", "thử việc",
            "nợ lương", "tiền lương", "lương tối thiểu", "nghỉ việc",
            "đơn phương chấm dứt", "người lao động", "người sử dụng lao động",
            "làm thêm giờ", "nghỉ phép", "thai sản", "trợ cấp thôi việc",
            "bảo hiểm thất nghiệp", "đình công", "nội quy lao động",
        ],
        "preferred_sectors": ["Lao động - Tiền lương", "Bảo hiểm"],
        "preferred_title_keywords": ["lao động", "tiền lương", "viên chức", "công chức", "cán bộ", "bảo hiểm xã hội", "việc làm"],
        "exclude_noise_keywords": ["nước thải", "khí thải", "chất thải", "rác thải", "xả thải", "môi trường"],
    },
    {
        "topic_name": "Hình sự - An ninh trật tự",
        "trigger_phrases": [
            "hiếp dâm", "cưỡng dâm", "dâm ô", "giao cấu", "giết người",
            "cố ý gây thương tích", "trộm cắp", "cướp giật", "cướp tài sản",
            "lừa đảo", "chiếm đoạt tài sản", "lạm dụng tín nhiệm", "ma túy",
            "đánh bạc", "tổ chức đánh bạc", "tham nhũng", "nhận hối lộ",
            "đưa hối lộ", "rửa tiền", "buôn lậu", "hàng giả", "tội phạm",
            "khởi tố", "tù chung thân", "tử hình", "án treo",
        ],
        "preferred_sectors": ["Hình sự - An ninh trật tự"],
        "preferred_title_keywords": ["hình sự", "tố tụng hình sự", "ma túy", "an ninh", "phòng, chống", "thi hành án hình sự"],
        "exclude_noise_keywords": [],
    },
    {
        "topic_name": "Giao thông - Vận tải",
        "trigger_phrases": [
            "nồng độ cồn", "vượt đèn đỏ", "giấy phép lái xe", "bằng lái",
            "quá tốc độ", "đi ngược chiều", "lấn làn", "đội mũ bảo hiểm",
            "đăng kiểm", "xe ô tô", "xe mô tô", "xe gắn máy", "tai nạn giao thông",
            "trừ điểm giấy phép lái xe", "giao thông đường bộ",
        ],
        "preferred_sectors": ["Giao thông - Vận tải"],
        "preferred_title_keywords": ["giao thông", "đường bộ", "đường sắt", "hàng không", "hàng hải", "phương tiện"],
        "exclude_noise_keywords": [],
    },
    {
        "topic_name": "Hôn nhân - Gia đình",
        "trigger_phrases": [
            "hôn nhân", "ly hôn", "kết hôn", "ngoại tình", "một vợ một chồng",
            "chia tài sản", "tài sản chung", "tài sản riêng", "quyền nuôi con",
            "cấp dưỡng", "mang thai hộ", "nhận con nuôi", "bạo lực gia đình",
            "quan hệ vợ chồng",
        ],
        "preferred_sectors": ["Hôn nhân - Gia đình", "Dân sự - Tổng hợp"],
        "preferred_title_keywords": ["hôn nhân", "gia đình", "dân sự", "trẻ em", "con nuôi", "hộ tịch"],
        "exclude_noise_keywords": [],
    },
    {
        "topic_name": "Đất đai - Nhà ở",
        "trigger_phrases": [
            "đất đai", "nhà ở xã hội", "giấy chứng nhận quyền sử dụng đất",
            "sổ đỏ", "sổ hồng", "thu hồi đất", "bồi thường giải phóng mặt bằng",
            "chuyển mục đích sử dụng đất", "thừa kế đất", "tranh chấp đất đai",
            "nhà chung cư", "kinh doanh bất động sản", "quy hoạch sử dụng đất",
        ],
        "preferred_sectors": ["Đất đai - Nhà ở", "Xây dựng - Đô thị"],
        "preferred_title_keywords": ["đất đai", "nhà ở", "bất động sản", "xây dựng", "quy hoạch"],
        "exclude_noise_keywords": [],
    },
    {
        "topic_name": "Thuế - Tài chính",
        "trigger_phrases": [
            "thuế thu nhập cá nhân", "thuế thu nhập doanh nghiệp", "thuế giá trị gia tăng",
            "hoàn thuế", "khấu trừ thuế", "trốn thuế", "hóa đơn điện tử",
            "quyết toán thuế", "giảm trừ gia cảnh", "thuế xuất khẩu", "thuế nhập khẩu",
        ],
        "preferred_sectors": ["Thuế - Tài chính", "Tài chính - Ngân hàng"],
        "preferred_title_keywords": ["thuế", "hóa đơn", "tài chính", "ngân sách", "kế toán", "hải quan"],
        "exclude_noise_keywords": [],
    },
]


def detect_query_legal_topic(query_lower: str) -> Optional[Dict[str, Any]]:
    """Nhận diện đúng đề tài/lĩnh vực pháp lý từ câu truy vấn của người dùng để lọc bỏ văn bản lạc đề."""
    padded_q = " " + re.sub(r"[^\w]+", " ", query_lower, flags=re.UNICODE) + " "
    for rule in LEGAL_TOPIC_RULES:
        for phrase in rule["trigger_phrases"]:
            if f" {phrase} " in padded_q:
                return rule
    return None


def _detect_query_subject_Differentiators(query_lower: str) -> Tuple[Set[str], Set[str]]:
    """
    Nhận diện chủ thể pháp lý đặc thù trong câu truy vấn để phục vụ tính dẫn truyền (Propagation):
    Ví dụ: Phân biệt rõ 'người sử dụng lao động' vs 'người lao động', hoặc 'xe ô tô' vs 'xe mô tô, xe gắn máy'.
    Trả về: (must_have_phrases, must_avoid_if_absent_phrases)
    """
    must_have: Set[str] = set()
    must_avoid_exclusive: Set[str] = set()

    if "người sử dụng lao động" in query_lower or "công ty" in query_lower or "doanh nghiệp" in query_lower:
        must_have.add("người sử dụng lao động")
    elif "người lao động" in query_lower:
        must_have.add("người lao động")
        # Nếu câu hỏi chỉ nói "người lao động" mà KHÔNG nói "người sử dụng lao động"
        must_avoid_exclusive.add("của người sử dụng lao động")

    if "ô tô" in query_lower:
        must_have.add("ô tô")
    elif "xe máy" in query_lower or "mô tô" in query_lower:
        must_have.add("mô tô")

    return must_have, must_avoid_exclusive


async def apply_cross_reference_propagation(
    conn: asyncpg.Connection,
    rows: List[Dict[str, Any]],
    cleaned_query: str,
) -> List[Dict[str, Any]]:
    """
    Cơ chế Dẫn truyền Pháp lý (Cross-Reference Graph Propagation):
    1. Quét các điều khoản đứng đầu (như Điều 39 'Đơn phương chấm dứt hợp đồng lao động trái pháp luật')
       để tìm các thẻ dẫn chiếu `<span class="legal-ref" data-doc="..." data-article="...">`.
    2. Truy xuất các Điều được dẫn chiếu (ví dụ: Điều 35, Điều 36, Điều 37) và kiểm tra xem Điều nào khớp với
       chủ thể trong câu hỏi của người dùng (ví dụ: 'người sử dụng lao động' -> khớp Điều 36 & Điều 37).
    3. Tô sáng màu vàng (`legal-ref-propagated`) trực tiếp vào thẻ `<span class="legal-ref">` của Điều được dẫn truyền
       ngay trong nội dung HTML của Điều gốc (giống hệt hiệu ứng tô vàng số `36` trong Điều 39).
    4. Đưa các Điều được dẫn truyền đó lên nằm ngay phía sau Điều định nghĩa gốc để tạo chuỗi lập luận pháp lý hoàn chỉnh.
    """
    if not rows:
        return rows

    query_lower = cleaned_query.lower()
    must_have_phrases, must_avoid_exclusive = _detect_query_subject_Differentiators(query_lower)

    # Thu thập toàn bộ các cặp (doc_number, article_number) được dẫn chiếu trong Top 5 kết quả đầu
    referenced_keys: Set[Tuple[str, int]] = set()
    for r in rows[:5]:
        for match in LEGAL_REF_SPAN_RE.finditer(r["content_html"]):
            ref_doc = match.group(2).strip()
            ref_art = int(match.group(3))
            if ref_art != int(r["article_number"]) or ref_doc.lower() != str(r["doc_number"]).lower():
                referenced_keys.add((ref_doc, ref_art))

    if not referenced_keys:
        return rows

    # Truy vấn thông tin tiêu đề và nội dung của các Điều được dẫn chiếu từ DB
    ref_docs_list = [k[0] for k in referenced_keys]
    ref_arts_list = [k[1] for k in referenced_keys]

    ref_db_rows = await conn.fetch(
        """
        SELECT
            c.id AS clause_id,
            c.document_id,
            d.doc_number,
            d.title AS doc_title,
            d.doc_type,
            d.field_sector,
            d.issuing_body,
            d.signer_name,
            d.signer_title,
            d.status,
            d.issued_date,
            d.effective_date,
            d.expiration_date,
            d.gazette_number,
            d.source_url,
            d.summary AS doc_summary,
            d.replaced_documents,
            d.related_documents,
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
        WHERE d.doc_number = ANY($1::text[])
          AND c.article_number = ANY($2::int[])
          AND NOT (d.doc_type = ANY($3::text[]))
        ORDER BY c.article_number ASC, c.clause_number ASC;
        """,
        ref_docs_list,
        ref_arts_list,
        EXCLUDED_DOC_TYPES,
    )

    # Nhóm theo (doc_number.lower(), article_number)
    ref_articles_map: Dict[Tuple[str, int], List[Dict[str, Any]]] = {}
    for db_r in ref_db_rows:
        key = (str(db_r["doc_number"]).lower(), int(db_r["article_number"]))
        if key not in ref_articles_map:
            ref_articles_map[key] = []
        ref_articles_map[key].append(dict(db_r))

    # Kiểm tra từng Điều được dẫn chiếu xem có khớp với chủ thể câu hỏi không
    propagated_targets_to_inject: List[Dict[str, Any]] = []

    for r in rows[:5]:
        html_str = str(r["content_html"])
        matches = list(LEGAL_REF_SPAN_RE.finditer(html_str))
        if not matches:
            continue

        highlighted_articles_in_this_clause: Set[Tuple[str, int]] = set()

        for match in matches:
            ref_doc = match.group(2).strip()
            ref_art = int(match.group(3))
            key = (ref_doc.lower(), ref_art)
            target_clauses = ref_articles_map.get(key, [])
            if not target_clauses:
                continue

            target_title_lower = str(target_clauses[0]["article_title"]).lower()
            target_full_lower = (
                target_title_lower
                + " "
                + " ".join(str(tc["content_raw"]).lower() for tc in target_clauses)
            )

            # Kiểm tra điều kiện dẫn truyền theo chủ thể:
            is_propagated_match = False
            if must_have_phrases:
                # Nếu câu hỏi chỉ định rõ chủ thể (VD: "người sử dụng lao động"),
                # chỉ tô vàng những Điều được dẫn chiếu có quy định cho chủ thể đó (VD: Điều 36, Điều 37; không tô Điều 35 của NLĐ)
                if all(p in target_title_lower or p in target_full_lower for p in must_have_phrases):
                    if not any(excl in target_title_lower for excl in must_avoid_exclusive):
                        is_propagated_match = True
            else:
                # Nếu câu hỏi không phân biệt chủ thể hẹp, dẫn truyền toàn bộ các Điều được tham chiếu trực tiếp
                is_propagated_match = True

            if is_propagated_match:
                highlighted_articles_in_this_clause.add(key)
                for tc in target_clauses[:2]:
                    propagated_targets_to_inject.append(tc)

        # Nếu có Điều được dẫn truyền khớp chủ thể, tô sáng màu vàng (.legal-ref-propagated) vào thẻ <span> đó
        if highlighted_articles_in_this_clause:
            def _highlight_replacer(m: re.Match[str]) -> str:
                open_tag, r_doc, r_art, r_clause, inner_text, close_tag = (
                    m.group(1),
                    m.group(2),
                    m.group(3),
                    m.group(4),
                    m.group(5),
                    m.group(6),
                )
                if (r_doc.strip().lower(), int(r_art)) in highlighted_articles_in_this_clause:
                    new_open = open_tag.replace(
                        'class="legal-ref"',
                        'class="legal-ref legal-ref-propagated" title="Điều khoản dẫn truyền trực tiếp khớp với chủ thể tình huống của bạn"',
                    )
                    return f"{new_open}{inner_text}{close_tag}"
                return m.group(0)

            r["content_html"] = LEGAL_REF_SPAN_RE.sub(_highlight_replacer, html_str)

    # Sắp xếp lại danh sách kết quả: Giữ các Điều định nghĩa gốc ở trên cùng và đảm bảo các Điều được dẫn truyền nằm ngay kế tiếp
    existing_by_id: Dict[int, Dict[str, Any]] = {int(r["clause_id"]): r for r in rows}
    for prop_clause in propagated_targets_to_inject:
        cid = int(prop_clause["clause_id"])
        if cid in existing_by_id:
            # Cộng điểm dẫn truyền để Điều được dẫn chiếu xếp ngay dưới Điều gốc
            existing_by_id[cid]["rrf_score"] = max(
                float(existing_by_id[cid]["rrf_score"]),
                0.0850,
            )
            existing_by_id[cid]["match_type"] = "hybrid"
        else:
            prop_clause["vector_similarity"] = 0.72
            prop_clause["fts_score"] = 2.5
            prop_clause["rrf_score"] = 0.0850
            prop_clause["match_type"] = "hybrid"
            prop_clause["is_title_match"] = True
            prop_clause["doc_hierarchy_weight"] = 90
            prop_clause["is_exact_match"] = True
            rows.append(prop_clause)
            existing_by_id[cid] = prop_clause

    return rows


@router.get("/search", response_model=SearchResponse)
async def hybrid_search(
    q: str = Query(
        ...,
        min_length=1,
        description="Câu hỏi tình huống đời thường hoặc từ khóa pháp lý cần tra cứu",
    ),
    doc_type: Optional[str] = Query(
        None,
        description="Lọc theo loại văn bản (hỗ trợ chọn nhiều loại cách nhau dấu phẩy)",
    ),
    issuing_body: Optional[str] = Query(
        None,
        description="Lọc theo cơ quan ban hành (hỗ trợ chọn nhiều cơ quan cách nhau dấu phẩy)",
    ),
    status: Optional[str] = Query(
        None,
        description="Lọc theo tình trạng hiệu lực (ví dụ: 'Còn hiệu lực', 'Hết hiệu lực')",
    ),
    field_sector: Optional[str] = Query(
        None,
        description="Lọc theo lĩnh vực pháp luật",
    ),
    db_level: Optional[str] = Query(
        None,
        description="Lọc theo cấp ban hành: 'all' | 'central' | 'local'",
    ),
    province: Optional[str] = Query(
        None,
        description="Lọc theo tỉnh/thành phố ban hành",
    ),
    issued_from: Optional[date] = Query(None, description="Ngày ban hành từ (YYYY-MM-DD)"),
    issued_to: Optional[date] = Query(None, description="Ngày ban hành đến (YYYY-MM-DD)"),
    effective_from: Optional[date] = Query(None, description="Ngày hiệu lực từ (YYYY-MM-DD)"),
    effective_to: Optional[date] = Query(None, description="Ngày hiệu lực đến (YYYY-MM-DD)"),
    expired_from: Optional[date] = Query(None, description="Ngày hết hiệu lực từ (YYYY-MM-DD)"),
    expired_to: Optional[date] = Query(None, description="Ngày hết hiệu lực đến (YYYY-MM-DD)"),
    search_in: str = Query(
        "all",
        description="Phạm vi tìm kiếm: 'all' (Tất cả) | 'content' (Nội dung toàn văn) | 'title' (Tiêu đề) | 'doc_number' (Số ký hiệu)",
    ),
    match_mode: str = Query(
        "contains_words",
        description="Chế độ khớp: 'contains_words' (Có chứa các từ trên) | 'exact_phrase' (Chính xác cụm từ trên) | 'ai_hybrid' (Tình huống & Ngữ nghĩa AI)",
    ),
    sort_by: str = Query(
        "relevance",
        description="Sắp xếp theo: 'relevance' (Từ khóa tìm kiếm) | 'issued_desc' (Ngày ban hành mới nhất) | 'issued_asc' (Ngày ban hành cũ nhất) | 'effective_desc' (Ngày hiệu lực mới nhất)",
    ),
    limit: int = Query(50, ge=1, le=200, description="Số lượng kết quả tối đa"),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> SearchResponse:
    """
    Thực hiện Hybrid Search chuẩn Cổng CSDL Quốc gia về Pháp luật (vbpl.vn) kết hợp AI BAAI/bge-m3:
    - Hỗ trợ chọn phạm vi Tìm kiếm trong: Tất cả (`all`), Nội dung toàn văn (`content`), Tiêu đề (`title`), Số ký hiệu (`doc_number`).
    - Hỗ trợ chế độ khớp: Có chứa các từ trên (`contains_words`), Chính xác cụm từ trên (`exact_phrase`), Tình huống AI (`ai_hybrid`).
    - Hỗ trợ bộ lọc đa lựa chọn (Checkbox): Hình thức văn bản, Cơ quan ban hành, Tình trạng hiệu lực.
    - Cơ chế Dẫn truyền Pháp lý (Cross-Reference Propagation).
    """
    cleaned_query = normalize_vietnamese_query(q)
    if not cleaned_query:
        raise HTTPException(status_code=400, detail="Từ khóa tìm kiếm không được để trống.")

    doc_types_list: Optional[List[str]] = None
    if doc_type and doc_type.strip() and doc_type.strip().upper() != "ALL":
        parsed_types = [t.strip() for t in doc_type.split(",") if t.strip() and t.strip().upper() != "ALL"]
        if parsed_types:
            doc_types_list = parsed_types

    issuing_bodies_list: Optional[List[str]] = None
    if issuing_body and issuing_body.strip() and issuing_body.strip().upper() != "ALL":
        raw_bodies = [b.strip() for b in issuing_body.split(",") if b.strip() and b.strip().upper() != "ALL"]
        cleaned_bodies: List[str] = []
        for b in raw_bodies:
            nb = normalize_vietnamese_query(b)
            for role_prefix in (
                "Bộ trưởng, Chủ nhiệm ",
                "Chánh án ",
                "Viện trưởng ",
                "Thống đốc ",
                "Bộ trưởng ",
                "Thủ trưởng ",
            ):
                if nb.startswith(role_prefix):
                    nb = nb[len(role_prefix) :].strip()
                    break
            if nb:
                if nb not in cleaned_bodies:
                    cleaned_bodies.append(nb)
                # Mở rộng các biến thể tên gọi thực tế trong DB
                nb_lower = nb.lower()
                aliases: List[str] = []
                if nb_lower in (
                    "hội đồng thẩm phán tòa án nhân dân tối cao",
                    "hội đồng thẩm phán tand tối cao",
                ):
                    aliases.extend([
                        "Hội đồng Thẩm phán Tòa án nhân dân tối cao",
                        "Hội đồng thẩm phán TAND tối cao",
                    ])
                elif nb_lower in ("tòa án nhân dân tối cao", "tand tối cao"):
                    aliases.extend(["Tòa án nhân dân tối cao", "TAND tối cao"])
                elif nb_lower in ("viện kiểm sát nhân dân tối cao", "vksnd tối cao"):
                    aliases.extend(["Viện kiểm sát nhân dân tối cao", "VKSND tối cao"])
                elif nb_lower in ("kiểm toán nhà nước", "tổng kiểm toán nhà nước"):
                    aliases.extend(["Kiểm toán nhà nước", "Tổng Kiểm toán nhà nước"])
                elif nb_lower in (
                    "đoàn chủ tịch ủy ban trung ương mặt trận tổ quốc việt nam",
                    "ủy ban trung ương mặt trận tổ quốc việt nam",
                    "đoàn chủ tịch ủy ban trung ương mttq việt nam",
                ):
                    aliases.extend([
                        "Đoàn Chủ tịch Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam",
                        "Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam",
                        "Đoàn Chủ tịch Ủy ban Trung ương MTTQ Việt Nam",
                    ])
                elif nb_lower.startswith("chủ tịch ubnd "):
                    rest = nb[len("chủ tịch ubnd ") :].strip()
                    aliases.extend([
                        "CT UBND " + rest,
                        "Chủ tịch Ủy ban nhân dân " + rest,
                    ])
                elif nb_lower.startswith("ct ubnd "):
                    rest = nb[len("ct ubnd ") :].strip()
                    aliases.extend([
                        "Chủ tịch UBND " + rest,
                        "Chủ tịch Ủy ban nhân dân " + rest,
                    ])
                elif nb_lower.startswith("hđnd "):
                    aliases.append("Hội đồng Nhân dân " + nb[5:].strip())
                elif nb_lower.startswith("ubnd "):
                    aliases.append("Ủy ban nhân dân " + nb[5:].strip())
                for alias in aliases:
                    if alias and alias not in cleaned_bodies:
                        cleaned_bodies.append(alias)
        if cleaned_bodies:
            issuing_bodies_list = cleaned_bodies

    status_list: Optional[List[str]] = None
    if status and status.strip() and status.strip().upper() != "ALL":
        parsed_statuses = [s.strip() for s in status.split(",") if s.strip() and s.strip().upper() != "ALL"]
        expanded_statuses: List[str] = []
        for st in parsed_statuses:
            if st not in expanded_statuses:
                expanded_statuses.append(st)
            st_lower = st.lower()
            if "sắp có hiệu lực" in st_lower or "chưa có hiệu lực" in st_lower:
                for alias_st in ("Chưa có hiệu lực", "Sắp có hiệu lực"):
                    if alias_st not in expanded_statuses:
                        expanded_statuses.append(alias_st)
        if expanded_statuses:
            status_list = expanded_statuses

    field_sector_val: Optional[str] = (
        field_sector.strip()
        if field_sector and field_sector.strip() and field_sector.strip().upper() != "ALL"
        else None
    )
    db_level_val: Optional[str] = (
        db_level.strip().lower()
        if db_level and db_level.strip().lower() in ("central", "local")
        else None
    )
    province_val: Optional[str] = (
        province.strip()
        if province and province.strip() and province.strip().upper() != "ALL"
        else None
    )

    (
        core_query_str,
        strict_tsquery,
        broad_tsquery,
        title_strict_tsquery,
        title_broad_tsquery,
        accented_match_terms,
    ) = build_subject_phrases_and_tsquery(cleaned_query)
    query_has_diacritics = _has_vietnamese_diacritics(cleaned_query)
    normalized_search_in = search_in.strip().lower() if search_in else "all"
    normalized_match_mode = match_mode.strip().lower() if match_mode else "contains_words"
    normalized_sort_by = sort_by.strip().lower() if sort_by else "relevance"

    # Kiểm tra bộ nhớ đệm kết quả tìm kiếm (trả lời < 2ms nếu trùng truy vấn & bộ lọc trong 45s)
    cache_key = (
        cleaned_query,
        tuple(doc_types_list or ()),
        tuple(issuing_bodies_list or ()),
        tuple(status_list or ()),
        field_sector_val,
        db_level_val,
        province_val,
        issued_from,
        issued_to,
        effective_from,
        effective_to,
        expired_from,
        expired_to,
        normalized_search_in,
        normalized_match_mode,
        normalized_sort_by,
        limit,
    )
    now_ts = time.monotonic()
    cached_entry = _SEARCH_CACHE.get(cache_key)
    if cached_entry is not None:
        cached_at, cached_resp = cached_entry
        if now_ts - cached_at <= _SEARCH_CACHE_TTL_SECONDS:
            _SEARCH_CACHE.move_to_end(cache_key)
            return cached_resp
        else:
            _SEARCH_CACHE.pop(cache_key, None)

    cleaned_words = [
        w.strip("_")
        for w in re.sub(r"[^\w\s]", " ", cleaned_query.lower(), flags=re.UNICODE).split()
        if len(w.strip("_")) >= 2
    ]
    if len(cleaned_words) == 1 and cleaned_words[0] not in accented_match_terms:
        accented_match_terms.append(cleaned_words[0])

    detected_topic = detect_query_legal_topic(cleaned_query.lower())
    candidate_pool_size = max(limit * 4, 100)

    has_doc_num_hint = (
        normalized_search_in == "doc_number"
        or ("/" in cleaned_query)
        or any(ch.isdigit() for ch in cleaned_query)
    )

    doc_filter_args: List[Any] = [
        doc_types_list,
        issuing_bodies_list,
        status_list,
        EXCLUDED_DOC_TYPES,
        field_sector_val,
        db_level_val,
        province_val,
        issued_from,
        issued_to,
        effective_from,
        effective_to,
        expired_from,
        expired_to,
    ]
    gin_doc_where = _doc_filter_sql(6)
    hnsw_doc_where = _doc_filter_sql(3)
    pen_doc_where = _doc_filter_sql(2)

    # PHA 1: TRUY VẤN SIÊU TỐC 100% BẰNG CHỈ MỤC GIN (KHÔNG CTE BẢNG RỘNG, KHÔNG regexp_replace TRONG SQL)
    gin_fts_sql = f"""
    WITH gin_title_a_hits AS (
        SELECT c.id AS clause_id
        FROM legal_clauses c
        JOIN legal_documents d ON d.id = c.document_id
        WHERE $4::text IN ('all', 'content', 'title')
          AND c.search_tsv @@ to_tsquery('simple', unaccent($3))
          AND {gin_doc_where}
        LIMIT 120
    ),
    gin_core_clause_hits AS (
        SELECT c.id AS clause_id
        FROM legal_clauses c
        JOIN legal_documents d ON d.id = c.document_id
        WHERE $4::text IN ('all', 'content')
          AND c.search_tsv @@ to_tsquery('simple', unaccent($2))
          AND d.doc_type IN ('Hiến pháp', 'Bộ luật', 'Luật', 'Nghị định', 'Nghị quyết', 'Nghị quyết liên tịch', 'Thông tư', 'Thông tư liên tịch')
          AND {gin_doc_where}
        LIMIT 300
    ),
    gin_general_clause_hits AS (
        SELECT c.id AS clause_id
        FROM legal_clauses c
        JOIN legal_documents d ON d.id = c.document_id
        WHERE $4::text IN ('all', 'content')
          AND c.search_tsv @@ to_tsquery('simple', unaccent($2))
          AND {gin_doc_where}
        LIMIT 180
    ),
    matched_docs AS (
        SELECT d.id
        FROM legal_documents d
        WHERE $4::text IN ('all', 'title', 'doc_number')
          AND {gin_doc_where}
          AND (
              CASE
                  WHEN $4::text = 'doc_number' THEN LOWER(d.doc_number) LIKE '%' || LOWER($1) || '%'
                  ELSE (
                      (d.title_tsv IS NOT NULL AND d.title_tsv @@ to_tsquery('simple', unaccent($2)))
                      OR ($5::boolean AND LOWER(d.doc_number) LIKE '%' || LOWER($1) || '%')
                  )
              END
          )
        ORDER BY d.effective_date DESC NULLS LAST
        LIMIT 30
    ),
    gin_doc_clause_hits AS (
        SELECT cl.id AS clause_id
        FROM matched_docs md
        CROSS JOIN LATERAL (
            SELECT c.id
            FROM legal_clauses c
            WHERE c.document_id = md.id
            ORDER BY c.article_number ASC, c.clause_number ASC
            LIMIT 3
        ) cl
    ),
    candidate_ids AS (
        SELECT clause_id FROM gin_title_a_hits
        UNION
        SELECT clause_id FROM gin_core_clause_hits
        UNION
        SELECT clause_id FROM gin_general_clause_hits
        UNION
        SELECT clause_id FROM gin_doc_clause_hits
    )
    SELECT
        c.id AS clause_id,
        c.document_id,
        d.doc_number,
        d.title AS doc_title,
        d.doc_type,
        d.field_sector,
        d.issuing_body,
        d.signer_name,
        d.signer_title,
        d.status,
        d.issued_date,
        d.effective_date,
        d.expiration_date,
        d.gazette_number,
        d.source_url,
        d.summary AS doc_summary,
        d.replaced_documents,
        d.related_documents,
        c.chapter_number,
        c.chapter_title,
        c.article_number,
        c.article_title,
        c.clause_number,
        c.content_raw,
        c.content_html,
        c.previous_version_text,
        COALESCE(ts_rank_cd(c.search_tsv, to_tsquery('simple', unaccent($2)))::float8, 0.0) AS ts_rank
    FROM candidate_ids ci
    JOIN legal_clauses c ON c.id = ci.clause_id
    JOIN legal_documents d ON d.id = c.document_id;
    """

    try:
        raw_rows = await conn.fetch(
            gin_fts_sql,
            cleaned_query,             # $1
            strict_tsquery,            # $2
            title_strict_tsquery,      # $3
            normalized_search_in,      # $4
            has_doc_num_hint,          # $5
            *doc_filter_args,          # $6..$18
        )
    except Exception as exc:
        logger.error("Lỗi truy vấn GIN FTS Search trên PostgreSQL: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=f"Lỗi truy vấn cơ sở dữ liệu khi tìm kiếm: {exc}",
        ) from exc

    mutable_rows = _score_gin_candidates_py(
        raw_rows=raw_rows,
        cleaned_query=cleaned_query,
        core_query_str=core_query_str,
        accented_match_terms=accented_match_terms,
        query_has_diacritics=query_has_diacritics,
        normalized_match_mode=normalized_match_mode,
        normalized_sort_by=normalized_sort_by,
        limit=limit,
    )

    # Nếu truy vấn dạng `&` quá chặt (< 5 kết quả) và có truy vấn mở rộng `broad_tsquery`, chạy fallback 1 lần
    if len(mutable_rows) < 5 and broad_tsquery != strict_tsquery:
        try:
            broad_rows = await conn.fetch(
                gin_fts_sql,
                cleaned_query,
                broad_tsquery,
                title_broad_tsquery,
                normalized_search_in,
                has_doc_num_hint,
                *doc_filter_args,
            )
            seen_ids = {int(r["clause_id"]) for r in raw_rows}
            merged_raw = list(raw_rows) + [br for br in broad_rows if int(br["clause_id"]) not in seen_ids]
            mutable_rows = _score_gin_candidates_py(
                raw_rows=merged_raw,
                cleaned_query=cleaned_query,
                core_query_str=core_query_str,
                accented_match_terms=accented_match_terms,
                query_has_diacritics=query_has_diacritics,
                normalized_match_mode=normalized_match_mode,
                normalized_sort_by=normalized_sort_by,
                limit=limit,
            )
        except Exception as broad_exc:
            logger.debug("Bỏ qua truy vấn mở rộng broad_tsquery: %s", broad_exc)

    phrase_or_tsquery = broad_tsquery if len(mutable_rows) < 5 else strict_tsquery

    # PHA 2 (Vector AI HNSW): Chỉ chạy khi ở chế độ 'Tìm theo tình huống' (ai_hybrid),
    # câu hỏi tình huống rất dài (>= 8 từ) thiếu kết quả FTS (< 12), hoặc khi từ khóa GIN tìm thấy quá ít (< 5 kết quả)
    should_run_semantic = (
        normalized_search_in in ("all", "content")
        and normalized_match_mode != "exact_phrase"
        and (
            normalized_match_mode == "ai_hybrid"
            or len(mutable_rows) < 5
            or (len(cleaned_words) >= 8 and len(mutable_rows) < 12)
        )
    )
    if should_run_semantic:
        try:
            embedder = get_embedder()
            query_vector = await asyncio.to_thread(embedder.encode_text, cleaned_query)
            vector_literal = vector_to_pg_literal(query_vector)
            hnsw_rows = await conn.fetch(
                f"""
                WITH hnsw_top AS (
                    SELECT
                        c.id AS clause_id,
                        (1.0 - (c.embedding <=> ($1::text)::vector(1024)))::float8 AS vector_similarity
                    FROM legal_clauses c
                    WHERE c.embedding IS NOT NULL
                    ORDER BY c.embedding <=> ($1::text)::vector(1024) ASC
                    LIMIT $2
                )
                SELECT
                    h.clause_id,
                    c.document_id,
                    d.doc_number,
                    d.title AS doc_title,
                    d.doc_type,
                    d.field_sector,
                    d.issuing_body,
                    d.signer_name,
                    d.signer_title,
                    d.status,
                    d.issued_date,
                    d.effective_date,
                    d.expiration_date,
                    d.gazette_number,
                    d.source_url,
                    d.summary AS doc_summary,
                    d.replaced_documents,
                    d.related_documents,
                    c.chapter_number,
                    c.chapter_title,
                    c.article_number,
                    c.article_title,
                    c.clause_number,
                    c.content_raw,
                    c.content_html,
                    c.previous_version_text,
                    h.vector_similarity
                FROM hnsw_top h
                JOIN legal_clauses c ON c.id = h.clause_id
                JOIN legal_documents d ON d.id = c.document_id
                WHERE {hnsw_doc_where};
                """,
                vector_literal,
                max(candidate_pool_size, 120),
                *doc_filter_args,
            )
            by_id: Dict[int, Dict[str, Any]] = {int(r["clause_id"]): r for r in mutable_rows}
            for vec_rank, vr in enumerate(hnsw_rows, start=1):
                cid = int(vr["clause_id"])
                vec_sim = float(vr["vector_similarity"])
                if cid in by_id:
                    by_id[cid]["vector_similarity"] = vec_sim
                    by_id[cid]["match_type"] = "hybrid"
                    by_id[cid]["rrf_score"] = float(by_id[cid]["rrf_score"]) + (vec_sim * 0.065) + (1.15 / (RRF_K + vec_rank))
                else:
                    vd = dict(vr)
                    vd["fts_score"] = 0.0
                    vd["rrf_score"] = (vec_sim * 0.065) + (1.15 / (RRF_K + vec_rank))
                    vd["match_type"] = "semantic"
                    vd["is_primary_definition_title"] = False
                    vd["is_title_match"] = False
                    vd["is_exact_match"] = False
                    mutable_rows.append(vd)
                    by_id[cid] = vd
        except Exception as exc:
            logger.warning("Bỏ qua HNSW vector fallback: %s", exc)

    # Kích hoạt Cơ chế Dẫn truyền Pháp lý (Cross-Reference Propagation) khi tìm trong toàn văn hoặc tất cả
    if normalized_search_in in ("all", "content"):
        mutable_rows = await apply_cross_reference_propagation(
            conn, mutable_rows, cleaned_query
        )

    # Bộ lọc cắt ngưỡng nhiễu & Chọn lọc theo đúng Đề tài Pháp lý (Topic-Aware Anti-Noise Filter)
    has_exact_match = any(bool(r.get("is_exact_match")) for r in mutable_rows)
    has_keyword_match = any(float(r.get("fts_score", 0.0)) >= 0.4 for r in mutable_rows)
    max_vec_sim = max((float(r.get("vector_similarity", 0.0)) for r in mutable_rows), default=0.0)

    filtered_rows = []
    for r in mutable_rows:
        is_exact = bool(r.get("is_exact_match"))
        fts_val = float(r.get("fts_score", 0.0))
        vec_val = float(r.get("vector_similarity", 0.0))
        doc_title_lower = str(r.get("doc_title") or "").lower()
        art_title_lower = str(r.get("article_title") or "").lower()
        content_lower = str(r.get("content_raw") or "").lower()
        sector_str = str(r.get("field_sector") or "")
        combined_text = f"{doc_title_lower} {art_title_lower} {content_lower}"

        # Nếu đã nhận diện được đề tài pháp lý (VD: "sa thải" -> Lao động - Tiền lương),
        # loại bỏ các điều khoản chứa từ khóa nhiễu trái ngành (VD: "nước thải", "chất thải") nếu không chứa đúng cụm từ truy vấn
        if detected_topic:
            exclude_noise = detected_topic.get("exclude_noise_keywords", [])
            if exclude_noise and not is_exact:
                if any(noise_kw in combined_text for noise_kw in exclude_noise):
                    continue

            is_on_topic = (
                any(sec.lower() in sector_str.lower() for sec in detected_topic["preferred_sectors"])
                or any(kw in doc_title_lower or kw in art_title_lower for kw in detected_topic["preferred_title_keywords"])
            )
            if is_on_topic:
                r["rrf_score"] = float(r.get("rrf_score", 0.0)) + 0.0650
            elif has_exact_match and not is_exact:
                # Khi đã có văn bản khớp chính xác cụm từ khóa (VD: "sa thải"), loại bỏ hoàn toàn các văn bản chỉ khớp ngữ nghĩa mơ hồ khác ngành
                continue

        if normalized_match_mode == "exact_phrase":
            if fts_val > 0 and is_exact:
                filtered_rows.append(r)
        elif is_exact:
            filtered_rows.append(r)
        elif has_exact_match:
            # Khi đã có kết quả khớp từ khóa chính xác, chỉ giữ thêm kết quả có điểm FTS thực sự hoặc chế độ AI Hybrid có độ tương đồng rất cao cùng chủ đề
            if fts_val >= 1.5 or (normalized_match_mode == "ai_hybrid" and vec_val >= 0.62):
                filtered_rows.append(r)
        elif has_keyword_match:
            if fts_val >= 0.35 or (vec_val >= 0.58 and vec_val >= max_vec_sim - 0.05):
                filtered_rows.append(r)
        else:
            if vec_val >= 0.50 and vec_val >= max_vec_sim - 0.06:
                filtered_rows.append(r)

    if normalized_sort_by == "relevance":
        filtered_rows.sort(
            key=lambda x: (
                bool(x.get("is_primary_definition_title")),
                bool(x.get("is_title_match")),
                bool(x.get("is_exact_match")),
                float(x.get("rrf_score", 0.0)),
                float(x.get("vector_similarity", 0.0)),
            ),
            reverse=True,
        )

    # Tự động bắt cặp "Quy định Luật ↔ Khoảng tiền phạt tại Nghị định xử phạt VPHC" cùng lĩnh vực:
    # Khi kết quả đầu là Luật/Bộ luật quy định nguyên tắc hoặc hành vi cấm mà chưa hiển thị khoảng tiền phạt cụ thể,
    # truy xuất thêm các điều khoản chứa khung phạt ("Phạt tiền từ ... đồng đến ... đồng" / "phạt tù từ ...") khớp đúng cụm từ khóa & đúng đề tài.
    if (
        normalized_search_in in ("all", "content")
        and accented_match_terms
        and (doc_types_list is None or "Nghị định" in doc_types_list or "Bộ luật" in doc_types_list)
    ):
        top_penalty_hits = sum(
            1
            for r in filtered_rows[:5]
            if any(
                pk in str(r.get("content_raw") or "").lower()
                for pk in ("phạt tiền từ", "phạt tù từ", "bị phạt tù", "mức phạt tiền")
            )
        )
        if top_penalty_hits == 0:
            try:
                penalty_rows = await conn.fetch(
                    f"""
                    WITH gin_pen AS (
                        SELECT c.id AS clause_id
                        FROM legal_clauses c
                        WHERE c.search_tsv @@ to_tsquery('simple', unaccent($1))
                          AND c.search_tsv @@ to_tsquery('simple', '(phat <-> tien <-> tu) | (phat <-> tu <-> tu)')
                        LIMIT 60
                    )
                    SELECT
                        c.id AS clause_id,
                        c.document_id,
                        d.doc_number,
                        d.title AS doc_title,
                        d.doc_type,
                        d.field_sector,
                        d.issuing_body,
                        d.signer_name,
                        d.signer_title,
                        d.status,
                        d.issued_date,
                        d.effective_date,
                        d.expiration_date,
                        d.gazette_number,
                        d.source_url,
                        d.summary AS doc_summary,
                        d.replaced_documents,
                        d.related_documents,
                        c.chapter_number,
                        c.chapter_title,
                        c.article_number,
                        c.article_title,
                        c.clause_number,
                        c.content_raw,
                        c.content_html,
                        c.previous_version_text
                    FROM gin_pen gp
                    JOIN legal_clauses c ON c.id = gp.clause_id
                    JOIN legal_documents d ON d.id = c.document_id
                    WHERE {pen_doc_where}
                    ORDER BY
                        CASE WHEN d.status = 'Còn hiệu lực' THEN 0 ELSE 1 END ASC,
                        d.effective_date DESC NULLS LAST
                    LIMIT 25;
                    """,
                    phrase_or_tsquery,
                    *doc_filter_args,
                )
                existing_ids = {int(r["clause_id"]) for r in filtered_rows}
                pen_term_pads = [f" {t.lower()} " for t in accented_match_terms if t]
                injected_penalties: List[Dict[str, Any]] = []
                for pr in penalty_rows:
                    p_dict = dict(pr)
                    if int(p_dict["clause_id"]) in existing_ids:
                        continue
                    p_norm_text = _norm_for_phrase(
                        f"{p_dict.get('article_title') or ''} {p_dict.get('content_raw') or ''}"
                    )
                    if pen_term_pads and not any(tp in p_norm_text for tp in pen_term_pads):
                        continue
                    if detected_topic:
                        p_combined = (
                            f"{str(p_dict.get('doc_title') or '').lower()} "
                            f"{str(p_dict.get('article_title') or '').lower()} "
                            f"{str(p_dict.get('content_raw') or '').lower()}"
                        )
                        excl_list = detected_topic.get("exclude_noise_keywords", [])
                        if excl_list and any(nk in p_combined for nk in excl_list):
                            continue
                        p_sector = str(p_dict.get("field_sector") or "")
                        on_topic = (
                            any(sec.lower() in p_sector.lower() for sec in detected_topic["preferred_sectors"])
                            or any(
                                kw in str(p_dict.get("doc_title") or "").lower()
                                or kw in str(p_dict.get("article_title") or "").lower()
                                for kw in detected_topic["preferred_title_keywords"]
                            )
                        )
                        if not on_topic:
                            continue
                    p_dict["vector_similarity"] = 0.75
                    p_dict["fts_score"] = 6.5
                    p_dict["rrf_score"] = 0.0920
                    p_dict["match_type"] = "hybrid"
                    p_dict["is_exact_match"] = True
                    injected_penalties.append(p_dict)
                    if len(injected_penalties) >= 3:
                        break

                if injected_penalties:
                    insert_pos = min(2, len(filtered_rows))
                    filtered_rows = (
                        filtered_rows[:insert_pos]
                        + injected_penalties
                        + filtered_rows[insert_pos:]
                    )
            except Exception as pen_exc:
                logger.debug("Bỏ qua truy vấn bổ sung điều khoản mức phạt: %s", pen_exc)

    final_rows = (filtered_rows if filtered_rows else (mutable_rows[:5] if normalized_match_mode != "exact_phrase" else []))[:limit]

    results = [
        SearchResultItem(
            clause_id=row["clause_id"],
            document_id=row["document_id"],
            doc_number=row["doc_number"],
            doc_title=row["doc_title"],
            doc_type=row["doc_type"],
            field_sector=row.get("field_sector"),
            issuing_body=row.get("issuing_body"),
            signer_name=row.get("signer_name"),
            signer_title=row.get("signer_title"),
            status=row["status"],
            issued_date=row.get("issued_date"),
            effective_date=row["effective_date"],
            expiration_date=row.get("expiration_date"),
            gazette_number=row.get("gazette_number"),
            source_url=row.get("source_url"),
            doc_summary=row.get("doc_summary"),
            replaced_documents=list(row.get("replaced_documents") or []),
            related_documents=list(row.get("related_documents") or []),
            chapter_number=row.get("chapter_number"),
            chapter_title=row.get("chapter_title"),
            article_number=row["article_number"],
            article_title=row["article_title"],
            clause_number=row["clause_number"],
            content_raw=row["content_raw"],
            content_html=row["content_html"],
            previous_version_text=row.get("previous_version_text"),
            vector_similarity=round(float(row["vector_similarity"]), 4),
            fts_score=round(float(row["fts_score"]), 4),
            rrf_score=round(float(row["rrf_score"]), 6),
            match_type=row["match_type"],
        )
        for row in final_rows
    ]

    response_obj = SearchResponse(
        query=cleaned_query,
        doc_type_filter=doc_type,
        issuing_body_filter=issuing_body,
        total=len(results),
        results=results,
    )
    _SEARCH_CACHE[cache_key] = (time.monotonic(), response_obj)
    if len(_SEARCH_CACHE) > _SEARCH_CACHE_MAX_SIZE:
        _SEARCH_CACHE.popitem(last=False)
    return response_obj
