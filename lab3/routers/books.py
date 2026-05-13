# routers/books.py
@router.get("/")
def list_books(
    author: Optional[str] = Query(None),
    genre: Optional[str] = Query(None),
    available: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(5, ge=1, le=100),  # Używamy limit=5 dla lepszej widoczności stron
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

    # Policz wszystkie wyniki PRZED nałożeniem offsetu i limitu
    total = q.count()
    items = q.offset((page - 1) * limit).limit(limit).all()

    # Zwracamy obiekt ze wszystkimi informacjami dla frontendu
    return {
        "total": total,
        "pages": (total + limit - 1) // limit if total > 0 else 1,
        "page": page,
        "items": items
    }