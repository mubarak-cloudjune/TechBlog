"""Data access for `Post`."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.post import Post


class PostRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Post]:
        return list(self.db.scalars(select(Post)))

    def get_by_id(self, post_id: int) -> Post | None:
        return self.db.get(Post, post_id)

    def get_by_id_and_author(self, post_id: int, author_id: int) -> Post | None:
        return self.db.scalars(
            select(Post).where(Post.id == post_id, Post.author_id == author_id)
        ).first()

    def create(self, *, author_id: int, data: dict[str, Any]) -> Post:
        post = Post(author_id=author_id, **data)
        self.db.add(post)
        self.db.flush()
        self.db.refresh(post)
        return post

    def update(self, post: Post, data: dict[str, Any]) -> Post:
        for field, value in data.items():
            setattr(post, field, value)
        self.db.flush()
        self.db.refresh(post)
        return post

    def delete(self, post: Post) -> None:
        self.db.delete(post)
        self.db.flush()
