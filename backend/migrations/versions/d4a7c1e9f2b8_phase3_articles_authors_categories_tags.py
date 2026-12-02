"""phase 3 articles, authors, categories and tags

Creates the Phase 3 content schema and migrates the legacy `posts` table into it.

**Schema**

* `categories`, `authors`, `tags`, `articles`, `article_tags`
* `articles.search_vector` (TSVECTOR) maintained by a `plpgsql` trigger over
  `title`, `subtitle` and `excerpt`, with a GIN index for full-text search
* supporting indexes for `(status, published_at)`, `(category_id, published_at)`,
  `(author_id, published_at)` and `views_count`

**Data**

* the ten canonical categories are seeded with ids derived deterministically from
  their slug (`md5('category:<slug>')`), so re-running produces the same rows;
* every distinct `posts.author_id` gets exactly one author profile linked to that
  account (`authors.user_id` is unique), preserving the Phase 2 user;
* every post becomes a published article:

  - `articles.id = md5('post:<id>')::uuid` — deterministic, so the mapping is
    reproducible and the old id can always be recovered from the title/id pair;
  - `content` is split on blank lines into a valid JSONB `sections` array
    (`section-1`), never stored as a string;
  - a duplicate title gets `-<post id>` appended to the slug; every other slug is
    the slugified title;
  - `published_at` keeps the post's `created_at`; category falls back to
    `software-engineering` when the legacy label matches nothing;
  - counters start at 0 (no engagement is invented) and `is_featured` is false.

`posts` is **not** dropped: the Phase 1 endpoints keep working and the migration
can be verified against the live rows. Downgrade drops only the Phase 3 objects.

Revision ID: d4a7c1e9f2b8
Revises: c8e2a4f19b3d
Create Date: 2026-12-02 09:15:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR

# revision identifiers, used by Alembic.
revision: str = "d4a7c1e9f2b8"
down_revision: Union[str, Sequence[str], None] = "c8e2a4f19b3d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CANONICAL_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("artificial-intelligence", "Artificial Intelligence"),
    ("generative-ai", "Generative AI"),
    ("machine-learning", "Machine Learning"),
    ("web-development", "Web Development"),
    ("software-engineering", "Software Engineering"),
    ("python", "Python"),
    ("cloud-computing", "Cloud Computing"),
    ("devops", "DevOps"),
    ("cybersecurity", "Cybersecurity"),
    ("emerging-tech", "Emerging Tech"),
)

_TRIGGER_FUNCTION = "articles_search_vector_update"
_TRIGGER = "trg_articles_search_vector"


def _require_postgresql() -> None:
    dialect = op.get_bind().dialect.name
    if dialect != "postgresql":
        raise RuntimeError(
            "Phase 3 relies on JSONB, TSVECTOR and plpgsql triggers; this migration "
            f"was invoked against '{dialect}'. Run it on PostgreSQL."
        )


def upgrade() -> None:
    _require_postgresql()

    # ------------------------------------------------------------ categories
    op.create_table(
        "categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(length=150), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_categories_slug", "categories", ["slug"], unique=True)

    # --------------------------------------------------------------- authors
    op.create_table(
        "authors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("slug", sa.String(length=150), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("initials", sa.String(length=10), nullable=False),
        sa.Column("role", sa.String(length=120), nullable=False, server_default="Contributor"),
        sa.Column("affiliation", sa.String(length=200), nullable=True),
        sa.Column("bio", sa.Text(), nullable=False, server_default=""),
        sa.Column("avatar_url", sa.Text(), nullable=True),
        sa.Column("social_links", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_authors_slug", "authors", ["slug"], unique=True)
    op.create_index("ix_authors_user_id", "authors", ["user_id"], unique=True)

    # ------------------------------------------------------------------ tags
    op.create_table(
        "tags",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(length=150), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_tags_slug", "tags", ["slug"], unique=True)

    # -------------------------------------------------------------- articles
    op.create_table(
        "articles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(length=200), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("subtitle", sa.String(length=300), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.Column(
            "category_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("categories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "author_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("authors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("sections", JSONB(), nullable=False),
        sa.Column("cover_illustration", sa.String(length=100), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("reading_time_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("views_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("likes_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("search_vector", TSVECTOR(), nullable=True),
    )
    op.create_index("ix_articles_slug", "articles", ["slug"], unique=True)
    op.create_index("ix_articles_status_published_at", "articles", ["status", "published_at"])
    op.create_index("ix_articles_category_published_at", "articles", ["category_id", "published_at"])
    op.create_index("ix_articles_author_published_at", "articles", ["author_id", "published_at"])
    op.create_index("ix_articles_views_count", "articles", ["views_count"])

    # ---------------------------------------------------------- article_tags
    op.create_table(
        "article_tags",
        sa.Column(
            "article_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("articles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "tag_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tags.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    # --------------------------------------------------- full-text search ---
    op.execute(f"CREATE INDEX ix_articles_search_vector ON articles USING gin (search_vector)")
    op.execute(
        f"""
        CREATE FUNCTION {_TRIGGER_FUNCTION}() RETURNS trigger AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('english', coalesce(NEW.title, '')), 'A') ||
                setweight(to_tsvector('english', coalesce(NEW.subtitle, '')), 'B') ||
                setweight(to_tsvector('english', coalesce(NEW.excerpt, '')), 'C');
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        f"""
        CREATE TRIGGER {_TRIGGER}
        BEFORE INSERT OR UPDATE OF title, subtitle, excerpt ON articles
        FOR EACH ROW EXECUTE FUNCTION {_TRIGGER_FUNCTION}();
        """
    )

    # ------------------------------------------------- category seed data ---
    for slug, name in CANONICAL_CATEGORIES:
        op.execute(
            sa.text(
                """
                INSERT INTO categories (id, slug, name)
                VALUES (md5('category:' || :slug)::uuid, :slug, :name)
                ON CONFLICT (slug) DO NOTHING
                """
            ).bindparams(slug=slug, name=name)
        )

    # ---------------------------------------------- legacy posts -> articles
    _migrate_posts()
    _verify_posts_migrated()


