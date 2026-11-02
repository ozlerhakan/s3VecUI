import json

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, Form, Request

from .. import console as cx
from .. import db
from ..deps import client, csrf_check, require_user
from ..errors import UserError
from ..main import fragment, render
from ._common import snippet

router = APIRouter(prefix="/console", dependencies=[Depends(require_user), Depends(csrf_check)])


def _context(s3v, bucket):
    try:
        resp = s3v.list_vector_buckets(maxResults=100)
        buckets = [b["vectorBucketName"] for b in resp.get("vectorBuckets", [])]
        indexes = []
        if bucket:
            resp = s3v.list_indexes(vectorBucketName=bucket, maxResults=100)
            indexes = [i["indexName"] for i in resp.get("indexes", [])]
    except (ClientError, BotoCoreError):
        buckets, indexes = [], []
    return buckets, indexes


@router.get("")
def page(
    request: Request,
    op: str = "ListVectorBuckets",
    bucket: str = "",
    index: str = "",
    params: str = "",
    history: int = 0,
    s3v=Depends(client),
):
    user_id = request.state.user["id"]
    if history:
        row = db.get_history(user_id, history)
        if not row:
            raise UserError("History entry not found")
        op, params = row["op"], row["params"]
    if op not in cx.OPS:
        raise UserError(f"Unknown operation {op}")
    buckets, indexes = _context(s3v, bucket)
    if params:
        text = json.dumps(cx.parse_params(params), indent=2)
    else:
        text = json.dumps(cx.template(op, bucket, index), indent=2)
    return render(
        request,
        "console/page.html",
        groups=cx.GROUPS,
        op=op,
        bucket=bucket,
        index=index,
        buckets=buckets,
        indexes=indexes,
        params=text,
        mutating=op in cx.MUTATING,
        history=db.list_history(user_id),
        mutating_ops=cx.MUTATING,
    )


@router.post("/run")
def run(
    request: Request,
    op: str = Form(...),
    params: str = Form("{}"),
    confirm: str = Form(""),
    s3v=Depends(client),
):
    if op not in cx.OPS:
        raise UserError(f"Unknown operation {op}")
    kw = cx.parse_params(params)
    if op in cx.MUTATING and confirm != "1":
        raise UserError(f"{op} modifies data. Tick the confirmation box to run it.")
    user_id = request.state.user["id"]
    stored = json.dumps(kw, sort_keys=True)
    try:
        result = cx.run(s3v, op, kw)
    except ClientError as e:
        db.add_history(user_id, op, stored, e.response["ResponseMetadata"].get("HTTPStatusCode"))
        raise
    db.add_history(user_id, op, stored, result["status"])
    return fragment(
        request,
        "console/result.html",
        op=op,
        result=result,
        body=cx.dumps(result["body"]),
        snippet=snippet(request, op, kw),
        history=db.list_history(user_id),
        mutating_ops=cx.MUTATING,
    )
