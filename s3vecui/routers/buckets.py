from fastapi import APIRouter, Depends, Form, Request

from ..deps import client, csrf_check, require_user
from ..errors import UserError
from ..main import flash, fragment, redirect, render
from ._common import encryption, parse_tags, snippet

router = APIRouter(prefix="/buckets", dependencies=[Depends(require_user), Depends(csrf_check)])
PAGE = 50


def _list_kwargs(prefix, token):
    kw = {"maxResults": PAGE}
    if prefix:
        kw["prefix"] = prefix
    if token:
        kw["nextToken"] = token
    return kw


@router.get("")
def index(request: Request, prefix: str = "", s3v=Depends(client)):
    kw = _list_kwargs(prefix, None)
    resp = s3v.list_vector_buckets(**kw)
    return render(
        request,
        "buckets/list.html",
        prefix=prefix,
        buckets=resp.get("vectorBuckets", []),
        next_token=resp.get("nextToken"),
        snippet=snippet(request, "ListVectorBuckets", kw),
        create_snippet=snippet(
            request, "CreateVectorBucket", {"vectorBucketName": "my-vector-bucket"}
        ),
    )


@router.get("/rows")
def rows(request: Request, prefix: str = "", token: str = "", s3v=Depends(client)):
    resp = s3v.list_vector_buckets(**_list_kwargs(prefix, token))
    return fragment(
        request,
        "buckets/rows.html",
        prefix=prefix,
        buckets=resp.get("vectorBuckets", []),
        next_token=resp.get("nextToken"),
    )


def _create_kwargs(name, sse, kms_key_arn, tags):
    kw = {"vectorBucketName": name.strip()}
    enc = encryption(sse, kms_key_arn)
    if enc:
        kw["encryptionConfiguration"] = enc
    t = parse_tags(tags)
    if t:
        kw["tags"] = t
    return kw


@router.get("/new")
def new(request: Request):
    return fragment(
        request,
        "buckets/new.html",
        snippet=snippet(request, "CreateVectorBucket", {"vectorBucketName": ""}),
    )


@router.post("/snippet")
def create_snippet(
    request: Request,
    name: str = Form(""),
    sse: str = Form(""),
    kms_key_arn: str = Form(""),
    tags: str = Form(""),
):
    return fragment(
        request,
        "code_panel.html",
        snippet=snippet(
            request, "CreateVectorBucket", _create_kwargs(name, sse, kms_key_arn, tags)
        ),
    )


@router.post("")
def create(
    request: Request,
    name: str = Form(...),
    sse: str = Form(""),
    kms_key_arn: str = Form(""),
    tags: str = Form(""),
    s3v=Depends(client),
):
    kw = _create_kwargs(name, sse, kms_key_arn, tags)
    s3v.create_vector_bucket(**kw)
    flash(request, f"Created bucket {kw['vectorBucketName']}")
    return redirect(request, f"/buckets/{kw['vectorBucketName']}")


@router.get("/{bucket}/delete")
def delete_confirm(request: Request, bucket: str):
    return fragment(
        request,
        "buckets/delete.html",
        bucket=bucket,
        snippet=snippet(request, "DeleteVectorBucket", {"vectorBucketName": bucket}),
    )


@router.post("/{bucket}/delete")
def delete(request: Request, bucket: str, confirm_name: str = Form(""), s3v=Depends(client)):
    if confirm_name.strip() != bucket:
        raise UserError("Type the bucket name exactly to confirm deletion")
    s3v.delete_vector_bucket(vectorBucketName=bucket)
    flash(request, f"Deleted bucket {bucket}")
    return redirect(request, "/buckets")
