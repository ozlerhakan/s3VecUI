import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    NoCredentialsError,
    ProfileNotFound,
)
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import aws, config, db
from .errors import NoProfile, NotAuthenticated, UserError

BASE = Path(__file__).parent
templates = Jinja2Templates(directory=BASE / "templates")
templates.env.globals["asset_version"] = int((BASE / "static" / "app.css").stat().st_mtime)

ERROR_MESSAGES = {
    "AccessDeniedException": "Access denied. Check the IAM policy for this profile.",
    "AccessDenied": "Access denied. Check the IAM policy for this profile.",
    "NotFoundException": "Not found. It may have been deleted.",
    "ResourceNotFoundException": "Not found. It may have been deleted.",
    "ConflictException": "Conflict. The resource already exists or is busy.",
    "ThrottlingException": "Throttled. Slow down and retry.",
    "TooManyRequestsException": "Throttled. Slow down and retry.",
    "ValidationException": "The request was rejected as invalid.",
    "ServiceUnavailableException": "S3 Vectors is temporarily unavailable.",
}


def is_hx(request):
    h = request.headers
    return h.get("HX-Request") == "true" and h.get("HX-History-Restore-Request") != "true"


def flash(request, message, kind="success"):
    request.session["flash"] = {"message": message, "kind": kind}


def ctx(request, **kw):
    profile, region = aws.conn(request)
    return {
        "request": request,
        "user": getattr(request.state, "user", None),
        "profile": profile,
        "region": region,
        "csrf": request.session.get("csrf", ""),
        "flash": request.session.pop("flash", None),
        "allow_signup": config.ALLOW_SIGNUP,
        **kw,
    }


def render(request, name, status=200, headers=None, **kw):
    base = "partial.html" if is_hx(request) else "layout.html"
    return templates.TemplateResponse(
        request, name, ctx(request, base=base, **kw), status_code=status, headers=headers
    )


def fragment(request, name, status=200, headers=None, **kw):
    return templates.TemplateResponse(
        request, name, ctx(request, **kw), status_code=status, headers=headers
    )


def toast(request, message, kind="error", detail=None, status=200):
    return fragment(
        request,
        "toast.html",
        status=status,
        headers={"HX-Retarget": "#toasts", "HX-Reswap": "beforeend", "HX-Push-Url": "false"},
        message=message,
        kind=kind,
        detail=detail,
    )


def redirect(request, url, status=303):
    if is_hx(request):
        return HTMLResponse("", headers={"HX-Redirect": url})
    return RedirectResponse(url, status_code=status)


@asynccontextmanager
async def lifespan(app):
    db.init()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.middleware("http")
async def csrf_token(request, call_next):
    if "csrf" not in request.session:
        request.session["csrf"] = secrets.token_urlsafe(32)
    return await call_next(request)


app.add_middleware(
    SessionMiddleware,
    secret_key=config.SECRET_KEY,
    same_site="lax",
    max_age=config.SESSION_MAX_AGE,
)


@app.exception_handler(NotAuthenticated)
async def not_authenticated(request, exc):
    return redirect(request, "/login")


@app.exception_handler(UserError)
async def user_error(request, exc):
    if is_hx(request):
        return toast(request, str(exc))
    return render(request, "error.html", status=400, message=str(exc), detail=None)


@app.exception_handler(ClientError)
async def client_error(request, exc):
    err = exc.response.get("Error", {})
    code = err.get("Code", "ClientError")
    message = ERROR_MESSAGES.get(code, err.get("Message") or code)
    detail = f"{code}: {err.get('Message', '')}"
    if is_hx(request):
        return toast(request, message, detail=detail)
    return render(request, "error.html", status=502, message=message, detail=detail)


@app.exception_handler(NoProfile)
async def no_profile(request, exc):
    message = "No AWS profile selected. Pick a profile from ~/.aws/config to connect."
    if is_hx(request):
        return toast(request, message)
    return render(request, "error.html", status=409, message=message, connect=True)


@app.exception_handler(BotoCoreError)
async def botocore_error(request, exc):
    if isinstance(exc, NoCredentialsError | ProfileNotFound):
        profile = aws.conn(request)[0]
        message = f"No AWS credentials found for '{profile}'. Pick a profile to connect."
        if is_hx(request):
            return toast(request, message)
        return render(request, "error.html", status=502, message=message, connect=True)
    message = f"AWS client error: {exc}"
    if is_hx(request):
        return toast(request, message)
    return render(request, "error.html", status=502, message=message, detail=None)


from .routers import (  # noqa: E402
    auth,
    buckets,
    connection,
    console,
    help,
    indexes,
    query,
    tags,
    vectors,
)

for r in (auth, connection, buckets, indexes, vectors, query, tags, console, help):
    app.include_router(r.router)


@app.get("/")
def home(request: Request):
    return RedirectResponse("/buckets", status_code=303)
