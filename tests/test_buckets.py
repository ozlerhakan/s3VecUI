from datetime import datetime

from .conftest import text

BUCKET = {
    "vectorBucketName": "demo",
    "vectorBucketArn": "arn:aws:s3vectors:us-east-1:123:bucket/demo",
    "creationTime": datetime(2025, 1, 1),
}


def test_list_full_vs_partial(client, s3v):
    s3v.add_response("list_vector_buckets", {"vectorBuckets": [BUCKET]}, {"maxResults": 50})
    r = client.get("/buckets")
    assert r.status_code == 200
    assert "<html" in r.text and "demo" in r.text
    s3v.add_response("list_vector_buckets", {"vectorBuckets": [BUCKET]}, {"maxResults": 50})
    r = client.get("/buckets", headers={"HX-Request": "true"})
    assert "<html" not in r.text and "demo" in r.text


def test_empty_state_has_create_snippet(client, s3v):
    s3v.add_response("list_vector_buckets", {"vectorBuckets": []}, {"maxResults": 50})
    r = client.get("/buckets")
    assert "No vector buckets" in r.text
    assert "client.create_vector_bucket(" in r.text
    assert "aws s3vectors create-vector-bucket" in r.text


def test_rows_prefix_and_token(client, s3v):
    s3v.add_response(
        "list_vector_buckets",
        {"vectorBuckets": [BUCKET], "nextToken": "t2"},
        {"maxResults": 50, "prefix": "de", "nextToken": "t1"},
    )
    r = client.get("/buckets/rows?prefix=de&token=t1")
    assert "more-row" in r.text and "token=t2" in r.text


def test_create(hx, s3v):
    s3v.add_response(
        "create_vector_bucket",
        {"vectorBucketArn": "arn"},
        {
            "vectorBucketName": "new-b",
            "encryptionConfiguration": {"sseType": "aws:kms", "kmsKeyArn": "arn:kms"},
            "tags": {"env": "dev"},
        },
    )
    r = hx.post(
        "/buckets",
        data={"name": "new-b", "sse": "aws:kms", "kms_key_arn": "arn:kms", "tags": "env=dev"},
    )
    assert r.headers["HX-Redirect"] == "/buckets/new-b"


def test_create_snippet_matches_call(hx):
    r = hx.post("/buckets/snippet", data={"name": "new-b", "sse": "AES256"})
    assert 'vectorBucketName="new-b"' in text(r)
    assert '"sseType": "AES256"' in text(r)
    assert "--encryption-configuration" in r.text


def test_delete(hx, s3v):
    r = hx.post("/buckets/demo/delete", data={"confirm_name": "dem"})
    assert r.headers["HX-Retarget"] == "#toasts" and "exactly" in r.text
    s3v.add_response("delete_vector_bucket", {}, {"vectorBucketName": "demo"})
    r = hx.post("/buckets/demo/delete", data={"confirm_name": "demo"})
    assert r.headers["HX-Redirect"] == "/buckets"


def test_client_error_toast(hx, s3v):
    s3v.add_client_error(
        "list_vector_buckets", "AccessDeniedException", "nope", expected_params={"maxResults": 50}
    )
    r = hx.get("/buckets")
    assert r.headers["HX-Retarget"] == "#toasts"
    assert "Access denied" in r.text and "AccessDeniedException" in r.text


def test_client_error_page(client, s3v):
    s3v.add_client_error("list_vector_buckets", "ThrottlingException", "slow")
    r = client.get("/buckets")
    assert r.status_code == 502 and "Throttled" in r.text
