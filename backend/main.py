
from fastapi import FastAPI

from database import engine, Base
from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Post, User
from schemas import PostCreate, PostUpdate, PostResponse, UserCreate, UserResponse, UserLogin
from security import hash_password, verify_password
from auth import create_access_token, get_current_user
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
def create_post(
    post: PostCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Create post using authenticated user's ID
    new_post = Post(
        title=post.title,
        content=post.content,
        category=post.category,
        image_url=post.image_url,
        author_id=current_user.id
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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Find post belonging to the logged-in user
    post = db.query(Post).filter(
        Post.id == post_id,
        Post.author_id == current_user.id
    ).first()

    if post is None:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    post.title = updated_data.title
    post.content = updated_data.content
    post.category = updated_data.category
    post.image_url = updated_data.image_url

    db.commit()
    db.refresh(post)

    return post

# Delete a post by ID
@app.delete("/posts/{post_id}")
def delete_post(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Find post belonging to the logged-in user
    post = db.query(Post).filter(
        Post.id == post_id,
        Post.author_id == current_user.id
    ).first()

    if post is None:
        raise HTTPException(
            status_code=404,
            detail="Post not found"
        )

    db.delete(post)
    db.commit()

    return {
        "message": "Post deleted successfully",
        "post_id": post_id
    }

# USER ENDPOINTS BEGINS FROM HERE 
# POST CREATE USER
@app.post("/register", response_model=UserResponse, status_code=201)
def register_user(user: UserCreate, db: Session = Depends(get_db)):

    # Check whether username already exists
    existing_username = db.query(User).filter(
        User.username == user.username
    ).first()

    if existing_username:
        raise HTTPException(
            status_code=400,
            detail="Username already exists"
        )

    # Check whether email already exists
    existing_email = db.query(User).filter(
        User.email == user.email
    ).first()

    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    # Hash the user's password
    hashed_password = hash_password(user.password)

    # Create a new user
    new_user = User(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password
    )

    # Save user in PostgreSQL
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user

# POST LOGIN 
@app.post("/login")
def login_user(user: UserLogin, db: Session = Depends(get_db)):

    # Find user using email
    existing_user = db.query(User).filter(
        User.email == user.email
    ).first()

    # Check whether user exists
    if existing_user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Verify entered password against stored hash
    if not verify_password(
        user.password,
        existing_user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Login successful
    # Generate JWT access token
    access_token = create_access_token(
        data={"sub": str(existing_user.id)}
    )

    # Return token after successful login
    return {
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "bearer"
    }

@app.get("/users/me", response_model=UserResponse)
def read_current_user(
    current_user: User = Depends(get_current_user)
):
    # Return the authenticated user's details
    return current_user