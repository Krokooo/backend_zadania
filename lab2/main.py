from fastapi import FastAPI, Depends, HTTPException, status, Query
from pydantic import BaseModel, ConfigDict, EmailStr
from typing import List, Optional
from datetime import datetime
import uvicorn

# --- BAZA DANYCH (SQLAlchemy) ---
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, ForeignKey, Table
from sqlalchemy.orm import sessionmaker, declarative_base, Session, relationship

SQLALCHEMY_DATABASE_URL = "sqlite:///./advanced_blog.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- HASŁA I LOGOWANIE (Uproszczone) ---
from passlib.context import CryptContext
from fastapi.security import OAuth2PasswordBearer

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
# Używamy prostego tokenu w nagłówku w celach edukacyjnych (w realnej aplikacji użylibyśmy JWT)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login") 

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

# ==========================================
# MODELE BAZY DANYCH (SQLAlchemy)
# ==========================================

# Tabela asocjacyjna Many-to-Many dla Post <-> Tag (Ćwiczenie 3)
post_tag_association = Table(
    'post_tag', Base.metadata,
    Column('post_id', Integer, ForeignKey('posts.id')),
    Column('tag_id', Integer, ForeignKey('tags.id'))
)

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    is_admin = Column(Boolean, default=False)
    
    posts = relationship("Post", back_populates="author")
    comments = relationship("Comment", back_populates="author")

class Post(Base):
    __tablename__ = "posts"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    content = Column(String)
    author_id = Column(Integer, ForeignKey("users.id"))
    
    author = relationship("User", back_populates="posts")
    # Ćwiczenie 1: Relacja One-to-Many z cascade
    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan")
    # Ćwiczenie 3: Relacja Many-to-Many
    tags = relationship("Tag", secondary=post_tag_association, back_populates="posts")

