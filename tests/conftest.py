import html
import itertools
import os
import re
import tempfile

import boto3
import pytest
from botocore.stub import Stubber
from fastapi.testclient import TestClient

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["SECRET_KEY"] = "test-secret"

from s3vecui import aws  # noqa: E402
from s3vecui.main import app  # noqa: E402

REGION = "us-east-1"
PROFILE = "test"


@pytest.fixture
def connected(client, tmp_path, monkeypatch):
    (tmp_path / "config").write_text(f"[profile {PROFILE}]\nregion = {REGION}\n")
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "config"))
    r = client.post("/connection", data={"profile": PROFILE, "region": REGION, "action": "save"})
    assert r.headers["HX-Refresh"] == "true", r.text
    return client


@pytest.fixture
def s3v(connected):
    client = boto3.client(
        "s3vectors", region_name=REGION, aws_access_key_id="x", aws_secret_access_key="x"
    )
    aws._clients[(PROFILE, REGION, "s3vectors")] = client
    with Stubber(client) as stub:
        yield stub
        stub.assert_no_pending_responses()
    aws._clients.pop((PROFILE, REGION, "s3vectors"), None)


@pytest.fixture
def anon():
    with TestClient(app) as c:
        yield c


def csrf_of(client, path="/login"):
    html = client.get(path).text
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


_users = itertools.count()


@pytest.fixture
def client(anon):
    token = csrf_of(anon, "/signup")
    r = anon.post(
        "/signup",
        data={"username": f"user{next(_users)}", "password": "password123", "csrf": token},
        follow_redirects=False,
    )
    assert r.status_code == 303, r.text
    anon.headers["X-CSRF-Token"] = token
    return anon


@pytest.fixture
def hx(client):
    client.headers["HX-Request"] = "true"
    return client


def text(r):
    return html.unescape(r.text)
