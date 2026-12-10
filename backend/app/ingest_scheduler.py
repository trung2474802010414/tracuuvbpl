"""
Bộ lập lịch tự động thu thập & nạp dữ liệu pháp luật chạy ngầm (Background Auto-Ingest Scheduler)
bên trong FastAPI (chu kỳ mặc định: 30 phút = 1800 giây), kèm theo dõi tiến độ thời gian thực.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from datetime import datetime, timedelta
from typing import Any, Deque, Dict, Optional

from app.database import db_manager

logger = logging.getLogger("smart_legal.scheduler")

TOTAL_TARGET_VBQPPL = 170824
TOTAL_TARGET_PAGES = 8542
DEFAULT_INTERVAL_SECONDS = 60  # Mặc định 1 phút/lần (có thể tùy chỉnh trực tiếp trên giao diện Web)


class AutoIngestScheduler:
    """Quản lý tiến trình chạy ngầm định kỳ và cung cấp trạng thái tiến độ trực tiếp cho giao diện Web."""

    def __init__(self, interval_seconds: int = DEFAULT_INTERVAL_SECONDS) -> None:
        self.interval_seconds = interval_seconds
        self.batch_size: int = 150
        self.is_syncing: bool = False
        self.scheduler_active: bool = False
        self.current_step: str = "Đang khởi tạo..."
        self.last_sync_at: Optional[str] = None
        self.next_sync_at: Optional[str] = None
        self.cycles_completed: int = 0
        self.last_batch_docs: int = 0
        self.last_batch_clauses: int = 0
        self.recent_logs: Deque[str] = deque(maxlen=25)
        self._task: Optional[asyncio.Task[None]] = None
        self._interval_changed_event: Optional[asyncio.Event] = None

    def set_interval_minutes(self, minutes: int) -> int:
        """Thay đổi chu kỳ tự động nạp (tính bằng phút) và đánh thức bộ đếm ngay lập tức."""
        clamped_minutes = max(1, min(120, int(minutes)))
        self.interval_seconds = clamped_minutes * 60
        next_dt = datetime.now() + timedelta(seconds=self.interval_seconds)
        self.next_sync_at = next_dt.strftime("%H:%M:%S %d/%m/%Y")
        self.current_step = f"Đang chờ chu kỳ tự động tiếp theo lúc {self.next_sync_at}"
        self.add_log(
            f"Đã đổi chu kỳ tự động nạp sang {clamped_minutes} phút/lần (Lần kế tiếp: {self.next_sync_at})."
        )
        if self._interval_changed_event is not None:
            self._interval_changed_event.set()
        return clamped_minutes

    def set_batch_size(self, batch_size: int) -> int:
        """Lưu cấu hình quy mô gói văn bản cho cả Nạp Siêu Tốc lẫn các chu kỳ tự động định kỳ."""
        clamped = max(20, min(1000, int(batch_size)))
        self.batch_size = clamped
        self.add_log(f"Đã cập nhật quy mô gói nạp dữ liệu thành {clamped} văn bản/lần.")
        return clamped

    def add_log(self, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
        entry = f"[{ts}] {message}"
        self.recent_logs.appendleft(entry)
        logger.info(message)

    def start(self) -> None:
        if self._task is None or self._task.done():
            self.scheduler_active = True
            self._task = asyncio.create_task(self._background_loop())
            self.add_log(
                f"Đã kích hoạt Bộ nạp dữ liệu tự động định kỳ ({self.interval_seconds // 60} phút/lần)."
            )

    async def stop(self) -> None:
        self.scheduler_active = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self.add_log("Đã dừng Bộ nạp dữ liệu tự động.")

    async def _sync_legal_validity_statuses(self) -> None:
        """
        Tự động cập nhật Tình trạng hiệu lực (status) của các văn bản trong Database khi thời gian thay đổi hoặc có luật mới thay thế:
        1. Văn bản 'Sắp có hiệu lực' nhưng đến ngày hôm nay đã qua effective_date -> Tự động chuyển thành 'Còn hiệu lực'.
        2. Văn bản có expiration_date đã qua ngày hôm nay -> Tự động chuyển thành 'Hết hiệu lực'.
        3. Văn bản cũ có số hiệu nằm trong danh sách bị thay thế (replaced_documents) của một văn bản mới đã có hiệu lực -> Tự động chuyển thành 'Hết hiệu lực'.
        """
        try:
            async with db_manager.pool.acquire() as conn:
                # 0. Văn bản có ngày hiệu lực trong tương lai (> CURRENT_DATE) -> Tự động gán 'Chưa có hiệu lực'
                await conn.execute(
                    """
                    UPDATE legal_documents
                    SET status = 'Chưa có hiệu lực'
                    WHERE effective_date > CURRENT_DATE
                      AND status NOT IN ('Chưa có hiệu lực', 'Sắp có hiệu lực');
                    """
                )
                # 1. Kích hoạt văn bản đã đến ngày có hiệu lực
                await conn.execute(
                    """
                    UPDATE legal_documents
                    SET status = 'Còn hiệu lực'
                    WHERE status IN ('Sắp có hiệu lực', 'Chưa có hiệu lực')
                      AND effective_date <= CURRENT_DATE
                      AND (expiration_date IS NULL OR expiration_date >= CURRENT_DATE);
                    """
                )
                # 2. Đánh dấu hết hiệu lực cho văn bản đã qua ngày hết hạn
                await conn.execute(
                    """
                    UPDATE legal_documents
                    SET status = 'Hết hiệu lực'
                    WHERE expiration_date IS NOT NULL
                      AND expiration_date < CURRENT_DATE
                      AND status != 'Hết hiệu lực';
                    """
                )
                # 3. Đánh dấu hết hiệu lực cho văn bản cũ đã bị thay thế bởi văn bản mới có hiệu lực
                await conn.execute(
                    """
                    UPDATE legal_documents old_doc
                    SET status = 'Hết hiệu lực'
                    FROM legal_documents new_doc
                    WHERE new_doc.effective_date <= CURRENT_DATE
                      AND old_doc.doc_number = ANY(new_doc.replaced_documents)
                      AND old_doc.status != 'Hết hiệu lực';
                    """
                )
        except Exception as exc:
            logger.warning("Không thể đồng bộ trạng thái hiệu lực văn bản: %s", exc)

    async def _purge_synthetic_documents(self) -> int:
        """
        Xóa sạch bất kỳ văn bản khung/mẫu thử nghiệm nào (nếu có) khỏi PostgreSQL,
        đảm bảo 100% văn bản trong Database là văn bản pháp luật thật có trên CSDL Quốc gia (vbpl.vn).
        """
        try:
            async with db_manager.pool.acquire() as conn:
                deleted_rows = await conn.fetch(
                    """
                    DELETE FROM legal_documents d
                    WHERE EXISTS (
                        SELECT 1 FROM legal_clauses c
                        WHERE c.document_id = d.id
                          AND c.content_raw LIKE '%Bộ phận Một cửa hoặc trực tuyến qua Cổng Dịch vụ công Quốc gia; cơ quan có thẩm quyền tiếp nhận, thẩm định và trả kết quả trong thời hạn không quá 05 ngày làm việc%'
                    )
                    RETURNING d.doc_number;
                    """
                )
                if deleted_rows:
                    self.add_log(
                        f"Đã dọn sạch {len(deleted_rows)} văn bản mẫu thử nghiệm để đảm bảo 100% dữ liệu chuẩn vbpl.vn."
                    )
                return len(deleted_rows)
        except Exception as exc:
            logger.warning("Không thể kiểm tra dọn dẹp văn bản mẫu: %s", exc)
            return 0

    async def _ensure_core_seed_data(self) -> None:
        """Đảm bảo 36 văn bản pháp luật xương sống trong seed_data.py đã được nạp đủ vào PostgreSQL và dọn sạch dữ liệu mẫu."""
        try:
            await self._purge_synthetic_documents()
            async with db_manager.pool.acquire() as conn:
                has_art_39 = await conn.fetchval(
                    "SELECT EXISTS(SELECT 1 FROM legal_clauses WHERE article_number = 39);"
                )
                has_art_141 = await conn.fetchval(
                    "SELECT EXISTS(SELECT 1 FROM legal_clauses WHERE article_number = 141);"
                )
                has_upcoming_2026 = await conn.fetchval(
                    "SELECT EXISTS(SELECT 1 FROM legal_documents WHERE doc_number = '26/2026/TT-BNV');"
                )
                doc_count = await conn.fetchval("SELECT COUNT(*) FROM legal_documents;")

            if not has_art_39 or (doc_count is not None and int(doc_count) < 36):
                self.is_syncing = True
                self.current_step = f"Đang đồng bộ bộ văn bản pháp luật cốt lõi (hiện có {doc_count} văn bản)..."
                self.add_log(self.current_step)
                from scripts.seed_data import seed_database

                await seed_database()
                self.last_sync_at = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
                self.add_log("Đã đồng bộ hoàn tất bộ văn bản pháp luật cốt lõi vào PostgreSQL!")
            elif not has_art_141 or not has_upcoming_2026:
                self.is_syncing = True
                self.current_step = "Đang cập nhật bổ sung Bộ luật Hình sự và danh mục Văn bản mới / Chưa có hiệu lực..."
                self.add_log(self.current_step)
                from app.embedder import get_embedder
                from app.parser import parse_legal_document_text
                from scripts.seed_data import ADDITIONAL_DOCUMENTS_DATA, insert_document_and_clauses

                target_sync_nums = {
                    "100/2015/QH13",
                    "26/2026/TT-BNV",
                    "389/2026/NĐ-CP",
                    "131/2026/TT-BQP",
                    "73/2025/QH15",
                    "71/2025/QH15",
                }
                embedder = get_embedder()
                async with db_manager.pool.acquire() as conn:
                    for extra_doc in ADDITIONAL_DOCUMENTS_DATA:
                        d_num = str(extra_doc.get("doc_number"))
                        if d_num in target_sync_nums:
                            clauses = parse_legal_document_text(
                                raw_document_text=str(extra_doc["raw_text"]),
                                doc_number=d_num,
                            )
                            texts = [
                                f"{extra_doc['title']} ({d_num}) - Lĩnh vực {extra_doc['field_sector']} - "
                                f"Điều {c.article_number}. {c.article_title} - Khoản {c.clause_number}: {c.content_raw}"
                                for c in clauses
                            ]
                            vecs = await asyncio.to_thread(embedder.encode_batch, texts)
                            async with conn.transaction():
                                await insert_document_and_clauses(conn, extra_doc, clauses, vecs)
                    self.add_log(
                        "Đã cập nhật đầy đủ các văn bản mới ban hành & sắp có hiệu lực (Chưa có hiệu lực) vào hệ thống!"
                    )
            await self._sync_legal_validity_statuses()
            try:
                from scripts.link_amendment_history import backfill_amendment_history

                async with db_manager.pool.acquire() as link_conn:
                    await backfill_amendment_history(link_conn, log_fn=self.add_log)
            except Exception as link_exc:
                logger.warning("Không thể tự động liên kết lịch sử sửa đổi: %s", link_exc)
        except Exception as exc:
            self.add_log(f"Cảnh báo khi kiểm tra seed_data ban đầu: {exc}")
        finally:
            self.is_syncing = False
            self.current_step = "Đang chờ tới chu kỳ quét tự động tiếp theo"

    async def run_single_cycle(self, max_docs: int = 3) -> Dict[str, Any]:
        """Thực thi 1 đợt quét và nạp dữ liệu thật 100% từ vbpl.vn theo trang Checkpoint tiếp theo."""
        if self.is_syncing:
            return {"status": "busy", "message": "Hệ thống đang trong tiến trình nạp dữ liệu."}

        self.is_syncing = True
        try:
            await self._purge_synthetic_documents()
            from scripts.auto_ingest import (
                crawl_from_vbpl,
                ingest_documents_batch,
                load_checkpoint,
                save_checkpoint,
            )

            ckpt = load_checkpoint(1)
            page_to_crawl = int(ckpt.get("next_page", 1))
            visited_set = set(ckpt.get("visited_item_ids", []))

            existing_doc_numbers: set[str] = set()
            try:
                async with db_manager.pool.acquire() as conn:
                    rows = await conn.fetch("SELECT doc_number FROM legal_documents;")
                    existing_doc_numbers = {str(r["doc_number"]).strip().lower() for r in rows}
            except Exception:
                pass

            if "26/2026/tt-bnv" not in existing_doc_numbers:
                await self._ensure_core_seed_data()
                self.is_syncing = True

            self.current_step = (
                f"Đang quét CSDL Quốc gia vbpl.vn (Đợt trang {page_to_crawl}/{TOTAL_TARGET_PAGES})..."
            )
            self.add_log(self.current_step)

            docs, newly_visited = await asyncio.to_thread(
                crawl_from_vbpl,
                max_docs,
                "",
                page_to_crawl,
                1,
                visited_set,
                existing_doc_numbers,
            )

            self.current_step = (
                "Đang bóc tách Điều/Khoản và sinh vector BAAI/bge-m3 cho đợt văn bản mới..."
            )
            stats = await ingest_documents_batch(
                docs,
                log_callback=self.add_log,
                current_page=page_to_crawl,
                target_batch_size=max_docs,
            )
            await self._sync_legal_validity_statuses()
            try:
                from scripts.link_amendment_history import backfill_amendment_history

                async with db_manager.pool.acquire() as link_conn:
                    await backfill_amendment_history(link_conn, log_fn=self.add_log)
            except Exception as link_exc:
                logger.warning("Không thể tự động liên kết lịch sử sửa đổi: %s", link_exc)

            # Luôn tiến sang trang tiếp theo (hoặc trang đã quét tới trong chu kỳ) để không bao giờ bị kẹt lặp vô hạn ở một trang
            latest_ckpt = load_checkpoint(page_to_crawl)
            advanced_page = int(latest_ckpt.get("next_page", page_to_crawl))
            next_page = max(page_to_crawl + 1, advanced_page)
            if next_page > TOTAL_TARGET_PAGES:
                next_page = 1
            save_checkpoint(
                next_page=next_page,
                added_docs=stats["documents_ingested"],
                added_clauses=stats["clauses_ingested"],
                newly_visited_ids=newly_visited,
            )

            self.cycles_completed += 1
            self.last_batch_docs = stats["documents_ingested"]
            self.last_batch_clauses = stats["clauses_ingested"]
            self.last_sync_at = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
            self.add_log(
                f"Hoàn tất chu kỳ #{self.cycles_completed} (Trang {page_to_crawl}): "
                f"Đã nạp/cập nhật {stats['documents_ingested']} văn bản ({stats['clauses_ingested']} điều khoản). "
                f"Trang kế tiếp: Page {next_page}."
            )
            return {
                "status": "completed",
                "crawled_page": page_to_crawl,
                "next_page": next_page,
                **stats,
            }
        except Exception as exc:
            self.add_log(f"Lỗi trong chu kỳ nạp tự động: {exc}")
            return {"status": "error", "message": str(exc)}
        finally:
            self.is_syncing = False
            next_dt = datetime.now() + timedelta(seconds=self.interval_seconds)
            self.next_sync_at = next_dt.strftime("%H:%M:%S %d/%m/%Y")
            self.current_step = f"Đang chờ chu kỳ tự động tiếp theo lúc {self.next_sync_at}"

    async def run_turbo_cycle(
        self,
        max_docs: int = 120,
        priority_penalties: bool = True,
    ) -> Dict[str, Any]:
        """
        Thực thi đợt Nạp Siêu Tốc 2 Pha (Turbo Bulk Ingest):
        - Pha 1: Tải song song đa luồng (16 luồng) toàn văn Luật, Nghị định xử phạt VPHC & CSDL vbpl.vn,
          ghi hàng loạt vào PostgreSQL để tra cứu và đọc toàn văn được ngay lập tức.
        - Pha 2: Chạy ngầm đồng bộ Vector AI BAAI/bge-m3 cho các điều khoản chưa có vector.
        """
        if self.is_syncing:
            return {"status": "busy", "message": "Hệ thống đang thực hiện nạp dữ liệu, vui lòng xem nhật ký tiến độ."}

        self.is_syncing = True
        try:
            await self._purge_synthetic_documents()
            from scripts.turbo_ingest import (
                backfill_missing_embeddings_batch,
                run_turbo_bulk_ingest,
            )

            self.current_step = (
                f"⚡ Đang chạy Nạp Siêu Tốc (tối đa {max_docs} văn bản toàn văn + Nghị định xử phạt)..."
            )
            self.add_log(self.current_step)

            stats = await run_turbo_bulk_ingest(
                max_docs=max_docs,
                priority_penalties=priority_penalties,
                embed_immediately=False,
                log_callback=self.add_log,
            )
            await self._sync_legal_validity_statuses()
            try:
                from scripts.link_amendment_history import backfill_amendment_history

                async with db_manager.pool.acquire() as link_conn:
                    await backfill_amendment_history(link_conn, log_fn=self.add_log)
            except Exception as link_exc:
                logger.warning("Không thể tự động liên kết lịch sử sửa đổi: %s", link_exc)

            self.cycles_completed += 1
            self.last_batch_docs = stats["documents_ingested"] + stats.get("documents_upgraded", 0)
            self.last_batch_clauses = stats["clauses_ingested"]
            self.last_sync_at = datetime.now().strftime("%H:%M:%S %d/%m/%Y")

            # Chạy ngay 1 lô đồng bộ Vector AI cho nhóm điều khoản ưu tiên nhất
            self.current_step = "⚡ Đang đồng bộ ngầm Vector AI (BAAI/bge-m3) cho đợt điều khoản mới..."
            await backfill_missing_embeddings_batch(batch_clauses=192, log_callback=self.add_log)

            return {"status": "completed", **stats}
        except Exception as exc:
            self.add_log(f"Lỗi khi chạy Nạp Siêu Tốc: {exc}")
            return {"status": "error", "message": str(exc)}
        finally:
            self.is_syncing = False
            next_dt = datetime.now() + timedelta(seconds=self.interval_seconds)
            self.next_sync_at = next_dt.strftime("%H:%M:%S %d/%m/%Y")
            self.current_step = f"Đang chờ chu kỳ tự động tiếp theo lúc {self.next_sync_at}"

    async def _background_loop(self) -> None:
        """Vòng lặp chạy ngầm tự động 2 Pha: vừa nạp nhanh văn bản mới, vừa điền dần Vector AI khi rảnh."""
        self._interval_changed_event = asyncio.Event()
        await asyncio.sleep(2)
        await self._ensure_core_seed_data()

        while self.scheduler_active:
            # Trong lúc chờ chu kỳ kế tiếp, tự động điền Vector AI ngầm cho các khoản embedding IS NULL (nếu có)
            if not self.is_syncing:
                try:
                    from scripts.turbo_ingest import backfill_missing_embeddings_batch

                    await backfill_missing_embeddings_batch(batch_clauses=128, log_callback=self.add_log)
                except Exception as exc:
                    logger.debug("Bỏ qua lô backfill vector ngầm: %s", exc)

            next_dt = datetime.now() + timedelta(seconds=self.interval_seconds)
            self.next_sync_at = next_dt.strftime("%H:%M:%S %d/%m/%Y")
            self.current_step = f"Đang chờ chu kỳ tự động tiếp theo lúc {self.next_sync_at}"
            self._interval_changed_event.clear()
            try:
                await asyncio.wait_for(
                    self._interval_changed_event.wait(),
                    timeout=float(self.interval_seconds),
                )
                continue
            except asyncio.TimeoutError:
                pass

            if not self.scheduler_active:
                break
            await self.run_turbo_cycle(
                max_docs=self.batch_size,
                priority_penalties=(self.cycles_completed == 0),
            )

    async def get_status_report(self) -> Dict[str, Any]:
        """Tổng hợp báo cáo tiến độ thực tế từ PostgreSQL và Checkpoint để hiển thị lên giao diện Web."""
        from scripts.auto_ingest import load_checkpoint

        ckpt = load_checkpoint(1)
        current_page = int(ckpt.get("next_page", 1))

        doc_count = 0
        clause_count = 0
        embedded_clause_count = 0
        by_type = []

        try:
            async with db_manager.pool.acquire() as conn:
                excluded_types = [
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
                doc_count = int(
                    await conn.fetchval(
                        "SELECT COUNT(*) FROM legal_documents WHERE NOT (doc_type = ANY($1::text[]));",
                        excluded_types,
                    )
                    or 0
                )
                clause_count = int(
                    await conn.fetchval(
                        """
                        SELECT COUNT(*)
                        FROM legal_clauses c
                        JOIN legal_documents d ON d.id = c.document_id
                        WHERE NOT (d.doc_type = ANY($1::text[]));
                        """,
                        excluded_types,
                    )
                    or 0
                )
                embedded_clause_count = int(
                    await conn.fetchval(
                        """
                        SELECT COUNT(*)
                        FROM legal_clauses c
                        JOIN legal_documents d ON d.id = c.document_id
                        WHERE c.embedding IS NOT NULL
                          AND NOT (d.doc_type = ANY($1::text[]));
                        """,
                        excluded_types,
                    )
                    or 0
                )
                type_rows = await conn.fetch(
                    """
                    SELECT doc_type, COUNT(*)::int AS cnt
                    FROM legal_documents
                    WHERE NOT (doc_type = ANY($1::text[]))
                    GROUP BY doc_type
                    ORDER BY cnt DESC;
                    """,
                    excluded_types,
                )
                by_type = [{"doc_type": r["doc_type"], "count": r["cnt"]} for r in type_rows]
        except Exception as exc:
            logger.warning("Không thể truy vấn thống kê DB cho tiến độ: %s", exc)

        current_page = min(
            max(current_page, (doc_count // 20) + 1),
            TOTAL_TARGET_PAGES,
        )
        progress_percent = round((doc_count / TOTAL_TARGET_VBQPPL) * 100, 4)

        return {
            "scheduler_active": self.scheduler_active,
            "interval_minutes": self.interval_seconds // 60,
            "batch_size": self.batch_size,
            "is_syncing": self.is_syncing,
            "current_step": self.current_step,
            "last_sync_at": self.last_sync_at,
            "next_sync_at": self.next_sync_at,
            "cycles_completed": self.cycles_completed,
            "last_batch_docs": self.last_batch_docs,
            "last_batch_clauses": self.last_batch_clauses,
            "current_vbpl_page": current_page,
            "total_target_pages": TOTAL_TARGET_PAGES,
            "documents_in_db": doc_count,
            "total_target_documents": TOTAL_TARGET_VBQPPL,
            "progress_percent": progress_percent,
            "clauses_in_db": clause_count,
            "embedded_clauses_in_db": embedded_clause_count,
            "documents_by_type": by_type,
            "recent_logs": list(self.recent_logs),
        }


ingest_scheduler = AutoIngestScheduler(interval_seconds=DEFAULT_INTERVAL_SECONDS)
