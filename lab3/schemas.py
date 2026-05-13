# schemas.py
from pydantic import BaseModel, Field
from typing import Optional

class BookCreate(BaseModel):
    title:  str   = Field(..., min_length=1, max_length=200)
    author: str   = Field(..., min_length=2, max_length=100)
    year:   int   = Field(..., ge=1000, le=2100)
    genre:  Optional[str]   = "Unknown"
    rating: Optional[float] = Field(default=0.0, ge=0.0, le=10.0)

class BookUpdate(BaseModel):
    title:     Optional[str]   = None
    author:    Optional[str]   = None
    year:      Optional[int]   = None
    genre:     Optional[str]   = None
    rating:    Optional[float] = None
    available: Optional[bool]  = None

class BookOut(BaseModel):
    id:        int
    title:     str
    author:    str
    year:      int
    genre:     str
    rating:    float
    available: bool

    model_config = {"from_attributes": True}