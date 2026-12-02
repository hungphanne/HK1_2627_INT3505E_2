import pytest

from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_v1_returns_full_name(client):
    r = client.get("/api/v1/users/1")
    assert r.status_code == 200
    assert r.get_json() == {"id": 1, "full_name": "Văn Nguyễn", "email": "a@vnu.vn"}


def test_v2_returns_split_name(client):
    r = client.get("/api/v2/users/1")
    assert r.status_code == 200
    body = r.get_json()
    assert body["first_name"] == "Văn" and body["last_name"] == "Nguyễn"
    assert "full_name" not in body


def test_same_user_two_schemas(client):
    v1 = client.get("/api/v1/users/2").get_json()
    v2 = client.get("/api/v2/users/2").get_json()
    assert v1["full_name"] == f"{v2['first_name']} {v2['last_name']}"


def test_not_found_both_versions(client):
    assert client.get("/api/v1/users/999").status_code == 404
    assert client.get("/api/v2/users/999").status_code == 404


def test_v1_has_sunset_headers(client):
    r = client.get("/api/v1/users/1")
    assert r.headers["Deprecation"] == "true"
    assert r.headers["Sunset"].endswith("GMT")
    assert 'rel="successor-version"' in r.headers["Link"]


def test_v2_has_no_sunset_header(client):
    assert "Sunset" not in client.get("/api/v2/users/1").headers


def test_v2_post_creates_user(client):
    r = client.post("/api/v2/users", json={"first_name": "Hùng", "last_name": "Nguyễn", "email": "h@vnu.vn"})
    assert r.status_code == 201
    uid = r.get_json()["id"]
    assert r.headers["Location"] == f"/api/v2/users/{uid}"
    assert client.get(f"/api/v1/users/{uid}").get_json()["full_name"] == "Hùng Nguyễn"


def test_v2_post_validation(client):
    r = client.post("/api/v2/users", json={"first_name": "", "email": "bad"})
    assert r.status_code == 400
    assert set(r.get_json()["fields"]) == {"first_name", "last_name", "email"}


def test_v1_has_no_post(client):
    assert client.post("/api/v1/users", json={}).status_code in (404, 405)


def test_openapi_spec_is_valid_yaml():
    import pathlib
    import yaml
    spec = yaml.safe_load((pathlib.Path(__file__).parent.parent / "openapi.yaml").read_text())
    assert spec["openapi"].startswith("3.")
    assert {"/api/v1/users/{id}", "/api/v2/users/{id}", "/api/v2/users"} <= set(spec["paths"])
