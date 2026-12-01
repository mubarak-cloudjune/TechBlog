
# Import SQLAlchemy tools
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Import environment variable loader
from dotenv import load_dotenv
import os

# Load variables from .env file
load_dotenv()

# Read PostgreSQL connection URL
DATABASE_URL = os.getenv("DATABASE_URL")

# Create database engine
engine = create_engine(DATABASE_URL)

# Create database session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for database models
Base = declarative_base()

def get_db():
    # Create a new database session
    db = SessionLocal()

    try:
        # Provide the session to the API endpoint
        yield db

    finally:
        # Always close the database connection
        db.close()