# Ćwiczenie 1: Model Komentarzy
class Comment(Base):
    __tablename__ = "comments"
    id = Column(Integer, primary_key=True, index=True)
    content = Column(String)
    author_id = Column(Integer, ForeignKey("users.id"))
    post_id = Column(Integer, ForeignKey("posts.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    author = relationship("User", back_populates="comments")
    post = relationship("Post", back_populates="comments")

# Ćwiczenie 3: Model Tagów
class Tag(Base):
    __tablename__ = "tags"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    
    posts = relationship("Post", secondary=post_tag_association, back_populates="tags")

Base.metadata.create_all(bind=engine)

# ==========================================
# ZALEŻNOŚCI (Dependencies)
# ==========================================

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

# Symulacja pobierania użytkownika na podstawie tokenu (dla uproszczenia token to ID użytkownika jako string)
# W prawdziwym świecie token (np. "1") byłby zdekodowanym z JWT obiektem
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        user_id = int(token)
    except ValueError:
        raise HTTPException(status_code=401, detail="Nieprawidłowy token (podaj ID usera np. 1 lub 2)")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="Brak autoryzacji")
    return user

def get_current_admin(current_user: User = Depends(get_current_user)):
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Wymagane uprawnienia administratora")
    return current_user

# ==========================================
# SCHEMATY PYDANTIC
# ==========================================
class UserResponse(BaseModel):
    id: int
    username: str
    email: EmailStr
    is_admin: bool
    model_config = ConfigDict(from_attributes=True)

class CommentBase(BaseModel):
    content: str

class CommentResponse(CommentBase):
    id: int
    author_id: int
    post_id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class TagResponse(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)

class PostResponse(BaseModel):
    id: int
    title: str
    content: str
    author_id: int
    tags: List[TagResponse] = []
    model_config = ConfigDict(from_attributes=True)

# Inicjalizacja aplikacji
app = FastAPI(title="Blog API - Zaawansowane")

# --- SEEDOWANIE BAZY DANYCH (Dane startowe) ---
@app.on_event("startup")
def seed_db():
    db = SessionLocal()
    if not db.query(User).first():
        admin = User(username="admin", email="admin@test.pl", hashed_password=get_password_hash("haslo123"), is_admin=True)
        user1 = User(username="jan", email="jan@test.pl", hashed_password=get_password_hash("haslo123"), is_admin=False)
        db.add_all([admin, user1])
        db.commit()
    db.close()


# ==========================================
# ĆWICZENIE 1 — Model komentarzy
# ==========================================

@app.post("/posts/{id}/comments", response_model=CommentResponse)
def add_comment(id: int, comment: CommentBase, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    post = db.query(Post).filter(Post.id == id).first()
    if not post: raise HTTPException(status_code=404, detail="Post nie istnieje")
    
    new_comment = Comment(content=comment.content, author_id=current_user.id, post_id=id)
    db.add(new_comment)
    db.commit()
    db.refresh(new_comment)
    return new_comment

@app.get("/posts/{id}/comments", response_model=List[CommentResponse])
def get_comments_for_post(id: int, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.id == id).first()
    if not post: raise HTTPException(status_code=404, detail="Post nie istnieje")
    return post.comments

@app.delete("/comments/{id}")
def delete_comment(id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    comment = db.query(Comment).filter(Comment.id == id).first()
    if not comment: raise HTTPException(status_code=404, detail="Komentarz nie istnieje")
    
    # Tylko autor lub admin
    if comment.author_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Nie masz uprawnień do usunięcia tego komentarza")
    
    db.delete(comment)
    db.commit()
    return {"message": "Komentarz usunięty"}


# ==========================================
# ĆWICZENIE 2 — Profil użytkownika
# ==========================================

class UserUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None

class PasswordChange(BaseModel):
    current_password: str
    new_password: str

@app.get("/users/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@app.patch("/users/me", response_model=UserResponse)
def update_me(update_data: UserUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if update_data.email:
        if db.query(User).filter(User.email == update_data.email, User.id != current_user.id).first():
            raise HTTPException(status_code=400, detail="Email jest już zajęty")
        current_user.email = update_data.email
        
    if update_data.username:
        if db.query(User).filter(User.username == update_data.username, User.id != current_user.id).first():
            raise HTTPException(status_code=400, detail="Nazwa użytkownika zajęta")
        current_user.username = update_data.username

    db.commit()
    db.refresh(current_user)
    return current_user

@app.post("/users/me/change-password")
def change_password(passwords: PasswordChange, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not verify_password(passwords.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Obecne hasło jest nieprawidłowe")
    
    current_user.hashed_password = get_password_hash(passwords.new_password)
    db.commit()
    return {"message": "Hasło zostało zmienione"}

@app.get("/users/{id}/posts", response_model=List[PostResponse])
def get_user_posts(id: int, db: Session = Depends(get_db)):
    posts = db.query(Post).filter(Post.author_id == id).all()
    return posts


# ==========================================
# ĆWICZENIE 3 — Tagi i wyszukiwanie
# ==========================================

class TagCreate(BaseModel):
    name: str

class PostCreate(BaseModel):
    title: str
    content: str
    tag_ids: List[int] = [] # Dodano obsługę tagów przy tworzeniu

@app.post("/tags", response_model=TagResponse)
def create_tag(tag: TagCreate, db: Session = Depends(get_db), admin: User = Depends(get_current_admin)):
    existing = db.query(Tag).filter(Tag.name == tag.name).first()
    if existing: raise HTTPException(status_code=400, detail="Tag już istnieje")
    
    new_tag = Tag(name=tag.name)
    db.add(new_tag)
    db.commit()
    db.refresh(new_tag)
    return new_tag

@app.get("/tags", response_model=List[TagResponse])
def get_tags(db: Session = Depends(get_db)):
    return db.query(Tag).all()

@app.delete("/tags/{id}")
def delete_tag(id: int, db: Session = Depends(get_db), admin: User = Depends(get_current_admin)):
    tag = db.query(Tag).filter(Tag.id == id).first()
    if not tag: raise HTTPException(status_code=404, detail="Tag nie istnieje")
    db.delete(tag)
    db.commit()
    return {"message": "Tag usunięty"}

# Modyfikacja tworzenia posta, aby przypisywał tagi
@app.post("/posts", response_model=PostResponse)
def create_post(post: PostCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    new_post = Post(title=post.title, content=post.content, author_id=current_user.id)
    
    # Wyszukiwanie i przypisywanie tagów
    if post.tag_ids:
        tags = db.query(Tag).filter(Tag.id.in_(post.tag_ids)).all()
        new_post.tags.extend(tags)
        
    db.add(new_post)
    db.commit()
    db.refresh(new_post)
    return new_post

# Rozbudowane filtrowanie i wyszukiwanie
@app.get("/posts", response_model=List[PostResponse])
def get_all_posts(
    tag: Optional[str] = None, 
    search: Optional[str] = None, 
    db: Session = Depends(get_db)
):
    query = db.query(Post)
    
    # 3. Filtrowanie po nazwie tagu
    if tag:
        # has() sprawdza czy w kolekcji tags istnieje tag o podanej nazwie
        query = query.filter(Post.tags.any(Tag.name == tag))
        
    # 4. Wyszukiwanie pełnotekstowe w tytule i treści (case-insensitive - ilike)
    if search:
        search_term = f"%{search}%"
        # Używamy operatora 'or_', aby szukać tu LUB tu
        from sqlalchemy import or_
        query = query.filter(
            or_(
                Post.title.ilike(search_term),
                Post.content.ilike(search_term)
            )
        )
        
    return query.all()

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)