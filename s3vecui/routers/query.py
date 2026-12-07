import json

from fastapi import APIRouter, Depends, Form, Request

from .. import vectors as vx
from ..deps import client, csrf_check, require_user
from ..errors import UserError
from ..main import fragment, render
from ._common import snippet

router = APIRouter(prefix="/buckets", dependencies=[Depends(require_user), Depends(csrf_check)])

FILTER_EXAMPLES = [
    ("Equals", {"genre": {"$eq": "scifi"}}),
    ("Not equals", {"genre": {"$ne": "drama"}}),
    ("Range", {"year": {"$gte": 2000, "$lt": 2010}}),
    ("In list", {"genre": {"$in": ["scifi", "fantasy"]}}),
    ("Exists", {"rating": {"$exists": True}}),
    ("And", {"$and": [{"genre": {"$eq": "scifi"}}, {"year": {"$gte": 2000}}]}),
    ("Or", {"$or": [{"genre": {"$eq": "scifi"}}, {"genre": {"$eq": "fantasy"}}]}),
]


def _index(s3v, bucket, index):
    return s3v.get_index(vectorBucketName=bucket, indexName=index)["index"]


@router.get("/{bucket}/indexes/{index}/query")
def page(
    request: Request, bucket: str, index: str, key: str = "", vector: str = "", s3v=Depends(client)
):
    idx = _index(s3v, bucket, index)
    return render(
        request,
        "query/page.html",
        tab="query",
        bucket_name=bucket,
        idx=idx,
        key=key,
        vector=vector,
        mode="key" if key else "vector",
        examples=[(n, json.dumps(f)) for n, f in FILTER_EXAMPLES],
        snippet=snippet(
            request,
            "QueryVectors",
            _kwargs(bucket, index, "vector", "", "", "10", "", "1", "1", "", "", resolve=None),
        ),
    )


def _kwargs(
    bucket,
    index,
    mode,
    key,
    vector,
    top_k,
    query_mode,
    return_distance,
    return_metadata,
    filter_json,
    token,
    resolve,
    text_keys=(),
    texts=(),
    return_scores="",
):
    try:
        k = int(top_k)
    except ValueError as e:
        raise UserError("topK must be an integer") from e
    if mode == "key":
        key = key.strip()
        if not key:
            raise UserError("Key is required for more-like-this")
        data = resolve(key) if resolve else []
    else:
        data = vx.parse_vector(vector) if vector.strip() else []
    query_texts = [
        {"metadataKey": mk, "text": t.strip()}
        for mk, t in zip(text_keys, texts, strict=True)
        if t.strip()
    ]
    kw = {"vectorBucketName": bucket, "indexName": index, "topK": k}
    if data or not query_texts:
        kw["queryVector"] = {"float32": data}
    if query_texts:
        kw["queryTexts"] = query_texts
    flt = vx.parse_json_object(filter_json, "Filter")
    if flt:
        kw["filter"] = flt
    if query_mode:
        kw["queryMode"] = query_mode
    if "queryVector" in kw:
        kw["returnDistance"] = return_distance == "1"
    kw["returnMetadata"] = return_metadata == "1"
    if query_texts and return_scores == "1":
        kw["returnScores"] = True
    if token:
        kw["nextToken"] = token
    return kw


@router.post("/{bucket}/indexes/{index}/query/snippet")
def query_snippet(
    request: Request,
    bucket: str,
    index: str,
    mode: str = Form("vector"),
    key: str = Form(""),
    vector: str = Form(""),
    top_k: str = Form("10"),
    query_mode: str = Form(""),
    return_distance: str = Form(""),
    return_metadata: str = Form(""),
    filter_json: str = Form(""),
    text_key: list[str] = Form([]),
    text: list[str] = Form([]),
    return_scores: str = Form(""),
):
    try:
        kw = _kwargs(
            bucket,
            index,
            mode,
            key,
            vector,
            top_k,
            query_mode,
            return_distance,
            return_metadata,
            filter_json,
            "",
            resolve=lambda k: [f"<data of {k}>"],
            text_keys=text_key,
            texts=text,
            return_scores=return_scores,
        )
    except UserError as e:
        return fragment(request, "code_panel.html", snippet=None, error=str(e))
    return fragment(request, "code_panel.html", snippet=snippet(request, "QueryVectors", kw))


@router.post("/{bucket}/indexes/{index}/query/run")
def run(
    request: Request,
    bucket: str,
    index: str,
    mode: str = Form("vector"),
    key: str = Form(""),
    vector: str = Form(""),
    top_k: str = Form("10"),
    query_mode: str = Form(""),
    return_distance: str = Form(""),
    return_metadata: str = Form(""),
    filter_json: str = Form(""),
    token: str = Form(""),
    text_key: list[str] = Form([]),
    text: list[str] = Form([]),
    return_scores: str = Form(""),
    s3v=Depends(client),
):
    def resolve(k):
        found = s3v.get_vectors(
            vectorBucketName=bucket, indexName=index, keys=[k], returnData=True
        ).get("vectors", [])
        if not found:
            raise UserError(f"Vector '{k}' not found")
        return found[0]["data"]["float32"]

    kw = _kwargs(
        bucket,
        index,
        mode,
        key,
        vector,
        top_k,
        query_mode,
        return_distance,
        return_metadata,
        filter_json,
        token,
        resolve=resolve,
        text_keys=text_key,
        texts=text,
        return_scores=return_scores,
    )
    if "queryVector" in kw and not kw["queryVector"]["float32"]:
        raise UserError("Paste a query vector, pick a key, or enter search text")
    resp = s3v.query_vectors(**kw)
    results = resp.get("vectors", [])
    distances = [r["distance"] for r in results if "distance" in r]
    max_d = max(distances) if distances else 0
    return fragment(
        request,
        "query/results.html",
        bucket_name=bucket,
        index_name=index,
        results=results,
        max_d=max_d,
        metric=resp.get("distanceMetric"),
        show_distance="queryVector" in kw,
        show_scores="returnScores" in kw,
        next_token=resp.get("nextToken"),
        append=bool(token),
        snippet=snippet(request, "QueryVectors", kw),
        dumps=json.dumps,
    )
