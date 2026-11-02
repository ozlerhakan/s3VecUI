import os

import pytest

pytestmark = pytest.mark.live


@pytest.fixture
def live(client):
    if not os.environ.get("AWS_PROFILE"):
        pytest.fail("live tests need AWS_PROFILE=<named profile from ~/.aws/config>")
    token = client.headers["X-CSRF-Token"]
    r = client.post(
        "/connection",
        data={
            "profile": os.environ["AWS_PROFILE"],
            "region": "us-east-1",
            "action": "save",
            "csrf": token,
        },
        headers={"HX-Request": "true"},
    )
    assert r.headers["HX-Refresh"] == "true"
    return client


def test_list_buckets_read_only(live):
    r = live.get("/buckets")
    assert r.status_code == 200
    assert "Vector buckets" in r.text


def test_console_list_read_only(live):
    r = live.post(
        "/console/run",
        data={"op": "ListVectorBuckets", "params": '{"maxResults": 1}'},
        headers={"HX-Request": "true"},
    )
    assert r.status_code == 200 and "request-id" in r.text
