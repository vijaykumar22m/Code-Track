from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, String, Text, Boolean, DateTime, Integer
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel, EmailStr, Field
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import List, Optional
import os
import uuid
from dotenv import load_dotenv
from pathlib import Path
import logging

# Load environment variables
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Database setup
DATABASE_URL = os.environ.get('DATABASE_URL', 'postgresql://localhost:5432/codesnippets')
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# JWT settings
JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'your-secret-key-change-this')
JWT_ALGORITHM = os.environ.get('JWT_ALGORITHM', 'HS256')
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get('JWT_ACCESS_TOKEN_EXPIRE_MINUTES', '30'))

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Database Models
class User(Base):
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class CodeSnippet(Base):
    __tablename__ = "code_snippets"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=False)
    title = Column(String, nullable=False)
    code = Column(Text, nullable=False)
    language = Column(String, nullable=False)
    description = Column(Text)
    tags = Column(String)  # Comma-separated tags
    is_private = Column(Boolean, default=True)
    is_favorite = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Create tables
Base.metadata.create_all(bind=engine)

# Pydantic models
class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    created_at: datetime

class Token(BaseModel):
    access_token: str
    token_type: str

class CodeSnippetCreate(BaseModel):
    title: str
    code: str
    language: str
    description: Optional[str] = None
    tags: Optional[str] = None
    is_private: bool = True
    is_favorite: bool = False

class CodeSnippetUpdate(BaseModel):
    title: Optional[str] = None
    code: Optional[str] = None
    language: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[str] = None
    is_private: Optional[bool] = None
    is_favorite: Optional[bool] = None

class CodeSnippetResponse(BaseModel):
    id: str
    title: str
    code: str
    language: str
    description: Optional[str]
    tags: Optional[str]
    is_private: bool
    is_favorite: bool
    created_at: datetime
    updated_at: datetime

# FastAPI app setup
app = FastAPI(title="Code Snippet Organizer")
api_router = APIRouter(prefix="/api")

# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Auth helpers
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return encoded_jwt

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user

# Auth routes
@api_router.post("/auth/register", response_model=UserResponse)
async def register(user: UserCreate, db: Session = Depends(get_db)):
    # Check if user exists
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    hashed_password = get_password_hash(user.password)
    db_user = User(
        id=str(uuid.uuid4()),
        email=user.email,
        hashed_password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    return UserResponse(
        id=db_user.id,
        email=db_user.email,
        created_at=db_user.created_at
    )

@api_router.post("/auth/login", response_model=Token)
async def login(user: UserLogin, db: Session = Depends(get_db)):
    # Authenticate user
    db_user = db.query(User).filter(User.email == user.email).first()
    if not db_user or not verify_password(user.password, db_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Create access token
    access_token_expires = timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": db_user.email}, expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

@api_router.get("/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        created_at=current_user.created_at
    )

# Snippet routes
@api_router.post("/snippets", response_model=CodeSnippetResponse)
async def create_snippet(
    snippet: CodeSnippetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    db_snippet = CodeSnippet(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        **snippet.dict()
    )
    db.add(db_snippet)
    db.commit()
    db.refresh(db_snippet)
    
    return CodeSnippetResponse(
        id=db_snippet.id,
        title=db_snippet.title,
        code=db_snippet.code,
        language=db_snippet.language,
        description=db_snippet.description,
        tags=db_snippet.tags,
        is_private=db_snippet.is_private,
        is_favorite=db_snippet.is_favorite,
        created_at=db_snippet.created_at,
        updated_at=db_snippet.updated_at
    )

@api_router.get("/snippets", response_model=List[CodeSnippetResponse])
async def get_snippets(
    search: Optional[str] = None,
    language: Optional[str] = None,
    favorites_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(CodeSnippet).filter(CodeSnippet.user_id == current_user.id)
    
    if search:
        query = query.filter(
            (CodeSnippet.title.contains(search)) |
            (CodeSnippet.description.contains(search)) |
            (CodeSnippet.tags.contains(search))
        )
    
    if language:
        query = query.filter(CodeSnippet.language == language)
    
    if favorites_only:
        query = query.filter(CodeSnippet.is_favorite == True)
    
    snippets = query.order_by(CodeSnippet.updated_at.desc()).all()
    
    return [CodeSnippetResponse(
        id=s.id,
        title=s.title,
        code=s.code,
        language=s.language,
        description=s.description,
        tags=s.tags,
        is_private=s.is_private,
        is_favorite=s.is_favorite,
        created_at=s.created_at,
        updated_at=s.updated_at
    ) for s in snippets]

@api_router.get("/snippets/{snippet_id}", response_model=CodeSnippetResponse)
async def get_snippet(
    snippet_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    snippet = db.query(CodeSnippet).filter(
        CodeSnippet.id == snippet_id,
        CodeSnippet.user_id == current_user.id
    ).first()
    
    if not snippet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found"
        )
    
    return CodeSnippetResponse(
        id=snippet.id,
        title=snippet.title,
        code=snippet.code,
        language=snippet.language,
        description=snippet.description,
        tags=snippet.tags,
        is_private=snippet.is_private,
        is_favorite=snippet.is_favorite,
        created_at=snippet.created_at,
        updated_at=snippet.updated_at
    )

@api_router.put("/snippets/{snippet_id}", response_model=CodeSnippetResponse)
async def update_snippet(
    snippet_id: str,
    snippet_update: CodeSnippetUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    snippet = db.query(CodeSnippet).filter(
        CodeSnippet.id == snippet_id,
        CodeSnippet.user_id == current_user.id
    ).first()
    
    if not snippet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found"
        )
    
    # Update fields
    update_data = snippet_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(snippet, field, value)
    
    snippet.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(snippet)
    
    return CodeSnippetResponse(
        id=snippet.id,
        title=snippet.title,
        code=snippet.code,
        language=snippet.language,
        description=snippet.description,
        tags=snippet.tags,
        is_private=snippet.is_private,
        is_favorite=snippet.is_favorite,
        created_at=snippet.created_at,
        updated_at=snippet.updated_at
    )

@api_router.delete("/snippets/{snippet_id}")
async def delete_snippet(
    snippet_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    snippet = db.query(CodeSnippet).filter(
        CodeSnippet.id == snippet_id,
        CodeSnippet.user_id == current_user.id
    ).first()
    
    if not snippet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Snippet not found"
        )
    
    db.delete(snippet)
    db.commit()
    
    return {"message": "Snippet deleted successfully"}

@api_router.get("/snippets/languages/list")
async def get_languages(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    languages = db.query(CodeSnippet.language).filter(
        CodeSnippet.user_id == current_user.id
    ).distinct().all()
    
    return [lang[0] for lang in languages if lang[0]]

# Include router
app.include_router(api_router)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.get("/")
async def root():
    return {"message": "Code Snippet Organizer API"}