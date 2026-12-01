
from pydantic import BaseModel, ConfigDict, EmailStr
from datetime import datetime


# -------------------------
# USER SCHEMAS
# -------------------------

# Data received during user registration
class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str


# Data returned after successful registration
class UserResponse(BaseModel):
    id: int
    username: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# POST SCHEMAS
# -------------------------

# Data received when creating a blog
class PostCreate(BaseModel):
    title: str
    content: str
    category: str | None = None
    image_url: str | None = None


# Data received when updating a blog
class PostUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    category: str | None = None
    image_url: str | None = None


# Data returned when displaying a blog
class PostResponse(BaseModel):
    id: int
    title: str
    content: str
    category: str | None
    image_url: str | None
    author_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Data received during user login
class UserLogin(BaseModel):
    email: EmailStr
    password: str