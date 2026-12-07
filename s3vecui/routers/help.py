import json
from pathlib import Path

from fastapi import APIRouter, Depends, Request

from ..deps import require_user
from ..main import render

router = APIRouter(prefix="/help", dependencies=[Depends(require_user)])
POLICY = Path(__file__).parent.parent.parent / "docs" / "iam-policy.json"

SCREENS = [
    ("Connection test", ["sts:GetCallerIdentity", "s3vectors:ListVectorBuckets"]),
    (
        "Buckets",
        [
            "s3vectors:ListVectorBuckets",
            "s3vectors:CreateVectorBucket",
            "s3vectors:DeleteVectorBucket",
        ],
    ),
    (
        "Bucket tabs",
        [
            "s3vectors:GetVectorBucket",
            "s3vectors:ListIndexes",
            "s3vectors:GetIndex",
            "s3vectors:CreateIndex",
            "s3vectors:PutVectorBucketDefaultIndexMode",
            "s3vectors:GetVectorBucketPolicy",
            "s3vectors:PutVectorBucketPolicy",
            "s3vectors:DeleteVectorBucketPolicy",
            "s3vectors:ListTagsForResource",
            "s3vectors:TagResource",
            "s3vectors:UntagResource",
        ],
    ),
    (
        "Index explorer / query / info",
        [
            "s3vectors:ListVectors",
            "s3vectors:GetVectors",
            "s3vectors:PutVectors",
            "s3vectors:DeleteVectors",
            "s3vectors:QueryVectors",
            "s3vectors:UpdateIndexMode",
            "s3vectors:UpdateMetadataConfiguration",
            "s3vectors:DeleteIndex",
        ],
    ),
    ("Console", ["any s3vectors:* action you run"]),
]


@router.get("/permissions")
def permissions(request: Request):
    policy = json.dumps(json.loads(POLICY.read_text()), indent=2)
    return render(request, "help/permissions.html", screens=SCREENS, policy=policy)
