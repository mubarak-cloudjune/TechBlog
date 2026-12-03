"""Idempotently create missing or stale embeddings for published articles."""

from __future__ import annotations

import argparse

from sqlalchemy import select

from app.database.connection import SessionLocal
from app.models.article import Article, ArticleStatus
from app.services.embedding_service import ArticleEmbeddingService


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int, default=8, help="Articles per progress batch.")
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be at least 1")

    failed: list[str] = []
    processed = 0
    with SessionLocal() as db:
        articles = list(
            db.scalars(
                select(Article)
                .where(Article.status == ArticleStatus.PUBLISHED.value)
                .order_by(Article.published_at, Article.id)
            )
        )
        service = ArticleEmbeddingService(db)
        for offset in range(0, len(articles), args.batch_size):
            batch = articles[offset : offset + args.batch_size]
            for article in batch:
                if not service.refresh_article(article):
                    failed.append(article.slug)
                processed += 1
            print(f"Processed {processed}/{len(articles)} published articles.")

    if failed:
        print(f"Embedding generation failed for {len(failed)} article(s): {', '.join(failed)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
