"""ORM model registry.

Importing this package registers every model on `Base.metadata`, which is what
Alembic autogeneration and `Base.metadata.create_all()` rely on. New model
modules must be imported here.
"""

from app.models.article import Article, ArticleStatus
from app.models.auth_session import AuthSession
from app.models.author import Author
from app.models.category import Category
from app.models.email_verification_token import EmailVerificationToken
from app.models.password_reset_token import PasswordResetToken
from app.models.post import Post
from app.models.tag import Tag, article_tags
from app.models.user import User

__all__ = [
    "Article",
    "ArticleStatus",
    "AuthSession",
    "Author",
    "Category",
    "EmailVerificationToken",
    "PasswordResetToken",
    "Post",
    "Tag",
    "User",
    "article_tags",
]
