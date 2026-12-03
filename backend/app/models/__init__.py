"""ORM model registry.

Importing this package registers every model on `Base.metadata`, which is what
Alembic autogeneration and `Base.metadata.create_all()` rely on. New model
modules must be imported here.
"""

from app.models.article import Article, ArticleStatus
from app.models.article_embedding import ArticleEmbedding
from app.models.auth_session import AuthSession
from app.models.author import Author
from app.models.author_follower import author_followers
from app.models.bookmark import Bookmark
from app.models.category import Category
from app.models.contact_message import ContactMessage
from app.models.demo_seed_record import DemoSeedRecord
from app.models.email_verification_token import EmailVerificationToken
from app.models.like import ArticleLike
from app.models.newsletter_subscription import NewsletterSubscription
from app.models.password_reset_token import PasswordResetToken
from app.models.post import Post
from app.models.reading_history import ReadingHistory
from app.models.tag import Tag, article_tags
from app.models.topic import Topic, user_topics
from app.models.user import User

__all__ = [
    "Article",
    "ArticleEmbedding",
    "ArticleLike",
    "ArticleStatus",
    "AuthSession",
    "Author",
    "Bookmark",
    "Category",
    "ContactMessage",
    "DemoSeedRecord",
    "EmailVerificationToken",
    "NewsletterSubscription",
    "PasswordResetToken",
    "Post",
    "ReadingHistory",
    "Tag",
    "Topic",
    "User",
    "article_tags",
    "author_followers",
    "user_topics",
]
