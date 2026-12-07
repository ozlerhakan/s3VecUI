import json

from fastapi import APIRouter, Depends, Form, Request

from ..deps import client, csrf_check, require_user
from ..errors import UserError
from ..main import flash, fragment, redirect, render
from ._common import encryption, parse_tags, snippet

router = APIRouter(prefix="/buckets", dependencies=[Depends(require_user), Depends(csrf_check)])
PAGE = 50
LANGUAGES = ["en", "fr", "es", "pt", "it", "de", "nl", "zh", "ja", "ko"]

SAMPLE_POLICY = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "ReadOnlyQuery",
            "Effect": "Allow",
            "Principal": {"AWS": "arn:aws:iam::ACCOUNT:role/reader"},
            "Action": ["s3vectors:GetVectors", "s3vectors:QueryVectors", "s3vectors:ListVectors"],
            "Resource": "arn:aws:s3vectors:REGION:ACCOUNT:bucket/BUCKET/index/*",
        }
    ],
}


def _sample_policy(b):
    _, _, _, region, account, _ = b["vectorBucketArn"].split(":", 5)
    return (
        json.dumps(SAMPLE_POLICY, indent=2)
        .replace("REGION", region)
        .replace("ACCOUNT", account)
        .replace("BUCKET", b["vectorBucketName"])
    )


def _bucket(s3v, name):
    return s3v.get_vector_bucket(vectorBucketName=name)["vectorBucket"]


def _list_kwargs(bucket, prefix, token):
    kw = {"vectorBucketName": bucket, "maxResults": PAGE}
    if prefix:
        kw["prefix"] = prefix
    if token:
        kw["nextToken"] = token
    return kw


@router.get("/{bucket}")
def indexes(request: Request, bucket: str, prefix: str = "", s3v=Depends(client)):
    b = _bucket(s3v, bucket)
    kw = _list_kwargs(bucket, prefix, None)
    resp = s3v.list_indexes(**kw)
    return render(
        request,
        "indexes/list.html",
        tab="indexes",
        bucket=b,
        prefix=prefix,
        indexes=resp.get("indexes", []),
        next_token=resp.get("nextToken"),
        snippet=snippet(request, "ListIndexes", kw),
        create_snippet=snippet(
            request,
            "CreateIndex",
            {
                "vectorBucketName": bucket,
                "indexName": "my-index",
                "dataType": "float32",
                "dimension": 1024,
                "distanceMetric": "cosine",
            },
        ),
    )


@router.get("/{bucket}/indexes/rows")
def rows(request: Request, bucket: str, prefix: str = "", token: str = "", s3v=Depends(client)):
    resp = s3v.list_indexes(**_list_kwargs(bucket, prefix, token))
    return fragment(
        request,
        "indexes/rows.html",
        bucket_name=bucket,
        prefix=prefix,
        indexes=resp.get("indexes", []),
        next_token=resp.get("nextToken"),
    )


@router.get("/{bucket}/indexes/{index}/meta")
def meta(request: Request, bucket: str, index: str, s3v=Depends(client)):
    idx = s3v.get_index(vectorBucketName=bucket, indexName=index)["index"]
    return fragment(request, "indexes/meta.html", idx=idx)


def _text_configs(text):
    out = []
    for item in text.replace("\n", ",").split(","):
        item = item.strip()
        key, sep, lang = item.rpartition(":")
        if sep and lang.strip() in LANGUAGES:
            out.append({"metadataKey": key.strip(), "language": lang.strip()})
        elif item:
            out.append({"metadataKey": item})
    return out


def _create_kwargs(
    bucket, name, dimension, metric, non_filterable, text_search, sse, kms_key_arn, tags
):
    try:
        dim = int(dimension)
    except ValueError as e:
        raise UserError("Dimension must be an integer") from e
    kw = {
        "vectorBucketName": bucket,
        "indexName": name.strip(),
        "dataType": "float32",
        "dimension": dim,
        "distanceMetric": metric,
    }
    meta = {}
    keys = [k.strip() for k in non_filterable.replace("\n", ",").split(",") if k.strip()]
    if keys:
        meta["nonFilterableMetadataKeys"] = keys
    text = _text_configs(text_search)
    if text:
        meta["textSearchConfigurations"] = text
    if meta:
        kw["metadataConfiguration"] = meta
    enc = encryption(sse, kms_key_arn)
    if enc:
        kw["encryptionConfiguration"] = enc
    t = parse_tags(tags)
    if t:
        kw["tags"] = t
    return kw


