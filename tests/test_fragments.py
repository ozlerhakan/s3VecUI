import boto3
import pytest
from botocore.stub import Stubber

from s3vecui import aws

from .conftest import PROFILE, REGION
from .test_indexes import IDX, B

GET_IDX = ({"index": IDX}, {"vectorBucketName": "demo", "indexName": "idx"})


def test_connection_modal_and_test(client, s3v, monkeypatch):
    r = client.get("/connection")
    assert "default credential chain" not in r.text and "us-east-1" in r.text
    sts = boto3.client("sts", region_name=REGION, aws_access_key_id="x", aws_secret_access_key="x")
    monkeypatch.setitem(aws._clients, (PROFILE, REGION, "sts"), sts)
    with Stubber(sts) as st:
        st.add_response(
            "get_caller_identity",
            {"Account": "123456789012", "Arn": "arn:aws:iam::123456789012:user/me", "UserId": "U"},
        )
        s3v.add_response("list_vector_buckets", {"vectorBuckets": []}, {"maxResults": 1})
        r = client.post(
            "/connection", data={"profile": PROFILE, "region": REGION, "action": "test"}
        )
    assert "Connected" in r.text and "123456789012" in r.text
    r = client.post("/connection", data={"profile": PROFILE, "region": "eu-west-1", "action": "save"})
    assert r.headers["HX-Refresh"] == "true"
    r = client.get("/connection")
    assert 'value="eu-west-1"' in r.text


def test_modals_render(client, s3v):
    assert "bucket-form" in client.get("/buckets/new").text
    assert "Delete bucket" in client.get("/buckets/demo/delete").text
    assert "index-form" in client.get("/buckets/demo/indexes/new").text
    assert "Delete index" in client.get("/buckets/demo/indexes/idx/delete").text
    s3v.add_response("get_index", *GET_IDX)
    assert "put-form" in client.get("/buckets/demo/indexes/idx/vectors/put").text


def test_put_form_prefills_for_edit(client, s3v):
    s3v.add_response("get_index", *GET_IDX)
    s3v.add_response(
        "get_vectors",
        {"vectors": [{"key": "a", "data": {"float32": [1.0, 2.0, 3.0, 4.0]}, "metadata": {"g": 1}}]},
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "keys": ["a"],
            "returnData": True,
            "returnMetadata": True,
        },
    )
    r = client.get("/buckets/demo/indexes/idx/vectors/put?key=a")
    assert "Edit vector" in r.text and "[1.0, 2.0, 3.0, 4.0]" in r.text


def test_explorer_with_data(client, s3v):
    s3v.add_response("get_index", *GET_IDX)
    s3v.add_response(
        "list_vectors",
        {"vectors": [{"key": "a", "data": {"float32": [0.1] * 8}, "metadata": {"g": 1}}]},
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "maxResults": 50,
            "returnMetadata": True,
            "returnData": True,
        },
    )
    r = client.get("/buckets/demo/indexes/idx?data=1")
    assert "8d" in r.text and "1 MB" in r.text


def test_bucket_tags_tab_and_help(client, s3v):
    s3v.add_response("get_vector_bucket", {"vectorBucket": B}, {"vectorBucketName": "demo"})
    r = client.get("/buckets/demo/tags")
    assert "/tags?arn=" in r.text
    r = client.get("/help/permissions")
    assert "S3VecUIWrite" in r.text and "s3vectors:QueryVectors" in r.text


def test_home_redirects(client):
    assert client.get("/", follow_redirects=False).headers["location"] == "/buckets"


def test_no_profile_refuses_aws_calls(client, monkeypatch):
    monkeypatch.setattr(aws, "client", lambda *a: pytest.fail("AWS called without a profile"))
    r = client.get("/buckets")
    assert r.status_code == 409 and "No AWS profile selected" in r.text and 'hx-get="/connection"' in r.text
    r = client.get("/buckets", headers={"HX-Request": "true"})
    assert r.headers["HX-Retarget"] == "#toasts" and "No AWS profile selected" in r.text


def test_user_error_full_page(connected):
    r = connected.get("/console?op=Nope")
    assert r.status_code == 400 and "Unknown operation" in r.text


def test_connection_rejects_profiles_outside_config(client, monkeypatch):
    monkeypatch.setattr(aws, "profiles", lambda: ["p"])
    for p in ["", "default", "from-creds"]:
        r = client.post("/connection", data={"profile": p, "region": REGION, "action": "save"})
        assert r.status_code == 400 and "Unknown profile" in r.text
        r = client.post("/connection", data={"profile": p, "region": REGION, "action": "test"})
        assert r.status_code == 400


def test_no_credentials_error_offers_connection(client, monkeypatch):
    monkeypatch.setattr(aws, "profiles", lambda: ["no-such-profile"])
    client.post("/connection", data={"profile": "no-such-profile", "region": REGION, "action": "save"})
    r = client.get("/buckets")
    assert r.status_code == 502
    assert "no-such-profile" in r.text and 'hx-get="/connection"' in r.text


def test_tojson_never_breaks_double_quoted_attributes(client, s3v):
    import re

    pages = [client.get("/buckets/demo/delete").text, client.get("/buckets/demo/indexes/idx/delete").text]
    s3v.add_response("get_index", *GET_IDX)
    pages.append(client.get("/buckets/demo/indexes/idx/query?key=a").text)
    for html in pages:
        assert not re.search(r':disabled="v !== "', html)
        assert not re.search(r'x-data="\{ mode: "', html)


def test_profiles_only_from_config_file(client, tmp_path, monkeypatch):
    (tmp_path / "config").write_text("[default]\nregion = us-east-1\n[profile from-config]\nregion = eu-west-1\n")
    (tmp_path / "credentials").write_text("[from-creds]\naws_access_key_id = x\naws_secret_access_key = x\n")
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "credentials"))
    assert aws.profiles() == ["from-config"]
    r = client.get("/connection")
    assert 'value="from-config"' in r.text and "from-creds" not in r.text
    assert 'value="default"' not in r.text
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "missing"))
    assert aws.profiles() == []
