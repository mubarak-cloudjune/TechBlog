
from fastapi import FastAPI

from database import engine, Base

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