@router.get("/{bucket}/indexes/new")
def new(request: Request, bucket: str):
    return fragment(
        request,
        "indexes/new.html",
        bucket_name=bucket,
        snippet=snippet(
            request,
            "CreateIndex",
            _create_kwargs(bucket, "", "1024", "cosine", "", "", "", "", ""),
        ),
    )


@router.post("/{bucket}/indexes/snippet")
def create_snippet(
    request: Request,
    bucket: str,
    name: str = Form(""),
    dimension: str = Form("1024"),
    metric: str = Form("cosine"),
    non_filterable: str = Form(""),
    text_search: str = Form(""),
    sse: str = Form(""),
    kms_key_arn: str = Form(""),
    tags: str = Form(""),
):
    kw = _create_kwargs(
        bucket, name, dimension, metric, non_filterable, text_search, sse, kms_key_arn, tags
    )
    return fragment(request, "code_panel.html", snippet=snippet(request, "CreateIndex", kw))


@router.post("/{bucket}/indexes")
def create(
    request: Request,
    bucket: str,
    name: str = Form(...),
    dimension: str = Form(...),
    metric: str = Form("cosine"),
    non_filterable: str = Form(""),
    text_search: str = Form(""),
    sse: str = Form(""),
    kms_key_arn: str = Form(""),
    tags: str = Form(""),
    s3v=Depends(client),
):
    kw = _create_kwargs(
        bucket, name, dimension, metric, non_filterable, text_search, sse, kms_key_arn, tags
    )
    s3v.create_index(**kw)
    flash(request, f"Created index {kw['indexName']}")
    return redirect(request, f"/buckets/{bucket}/indexes/{kw['indexName']}")


@router.get("/{bucket}/properties")
def properties(request: Request, bucket: str, s3v=Depends(client)):
    b = _bucket(s3v, bucket)
    return render(
        request,
        "indexes/properties.html",
        tab="properties",
        bucket=b,
        snippet=snippet(request, "GetVectorBucket", {"vectorBucketName": bucket}),
        mode_snippet=snippet(
            request,
            "PutVectorBucketDefaultIndexMode",
            {"vectorBucketName": bucket, "defaultIndexMode": b.get("defaultIndexMode", "CLASSIC")},
        ),
    )


@router.post("/{bucket}/properties/mode")
def set_mode(request: Request, bucket: str, mode: str = Form(...), s3v=Depends(client)):
    s3v.put_vector_bucket_default_index_mode(vectorBucketName=bucket, defaultIndexMode=mode)
    flash(request, f"Default index mode set to {mode}")
    return redirect(request, f"/buckets/{bucket}/properties")


@router.get("/{bucket}/policy")
def policy(request: Request, bucket: str, s3v=Depends(client)):
    b = _bucket(s3v, bucket)
    try:
        doc = s3v.get_vector_bucket_policy(vectorBucketName=bucket)["policy"]
        doc = json.dumps(json.loads(doc), indent=2)
    except s3v.exceptions.NotFoundException:
        doc = ""
    sample = _sample_policy(b)
    return render(
        request,
        "indexes/policy.html",
        tab="policy",
        bucket=b,
        policy=doc,
        sample=sample,
        snippet=snippet(request, "GetVectorBucketPolicy", {"vectorBucketName": bucket}),
        put_snippet=snippet(
            request, "PutVectorBucketPolicy", {"vectorBucketName": bucket, "policy": doc}
        ),
    )


def _policy_kwargs(bucket, policy):
    try:
        doc = json.loads(policy)
    except ValueError as e:
        raise UserError(f"Policy is not valid JSON: {e}") from e
    return {"vectorBucketName": bucket, "policy": json.dumps(doc)}


@router.post("/{bucket}/policy/snippet")
def policy_snippet(request: Request, bucket: str, policy: str = Form("")):
    try:
        kw = _policy_kwargs(bucket, policy)
    except UserError:
        kw = {"vectorBucketName": bucket, "policy": policy}
    return fragment(
        request, "code_panel.html", snippet=snippet(request, "PutVectorBucketPolicy", kw)
    )


@router.post("/{bucket}/policy")
def put_policy(request: Request, bucket: str, policy: str = Form(...), s3v=Depends(client)):
    s3v.put_vector_bucket_policy(**_policy_kwargs(bucket, policy))
    flash(request, "Bucket policy saved")
    return redirect(request, f"/buckets/{bucket}/policy")


