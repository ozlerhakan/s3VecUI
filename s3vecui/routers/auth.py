import bcrypt
from fastapi import APIRouter, Depends, Form, Request

from .. import config, db
from ..deps import csrf_check
from ..main import redirect, render

router = APIRouter(dependencies=[Depends(csrf_check)])


@router.get("/signup")
def signup_form(request: Request):
    if not config.ALLOW_SIGNUP:
        return redirect(request, "/login")
    return render(request, "auth/signup.html", error=None)


@router.post("/signup")
def signup(request: Request, username: str = Form(...), password: str = Form(...)):
    if not config.ALLOW_SIGNUP:
        return redirect(request, "/login")
    username = username.strip()
    if len(username) < 2 or len(password) < 8:
        return render(
            request,
            "auth/signup.html",
            status=400,
            error="Username must be 2+ chars and password 8+ chars.",
        )
    if db.get_user_by_name(username):
        return render(request, "auth/signup.html", status=400, error="Username already taken.")
    pw = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    request.session["user_id"] = db.create_user(username, pw)
    return redirect(request, "/buckets")


@router.get("/login")
def login_form(request: Request):
    return render(request, "auth/login.html", error=None)


@router.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    user = db.get_user_by_name(username.strip())
    if not user or not bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
        return render(request, "auth/login.html", status=401, error="Wrong username or password.")
    request.session["user_id"] = user["id"]
    return redirect(request, "/buckets")


@router.post("/logout")
def logout(request: Request):
    request.session.pop("user_id", None)
    return redirect(request, "/login")
