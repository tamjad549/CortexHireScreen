"""Small signed-cookie authentication layer with scrypt password hashing."""
import base64, hashlib, hmac, re, secrets, time
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator, model_validator
from app.config import get_settings
from app.services.database import session_factory
from app.services.models import User

COOKIE = "cortex_session"
router = APIRouter(prefix="/auth", tags=["authentication"])

class SignupRequest(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(min_length=12, max_length=128)
    confirm_password: str
    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        value = value.strip().casefold()
        if len(value) > 320 or not re.fullmatch(r"[^\s@]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}", value):
            raise ValueError("Enter a valid email address.")
        return value
    @model_validator(mode="after")
    def match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self

class SigninRequest(BaseModel):
    email: str
    password: str

def _password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(digest).decode()

def _check_password(password, encoded):
    try:
        salt_text, digest_text = encoded.split("$", 1)
        expected = base64.urlsafe_b64decode(digest_text)
        actual = hashlib.scrypt(password.encode(), salt=base64.urlsafe_b64decode(salt_text), n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False

def _sign(value):
    key = get_settings().effective_session_secret.encode()
    sig = hmac.new(key, value.encode(), hashlib.sha256).hexdigest()
    return value + "." + sig

def _user_from_cookie(cookie):
    try:
        payload, signature = cookie.rsplit(".", 1)
        if not hmac.compare_digest(_sign(payload).rsplit(".", 1)[1], signature):
            return None
        user_id, issued = payload.split(".", 1)
        if int(issued) + get_settings().session_max_age_seconds < int(time.time()):
            return None
        with session_factory()() as db:
            user = db.get(User, user_id)
            return {"id": user.id, "email": user.email} if user else None
    except (ValueError, TypeError):
        return None

def require_user(request: Request):
    user = _user_from_cookie(request.cookies.get(COOKIE, ""))
    if not user:
        raise HTTPException(401, "Please sign in to continue.")
    return user

def _set_cookie(response, user_id):
    value = _sign(f"{user_id}.{int(time.time())}")
    settings = get_settings()
    response.set_cookie(COOKIE, value, max_age=settings.session_max_age_seconds, httponly=True, secure=settings.app_env.lower() != "development", samesite="lax", path="/")

@router.post("/signup", status_code=201)
def signup(req: SignupRequest, response: Response):
    with session_factory()() as db:
        if db.query(User).filter_by(email=req.email).first():
            raise HTTPException(409, "An account with this email already exists.")
        user = User(id=str(uuid4()), email=req.email, password_hash=_password_hash(req.password))
        db.add(user)
        db.commit()
    _set_cookie(response, user.id)
    return {"id": user.id, "email": user.email}

@router.post("/signin")
def signin(req: SigninRequest, response: Response):
    email = req.email.strip().casefold()
    with session_factory()() as db:
        user = db.query(User).filter_by(email=email).first()
        if not user or not _check_password(req.password, user.password_hash):
            raise HTTPException(401, "Email or password is incorrect.")
        user_id, user_email = user.id, user.email
    _set_cookie(response, user_id)
    return {"id": user_id, "email": user_email}

@router.post("/signout", status_code=204)
def signout(response: Response):
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=get_settings().app_env.lower() != "development", samesite="lax")

@router.get("/me")
def me(user=Depends(require_user)):
    return user
