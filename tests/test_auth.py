from .conftest import csrf_of


def test_login_required_redirects(anon):
    r = anon.get("/buckets", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_login_required_hx_redirect(anon):
    r = anon.get("/buckets", headers={"HX-Request": "true"})
    assert r.headers["HX-Redirect"] == "/login"


def test_signup_login_logout(anon):
    token = csrf_of(anon, "/signup")
    r = anon.post(
        "/signup",
        data={"username": "alice", "password": "password123", "csrf": token},
        follow_redirects=False,
    )
    assert r.status_code == 303
    r = anon.post("/logout", data={"csrf": token}, follow_redirects=False)
    assert r.headers["location"] == "/login"
    r = anon.post("/login", data={"username": "alice", "password": "wrong", "csrf": token})
    assert r.status_code == 401
    r = anon.post(
        "/login",
        data={"username": "alice", "password": "password123", "csrf": token},
        follow_redirects=False,
    )
    assert r.headers["location"] == "/buckets"


def test_csrf_rejected(client):
    client.headers.pop("X-CSRF-Token")
    r = client.post("/logout", data={}, headers={"HX-Request": "true"})
    assert r.headers["HX-Retarget"] == "#toasts"
    assert "CSRF" in r.text
    r = client.post("/logout", data={})
    assert r.status_code == 400


def test_session_cookie_expires_after_one_day(anon):
    cookie = anon.get("/login").headers["set-cookie"]
    assert "Max-Age=86400" in cookie