def _migrate_posts() -> None:
    bind = op.get_bind()
    post_count = bind.execute(sa.text("SELECT count(*) FROM posts")).scalar_one()
    if not post_count:
        return

    # One author profile per distinct legacy author account.
    bind.execute(
        sa.text(
            """
            WITH legacy AS (
                SELECT DISTINCT ON (p.author_id)
                       p.author_id AS user_id,
                       coalesce(nullif(trim(u.name), ''), split_part(u.email, '@', 1)) AS name,
                       coalesce(u.bio, '') AS bio,
                       u.joined_at
                FROM posts p
                JOIN users u ON u.id = p.author_id
                ORDER BY p.author_id, p.id
            ),
            slugged AS (
                SELECT user_id,
                       name,
                       bio,
                       joined_at,
                       coalesce(
                           nullif(trim(both '-' from
                               regexp_replace(lower(name), '[^a-zA-Z0-9]+', '-', 'g')), ''),
                           'author-' || left(user_id::text, 8)
                       ) AS base_slug
                FROM legacy
            )
            INSERT INTO authors (id, user_id, slug, name, initials, role, affiliation,
                                 bio, avatar_url, social_links, created_at, updated_at)
            SELECT gen_random_uuid(),
                   s.user_id,
                   CASE WHEN count(*) OVER (PARTITION BY s.base_slug) > 1
                        THEN s.base_slug || '-' || left(s.user_id::text, 8)
                        ELSE s.base_slug
                   END,
                   s.name,
                   -- two-letter monogram: first letters of the first two words
                   upper(coalesce(
                       (regexp_match(s.name, '\\S'))[1] ||
                       coalesce((regexp_match(s.name, '\\S+\\s+(\\S)'))[1], ''),
                       'A'
                   )),
                   'Contributor',
                   NULL,
                   s.bio,
                   NULL,
                   '{}'::jsonb,
                   s.joined_at,
                   now()
            FROM slugged s
            ON CONFLICT (user_id) DO NOTHING
            """
        )
    )

    # One published article per post, with a valid JSONB body.
    bind.execute(
        sa.text(
            """
            WITH prepared AS (
                SELECT p.id,
                       p.title,
                       p.content,
                       p.created_at,
                       p.category,
                       p.author_id,
                       coalesce(
                           nullif(trim(both '-' from
                               regexp_replace(lower(p.title), '[^a-zA-Z0-9]+', '-', 'g')), ''),
                           'article-' || p.id
                       ) AS base_slug,
                       row_number() OVER (
                           PARTITION BY coalesce(
                               nullif(trim(both '-' from
                                   regexp_replace(lower(p.title), '[^a-zA-Z0-9]+', '-', 'g')), ''),
                               'article-' || p.id
                           )
                           ORDER BY p.id
                       ) AS duplicate_rank
                FROM posts p
            )
            INSERT INTO articles (id, slug, title, subtitle, excerpt, category_id, author_id,
                                  sections, cover_illustration, status, reading_time_minutes,
                                  views_count, likes_count, is_featured, published_at,
                                  created_at, updated_at)
            SELECT md5('post:' || p.id::text)::uuid,
                   CASE WHEN p.duplicate_rank > 1
                        THEN left(p.base_slug, 190) || '-' || p.id::text
                        ELSE left(p.base_slug, 200)
                   END,
                   left(p.title, 250),
                   NULL,
                   left(regexp_replace(p.content, '\\s+', ' ', 'g'), 500),
                   coalesce(
                       (SELECT c.id FROM categories c
                         WHERE lower(c.name) = lower(coalesce(p.category, ''))
                         LIMIT 1),
                       (SELECT c.id FROM categories c WHERE c.slug = 'software-engineering')
                   ),
                   a.id,
                   jsonb_build_array(
                       jsonb_build_object(
                           'id', 'section-1',
                           'heading', 'Introduction',
                           'paragraphs', coalesce(
                               (
                                   SELECT jsonb_agg(trim(part))
                                   FROM unnest(
                                       regexp_split_to_array(p.content, E'\\n\\s*\\n')
                                   ) AS part
                                   WHERE trim(part) <> ''
                               ),
                               jsonb_build_array(left(p.content, 2000))
                           )
                       )
                   ),
                   NULL,
                   'published',
                   greatest(
                       1,
                       ceil(
                           coalesce(array_length(
                               regexp_split_to_array(trim(p.content), '\\s+'), 1
                           ), 0) / 220.0
                       )::int
                   ),
                   0,
                   0,
                   false,
                   p.created_at,
                   p.created_at,
                   p.created_at
            FROM prepared p
            JOIN authors a ON a.user_id = p.author_id
            ON CONFLICT (id) DO NOTHING
            """
        )
    )


