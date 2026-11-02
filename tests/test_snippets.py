import json

import pytest
from botocore import xform_name

from s3vecui import console, snippets, vectors
from s3vecui.errors import UserError


def test_python_golden():
    out = snippets.build_snippet(
        "QueryVectors",
        {
            "vectorBucketName": "b",
            "indexName": "i",
            "topK": 3,
            "queryVector": {"float32": [0.1, 0.2]},
            "filter": {"genre": {"$in": ["a", "b"]}},
            "returnDistance": True,
        },
        "my-profile",
        "us-east-1",
    )
    assert out["python"] == (
        "import boto3\n\n"
        'session = boto3.Session(profile_name="my-profile")\n'
        'client = session.client("s3vectors", region_name="us-east-1")\n\n'
        "response = client.query_vectors(\n"
        '    vectorBucketName="b",\n'
        '    indexName="i",\n'
        "    topK=3,\n"
        "    queryVector={\n"
        '        "float32": [0.1, 0.2],\n'
        "    },\n"
        "    filter={\n"
        '        "genre": {\n'
        '            "$in": [\n'
        '                "a",\n'
        '                "b",\n'
        "            ],\n"
        "        },\n"
        "    },\n"
        "    returnDistance=True,\n"
        ")\n"
        "print(response)\n"
    )
    assert out["cli"] == (
        "aws s3vectors query-vectors \\\n"
        "  --region us-east-1 \\\n"
        "  --profile my-profile \\\n"
        "  --vector-bucket-name b \\\n"
        "  --index-name i \\\n"
        "  --top-k 3 \\\n"
        "  --query-vector '{\"float32\": [0.1, 0.2]}' \\\n"
        '  --filter \'{"genre": {"$in": ["a", "b"]}}\' \\\n'
        "  --return-distance"
    )
    assert json.loads(out["params"])["topK"] == 3


def test_default_chain_and_no_args():
    out = snippets.build_snippet("ListVectorBuckets", {}, None, "eu-west-1")
    assert "boto3.Session()\n" in out["python"]
    assert "client.list_vector_buckets()" in out["python"]
    assert out["cli"] == "aws s3vectors list-vector-buckets \\\n  --region eu-west-1"


def test_cli_large_payload_uses_file():
    kw = {"vectorBucketName": "b", "vectors": [{"key": "k", "data": {"float32": [0.5] * 600}}]}
    out = snippets.build_snippet("PutVectors", kw, None, "us-east-1")
    assert "--cli-input-json file://input.json" in out["cli"]
    assert "# input.json" in out["cli"]


def test_cli_quotes_strings():
    out = snippets.build_snippet("PutVectorBucketPolicy", {"policy": '{"a": "it\'s"}'}, None, "r")
    assert "--policy" in out["cli"] and "'\"'\"'" in out["cli"]


@pytest.mark.parametrize("op", snippets.OPS)
def test_console_templates_match_service_model(op):
    model = snippets.MODEL.operation_model(op)
    params = console.template(op, "b", "i")
    assert set(params) <= set(model.input_shape.members)
    assert set(model.input_shape.required_members) <= set(params)
    assert hasattr(__import__("boto3").client("s3vectors", region_name="us-east-1"), xform_name(op))


def test_collapse():
    out = console.collapse({"a": list(range(20)), "b": [1, 2], "c": [{"x": list(range(17))}]})
    assert out["a"][-1] == "… 4 more (20 total)" and out["b"] == [1, 2]
    assert len(out["c"][0]["x"]) == 17


def test_parse_vector_forms():
    assert vectors.parse_vector("[1, 2.5]") == [1.0, 2.5]
    assert vectors.parse_vector("1, 2.5 -3e-1\n4") == [1.0, 2.5, -0.3, 4.0]
    with pytest.raises(UserError):
        vectors.parse_vector("")
    with pytest.raises(UserError):
        vectors.parse_vector('["a"]')
    with pytest.raises(UserError):
        vectors.parse_vector("[1")


def test_parse_batch_forms():
    arr = vectors.parse_batch('[{"key": "a", "vector": [1], "metadata": {"x": 1}}]')
    assert arr == [{"key": "a", "data": {"float32": [1.0]}, "metadata": {"x": 1}}]
    jsonl = vectors.parse_batch(
        '{"key": "a", "data": {"float32": [1]}}\n\n{"key": "b", "data": [2]}'
    )
    assert [v["key"] for v in jsonl] == ["a", "b"]
    with pytest.raises(UserError, match="Item 1"):
        vectors.parse_batch('[{"data": [1]}]')
    with pytest.raises(UserError, match="Line 1"):
        vectors.parse_batch("{bad")


def test_fields_and_stats():
    f = vectors.fields([{"metadata": {"a": 1, "b": "x"}}, {"metadata": {"a": "s"}}, {}])
    assert f == [
        {"key": "a", "count": 2, "type": "num/str"},
        {"key": "b", "count": 1, "type": "str"},
    ]
    s = vectors.stats([3.0, 4.0])
    assert s["norm"] == 5.0 and s["dim"] == 2
