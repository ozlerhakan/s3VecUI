from fastapi import APIRouter, Depends, Form, Request

from ..deps import client, csrf_check, require_user
from ..errors import UserError
from ..main import fragment
from ._common import snippet

router = APIRouter(prefix="/tags", dependencies=[Depends(require_user), Depends(csrf_check)])


def _render(request, s3v, arn, snip=None):
    tags = s3v.list_tags_for_resource(resourceArn=arn).get("tags", {})
    return fragment(
        request,
        "tags.html",
        arn=arn,
        tags=tags,
        snippet=snip or snippet(request, "ListTagsForResource", {"resourceArn": arn}),
    )


@router.get("")
def show(request: Request, arn: str, s3v=Depends(client)):
    return _render(request, s3v, arn)


@router.post("/add")
def add(
    request: Request,
    arn: str = Form(...),
    key: str = Form(...),
    value: str = Form(""),
    s3v=Depends(client),
):
    key = key.strip()
    if not key:
        raise UserError("Tag key is required")
    kw = {"resourceArn": arn, "tags": {key: value.strip()}}
    s3v.tag_resource(**kw)
    return _render(request, s3v, arn, snippet(request, "TagResource", kw))


@router.post("/remove")
def remove(request: Request, arn: str = Form(...), key: str = Form(...), s3v=Depends(client)):
    kw = {"resourceArn": arn, "tagKeys": [key]}
    s3v.untag_resource(**kw)
    return _render(request, s3v, arn, snippet(request, "UntagResource", kw))