@router.post("/{bucket}/policy/delete")
def delete_policy(request: Request, bucket: str, s3v=Depends(client)):
    s3v.delete_vector_bucket_policy(vectorBucketName=bucket)
    flash(request, "Bucket policy deleted")
    return redirect(request, f"/buckets/{bucket}/policy")


@router.get("/{bucket}/tags")
def bucket_tags(request: Request, bucket: str, s3v=Depends(client)):
    b = _bucket(s3v, bucket)
    return render(request, "indexes/tags.html", tab="tags", bucket=b)


def _index(s3v, bucket, index):
    return s3v.get_index(vectorBucketName=bucket, indexName=index)["index"]


@router.get("/{bucket}/indexes/{index}/info")
def info(request: Request, bucket: str, index: str, s3v=Depends(client)):
    idx = _index(s3v, bucket, index)
    return render(
        request,
        "indexes/info.html",
        tab="info",
        bucket_name=bucket,
        idx=idx,
        snippet=snippet(request, "GetIndex", {"vectorBucketName": bucket, "indexName": index}),
        mode_snippet=snippet(
            request,
            "UpdateIndexMode",
            {
                "vectorBucketName": bucket,
                "indexName": index,
                "indexMode": idx.get("indexMode", "CLASSIC"),
            },
        ),
        languages=LANGUAGES,
        text_snippet=snippet(
            request, "UpdateMetadataConfiguration", _text_add_kwargs(bucket, index, "", "")
        ),
    )


@router.post("/{bucket}/indexes/{index}/info/mode")
def index_mode(
    request: Request, bucket: str, index: str, mode: str = Form(...), s3v=Depends(client)
):
    s3v.update_index_mode(vectorBucketName=bucket, indexName=index, indexMode=mode)
    flash(request, f"Index mode set to {mode}")
    return redirect(request, f"/buckets/{bucket}/indexes/{index}/info")


def _text_add_kwargs(bucket, index, key, language):
    cfg = {"metadataKey": key.strip()}
    if language:
        cfg["language"] = language
    return {
        "vectorBucketName": bucket,
        "indexName": index,
        "add": {"textSearchConfigurations": [cfg]},
    }


@router.post("/{bucket}/indexes/{index}/info/text-search/snippet")
def text_search_snippet(
    request: Request, bucket: str, index: str, key: str = Form(""), language: str = Form("")
):
    kw = _text_add_kwargs(bucket, index, key, language)
    return fragment(
        request, "code_panel.html", snippet=snippet(request, "UpdateMetadataConfiguration", kw)
    )


@router.post("/{bucket}/indexes/{index}/info/text-search")
def text_search_add(
    request: Request,
    bucket: str,
    index: str,
    key: str = Form(...),
    language: str = Form(""),
    s3v=Depends(client),
):
    kw = _text_add_kwargs(bucket, index, key, language)
    s3v.update_metadata_configuration(**kw)
    flash(request, f"Full-text search on {key.strip()} is building")
    return redirect(request, f"/buckets/{bucket}/indexes/{index}/info")


@router.post("/{bucket}/indexes/{index}/info/text-search/delete")
def text_search_delete(
    request: Request, bucket: str, index: str, key: str = Form(...), s3v=Depends(client)
):
    s3v.update_metadata_configuration(
        vectorBucketName=bucket,
        indexName=index,
        delete={"textSearchConfigurations": [{"metadataKey": key}]},
    )
    flash(request, f"Removed full-text search on {key}")
    return redirect(request, f"/buckets/{bucket}/indexes/{index}/info")


@router.get("/{bucket}/indexes/{index}/delete")
def delete_confirm(request: Request, bucket: str, index: str):
    return fragment(
        request,
        "indexes/delete.html",
        bucket_name=bucket,
        index_name=index,
        snippet=snippet(request, "DeleteIndex", {"vectorBucketName": bucket, "indexName": index}),
    )


@router.post("/{bucket}/indexes/{index}/delete")
def delete(
    request: Request, bucket: str, index: str, confirm_name: str = Form(""), s3v=Depends(client)
):
    if confirm_name.strip() != index:
        raise UserError("Type the index name exactly to confirm deletion")
    s3v.delete_index(vectorBucketName=bucket, indexName=index)
    flash(request, f"Deleted index {index}")
    return redirect(request, f"/buckets/{bucket}")
