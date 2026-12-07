import json
import time

from botocore import xform_name
from botocore.exceptions import ParamValidationError

from .errors import UserError
from .snippets import OPS

GROUPS = [
    (
        "Buckets",
        [
            "ListVectorBuckets",
            "GetVectorBucket",
            "CreateVectorBucket",
            "DeleteVectorBucket",
            "PutVectorBucketDefaultIndexMode",
        ],
    ),
    (
        "Bucket policy",
        ["GetVectorBucketPolicy", "PutVectorBucketPolicy", "DeleteVectorBucketPolicy"],
    ),
    (
        "Indexes",
        [
            "ListIndexes",
            "GetIndex",
            "CreateIndex",
            "UpdateIndexMode",
            "UpdateMetadataConfiguration",
            "DeleteIndex",
        ],
    ),
    ("Vectors", ["ListVectors", "GetVectors", "PutVectors", "QueryVectors", "DeleteVectors"]),
    ("Tags", ["ListTagsForResource", "TagResource", "UntagResource"]),
]

assert sorted(op for _, ops in GROUPS for op in ops) == OPS

MUTATING = {
    op for op in OPS if op.startswith(("Put", "Delete", "Create", "Update", "Tag", "Untag"))
}

B, IX = "my-bucket", "my-index"
ARN = "arn:aws:s3vectors:us-east-1:123456789012:bucket/my-bucket"
POLICY = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {"AWS": "arn:aws:iam::123456789012:root"},
            "Action": ["s3vectors:GetVectors", "s3vectors:QueryVectors"],
            "Resource": "arn:aws:s3vectors:us-east-1:123456789012:bucket/my-bucket/index/*",
        }
    ],
}

CONSOLE_TEMPLATES = {
    "ListVectorBuckets": {"maxResults": 50},
    "GetVectorBucket": {"vectorBucketName": B},
    "CreateVectorBucket": {
        "vectorBucketName": B,
        "encryptionConfiguration": {"sseType": "AES256"},
    },
    "DeleteVectorBucket": {"vectorBucketName": B},
    "PutVectorBucketDefaultIndexMode": {"vectorBucketName": B, "defaultIndexMode": "ENHANCED"},
    "GetVectorBucketPolicy": {"vectorBucketName": B},
    "PutVectorBucketPolicy": {"vectorBucketName": B, "policy": json.dumps(POLICY)},
    "DeleteVectorBucketPolicy": {"vectorBucketName": B},
    "ListIndexes": {"vectorBucketName": B, "maxResults": 50},
    "GetIndex": {"vectorBucketName": B, "indexName": IX},
    "CreateIndex": {
        "vectorBucketName": B,
        "indexName": IX,
        "dataType": "float32",
        "dimension": 4,
        "distanceMetric": "cosine",
        "metadataConfiguration": {"nonFilterableMetadataKeys": ["source_text"]},
    },
    "UpdateIndexMode": {"vectorBucketName": B, "indexName": IX, "indexMode": "ENHANCED"},
    "UpdateMetadataConfiguration": {
        "vectorBucketName": B,
        "indexName": IX,
        "add": {"textSearchConfigurations": [{"metadataKey": "source_text", "language": "en"}]},
    },
    "DeleteIndex": {"vectorBucketName": B, "indexName": IX},
    "ListVectors": {
        "vectorBucketName": B,
        "indexName": IX,
        "maxResults": 50,
        "returnMetadata": True,
        "returnData": False,
    },
    "GetVectors": {
        "vectorBucketName": B,
        "indexName": IX,
        "keys": ["doc-1"],
        "returnData": True,
        "returnMetadata": True,
    },
    "PutVectors": {
        "vectorBucketName": B,
        "indexName": IX,
        "vectors": [
            {
                "key": "doc-1",
                "data": {"float32": [0.1, 0.2, 0.3, 0.4]},
                "metadata": {"genre": "scifi", "year": 2001},
            }
        ],
    },
    "QueryVectors": {
        "vectorBucketName": B,
        "indexName": IX,
        "topK": 10,
        "queryVector": {"float32": [0.1, 0.2, 0.3, 0.4]},
        "filter": {"genre": {"$eq": "scifi"}},
        "returnDistance": True,
        "returnMetadata": True,
    },
    "DeleteVectors": {"vectorBucketName": B, "indexName": IX, "keys": ["doc-1"]},
    "ListTagsForResource": {"resourceArn": ARN},
    "TagResource": {"resourceArn": ARN, "tags": {"env": "dev"}},
    "UntagResource": {"resourceArn": ARN, "tagKeys": ["env"]},
}

assert sorted(CONSOLE_TEMPLATES) == OPS


def template(op, bucket=None, index=None):
    params = json.loads(json.dumps(CONSOLE_TEMPLATES[op]))
    if bucket and "vectorBucketName" in params:
        params["vectorBucketName"] = bucket
    if index and "indexName" in params:
        params["indexName"] = index
    return params


def parse_params(text):
    try:
        params = json.loads(text or "{}")
    except ValueError as e:
        raise UserError(f"Params are not valid JSON: {e}") from e
    if not isinstance(params, dict):
        raise UserError("Params must be a JSON object")
    return params


def run(client, op, params):
    if op not in OPS:
        raise UserError(f"Unknown operation {op}")
    start = time.perf_counter()
    try:
        resp = getattr(client, xform_name(op))(**params)
    except ParamValidationError as e:
        raise UserError(str(e)) from e
    elapsed = (time.perf_counter() - start) * 1000
    meta = resp.pop("ResponseMetadata", {})
    return {
        "status": meta.get("HTTPStatusCode"),
        "request_id": meta.get("RequestId"),
        "elapsed_ms": round(elapsed, 1),
        "body": resp,
    }


def collapse(obj, limit=16):
    if isinstance(obj, dict):
        return {k: collapse(v, limit) for k, v in obj.items()}
    if isinstance(obj, list):
        if len(obj) > limit and all(isinstance(x, int | float) for x in obj):
            return obj[:limit] + [f"… {len(obj) - limit} more ({len(obj)} total)"]
        return [collapse(v, limit) for v in obj]
    return obj


def dumps(obj, collapse_arrays=True):
    if collapse_arrays:
        obj = collapse(obj)
    return json.dumps(obj, indent=2, default=str)
