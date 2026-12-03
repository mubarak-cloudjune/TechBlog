"""Local BGE-M3 embedding generation and safe article synchronization."""

from __future__ import annotations

import hashlib
import logging
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.article import Article, ArticleStatus
from app.models.article_embedding import ArticleEmbedding
from app.repositories.article_embedding_repository import vector_storage_available

logger = logging.getLogger("techblog.embeddings")

_missing_storage_warned = False


def _warn_missing_storage() -> None:
    """Warn once per process; publishing must never fail because of embeddings."""
    global _missing_storage_warned
    if _missing_storage_warned:
        return
    _missing_storage_warned = True
    logger.warning(
        "Vector storage is unavailable (pgvector extension or article_embeddings "
        "table missing). Article publishing continues without embeddings; run "
        "`alembic upgrade head` once pgvector is installed."
    )


@lru_cache(maxsize=1)
def _load_model(model_name: str, device_setting: str, dimension: int) -> Any:
    """Load one model per process; expensive model weights are never loaded per request."""
    import torch
    from sentence_transformers import SentenceTransformer

    device = device_setting
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(model_name, device=device)
    actual_dimension = model.get_sentence_embedding_dimension()
    if actual_dimension != dimension:
        raise ValueError(
            f"Embedding model returned {actual_dimension} dimensions; expected {dimension}."
        )
    return model


class LocalEmbeddingService:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        model: Any | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._model = model

    def encode(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.settings.embedding_enabled:
            raise RuntimeError("Local embeddings are disabled.")

        model = self._model or _load_model(
            self.settings.embedding_model,
            self.settings.embedding_device,
            self.settings.embedding_dimension,
        )
        self._model = model
        vectors = model.encode(
            texts,
            batch_size=self.settings.embedding_batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        result = vectors.tolist()
        if len(result) != len(texts) or any(
            len(vector) != self.settings.embedding_dimension for vector in result
        ):
            raise ValueError("The embedding model returned vectors with an invalid shape.")
        return result


def article_section_texts(article: Article) -> list[tuple[str, str]]:
    """Build bounded, section-addressable text without embedding code or markup."""
    category = article.category.name if article.category else ""
    tags = ", ".join(tag.name for tag in article.tags)
    prefix = "\n".join(
        part
        for part in (
            f"Title: {article.title}",
            f"Subtitle: {article.subtitle}" if article.subtitle else "",
            f"Excerpt: {article.excerpt}" if article.excerpt else "",
            f"Category: {category}" if category else "",
            f"Tags: {tags}" if tags else "",
        )
        if part
    )
    sections: list[tuple[str, str]] = []
    for index, section in enumerate(article.sections):
        body = "\n\n".join(
            value.strip()
            for value in [section.get("heading", ""), *section.get("paragraphs", []), section.get("callout", "")]
            if isinstance(value, str) and value.strip()
        )
        if body:
            section_id = str(section.get("id") or f"section-{index + 1}")
            sections.append((section_id, f"{prefix}\n\n{body}"[:6000]))
    if not sections and prefix:
        sections.append(("article", prefix[:6000]))
    return sections


class ArticleEmbeddingService:
    """Idempotently upsert section vectors; embedding errors never unpublish content."""

    def __init__(
        self,
        db: Session,
        *,
        settings: Settings | None = None,
        embedder: LocalEmbeddingService | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.embedder = embedder or LocalEmbeddingService(self.settings)

    def refresh_article(self, article: Article) -> bool:
        if not vector_storage_available(self.db):
            _warn_missing_storage()
            return False
        try:
            if article.status != ArticleStatus.PUBLISHED.value or not self.settings.embedding_enabled:
                self.db.query(ArticleEmbedding).filter_by(article_id=article.id).delete()
                self.db.commit()
                return True

            chunks = article_section_texts(article)
            hashes = {
                section_id: hashlib.sha256(text.encode("utf-8")).hexdigest()
                for section_id, text in chunks
            }
            existing = {
                row.section_id: row
                for row in self.db.scalars(
                    select(ArticleEmbedding).where(ArticleEmbedding.article_id == article.id)
                )
            }
            stale = [
                (section_id, text)
                for section_id, text in chunks
                if (
                    section_id not in existing
                    or existing[section_id].content_hash != hashes[section_id]
                    or existing[section_id].model_name != self.settings.embedding_model
                )
            ]
            vectors = self.embedder.encode([text for _, text in stale]) if stale else []
            for (section_id, _text), vector in zip(stale, vectors, strict=True):
                row = existing.get(section_id)
                if row is None:
                    row = ArticleEmbedding(article_id=article.id, section_id=section_id)
                    self.db.add(row)
                row.model_name = self.settings.embedding_model
                row.content_hash = hashes[section_id]
                row.embedding = vector

            retained = set(hashes)
            for section_id, row in existing.items():
                if section_id not in retained:
                    self.db.delete(row)
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            logger.exception("article embedding refresh failed for article %s", article.id)
            return False


@lru_cache(maxsize=1)
def get_local_embedding_service() -> LocalEmbeddingService:
    return LocalEmbeddingService()
