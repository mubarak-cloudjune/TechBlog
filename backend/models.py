
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    ForeignKey,
    DateTime
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from database import Base


# -------------------------
# USER TABLE
# -------------------------

class User(Base):

    __tablename__ = "users"

    # Primary key
    id = Column(Integer, primary_key=True, index=True)

    # User information
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)

    # Store hashed password, never plain password
    hashed_password = Column(String(255), nullable=False)

    # One user can have multiple posts
    posts = relationship("Post", back_populates="author")


# -------------------------
# POST TABLE
# -------------------------

class Post(Base):

    __tablename__ = "posts"

    # Primary key
    id = Column(Integer, primary_key=True, index=True)

    # Blog information
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    category = Column(String(100), nullable=True)

    # Optional blog image URL
    image_url = Column(String(500), nullable=True)

    # Foreign key connecting post to user
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # Automatically store creation time
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Connect post with its author
    author = relationship("User", back_populates="posts")
