from __future__ import annotations

from collections import Counter

from app.cli.demo_content import ARTICLES, CATEGORIES
from app.cli.seed_bge_demo import (
    AUTHOR_PROFILES,
    READER_PROFILES,
    _article_sections,
    _slug,
)


def test_demo_dataset_has_one_hundred_substantive_articles_across_ten_categories() -> None:
    assert len(CATEGORIES) == 10
    assert len(ARTICLES) == 100
    assert Counter(article.category_slug for article in ARTICLES) == {
        category.slug: 10 for category in CATEGORIES
    }

    for article in ARTICLES:
        assert len(article.title) > 25
        assert len(article.subtitle) > 20
        assert len(article.problem) > 100
        assert len(article.design) > 100
        assert len(article.tradeoff) > 70
        assert len(article.evaluation) > 70
        assert len(article.tags) >= 3


def test_demo_reader_profiles_are_distinct_and_article_sections_preserve_context() -> None:
    assert len(AUTHOR_PROFILES) == 10
    assert len(READER_PROFILES) == 10
    assert len({profile["categories"] for profile in READER_PROFILES}) == 10
    assert all(not name.startswith("DEMO ") for name, _bio in AUTHOR_PROFILES)
    assert all(not article.title.startswith("[DEMO]") for article in ARTICLES)

    article = ARTICLES[0]
    sections = _article_sections(article)

    assert [section["id"] for section in sections] == [
        "problem",
        "approach",
        "tradeoffs",
        "evaluation",
    ]
    assert all(section["paragraphs"] for section in sections)
    assert _slug("RAG & Embeddings") == "rag-embeddings"
