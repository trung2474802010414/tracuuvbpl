"""
Bộ bóc tách văn bản & Nhận dạng Quang học (PDF / Scanned PDF OCR / Word .DOCX / .DOC Extractor)
dành cho các văn bản quy phạm pháp luật trên CSDL Quốc gia (vbpl.vn) chỉ có tệp đính kèm hoặc bản scan dấu đỏ.

Cơ chế hoạt động 3 lớp:
1. Tự động phát hiện link file đính kèm (`.pdf`, `.docx`, `.doc`) từ mã nguồn trang `vbpq-toanvan.aspx` và `vbpq-thuoctinh.aspx`
   (bao gồm hàm `javascript:downloadfile(...)`, `/FileData/TW/Lists/vbpq/Attachments/...` và `pActiontkeFile.aspx`).
2. Với file PDF:
   - Nếu trang PDF có lớp chữ điện tử (Digital PDF): Bóc tách tức thời qua `PyMuPDF (fitz)` / `pypdf`.
   - Nếu trang PDF là ảnh chụp/scan dấu đỏ (Scanned Image PDF): Tự động kết xuất trang PDF ra ảnh độ phân giải 200 DPI
     bằng `PyMuPDF` và quét nhận dạng chữ (OCR) bằng `RapidOCR (ONNXRuntime)` ngay trên CPU.
3. Với file Word (`.docx` / `.doc`):
   - File `.docx`: Bóc tách toàn bộ đoạn văn và bảng biểu qua `python-docx`.
   - File `.doc` (Word 97-2003 OLE2): Trích xuất luồng chuỗi Unicode UTF-16LE / CP1258 tiếng Việt.
"""

from __future__ import annotations

import gzip
import io
import logging
import re
import ssl
import urllib.parse
import urllib.request
from typing import Any, List, Optional

logger = logging.getLogger("smart_legal.ocr")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

_ocr_engine: Any = None


def _get_ocr_engine() -> Any:
    """Khởi tạo Singleton cho bộ nhận dạng chữ quang học RapidOCR (ONNXRuntime)."""
    global _ocr_engine
    if _ocr_engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR

            _ocr_engine = RapidOCR()
            logger.info("Đã khởi tạo thành công bộ nhận dạng ảnh scan PDF (RapidOCR ONNXRuntime).")
        except Exception as exc:
            logger.warning("Không thể khởi tạo RapidOCR: %s", exc)
            _ocr_engine = False
    return _ocr_engine if _ocr_engine is not False else None


def extract_vbpl_attachment_urls(page_html: str, item_id: str = "") -> List[str]:
    """
    Tìm tất cả đường dẫn tải file đính kèm (.pdf, .docx, .doc) trong mã HTML của trang vbpl.vn.
    Hỗ trợ cả cú pháp `javascript:downloadfile('...', '...')` và thẻ `<a>`, `<iframe>`, `<embed>`.
    """
    candidates: List[str] = []

    def _add_candidate(raw_path: str) -> None:
        path = raw_path.strip().replace("\\", "/")
        if not path or path.startswith("javascript:"):
            return
        if path.startswith("http://") or path.startswith("https://"):
            full_url = path
        elif path.startswith("/"):
            full_url = f"https://vbpl.vn{path}"
        else:
            full_url = f"https://vbpl.vn/{path}"

        if full_url not in candidates:
            candidates.append(full_url)

        # Trên vbpl.vn, nhiều file trong /FileData/ hoặc /Lists/vbpq/Attachments/ được tải qua cổng pActiontkeFile.aspx
        if "/FileData/" in path or "/Attachments/" in path:
            rel_path = path.split("vbpl.vn")[-1] if "vbpl.vn" in path else path
            action_url = (
                "https://vbpl.vn/VBQPPL_UserControls/Publishing_22/pActiontkeFile.aspx?"
                f"urlfile={urllib.parse.quote(rel_path)}"
            )
            if action_url not in candidates:
                candidates.append(action_url)

    # 1. Bắt hàm javascript:downloadfile(...) trên vbpl.vn (hỗ trợ 1, 2 hoặc nhiều tham số)
    for match in re.finditer(
        r"downloadfile\s*\(([^)]+)\)",
        page_html,
        re.IGNORECASE,
    ):
        args_str = match.group(1)
        for arg_m in re.finditer(r"['\"]([^'\"]+\.(?:pdf|docx|doc)[^'\"]*)['\"]", args_str, re.IGNORECASE):
            val = arg_m.group(1).strip()
            if "/" in val:
                _add_candidate(val)

    # 2. Bắt các đường dẫn trực tiếp tới thư mục Attachments hoặc kết thúc bằng .pdf / .docx / .doc
    for match in re.finditer(
        r"""['"]((?:https?://[^'"]+|/[A-Za-z0-9_\-\./%]+)\.(?:pdf|docx|doc)(?:\?[^'"]*)?)['"]""",
        page_html,
        re.IGNORECASE,
    ):
        _add_candidate(match.group(1))

    # 3. Bắt mọi đường dẫn /FileData/.../Attachments/... trong mã nguồn trang
    for match in re.finditer(
        r"""(['"])((?:/FileData)?/[A-Za-z0-9_]+/Lists/vbpq/Attachments/\d+/[^'"]+)\1""",
        page_html,
        re.IGNORECASE,
    ):
        _add_candidate(match.group(2))

    return candidates


