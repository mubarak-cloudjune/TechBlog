"""Post business rules: creation, listing, ownership and updates."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.permissions import ensure_owner
from app.models.post import Post
from app.models.user import User
from app.repositories.post_repository import PostRepository
from app.schemas.post import PostCreate, PostUpdate


class PostService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.posts = PostRepository(db)

    def create(self, payload: PostCreate, current_user: User) -> Post:
        post = self.posts.create(
            author_id=current_user.id,
            data=payload.model_dump(),
        )
        self.db.commit()
        return post

    def list_all(self) -> list[Post]:
        return self.posts.list_all()

    def get(self, post_id: int) -> Post:
        post = self.posts.get_by_id(post_id)
        if post is None:
            raise NotFoundError("Post not found")
        return post

    def update(self, post_id: int, payload: PostUpdate, current_user: User) -> Post:
        post = self.posts.get_by_id(post_id)
        if post is None:
            raise NotFoundError("Post not found")
        ensure_owner(post.author_id, current_user, resource="Post")

        # The fix: only fields the client actually sent are applied. Previously
        # every field was assigned, so a partial payload nulled the others.
        changes = payload.model_dump(exclude_unset=True)
        if changes:
            self.posts.update(post, changes)
            self.db.commit()

        return post

    def delete(self, post_id: int, current_user: User) -> int:
        post = self.posts.get_by_id(post_id)
        if post is None:
            raise NotFoundError("Post not found")
        ensure_owner(post.author_id, current_user, resource="Post")

        self.posts.delete(post)
        self.db.commit()
        return post_id
