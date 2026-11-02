from .test_indexes import IDX

GET_IDX = ({"index": IDX}, {"vectorBucketName": "demo", "indexName": "idx"})


def test_page(client, s3v):
    s3v.add_response("get_index", *GET_IDX)
    r = client.get("/buckets/demo/indexes/idx/query?key=a")
    assert r.status_code == 200 and 'value="a"' in r.text and "$eq" in r.text


def test_run_vector_with_filter(hx, s3v):
    s3v.add_response(
        "query_vectors",
        {
            "vectors": [
                {"key": "a", "distance": 0.1, "metadata": {"g": 1}},
                {"key": "b", "distance": 0.4},
            ],
            "distanceMetric": "cosine",
            "nextToken": "more",
        },
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "topK": 5,
            "queryVector": {"float32": [1.0, 0.0, 0.0, 0.0]},
            "filter": {"g": {"$eq": 1}},
            "queryMode": "ENHANCED",
            "returnDistance": True,
            "returnMetadata": False,
        },
    )
    r = hx.post(
        "/buckets/demo/indexes/idx/query/run",
        data={
            "mode": "vector",
            "vector": "1 0 0 0",
            "top_k": "5",
            "query_mode": "ENHANCED",
            "return_distance": "1",
            "filter_json": '{"g": {"$eq": 1}}',
        },
    )
    assert r.status_code == 200
    assert "width: 100.0%" in r.text and "width: 25.0%" in r.text
    assert "More results" in r.text and "client.query_vectors(" in r.text


def test_run_more_like_this(hx, s3v):
    s3v.add_response(
        "get_vectors",
        {"vectors": [{"key": "a", "data": {"float32": [1.0, 2.0, 3.0, 4.0]}}]},
        {"vectorBucketName": "demo", "indexName": "idx", "keys": ["a"], "returnData": True},
    )
    s3v.add_response(
        "query_vectors",
        {"vectors": [], "distanceMetric": "cosine"},
        {
            "vectorBucketName": "demo",
            "indexName": "idx",
            "topK": 10,
            "queryVector": {"float32": [1.0, 2.0, 3.0, 4.0]},
            "returnDistance": True,
            "returnMetadata": True,
            "nextToken": "t",
        },
    )
    r = hx.post(
        "/buckets/demo/indexes/idx/query/run",
        data={
            "mode": "key",
            "key": "a",
            "top_k": "10",
            "return_distance": "1",
            "return_metadata": "1",
            "token": "t",
        },
    )
    assert "query-more" in r.text and "hx-swap-oob" in r.text


def test_snippet_bad_filter(hx):
    r = hx.post(
        "/buckets/demo/indexes/idx/query/snippet",
        data={"mode": "vector", "vector": "[1]", "filter_json": "{nope"},
    )
    assert "Snippet unavailable" in r.text
