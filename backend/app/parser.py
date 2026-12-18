"""Bộ phân tích văn bản pháp luật tiếng Việt (Chương -> Điều -> Khoản) & gắn thẻ dẫn chiếu chéo."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class ParsedClause:
    """Đại diện một Khoản đã được bóc tách từ văn bản luật thô."""

    chapter_number: str
    chapter_title: str
    article_number: int
    article_title: str
    clause_number: int
    content_raw: str
    content_html: str
    previous_version_text: Optional[str] = None


# Regex nhận diện dòng tiêu đề Chương hoặc Phần: "Chương I. NHỮNG QUY ĐỊNH CHUNG" hoặc "PHẦN THỨ NHẤT"
CHAPTER_HEADER_RE = re.compile(
    r"^\s*(?:CHƯƠNG|PHẦN)\s+([IVXLCDM0-9]+)(?:[\.\:\-\s]+([^\n]+))?\s*$",
    re.IGNORECASE | re.MULTILINE,
)

# Regex nhận diện dòng tiêu đề Điều: "Điều 20. Loại hợp đồng lao động" hoặc "Điều I."
ARTICLE_HEADER_RE = re.compile(
    r"^\s*Điều\s+(\d{1,4}|[IVXLCDM]{1,6})[\.\:\-\s]*([^\n]*?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)

# Regex dự phòng cho Thông tư / Quyết định / Chỉ thị / Nghị quyết chia theo "Mục I, Mục 1" hoặc số La Mã "I. QUY ĐỊNH CHUNG"
SECTION_FALLBACK_HEADER_RE = re.compile(
    r"^\s*(?:Mục\s+([IVXLCDM0-9]{1,6})[\.\:\-\s]*([^\n]*)|([IVXLCDM]{1,4})\.\s+([^\n]{3,160}))\s*$",
    re.IGNORECASE | re.MULTILINE,
)

# Regex nhận diện từng Khoản trong một Điều: "1. Hợp đồng lao động phải..."
CLAUSE_SPLIT_RE = re.compile(
    r"(?:^|\n)\s*(\d{1,3})\.\s+",
)

ROMAN_TO_INT_MAP: Dict[str, int] = {
    "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5,
    "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10,
    "XI": 11, "XII": 12, "XIII": 13, "XIV": 14, "XV": 15,
    "XVI": 16, "XVII": 17, "XVIII": 18, "XIX": 19, "XX": 20,
}


def _parse_int_or_roman(token: str, default_val: int = 1) -> int:
    cleaned = token.strip().upper()
    if cleaned.isdigit():
        return max(1, min(9999, int(cleaned)))
    return ROMAN_TO_INT_MAP.get(cleaned, max(1, min(9999, default_val)))


def has_structured_legal_content(raw_text: str) -> bool:
    """
    Kiểm tra văn bản từ vbpl.vn có chứa nội dung quy phạm pháp luật hợp lệ hay không:
    Chấp nhận cả văn bản chia theo Điều (Luật, Nghị định, Thông tư mới) lẫn văn bản
    chia theo Mục / Phần / Số La Mã I., II. / Khoản 1., 2. (Thông tư, Quyết định, Chỉ thị, Nghị quyết).
    """
    cleaned = (raw_text or "").strip()
    if len(cleaned) < 120:
        return False
    if re.search(r"\bĐiều\s+(?:\d+|[IVXLCDM]+)\b", cleaned, re.IGNORECASE):
        return True
    if re.search(r"(?:^|\n)\s*(?:CHƯƠNG|PHẦN|MỤC)\s+(?:\d+|[IVXLCDM]+)\b", cleaned, re.IGNORECASE):
        return True
    if re.search(r"(?:^|\n)\s*[IVXLCDM]{1,4}\.\s+\S+", cleaned):
        return True
    if re.search(r"(?:^|\n)\s*1\.\s+\S+", cleaned) and re.search(r"(?:^|\n)\s*2\.\s+\S+", cleaned):
        return True
    if re.search(r"\b(?:QUYẾT\s+ĐỊNH|NGHỊ\s+QUYẾT|THÔNG\s+TƯ|CHỈ\s+THỊ|NGHỊ\s+ĐỊNH|PHÁP\s+LỆNH)\b", cleaned, re.IGNORECASE) and len(cleaned) >= 250:
        return True
    return False

# Bảng ánh xạ tên văn bản hoặc số hiệu xuất hiện ngay sau cụm dẫn chiếu
KNOWN_DOC_ALIASES: Dict[str, str] = {
    "45/2019/qh14": "45/2019/QH14",
    "bộ luật lao động": "45/2019/QH14",
    "168/2024/nđ-cp": "168/2024/NĐ-CP",
    "nghị định 168/2024/nđ-cp": "168/2024/NĐ-CP",
    "nghị định số 168/2024/nđ-cp": "168/2024/NĐ-CP",
    "nghị định 168": "168/2024/NĐ-CP",
    "52/2014/qh13": "52/2014/QH13",
    "luật hôn nhân và gia đình": "52/2014/QH13",
    "82/2020/nđ-cp": "82/2020/NĐ-CP",
    "nghị định 82/2020/nđ-cp": "82/2020/NĐ-CP",
    "100/2015/qh13": "100/2015/QH13",
    "bộ luật hình sự": "100/2015/QH13",
    "91/2015/qh13": "91/2015/QH13",
    "bộ luật dân sự": "91/2015/QH13",
    "31/2024/qh15": "31/2024/QH15",
    "luật đất đai": "31/2024/QH15",
    "73/2021/qh14": "73/2021/QH14",
    "luật phòng, chống ma túy": "73/2021/QH14",
    "144/2021/nđ-cp": "144/2021/NĐ-CP",
    "nghị định 144/2021/nđ-cp": "144/2021/NĐ-CP",
}

# Regex 1: Cụm "khoản X Điều Y [của Bộ luật này / Nghị định 168/2024/NĐ-CP ...]"
CROSS_REF_CLAUSE_ARTICLE_RE = re.compile(
    r"\b([Kk]hoản\s+(\d+)\s+Điều\s+(\d+))"
    r"(?:\s+(?:của\s+)?(Bộ\s+luật\s+Lao\s+động|Nghị\s+định\s+(?:số\s+)?168/2024/NĐ-CP|45/2019/QH14|168/2024/NĐ-CP))?",
    re.UNICODE,
)

# Regex 2: Cụm "khoản X và khoản Y Điều Z" hoặc "các khoản X, Y Điều Z"
CROSS_REF_MULTI_CLAUSE_RE = re.compile(
    r"\b([Kk]hoản\s+(\d+)\s+(?:và|hoặc|,)\s+[Kk]hoản\s+(\d+)\s+Điều\s+(\d+))",
    re.UNICODE,
)

# Regex 2b: Cụm "các điều 35, 36 và 37" hoặc "Điều 35, 36 và 37"
CROSS_REF_MULTI_ARTICLE_RE = re.compile(
    r"\b(?:các\s+)?([Đđ]iều\s+(\d+)(?:\s*,\s*(\d+))?\s+(?:và|hoặc)\s+(\d+))"
    r"(?:\s+(?:của\s+)?(Bộ\s+luật\s+này|Nghị\s+định\s+này|Luật\s+này|Bộ\s+luật\s+Lao\s+động|Nghị\s+định\s+(?:số\s+)?168/2024/NĐ-CP|45/2019/QH14|168/2024/NĐ-CP))?",
    re.UNICODE,
)

# Regex 3: Cụm "khoản X Điều này" (tham chiếu tới chính Điều đang đọc)
CROSS_REF_SAME_ARTICLE_RE = re.compile(
    r"\b([Kk]hoản\s+(\d+)\s+Điều\s+này)\b",
    re.UNICODE,
)

# Regex 4: Cụm "Điều Y [của Bộ luật Lao động / Nghị định 168/2024/NĐ-CP]" độc lập
# Không khớp nếu phía trước đã là "Khoản X " hoặc đã nằm trong thẻ <span
CROSS_REF_STANDALONE_ARTICLE_RE = re.compile(
    r"(?<![Kk]hoản\s\d\s)(?<![Kk]hoản\s\d\d\s)(?<!data-article=\")\b(Điều\s+(\d+))"
    r"(?:\s+(?:của\s+)?(Bộ\s+luật\s+Lao\s+động|Nghị\s+định\s+(?:số\s+)?168/2024/NĐ-CP|45/2019/QH14|168/2024/NĐ-CP))?",
    re.UNICODE,
)


def _resolve_target_doc(explicit_doc_mention: Optional[str], default_doc_number: str) -> str:
    """Xác định số hiệu văn bản đích từ ngữ cảnh dẫn chiếu."""
    if not explicit_doc_mention:
        return default_doc_number
    normalized = explicit_doc_mention.strip().lower()
    for alias, doc_num in KNOWN_DOC_ALIASES.items():
        if alias in normalized:
            return doc_num
    return default_doc_number


_STRUCTURAL_LINE_START_RE = re.compile(
    r"^(?:"
    r"[a-zđ](?:\.\d{1,3})?\)\s+"
    r"|[\-\+\•\*]\s+"
    r"|(?:\d{1,3}(?:\.\d{1,3})*|[IVXLCDM]{1,5})[\.\)]\s+"
    r"|(?:Điều|Khoản|Điểm|Chương|Mục|Phần|Ghi\s+chú|Lưu\s+ý)\b"
    r"|\|.+\|"
    r")",
    re.IGNORECASE,
)

_SUBPOINT_LINE_RE = re.compile(r"^[a-zđ]\.\d{1,3}\)\s+", re.IGNORECASE)
_POINT_LINE_RE = re.compile(r"^[a-zđ]\)\s+", re.IGNORECASE)
_BULLET_LINE_RE = re.compile(r"^[\-\+\•\*]\s+")
_INLINE_CONCAT_SUBPOINT_RE = re.compile(r"(?<=[^\n])\s+([a-zđ]\.\d{1,3}\)\s+)")

_SIGNATURE_OR_APPENDIX_TAIL_RE = re.compile(
    r"(?:"
    r"\.\/\.\s*[\n\r]+[\s\S]*$"
    r"|(?:^|\n)\s*(?:Nơi\s+nhận\s*:|KT\.\s+(?:BỘ\s+TRƯỞNG|THỐNG\s+ĐỐC|THỦ\s+TƯỚNG|CHỦ\s+TỊCH)|TM\.\s+(?:CHÍNH\s+PHỦ|ỦY\s+BAN|HỘI\s+ĐỒNG))[\s\S]*$"
    r"|(?:^|\n)\s*(?:[\(\[]\s*Đã\s+ký\s*[\)\]])[\s\S]*$"
    r")",
    re.IGNORECASE,
)


def normalize_clause_line_breaks(raw_text: str) -> str:
    """
    Chuẩn hóa văn bản điều khoản để chống lỗi 'chữ rớt dòng' và tách rõ các điểm a), b), b.1), b.2), -:
    1. Cắt bỏ phần đuôi chữ ký / nơi nhận đứng sau ký hiệu kết thúc văn bản './.' để điều khoản sạch đẹp.
    2. Tách dòng riêng biệt trước các tiểu mục dạng `a.1)`, `b.1)`, `b.2)`, `b.3)` nếu từng bị dính vào tiêu đề `a)`, `b)`.
    3. Bảo toàn nguyên vẹn từng hàng bảng `| col1 | col2 |` mà không nối ghép thành văn xuôi.
    4. Nối các dòng văn xuôi bị ngắt giữa câu thành câu liền mạch.
    """
    if not raw_text:
        return ""

    text = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()

    # 1. Cắt phần đuôi chữ ký / nơi nhận sau dấu './.' hoặc '(Đã ký)'
    if "./." in text:
        before_end, _, after_end = text.partition("./.")
        if len(before_end.strip()) >= 25:
            text = before_end.strip() + "."
        else:
            text = (before_end + " " + after_end).strip()

    sig_match = _SIGNATURE_OR_APPENDIX_TAIL_RE.search(text)
    if sig_match and sig_match.start() >= 30:
        text = text[: sig_match.start()].strip()

    # Tách các tiểu mục a.1), b.1), b.2), b.3) bị dính liền trên cùng dòng xuống thành đoạn riêng
    text = _INLINE_CONCAT_SUBPOINT_RE.sub(r"\n\1", text)

    raw_lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    lines = [ln for ln in raw_lines if ln]
    if len(lines) <= 1:
        return lines[0] if lines else ""

    merged_lines: List[str] = [lines[0]]
    for curr in lines[1:]:
        prev = merged_lines[-1]
        is_table_curr = curr.startswith("|") and curr.endswith("|")
        is_table_prev = prev.startswith("|") and prev.endswith("|")
        is_structural_next = bool(_STRUCTURAL_LINE_START_RE.match(curr))
        prev_ends_sentence = prev.endswith((".", ";", ":", "?", "!", '."', ".”", ".)"))

        if is_table_curr or is_table_prev or is_structural_next:
            merged_lines.append(curr)
        elif not prev_ends_sentence:
            if len(prev) < 38 and len(curr) < 38 and (curr[0].isupper() or curr[0].isdigit()):
                merged_lines[-1] = f"{prev} | {curr}"
            else:
                merged_lines[-1] = f"{prev} {curr}"
        else:
            if len(prev) < 30 and len(curr) < 30:
                merged_lines[-1] = f"{prev} | {curr}"
            else:
                merged_lines.append(curr)

    return "\n".join(merged_lines)


def _build_legal_table_html(pipe_lines: List[str]) -> str:
    """Chuyển nhóm các dòng '| col1 | col2 |' thành thẻ <table class='legal-table'> căn cột thẳng hàng, dễ đọc."""
    rows_cells: List[List[str]] = []
    for ln in pipe_lines:
        inner = ln.strip().strip("|")
        cells = [c.strip() for c in inner.split("|")]
        if any(cells):
            rows_cells.append(cells)
    if not rows_cells:
        return "<br/>".join(pipe_lines)

    max_cols = max(len(r) for r in rows_cells)
    html_parts = ['<div class="legal-table-wrap"><table class="legal-table">']
    for r_idx, r in enumerate(rows_cells):
        is_header = r_idx == 0 or (
            r_idx == 1
            and len(rows_cells) >= 3
            and not any("%" in c for c in r)
            and not all(re.match(r"^[\d,\.]+$", c) for c in r[1:] if c)
        )
        tag = "th" if is_header else "td"
        row_cls = ' class="legal-table-header"' if is_header else ""

        cells_html = ""
        if len(r) == max_cols:
            cells_html = "".join(f"<{tag}>{c}</{tag}>" for c in r)
        elif max_cols - len(r) == 1 and r_idx < len(rows_cells) - 1 and len(rows_cells[-1]) == max_cols:
            # Hàng tiêu đề thiếu ô góc đầu tiên so với hàng dữ liệu có nhãn đầu dòng -> chèn ô góc trống ở đầu
            padded = [""] + r
            cells_html = "".join(f"<{tag}>{c}</{tag}>" for c in padded)
        elif len(r) == 2 and max_cols >= 4 and is_header:
            first_span = max(1, min(max_cols - 1, round(max_cols * 0.31)))
            second_span = max_cols - first_span
            cells_html = (
                f'<{tag} colspan="{first_span}">{r[0]}</{tag}>'
                f'<{tag} colspan="{second_span}">{r[1]}</{tag}>'
            )
        elif 1 <= len(r) < max_cols:
            # Trải đều colspan cho phần tử cuối nếu là hàng gộp
            prefix = "".join(f"<{tag}>{c}</{tag}>" for c in r[:-1])
            rem_span = max_cols - (len(r) - 1)
            last_attr = f' colspan="{rem_span}"' if rem_span > 1 else ""
            cells_html = f"{prefix}<{tag}{last_attr}>{r[-1]}</{tag}>"

        html_parts.append(f"<tr{row_cls}>{cells_html}</tr>")
    html_parts.append("</table></div>")
    return "".join(html_parts)


def inject_cross_references(
    raw_text: str,
    default_doc_number: str,
    current_article_number: Optional[int] = None,
) -> str:
    """
    Nhận diện các cụm dẫn chiếu pháp luật ("Khoản X Điều Y", "Khoản X Điều này", "Điều Y")
    bọc trong thẻ <span class="legal-ref">...</span>, đồng thời định dạng bảng HTML và tách đoạn rõ ràng cho điểm a), b.1), -.
    """
    cleaned_raw = normalize_clause_line_breaks(raw_text)
    escaped = html.escape(cleaned_raw, quote=False)
    placeholders: List[str] = []

    def _store_span(
        label: str,
        doc_num: str,
        article_num: str | int,
        clause_num: Optional[str | int] = None,
    ) -> str:
        clause_attr = str(clause_num) if clause_num is not None else ""
        span_html = (
            f'<span class="legal-ref" '
            f'data-doc="{html.escape(doc_num)}" '
            f'data-article="{article_num}" '
            f'data-clause="{clause_attr}">'
            f"{label}</span>"
        )
        token = f"__LEGAL_REF_TOKEN_{len(placeholders)}__"
        placeholders.append(span_html)
        return token

    # 1. Xử lý "khoản X và khoản Y Điều Z"
    def _replace_multi_clause(match: re.Match[str]) -> str:
        c1 = match.group(2)
        c2 = match.group(3)
        art = match.group(4)
        token1 = _store_span(f"khoản {c1}", default_doc_number, art, c1)
        token2 = _store_span(f"khoản {c2} Điều {art}", default_doc_number, art, c2)
        connector = " và " if " và " in match.group(1) else " hoặc "
        return f"{token1}{connector}{token2}"

    escaped = CROSS_REF_MULTI_CLAUSE_RE.sub(_replace_multi_clause, escaped)

    # 1b. Xử lý "các điều 35, 36 và 37 [của Bộ luật này]"
    def _replace_multi_article(match: re.Match[str]) -> str:
        full_str = match.group(0)
        a1 = match.group(2)
        a2 = match.group(3)
        a3 = match.group(4)
        explicit_doc = match.group(5)
        target_doc = _resolve_target_doc(explicit_doc, default_doc_number)
        prefix = "các " if full_str.lower().startswith("các ") else ""
        connector = " và " if " và " in match.group(1) else " hoặc "
        t1 = _store_span(f"Điều {a1}", target_doc, a1, None)
        if a2:
            t2 = _store_span(f"Điều {a2}", target_doc, a2, None)
            t3 = _store_span(f"Điều {a3}", target_doc, a3, None)
            return f"{prefix}{t1}, {t2}{connector}{t3}"
        t3 = _store_span(f"Điều {a3}", target_doc, a3, None)
        return f"{prefix}{t1}{connector}{t3}"

    escaped = CROSS_REF_MULTI_ARTICLE_RE.sub(_replace_multi_article, escaped)

    # 2. Xử lý "Khoản X Điều Y [văn bản]"
    def _replace_clause_article(match: re.Match[str]) -> str:
        full_match = match.group(0)
        clause_num = match.group(2)
        article_num = match.group(3)
        explicit_doc = match.group(4)
        target_doc = _resolve_target_doc(explicit_doc, default_doc_number)
        return _store_span(full_match, target_doc, article_num, clause_num)

    escaped = CROSS_REF_CLAUSE_ARTICLE_RE.sub(_replace_clause_article, escaped)

    # 3. Xử lý "khoản X Điều này"
    if current_article_number is not None:
        def _replace_same_article(match: re.Match[str]) -> str:
            label = match.group(1)
            clause_num = match.group(2)
            return _store_span(
                label, default_doc_number, current_article_number, clause_num
            )

        escaped = CROSS_REF_SAME_ARTICLE_RE.sub(_replace_same_article, escaped)

    # 4. Xử lý "Điều Y [văn bản]" độc lập
    def _replace_standalone_article(match: re.Match[str]) -> str:
        full_match = match.group(0)
        article_num = match.group(2)
        explicit_doc = match.group(3)
        target_doc = _resolve_target_doc(explicit_doc, default_doc_number)
        return _store_span(full_match, target_doc, article_num, None)

    escaped = CROSS_REF_STANDALONE_ARTICLE_RE.sub(_replace_standalone_article, escaped)

    # Khôi phục các placeholder thành thẻ <span class="legal-ref" ...>
    for idx, span_tag in enumerate(placeholders):
        escaped = escaped.replace(f"__LEGAL_REF_TOKEN_{idx}__", span_tag)

    # Định dạng từng dòng thành bảng HTML (nếu là nhóm dòng | ... |) hoặc khối tách đoạn theo cấu trúc a), b.1), -
    out_blocks: List[str] = []
    lines = escaped.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if not ln:
            i += 1
            continue
        if ln.startswith("|") and ln.endswith("|"):
            table_buf: List[str] = []
            while i < len(lines) and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                table_buf.append(lines[i].strip())
                i += 1
            if len(table_buf) >= 2:
                out_blocks.append(_build_legal_table_html(table_buf))
            else:
                out_blocks.append(f'<div class="legal-line">{table_buf[0]}</div>')
            continue

        if _SUBPOINT_LINE_RE.match(ln):
            out_blocks.append(f'<div class="legal-line legal-subpoint">{ln}</div>')
        elif _POINT_LINE_RE.match(ln):
            out_blocks.append(f'<div class="legal-line legal-point">{ln}</div>')
        elif _BULLET_LINE_RE.match(ln):
            out_blocks.append(f'<div class="legal-line legal-bullet">{ln}</div>')
        else:
            out_blocks.append(f'<div class="legal-line">{ln}</div>')
        i += 1

    return "".join(out_blocks) if out_blocks else escaped.replace("\n", "<br/>")


def parse_legal_document_text(
    raw_document_text: str,
    doc_number: str,
    previous_versions_map: Optional[Dict[tuple[int, int], str]] = None,
) -> List[ParsedClause]:
    """
    Bóc tách văn bản quy phạm pháp luật tiếng Việt theo cấu trúc:
    Chương -> Điều -> Khoản, đồng thời gắn thẻ HTML dẫn chiếu chéo (.legal-ref).

    :param raw_document_text: Toàn văn hoặc trích đoạn văn bản pháp luật.
    :param doc_number: Số hiệu văn bản (ví dụ: '45/2019/QH14', '168/2024/NĐ-CP').
    :param previous_versions_map: Map tùy chọn {(article_num, clause_num): old_text} để phục vụ DiffViewer.
    :return: Danh sách các ParsedClause.
    """
    normalized_text = raw_document_text.replace("\r\n", "\n").strip()
    if not normalized_text:
        return []

    # Loại bỏ ký tự Markdown đầu dòng (#, ##, ###, **, ---) nếu văn bản đến từ kho chuẩn Markdown (như UTS_VLC)
    normalized_text = re.sub(r"(?m)^\s*#{1,6}\s+", "", normalized_text)
    normalized_text = re.sub(r"\*\*([^*]+)\*\*", r"\1", normalized_text)
    normalized_text = re.sub(r"(?m)^\s*---+\s*$", "", normalized_text)

    chapter_matches = list(CHAPTER_HEADER_RE.finditer(normalized_text))
    parsed_clauses: List[ParsedClause] = []

    # Chia văn bản thành các khối Chương (nếu không có dòng Chương thì gán Chương mặc định)
    chapter_blocks: List[tuple[str, str, str]] = []
    if chapter_matches:
        for idx, ch_match in enumerate(chapter_matches):
            ch_num = f"Chương {ch_match.group(1).upper()}"
            ch_title = (ch_match.group(2) or "").strip()
            start_pos = ch_match.end()
            end_pos = (
                chapter_matches[idx + 1].start()
                if idx + 1 < len(chapter_matches)
                else len(normalized_text)
            )
            block_text = normalized_text[start_pos:end_pos].strip()
            # Nếu tên Chương nằm ở dòng kế tiếp (trường hợp HTML vbpl.vn xuống dòng sau chữ "Chương I")
            if not ch_title and block_text:
                first_line, _, rest = block_text.partition("\n")
                if not re.match(r"^\s*Điều\s+\d+", first_line, re.IGNORECASE):
                    ch_title = first_line.strip()
                    block_text = rest.strip()
            if len(ch_title) > 240:
                ch_title = ch_title[:237].rstrip() + "..."
            chapter_blocks.append((ch_num, ch_title or "Quy định chung", block_text))
    else:
        chapter_blocks.append(("Chương I", "Quy định chung", normalized_text))

    for ch_num, ch_title, ch_body in chapter_blocks:
        article_matches = list(ARTICLE_HEADER_RE.finditer(ch_body))
        for a_idx, art_match in enumerate(article_matches):
            article_num = _parse_int_or_roman(art_match.group(1), a_idx + 1)
            article_title = (art_match.group(2) or "").strip()
            art_start = art_match.end()
            art_end = (
                article_matches[a_idx + 1].start()
                if a_idx + 1 < len(article_matches)
                else len(ch_body)
            )
            article_body = ch_body[art_start:art_end].strip()

            # Trường hợp Quyết định / Nghị quyết viết thẳng toàn bộ nội dung ngay sau "Điều 1. ..." trên cùng 1 dòng:
            # Chuyển phần văn xuôi dài về lại `article_body` để không mất nội dung và giữ tiêu đề Điều ngắn gọn.
            if (not article_body and article_title) or len(article_title) > 180:
                article_body = (
                    f"{article_title}\n{article_body}".strip()
                    if article_body
                    else article_title
                )
                short_head = re.split(r"[:;\.\n]", article_title, maxsplit=1)[0].strip()
                if 6 <= len(short_head) <= 120:
                    article_title = short_head
                else:
                    article_title = article_title[:110].rsplit(" ", 1)[0].strip() + "..."

            if not article_body:
                continue
            # Nếu tiêu đề Điều nằm ở dòng kế tiếp ngay sau "Điều X."
            if not article_title:
                first_line, _, rest = article_body.partition("\n")
                if rest and len(first_line.strip()) <= 180 and not re.match(r"^\s*\d+\.\s+", first_line):
                    article_title = first_line.strip()
                    article_body = rest.strip()
                else:
                    article_title = f"Điều {article_num}"

            # Tách các Khoản (1., 2., 3. ...) trong phạm vi một Điều
            split_parts = CLAUSE_SPLIT_RE.split("\n" + article_body)
            # split_parts có dạng: [leading_text, clause_num_1, clause_text_1, clause_num_2, clause_text_2, ...]
            if len(split_parts) > 1:
                leading_intro = split_parts[0].strip()
                for i in range(1, len(split_parts), 2):
                    c_num = int(split_parts[i])
                    c_raw = split_parts[i + 1].strip()
                    if not c_raw:
                        continue
                    if i == 1 and leading_intro:
                        c_raw = f"{leading_intro}\n{c_raw}"
                    c_html = inject_cross_references(
                        c_raw,
                        default_doc_number=doc_number,
                        current_article_number=article_num,
                    )
                    prev_text = (
                        previous_versions_map.get((article_num, c_num))
                        if previous_versions_map
                        else None
                    )
                    parsed_clauses.append(
                        ParsedClause(
                            chapter_number=ch_num,
                            chapter_title=ch_title,
                            article_number=article_num,
                            article_title=article_title,
                            clause_number=c_num,
                            content_raw=c_raw,
                            content_html=c_html,
                            previous_version_text=prev_text,
                        )
                    )
            else:
                # Điều không chia Khoản đánh số -> Coi toàn bộ nội dung là Khoản 1
                c_html = inject_cross_references(
                    article_body,
                    default_doc_number=doc_number,
                    current_article_number=article_num,
                )
                prev_text = (
                    previous_versions_map.get((article_num, 1))
                    if previous_versions_map
                    else None
                )
                parsed_clauses.append(
                    ParsedClause(
                        chapter_number=ch_num,
                        chapter_title=ch_title,
                        article_number=article_num,
                        article_title=article_title,
                        clause_number=1,
                        content_raw=article_body,
                        content_html=c_html,
                        previous_version_text=prev_text,
                    )
                )

    # Nếu văn bản là Thông tư / Quyết định / Chỉ thị / Nghị quyết chia theo "Mục I, Mục 1" hoặc số La Mã "I., II., III."
    # mà không dùng từ "Điều 1, Điều 2":
    if not parsed_clauses:
        sec_matches = list(SECTION_FALLBACK_HEADER_RE.finditer(normalized_text))
        if sec_matches:
            for s_idx, sec_match in enumerate(sec_matches):
                sec_num_token = sec_match.group(1) or sec_match.group(3) or str(s_idx + 1)
                sec_title_raw = (sec_match.group(2) or sec_match.group(4) or "").strip()
                article_num = s_idx + 1
                sec_start = sec_match.end()
                sec_end = (
                    sec_matches[s_idx + 1].start()
                    if s_idx + 1 < len(sec_matches)
                    else len(normalized_text)
                )
                sec_body = normalized_text[sec_start:sec_end].strip()
                if (not sec_body and sec_title_raw) or len(sec_title_raw) > 180:
                    sec_body = (
                        f"{sec_title_raw}\n{sec_body}".strip()
                        if sec_body
                        else sec_title_raw
                    )
                    sec_title_raw = sec_title_raw[:110].rsplit(" ", 1)[0].strip() + "..."
                article_title = (
                    f"Mục {sec_num_token}. {sec_title_raw}".strip(". ")
                    if sec_title_raw
                    else f"Mục {sec_num_token}"
                )
                if not sec_body:
                    continue
                split_parts = CLAUSE_SPLIT_RE.split("\n" + sec_body)
                if len(split_parts) > 1:
                    leading_intro = split_parts[0].strip()
                    for i in range(1, len(split_parts), 2):
                        c_num = int(split_parts[i])
                        c_raw = split_parts[i + 1].strip()
                        if not c_raw:
                            continue
                        if i == 1 and leading_intro:
                            c_raw = f"{leading_intro}\n{c_raw}"
                        c_html = inject_cross_references(
                            c_raw,
                            default_doc_number=doc_number,
                            current_article_number=article_num,
                        )
                        parsed_clauses.append(
                            ParsedClause(
                                chapter_number="Chương I",
                                chapter_title="Nội dung văn bản",
                                article_number=article_num,
                                article_title=article_title,
                                clause_number=c_num,
                                content_raw=c_raw,
                                content_html=c_html,
                                previous_version_text=None,
                            )
                        )
                else:
                    c_html = inject_cross_references(
                        sec_body,
                        default_doc_number=doc_number,
                        current_article_number=article_num,
                    )
                    parsed_clauses.append(
                        ParsedClause(
                            chapter_number="Chương I",
                            chapter_title="Nội dung văn bản",
                            article_number=article_num,
                            article_title=article_title,
                            clause_number=1,
                            content_raw=sec_body,
                            content_html=c_html,
                            previous_version_text=None,
                        )
                    )

    # Nếu văn bản chia thẳng thành các khoản đánh số 1., 2., 3. hoặc đoạn văn bản quy phạm (Công văn, Quyết định, Nghị quyết ngắn)
    if not parsed_clauses and len(normalized_text) >= 120:
        split_parts = CLAUSE_SPLIT_RE.split("\n" + normalized_text)
        if len(split_parts) > 1:
            leading_intro = split_parts[0].strip()
            for i in range(1, len(split_parts), 2):
                c_num = int(split_parts[i])
                c_raw = split_parts[i + 1].strip()
                if not c_raw:
                    continue
                if i == 1 and leading_intro:
                    c_raw = f"{leading_intro}\n{c_raw}"
                c_html = inject_cross_references(
                    c_raw,
                    default_doc_number=doc_number,
                    current_article_number=1,
                )
                parsed_clauses.append(
                    ParsedClause(
                        chapter_number="Chương I",
                        chapter_title="Nội dung văn bản",
                        article_number=1,
                        article_title="Nội dung quy định",
                        clause_number=c_num,
                        content_raw=c_raw,
                        content_html=c_html,
                        previous_version_text=None,
                    )
                )
        else:
            c_html = inject_cross_references(
                normalized_text,
                default_doc_number=doc_number,
                current_article_number=1,
            )
            parsed_clauses.append(
                ParsedClause(
                    chapter_number="Chương I",
                    chapter_title="Nội dung văn bản",
                    article_number=1,
                    article_title="Nội dung quy định",
                    clause_number=1,
                    content_raw=normalized_text,
                    content_html=c_html,
                    previous_version_text=None,
                )
            )

    # Hợp nhất hoặc đánh số thứ tự tiếp nối nếu trong cùng một văn bản có các Khoản trùng (article_number, clause_number)
    # (Ví dụ: Luật sửa đổi trích dẫn nhiều khoản con '1., 2., 5.' bên trong Điều 1, hoặc Nghị định kèm Quy chế có hai Điều 1)
    deduped_clauses: List[ParsedClause] = []
    clause_index_map: Dict[tuple[int, int], int] = {}

    for clause in parsed_clauses:
        clean_raw = normalize_clause_line_breaks(clause.content_raw)
        clean_html = inject_cross_references(
            clean_raw,
            default_doc_number=doc_number,
            current_article_number=clause.article_number,
        )
        normalized_clause = ParsedClause(
            chapter_number=clause.chapter_number,
            chapter_title=clause.chapter_title,
            article_number=clause.article_number,
            article_title=clause.article_title,
            clause_number=clause.clause_number,
            content_raw=clean_raw,
            content_html=clean_html,
            previous_version_text=clause.previous_version_text,
        )
        key = (normalized_clause.article_number, normalized_clause.clause_number)
        if key not in clause_index_map:
            clause_index_map[key] = len(deduped_clauses)
            deduped_clauses.append(normalized_clause)
        else:
            existing_idx = clause_index_map[key]
            existing_clause = deduped_clauses[existing_idx]
            merged_raw = normalize_clause_line_breaks(
                f"{existing_clause.content_raw}\n{normalized_clause.clause_number}. {normalized_clause.content_raw}"
            )
            merged_html = inject_cross_references(
                merged_raw,
                default_doc_number=doc_number,
                current_article_number=normalized_clause.article_number,
            )
            deduped_clauses[existing_idx] = ParsedClause(
                chapter_number=existing_clause.chapter_number,
                chapter_title=existing_clause.chapter_title,
                article_number=existing_clause.article_number,
                article_title=existing_clause.article_title,
                clause_number=existing_clause.clause_number,
                content_raw=merged_raw,
                content_html=merged_html,
                previous_version_text=existing_clause.previous_version_text,
            )

    return deduped_clauses
