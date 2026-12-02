"""Version 1 API router.

Adding a module in a later phase means one new `include_router` line here.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    articles,
    auth,
    authors,
    bookmarks,
    categories,
    contact,
    dashboard,
    follows,
    likes,
    newsletter,
    posts,
    reading_history,
    tags,
    topics,
    users,
)

v1_router = APIRouter()
v1_router.include_router(auth.router)
v1_router.include_router(users.router)
v1_router.include_router(users.sessions_router)
v1_router.include_router(posts.router)

# Phase 3 content surface.
v1_router.include_router(articles.router)
v1_router.include_router(authors.router)
v1_router.include_router(categories.router)
v1_router.include_router(tags.router)

# Phase 4 reader surface.
v1_router.include_router(bookmarks.router)
v1_router.include_router(likes.router)
v1_router.include_router(reading_history.router)
v1_router.include_router(topics.router)
v1_router.include_router(follows.router)
v1_router.include_router(dashboard.router)

# Phase 6 communication surface (public).
v1_router.include_router(newsletter.router)
v1_router.include_router(contact.router)
