
from fastapi import FastAPI

from database import engine, Base
from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Post
from schemas import PostCreate, PostUpdate, PostResponse
# Import models so SQLAlchemy knows about them
import models

app = FastAPI()

# Create database tables
Base.metadata.create_all(bind=engine)


@app.get("/")
def home():
    return {"message": "TechBlog API is running!"}


@app.get("/db-test")
def test_database():
    from sqlalchemy import text

    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        value = result.scalar()

    return {
        "database": "Connected successfully!",
        "test_result": value
    }

@app.post("/posts", response_model=PostResponse, status_code=201)
def create_post(post: PostCreate, db: Session = Depends(get_db)):

    new_post = Post(
        title=post.title,
        content=post.content,
        image_url=post.image_url,
        author_id=1  # Temporary test user ID
    )

    db.add(new_post)
    db.commit()
    db.refresh(new_post)

    return new_post

# GET all posts endpoint /posts
@app.get("/posts", response_model=list[PostResponse])
def get_all_posts(db: Session = Depends(get_db)):

    # Fetch all posts from the database
    posts = db.query(Post).all()

    # Return all posts as a JSON response
    return posts

# GET posts by ID
@app.get("/posts/{post_id}", response_model=PostResponse)
def get_post_by_id(post_id: int, db: Session = Depends(get_db)):

    # Search for a post using its ID
    post = db.query(Post).filter(Post.id == post_id).first()

    # If the post doesn't exist, return 404
    if post is None:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    # Return the matching post
    return post

# PUT update the post by ID
@app.put("/posts/{post_id}", response_model=PostResponse)
def update_post(
    post_id: int,
    updated_data: PostUpdate,
    db: Session = Depends(get_db)
):

    # Find the post using its ID
    post = db.query(Post).filter(Post.id == post_id).first()

    # Check whether the post exists
    if post is None:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    # Update the post fields
    post.title = updated_data.title
    post.content = updated_data.content
    post.category = updated_data.category
    post.image_url = updated_data.image_url

    # Save the updated data
    db.commit()

    # Refresh the database object
    db.refresh(post)

    return post

# Delete a post by ID
@app.delete("/posts/{post_id}")
def delete_post(post_id: int, db: Session = Depends(get_db)):

    # Find the post using its ID
    post = db.query(Post).filter(Post.id == post_id).first()

    # Check whether the post exists
    if post is None:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    # Delete the post
    db.delete(post)

    # Save the deletion in PostgreSQL
    db.commit()

    return {
        "message": "Post deleted successfully",
        "post_id": post_id
    }