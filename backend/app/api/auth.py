from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.user import User
from app.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/auth", tags=["auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str
    role: str  # "teacher" | "parent"
    student_code: Optional[str] = None  # parent auto-link on registration


class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    name: str
    user_id: str


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    to_encode["exp"] = expire
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception
    return user


def require_teacher(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "teacher":
        raise HTTPException(status_code=403, detail="Teacher access required")
    return current_user


def require_parent(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "parent":
        raise HTTPException(status_code=403, detail="Parent access required")
    return current_user


@router.post("/register", response_model=Token)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    if user_in.role not in ("teacher", "parent"):
        raise HTTPException(status_code=400, detail="Role must be teacher or parent")
    existing = db.query(User).filter(User.email == user_in.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email=user_in.email,
        password_hash=hash_password(user_in.password),
        name=user_in.name,
        role=user_in.role,
    )
    db.add(user)
    db.flush()  # get user.id before commit

    # Auto-link parent to student if invite code provided
    if user_in.role == "parent" and user_in.student_code:
        from app.models.student import Student, ParentLink
        student = db.query(Student).filter(
            Student.student_code == user_in.student_code.upper().strip()
        ).first()
        if student:
            link = ParentLink(
                parent_user_id=user.id,
                student_id=student.id,
                accepted_at=datetime.utcnow(),
            )
            db.add(link)

    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": user.id, "role": user.role})
    return Token(access_token=token, token_type="bearer", role=user.role, name=user.name, user_id=user.id)


@router.post("/token", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    token = create_access_token({"sub": user.id, "role": user.role})
    return Token(access_token=token, token_type="bearer", role=user.role, name=user.name, user_id=user.id)


@router.get("/verify-code/{student_code}")
def verify_student_code(student_code: str, db: Session = Depends(get_db)):
    """Check if a student invite code is valid before registration."""
    from app.models.student import Student
    student = db.query(Student).filter(Student.student_code == student_code.upper().strip()).first()
    if not student:
        raise HTTPException(status_code=404, detail="Invalid invite code")
    return {"student_name": student.name, "student_code": student.student_code}


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "email": current_user.email, "name": current_user.name, "role": current_user.role}
