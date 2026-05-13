from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict
from typing import List, Optional
from datetime import datetime
import uvicorn

# --- KONFIGURACJA BAZY DANYCH (Dla Ćwiczenia 2) ---
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base, Session

SQLALCHEMY_DATABASE_URL = "sqlite:///./todos.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Model bazy danych (SQLAlchemy)
class DBTask(Base):
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(String, nullable=True)
    done = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

# Zależność (Dependency) do wstrzykiwania sesji bazy danych
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Inicjalizacja aplikacji
app = FastAPI(title="Laboratorium FastAPI")
templates = Jinja2Templates(directory="templates")

# ==========================================
# ĆWICZENIE 1 — Kalkulator API
# ==========================================

@app.get("/add")
def add(a: float, b: float):
    return {"result": a + b}

@app.get("/subtract")
def subtract(a: float, b: float):
    return {"result": a - b}

@app.get("/multiply")
def multiply(a: float, b: float):
    return {"result": a * b}

@app.get("/divide")
def divide(a: float, b: float):
    if b == 0:
        raise HTTPException(status_code=400, detail="Nie można dzielić przez zero!")
    return {"result": a / b}

# Opcjonalnie: endpoint POST przyjmujący listę
class NumberList(BaseModel):
    numbers: List[float]

@app.post("/sum_list")
def sum_list(payload: NumberList):
    return {"result": sum(payload.numbers)}


# ==========================================
# ĆWICZENIE 2 — TODO API (z bazą SQLite)
# ==========================================

# Schematy Pydantic (Walidacja wejścia/wyjścia)
class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    done: bool = False

class TaskCreate(TaskBase):
    pass

class TaskUpdate(TaskBase):
    pass

class TaskResponse(TaskBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True) # Dla Pydantic v2 (pozwala czytać z obiektów ORM)

@app.post("/tasks", response_model=TaskResponse)
def create_task(task: TaskCreate, db: Session = Depends(get_db)):
    db_task = DBTask(**task.model_dump())
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task

@app.get("/tasks", response_model=List[TaskResponse])
def get_tasks(done: Optional[bool] = None, search: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(DBTask)
    if done is not None:
        query = query.filter(DBTask.done == done)
    if search is not None:
        query = query.filter(DBTask.title.contains(search))
    return query.all()

@app.get("/tasks/{id}", response_model=TaskResponse)
def get_task(id: int, db: Session = Depends(get_db)):
    task = db.query(DBTask).filter(DBTask.id == id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Nie znaleziono zadania")
    return task

@app.put("/tasks/{id}", response_model=TaskResponse)
def update_task(id: int, task_update: TaskUpdate, db: Session = Depends(get_db)):
    db_task = db.query(DBTask).filter(DBTask.id == id).first()
    if not db_task:
        raise HTTPException(status_code=404, detail="Nie znaleziono zadania")
    
    for key, value in task_update.model_dump().items():
        setattr(db_task, key, value)
        
    db.commit()
    db.refresh(db_task)
    return db_task

@app.delete("/tasks/{id}")
def delete_task(id: int, db: Session = Depends(get_db)):
    db_task = db.query(DBTask).filter(DBTask.id == id).first()
    if not db_task:
        raise HTTPException(status_code=404, detail="Nie znaleziono zadania")
    db.delete(db_task)
    db.commit()
    return {"message": "Usunięto zadanie"}

@app.patch("/tasks/{id}/toggle", response_model=TaskResponse)
def toggle_task(id: int, db: Session = Depends(get_db)):
    db_task = db.query(DBTask).filter(DBTask.id == id).first()
    if not db_task:
        raise HTTPException(status_code=404, detail="Nie znaleziono zadania")
    db_task.done = not db_task.done # Zmiana stanu na przeciwny
    db.commit()
    db.refresh(db_task)
    return db_task


# ==========================================
# ĆWICZENIE 3 — Prosta strona z API
# ==========================================

# Prosta baza w pamięci na potrzeby notatek (żeby nie mieszać z TODO z Ćw 2)
notes_db = [
    {"id": 1, "content": "Kupić mleko"},
    {"id": 2, "content": "Nauczyć się FastAPI"}
]
note_id_counter = 3

class NoteCreate(BaseModel):
    content: str

# 1. Endpoint zwracający listę
@app.get("/api/notes")
def api_get_notes():
    return notes_db

# Endpoint do dodawania (wykorzystywany przez fetch w HTML)
@app.post("/api/notes")
def api_create_note(note: NoteCreate):
    global note_id_counter
    new_note = {"id": note_id_counter, "content": note.content}
    notes_db.append(new_note)
    note_id_counter += 1
    return new_note

# 4. Opcjonalnie: Endpoint do usuwania
@app.delete("/api/notes/{note_id}")
def api_delete_note(note_id: int):
    global notes_db
    notes_db = [n for n in notes_db if n["id"] != note_id]
    return {"message": "Usunięto"}

# 2. Utworzenie endpointu zwracającego HTML z Jinja2
@app.get("/notes", response_class=HTMLResponse)
def render_notes_page(request: Request):
    # Przekazujemy 'request' oraz naszą listę notatek do szablonu
    return templates.TemplateResponse(request=request, name="index.html", context={"notes": notes_db})


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)