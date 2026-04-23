from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey, TIMESTAMP, func, or_
from sqlalchemy.orm import declarative_base, sessionmaker, Session, relationship
from sqlalchemy.engine import URL
from fastapi.middleware.cors import CORSMiddleware

DATABASE_URL = URL.create(
    drivername="postgresql",
    username="santosh",
    password="Santosh@25",
    host="localhost",
    port=5432,
    database="snipet"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password = Column(Text, nullable=False)

    snippets = relationship("Snippet", back_populates="owner", cascade="all, delete")


class Snippet(Base):
    __tablename__ = "snippets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    title = Column(String(100), nullable=False)
    language = Column(String(50))
    project = Column(String(50))
    description = Column(Text)
    code = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now())

    owner = relationship("User", back_populates="snippets")


Base.metadata.create_all(bind=engine)

class Auth(BaseModel):
    username: str
    password: str


class SnippetCreate(BaseModel):
    username: str
    title: str
    language: str
    project: str
    description: str
    code: str

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/")
def home():
    return {"message":"API is running"}
@app.post("/auth")
def login_or_register(data: Auth, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == data.username).first()

    if user:
        if user.password != data.password:
            raise HTTPException(status_code=401, detail="Wrong password")
    else:
        user = User(username=data.username, password=data.password)
        db.add(user)
        db.commit()
        db.refresh(user)

    return {"message": "success", "user_id": user.id}


@app.post("/snippets")
def add_snippet(payload: SnippetCreate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    snippet = Snippet(
        user_id=user.id,
        title=payload.title,
        language=payload.language,
        project=payload.project,
        description=payload.description,
        code=payload.code
    )

    db.add(snippet)
    db.commit()
    db.refresh(snippet)

    return {"message": "added", "id": snippet.id}

@app.get("/snippets/{username}")
def get_snippets(username: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    snippets = db.query(Snippet)\
        .filter(Snippet.user_id == user.id)\
        .order_by(Snippet.id.desc())\
        .all()

    return [
        {
            "id": s.id,
            "title": s.title,
            "language": s.language,
            "project": s.project,
            "description": s.description,
            "code": s.code,
            "time": str(s.created_at)
        }
        for s in snippets
    ]

@app.get("/search/{username}")
def search_snippets(username: str, q: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    results = db.query(Snippet).filter(
        Snippet.user_id == user.id,
        or_(
            Snippet.title.ilike(f"%{q}%"),
            Snippet.description.ilike(f"%{q}%"),
            Snippet.language.ilike(f"%{q}%"),
            Snippet.project.ilike(f"%{q}%")
        )
    ).all()

    return [
        {
            "id": s.id,
            "title": s.title,
            "language": s.language,
            "project": s.project,
            "description": s.description,
            "code": s.code,
            "time": str(s.created_at)
        }
        for s in results
    ]

@app.delete("/snippets/{snippet_id}")
def delete_snippet(snippet_id: int, username: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    snippet = db.query(Snippet).filter(
        Snippet.id == snippet_id,
        Snippet.user_id == user.id
    ).first()

    if not snippet:
        raise HTTPException(status_code=404, detail="Snippet not found")

    db.delete(snippet)
    db.commit()

    return {"message": "deleted"}