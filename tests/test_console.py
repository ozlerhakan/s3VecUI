import json
import re
from datetime import datetime

import boto3

from s3vecui import aws

from .conftest import PROFILE, REGION, text


def test_page_prefills_template(client, s3v):
    s3v.add_response("list_vector_buckets", {"vectorBuckets": []}, {"maxResults": 100})
    r = client.get("/console?op=QueryVectors")
    assert r.status_code == 200 and '"topK": 10' in text(r) and "modifies data" not in r.text


def test_page_mutating_and_params(client, s3v):
    s3v.add_response("list_vector_buckets", {"vectorBuckets": []}, {"maxResults": 100})
    r = client.get("/console?op=DeleteIndex&params=" + json.dumps({"indexName": "x"}))
    assert "modifies data" in r.text and '"indexName": "x"' in text(r)
    assert 'value="DeleteIndex" selected' in r.text


def test_page_context_failure_is_tolerated(client, s3v):
    s3v.add_client_error("list_vector_buckets", "AccessDeniedException", "no")
    assert client.get("/console").status_code == 200


def test_run_list(hx, s3v):
    s3v.add_response(
        "list_vectors",
        {"vectors": [{"key": "a", "data": {"float32": [float(i) for i in range(40)]}}]},
        {"vectorBucketName": "bkt", "indexName": "idx", "returnData": True},
    )
    r = hx.post(
        "/console/run",
        data={
            "op": "ListVectors",
            "params": json.dumps({"vectorBucketName": "bkt", "indexName": "idx", "returnData": True}),
        },
    )
    assert "24 more (40 total)" in r.text
    assert "aws s3vectors list-vectors" in r.text


def test_run_mutating_requires_confirm(hx, s3v):
    r = hx.post("/console/run", data={"op": "DeleteIndex", "params": "{}"})
    assert "Tick the confirmation" in r.text
    s3v.add_response("delete_index", {}, {"vectorBucketName": "bkt", "indexName": "idx"})
    r = hx.post(
        "/console/run",
        data={
            "op": "DeleteIndex",
            "params": json.dumps({"vectorBucketName": "bkt", "indexName": "idx"}),
            "confirm": "1",
        },
    )
    assert "DeleteIndex" in r.text


def test_run_param_validation(hx, connected, monkeypatch):
    s3v = boto3.Session(profile_name=PROFILE).client("s3vectors", region_name=REGION)
    monkeypatch.setitem(aws._clients, (PROFILE, REGION, "s3vectors"), s3v)
    r = hx.post(
        "/console/run", data={"op": "ListVectorBuckets", "params": json.dumps({"bogus": 1})}
    )
    assert r.headers["HX-Retarget"] == "#toasts" and "bogus" in r.text


def _bucket(name):
    return {"vectorBucketName": name, "vectorBucketArn": f"arn:{name}", "creationTime": datetime(2025, 1, 1)}


def test_history_kept_loadable_and_capped(client, hx, s3v):
    for i in range(11):
        s3v.add_response("get_vector_bucket", {"vectorBucket": _bucket(f"bkt{i}")}, {"vectorBucketName": f"bkt{i}"})
        r = hx.post("/console/run", data={"op": "GetVectorBucket", "params": json.dumps({"vectorBucketName": f"bkt{i}"})})
        assert 'hx-swap-oob="outerHTML:#history"' in r.text
    s3v.add_response("list_vector_buckets", {"vectorBuckets": []}, {"maxResults": 100})
    r = client.get("/console")
    assert r.text.count('name="op" value="GetVectorBucket"') == 10
    assert "bkt10" in r.text and "bkt0" not in r.text
    hid = int(re.search(r"/console\?history=(\d+)", r.text).group(1))
    s3v.add_response("list_vector_buckets", {"vectorBuckets": []}, {"maxResults": 100})
    r = client.get(f"/console?history={hid}")
    assert '"vectorBucketName": "bkt10"' in text(r)


def test_history_dedupes_and_records_failures(client, hx, s3v):
    params = json.dumps({"vectorBucketName": "dupe"})
    s3v.add_response("get_vector_bucket", {"vectorBucket": _bucket("dupe")}, {"vectorBucketName": "dupe"})
    hx.post("/console/run", data={"op": "GetVectorBucket", "params": params})
    s3v.add_client_error("get_vector_bucket", "NotFoundException", "gone", http_status_code=404)
    r = hx.post("/console/run", data={"op": "GetVectorBucket", "params": params})
    assert r.headers["HX-Retarget"] == "#toasts"
    s3v.add_response("list_vector_buckets", {"vectorBuckets": []}, {"maxResults": 100})
    r = client.get("/console")
    assert r.text.count('name="op" value="GetVectorBucket"') == 1 and ">404<" in r.text
