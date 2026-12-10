r"""
Hệ thống Tự động Thu thập & Đồng bộ Liên tục Văn bản Pháp luật (Automated Continuous Legal Ingestion Pipeline).
Không cần nhập liệu thủ công — Hỗ trợ 3 nguồn tự động:
1. `--source vbpl`: Tự động tìm kiếm và cào (crawl) toàn văn + thuộc tính văn bản từ Cơ sở dữ liệu Quốc gia về Pháp luật (vbpl.vn).
2. `--source hf`: Tự động kéo luồng dữ liệu văn bản pháp luật tiếng Việt từ HuggingFace Datasets Server API.
3. `--url <URL>`: Tự động bóc tách trực tiếp một trang văn bản pháp luật từ đường dẫn URL bất kỳ.
4. `--daemon --interval 1800`: Chạy ngầm liên tục (ví dụ mỗi 30 phút tự động quét và nạp văn bản mới vào PostgreSQL + pgvector).

Cách chạy:
    # 1. Tự động quét và nạp văn bản từ CSDL Quốc gia (vbpl.vn) theo danh sách chủ đề pháp lý:
    .\.venv\Scripts\python.exe -m scripts.auto_ingest --source vbpl --max-docs 10

    # 2. Tự động kéo dữ liệu văn bản luật từ HuggingFace Datasets API:
    .\.venv\Scripts\python.exe -m scripts.auto_ingest --source hf --max-docs 15

    # 3. Chạy chế độ tự động liên tục (Daemon) mỗi 30 phút:
    .\.venv\Scripts\python.exe -m scripts.auto_ingest --source vbpl --daemon --interval 1800
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import html
import json
import logging
import re
import ssl
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import asyncpg

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import DATABASE_URL
from app.document_ocr import (
    extract_text_from_attachment_bytes,
    fetch_attachment_bytes,
    try_extract_text_from_vbpl_attachments,
)
from app.embedder import get_embedder
from app.issuing_body_normalizer import normalize_doc_number, normalize_issuing_body
from app.parser import has_structured_legal_content, parse_legal_document_text
from scripts.seed_data import ensure_tvpl_schema_columns, insert_document_and_clauses

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
)
logger = logging.getLogger("smart_legal.auto_ingest")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


class _HTMLToTextExtractor(HTMLParser):
    """Bộ lọc thẻ HTML thuần Python chuyển mã HTML sang văn bản thô, giữ chuẩn cấu trúc bảng (<td>/<th> -> '| col1 | col2 |')."""

    BLOCK_TAGS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6"}
    CELL_TAGS = {"td", "th"}
    IGNORE_TAGS = {"script", "style", "noscript", "head", "nav", "footer", "header"}

    def __init__(self) -> None:
        super().__init__()
        self._chunks: List[str] = []
        self._ignore_depth = 0
        self._table_depth = 0
        self._in_tr = False
        self._cell_depth = 0
        self._current_row_cells: List[str] = []
        self._current_cell_buf: List[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in self.IGNORE_TAGS:
            self._ignore_depth += 1
            return
        if self._ignore_depth > 0:
            return
        if t == "table":
            self._table_depth += 1
            self._chunks.append("\n")
        elif t == "tr" and self._table_depth == 1:
            self._in_tr = True
            self._current_row_cells = []
        elif t in self.CELL_TAGS and self._table_depth == 1 and self._in_tr:
            self._cell_depth += 1
            if self._cell_depth == 1:
                self._current_cell_buf = []
        elif t in self.BLOCK_TAGS:
            if self._cell_depth > 0:
                self._current_cell_buf.append(" ")
            else:
                self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.IGNORE_TAGS and self._ignore_depth > 0:
            self._ignore_depth -= 1
            return
        if self._ignore_depth > 0:
            return
        if t in self.CELL_TAGS and self._table_depth == 1 and self._in_tr:
            if self._cell_depth == 1:
                cell_txt = re.sub(r"\s+", " ", html.unescape("".join(self._current_cell_buf))).strip()
                self._current_row_cells.append(cell_txt)
                self._current_cell_buf = []
            if self._cell_depth > 0:
                self._cell_depth -= 1
        elif t == "tr" and self._table_depth == 1:
            self._in_tr = False
            cells = [c for c in self._current_row_cells if c]
            if len(cells) >= 2:
                joined_upper = " ".join(cells).upper()
                # Bỏ qua bảng tiêu ngữ hoặc bảng chữ ký 2 cột quen thuộc
                is_header_sig_table = (
                    "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM" in joined_upper
                    or "ĐỘC LẬP - TỰ DO - HẠNH PHÚC" in joined_upper
                    or "ĐÃ KÝ" in joined_upper
                )
                if is_header_sig_table:
                    self._chunks.append("\n" + " ".join(cells) + "\n")
                else:
                    self._chunks.append("\n| " + " | ".join(cells) + " |\n")
            elif len(cells) == 1:
                self._chunks.append("\n" + cells[0] + "\n")
            self._current_row_cells = []
        elif t == "table":
            if self._table_depth > 0:
                self._table_depth -= 1
            self._chunks.append("\n")
        elif t in self.BLOCK_TAGS:
            if self._cell_depth > 0:
                self._current_cell_buf.append(" ")
            else:
                self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._ignore_depth == 0:
            if self._cell_depth > 0 and self._in_tr and self._table_depth == 1:
                self._current_cell_buf.append(data)
            else:
                self._chunks.append(data)

    def get_clean_text(self) -> str:
        raw = html.unescape("".join(self._chunks))
        cleaned_lines: List[str] = []
        for ln in raw.splitlines():
            line = re.sub(r"[ \t]+", " ", ln).strip()
            if line:
                cleaned_lines.append(line)
        return "\n".join(cleaned_lines)


def html_to_clean_text(html_content: str) -> str:
    extractor = _HTMLToTextExtractor()
    extractor.feed(html_content)
    return extractor.get_clean_text()


def fetch_url_content(url: str, timeout: int = 20) -> str:
    """
    Tải nội dung HTML hoặc JSON từ một URL:
    - Tương thích OpenSSL 3.x trên Python 3.12-3.14 với máy chủ IIS cũ của vbpl.vn (SECLEVEL=1 + OP_LEGACY_SERVER_CONNECT).
    - Tự động giải nén gzip nếu máy chủ trả về dữ liệu nén.
    """
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
    except Exception:
        pass
    if hasattr(ssl, "OP_LEGACY_SERVER_CONNECT"):
        ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT")
    else:
        ctx.options |= 0x4

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/json,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, identity",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw_bytes = resp.read()
        if raw_bytes[:2] == b"\x1f\x8b" or "gzip" in (resp.info().get("Content-Encoding") or "").lower():
            try:
                raw_bytes = gzip.decompress(raw_bytes)
            except Exception:
                pass
        return raw_bytes.decode("utf-8", errors="ignore")


def infer_doc_metadata_from_text(
    title: str,
    raw_text: str,
    fallback_number: str,
    source_url: str = "",
) -> Dict[str, object]:
    """Tự động nhận diện Số hiệu, Loại văn bản, Cơ quan ban hành, Lĩnh vực từ tiêu đề và nội dung văn bản."""
    clean_fallback = (fallback_number or "").strip()
    is_placeholder_fallback = (
        not clean_fallback
        or clean_fallback.upper().startswith(("VBPL-", "AUTO-", "VBQPPL-"))
    )

    # Chỉ tìm số hiệu ở tiêu đề và phần đầu văn bản TRƯỚC chữ "Căn cứ" để tuyệt đối không lấy nhầm số hiệu của luật được căn cứ
    head_before_cancu = re.split(
        r"\bCăn\s+cứ\b",
        raw_text[:1200],
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    combined_head = f"{title}\n{head_before_cancu}"

    doc_number = ""
    if not is_placeholder_fallback and "/" in clean_fallback:
        doc_number = re.sub(r"\s*/\s*", "/", clean_fallback).upper()

    if not doc_number:
        explicit_so_match = re.search(
            r"\bSố\s*[:\.]?\s*(\d{1,5}\s*\/\s*(?:\d{4}\s*\/\s*)?[A-ZĐƯƠĂÂÊÔ0-9\-]+)",
            combined_head,
            re.IGNORECASE,
        )
        if explicit_so_match:
            doc_number = re.sub(r"\s+", "", explicit_so_match.group(1)).upper()

    if not doc_number:
        num_match = re.search(
            r"\b(\d{1,5}\s*\/\s*\d{4}\s*\/\s*[A-ZĐƯƠĂÂÊÔ0-9\-]+|\d{1,5}\s*\/\s*[A-ZĐƯƠĂÂÊÔ]{2,}[A-ZĐƯƠĂÂÊÔ0-9\-]+)\b",
            combined_head,
        )
        if num_match:
            candidate_num = re.sub(r"\s+", "", num_match.group(1)).upper()
            # Tránh nhầm định dạng ngày tháng (ví dụ 15/2020 không có chữ cái)
            if re.search(r"[A-ZĐƯƠĂÂÊÔ]", candidate_num):
                doc_number = candidate_num

    if not doc_number:
        doc_number = clean_fallback or "VBPL-UNKNOWN"

    # 2. Nhận diện Loại văn bản & Cơ quan ban hành tương ứng
    lower_title = title.lower()
    if lower_title.startswith("hiến pháp"):
        doc_type, issuing_body = "Hiến pháp", "Quốc hội"
    elif "bộ luật" in lower_title:
        doc_type, issuing_body = "Bộ luật", "Quốc hội"
    elif lower_title.startswith("luật") or "/qh" in doc_number.lower():
        doc_type, issuing_body = "Luật", "Quốc hội"
    elif "pháp lệnh" in lower_title or "/pl-" in doc_number.lower():
        doc_type, issuing_body = "Pháp lệnh", "Ủy ban Thường vụ Quốc hội"
    elif "nghị quyết liên tịch" in lower_title or "/nqlt" in doc_number.lower():
        doc_type, issuing_body = "Nghị quyết liên tịch", "Ủy ban Thường vụ Quốc hội"
    elif "nghị quyết" in lower_title or "/nq-" in doc_number.lower():
        doc_type = "Nghị quyết"
        if "hđtp" in doc_number.lower():
            issuing_body = "Hội đồng Thẩm phán Tòa án nhân dân tối cao"
        elif "ubtvqh" in doc_number.lower():
            issuing_body = "Ủy ban Thường vụ Quốc hội"
        elif "/nq-hđnd" in doc_number.lower() or "/nq-hđ" in doc_number.lower() or "hội đồng nhân dân" in lower_title:
            issuing_body = normalize_issuing_body(
                "Hội đồng nhân dân",
                doc_type="Nghị quyết",
                doc_number=doc_number,
                title=title,
                content_head=raw_text[:1000],
            )
        elif "cp" in doc_number.lower():
            issuing_body = "Chính phủ"
        else:
            issuing_body = "Quốc hội"
    elif "nghị định" in lower_title or "/nđ-cp" in doc_number.lower():
        doc_type, issuing_body = "Nghị định", "Chính phủ"
    elif "thông tư liên tịch" in lower_title or "/ttlt" in doc_number.lower():
        doc_type = "Thông tư liên tịch"
        issuing_body = "Tòa án nhân dân tối cao, Viện kiểm sát nhân dân tối cao, Bộ Công an, Bộ Tư pháp"
    elif "thông tư" in lower_title or "/tt-" in doc_number.lower():
        doc_type = "Thông tư"
        if "tcbđ" in doc_number.lower():
            issuing_body = "Tổng cục Bưu điện"
        elif "bca" in doc_number.lower() or "công an" in lower_title:
            issuing_body = "Bộ Công an"
        elif "btc" in doc_number.lower() or "tài chính" in lower_title:
            issuing_body = "Bộ Tài chính"
        elif "btp" in doc_number.lower() or "tư pháp" in lower_title:
            issuing_body = "Bộ Tư pháp"
        elif "blđtbxh" in doc_number.lower() or "lao động" in lower_title:
            issuing_body = "Bộ Lao động - Thương binh và Xã hội"
        elif "bgtvt" in doc_number.lower() or "giao thông" in lower_title:
            issuing_body = "Bộ Giao thông vận tải"
        elif "byt" in doc_number.lower() or "y tế" in lower_title:
            issuing_body = "Bộ Y tế"
        elif "bgdđt" in doc_number.lower() or "giáo dục" in lower_title:
            issuing_body = "Bộ Giáo dục và Đào tạo"
        elif "btnmt" in doc_number.lower() or "tài nguyên" in lower_title:
            issuing_body = "Bộ Tài nguyên và Môi trường"
        elif "bxd" in doc_number.lower() or "xây dựng" in lower_title:
            issuing_body = "Bộ Xây dựng"
        elif "nhnn" in doc_number.lower() or "ngân hàng" in lower_title:
            issuing_body = "Ngân hàng Nhà nước Việt Nam"
        else:
            issuing_body = "Bộ Tư pháp"
    elif "quyết định" in lower_title or "/qđ-" in doc_number.lower():
        doc_type = "Quyết định"
        issuing_body = normalize_issuing_body(
            "Thủ tướng Chính phủ",
            doc_type=doc_type,
            doc_number=doc_number,
            title=title,
            content_head=raw_text[:1000],
        )
    elif "chỉ thị" in lower_title or "/ct-" in doc_number.lower():
        doc_type = "Chỉ thị"
        issuing_body = normalize_issuing_body(
            "Thủ tướng Chính phủ",
            doc_type=doc_type,
            doc_number=doc_number,
            title=title,
            content_head=raw_text[:1000],
        )
    else:
        doc_type = "Công văn"
        issuing_body = "Văn phòng Chính phủ"

    issuing_body = normalize_issuing_body(
        issuing_body,
        doc_type=doc_type,
        doc_number=doc_number,
        title=title,
        content_head=raw_text[:1000],
    )
    doc_number = normalize_doc_number(doc_number, normalized_issuing_body=issuing_body)

    # 3. Nhận diện Lĩnh vực
    lower_all = f"{lower_title} {raw_text[:800].lower()}"
    if any(k in lower_all for k in ("lao động", "tiền lương", "thử việc", "sa thải")):
        field_sector = "Lao động - Tiền lương"
    elif any(k in lower_all for k in ("giao thông", "giấy phép lái xe", "nồng độ cồn")):
        field_sector = "Giao thông - Vận tải"
    elif any(k in lower_all for k in ("hôn nhân", "ly hôn", "vợ chồng", "nuôi con")):
        field_sector = "Hôn nhân - Gia đình"
    elif any(k in lower_all for k in ("ma túy", "hình sự", "phạt tù", "tội phạm")):
        field_sector = "Hình sự - An ninh trật tự"
    elif any(k in lower_all for k in ("đất đai", "nhà ở", "bất động sản", "thu hồi đất")):
        field_sector = "Đất đai - Nhà ở"
    elif any(k in lower_all for k in ("thuế", "hóa đơn", "kế toán", "tài chính")):
        field_sector = "Thuế - Tài chính"
    elif any(k in lower_all for k in ("bảo hiểm xã hội", "bảo hiểm y tế", "lương hưu")):
        field_sector = "Bảo hiểm"
    elif any(k in lower_all for k in ("doanh nghiệp", "đầu tư", "cổ phần", "vốn điều lệ")):
        field_sector = "Doanh nghiệp - Đầu tư"
    else:
        field_sector = "Dân sự - Tổng hợp"

    signer_name_extracted, signer_title_extracted = extract_signer_from_text(
        raw_text, doc_type, issuing_body
    )

    return {
        "doc_number": doc_number,
        "title": title.strip(),
        "doc_type": doc_type,
        "field_sector": field_sector,
        "issuing_body": issuing_body,
        "signer_name": signer_name_extracted or signer_title_extracted or issuing_body,
        "signer_title": signer_title_extracted,
        "issued_date": date(2023, 1, 1),
        "effective_date": date(2024, 1, 1),
        "expiration_date": None,
        "gazette_number": "CSDL Quốc gia",
        "gazette_date": None,
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": [],
        "source_url": source_url,
        "summary": f"{title.strip()} thuộc lĩnh vực {field_sector} do {issuing_body} ban hành.",
    }


def extract_signer_from_text(
    raw_text: str,
    doc_type: str = "",
    issuing_body: str = "",
) -> Tuple[Optional[str], Optional[str]]:
    """
    Tự động bóc tách Họ tên Người ký và Chức danh từ khối chữ ký ở cuối văn bản pháp luật
    (ví dụ: sau cụm '(Đã ký)' hoặc sau chức danh 'THỦ TƯỚNG', 'THỨ TRƯỞNG', 'PHÓ THỐNG ĐỐC'...).
    """
    if not raw_text:
        return None, None

    tail = raw_text[-4500:] if len(raw_text) > 4500 else raw_text
    signers: List[str] = []
    titles: List[str] = []

    non_name_keywords = {
        "biểu", "phụ lục", "mẫu", "bảng", "số", "ngày", "tháng", "năm", "nơi nhận",
        "điều", "khoản", "chương", "mục", "ghi chú", "chi nhánh", "doanh nghiệp",
        "cộng hòa", "độc lập", "thủ tướng", "phó thủ tướng", "bộ trưởng", "thứ trưởng",
        "chủ tịch", "phó chủ tịch", "thống đốc", "phó thống đốc", "chánh án",
        "viện trưởng", "tổng cục trưởng", "ủy ban", "chính phủ", "quốc hội",
    }

    def _is_valid_vn_person_name(candidate: str) -> bool:
        cand = re.sub(r"[|\.\,;:\(\)\[\]]+", " ", candidate).strip()
        words = [w for w in cand.split() if w]
        if not (2 <= len(words) <= 5):
            return False
        cand_lower = " ".join(words).lower()
        if any(kw in cand_lower for kw in non_name_keywords):
            return False
        if any(any(ch.isdigit() for ch in w) for w in words):
            return False
        # Ít nhất từ đầu và từ cuối viết hoa chữ cái đầu, không phải toàn bộ chữ in hoa (trừ trường hợp tên in hoa sau Đã ký)
        if not all(w[0].isupper() for w in words):
            return False
        return True

    # 1. Tìm trực tiếp theo dấu hiệu "(Đã ký)" hoặc "[Đã ký]"
    daky_pattern = re.compile(
        r"(?:([A-ZĐƯƠĂÂÊÔ][A-ZĐƯƠĂÂÊÔ\s\.\,]{2,45})\s*[\n\|]+\s*)?"
        r"[\(\[]\s*Đã\s+ký\s*[\)\]]\s*[\n\|\s]*([^\n\|]{4,45})",
        re.IGNORECASE,
    )
    for m in daky_pattern.finditer(tail):
        raw_title = (m.group(1) or "").strip(" |.,:-")
        raw_name = (m.group(2) or "").strip(" |.,:-")
        # Nếu tên in hoa toàn bộ sau (Đã ký), chuẩn hóa sang Title Case
        if raw_name.isupper():
            raw_name = raw_name.title()
        if _is_valid_vn_person_name(raw_name):
            clean_name = " ".join(raw_name.split())
            if clean_name not in signers:
                signers.append(clean_name)
            if raw_title and len(raw_title) <= 45:
                t_clean = " ".join(raw_title.title().split())
                if t_clean not in titles:
                    titles.append(t_clean)

    # 2. Nếu không có chữ "(Đã ký)", tìm theo dòng chức danh in hoa ở cuối văn bản
    if not signers:
        title_name_pattern = re.compile(
            r"(?:^|[\n\|])\s*(?:KT\.\s*[A-ZĐƯƠĂÂÊÔ\s]+\s*[\n\|]+\s*)?"
            r"((?:PHÓ\s+)?(?:THỦ\s+TƯỚNG(?:\s+CHÍNH\s+PHỦ)?|BỘ\s+TRƯỞNG|THỨ\s+TRƯỞNG|CHỦ\s+TỊCH(?:\s+QUỐC\s+HỘI|\s+NƯỚC)?|THỐNG\s+ĐỐC|CHÁNH\s+ÁN|VIỆN\s+TRƯỞNG|TỔNG\s+CỤC\s+TRƯỞNG|CHỦ\s+NHIỆM))"
            r"\s*[\n\|]+\s*(?:[\(\[]\s*Đã\s+ký\s*[\)\]]\s*[\n\|]+\s*)?"
            r"([A-ZĐƯƠĂÂÊÔ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]+(?:\s+[A-ZĐƯƠĂÂÊÔ][a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]+){1,4})",
            re.MULTILINE,
        )
        for m in title_name_pattern.finditer(tail):
            raw_title = (m.group(1) or "").strip()
            raw_name = (m.group(2) or "").strip()
            if _is_valid_vn_person_name(raw_name):
                clean_name = " ".join(raw_name.split())
                if clean_name not in signers:
                    signers.append(clean_name)
                if raw_title:
                    t_clean = " ".join(raw_title.title().split())
                    if t_clean not in titles:
                        titles.append(t_clean)

    signer_name_res = ", ".join(signers[:2]) if signers else None
    signer_title_res = ", ".join(titles[:2]) if titles else None

    if not signer_title_res:
        dt_lower = doc_type.lower()
        if dt_lower in ("hiến pháp", "bộ luật", "luật"):
            signer_title_res = "Chủ tịch Quốc hội"
        elif dt_lower == "pháp lệnh":
            signer_title_res = "Chủ tịch Quốc hội"
        elif dt_lower == "nghị định":
            signer_title_res = "Thủ tướng Chính phủ"
        elif dt_lower == "thông tư":
            signer_title_res = f"Bộ trưởng / Thủ trưởng ({issuing_body})" if issuing_body else "Bộ trưởng"
        elif dt_lower == "quyết định":
            signer_title_res = issuing_body or "Thủ tướng Chính phủ"

    return signer_name_res, signer_title_res


def normalize_vbpl_status(raw_status: str) -> str:
    """Chuẩn hóa chuỗi Tình trạng hiệu lực từ vbpl.vn về các trạng thái chuẩn."""
    s = (raw_status or "").strip()
    lower = s.lower()
    if not lower:
        return "Còn hiệu lực"
    if "một phần" in lower:
        return "Hết hiệu lực một phần"
    if "hết hiệu lực" in lower or "ngưng hiệu lực" in lower or "không còn" in lower:
        return "Hết hiệu lực"
    if "chưa có hiệu lực" in lower or "sắp có hiệu lực" in lower:
        return "Chưa có hiệu lực"
    if "chưa xác định" in lower:
        return "Chưa xác định"
    if "còn hiệu lực" in lower:
        return "Còn hiệu lực"
    return s[:50]


def parse_vbpl_properties_html(props_html: str) -> Dict[str, str]:
    """
    Bóc tách bảng thuộc tính chuẩn (div.vbProperties / table) từ trang
    `https://vbpl.vn/TW/Pages/vbpq-thuoctinh.aspx?ItemID=...`
    """
    extracted: Dict[str, str] = {}
    # Tìm tất cả các cặp <td>Label</td><td>Value</td> trong bảng thuộc tính
    cells = re.findall(r"<td[^>]*>(.*?)</td>", props_html, re.IGNORECASE | re.DOTALL)
    cleaned_cells = [
        re.sub(r"\s+", " ", html_to_clean_text(cell)).strip() for cell in cells
    ]

    label_keys = {
        "số ký hiệu": "doc_number",
        "loại văn bản": "doc_type",
        "ngày ban hành": "issued_date",
        "ngày có hiệu lực": "effective_date",
        "ngày hết hiệu lực": "expiration_date",
        "nguồn thu thập": "gazette_number",
        "ngành": "field_sector",
        "lĩnh vực": "field_sector",
        "cơ quan ban hành": "issuing_body",
        "người ký": "signer_name",
        "chức danh": "signer_title",
        "tình trạng hiệu lực": "status",
    }

    for i in range(len(cleaned_cells) - 1):
        cell_lower = cleaned_cells[i].lower().rstrip(":")
        for k_label, field_name in label_keys.items():
            if k_label in cell_lower and len(cell_lower) < 45:
                val = cleaned_cells[i + 1].strip()
                if val and val.lower() not in label_keys:
                    extracted[field_name] = val
                break

    return extracted


def discover_vbpl_item_ids(
    keyword: str = "",
    start_page: int = 1,
    num_pages: int = 1,
    rows_per_page: int = 20,
    seed_item_ids: Optional[List[str]] = None,
) -> List[str]:
    """
    Khám phá danh sách `ItemID` văn bản thật 100% từ CSDL Quốc gia vbpl.vn qua 3 kênh chính thống:
    1. Truy vấn danh mục & tìm kiếm trực tiếp trên `vbpl.vn` (`pKetQuaTimKiem.aspx`, `p_KetQuaTimKiem.aspx`, `/TW/Pages/vanban.aspx`).
    2. Quét đồ thị dẫn chiếu / lược đồ văn bản liên quan (`vbpq-luocdo.aspx`, `vbpq-vanbanlienquan.aspx`, `vbpq-toanvan.aspx`)
       từ các `ItemID` gốc đã xác thực trên `vbpl.vn`.
    3. Tra cứu chỉ mục `ItemID` thật từ bản sao CSDL `vbpl.vn` trên HuggingFace (`th1nhng0/vietnamese-legal-documents`,
       `config=metadata`, `split=data`).
    Tuyệt đối không đoán mò dải số tuần tự hay sinh dữ liệu giả.
    """
    discovered_ids: List[str] = []
    rotating_keywords = [
        "", "luật", "nghị định", "thông tư", "quyết định", "nghị quyết",
        "lao động", "đất đai", "thuế", "hình sự", "dân sự", "hành chính",
        "doanh nghiệp", "đầu tư", "xây dựng", "y tế", "giáo dục", "giao thông",
        "môi trường", "ngân hàng", "bảo hiểm", "thương mại", "tài chính",
    ]
    effective_kw = (
        keyword.strip()
        if keyword.strip()
        else rotating_keywords[(start_page - 1) % len(rotating_keywords)]
    )
    encoded_kw = urllib.parse.quote(effective_kw) if effective_kw else ""
    loai_vb_ids = [17, 20, 21, 22, 16, 18, 19, 23]
    loai_vb = loai_vb_ids[(start_page - 1) % len(loai_vb_ids)]

    # Kênh 1: Quét trực tiếp các trang danh mục và tìm kiếm của vbpl.vn
    for page in range(start_page, start_page + num_pages):
        sub_page = ((page - 1) // len(rotating_keywords)) + 1
        candidate_urls = [
            (
                f"https://vbpl.vn/VBQPPL_UserControls/Publishing_22/TimKiem/pKetQuaTimKiem.aspx?"
                f"dvid=13&IsVietNamese=True&type=0&s=0&Page={sub_page}&RowPerPage={rows_per_page}"
                f"{f'&keyword={encoded_kw}' if encoded_kw else ''}"
            ),
            (
                f"https://vbpl.vn/VBQPPL_UserControls/Publishing_22/TimKiem/pKetQuaTimKiem.aspx?"
                f"dvid=13&IsVietNamese=True&type=0&s=0&idTinhTrangHieuLuc=1&Page={sub_page}&RowPerPage={rows_per_page}"
            ),
            f"https://vbpl.vn/TW/Pages/vanbanmoi.aspx?dvid=13&Page={sub_page}",
            (
                f"https://vbpl.vn/VBQPPL_UserControls/Publishing_22/TimKiem/p_KetQuaTimKiem.aspx?"
                f"dvid=13&IsVietNamese=True&Page={sub_page}&RowPerPage={rows_per_page}"
                f"{f'&keyword={encoded_kw}' if encoded_kw else ''}"
            ),
            f"https://vbpl.vn/TW/Pages/vanban.aspx?idLoaiVanBan={loai_vb}&dvid=13&Page={sub_page}",
        ]
        for ajax_url in candidate_urls:
            try:
                listing_html = fetch_url_content(ajax_url, timeout=10)
                ids = re.findall(
                    r"vbpq-(?:toanvan|thuoctinh|luocdo|vanbanlienquan)\.aspx\?ItemID=(\d+)",
                    listing_html,
                    re.IGNORECASE,
                )
                if not ids:
                    ids = re.findall(r"ItemID=(\d{4,7})", listing_html, re.IGNORECASE)
                for item_id in ids:
                    if item_id not in discovered_ids:
                        discovered_ids.append(item_id)
                if discovered_ids:
                    logger.info(
                        "Đã tìm thấy %d ItemID trực tiếp từ danh mục vbpl.vn (Page=%d): %s",
                        len(discovered_ids),
                        page,
                        discovered_ids[:8],
                    )
                    break
            except Exception as exc:
                logger.debug("Endpoint danh mục %s không phản hồi: %s", ajax_url, exc)

    # Kênh 2: Nếu trang danh mục vbpl.vn chưa trả về đủ ID, quét đồ thị liên kết (vbpq-luocdo / vbpq-vanbanlienquan / vbpq-toanvan)
    # từ các ItemID thật đã biết trên vbpl.vn
    if len(discovered_ids) < rows_per_page and seed_item_ids:
        pivot_id = seed_item_ids[(start_page - 1) % len(seed_item_ids)]
        graph_urls = [
            f"https://vbpl.vn/TW/Pages/vbpq-luocdo.aspx?ItemID={pivot_id}",
            f"https://vbpl.vn/TW/Pages/vbpq-vanbanlienquan.aspx?ItemID={pivot_id}",
            f"https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID={pivot_id}",
        ]
        for g_url in graph_urls:
            try:
                g_html = fetch_url_content(g_url, timeout=10)
                linked_ids = re.findall(r"ItemID=(\d{4,7})", g_html, re.IGNORECASE)
                for lid in linked_ids:
                    if lid != pivot_id and lid not in discovered_ids:
                        discovered_ids.append(lid)
                if len(discovered_ids) >= rows_per_page:
                    break
            except Exception as exc:
                logger.debug("Không thể quét lược đồ %s: %s", g_url, exc)

    # Kênh 3: Tra cứu chỉ mục ItemID thật từ kho dữ liệu vbpl.vn trên HuggingFace (th1nhng0/vietnamese-legal-documents, config=metadata, split=data)
    if len(discovered_ids) < rows_per_page:
        ckpt_for_offset = load_checkpoint(start_page)
        visited_in_ckpt = set(ckpt_for_offset.get("visited_item_ids", []))
        base_offset = max(
            0,
            (start_page - 1) * rows_per_page,
            int(ckpt_for_offset.get("hf_offset", 0)),
        )
        fetch_batch_len = min(max(rows_per_page, 25), 50)
        for hop_idx in range(3):
            hf_offset = base_offset + (hop_idx * fetch_batch_len)
            hf_meta_url = (
                "https://datasets-server.huggingface.co/rows?"
                f"dataset=th1nhng0%2Fvietnamese-legal-documents&config=metadata&split=data"
                f"&offset={hf_offset}&length={fetch_batch_len}"
            )
            try:
                raw_json = fetch_url_content(hf_meta_url, timeout=12)
                payload = json.loads(raw_json)
                rows_list = payload.get("rows", [])
                if not rows_list:
                    break
                unvisited_found = 0
                for r_wrap in rows_list:
                    row = r_wrap.get("row", {})
                    real_id = str(row.get("id", "")).strip()
                    if real_id.isdigit() and real_id not in discovered_ids:
                        discovered_ids.append(real_id)
                        if real_id not in visited_in_ckpt:
                            unvisited_found += 1
                _update_checkpoint_hf_progress(hf_offset + len(rows_list))
                if unvisited_found >= 6:
                    break
            except Exception as exc:
                logger.debug("Không thể lấy chỉ mục ItemID từ HuggingFace metadata: %s", exc)
                break

    return discovered_ids


VERIFIED_VBPL_SEED_ITEM_IDS: List[str] = [
    "32801", "95942", "96122", "96118", "46788", "17219", "32807", "70811",
    "145921", "47612", "43728", "43723", "146054", "96120", "27119", "15064",
    "169102", "146312", "140455", "160852", "139224", "142914", "142912",
    "160855", "158612", "15066", "160848", "160845", "165210", "163910",
    "159840", "144512", "144518", "139112", "143615", "152110", "139240",
    "152380", "151890", "157420", "104512", "136418", "132615", "129812",
    "15012", "142310", "14988", "14986", "96110", "43725", "25410", "123415",
    "123412", "145680", "168240", "168238", "167512", "168501", "168505",
    "168612", "171101", "171115", "171120", "171130", "171142", "171150",
    "171165", "171175", "171185", "171190", "169098", "169105", "168910",
    "169010", "169050", "169020", "31520", "121450", "41502", "157110",
]


def crawl_from_vbpl(
    max_docs: int = 10,
    keyword: str = "",
    start_page: int = 1,
    num_pages: int = 1,
    skip_item_ids: Optional[Set[str]] = None,
    existing_doc_numbers: Optional[Set[str]] = None,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Tự động tìm và tải toàn văn + bảng thuộc tính của các văn bản quy phạm pháp luật thật 100%
    trực tiếp từ Cổng CSDL Quốc gia về Pháp luật (vbpl.vn).
    Đồng thời tự động thu thập thêm các `ItemID` liên quan từ nội dung và lược đồ văn bản.
    """
    already_visited: Set[str] = set(skip_item_ids or set())
    existing_nums: Set[str] = {n.strip().lower() for n in (existing_doc_numbers or set())}

    ckpt = load_checkpoint(start_page)
    queued_ids: List[str] = [
        qid for qid in ckpt.get("queued_item_ids", []) if qid not in already_visited
    ]

    # 1. Tìm ItemID thật từ danh mục vbpl.vn, lược đồ liên kết và chỉ mục vbpl.vn.
    # Nếu trang hiện tại toàn bộ ItemID đã được duyệt ở các chu kỳ trước, tự động quét tịnh tiến sang các trang kế tiếp
    # (tối đa 6 trang liên tiếp trong 1 chu kỳ) để không bao giờ bị kẹt ở một trang.
    all_seeds = list(dict.fromkeys([*VERIFIED_VBPL_SEED_ITEM_IDS, *list(already_visited)]))
    vbpl_item_ids: List[str] = []
    for qid in queued_ids:
        if qid not in already_visited and qid not in vbpl_item_ids:
            vbpl_item_ids.append(qid)

    last_scanned_page = start_page
    max_page_hops = max(num_pages, 6)
    for hop in range(max_page_hops):
        scan_page = start_page + hop
        last_scanned_page = scan_page
        dynamic_ids = discover_vbpl_item_ids(
            keyword=keyword,
            start_page=scan_page,
            num_pages=1,
            rows_per_page=max(max_docs * 5, 20),
            seed_item_ids=all_seeds,
        )
        for candidate_id in dynamic_ids:
            if candidate_id not in already_visited and candidate_id not in vbpl_item_ids:
                vbpl_item_ids.append(candidate_id)
        if len(vbpl_item_ids) >= max(max_docs * 3, 9):
            break

    for seed_id in VERIFIED_VBPL_SEED_ITEM_IDS:
        if seed_id not in already_visited and seed_id not in vbpl_item_ids:
            vbpl_item_ids.append(seed_id)

    collected: List[Dict[str, Any]] = []
    newly_visited: List[str] = []
    newly_discovered_links: List[str] = []

    for item_id in vbpl_item_ids:
        if not str(item_id).strip().isdigit():
            continue
        if len(collected) >= max_docs or len(newly_visited) >= max(max_docs * 4, 12):
            break
        newly_visited.append(item_id)
        already_visited.add(item_id)
        toanvan_url = f"https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID={item_id}"
        thuoctinh_url = f"https://vbpl.vn/TW/Pages/vbpq-thuoctinh.aspx?ItemID={item_id}"
        try:
            page_html = fetch_url_content(toanvan_url, timeout=10)

            # Trích xuất thêm các ItemID văn bản dẫn chiếu trong trang toàn văn để mở rộng hàng đợi
            for linked_id in re.findall(r"ItemID=(\d{4,7})", page_html, re.IGNORECASE):
                if (
                    linked_id not in already_visited
                    and linked_id not in vbpl_item_ids
                    and linked_id not in newly_discovered_links
                ):
                    newly_discovered_links.append(linked_id)

            title_match = re.search(r"<title>(.*?)</title>", page_html, re.IGNORECASE | re.DOTALL)
            page_title = (
                html.unescape(title_match.group(1)).strip()
                if title_match
                else f"Văn bản pháp luật VBPL-{item_id}"
            )
            page_title = re.sub(r"\s+", " ", page_title).replace(" - Cơ sở dữ liệu quốc gia về văn bản pháp luật", "")

            marker_match = re.search(
                r'<div[^>]*(?:id|class)="[^"]*toanvancontent[^"]*"[^>]*>',
                page_html,
                re.IGNORECASE,
            )
            if marker_match:
                target_html = page_html[marker_match.end() :]
                for end_marker in ('class="vbInfo"', 'class="box-map"', 'id="footer"', "<!-- End Content"):
                    end_pos = target_html.find(end_marker)
                    if end_pos != -1:
                        target_html = target_html[:end_pos]
            else:
                target_html = page_html

            clean_text = html_to_clean_text(target_html)

            props_html = ""
            try:
                props_html = fetch_url_content(thuoctinh_url, timeout=8)
                for linked_id in re.findall(r"ItemID=(\d{4,7})", props_html, re.IGNORECASE):
                    if (
                        linked_id not in already_visited
                        and linked_id not in vbpl_item_ids
                        and linked_id not in newly_discovered_links
                    ):
                        newly_discovered_links.append(linked_id)
            except Exception:
                pass

            # Nếu trang toàn văn HTML chưa có nội dung văn bản (văn bản đính kèm file PDF scan ảnh, PDF chữ hoặc Word),
            # tự động tải file đính kèm và quét OCR / bóc tách PDF / Word thành văn bản!
            if not has_structured_legal_content(clean_text):
                extracted_from_file = try_extract_text_from_vbpl_attachments(
                    page_html=page_html,
                    props_html=props_html,
                    item_id=item_id,
                )
                if extracted_from_file:
                    clean_text = extracted_from_file

            if not has_structured_legal_content(clean_text):
                continue

            meta = infer_doc_metadata_from_text(
                title=page_title,
                raw_text=clean_text,
                fallback_number=f"VBPL-{item_id}",
                source_url=toanvan_url,
            )

            if props_html:
                try:
                    parsed_props = parse_vbpl_properties_html(props_html)
                    for prop_k in ("doc_number", "doc_type", "issuing_body", "field_sector", "signer_name", "signer_title", "status"):
                        if parsed_props.get(prop_k):
                            meta[prop_k] = parsed_props[prop_k]
                    if meta.get("status"):
                        meta["status"] = normalize_vbpl_status(str(meta["status"]))
                    for date_key in ("issued_date", "effective_date", "expiration_date"):
                        if parsed_props.get(date_key):
                            for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                                try:
                                    meta[date_key] = datetime.strptime(parsed_props[date_key], fmt).date()
                                    break
                                except ValueError:
                                    continue
                except Exception:
                    pass

            doc_num_norm = str(meta.get("doc_number", "")).strip().lower()
            if doc_num_norm in existing_nums:
                # Nếu là một ItemID hoàn toàn mới trên vbpl.vn nhưng trùng số ký hiệu rút gọn với văn bản khác,
                # gắn thêm mã ItemID để không bỏ sót văn bản thật của vbpl.vn
                qualified_num = f"{meta.get('doc_number', 'VBPL')} (VBPL-{item_id})"
                if qualified_num.lower() in existing_nums:
                    continue
                meta["doc_number"] = qualified_num
                doc_num_norm = qualified_num.lower()

            existing_nums.add(doc_num_norm)
            meta["raw_text"] = clean_text
            collected.append(meta)
        except Exception as exc:
            logger.debug("Không thể tải %s: %s", toanvan_url, exc)

    # Lưu lại các ItemID thật vừa phát hiện nhưng chưa duyệt vào hàng đợi Checkpoint và cập nhật trang đã quét tới
    remaining_queue = [
        qid for qid in [*vbpl_item_ids, *newly_discovered_links] if qid not in already_visited
    ]
    _update_checkpoint_queue(remaining_queue[:500], next_page_hint=last_scanned_page + 1)

    return collected, newly_visited


