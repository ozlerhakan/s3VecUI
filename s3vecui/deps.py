from fastapi import Request

from . import aws, db
from .errors import NotAuthenticated, UserError

SAFE = {"GET", "HEAD", "OPTIONS"}


async def require_user(request: Request):
    user_id = request.session.get("user_id")
    user = db.get_user(user_id) if user_id else None
    if not user:
        raise NotAuthenticated()
    request.state.user = user
    return user


async def csrf_check(request: Request):
    if request.method in SAFE:
        return
    token = request.headers.get("X-CSRF-Token")
    if not token:
        form = await request.form()
        token = form.get("csrf")
    if not token or token != request.session.get("csrf"):
        raise UserError("Invalid CSRF token. Reload the page and try again.")


def client(request: Request):
    return aws.s3v(request)
