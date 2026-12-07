import json
from datetime import datetime

from .conftest import text

B = {
    "vectorBucketName": "demo",
    "vectorBucketArn": "arn:aws:s3vectors:us-east-1:123:bucket/demo",
    "creationTime": datetime(2025, 1, 1),
    "defaultIndexMode": "CLASSIC",
}
IDX = {
    "vectorBucketName": "demo",
    "indexName": "idx",
    "indexArn": "arn:aws:s3vectors:us-east-1:123:bucket/demo/index/idx",
    "creationTime": datetime(2025, 1, 2),
    "dataType": "float32",
    "dimension": 4,
    "distanceMetric": "cosine",
    "metadataConfiguration": {"nonFilterableMetadataKeys": ["text"]},
    "indexMode": "ENHANCED",
}


def test_indexes_tab(client, s3v):
    s3v.add_response("get_vector_bucket", {"vectorBucket": B}, {"vectorBucketName": "demo"})
    s3v.add_response(
        "list_indexes",
        {
            "indexes": [
                {k: IDX[k] for k in ("vectorBucketName", "indexName", "indexArn", "creationTime")}
            ]
        },
        {"vectorBucketName": "demo", "maxResults": 50},
    )
    r = client.get("/buckets/demo")
    assert r.status_code == 200 and "/buckets/demo/indexes/idx/meta" in r.text


def test_meta_fragment(client, s3v):
    s3v.add_response("get_index", {"index": IDX}, {"vectorBucketName": "demo", "indexName": "idx"})
    r = client.get("/buckets/demo/indexes/idx/meta")
    assert "<td" in r.text and "cosine" in r.text and "ENHANCED" in r.text


def test_create_index(hx, s3v):
    s3v.add_response(
        "create_index",
        {"indexArn": "arn"},
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "dataType": "float32",
            "dimension": 1536,
            "distanceMetric": "euclidean",
            "metadataConfiguration": {"nonFilterableMetadataKeys": ["a", "b"]},
        },
    )
    r = hx.post(
        "/buckets/demo/indexes",
        data={"name": "idx", "dimension": "1536", "metric": "euclidean", "non_filterable": "a, b"},
    )
    assert r.headers["HX-Redirect"] == "/buckets/demo/indexes/idx"


def test_create_index_bad_dimension(hx, connected):
    r = hx.post("/buckets/demo/indexes", data={"name": "idx", "dimension": "x"})
    assert r.headers["HX-Retarget"] == "#toasts" and "integer" in r.text


def test_properties_and_mode(client, hx, s3v):
    s3v.add_response("get_vector_bucket", {"vectorBucket": B}, {"vectorBucketName": "demo"})
    r = client.get("/buckets/demo/properties")
    assert "put_vector_bucket_default_index_mode" in r.text
    s3v.add_response(
        "put_vector_bucket_default_index_mode",
        {},
        {"vectorBucketName": "demo", "defaultIndexMode": "ENHANCED"},
    )
    r = hx.post("/buckets/demo/properties/mode", data={"mode": "ENHANCED"})
    assert r.headers["HX-Redirect"] == "/buckets/demo/properties"


def test_policy_tab_missing_policy(client, s3v):
    s3v.add_response("get_vector_bucket", {"vectorBucket": B}, {"vectorBucketName": "demo"})
    s3v.add_client_error("get_vector_bucket_policy", "NotFoundException", "none")
    r = client.get("/buckets/demo/policy")
    assert r.status_code == 200 and "Insert sample" in r.text


def test_put_policy(hx, s3v):
    doc = {"Version": "2012-10-17", "Statement": []}
    s3v.add_response(
        "put_vector_bucket_policy", {}, {"vectorBucketName": "demo", "policy": json.dumps(doc)}
    )
    r = hx.post("/buckets/demo/policy", data={"policy": json.dumps(doc, indent=2)})
    assert r.headers["HX-Redirect"] == "/buckets/demo/policy"
    r = hx.post("/buckets/demo/policy", data={"policy": "{bad"})
    assert "not valid JSON" in r.text


def test_delete_policy(hx, s3v):
    s3v.add_response("delete_vector_bucket_policy", {}, {"vectorBucketName": "demo"})
    assert hx.post("/buckets/demo/policy/delete").headers["HX-Redirect"]


