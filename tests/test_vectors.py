import json

from .conftest import text
from .test_indexes import IDX

V = [
    {"key": "a", "metadata": {"genre": "scifi", "year": 2001}},
    {"key": "b", "metadata": {"genre": "drama", "text": "hello"}},
]
GET_IDX = ({"index": IDX}, {"vectorBucketName": "demo", "indexName": "idx"})


def test_explorer(client, s3v):
    s3v.add_response("get_index", *GET_IDX)
    s3v.add_response(
        "list_vectors",
        {"vectors": V, "nextToken": "n2"},
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "maxResults": 25,
            "returnMetadata": True,
            "returnData": False,
            "nextToken": "n1",
        },
    )
    r = client.get("/buckets/demo/indexes/idx?size=25&token=n1&cols=genre")
    assert r.status_code == 200
    assert "scifi" in r.text and "token=n2" in r.text
    assert "2/2" in r.text and "1/2" in r.text


def test_drawer(client, s3v):
    s3v.add_response(
        "get_vectors",
        {
            "vectors": [
                {"key": "a", "data": {"float32": [0.1, 0.2, 0.3, 0.4]}, "metadata": {"g": 1}}
            ]
        },
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "keys": ["a"],
            "returnData": True,
            "returnMetadata": True,
        },
    )
    r = client.get("/buckets/demo/indexes/idx/vectors/show?key=a")
    assert "norm" in r.text and "Query similar" in r.text and "client.get_vectors(" in r.text


def test_put_single_checks_dimension(hx, s3v):
    s3v.add_response("get_index", *GET_IDX)
    r = hx.post(
        "/buckets/demo/indexes/idx/vectors/put",
        data={"mode": "single", "key": "k", "vector": "[1,2,3]"},
    )
    assert "3 dimensions" in r.text


def test_put_single(hx, s3v):
    s3v.add_response("get_index", *GET_IDX)
    s3v.add_response(
        "put_vectors",
        {},
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "vectors": [
                {"key": "k", "data": {"float32": [1.0, 2.0, 3.0, 4.0]}, "metadata": {"a": 1}}
            ],
        },
    )
    r = hx.post(
        "/buckets/demo/indexes/idx/vectors/put",
        data={"mode": "single", "key": "k", "vector": "1 2 3 4", "metadata": '{"a": 1}'},
    )
    assert r.headers["HX-Redirect"] == "/buckets/demo/indexes/idx"


def test_put_batch_chunked(hx, s3v):
    s3v.add_response("get_index", *GET_IDX)
    items = [{"key": f"k{i}", "data": [0.0, 0.0, 0.0, float(i)]} for i in range(501)]
    expected = [{"key": it["key"], "data": {"float32": it["data"]}} for it in items]
    for chunk in (expected[:500], expected[500:]):
        s3v.add_response(
            "put_vectors", {}, {"vectorBucketName": "demo", "indexName": "idx", "vectors": chunk}
        )
    r = hx.post(
        "/buckets/demo/indexes/idx/vectors/put",
        data={"mode": "batch", "batch": "\n".join(json.dumps(i) for i in items)},
    )
    assert r.headers["HX-Redirect"]


def test_put_snippet(hx):
    r = hx.post(
        "/buckets/demo/indexes/idx/vectors/snippet",
        data={"mode": "single", "key": "k", "vector": "[1, 2]"},
    )
    assert '"float32": [1.0, 2.0]' in text(r)
    r = hx.post("/buckets/demo/indexes/idx/vectors/snippet", data={"mode": "single", "key": "k"})
    assert "Snippet unavailable" in r.text


def test_delete_confirm_then_delete(hx, s3v):
    r = hx.post("/buckets/demo/indexes/idx/vectors/delete", data={"keys": ["a", "b"]})
    assert 'name="confirm" value="1"' in r.text and "delete_vectors" in r.text
    s3v.add_response(
        "delete_vectors", {}, {"vectorBucketName": "demo", "indexName": "idx", "keys": ["a", "b"]}
    )
    r = hx.post(
        "/buckets/demo/indexes/idx/vectors/delete", data={"keys": ["a", "b"], "confirm": "1"}
    )
    assert r.headers["HX-Redirect"]
