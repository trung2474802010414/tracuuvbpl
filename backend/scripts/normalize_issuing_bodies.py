"""Chuẩn hóa toàn bộ tên Cơ quan ban hành & Số ký hiệu trong bảng `legal_documents`.

Tự động:
- Khắc phục lỗi font chữ (`Ð` -> `Đ`, dấu thanh kiểu cũ `uỷ/hoà/thuỷ`, dấu nháy `'`, `Luậtsố:`).
- Thống nhất quy tắc viết hoa/thường: `UBND tỉnh ...`, `HĐND tỉnh ...`, `Chủ tịch UBND ...`,
  `UBND Thành phố Hà Nội/Hồ Chí Minh/Đà Nẵng/Hải Phòng/Cần Thơ/Huế`, `Ủy ban Thường vụ Quốc hội`,
  `Tổng Kiểm toán nhà nước`, `Tòa án nhân dân tối cao`, `Viện kiểm sát nhân dân tối cao`.
- Sửa các văn bản bị gán sai thẩm quyền (`Luật` / `Nghị định` gán nhầm sang Bộ,
  `QĐ-UBND` gán nhầm sang `Thủ tướng Chính phủ`, `NQ-HĐND` gán nhầm sang `Quốc hội` hoặc `UBND`).
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from pathlib import Path
from typing import Dict, Optional, Set, Tuple

import asyncpg
from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.issuing_body_normalizer import (
    extract_locality_from_text,
    normalize_doc_number,
    normalize_issuing_body,
)

load_dotenv(BACKEND_ROOT / ".env")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/smart_legal")


def _load_parquet_co_quan_map() -> Dict[str, str]:
    """Đọc bảng ánh xạ ItemID -> co_quan_ban_hanh từ cache Parquet cục bộ nếu có."""
    try:
        import pyarrow.parquet as pq
        from huggingface_hub import hf_hub_download

        meta_path = hf_hub_download(
            repo_id="th1nhng0/vietnamese-legal-documents",
            filename="data/metadata.parquet",
            repo_type="dataset",
            local_files_only=True,
        )
        tbl = pq.read_table(meta_path, columns=["id", "co_quan_ban_hanh"])
        cols = tbl.to_pydict()
        return {
            str(cols["id"][i]).strip(): str(cols["co_quan_ban_hanh"][i] or "").strip()
            for i in range(tbl.num_rows)
            if cols["id"][i] and cols["co_quan_ban_hanh"][i]
        }
    except Exception:
        return {}


async def run_normalization() -> None:
    parquet_cq = _load_parquet_co_quan_map()
    conn = await asyncpg.connect(dsn=DATABASE_URL)
    try:
        rows = await conn.fetch(
            """
            SELECT id, doc_type, doc_number, issuing_body, signer_name, title, summary, source_url
            FROM legal_documents
            ORDER BY id
            """
        )

        # Lấy sẵn danh sách doc_number hiện có (lower) để tránh va chạm UNIQUE
        taken_nums: Dict[str, int] = {
            (r["doc_number"] or "").strip().lower(): r["id"] for r in rows
        }

        updated_ib = 0
        updated_dn = 0
        updated_dt = 0

        for r in rows:
            doc_id: int = r["id"]
            dt_old: str = r["doc_type"] or ""
            dn_old: str = r["doc_number"] or ""
            ib_old: str = r["issuing_body"] or ""
            title: str = r["title"] or ""
            summary_old: str = r["summary"] or ""
            source_url: str = r["source_url"] or ""

            # Sửa trường hợp hi hữu văn bản QĐ-UBND bị gán nhầm doc_type = 'Nghị định'
            dt_new = "Quyết định" if (dt_old == "Nghị định" and "/qđ-ubnd" in dn_old.lower()) else dt_old

            # Nếu số ký hiệu là NQ-HĐND / QĐ-UBND / CT-UBND hoặc cơ quan đang bị chung chung,
            # đọc thêm toàn bộ nội dung điều khoản để suy luận chính xác tên tỉnh/thành phố
            content_head = ""
            if (
                "/nq-hđnd" in dn_old.lower()
                or "/nq-hđ" in dn_old.lower()
                or "/qđ-ubnd" in dn_old.lower()
                or "/ct-ubnd" in dn_old.lower()
                or (dt_new == "Nghị quyết" and "ủy ban nhân dân" in ib_old.lower())
                or ib_old in ("Cơ quan Nhà nước", "Hội đồng nhân dân", "Ủy ban nhân dân", "Trần Công Ngữ", "SỞ TÀI CHÍNH")
            ):
                content_head = (
                    await conn.fetchval(
                        "SELECT string_agg(content_raw, ' ') FROM legal_clauses WHERE document_id = $1",
                        doc_id,
                    )
                    or ""
                )

            # Kiểm tra thêm ItemID từ metadata.parquet nếu có
            seed_ib = ib_old
            m_item = re.search(r"ItemID=(\d+)", source_url, re.IGNORECASE)
            if m_item and m_item.group(1) in parquet_cq:
                pq_raw_cq = parquet_cq[m_item.group(1)]
                if ib_old in ("Quốc hội", "Thủ tướng Chính phủ", "Cơ quan Nhà nước", "Hội đồng nhân dân", "Ủy ban nhân dân"):
                    if pq_raw_cq and pq_raw_cq.lower() not in ("quốc hội", "thủ tướng chính phủ", "cơ quan nhà nước"):
                        seed_ib = pq_raw_cq

            ib_new = normalize_issuing_body(
                seed_ib,
                doc_type=dt_new,
                doc_number=dn_old,
                title=title,
                content_head=content_head,
            )

            # Với Nghị quyết 04/NQ-UBND của xã Tân Lập (phần đầu ghi rõ HỘI ĐỒNG NHÂN DÂN XÃ TÂN LẬP)
            if dt_new == "Nghị quyết" and ib_new.startswith("UBND ") and "hội đồng nhân dân" in content_head[:200].lower():
                ib_new = "HĐND " + ib_new[len("UBND ") :].strip()

            dn_candidate = normalize_doc_number(dn_old, normalized_issuing_body=ib_new)

            # Bảo toàn tính duy nhất của doc_number
            dn_new = dn_old
            if dn_candidate != dn_old:
                owner = taken_nums.get(dn_candidate.lower())
                if owner is None or owner == doc_id:
                    taken_nums.pop(dn_old.lower(), None)
                    dn_new = dn_candidate
                    taken_nums[dn_new.lower()] = doc_id
                else:
                    # Nếu trùng với bản ghi khác, gắn ItemID hoặc ID để phân biệt sạch sẽ
                    tag = f"VBPL-{m_item.group(1)}" if m_item else f"ID-{doc_id}"
                    alt = f"{dn_candidate} ({tag})"[:100]
                    if alt.lower() not in taken_nums:
                        taken_nums.pop(dn_old.lower(), None)
                        dn_new = alt
                        taken_nums[dn_new.lower()] = doc_id

            summary_new = summary_old
            if ib_new != ib_old and ib_old and ib_old in summary_old:
                summary_new = summary_old.replace(ib_old, ib_new)

            if dt_new != dt_old or dn_new != dn_old or ib_new != ib_old or summary_new != summary_old:
                await conn.execute(
                    """
                    UPDATE legal_documents
                    SET doc_type = $1,
                        doc_number = $2,
                        issuing_body = $3,
                        summary = $4
                    WHERE id = $5
                    """,
                    dt_new,
                    dn_new,
                    ib_new,
                    summary_new,
                    doc_id,
                )
                if ib_new != ib_old:
                    updated_ib += 1
                if dn_new != dn_old:
                    updated_dn += 1
                if dt_new != dt_old:
                    updated_dt += 1

        print(f"Hoàn tất chuẩn hóa DB: {len(rows)} văn bản đã quét.")
        print(f"  - Đã chuẩn hóa issuing_body: {updated_ib}")
        print(f"  - Đã chuẩn hóa doc_number:   {updated_dn}")
        print(f"  - Đã sửa doc_type:           {updated_dt}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(run_normalization())