def _verify_posts_migrated() -> None:
    """Fail loudly (rolling the transaction back) if any post was not migrated."""
    bind = op.get_bind()
    pending = bind.execute(
        sa.text(
            """
            SELECT count(*)
            FROM posts p
            LEFT JOIN articles a ON a.id = md5('post:' || p.id::text)::uuid
            WHERE a.id IS NULL
            """
        )
    ).scalar_one()
    if pending:
        raise RuntimeError(f"Phase 3 migration left {pending} post(s) unmigrated.")


def downgrade() -> None:
    op.execute(f"DROP TRIGGER IF EXISTS {_TRIGGER} ON articles")
    op.execute(f"DROP FUNCTION IF EXISTS {_TRIGGER_FUNCTION}()")
    op.execute("DROP INDEX IF EXISTS ix_articles_search_vector")

    op.drop_table("article_tags")
    op.drop_index("ix_articles_views_count", table_name="articles")
    op.drop_index("ix_articles_author_published_at", table_name="articles")
    op.drop_index("ix_articles_category_published_at", table_name="articles")
    op.drop_index("ix_articles_status_published_at", table_name="articles")
    op.drop_index("ix_articles_slug", table_name="articles")
    op.drop_table("articles")

    op.drop_index("ix_tags_slug", table_name="tags")
    op.drop_table("tags")

    op.drop_index("ix_authors_user_id", table_name="authors")
    op.drop_index("ix_authors_slug", table_name="authors")
    op.drop_table("authors")

    op.drop_index("ix_categories_slug", table_name="categories")
    op.drop_table("categories")