def fetch_attachment_bytes(url: str, timeout: int = 25) -> bytes:
    """Tải nội dung nhị phân (binary bytes) của tệp PDF/Word từ máy chủ vbpl.vn."""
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
            "Accept": "application/pdf,application/msword,application/octet-stream,*/*;q=0.8",
            "Referer": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx",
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
        return raw_bytes


def normalize_ocr_legal_text(raw_text: str) -> str:
    """
    Chuẩn hóa văn bản sau khi bóc tách từ PDF hoặc quét OCR để bộ parser.py
    nhận diện chính xác cấu trúc `Chương -> Điều -> Khoản`.
    """
    if not raw_text:
        return ""

    # Sửa một số lỗi nhận dạng OCR phổ biến trên văn bản pháp luật tiếng Việt
    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(
        r"(?m)^\s*(?:Điệu|Điểu|Đlều|Diều|ĐIỀU|Dieu|DIEU)\s+(\d+)\s*[\.\:\-]?\s*",
        r"Điều \1. ",
        cleaned,
    )
    cleaned = re.sub(
        r"(?m)^\s*(?:CHƯƠNG|Chuong|CHUONG)\s+([IVXLCDM0-9]+)\b",
        r"Chương \1",
        cleaned,
        flags=re.IGNORECASE,
    )

    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    non_empty = [ln for ln in lines if ln]
    return "\n".join(non_empty)


def extract_text_from_pdf_bytes(pdf_bytes: bytes, max_ocr_pages: int = 60) -> str:
    """
    Bóc tách văn bản từ tệp PDF:
    1. Thử trích xuất trực tiếp lớp văn bản điện tử (Digital Text Layer) bằng PyMuPDF hoặc pypdf.
    2. Với những trang PDF là ảnh chụp/scan (không có lớp chữ điện tử), tự động kết xuất trang PDF
       thành ảnh 200 DPI và chạy nhận dạng chữ quang học (RapidOCR) để chuyển hóa thành văn bản.
    """
    page_texts: List[str] = []

    # Ưu tiên PyMuPDF vì vừa đọc được chữ vừa render được ảnh để chạy OCR
    try:
        try:
            import pymupdf
        except ImportError:
            import fitz as pymupdf  # type: ignore[no-redef]

        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        ocr_pages_count = 0

        for page_idx in range(len(doc)):
            page = doc.load_page(page_idx)
            direct_text = (page.get_text("text") or "").strip()

            # Nếu trang có lớp chữ điện tử rõ ràng (>= 60 ký tự)
            if len(direct_text) >= 60:
                page_texts.append(direct_text)
                continue

            # Nếu trang là ảnh scan (ít hơn 60 ký tự chữ điện tử), chạy OCR
            if ocr_pages_count >= max_ocr_pages:
                continue

            ocr_engine = _get_ocr_engine()
            if ocr_engine is not None:
                try:
                    pix = page.get_pixmap(dpi=200, alpha=False)
                    png_bytes = pix.tobytes("png")
                    ocr_result, _ = ocr_engine(png_bytes)
                    if ocr_result:
                        ocr_lines = [str(item[1]).strip() for item in ocr_result if len(item) >= 2 and str(item[1]).strip()]
                        if ocr_lines:
                            page_texts.append("\n".join(ocr_lines))
                            ocr_pages_count += 1
                except Exception as ocr_exc:
                    logger.debug("Lỗi OCR trên trang PDF %d: %s", page_idx + 1, ocr_exc)

        doc.close()
        if page_texts:
            return normalize_ocr_legal_text("\n\n".join(page_texts))
    except Exception as fitz_exc:
        logger.debug("PyMuPDF không đọc được luồng PDF, chuyển sang pypdf: %s", fitz_exc)

    # Fallback sang pypdf nếu PyMuPDF gặp lỗi
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(pdf_bytes))
        for page in reader.pages:
            t = (page.extract_text() or "").strip()
            if t:
                page_texts.append(t)
    except Exception as pypdf_exc:
        logger.debug("pypdf không thể đọc PDF: %s", pypdf_exc)

    return normalize_ocr_legal_text("\n\n".join(page_texts))


