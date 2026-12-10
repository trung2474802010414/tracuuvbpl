"""Wrapper quản lý mô hình BAAI/bge-m3 sinh vector embedding 1024 chiều cho tiếng Việt."""

from __future__ import annotations

import logging
import os
import threading
from collections import OrderedDict
from typing import List, Optional

import numpy as np
import torch
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("smart_legal.embedder")

EMBEDDING_MODEL_NAME: str = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-m3")
EMBEDDING_DIM: int = int(os.getenv("EMBEDDING_DIM", "1024"))


class LegalEmbedder:
    """Singleton tải và sinh vector 1024 chiều bằng mô hình đa ngôn ngữ BAAI/bge-m3."""

    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME) -> None:
        self.model_name = model_name
        self._model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self._query_cache: "OrderedDict[str, List[float]]" = OrderedDict()
        self._cache_lock = threading.Lock()
        self._load_lock = threading.Lock()

    def _load_model(self) -> None:
        if self._model is not None:
            return
        with self._load_lock:
            if self._model is not None:
                return

            logger.info(
                "Đang tải mô hình embedding '%s' trên thiết bị '%s'...",
                self.model_name,
                self.device,
            )
            # Ưu tiên nạp từ bộ đệm cục bộ (HF_HUB_OFFLINE=1 trước khi import sentence_transformers)
            # để tránh mất 3-5s kiểm tra mạng HuggingFace
            prev_hf_offline = os.environ.get("HF_HUB_OFFLINE")
            try:
                os.environ["HF_HUB_OFFLINE"] = "1"
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(
                    self.model_name,
                    device=self.device,
                    local_files_only=True,
                )
            except Exception:
                if prev_hf_offline is None:
                    os.environ.pop("HF_HUB_OFFLINE", None)
                else:
                    os.environ["HF_HUB_OFFLINE"] = prev_hf_offline
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.model_name, device=self.device)
            finally:
                if prev_hf_offline is None:
                    os.environ.pop("HF_HUB_OFFLINE", None)
                else:
                    os.environ["HF_HUB_OFFLINE"] = prev_hf_offline

            self._model.max_seq_length = int(os.getenv("EMBEDDING_MAX_SEQ_LEN", "512"))
            if self.device == "cuda":
                try:
                    self._model.half()
                except Exception:
                    pass
            logger.info(
                "Đã tải xong mô hình '%s' (1024 chiều, max_seq_length=%d).",
                self.model_name,
                self._model.max_seq_length,
            )

    def encode_text(self, text: str) -> List[float]:
        """Mã hóa một chuỗi văn bản đơn lẻ thành vector 1024 chiều (có LRU cache trong RAM cho truy vấn lặp lại)."""
        key = text.strip().lower()[:500]
        with self._cache_lock:
            cached = self._query_cache.get(key)
            if cached is not None:
                self._query_cache.move_to_end(key)
                return cached

        vec = self.encode_batch([text], batch_size=1)[0]
        with self._cache_lock:
            self._query_cache[key] = vec
            if len(self._query_cache) > 256:
                self._query_cache.popitem(last=False)
        return vec

    def encode_batch(self, texts: List[str], batch_size: int = 32) -> List[List[float]]:
        """Mã hóa danh sách văn bản thành danh sách vector 1024 chiều tốc độ cao."""
        if not texts:
            return []
        self._load_model()
        assert self._model is not None

        cleaned_texts = [t.strip().replace("\n", " ")[:2200] for t in texts]
        with torch.inference_mode():
            embeddings = self._model.encode(
                cleaned_texts,
                batch_size=batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
                convert_to_numpy=True,
            )

        # Đảm bảo kích thước vector luôn đúng 1024 chiều
        if embeddings.shape[1] != EMBEDDING_DIM:
            logger.warning(
                "Kích thước vector trả về (%d) khác với EMBEDDING_DIM (%d). Đang điều chỉnh...",
                embeddings.shape[1],
                EMBEDDING_DIM,
            )
            adjusted = np.zeros((embeddings.shape[0], EMBEDDING_DIM), dtype=np.float32)
            min_dim = min(embeddings.shape[1], EMBEDDING_DIM)
            adjusted[:, :min_dim] = embeddings[:, :min_dim]
            embeddings = adjusted

        return embeddings.astype(np.float32).tolist()


_embedder_instance: Optional[LegalEmbedder] = None


def get_embedder() -> LegalEmbedder:
    """Trả về singleton instance của LegalEmbedder."""
    global _embedder_instance
    if _embedder_instance is None:
        _embedder_instance = LegalEmbedder()
    return _embedder_instance
