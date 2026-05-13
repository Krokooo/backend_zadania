from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Boolean, Float
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from pydantic import BaseModel, Field
from typing import Optional

# 1. BAZA DANYCH
SQLALCHEMY_DATABASE_URL = "sqlite:///./biblioteka.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 2. MODELE (SQLAlchemy)
class Book(Base):
    __tablename__ = "books"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    author = Column(String(100), nullable=False)
    year = Column(Integer, nullable=False)
    genre = Column(String(50), default="Unknown")
    rating = Column(Float, default=0.0)
    available = Column(Boolean, default=True)

Base.metadata.create_all(bind=engine)

# 3. SCHEMATY (Pydantic)
class BookCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    author: str = Field(..., min_length=2, max_length=100)
    year: int = Field(..., ge=1000, le=2100)
    genre: Optional[str] = "Unknown"
    rating: Optional[float] = Field(default=0.0, ge=0.0, le=10.0)

class BookUpdate(BaseModel):
    title: Optional[str] = None
    author: Optional[str] = None
    year: Optional[int] = None
    genre: Optional[str] = None
    rating: Optional[float] = None
    available: Optional[bool] = None

class BookOut(BaseModel):
    id: int
    title: str
    author: str
    year: int
    genre: str
    rating: float
    available: bool
    model_config = {"from_attributes": True}

# 4. APLIKACJA FastAPI
app = FastAPI(title="Biblioteka API Pro")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 5. ENDPOINTY API
@app.post("/books/", response_model=BookOut, status_code=201)
def create_book(book: BookCreate, db: Session = Depends(get_db)):
    new_book = Book(**book.model_dump())
    db.add(new_book)
    db.commit()
    db.refresh(new_book)
    return new_book

@app.get("/books/")
def list_books(
    author: Optional[str] = Query(None),
    genre: Optional[str] = Query(None),
    available: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(5, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(Book)
    if author:
        q = q.filter(Book.author.ilike(f"%{author}%"))
    if genre:
        q = q.filter(Book.genre.ilike(f"%{genre}%"))
    if available is not None:
        q = q.filter(Book.available == available)
    if search:
        pattern = f"%{search}%"
        q = q.filter(Book.title.ilike(pattern) | Book.author.ilike(pattern))

    total = q.count()
    items = q.offset((page - 1) * limit).limit(limit).all()

    return {
        "total": total,
        "pages": (total + limit - 1) // limit if total > 0 else 1,
        "page": page,
        "items":[BookOut.model_validate(b) for b in items]
    }

@app.get("/books/{book_id}", response_model=BookOut)
def get_book(book_id: int, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if not book:
        raise HTTPException(404, "Nie znaleziono książki")
    return book

@app.patch("/books/{book_id}", response_model=BookOut)
def update_book(book_id: int, data: BookUpdate, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if not book:
        raise HTTPException(404, "Nie znaleziono książki")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(book, field, value)
    db.commit()
    db.refresh(book)
    return book

@app.delete("/books/{book_id}", status_code=204)
def delete_book(book_id: int, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if not book:
        raise HTTPException(404, "Nie znaleziono książki")
    db.delete(book)
    db.commit()

# 6. SERWOWANIE HTML (musi być zarejestrowane na samym końcu!)
app.mount("/", StaticFiles(directory="static", html=True), name="static")