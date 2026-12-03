"""Article APIs: creation, discovery, JSONB validation, workflow and deletion."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.content_helpers import (
    article_payload,
    auth,
    create_article,
    make_author,
    make_user,
    publish,
    seed_catalog,
    set_counts,
)

FRONTEND_FIELDS = {
    "id",
    "slug",
    "title",
    "subtitle",
    "excerpt",
    "category",
    "categoryLabel",
    "tone",
    "tags",
    "authorId",
    "publishedAt",
    "readingTimeMinutes",
    "viewsCount",
    "likesCount",
    "featured",
    "trendingRank",
    "trendingDelta",
    "coverIllustration",
    "sections",
    "status",
    "author",
}


@pytest.fixture()
def catalog() -> None:
    seed_catalog()


@pytest.fixture()
def author_user():
    user = make_user(role="author", name="Ada Lovelace")
    make_author(user, name="Ada Lovelace")
    return user


@pytest.fixture()
def editor():
    return make_user(role="editor", name="Editorial Desk")


# --------------------------------------------------------------- creation ---
def test_create_draft_matches_the_frontend_article_contract(
    client: TestClient, catalog: None, author_user
) -> None:
    created = create_article(client, author_user)

    assert FRONTEND_FIELDS <= set(created)
    assert created["status"] == "draft"
    assert created["publishedAt"] is None
    assert created["slug"] == "speculative-decoding-at-scale"
    assert created["category"] == "artificial-intelligence"
    assert created["categoryLabel"] == "Artificial Intelligence"
    assert created["tone"] == "blue"
    assert created["tags"] == ["Inference"]
    assert created["featured"] is False
    assert created["viewsCount"] == 0 and created["likesCount"] == 0
    assert created["readingTimeMinutes"] >= 1
    assert created["trendingDelta"] is None
    assert created["coverIllustration"] == "neural"
    assert created["author"]["name"] == "Ada Lovelace"
    # JSONB is returned as structured JSON, never a serialized string.
    assert isinstance(created["sections"], list)
    assert created["sections"][0]["id"] == "section-1"
    assert created["sections"][1]["codeBlock"] == {
        "filename": "example.py",
        "language": "python",
        "code": "print('Hello Tech Blog')",
    }


def test_authoring_list_includes_own_unpublished_articles_only(
    client: TestClient, catalog: None, author_user
) -> None:
    own = create_article(client, author_user)
    other_user = make_user(role="author", name="Grace Hopper")
    make_author(other_user, name="Grace Hopper")
    other = create_article(client, other_user)

    response = client.get("/api/v1/articles/mine", headers=auth(author_user))

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == own["id"]
    assert response.json()["items"][0]["status"] == "draft"
    assert response.json()["items"][0]["id"] != other["id"]


def test_reader_cannot_open_authoring_list(client: TestClient) -> None:
    reader = make_user(role="reader", name="A Reader")

    response = client.get("/api/v1/articles/mine", headers=auth(reader))

    assert response.status_code == 403


def test_generated_slug_is_uniquified(client: TestClient, catalog: None, author_user) -> None:
    first = create_article(client, author_user)
    second = create_article(client, author_user)

    assert first["slug"] == "speculative-decoding-at-scale"
    assert second["slug"] == "speculative-decoding-at-scale-2"


def test_duplicate_explicit_slug_is_rejected(
    client: TestClient, catalog: None, author_user
) -> None:
    create_article(client, author_user, slug="my-article")
    response = client.post(
        "/api/v1/articles",
        json=article_payload(slug="my-article", title="Another article"),
        headers=auth(author_user),
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SLUG_TAKEN"


def test_unknown_category_or_tag_is_rejected(
    client: TestClient, catalog: None, author_user
) -> None:
    bad_category = client.post(
        "/api/v1/articles",
        json=article_payload(category="astrology"),
        headers=auth(author_user),
    )
    assert bad_category.status_code == 422
    assert bad_category.json()["error"]["code"] == "UNKNOWN_CATEGORY"

    bad_tag = client.post(
        "/api/v1/articles",
        json=article_payload(tags=["Not A Tag"]),
        headers=auth(author_user),
    )
    assert bad_tag.status_code == 422
    assert bad_tag.json()["error"]["code"] == "UNKNOWN_TAGS"


# ----------------------------------------------------------- JSONB rules ---
@pytest.mark.parametrize(
    "sections",
    [
        [],
        [{"heading": "No id", "paragraphs": ["x"]}],
        [{"id": "section-1", "heading": "", "paragraphs": ["x"]}],
        [{"id": "section-1", "heading": "A", "paragraphs": [""]}],
        [{"id": "section-1", "heading": "A", "paragraphs": ["x"]}, {"id": "section-1", "heading": "B", "paragraphs": ["y"]}],
        [
            {
                "id": "section-1",
                "heading": "A",
                "paragraphs": ["x"],
                "codeBlock": {"filename": "a.py", "language": "python"},
            }
        ],
        [{"id": "Bad Id", "heading": "A", "paragraphs": ["x"]}],
    ],
)
def test_malformed_sections_are_rejected_before_storage(
    client: TestClient, catalog: None, author_user, sections: list[dict[str, Any]]
) -> None:
    response = client.post(
        "/api/v1/articles",
        json=article_payload(sections=sections),
        headers=auth(author_user),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_fields_in_sections_are_rejected(
    client: TestClient, catalog: None, author_user
) -> None:
    response = client.post(
        "/api/v1/articles",
        json=article_payload(
            sections=[
                {"id": "section-1", "heading": "A", "paragraphs": ["x"], "html": "<script>"}
            ]
        ),
        headers=auth(author_user),
    )

    assert response.status_code == 422


# ---------------------------------------------------------------- workflow --
def test_draft_is_invisible_to_the_public_but_visible_to_its_author(
    client: TestClient, catalog: None, author_user
) -> None:
    draft = create_article(client, author_user)

    listing = client.get("/api/v1/articles")
    assert listing.status_code == 200
    assert listing.json()["total"] == 0

    assert client.get(f"/api/v1/articles/{draft['slug']}").status_code == 404
    owned = client.get(f"/api/v1/articles/{draft['slug']}", headers=auth(author_user))
    assert owned.status_code == 200
    assert owned.json()["sections"][1]["heading"] == "Implementation"


def test_full_publishing_workflow(
    client: TestClient, catalog: None, author_user, editor
) -> None:
    draft = create_article(client, author_user)

    submitted = client.post(
        f"/api/v1/articles/{draft['id']}/submit-review", headers=auth(author_user)
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "in_review"

    # In review is still invisible publicly.
    assert client.get("/api/v1/articles").json()["total"] == 0

    published = publish(client, draft["id"], editor)
    assert published["status"] == "published"
    assert published["publishedAt"] is not None

    feed = client.get("/api/v1/articles").json()
    assert feed["total"] == 1
    assert feed["items"][0]["slug"] == draft["slug"]

    archived = client.post(
        f"/api/v1/articles/{draft['id']}/archive", headers=auth(editor)
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert client.get("/api/v1/articles").json()["total"] == 0
    assert client.get(f"/api/v1/articles/{draft['slug']}").status_code == 404


def test_submit_review_requires_a_draft(
    client: TestClient, catalog: None, author_user, editor
) -> None:
    article = create_article(client, author_user)
    publish(client, article["id"], editor)

    response = client.post(
        f"/api/v1/articles/{article['id']}/submit-review", headers=auth(author_user)
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"


def test_author_can_publish_own_article_but_not_others(
    client: TestClient, catalog: None, author_user
) -> None:
    article = create_article(client, author_user)
    other = make_user(role="author", name="Other Writer")
    make_author(other, name="Other Writer")

    forbidden = client.post(
        f"/api/v1/articles/{article['id']}/publish", headers=auth(other)
    )
    assert forbidden.status_code == 403

    allowed = client.post(
        f"/api/v1/articles/{article['id']}/publish", headers=auth(author_user)
    )
    assert allowed.status_code == 200


def test_publishing_twice_conflicts(
    client: TestClient, catalog: None, author_user, editor
) -> None:
    article = create_article(client, author_user)
    publish(client, article["id"], editor)

    again = client.post(f"/api/v1/articles/{article['id']}/publish", headers=auth(editor))

    assert again.status_code == 409


# ------------------------------------------------------------------ update --
def test_partial_update_preserves_omitted_fields(
    client: TestClient, catalog: None, author_user
) -> None:
    article = create_article(client, author_user, subtitle="Keep me")

    response = client.patch(
        f"/api/v1/articles/{article['id']}",
        json={"title": "A Better Title"},
        headers=auth(author_user),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["title"] == "A Better Title"
    assert body["subtitle"] == "Keep me"
    assert body["slug"] == article["slug"]
    assert body["sections"] == article["sections"]
    assert body["updatedAt"] >= article["updatedAt"]


def test_patch_can_replace_sections_and_tags(
    client: TestClient, catalog: None, author_user
) -> None:
    article = create_article(client, author_user)

    response = client.patch(
        f"/api/v1/articles/{article['id']}",
        json={
            "sections": [{"id": "only", "heading": "Only", "paragraphs": ["One."]}],
            "tags": ["Transformers", "Testing"],
            "category": "python",
        },
        headers=auth(author_user),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert [section["id"] for section in body["sections"]] == ["only"]
    assert body["tags"] == ["Transformers", "Testing"]
    assert body["category"] == "python"
    assert body["categoryLabel"] == "Python"


def test_status_cannot_be_changed_through_patch(
    client: TestClient, catalog: None, author_user
) -> None:
    article = create_article(client, author_user)

    response = client.patch(
        f"/api/v1/articles/{article['id']}",
        json={"status": "published"},
        headers=auth(author_user),
    )

    assert response.status_code == 422
    assert any(
        detail["field"] == "status" for detail in response.json()["error"]["details"]
    )


def test_patch_unknown_article_is_404(client: TestClient, catalog: None, author_user) -> None:
    response = client.patch(
        "/api/v1/articles/00000000-0000-0000-0000-000000000000",
        json={"title": "Nope"},
        headers=auth(author_user),
    )

    assert response.status_code == 404


# ---------------------------------------------------------------- deletion --
def test_delete_draft_removes_it(client: TestClient, catalog: None, author_user) -> None:
    article = create_article(client, author_user)

    response = client.delete(f"/api/v1/articles/{article['id']}", headers=auth(author_user))

    assert response.status_code == 200
    assert response.json() == {
        "id": article["id"],
        "archived": False,
        "status": None,
        "message": "Article deleted",
    }
    assert client.get(f"/api/v1/articles/{article['slug']}", headers=auth(author_user)).status_code == 404


def test_delete_published_article_archives_it(
    client: TestClient, catalog: None, author_user, editor
) -> None:
    article = create_article(client, author_user)
    publish(client, article["id"], editor)

    response = client.delete(f"/api/v1/articles/{article['id']}", headers=auth(editor))

    assert response.status_code == 200
    body = response.json()
    assert body["archived"] is True
    assert body["status"] == "archived"

    # Still retrievable for the editorial team, gone from public discovery.
    preview = client.get(f"/api/v1/articles/{article['slug']}", headers=auth(editor))
    assert preview.status_code == 200
    assert client.get("/api/v1/articles").json()["total"] == 0


# ------------------------------------------------------------- discovery ----
@pytest.fixture()
def published_catalog(client: TestClient, catalog: None, author_user, editor):
    """Three published articles with distinct categories, tags and counters."""
    first = create_article(client, author_user, title="First Article", subtitle="Alpha")
    second = create_article(
        client, author_user, title="Second Article", tags=["Testing"], category="python"
    )
    third = create_article(
        client, author_user, title="Third Article", tags=["Transformers"], category="machine-learning"
    )
    for article in (first, second, third):
        publish(client, article["id"], editor)
    set_counts(first["id"], views=10, likes=1)
    set_counts(second["id"], views=50, likes=1)
    set_counts(third["id"], views=5, likes=9)
    return [first, second, third]


def test_pagination_metadata(client: TestClient, published_catalog) -> None:
    page_one = client.get("/api/v1/articles", params={"page": 1, "pageSize": 2}).json()

    assert page_one["total"] == 3
    assert page_one["page"] == 1
    assert page_one["pageSize"] == 2
    assert page_one["totalPages"] == 2
    assert len(page_one["items"]) == 2

    page_two = client.get("/api/v1/articles", params={"page": 2, "pageSize": 2}).json()
    assert len(page_two["items"]) == 1
    assert page_two["items"][0]["id"] not in {item["id"] for item in page_one["items"]}


def test_page_size_is_bounded(client: TestClient) -> None:
    assert client.get("/api/v1/articles", params={"pageSize": 500}).status_code == 422
    assert client.get("/api/v1/articles", params={"page": 0}).status_code == 422


def test_filters_by_category_tag_and_author(client: TestClient, published_catalog, author_user) -> None:
    python_only = client.get("/api/v1/articles", params={"category": "python"}).json()
    assert [item["title"] for item in python_only["items"]] == ["Second Article"]

    tagged = client.get("/api/v1/articles", params={"tag": "transformers"}).json()
    assert [item["title"] for item in tagged["items"]] == ["Third Article"]

    by_author = client.get(
        "/api/v1/articles", params={"authorId": published_catalog[0]["authorId"]}
    ).json()
    assert by_author["total"] == 3

    unknown = client.get("/api/v1/articles", params={"category": "nope"}).json()
    assert unknown["total"] == 0


def test_search_matches_text_and_tags(client: TestClient, published_catalog) -> None:
    by_title = client.get("/api/v1/articles", params={"search": "second"}).json()
    assert [item["title"] for item in by_title["items"]] == ["Second Article"]

    by_tag = client.get("/api/v1/articles", params={"search": "Transformers"}).json()
    assert [item["title"] for item in by_tag["items"]] == ["Third Article"]

    by_excerpt = client.get("/api/v1/articles", params={"search": "make inference faster"}).json()
    assert by_excerpt["total"] == 3


def test_search_combines_with_category_filter(client: TestClient, published_catalog) -> None:
    response = client.get(
        "/api/v1/articles", params={"search": "article", "category": "python"}
    ).json()

    assert [item["title"] for item in response["items"]] == ["Second Article"]


def test_sorting(client: TestClient, published_catalog) -> None:
    most_viewed = client.get("/api/v1/articles", params={"sort": "most_viewed"}).json()
    assert [item["title"] for item in most_viewed["items"]][0] == "Second Article"

    popular = client.get("/api/v1/articles", params={"sort": "popular"}).json()
    assert popular["items"][0]["likesCount"] == 9

    oldest = client.get("/api/v1/articles", params={"sort": "oldest"}).json()
    assert oldest["items"][0]["title"] == "First Article"

    latest = client.get("/api/v1/articles", params={"sort": "latest"}).json()
    assert latest["items"][0]["title"] == "Third Article"

    assert client.get("/api/v1/articles", params={"sort": "nonsense"}).status_code == 422


def test_trending_ranking_is_deterministic(client: TestClient, published_catalog) -> None:
    response = client.get("/api/v1/articles/trending")

    assert response.status_code == 200
    items = response.json()
    assert len(items) == 3
    # views + 5 * likes: 55 (second), 50 (third), 15 (first)
    assert [item["title"] for item in items] == ["Second Article", "Third Article", "First Article"]
    assert [item["trendingRank"] for item in items] == [1, 2, 3]
    assert all(item["trendingDelta"] is None for item in items)


def test_featured_endpoint_returns_only_featured_published_articles(
    client: TestClient, catalog: None, author_user, editor
) -> None:
    featured = create_article(client, author_user, title="Editor's Pick")
    publish(client, featured["id"], editor)
    other = create_article(client, author_user, title="Not Featured")
    publish(client, other["id"], editor)

    patch = client.patch(
        f"/api/v1/articles/{featured['id']}",
        json={"isFeatured": True},
        headers=auth(editor),
    )
    assert patch.status_code == 200, patch.text
    assert patch.json()["featured"] is True

    response = client.get("/api/v1/articles/featured").json()
    assert response["total"] == 1
    assert response["items"][0]["title"] == "Editor's Pick"


def test_authors_cannot_feature_their_own_work(
    client: TestClient, catalog: None, author_user
) -> None:
    response = client.post(
        "/api/v1/articles", json=article_payload(isFeatured=True), headers=auth(author_user)
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "FEATURED_FORBIDDEN"


def test_category_and_author_scoped_article_listings(
    client: TestClient, published_catalog
) -> None:
    category = client.get("/api/v1/categories/python/articles").json()
    assert [item["title"] for item in category["items"]] == ["Second Article"]

    slug = published_catalog[0]["author"]["slug"]
    author_listing = client.get(f"/api/v1/authors/{slug}/articles").json()
    assert author_listing["total"] == 3

    tag_listing = client.get("/api/v1/tags/testing/articles").json()
    assert [item["title"] for item in tag_listing["items"]] == ["Second Article"]

    assert client.get("/api/v1/categories/nope/articles").status_code == 404
    assert client.get("/api/v1/tags/nope/articles").status_code == 404
    assert client.get("/api/v1/authors/nope/articles").status_code == 404
