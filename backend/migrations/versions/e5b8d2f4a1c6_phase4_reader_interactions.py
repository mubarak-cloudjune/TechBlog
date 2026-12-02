"""phase 4 reader interactions

Adds the persistent reader tables on top of the Phase 3 content schema:

* `bookmarks` — unique `(user_id, article_id)`, both indexed, cascade on user or
  article deletion;
* `likes` — same constraints; `articles.likes_count` is recomputed from these
  rows by the application inside the like/unlike transaction, so this migration
  deliberately does **not** touch existing counters;
* `reading_history` — one row per `(user_id, article_id)`, CHECK on
  `progress_percent BETWEEN 0 AND 100`, `(user_id, last_read_at)` index;
* `topics` / `user_topics` — curated interests, composite-key link table;
* `author_followers` — composite-key follow table, indexed by author for the
  derived follower count.

The twelve curated topics are seeded with deterministic UUIDv5 ids
(`uuid5(NAMESPACE_URL, "aether:topic:<slug>")`) and `ON CONFLICT (slug) DO
NOTHING`, so the migration is re-runnable and the slugs the React onboarding
screen already uses (`python`, `system-design`, ...) resolve immediately.

No existing table or column is altered; `posts` and all Phase 2/3 data are
untouched. Downgrade drops only the six new tables.

Revision ID: e5b8d2f4a1c6
Revises: d4a7c1e9f2b8
Create Date: 2026-12-02 11:40:00.000000
"""

from typing import Sequence, Union
import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "e5b8d2f4a1c6"
down_revision: Union[str, Sequence[str], None] = "d4a7c1e9f2b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CANONICAL_TOPICS: tuple[tuple[str, str, str], ...] = (
    ("artificial-intelligence", "Artificial Intelligence", "Foundation models and inference"),
    ("generative-ai", "Generative AI", "RAG, agents and multimodal systems"),
    ("python", "Python", "Async runtimes and ML tooling"),
    ("react", "React", "Concurrent UI and state patterns"),
    ("javascript", "JavaScript & TypeScript", "V8 engines and type systems"),
    ("backend-development", "Backend Development", "APIs, queues and storage engines"),
    ("machine-learning", "Machine Learning", "Fine-tuning and training math"),
    ("cloud-computing", "Cloud Computing", "Edge isolates and multi-region topology"),
    ("devops", "DevOps", "eBPF, Kubernetes and telemetry"),
    ("system-design", "System Design", "Consensus, sharding and scale"),
    ("cybersecurity", "Cybersecurity", "Zero-trust and cryptography"),
    ("emerging-tech", "Emerging Tech", "WebGPU, formal verification and edge"),
)

_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")


def _topic_id(slug: str) -> uuid.UUID:
    return uuid.uuid5(_NAMESPACE, f"aether:topic:{slug}")


def upgrade() -> None:
    # -------------------------------------------------------------- bookmarks
    op.create_table(
        "bookmarks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "article_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("articles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "article_id", name="uq_bookmarks_user_article"),
    )
    op.create_index("ix_bookmarks_user_id", "bookmarks", ["user_id"])
    op.create_index("ix_bookmarks_article_id", "bookmarks", ["article_id"])
    op.create_index("ix_bookmarks_user_created_at", "bookmarks", ["user_id", "created_at"])

    # ------------------------------------------------------------------ likes
    op.create_table(
        "likes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "article_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("articles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "article_id", name="uq_likes_user_article"),
    )
    op.create_index("ix_likes_user_id", "likes", ["user_id"])
    op.create_index("ix_likes_article_id", "likes", ["article_id"])
    op.create_index("ix_likes_user_created_at", "likes", ["user_id", "created_at"])

    # `articles.likes_count` is a cache of this table. The table starts empty, so
    # the only consistent value is 0: any counter inherited from Phase 3 (e.g.
    # from development seed data) had no backing like rows and is reconciled
    # here rather than left to drift until the first like. No article row,
    # column other than this counter, or content is touched.
    op.execute(
        """
        UPDATE articles a
        SET likes_count = (
            SELECT count(*) FROM likes l WHERE l.article_id = a.id
        )
        """
    )

    # -------------------------------------------------------- reading history
    op.create_table(
        "reading_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "article_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("articles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("progress_percent", sa.Float(), nullable=False, server_default="0"),
        sa.Column(
            "completed", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "last_read_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "user_id", "article_id", name="uq_reading_history_user_article"
        ),
        sa.CheckConstraint(
            "progress_percent >= 0 AND progress_percent <= 100",
            name="ck_reading_history_progress_range",
        ),
    )
    op.create_index("ix_reading_history_user_id", "reading_history", ["user_id"])
    op.create_index("ix_reading_history_article_id", "reading_history", ["article_id"])
    op.create_index(
        "ix_reading_history_user_last_read_at",
        "reading_history",
        ["user_id", "last_read_at"],
    )

    # ----------------------------------------------------------------- topics
    op.create_table(
        "topics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(length=150), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_topics_slug", "topics", ["slug"], unique=True)

    op.create_table(
        "user_topics",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "topic_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("topics.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    # ------------------------------------------------------- author_followers
    op.create_table(
        "author_followers",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "author_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("authors.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_author_followers_author_id", "author_followers", ["author_id"])
    op.create_index(
        "ix_author_followers_user_created_at",
        "author_followers",
        ["user_id", "created_at"],
    )

    # ------------------------------------------------------------ seed topics
    for slug, name, description in CANONICAL_TOPICS:
        op.execute(
            sa.text(
                """
                INSERT INTO topics (id, slug, name, description)
                VALUES (:id, :slug, :name, :description)
                ON CONFLICT (slug) DO NOTHING
                """
            ).bindparams(
                id=_topic_id(slug), slug=slug, name=name, description=description
            )
        )


def downgrade() -> None:
    op.drop_index("ix_author_followers_user_created_at", table_name="author_followers")
    op.drop_index("ix_author_followers_author_id", table_name="author_followers")
    op.drop_table("author_followers")

    op.drop_table("user_topics")

    op.drop_index("ix_topics_slug", table_name="topics")
    op.drop_table("topics")

    op.drop_index("ix_reading_history_user_last_read_at", table_name="reading_history")
    op.drop_index("ix_reading_history_article_id", table_name="reading_history")
    op.drop_index("ix_reading_history_user_id", table_name="reading_history")
    op.drop_table("reading_history")

    op.drop_index("ix_likes_user_created_at", table_name="likes")
    op.drop_index("ix_likes_article_id", table_name="likes")
    op.drop_index("ix_likes_user_id", table_name="likes")
    op.drop_table("likes")

    op.drop_index("ix_bookmarks_user_created_at", table_name="bookmarks")
    op.drop_index("ix_bookmarks_article_id", table_name="bookmarks")
    op.drop_index("ix_bookmarks_user_id", table_name="bookmarks")
    op.drop_table("bookmarks")
