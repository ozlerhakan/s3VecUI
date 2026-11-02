import json
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Request

from .. import vectors as vx
from ..deps import client, csrf_check, require_user
from ..errors import UserError
from ..main import flash, fragment, redirect, render
from ._common import snippet

router = APIRouter(prefix="/buckets", dependencies=[Depends(require_user), Depends(csrf_check)])
SIZES = [10, 25, 50, 100, 250]


def _index(s3v, bucket, index):
    return s3v.get_index(vectorBucketName=bucket, indexName=index)["index"]


def _list_kwargs(bucket, index, size, data, token):
    kw = {
        "vectorBucketName": bucket,
        "indexName": index,
        "maxResults": size,
        "returnMetadata": True,
        "returnData": data,
    }
    if token:
        kw["nextToken"] = token
    return kw


@router.get("/{bucket}/indexes/{index}")
def explorer(
    request: Request,
    bucket: str,
    index: str,
    size: int = 50,
    data: int = 0,
    cols: str = "",
    token: str = "",
    s3v=Depends(client),
):
    idx = _index(s3v, bucket, index)
    size = size if size in SIZES else 50
    kw = _list_kwargs(bucket, index, size, bool(data), token)
    resp = s3v.list_vectors(**kw)
    vectors = resp.get("vectors", [])
    chosen = [c for c in cols.split(",") if c]
    non_filterable = set(idx.get("metadataConfiguration", {}).get("nonFilterableMetadataKeys", []))
    base = f"/buckets/{bucket}/indexes/{index}"

    def url(**over):
        params = {"size": size, "data": data, "cols": ",".join(chosen), "token": token}
        params.update(over)
        return base + "?" + urlencode({k: v for k, v in params.items() if v not in ("", 0, None)})

    def toggle(col):
        new = [c for c in chosen if c != col] if col in chosen else chosen + [col]
        return url(cols=",".join(new), token="")

    return render(
        request,
        "vectors/explorer.html",
        tab="vectors",
        bucket_name=bucket,
        idx=idx,
        vectors=vectors,
        fields=vx.fields(vectors),
        non_filterable=non_filterable,
        chosen=chosen,
        size=size,
        sizes=SIZES,
        data=data,
        next_token=resp.get("nextToken"),
        url=url,
        toggle=toggle,
        ib=base,
        snippet=snippet(request, "ListVectors", kw),
        preview=json.dumps,
    )


@router.get("/{bucket}/indexes/{index}/vectors/show")
def show(request: Request, bucket: str, index: str, key: str, s3v=Depends(client)):
    kw = {
        "vectorBucketName": bucket,
        "indexName": index,
        "keys": [key],
        "returnData": True,
        "returnMetadata": True,
    }
    found = s3v.get_vectors(**kw).get("vectors", [])
    if not found:
        raise UserError(f"Vector '{key}' not found")
    v = found[0]
    data = v.get("data", {}).get("float32", [])
    return fragment(
        request,
        "vectors/drawer.html",
        bucket_name=bucket,
        index_name=index,
        v=v,
        data=data,
        stats=vx.stats(data) if data else None,
        metadata_json=json.dumps(v.get("metadata", {}), indent=2),
        snippet=snippet(request, "GetVectors", kw),
    )


def _put_kwargs(bucket, index, mode, key, vector, metadata, batch):
    if mode == "batch":
        items = vx.parse_batch(batch)
    else:
        key = key.strip()
        if not key:
            raise UserError("Key is required")
        item = {"key": key, "data": {"float32": vx.parse_vector(vector)}}
        meta = vx.parse_metadata(metadata)
        if meta is not None:
            item["metadata"] = meta
        items = [item]
    return {"vectorBucketName": bucket, "indexName": index, "vectors": items}


@router.get("/{bucket}/indexes/{index}/vectors/put")
def put_form(request: Request, bucket: str, index: str, key: str = "", s3v=Depends(client)):
    idx = _index(s3v, bucket, index)
    vector, metadata = "", ""
    if key:
        found = s3v.get_vectors(
            vectorBucketName=bucket,
            indexName=index,
            keys=[key],
            returnData=True,
            returnMetadata=True,
        ).get("vectors", [])
        if found:
            vector = json.dumps(found[0].get("data", {}).get("float32", []))
            metadata = json.dumps(found[0].get("metadata", {}), indent=2)
    return fragment(
        request,
        "vectors/put.html",
        bucket_name=bucket,
        index_name=index,
        idx=idx,
        key=key,
        vector=vector,
        metadata=metadata,
        snippet=snippet(
            request,
            "PutVectors",
            {
                "vectorBucketName": bucket,
                "indexName": index,
                "vectors": [{"key": key or "doc-1", "data": {"float32": []}}],
            },
        ),
    )


@router.post("/{bucket}/indexes/{index}/vectors/snippet")
def put_snippet(
    request: Request,
    bucket: str,
    index: str,
    mode: str = Form("single"),
    key: str = Form(""),
    vector: str = Form(""),
    metadata: str = Form(""),
    batch: str = Form(""),
):
    try:
        kw = _put_kwargs(bucket, index, mode, key, vector, metadata, batch)
    except UserError as e:
        return fragment(request, "code_panel.html", snippet=None, error=str(e))
    return fragment(request, "code_panel.html", snippet=snippet(request, "PutVectors", kw))


@router.post("/{bucket}/indexes/{index}/vectors/put")
def put(
    request: Request,
    bucket: str,
    index: str,
    mode: str = Form("single"),
    key: str = Form(""),
    vector: str = Form(""),
    metadata: str = Form(""),
    batch: str = Form(""),
    s3v=Depends(client),
):
    kw = _put_kwargs(bucket, index, mode, key, vector, metadata, batch)
    idx = _index(s3v, bucket, index)
    vx.check_dimension(kw["vectors"], idx["dimension"])
    for chunk in vx.chunked(kw["vectors"]):
        s3v.put_vectors(vectorBucketName=bucket, indexName=index, vectors=chunk)
    flash(request, f"Put {len(kw['vectors'])} vector(s)")
    return redirect(request, f"/buckets/{bucket}/indexes/{index}")


@router.post("/{bucket}/indexes/{index}/vectors/delete")
def delete(
    request: Request,
    bucket: str,
    index: str,
    keys: list[str] = Form([]),
    confirm: str = Form(""),
    s3v=Depends(client),
):
    keys = [k for k in keys if k]
    if not keys:
        raise UserError("No vectors selected")
    kw = {"vectorBucketName": bucket, "indexName": index, "keys": keys}
    if confirm != "1":
        return fragment(
            request,
            "vectors/delete.html",
            bucket_name=bucket,
            index_name=index,
            keys=keys,
            snippet=snippet(request, "DeleteVectors", kw),
        )
    for chunk in vx.chunked(keys):
        s3v.delete_vectors(vectorBucketName=bucket, indexName=index, keys=chunk)
    flash(request, f"Deleted {len(keys)} vector(s)")
    return redirect(request, f"/buckets/{bucket}/indexes/{index}")
