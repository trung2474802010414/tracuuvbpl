"""Chuẩn hóa tên Cơ quan ban hành & Số ký hiệu văn bản pháp luật Việt Nam.

Dùng chung cho quá trình làm sạch CSDL hiện tại và mọi luồng nạp/cập nhật dữ liệu mới
(`auto_ingest.py`, `turbo_ingest.py`, `import_corpus.py`, `search.py`).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Optional, Tuple

CENTRALLY_GOVERNED_CITIES: Dict[str, str] = {
    "hà nội": "Thành phố Hà Nội",
    "hồ chí minh": "Thành phố Hồ Chí Minh",
    "hải phòng": "Thành phố Hải Phòng",
    "đà nẵng": "Thành phố Đà Nẵng",
    "cần thơ": "Thành phố Cần Thơ",
    "huế": "Thành phố Huế",
}

PROVINCE_NAMES: List[str] = [
    "Bà Rịa - Vũng Tàu",
    "Thừa Thiên Huế",
    "Thành phố Hồ Chí Minh",
    "TP. Hồ Chí Minh",
    "TP Hồ Chí Minh",
    "Hồ Chí Minh",
    "Hà Nội",
    "Hải Phòng",
    "Đà Nẵng",
    "Cần Thơ",
    "An Giang",
    "Bắc Giang",
    "Bắc Kạn",
    "Bạc Liêu",
    "Bắc Ninh",
    "Bến Tre",
    "Bình Dương",
    "Bình Phước",
    "Bình Thuận",
    "Bình Định",
    "Cà Mau",
    "Cao Bằng",
    "Đắk Lắk",
    "Đắk Nông",
    "Điện Biên",
    "Đồng Nai",
    "Đồng Tháp",
    "Gia Lai",
    "Hà Giang",
    "Hà Nam",
    "Hà Tĩnh",
    "Hải Dương",
    "Hậu Giang",
    "Hòa Bình",
    "Hưng Yên",
    "Khánh Hòa",
    "Kiên Giang",
    "Kon Tum",
    "Lai Châu",
    "Lâm Đồng",
    "Lạng Sơn",
    "Lào Cai",
    "Long An",
    "Nam Định",
    "Nghệ An",
    "Ninh Bình",
    "Ninh Thuận",
    "Phú Thọ",
    "Phú Yên",
    "Quảng Bình",
    "Quảng Nam",
    "Quảng Ngãi",
    "Quảng Ninh",
    "Quảng Trị",
    "Sóc Trăng",
    "Sơn La",
    "Tây Ninh",
    "Thái Bình",
    "Thái Nguyên",
    "Thanh Hóa",
    "Tiền Giang",
    "Trà Vinh",
    "Tuyên Quang",
    "Vĩnh Long",
    "Vĩnh Phúc",
    "Yên Bái",
    "Hà Tây",
    "Vĩnh Phú",
    "Cửu Long",
    "Minh Hải",
    "Sông Bé",
    "Hà Bắc",
    "Nam Hà",
    "Hải Hưng",
]

# Một số tên cơ quan đơn lẻ có dấu phẩy bên trong tên chính thức -> không được tách nhầm
PROTECTED_COMMA_AGENCIES: List[str] = [
    "Bộ Văn hóa, Thể thao và Du lịch",
    "Bộ Văn hóa, Thông tin và Thể thao",
    "Bộ Khoa học, Công nghệ và Môi trường",
    "Bộ Bưu chính, Viễn thông",
    "Ủy ban Dân số, Gia đình và Trẻ em",
]

ROLE_PREFIXES: Tuple[str, ...] = (
    "Bộ trưởng, Chủ nhiệm ",
    "Bộ trưởng ",
    "Thủ trưởng ",
    "Chánh án ",
    "Viện trưởng ",
    "Thống đốc ",
)

CANONICAL_AGENCY_MAP: Dict[str, str] = {
    "quốc hội": "Quốc hội",
    "chủ tịch quốc hội": "Quốc hội",
    "ủy ban thường vụ quốc hội": "Ủy ban Thường vụ Quốc hội",
    "chủ tịch nước": "Chủ tịch nước",
    "chính phủ": "Chính phủ",
    "thủ tướng chính phủ": "Thủ tướng Chính phủ",
    "hội đồng bộ trưởng": "Hội đồng Bộ trưởng",
    "chủ tịch hội đồng bộ trưởng": "Chủ tịch Hội đồng Bộ trưởng",
    "hội đồng chính phủ": "Hội đồng Chính phủ",
    "hội đồng nhà nước": "Hội đồng Nhà nước",
    "bộ trưởng tổng thư ký": "Hội đồng Bộ trưởng",
    "hội đồng thẩm phán tand tối cao": "Hội đồng Thẩm phán Tòa án nhân dân tối cao",
    "hội đồng thẩm phán tòa án nhân dân tối cao": "Hội đồng Thẩm phán Tòa án nhân dân tối cao",
    "tand tối cao": "Tòa án nhân dân tối cao",
    "tòa án nhân dân tối cao": "Tòa án nhân dân tối cao",
    "vksnd tối cao": "Viện kiểm sát nhân dân tối cao",
    "viện kiểm sát nhân dân tối cao": "Viện kiểm sát nhân dân tối cao",
    "kiểm toán nhà nước": "Tổng Kiểm toán nhà nước",
    "tổng kiểm toán nhà nước": "Tổng Kiểm toán nhà nước",
    "văn phòng quốc hội": "Văn phòng Quốc hội",
    "văn phòng chủ tịch nước": "Văn phòng Chủ tịch nước",
    "văn phòng chính phủ": "Văn phòng Chính phủ",
    "ngân hàng nhà nước việt nam": "Ngân hàng Nhà nước Việt Nam",
    "thanh tra chính phủ": "Thanh tra Chính phủ",
    "thanh tra nhà nước": "Thanh tra Nhà nước",
    "ủy ban dân tộc": "Ủy ban Dân tộc",
    "ủy ban dân tộc và miền núi": "Ủy ban Dân tộc và Miền núi",
    "ban vật giá chính phủ": "Ban Vật giá Chính phủ",
    "ban tôn giáo chính phủ": "Ban Tôn giáo Chính phủ",
    "ban tổ chức - cán bộ chính phủ": "Ban Tổ chức - Cán bộ Chính phủ",
    "ban tổ chức của chính phủ": "Ban Tổ chức của Chính phủ",
    "ban biên giới của chính phủ": "Ban Biên giới của Chính phủ",
    "ban tài chính - quản trị trung ương": "Ban Tài chính - Quản trị Trung ương",
    "bộ chính trị": "Bộ Chính trị",
    "ban bí thư": "Ban Bí thư",
    "ban chấp hành trung ương": "Ban Chấp hành Trung ương",
    "bảo hiểm xã hội việt nam": "Bảo hiểm Xã hội Việt Nam",
    "tổng cục địa chính": "Tổng cục Địa chính",
    "tổng cục hải quan": "Tổng cục Hải quan",
    "tổng cục thuế": "Tổng cục Thuế",
    "tổng cục thống kê": "Tổng cục Thống kê",
    "tổng cục bưu điện": "Tổng cục Bưu điện",
    "ủy ban nhà nước về hợp tác và đầu tư": "Ủy ban Nhà nước về Hợp tác và Đầu tư",
    "ủy ban thể dục thể thao": "Ủy ban Thể dục thể thao",
    "ủy ban kế hoạch nhà nước": "Ủy ban Kế hoạch Nhà nước",
    "ủy ban khoa học và kỹ thuật nhà nước": "Ủy ban Khoa học và Kỹ thuật Nhà nước",
    "ủy ban kiểm tra trung ương": "Ủy ban Kiểm tra Trung ương",
    "ủy ban vật giá nhà nước": "Ủy ban Vật giá Nhà nước",
    "ủy ban dân số gia đình và trẻ em": "Ủy ban Dân số, Gia đình và Trẻ em",
    "ủy ban dân số, gia đình và trẻ em": "Ủy ban Dân số, Gia đình và Trẻ em",
    "ủy ban bảo vệ và chăm sóc trẻ em việt nam": "Ủy ban Bảo vệ và Chăm sóc trẻ em Việt Nam",
    "ủy ban bảo vệ bà mẹ và trẻ em trung ương": "Ủy ban Bảo vệ bà mẹ và trẻ em Trung ương",
    "ủy ban kiến thiết cơ bản nhà nước": "Ủy ban Kiến thiết cơ bản Nhà nước",
    "ủy ban xây dựng cơ bản nhà nước": "Ủy ban Xây dựng cơ bản Nhà nước",
    "trung ương đoàn thanh niên cộng sản hồ chí minh": "Trung ương Đoàn Thanh niên Cộng sản Hồ Chí Minh",
    "đoàn chủ tịch ủy ban trung ương mttq việt nam": "Đoàn Chủ tịch Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam",
    "ban thường trực - đoàn chủ tịch ủy ban trung ương mttq việt nam": "Đoàn Chủ tịch Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam",
    "đoàn chủ tịch ủy ban trung ương mặt trận tổ quốc việt nam": "Đoàn Chủ tịch Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam",
    "bộ văn hóa": "Bộ Văn hóa",
    "bộ văn hóa và thông tin": "Bộ Văn hóa và Thông tin",
    "bộ văn hóa, thể thao và du lịch": "Bộ Văn hóa, Thể thao và Du lịch",
    "bộ văn hóa, thông tin và thể thao": "Bộ Văn hóa, Thông tin và Thể thao",
    "bộ khoa học, công nghệ và môi trường": "Bộ Khoa học, Công nghệ và Môi trường",
    "bộ bưu chính, viễn thông": "Bộ Bưu chính, Viễn thông",
    "bộ thương binh và xã hội": "Bộ Thương binh và Xã hội",
    "bộ công an": "Bộ Công an",
    "bộ tài chính": "Bộ Tài chính",
    "bộ tư pháp": "Bộ Tư pháp",
    "bộ quốc phòng": "Bộ Quốc phòng",
    "bộ nội vụ": "Bộ Nội vụ",
    "bộ ngoại giao": "Bộ Ngoại giao",
    "bộ lao động - thương binh và xã hội": "Bộ Lao động - Thương binh và Xã hội",
    "bộ tài nguyên và môi trường": "Bộ Tài nguyên và Môi trường",
    "bộ nông nghiệp và phát triển nông thôn": "Bộ Nông nghiệp và Phát triển nông thôn",
    "bộ nông nghiệp và môi trường": "Bộ Nông nghiệp và Môi trường",
    "bộ xây dựng": "Bộ Xây dựng",
    "bộ giao thông vận tải": "Bộ Giao thông vận tải",
    "bộ y tế": "Bộ Y tế",
    "bộ giáo dục và đào tạo": "Bộ Giáo dục và Đào tạo",
    "bộ công thương": "Bộ Công Thương",
    "bộ kế hoạch và đầu tư": "Bộ Kế hoạch và Đầu tư",
    "bộ thông tin và truyền thông": "Bộ Thông tin và Truyền thông",
    "bộ khoa học và công nghệ": "Bộ Khoa học và Công nghệ",
    "công an thành phố cần thơ": "Công an Thành phố Cần Thơ",
    "sở kế hoạch và đầu tư": "Sở Kế hoạch và Đầu tư",
    "sở giao thông - công chính": "Sở Giao thông - Công chính",
    "ubnd thành phố hồ chí minh sở giao thông vận tải": "Sở Giao thông vận tải Thành phố Hồ Chí Minh",
}

MINISTRY_CODE_MAP: Dict[str, str] = {
    "btc": "Bộ Tài chính",
    "bca": "Bộ Công an",
    "bqp": "Bộ Quốc phòng",
    "btp": "Bộ Tư pháp",
    "bnv": "Bộ Nội vụ",
    "bng": "Bộ Ngoại giao",
    "blđtbxh": "Bộ Lao động - Thương binh và Xã hội",
    "bgtvt": "Bộ Giao thông vận tải",
    "bxd": "Bộ Xây dựng",
    "byt": "Bộ Y tế",
    "bgdđt": "Bộ Giáo dục và Đào tạo",
    "btnmt": "Bộ Tài nguyên và Môi trường",
    "bnnptnt": "Bộ Nông nghiệp và Phát triển nông thôn",
    "bnn": "Bộ Nông nghiệp và Phát triển nông thôn",
    "bct": "Bộ Công Thương",
    "bkhđt": "Bộ Kế hoạch và Đầu tư",
    "bkhcn": "Bộ Khoa học và Công nghệ",
    "btttt": "Bộ Thông tin và Truyền thông",
    "bvhttdl": "Bộ Văn hóa, Thể thao và Du lịch",
    "nhnn": "Ngân hàng Nhà nước Việt Nam",
    "ttcp": "Thanh tra Chính phủ",
    "ubdt": "Ủy ban Dân tộc",
    "vpcp": "Văn phòng Chính phủ",
    "tcbđ": "Tổng cục Bưu điện",
    "tchq": "Tổng cục Hải quan",
    "tct": "Tổng cục Thuế",
    "bhxh": "Bảo hiểm Xã hội Việt Nam",
    "ktnn": "Tổng Kiểm toán nhà nước",
    "tandtc": "Tòa án nhân dân tối cao",
    "vksndtc": "Viện kiểm sát nhân dân tối cao",
    "hđtp": "Hội đồng Thẩm phán Tòa án nhân dân tối cao",
    "ubtvqh": "Ủy ban Thường vụ Quốc hội",
}

_STRIP_ACCENT_TRANS = str.maketrans(
    "áàảãạăắằẳẵặâấầẩẫậđéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵ"
    "ÁÀẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬĐÉÈẺẼẸÊẾỀỂỄỆÍÌỈĨỊÓÒỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÚÙỦŨỤƯỨỪỬỮỰÝỲỶỸỴ",
    "aaaaaaaaaaaaaaaaadeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyy"
    "AAAAAAAAAAAAAAAAADEEEEEEEEEEEIIIIIOOOOOOOOOOOOOOOOOUUUUUUUUUUUYYYYY",
)

# Bảng ánh xạ không dấu -> tên chuẩn để bắt cả lỗi thiếu dấu OCR như "TỈNH HUNG YÊN"
_PROVINCE_UNACCENTED: List[Tuple[str, str]] = sorted(
    [
        (p.translate(_STRIP_ACCENT_TRANS).lower(), p)
        for p in PROVINCE_NAMES
        if p not in ("TP. Hồ Chí Minh", "TP Hồ Chí Minh", "Thành phố Hồ Chí Minh")
    ]
    + [
        ("ho chi minh", "Hồ Chí Minh"),
        ("tp. ho chi minh", "Hồ Chí Minh"),
        ("tp ho chi minh", "Hồ Chí Minh"),
        ("thanh pho ho chi minh", "Hồ Chí Minh"),
    ],
    key=lambda x: len(x[0]),
    reverse=True,
)


def fix_vietnamese_orthography(text: str) -> str:
    """Sửa lỗi ký tự Ð (ETH U+00D0), khoảng trắng không ngắt và dấu thanh kiểu cũ."""
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text)
    s = s.replace("\u00a0", " ").replace("\u00d0", "Đ").replace("\u00f0", "đ")
    for old, new in (
        ("Uỷ", "Ủy"),
        ("uỷ", "ủy"),
        ("Uỳ", "Ùy"),
        ("uỳ", "ùy"),
        ("Hoà", "Hòa"),
        ("hoà", "hòa"),
        ("Thuỷ", "Thủy"),
        ("thuỷ", "thủy"),
        ("Oà", "Òa"),
        ("oà", "òa"),
    ):
        s = s.replace(old, new)
    return re.sub(r"\s+", " ", s).strip()


def split_issuing_body_tokens(raw: str) -> List[str]:
    """Tách chuỗi nhiều cơ quan bằng dấu phẩy nhưng bảo toàn tên cơ quan có dấu phẩy nội tại."""
    cleaned = fix_vietnamese_orthography(raw)
    if not cleaned:
        return []
    placeholders: Dict[str, str] = {}
    work = cleaned
    for idx, ag in enumerate(PROTECTED_COMMA_AGENCIES):
        token = f"__AGENCY_{idx}__"
        pattern = re.compile(re.escape(ag), re.IGNORECASE)
        if pattern.search(work):
            work = pattern.sub(token, work)
            placeholders[token] = ag
    parts = [p.strip() for p in work.split(",") if p.strip()]
    out: List[str] = []
    for p in parts:
        for token, orig in placeholders.items():
            p = p.replace(token, orig)
        out.append(p)
    return out


def canonicalize_locality_phrase(raw_loc: str) -> str:
    """Chuẩn hóa cụm địa phương: 'Tỉnh Cà Mau' -> 'tỉnh Cà Mau', 'thành phố Đà Nẵng' -> 'Thành phố Đà Nẵng'."""
    s = fix_vietnamese_orthography(raw_loc)
    if not s:
        return ""
    s = re.sub(r"^Lâm\s+Thời\s+", "", s, flags=re.IGNORECASE).strip()

    low = s.lower()
    # Kiểm tra thành phố trực thuộc TW hoặc tên tỉnh chuẩn
    m_tp = re.match(r"^(?:thành\s+phố|tp\.?)\s+(.+)$", s, flags=re.IGNORECASE)
    if m_tp:
        city_body = m_tp.group(1).strip()
        city_unacc = city_body.translate(_STRIP_ACCENT_TRANS).lower()
        for k, canon_city in CENTRALLY_GOVERNED_CITIES.items():
            if k.translate(_STRIP_ACCENT_TRANS) == city_unacc:
                return canon_city
        # Thành phố thuộc tỉnh (VD: Thủ Đức)
        if city_unacc == "thu duc":
            return "thành phố Thủ Đức"
        return "thành phố " + city_body.title()

    m_tinh = re.match(r"^tỉnh\s+(.+)$", s, flags=re.IGNORECASE)
    if m_tinh:
        prov_body = m_tinh.group(1).strip()
        prov_unacc = prov_body.translate(_STRIP_ACCENT_TRANS).lower()
        for unacc_p, canon_p in _PROVINCE_UNACCENTED:
            if unacc_p == prov_unacc:
                if canon_p.lower() in CENTRALLY_GOVERNED_CITIES:
                    return CENTRALLY_GOVERNED_CITIES[canon_p.lower()]
                return f"tỉnh {canon_p}"
        return "tỉnh " + prov_body.title()

    m_sub = re.match(r"^(quận|huyện|thị\s+xã|phường|xã|thị\s+trấn)\s+(.+)$", s, flags=re.IGNORECASE)
    if m_sub:
        lvl = m_sub.group(1).lower()
        rest = m_sub.group(2).strip()
        if rest.isdigit():
            return f"{lvl} {rest}"
        return f"{lvl} {rest.title()}"

    # Trường hợp chỉ có tên tỉnh không có chữ 'tỉnh' ở đầu
    s_unacc = low.translate(_STRIP_ACCENT_TRANS)
    for k, canon_city in CENTRALLY_GOVERNED_CITIES.items():
        if k.translate(_STRIP_ACCENT_TRANS) == s_unacc:
            return canon_city
    for unacc_p, canon_p in _PROVINCE_UNACCENTED:
        if unacc_p == s_unacc:
            return f"tỉnh {canon_p}"
    return s


def extract_locality_from_text(text: str) -> Optional[str]:
    """Dò tên tỉnh/thành phố trực thuộc TW từ tiêu đề hoặc nội dung đầu văn bản."""
    if not text:
        return None
    cleaned = fix_vietnamese_orthography(text)
    unacc = cleaned.translate(_STRIP_ACCENT_TRANS).lower()

    # Ưu tiên khớp cụm rõ ràng 'tỉnh X' / 'thành phố X'
    for pattern in (
        r"(?:tỉnh|thành\s+phố|tp\.?)\s+([a-zA-ZĐđÀ-ỹ\s\-]{2,35})",
    ):
        for m in re.finditer(pattern, cleaned, flags=re.IGNORECASE):
            seg_unacc = m.group(1).translate(_STRIP_ACCENT_TRANS).lower().strip()
            for unacc_p, canon_p in _PROVINCE_UNACCENTED:
                if seg_unacc.startswith(unacc_p):
                    if canon_p.lower() in CENTRALLY_GOVERNED_CITIES:
                        return CENTRALLY_GOVERNED_CITIES[canon_p.lower()]
                    return f"tỉnh {canon_p}"

    # Fallback tìm tên tỉnh/thành phố xuất hiện trong phần đầu
    for unacc_p, canon_p in _PROVINCE_UNACCENTED:
        if re.search(rf"\b{re.escape(unacc_p)}\b", unacc):
            if canon_p.lower() in CENTRALLY_GOVERNED_CITIES:
                return CENTRALLY_GOVERNED_CITIES[canon_p.lower()]
            return f"tỉnh {canon_p}"
    return None


def normalize_single_agency_token(token: str, doc_type: str = "") -> str:
    """Chuẩn hóa một tên cơ quan đơn lẻ."""
    s = fix_vietnamese_orthography(token)
    if not s:
        return ""

    low = s.lower()
    if low == "bộ trưởng tổng thư ký":
        return "Hội đồng Bộ trưởng"

    for pref in ROLE_PREFIXES:
        if low.startswith(pref.lower()):
            s = s[len(pref) :].strip()
            low = s.lower()
            break

    if low in CANONICAL_AGENCY_MAP:
        return CANONICAL_AGENCY_MAP[low]

    # Chủ tịch UBND / CT UBND
    m_ct = re.match(
        r"^(?:ct\s+ubnd|chủ\s+tịch\s+(?:ubnd|ủy\s+ban\s+nhân\s+dân))\s+(.+)$",
        s,
        flags=re.IGNORECASE,
    )
    if m_ct:
        loc = canonicalize_locality_phrase(m_ct.group(1))
        return f"Chủ tịch UBND {loc}".strip()

    # UBND / Ủy ban nhân dân
    m_ub = re.match(r"^(?:ubnd|ủy\s+ban\s+nhân\s+dân)\s+(.+)$", s, flags=re.IGNORECASE)
    if m_ub:
        loc = canonicalize_locality_phrase(m_ub.group(1))
        return f"UBND {loc}".strip()

    # HĐND / Hội đồng nhân dân
    m_hd = re.match(r"^(?:hđnd|hội\s+đồng\s+nhân\s+dân)\s+(.+)$", s, flags=re.IGNORECASE)
    if m_hd:
        loc = canonicalize_locality_phrase(m_hd.group(1))
        return f"HĐND {loc}".strip()

    # Đoàn Chủ tịch Ủy ban TW MTTQ Việt Nam
    if "mặt trận tổ quốc" in low or "mttq" in low:
        if doc_type == "Nghị quyết liên tịch":
            return "Đoàn Chủ tịch Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam"
        return "Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam"

    if s.isupper() and len(s) > 5:
        if low.startswith("sở "):
            return "Sở " + s[3:].strip().capitalize()
    return s


def normalize_issuing_body(
    raw_body: Optional[str],
    doc_type: str = "",
    doc_number: str = "",
    title: str = "",
    content_head: str = "",
) -> str:
    """Chuẩn hóa toàn diện tên Cơ quan ban hành theo đúng thẩm quyền pháp luật VN."""
    dt = fix_vietnamese_orthography(doc_type or "").strip()
    dn = fix_vietnamese_orthography(doc_number or "").strip()
    dn_low = dn.lower()
    title_clean = fix_vietnamese_orthography(title or "")
    head_clean = fix_vietnamese_orthography(content_head or "")
    combined_ctx = f"{title_clean}\n{head_clean}"

    # 1. Nhóm văn bản 1 thẩm quyền tuyệt đối
    if dt in ("Hiến pháp", "Bộ luật", "Luật"):
        return "Quốc hội"
    if dt == "Nghị định" and (
        "/nđ-cp" in dn_low
        or "/nđ-" in dn_low
        or dn_low.endswith("/nđ-")
        or dn_low.endswith("-cp")
    ):
        return "Chính phủ"

    # 2. Nhóm Thông tư của Bộ/Ngành bị gắn nhầm Hội đồng Bộ trưởng
    if dt == "Thông tư":
        if "/tt-tcbđ" in dn_low:
            return "Tổng cục Bưu điện"
        if "/lđtbxh-tt" in dn_low:
            return "Bộ Lao động - Thương binh và Xã hội"

    # 3. Chuẩn hóa từng token trong issuing_body
    tokens = split_issuing_body_tokens(raw_body or "")
    norm_tokens: List[str] = []
    for tok in tokens:
        nt = normalize_single_agency_token(tok, doc_type=dt)
        if nt and nt not in norm_tokens:
            norm_tokens.append(nt)
    joined = ", ".join(norm_tokens) if norm_tokens else ""
    joined_low = joined.lower()

    # 4. Sửa các trường hợp gắn nhầm thẩm quyền rõ ràng từ số ký hiệu / tiêu đề
    if dt == "Nghị quyết":
        if "nq/tw" in dn_low and joined_low == "ban tổ chức - cán bộ chính phủ":
            return "Ban Chấp hành Trung ương"
        if "/nq-hđnd" in dn_low or "/nq-hđ" in dn_low:
            # Nếu đang gắn nhầm sang Quốc hội / UBND / Cơ quan Nhà nước -> chuyển về HĐND đúng địa phương
            loc_from_existing = None
            m_loc = re.search(r"(?:UBND|HĐND|CT UBND)\s+(.+)$", joined, flags=re.IGNORECASE)
            if m_loc:
                loc_from_existing = canonicalize_locality_phrase(m_loc.group(1))
            loc = loc_from_existing or extract_locality_from_text(combined_ctx)
            if loc:
                return f"HĐND {loc}"
            if joined_low in ("", "quốc hội", "cơ quan nhà nước", "hội đồng nhân dân"):
                return "HĐND địa phương"

    if dt in ("Quyết định", "Chỉ thị"):
        is_ctubnd = "/qđ-ctubnd" in dn_low or "ctubnd" in dn_low
        is_ubnd_num = any(
            pat in dn_low
            for pat in ("/qđ-ubnd", "/ct-ubnd", "/qđ-ub", "/ct-ub", "/ub-ct")
        )
        is_wrong_central_or_generic = joined_low in (
            "",
            "thủ tướng chính phủ",
            "quốc hội",
            "chính phủ",
            "cơ quan nhà nước",
            "ủy ban nhân dân",
            "trần công ngữ",
        )
        if (is_ctubnd or is_ubnd_num) and is_wrong_central_or_generic:
            loc = extract_locality_from_text(combined_ctx)
            if loc:
                return f"{'Chủ tịch UBND' if is_ctubnd else 'UBND'} {loc}"
            if joined_low in ("chính phủ", "quốc hội", "thủ tướng chính phủ", "cơ quan nhà nước"):
                return f"{'Chủ tịch UBND' if is_ctubnd else 'UBND'} địa phương"
        # Quyết định của Bộ bị rơi về Thủ tướng (hiếm)
        if is_wrong_central_or_generic:
            for code, ministry in MINISTRY_CODE_MAP.items():
                if f"-{code}" in dn_low or f"/{code}" in dn_low:
                    return ministry

    # Sửa các trường hợp cụ thể còn generic ('Sở Tài chính', 'Hội đồng nhân dân', 'Ủy ban nhân dân', 'Cơ quan Nhà nước')
    if joined_low in ("sở tài chính",):
        loc = extract_locality_from_text(combined_ctx)
        return f"Sở Tài chính {loc}" if loc else "Sở Tài chính"
    if joined_low == "hội đồng nhân dân":
        loc = extract_locality_from_text(combined_ctx)
        return f"HĐND {loc}" if loc else "HĐND địa phương"
    if joined_low == "ủy ban nhân dân":
        loc = extract_locality_from_text(combined_ctx)
        return f"UBND {loc}" if loc else "UBND địa phương"
    if joined_low == "cơ quan nhà nước":
        loc = extract_locality_from_text(combined_ctx)
        if "/nq-hđnd" in dn_low or "hội đồng nhân dân" in combined_ctx.lower():
            return f"HĐND {loc}" if loc else "HĐND địa phương"
        if "/qđ-ubnd" in dn_low or "ủy ban nhân dân" in combined_ctx.lower():
            return f"UBND {loc}" if loc else "UBND địa phương"

    return joined or "Cơ quan Nhà nước"


def normalize_doc_number(
    raw_doc_number: str,
    normalized_issuing_body: str = "",
) -> str:
    """Chuẩn hóa Số ký hiệu văn bản (bỏ dấu nháy `'`, sửa `Ð` -> `Đ`, chuẩn hóa phần mở ngoặc `(tỉnh ...)`)."""
    s = fix_vietnamese_orthography(raw_doc_number or "")
    s = s.lstrip("'").strip()
    s = re.sub(r"^(?:Luật\s*số|Số)\s*:\s*", "", s, flags=re.IGNORECASE).strip()

    # Chuẩn hóa phần đuôi mở ngoặc đơn nếu là tên địa phương / cơ quan cũ
    m_paren = re.match(r"^(.+?)\s*\(([^()]+)\)\s*$", s)
    if m_paren:
        base_num = m_paren.group(1).strip()
        paren = m_paren.group(2).strip()
        paren_low = paren.lower()
        # Giữ nguyên mã VBPL-xxx hoặc ký hiệu đơn vị viết hoa (V19, TĐ, năm2010, 1)
        if not re.match(r"^(?:VBPL-\d+|năm\s*\d+|\d+|V\d+|TĐ)$", paren, flags=re.IGNORECASE):
            # Nếu phần trong ngoặc bị sai ('Trần Công Ngữ', 'Hội đồng nhân dân', 'Ủy ban nhân dân', 'CT UBND ...', 'TỈNH ...')
            if paren_low in (
                "trần công ngữ",
                "hội đồng nhân dân",
                "ủy ban nhân dân",
                "sở tài chính",
                "bộ trưởng tổng thư ký",
            ) and normalized_issuing_body:
                loc_from_ib = re.sub(
                    r"^(?:Chủ tịch UBND|UBND|HĐND)\s+",
                    "",
                    normalized_issuing_body,
                    flags=re.IGNORECASE,
                ).strip()
                if loc_from_ib and loc_from_ib.lower() != "cơ quan nhà nước":
                    return f"{base_num} ({loc_from_ib})"[:100]
            cleaned_paren = re.sub(
                r"^(?:CT\s+UBND|Chủ\s+tịch\s+UBND|UBND|HĐND)\s+",
                "",
                paren,
                flags=re.IGNORECASE,
            ).strip()
            if cleaned_paren.lower() in CANONICAL_AGENCY_MAP:
                return f"{base_num} ({CANONICAL_AGENCY_MAP[cleaned_paren.lower()]})"[:100]
            canon_paren = canonicalize_locality_phrase(cleaned_paren)
            return f"{base_num} ({canon_paren})"[:100]
    return s[:100]
