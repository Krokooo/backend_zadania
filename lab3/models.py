# models.py
from sqlalchemy import Column, Integer, String, Boolean, Float
from database import Base

class Book(Base):
    __tablename__ = "books"

    id        = Column(Integer, primary_key=True, index=True)
    title     = Column(String(200), nullable=False)
    author    = Column(String(100), nullable=False)
    year      = Column(Integer,     nullable=False)
    genre     = Column(String(50),  default="Unknown")
    rating    = Column(Float,       default=0.0)
    available = Column(Boolean,     default=True)