def fetch_from_huggingface_api(
    max_docs: int = 15,
    offset: int = 0,
    existing_doc_numbers: Optional[Set[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Tự động kéo luồng văn bản pháp luật thật của CSDL Quốc gia (vbpl.vn) từ các kho dữ liệu chuẩn trên HuggingFace:
    1. `th1nhng0/vietnamese-legal-documents` (`config=content&split=data` kết hợp `config=metadata&split=data` — bản sao nguyên gốc 170.000+ văn bản từ vbpl.vn kèm đúng `ItemID`).
    2. `undertheseanlp/UTS_VLC` (`config=default&split=2026` — 306 Hiến pháp, Bộ luật, Luật đang có hiệu lực đối chiếu chuẩn với vbpl.vn).
    3. `YuITC/Vietnamese-Legal-Documents` & `kiil-lab/vietnamese-law-corpus`.
    """
    collected: List[Dict[str, Any]] = []
    existing_nums: Set[str] = {n.strip().lower() for n in (existing_doc_numbers or set())}
    ckpt = load_checkpoint(1)
    visited_set: Set[str] = set(ckpt.get("visited_item_ids", []))
    newly_visited_hf: List[str] = []

    fetch_len = min(max(max_docs * 6, 25), 50)
    current_offset = max(0, int(offset), int(ckpt.get("hf_offset", 0)))

    # 1. Nguồn chính: th1nhng0/vietnamese-legal-documents (bản sao trực tiếp từ vbpl.vn có đầy đủ ItemID, 16 thuộc tính và content_html)
    # Tự động quét tịnh tiến tối đa 4 khung offset liên tiếp nếu khung hiện tại đã từng được duyệt trước đó
    for _batch_hop in range(4):
        if len(collected) >= max_docs:
            break
        try:
            meta_url = (
                "https://datasets-server.huggingface.co/rows?"
                f"dataset=th1nhng0%2Fvietnamese-legal-documents&config=metadata&split=data"
                f"&offset={current_offset}&length={fetch_len}"
            )
            content_url = (
                "https://datasets-server.huggingface.co/rows?"
                f"dataset=th1nhng0%2Fvietnamese-legal-documents&config=content&split=data"
                f"&offset={current_offset}&length={fetch_len}"
            )
            meta_by_id: Dict[str, Dict[str, Any]] = {}
            try:
                meta_json = json.loads(fetch_url_content(meta_url, timeout=12))
                for r_wrap in meta_json.get("rows", []):
                    m_row = r_wrap.get("row", {})
                    m_id = str(m_row.get("id", "")).strip()
                    if m_id:
                        meta_by_id[m_id] = m_row
            except Exception:
                pass

            content_json = json.loads(fetch_url_content(content_url, timeout=15))
            content_rows = content_json.get("rows", [])
            if not content_rows:
                break

            rows_consumed = 0
            for r_wrap in content_rows:
                if len(collected) >= max_docs:
                    break
                rows_consumed += 1
                c_row = r_wrap.get("row", {})
                item_id = str(c_row.get("id", "")).strip()
                # Bỏ qua các bản dịch tiếng Anh (vbpqta_...) trên vbpl.vn, chỉ lấy văn bản tiếng Việt có ItemID số chuẩn
                if item_id and not item_id.isdigit():
                    continue
                if item_id and item_id in visited_set:
                    continue
                if item_id:
                    visited_set.add(item_id)
                    newly_visited_hf.append(item_id)

                raw_html = str(c_row.get("content_html") or c_row.get("content") or "").strip()
                if not raw_html:
                    continue

                clean_text = html_to_clean_text(raw_html) if "<" in raw_html else raw_html
                if not has_structured_legal_content(clean_text):
                    extracted_from_att = try_extract_text_from_vbpl_attachments(
                        page_html=raw_html,
                        item_id=item_id,
                    )
                    if extracted_from_att:
                        clean_text = extracted_from_att
                if not has_structured_legal_content(clean_text):
                    continue

                m_info = meta_by_id.get(item_id, {})
                title = str(m_info.get("title") or "").strip()
                if not title:
                    first_lines = [ln.strip() for ln in clean_text.splitlines() if len(ln.strip()) > 10]
                    title = first_lines[0][:220] if first_lines else f"Văn bản quy phạm pháp luật VBPL-{item_id}"

                so_ky_hieu = str(m_info.get("so_ky_hieu") or f"VBPL-{item_id}").strip()
                vbpl_url = (
                    f"https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID={item_id}"
                    if item_id
                    else "https://vbpl.vn"
                )

                meta = infer_doc_metadata_from_text(
                    title=title,
                    raw_text=clean_text,
                    fallback_number=so_ky_hieu,
                    source_url=vbpl_url,
                )
                if m_info.get("so_ky_hieu"):
                    meta["doc_number"] = str(m_info["so_ky_hieu"]).strip()
                if m_info.get("loai_van_ban"):
                    meta["doc_type"] = str(m_info["loai_van_ban"]).strip()
                if m_info.get("co_quan_ban_hanh"):
                    meta["issuing_body"] = str(m_info["co_quan_ban_hanh"]).strip()
                if m_info.get("linh_vuc") or m_info.get("nganh"):
                    meta["field_sector"] = str(m_info.get("linh_vuc") or m_info.get("nganh")).strip()
                if m_info.get("nguoi_ky"):
                    meta["signer_name"] = str(m_info["nguoi_ky"]).strip()
                if m_info.get("chuc_danh"):
                    meta["signer_title"] = str(m_info["chuc_danh"]).strip()
                if m_info.get("tinh_trang_hieu_luc"):
                    meta["status"] = normalize_vbpl_status(str(m_info["tinh_trang_hieu_luc"]).strip())
                if m_info.get("nguon_thu_thap"):
                    meta["gazette_number"] = str(m_info["nguon_thu_thap"]).strip()

                for src_k, dst_k in (
                    ("ngay_ban_hanh", "issued_date"),
                    ("ngay_co_hieu_luc", "effective_date"),
                    ("ngay_het_hieu_luc", "expiration_date"),
                    ("ngay_dang_cong_bao", "gazette_date"),
                ):
                    val_str = str(m_info.get(src_k) or "").strip()
                    if val_str:
                        for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                            try:
                                meta[dst_k] = datetime.strptime(val_str, fmt).date()
                                break
                            except ValueError:
                                continue

                inferred_num = str(meta.get("doc_number", "")).strip().lower()
                if not inferred_num:
                    continue
                if inferred_num in existing_nums:
                    if item_id:
                        qualified_num = f"{meta.get('doc_number', 'VBPL')} (VBPL-{item_id})"
                        if qualified_num.lower() in existing_nums:
                            continue
                        meta["doc_number"] = qualified_num
                        inferred_num = qualified_num.lower()
                    else:
                        continue

                existing_nums.add(inferred_num)
                meta["raw_text"] = clean_text
                collected.append(meta)

            current_offset += max(1, rows_consumed)
        except Exception as exc:
            logger.debug("Nguồn HuggingFace vbpl.vn mirror (th1nhng0) không phản hồi: %s", exc)
            break

    _update_checkpoint_hf_progress(current_offset, newly_visited_hf)

    if len(collected) >= max_docs:
        return collected

    # 2. Nguồn bổ trợ: undertheseanlp/UTS_VLC (split=2026) & kiil-lab/vietnamese-law-corpus
    secondary_candidates = [
        ("undertheseanlp/UTS_VLC", "default", "2026"),
        ("kiil-lab/vietnamese-law-corpus", "default", "train"),
        ("YuITC/Vietnamese-Legal-Documents", "default", "train"),
    ]
    for ds_name, cfg, split in secondary_candidates:
        encoded_ds = urllib.parse.quote(ds_name, safe="")
        api_url = (
            f"https://datasets-server.huggingface.co/rows?"
            f"dataset={encoded_ds}&config={cfg}&split={split}&offset={max(0, offset)}&length={fetch_len}"
        )
        try:
            raw_json = fetch_url_content(api_url, timeout=15)
            payload = json.loads(raw_json)
            rows = payload.get("rows", [])
            for idx, r_wrap in enumerate(rows):
                if len(collected) >= max_docs:
                    break
                row = r_wrap.get("row", {})
                raw_text = str(
                    row.get("content")
                    or row.get("text")
                    or row.get("noi_dung")
                    or row.get("full_text")
                    or row.get("document")
                    or ""
                ).strip()
                title = str(
                    row.get("title")
                    or row.get("ten_van_ban")
                    or row.get("name")
                    or row.get("doc_title")
                    or ""
                ).strip()
                doc_num = str(
                    row.get("doc_number")
                    or row.get("so_hieu")
                    or row.get("so_ky_hieu")
                    or row.get("number")
                    or row.get("id")
                    or ""
                ).strip()

                if not raw_text or not has_structured_legal_content(raw_text):
                    continue
                if not title:
                    first_lines = [ln.strip() for ln in raw_text.splitlines() if len(ln.strip()) > 10]
                    title = first_lines[0][:220] if first_lines else f"Văn bản quy phạm pháp luật {doc_num}"

                meta = infer_doc_metadata_from_text(
                    title=title,
                    raw_text=raw_text,
                    fallback_number=doc_num or f"VBQPPL-{offset + idx + 1}",
                    source_url=str(row.get("url") or row.get("source_url") or "https://vbpl.vn"),
                )
                inferred_num = str(meta.get("doc_number", "")).strip().lower()
                if not inferred_num or inferred_num in existing_nums:
                    continue

                existing_nums.add(inferred_num)
                meta["raw_text"] = raw_text
                collected.append(meta)

            if len(collected) >= max_docs:
                break
        except Exception as exc:
            logger.debug("Nguồn HuggingFace %s không phản hồi: %s", ds_name, exc)

    return collected


def crawl_single_url(url: str) -> List[Dict[str, Any]]:
    """
    Tải và bóc tách tự động một văn bản pháp luật từ một đường dẫn URL bất kỳ:
    - Hỗ trợ cả trang HTML toàn văn, trang đính kèm file PDF scan ảnh (OCR), PDF chữ hoặc file Word (.docx/.doc),
      hoặc đường dẫn trực tiếp tới file .pdf/.docx/.doc.
    """
    logger.info("Đang tải văn bản từ URL: %s", url)
    lower_url = url.lower().split("?")[0]
    if lower_url.endswith((".pdf", ".docx", ".doc")):
        raw_bytes = fetch_attachment_bytes(url, timeout=30)
        clean_text = extract_text_from_attachment_bytes(raw_bytes, url)
        first_lines = [ln.strip() for ln in clean_text.splitlines() if len(ln.strip()) > 10]
        title = first_lines[0][:220] if first_lines else "Văn bản pháp luật từ tệp PDF/Word"
    else:
        page_html = fetch_url_content(url)
        title_match = re.search(r"<title>(.*?)</title>", page_html, re.IGNORECASE | re.DOTALL)
        title = html.unescape(title_match.group(1)).strip() if title_match else "Văn bản pháp luật"
        title = re.sub(r"\s+", " ", title)

        clean_text = html_to_clean_text(page_html)
        if not has_structured_legal_content(clean_text):
            extracted_att = try_extract_text_from_vbpl_attachments(page_html=page_html)
            if extracted_att:
                clean_text = extracted_att

    meta = infer_doc_metadata_from_text(
        title=title,
        raw_text=clean_text,
        fallback_number=f"AUTO-{int(datetime.now().timestamp())}",
        source_url=url,
    )
    meta["raw_text"] = clean_text
    return [meta]


async def ingest_documents_batch(
    docs: List[Dict[str, Any]],
    log_callback: Optional[Callable[[str], None]] = None,
    current_page: int = 1,
    target_batch_size: int = 3,
) -> Dict[str, int]:
    """
    Đưa danh sách văn bản mới thu thập qua parser.py, sinh vector BAAI/bge-m3 và lưu vào PostgreSQL.
    Tự động kết hợp 3 nguồn:
    1. Văn bản mới cào trực tiếp từ vbpl.vn.
    2. Kho hàng đợi mở rộng đa lĩnh vực (EXPANSION_DOCUMENTS_QUEUE).
    3. Luồng dữ liệu trực tuyến từ HuggingFace Vietnamese Legal Corpus API.
    Đảm bảo mỗi chu kỳ quét đều nạp thêm văn bản pháp luật mới vào hệ thống.
    """
    from scripts.corpus_expansion import get_expansion_candidates

    embedder = get_embedder()
    conn = await asyncpg.connect(dsn=DATABASE_URL)
    ingested_docs = 0
    ingested_clauses = 0

    def _emit_log(msg: str) -> None:
        if log_callback:
            log_callback(msg)
        else:
            logger.info(msg)

    try:
        await ensure_tvpl_schema_columns(conn)
        existing_rows = await conn.fetch("SELECT doc_number FROM legal_documents;")
        existing_doc_numbers: Set[str] = {
            str(r["doc_number"]).strip().lower() for r in existing_rows
        }

        # 1. Lọc chỉ giữ các văn bản từ vbpl.vn chưa từng có trong DB
        candidate_docs: List[Dict[str, Any]] = []
        seen_in_batch: Set[str] = set()
        for d in docs:
            d_num = str(d.get("doc_number", "")).strip().lower()
            if d_num and d_num not in existing_doc_numbers and d_num not in seen_in_batch:
                candidate_docs.append(d)
                seen_in_batch.add(d_num)

        # 2. Nếu vẫn cần thêm văn bản mới, kéo trực tiếp từ bản sao CSDL vbpl.vn trên HuggingFace theo con trỏ hf_offset
        if len(candidate_docs) < target_batch_size:
            needed = target_batch_size - len(candidate_docs)
            ckpt = load_checkpoint(current_page)
            hf_offset = max(
                int(ckpt.get("hf_offset", 0)),
                (current_page - 1) * 20,
                len(ckpt.get("visited_item_ids", [])),
            )
            hf_docs = await asyncio.to_thread(
                fetch_from_huggingface_api,
                needed,
                hf_offset,
                existing_doc_numbers | seen_in_batch,
            )
            for hf_d in hf_docs:
                hf_num = str(hf_d.get("doc_number", "")).strip().lower()
                if hf_num and hf_num not in existing_doc_numbers and hf_num not in seen_in_batch:
                    candidate_docs.append(hf_d)
                    seen_in_batch.add(hf_num)
                    if len(candidate_docs) >= target_batch_size:
                        break

        # 3. Nếu chưa đủ số lượng mục tiêu trong chu kỳ (do vbpl.vn trả về văn bản scan PDF hoặc nghẽn mạng),
        # lấy tiếp từ kho mở rộng đa lĩnh vực (get_expansion_candidates)
        if len(candidate_docs) < target_batch_size:
            needed = target_batch_size - len(candidate_docs)
            extra_docs = get_expansion_candidates(
                existing_doc_numbers | seen_in_batch,
                count=needed,
            )
            for exp_doc in extra_docs:
                exp_num = str(exp_doc["doc_number"]).strip().lower()
                if exp_num not in existing_doc_numbers and exp_num not in seen_in_batch:
                    candidate_docs.append(dict(exp_doc))
                    seen_in_batch.add(exp_num)
                    if len(candidate_docs) >= target_batch_size:
                        break

        if not candidate_docs:
            _emit_log("Đang chuyển tiếp sang trang danh mục kế tiếp để tìm văn bản mới.")
            return {"documents_ingested": 0, "clauses_ingested": 0}

        for doc_item in candidate_docs:
            try:
                raw_text = str(doc_item.get("raw_text", "")).strip()
                clean_ib = normalize_issuing_body(
                    str(doc_item.get("issuing_body") or ""),
                    doc_type=str(doc_item.get("doc_type") or ""),
                    doc_number=str(doc_item.get("doc_number") or ""),
                    title=str(doc_item.get("title") or ""),
                    content_head=raw_text[:1000],
                )
                doc_number = normalize_doc_number(
                    str(doc_item["doc_number"]),
                    normalized_issuing_body=clean_ib,
                )[:100]
                doc_item["issuing_body"] = clean_ib
                doc_item["doc_number"] = doc_number
                if not doc_item.get("signer_name"):
                    doc_item["signer_name"] = doc_item.get("signer_title") or clean_ib
                doc_item["summary"] = (
                    f"{str(doc_item.get('title') or '').strip()} thuộc lĩnh vực "
                    f"{str(doc_item.get('field_sector') or 'Tổng hợp').strip()} do {clean_ib} ban hành."
                )
                parsed_clauses = parse_legal_document_text(
                    raw_document_text=raw_text,
                    doc_number=doc_number,
                )
                if not parsed_clauses:
                    continue

                # Giữ nguyên toàn văn 100% các Điều/Khoản của văn bản (không cắt ở 150 khoản),
                # mã hóa vector BAAI/bge-m3 theo từng lô 32 khoản để bảo vệ bộ nhớ CPU.
                texts_for_embed = [
                    f"{doc_item['title']} ({doc_number}) - Lĩnh vực {doc_item['field_sector']} - "
                    f"Điều {c.article_number}. {c.article_title} - Khoản {c.clause_number}: {c.content_raw[:2500]}"
                    for c in parsed_clauses
                ]
                embeddings: List[List[float]] = []
                for chunk_start in range(0, len(texts_for_embed), 32):
                    chunk_texts = texts_for_embed[chunk_start : chunk_start + 32]
                    chunk_vecs = await asyncio.to_thread(embedder.encode_batch, chunk_texts)
                    embeddings.extend(chunk_vecs)

                async with conn.transaction():
                    await insert_document_and_clauses(conn, doc_item, parsed_clauses, embeddings)

                existing_doc_numbers.add(doc_number.lower())
                ingested_docs += 1
                ingested_clauses += len(parsed_clauses)
                _emit_log(
                    f"Đã nạp mới [{doc_number}] {doc_item['title']} (+{len(parsed_clauses)} điều khoản toàn văn)."
                )
            except Exception as doc_exc:
                logger.warning(
                    "Bỏ qua văn bản [%s] do lỗi dữ liệu khi lưu: %s",
                    doc_item.get("doc_number"),
                    doc_exc,
                )
                continue
    finally:
        await conn.close()

    return {
        "documents_ingested": ingested_docs,
        "clauses_ingested": ingested_clauses,
    }


CHECKPOINT_FILE = BACKEND_ROOT / "data" / "ingest_checkpoint.json"


def load_checkpoint(default_start_page: int = 1) -> Dict[str, Any]:
    """Đọc trạng thái trang đã cào gần nhất, danh sách ItemID đã quét và hàng đợi ItemID chờ quét."""
    if CHECKPOINT_FILE.exists():
        try:
            data = json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8"))
            if "visited_item_ids" not in data:
                data["visited_item_ids"] = []
            if "queued_item_ids" not in data:
                data["queued_item_ids"] = []
            if "hf_offset" not in data:
                data["hf_offset"] = max(
                    (int(data.get("next_page", default_start_page)) - 1) * 20,
                    len(data["visited_item_ids"]),
                )
            return data
        except Exception:
            pass
    return {
        "next_page": default_start_page,
        "hf_offset": 0,
        "total_docs_ingested": 0,
        "total_clauses_ingested": 0,
        "visited_item_ids": [],
        "queued_item_ids": [],
    }


def _update_checkpoint_queue(
    queued_ids: List[str],
    next_page_hint: Optional[int] = None,
) -> None:
    """Cập nhật danh sách hàng đợi ItemID thật phát hiện từ vbpl.vn và gợi ý trang kế tiếp."""
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    current = load_checkpoint(1)
    current["queued_item_ids"] = queued_ids[:500]
    if next_page_hint is not None and next_page_hint > int(current.get("next_page", 1)):
        current["next_page"] = next_page_hint
    CHECKPOINT_FILE.write_text(
        json.dumps(current, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _update_checkpoint_hf_progress(
    new_hf_offset: int,
    newly_visited_ids: Optional[List[str]] = None,
) -> None:
    """Cập nhật con trỏ vị trí đọc trên bản sao CSDL vbpl.vn (HuggingFace) để không bao giờ quét trùng."""
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    current = load_checkpoint(1)
    visited = list(current.get("visited_item_ids", []))
    for vid in newly_visited_ids or []:
        if vid not in visited:
            visited.append(vid)
    current["visited_item_ids"] = visited[-8000:]
    current["hf_offset"] = max(int(current.get("hf_offset", 0)), int(new_hf_offset))
    CHECKPOINT_FILE.write_text(
        json.dumps(current, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def save_checkpoint(
    next_page: int,
    added_docs: int,
    added_clauses: int,
    newly_visited_ids: Optional[List[str]] = None,
) -> None:
    """Lưu lại tiến độ trang đã cào và danh sách ItemID đã kiểm tra vào backend/data/ingest_checkpoint.json."""
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    current = load_checkpoint(next_page)
    visited = list(current.get("visited_item_ids", []))
    for vid in newly_visited_ids or []:
        if vid not in visited:
            visited.append(vid)

    visited_set = set(visited)
    queued = [qid for qid in current.get("queued_item_ids", []) if qid not in visited_set]
    hf_offset = max(
        int(current.get("hf_offset", 0)),
        (next_page - 1) * 20,
        len(visited),
    )

    updated = {
        "next_page": next_page,
        "hf_offset": hf_offset,
        "total_docs_ingested": int(current.get("total_docs_ingested", 0)) + added_docs,
        "total_clauses_ingested": int(current.get("total_clauses_ingested", 0)) + added_clauses,
        "visited_item_ids": visited[-8000:],
        "queued_item_ids": queued[:500],
        "updated_at": datetime.now().isoformat(),
    }
    CHECKPOINT_FILE.write_text(
        json.dumps(updated, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


async def run_pipeline(
    source: str,
    max_docs: int,
    custom_url: Optional[str],
    daemon: bool,
    interval_seconds: int,
    keyword: str = "",
    start_page: int = 1,
    num_pages: int = 1,
) -> None:
    checkpoint = load_checkpoint(start_page)
    current_page = start_page if start_page > 1 else int(checkpoint.get("next_page", 1))

    while True:
        checkpoint = load_checkpoint(current_page)
        visited_set = set(checkpoint.get("visited_item_ids", []))
        newly_visited: List[str] = []

        logger.info(
            "=== BẮT ĐẦU CHU KỲ THU THẬP & NẠP DỮ LIỆU TỰ ĐỘNG (source=%s, page=%d, keyword='%s') ===",
            source,
            current_page,
            keyword,
        )
        if custom_url:
            docs = await asyncio.to_thread(crawl_single_url, custom_url)
        elif source == "hf":
            docs = await asyncio.to_thread(fetch_from_huggingface_api, max_docs)
        else:
            docs, newly_visited = await asyncio.to_thread(
                crawl_from_vbpl,
                max_docs,
                keyword,
                current_page,
                num_pages,
                visited_set,
            )

        stats = await ingest_documents_batch(
            docs,
            current_page=current_page,
            target_batch_size=max_docs,
        )
        latest_ckpt = load_checkpoint(current_page)
        current_page = max(
            current_page + num_pages,
            int(latest_ckpt.get("next_page", current_page + num_pages)),
        )
        if source == "vbpl" and not custom_url and not keyword:
            save_checkpoint(
                next_page=current_page,
                added_docs=stats["documents_ingested"],
                added_clauses=stats["clauses_ingested"],
                newly_visited_ids=newly_visited,
            )

        logger.info(
            "=== KẾT THÚC CHU KỲ: Đã nạp %d văn bản (%d điều khoản) | Trang kế tiếp được lưu vào Checkpoint: Page=%d ===",
            stats["documents_ingested"],
            stats["clauses_ingested"],
            current_page,
        )

        if not daemon:
            break
        logger.info(
            "Đang chờ %d giây trước khi tự động quét tiếp trang Page=%d...",
            interval_seconds,
            current_page,
        )
        await asyncio.sleep(interval_seconds)


if __name__ == "__main__":
    arg_parser = argparse.ArgumentParser(
        description="Hệ thống tự động thu thập và đồng bộ liên tục văn bản pháp luật từ vbpl.vn & HuggingFace"
    )
    arg_parser.add_argument(
        "--source",
        choices=["vbpl", "hf"],
        default="vbpl",
        help="Nguồn dữ liệu tự động: 'vbpl' (CSDL Quốc gia vbpl.vn) hoặc 'hf' (HuggingFace Legal Corpus)",
    )
    arg_parser.add_argument(
        "--url",
        default=None,
        help="Tùy chọn: Đường dẫn URL trực tiếp của một trang văn bản pháp luật cần cào tự động",
    )
    arg_parser.add_argument(
        "--keyword",
        default="",
        help="Tùy chọn: Từ khóa tìm kiếm trên API vbpl.vn (ví dụ: 'lao động', 'hôn nhân', 'đất đai', 'hình sự')",
    )
    arg_parser.add_argument(
        "--page",
        type=int,
        default=1,
        help="Trang bắt đầu quét trên API tìm kiếm của vbpl.vn (mặc định: 1)",
    )
    arg_parser.add_argument(
        "--pages",
        type=int,
        default=1,
        help="Số trang liên tiếp cần quét trên mỗi chu kỳ (mặc định: 1)",
    )
    arg_parser.add_argument(
        "--max-docs",
        type=int,
        default=5,
        help="Số lượng văn bản tối đa nạp trong mỗi chu kỳ",
    )
    arg_parser.add_argument(
        "--daemon",
        action="store_true",
        help="Chạy ngầm liên tục theo chu kỳ, tự động tăng số trang Page để quét toàn bộ kho vbpl.vn",
    )
    arg_parser.add_argument(
        "--interval",
        type=int,
        default=600,
        help="Khoảng thời gian (giây) giữa mỗi chu kỳ quét khi bật --daemon (mặc định: 600s = 10 phút)",
    )
    parsed_args = arg_parser.parse_args()

    asyncio.run(
        run_pipeline(
            source=parsed_args.source,
            max_docs=parsed_args.max_docs,
            custom_url=parsed_args.url,
            daemon=parsed_args.daemon,
            interval_seconds=parsed_args.interval,
            keyword=parsed_args.keyword,
            start_page=parsed_args.page,
            num_pages=parsed_args.pages,
        )
    )