def test_tags(client, s3v):
    arn = B["vectorBucketArn"]
    s3v.add_response("list_tags_for_resource", {"tags": {"env": "dev"}}, {"resourceArn": arn})
    r = client.get(f"/tags?arn={arn}")
    assert "env" in r.text and "list_tags_for_resource" in r.text
    s3v.add_response("tag_resource", {}, {"resourceArn": arn, "tags": {"team": "x"}})
    s3v.add_response(
        "list_tags_for_resource", {"tags": {"env": "dev", "team": "x"}}, {"resourceArn": arn}
    )
    r = client.post("/tags/add", data={"arn": arn, "key": "team", "value": "x"})
    assert "team" in r.text and "client.tag_resource(" in r.text
    s3v.add_response("untag_resource", {}, {"resourceArn": arn, "tagKeys": ["env"]})
    s3v.add_response("list_tags_for_resource", {"tags": {"team": "x"}}, {"resourceArn": arn})
    r = client.post("/tags/remove", data={"arn": arn, "key": "env"})
    assert "untag-resource" in r.text


def test_info_and_mode_and_delete(client, hx, s3v):
    s3v.add_response("get_index", {"index": IDX}, {"vectorBucketName": "demo", "indexName": "idx"})
    r = client.get("/buckets/demo/indexes/idx/info")
    assert "update_index_mode" in r.text and "text" in r.text
    s3v.add_response(
        "update_index_mode",
        {},
        {"vectorBucketName": "demo", "indexName": "idx", "indexMode": "CLASSIC"},
    )
    assert hx.post("/buckets/demo/indexes/idx/info/mode", data={"mode": "CLASSIC"}).headers[
        "HX-Redirect"
    ]
    assert "exactly" in hx.post("/buckets/demo/indexes/idx/delete").text
    s3v.add_response("delete_index", {}, {"vectorBucketName": "demo", "indexName": "idx"})
    r = hx.post("/buckets/demo/indexes/idx/delete", data={"confirm_name": "idx"})
    assert r.headers["HX-Redirect"] == "/buckets/demo"


def test_create_index_with_text_search(hx, s3v):
    s3v.add_response(
        "create_index",
        {"indexArn": IDX["indexArn"]},
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "dataType": "float32",
            "dimension": 4,
            "distanceMetric": "cosine",
            "metadataConfiguration": {
                "textSearchConfigurations": [
                    {"metadataKey": "title"},
                    {"metadataKey": "body", "language": "en"},
                    {"metadataKey": "a:b"},
                ]
            },
        },
    )
    r = hx.post(
        "/buckets/demo/indexes",
        data={"name": "idx", "dimension": "4", "text_search": "title, body:en\na:b"},
    )
    assert r.headers["HX-Redirect"] == "/buckets/demo/indexes/idx"


def test_text_search_config(client, hx, s3v):
    get = {"vectorBucketName": "demo", "indexName": "idx"}
    idx = {
        **IDX,
        "metadataConfiguration": {
            "textSearchConfigurations": [
                {"metadataKey": "title", "status": "ACTIVE"},
                {"metadataKey": "body", "language": "en", "status": "BUILDING"},
            ]
        },
    }
    s3v.add_response("get_index", {"index": idx}, get)
    r = client.get("/buckets/demo/indexes/idx/info")
    assert "update_metadata_configuration" in r.text and "BUILDING" in r.text
    assert "text-search-form" in r.text and "—" in r.text
    s3v.add_response("get_index", {"index": {**IDX, "indexMode": "CLASSIC"}}, get)
    r = client.get("/buckets/demo/indexes/idx/info")
    assert "Requires ENHANCED" in r.text and "text-search-form" not in r.text

    r = hx.post(
        "/buckets/demo/indexes/idx/info/text-search/snippet", data={"key": "body", "language": "en"}
    )
    assert "add={" in r.text and '"language": "en"' in text(r)
    s3v.add_response(
        "update_metadata_configuration",
        {"indexArn": IDX["indexArn"]},
        {**get, "add": {"textSearchConfigurations": [{"metadataKey": "body", "language": "en"}]}},
    )
    r = hx.post(
        "/buckets/demo/indexes/idx/info/text-search", data={"key": " body ", "language": "en"}
    )
    assert r.headers["HX-Redirect"] == "/buckets/demo/indexes/idx/info"
    s3v.add_response(
        "update_metadata_configuration",
        {"indexArn": IDX["indexArn"]},
        {**get, "delete": {"textSearchConfigurations": [{"metadataKey": "title"}]}},
    )
    r = hx.post("/buckets/demo/indexes/idx/info/text-search/delete", data={"key": "title"})
    assert r.headers["HX-Redirect"] == "/buckets/demo/indexes/idx/info"