def extract_text_from_docx_bytes(docx_bytes: bytes) -> str:
    """Bóc tách toàn văn từ tệp Word .docx bằng python-docx."""
    try:
        import docx

        document = docx.Document(io.BytesIO(docx_bytes))
        chunks: List[str] = []
        for para in document.paragraphs:
            t = para.text.strip()
            if t:
                chunks.append(t)
        for table in document.tables:
            for row in table.rows:
                row_cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if row_cells:
                    chunks.append(" ".join(row_cells))
        return normalize_ocr_legal_text("\n".join(chunks))
    except Exception as exc:
        logger.debug("Không thể đọc tệp .docx: %s", exc)
        return ""


def extract_text_from_legacy_doc_bytes(doc_bytes: bytes) -> str:
    """Bóc tách chuỗi văn bản tiếng Việt từ tệp Word 97-2003 (.doc OLE2) nhị phân."""
    chunks: List[str] = []
    # Thử giải mã các đoạn UTF-16LE liên tiếp (chuẩn lưu trữ Unicode trong Word 97-2003)
    try:
        utf16_text = doc_bytes.decode("utf-16le", errors="ignore")
        for seg in re.findall(r"[\w\s\.,;:\-\(\)\/\"'ĐđÀ-ỹ]{25,}", utf16_text):
            cleaned_seg = re.sub(r"\s+", " ", seg).strip()
            if len(cleaned_seg) >= 25:
                chunks.append(cleaned_seg)
    except Exception:
        pass

    combined = "\n".join(chunks)
    from app.parser import has_structured_legal_content

    if has_structured_legal_content(combined):
        return normalize_ocr_legal_text(combined)
    return ""


def extract_text_from_attachment_bytes(raw_bytes: bytes, url_or_filename: str = "") -> str:
    """
    Tự động nhận diện định dạng tệp đính kèm (PDF chữ, PDF scan ảnh, Word .docx, Word .doc)
    dựa trên Magic Bytes và đuôi file, sau đó chuyển hóa thành văn bản pháp luật sạch.
    """
    if not raw_bytes or len(raw_bytes) < 64:
        return ""

    lower_name = url_or_filename.lower()

    # 1. Kiểm tra Magic Bytes của PDF (%PDF-)
    if raw_bytes[:5] == b"%PDF-" or ".pdf" in lower_name:
        return extract_text_from_pdf_bytes(raw_bytes)

    # 2. Kiểm tra Magic Bytes của ZIP/DOCX (PK\x03\x04)
    if raw_bytes[:4] == b"PK\x03\x04" or ".docx" in lower_name:
        return extract_text_from_docx_bytes(raw_bytes)

    # 3. Kiểm tra Magic Bytes của Word 97-2003 OLE2 (\xD0\xCF\x11\xE0)
    if raw_bytes[:4] == b"\xd0\xcf\x11\xe0" or ".doc" in lower_name:
        return extract_text_from_legacy_doc_bytes(raw_bytes)

    return ""


def try_extract_text_from_vbpl_attachments(
    page_html: str,
    props_html: str = "",
    item_id: str = "",
) -> Optional[str]:
    """
    Khi trang `vbpq-toanvan.aspx` trên vbpl.vn không có nội dung HTML mà chỉ đính kèm file PDF scan hoặc Word:
    1. Quét tìm toàn bộ link file đính kèm trong `page_html` và `props_html`.
    2. Tải file đính kèm về bộ nhớ đệm.
    3. Chạy bộ bóc tách PDF / RapidOCR / Word để chuyển hóa thành văn bản có cấu trúc `Điều / Khoản`.
    """
    combined_html = f"{page_html}\n{props_html}"
    attachment_urls = extract_vbpl_attachment_urls(combined_html, item_id=item_id)
    if not attachment_urls:
        return None

    for att_url in attachment_urls[:4]:
        try:
            logger.info("Đang tải và quét OCR/PDF tệp đính kèm từ vbpl.vn: %s", att_url)
            raw_bytes = fetch_attachment_bytes(att_url, timeout=25)
            extracted_text = extract_text_from_attachment_bytes(raw_bytes, att_url)
            from app.parser import has_structured_legal_content

            if extracted_text and has_structured_legal_content(extracted_text):
                logger.info(
                    "Đã chuyển hóa thành công tệp đính kèm (%s) thành văn bản (%d ký tự)!",
                    att_url,
                    len(extracted_text),
                )
                return extracted_text
        except Exception as exc:
            logger.debug("Không thể tải hoặc quét tệp đính kèm %s: %s", att_url, exc)

    return None
